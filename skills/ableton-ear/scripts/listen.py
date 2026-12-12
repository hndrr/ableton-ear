#!/usr/bin/env python3
"""
listen.py — Capture Ableton Live audio (or read an existing audio file) and
have a multimodal Gemini model actually LISTEN to it and return a mix/timbre critique.

Requires:
  pip install -U "google-genai>=3.5.0"
  export GEMINI_API_KEY="your-api-key"
"""

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import subprocess
import sys
import tempfile
import time
import wave
from contextlib import ExitStack
from pathlib import Path
from typing import NamedTuple

SCRIPT_DIR = Path(__file__).resolve().parent
RECORDER = SCRIPT_DIR / "record.sh"
ANALYZE_PY = SCRIPT_DIR / "analyze.py"
# Leave room for the SDK's JSON envelope and response schema.
INLINE_BUDGET = 18 * 1024 * 1024
# Files API HTTP timeouts use milliseconds, unlike interactions.create.
UPLOAD_TIMEOUT_MS = 120_000
DELETE_TIMEOUT_MS = 15_000
FILE_READY_TIMEOUT_SECONDS = 60
ASSESSMENT_TIMEOUT_SECONDS = 180
RETRYABLE_FILE_STATUS_CODES = (408, 429, 500, 502, 503, 504)

DEFAULT_PROMPT = (
    "Listen to the attached clip and give a concise assessment in English "
    "to help an agent make or verify an edit in Ableton Live. "
    "If the audio is unavailable or too limited to assess, say what a new capture would need to show.\n\n"
    "What works\n"
    "Describe what is working musically or sonically and worth preserving.\n\n"
    "What you hear\n"
    "Focus on the few details that matter most in this clip, such as timbre, dynamics, "
    "tonal balance, masking between parts, or groove. "
    "Describe where each detail occurs, using approximate timestamps or recurring patterns when helpful. "
    "Use any DSP measurements as supporting context. Label possible causes as hypotheses "
    "and say what remains uncertain from this clip.\n\n"
    "What to try\n"
    "When a change would help, suggest up to three changes or diagnostic tests in priority order. "
    "Tie each step to an audible observation, specify what to try in Ableton Live, "
    "and say what to listen for when replaying the same section. "
    "If the clip already works, say so."
)

COMPARE_PROMPT = (
    "Listen to both recordings of the same Ableton Live section and judge the candidate against the editing goal. "
    "A is the baseline. B contains the candidate edit. Base the verdict on the audible difference "
    "and use any DSP measurements as supporting context. Account for overall loudness when judging "
    "timbre or balance.\n\n"
    "Return keep only when B audibly improves the goal without a meaningful regression. "
    "Return revert when A is better or the improvement is unclear. "
    "Return inconclusive when the recordings are unusable or contain different musical passages. "
    "Give a short reason citing what you heard or what prevented comparison."
)
COMPARE_VERDICTS = ("keep", "revert", "inconclusive")
COMPARE_RESPONSE_FORMAT = {
    "type": "text",
    "mime_type": "application/json",
    "schema": {
        "type": "object",
        "properties": {
            "verdict": {"type": "string", "enum": list(COMPARE_VERDICTS)},
            "reason": {"type": "string"},
        },
        "required": ["verdict", "reason"],
    },
}


def capture_live_audio(output_path: Path, duration: float, process: str, capture_all: bool) -> None:
    cmd = ["bash", str(RECORDER), "--duration", str(duration), "--output", str(output_path)]
    if capture_all:
        cmd.append("--all")
    else:
        cmd.extend(["--process", process])

    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        sys.exit(proc.returncode)


def run_dsp_analysis(wav_path: Path) -> str:
    if wav_path.suffix.lower() != ".wav" or not ANALYZE_PY.exists():
        return ""
    res = subprocess.run(
        [sys.executable, str(ANALYZE_PY), str(wav_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    return res.stdout.strip() if res.returncode == 0 else ""


def guess_mime_type(path: Path) -> str:
    ext_map = {
        ".wav": "audio/wav",
        ".mp3": "audio/mp3",
        ".aif": "audio/aiff",
        ".aiff": "audio/aiff",
        ".flac": "audio/flac",
        ".m4a": "audio/m4a",
        ".ogg": "audio/ogg",
        ".aac": "audio/aac",
    }
    if path.suffix.lower() in ext_map:
        return ext_map[path.suffix.lower()]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "audio/wav"


def gemini_client():
    try:
        from google import genai
    except ImportError:
        print(
            "ERROR: google-genai is not installed. Run:\n"
            "  pip install -U 'google-genai>=3.5.0'",
            file=sys.stderr,
        )
        sys.exit(1)

    if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        print(
            "ERROR: GEMINI_API_KEY environment variable is not set.\n"
            "  export GEMINI_API_KEY='your-api-key'",
            file=sys.stderr,
        )
        sys.exit(1)

    return genai.Client()


def fits_inline(parts: list[str | Path]) -> bool:
    size = 0
    for part in parts:
        if isinstance(part, Path):
            size += 4 * ((part.stat().st_size + 2) // 3)
        else:
            size += len(json.dumps(part, ensure_ascii=False).encode("utf-8"))
    return size <= INLINE_BUDGET


class GeminiError(Exception):
    """An SDK call failed. Avoid printing request bodies or credentials."""

    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def gemini_call(action, function, **kwargs):
    # Files and Interactions use different HTTP clients and exception types.
    try:
        return function(**kwargs)
    except Exception as error:
        code = getattr(error, "status_code", None) or getattr(error, "code", None)
        code = code if isinstance(code, int) else None
        status = f" HTTP {code}" if code is not None else ""
        raise GeminiError(
            f"Gemini {action} failed ({type(error).__name__}{status}).", status_code=code
        ) from error


def delete_upload(client, name: str) -> None:
    try:
        gemini_call(
            "file deletion", client.files.delete, name=name,
            config={"http_options": {"timeout": DELETE_TIMEOUT_MS}},
        )
    except GeminiError as error:
        print(f"WARNING: {error} Check Gemini file {name}.", file=sys.stderr)


def wait_for_active_file(client, uploaded):
    name = uploaded.name
    deadline = time.monotonic() + FILE_READY_TIMEOUT_SECONDS
    delay = 1
    while True:
        # Honor the result of the last poll even if it finished just past the deadline.
        if uploaded.state == "ACTIVE":
            return uploaded
        if uploaded.state == "FAILED":
            raise GeminiError(f"Gemini file processing FAILED for {name}.")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(delay, remaining))
        # Limit each status request to the remaining processing budget.
        remaining_ms = int((deadline - time.monotonic()) * 1000)
        if remaining_ms <= 0:
            break
        try:
            uploaded = gemini_call(
                "file status check", client.files.get, name=name,
                config={"http_options": {"timeout": remaining_ms, "retry_options": {"attempts": 1}}},
            )
        except GeminiError as error:
            if error.status_code not in RETRYABLE_FILE_STATUS_CODES:
                raise
            delay = min(delay * 2, 8)
        else:
            delay = 1
    raise GeminiError(f"Gemini file processing timed out after {FILE_READY_TIMEOUT_SECONDS}s for {name}.")


def audio_block(client, audio_path: Path, *, inline: bool, cleanup: ExitStack) -> dict[str, str]:
    mime_type = guess_mime_type(audio_path)
    if inline:
        return {
            "type": "audio",
            "data": base64.b64encode(audio_path.read_bytes()).decode("ascii"),
            "mime_type": mime_type,
        }
    uploaded = gemini_call(
        "upload", client.files.upload, file=str(audio_path),
        config={"http_options": {"timeout": UPLOAD_TIMEOUT_MS}},
    )
    if not uploaded.name:
        raise GeminiError("Gemini returned no file name. Check the upload for manual deletion.")
    cleanup.callback(delete_upload, client, uploaded.name)
    uploaded = wait_for_active_file(client, uploaded)
    if not uploaded.uri:
        raise GeminiError("Gemini returned no URI for the uploaded file.")
    return {
        "type": "audio",
        "uri": uploaded.uri,
        "mime_type": uploaded.mime_type or mime_type,
    }


def request_gemini(model: str, parts: list[str | Path], *, compare: bool = False, client=None) -> str:
    inline = fits_inline(parts)
    if client is None:
        client = gemini_call("client setup", gemini_client)
    options = {"response_format": COMPARE_RESPONSE_FORMAT} if compare else {}
    with ExitStack() as cleanup:
        content = [
            audio_block(client, part, inline=inline, cleanup=cleanup)
            if isinstance(part, Path) else {"type": "text", "text": part}
            for part in parts
        ]
        interaction = gemini_call(
            "request", client.interactions.create, model=model, input=content,
            store=False, timeout=ASSESSMENT_TIMEOUT_SECONDS, **options,
        )
        if interaction.status != "completed":
            raise GeminiError("Gemini did not complete the request.")
        text = interaction.output_text
        if not text or not text.strip():
            raise GeminiError("Gemini returned no assessment.")
        return text


def ask_gemini(audio_path: Path, prompt: str, model: str, dsp_summary: str, *, client=None) -> str:
    if dsp_summary:
        prompt = f"{prompt}\n\n[DSP measurements]\n{dsp_summary}"
    return request_gemini(model, [prompt, audio_path], client=client)


class ComparisonWav(NamedTuple):
    channels: int
    sample_rate: int
    duration: float
    pcm_digest: bytes


def inspect_comparison_wav(path: Path) -> ComparisonWav:
    if path.suffix.lower() != ".wav":
        raise ValueError(f"Comparison input must be a WAV file: {path}")
    with wave.open(str(path), "rb") as clip:
        width = clip.getsampwidth()
        if width not in (2, 3):
            raise ValueError(f"Comparison input must be 16-bit or 24-bit PCM: {path}")
        channels = clip.getnchannels()
        sample_rate = clip.getframerate()
        if sample_rate <= 0:
            raise ValueError(f"Comparison WAV sample rate must be positive: {path}")
        frames = clip.getnframes()
        has_signal = False
        digest = hashlib.sha256()
        for start in range(0, frames, 8192):
            count = min(8192, frames - start)
            data = clip.readframes(count)
            if len(data) != count * channels * width:
                raise ValueError(f"Comparison input is truncated: {path}")
            has_signal = has_signal or any(data)
            # Hash equivalent samples identically across bit depths. Only the
            # digest uses this zero-padded little-endian representation.
            if width == 2:
                padded = bytearray(count * channels * 3)
                padded[1::3] = data[::2]
                padded[2::3] = data[1::2]
                digest.update(padded)
            else:
                digest.update(data)
        if not has_signal:
            raise ValueError(f"Comparison input is silent or empty: {path}")
    return ComparisonWav(channels, sample_rate, frames / sample_rate, digest.digest())


def compare_wavs(before: Path, after: Path, goal: str, model: str, *, use_dsp: bool) -> dict[str, str]:
    before_info = inspect_comparison_wav(before)
    after_info = inspect_comparison_wav(after)
    if (before_info.channels, before_info.sample_rate) != (after_info.channels, after_info.sample_rate):
        raise ValueError("Comparison WAVs must have the same channel count and sample rate.")
    if abs(before_info.duration - after_info.duration) > 0.25:
        raise ValueError("Comparison WAVs must have the same duration within 0.25 seconds.")
    if before_info.pcm_digest == after_info.pcm_digest:
        return {"verdict": "revert", "reason": "The two recordings contain identical audio samples."}

    parts: list[str | Path] = [f"{COMPARE_PROMPT}\n\nEditing goal: {goal}"]
    for label, path in (("A (baseline)", before), ("B (candidate)", after)):
        if use_dsp:
            summary = run_dsp_analysis(path)
            measurements = "\n".join(line for line in summary.splitlines() if not line.startswith("File: "))
            if measurements:
                label = f"{label}\n\n[DSP measurements]\n{measurements}"
        parts.extend((label, path))

    text = request_gemini(model, parts, compare=True)
    try:
        result = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError("Gemini did not return a valid comparison verdict.") from error
    if (
        not isinstance(result, dict)
        or result.get("verdict") not in COMPARE_VERDICTS
        or not isinstance(result.get("reason"), str)
        or not result["reason"].strip()
    ):
        raise ValueError("Gemini did not return a valid comparison verdict and reason.")
    return {"verdict": result["verdict"], "reason": result["reason"]}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Capture Ableton Live audio and let Gemini actually listen and critique it."
    )
    input_mode = parser.add_mutually_exclusive_group()
    input_mode.add_argument("--file", "-f", type=Path, help="Analyze an existing audio file instead of recording live")
    input_mode.add_argument(
        "--compare", type=Path, nargs=2, metavar=("BEFORE", "AFTER"),
        help="Compare two captured WAVs and print a JSON verdict",
    )
    parser.add_argument("--goal", help="The intended audible improvement (required with --compare)")
    parser.add_argument("--duration", "-d", type=float, help="Recording duration in seconds (default: 6.0)")
    parser.add_argument("--output", "-o", type=Path, help="Save captured WAV to this path (implies keeping the file)")
    parser.add_argument("--process", "-p", help="Audio process bundle substring (default: ableton)")
    parser.add_argument("--all", action="store_true", help="Capture all system audio instead of only Ableton Live")
    parser.add_argument("--model", "-m", default="gemini-4-hydrogen", help="Gemini model (default: gemini-4-hydrogen)")
    parser.add_argument("--prompt", help="Custom single-clip listening prompt")
    parser.add_argument("--no-dsp", action="store_true", help="Skip analyze.py DSP stats")
    args = parser.parse_args()

    try:
        run(args, parser)
    except (OSError, EOFError, ValueError, wave.Error, GeminiError) as error:
        parser.exit(1, f"ERROR: {error}\n")


def run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if args.compare or args.file:
        if args.duration is not None or args.output is not None or args.process is not None or args.all:
            mode = "--compare" if args.compare else "--file"
            parser.error(f"{mode} cannot be used with --duration, --output, --process or --all")
    if args.compare:
        if not args.goal or not args.goal.strip():
            parser.error("--compare requires a non-empty --goal")
        if args.prompt is not None:
            parser.error("--compare uses --goal instead of --prompt")
        verdict = compare_wavs(*args.compare, args.goal, args.model, use_dsp=not args.no_dsp)
        print(json.dumps(verdict))
        return
    if args.goal is not None:
        parser.error("--goal requires --compare")

    client = None
    tmp_file = None
    try:
        if args.file:
            audio_path = args.file.resolve()
            if not audio_path.exists():
                print(f"ERROR: File not found: {audio_path}", file=sys.stderr)
                sys.exit(1)
        else:
            # Check the SDK and local credentials before building or recording.
            client = gemini_call("client setup", gemini_client)
            if args.output:
                audio_path = args.output.resolve()
            else:
                fd, tmp_name = tempfile.mkstemp(prefix="ableton-ear-", suffix=".wav")
                os.close(fd)
                tmp_file = Path(tmp_name)
                audio_path = tmp_file
            duration = args.duration if args.duration is not None else 6.0
            process = args.process if args.process is not None else "ableton"
            capture_live_audio(audio_path, duration, process, args.all)

        dsp_summary = "" if args.no_dsp else run_dsp_analysis(audio_path)
        if dsp_summary:
            print("\n--- DSP Analysis ---")
            print(dsp_summary, flush=True)

        prompt = args.prompt if args.prompt is not None else DEFAULT_PROMPT
        critique = ask_gemini(audio_path, prompt, args.model, dsp_summary, client=client)
        print(f"\n--- Listening with {args.model} ---")
        print(critique)
    finally:
        if tmp_file and tmp_file.exists():
            tmp_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
