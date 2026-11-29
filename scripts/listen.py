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
import wave
from pathlib import Path
from typing import NamedTuple

SCRIPT_DIR = Path(__file__).resolve().parent
EAR_BIN = SCRIPT_DIR.parent / "build" / "ableton-ear"
ANALYZE_PY = SCRIPT_DIR / "analyze.py"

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
    if not EAR_BIN.exists():
        print(f"ERROR: {EAR_BIN} not found. Run ./build.sh from the project or skill folder.", file=sys.stderr)
        sys.exit(1)

    cmd = [str(EAR_BIN), "--duration", str(duration), "--output", str(output_path)]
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


def audio_block(client, audio_path: Path, *, inline: bool) -> dict[str, str]:
    mime_type = guess_mime_type(audio_path)
    if inline:
        return {
            "type": "audio",
            "data": base64.b64encode(audio_path.read_bytes()).decode("ascii"),
            "mime_type": mime_type,
        }
    uploaded = client.files.upload(file=str(audio_path))
    return {
        "type": "audio",
        "uri": uploaded.uri,
        "mime_type": uploaded.mime_type or mime_type,
    }


def ask_gemini(audio_path: Path, prompt: str, model: str, dsp_summary: str) -> str:
    full_prompt = prompt
    if dsp_summary:
        full_prompt = f"{prompt}\n\n[DSP measurements]\n{dsp_summary}"

    client = gemini_client()
    interaction = client.interactions.create(
        model=model,
        input=[
            {"type": "text", "text": full_prompt},
            audio_block(client, audio_path, inline=audio_path.stat().st_size <= 18 * 1024 * 1024),
        ],
    )
    return interaction.output_text or ""


class ComparisonWav(NamedTuple):
    channels: int
    sample_rate: int
    duration: float
    pcm_digest: bytes


def inspect_comparison_wav(path: Path) -> ComparisonWav:
    if path.suffix.lower() != ".wav":
        raise ValueError(f"Comparison input must be a WAV file: {path}")
    with wave.open(str(path), "rb") as clip:
        if clip.getsampwidth() != 2:
            raise ValueError(f"Comparison input must be 16-bit PCM: {path}")
        channels = clip.getnchannels()
        sample_rate = clip.getframerate()
        frames = clip.getnframes()
        has_signal = False
        digest = hashlib.sha256()
        for start in range(0, frames, 8192):
            count = min(8192, frames - start)
            data = clip.readframes(count)
            if len(data) != count * channels * 2:
                raise ValueError(f"Comparison input is truncated: {path}")
            has_signal = has_signal or any(data)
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

    prompt = f"{COMPARE_PROMPT}\n\nEditing goal: {goal}"
    # Leave space for the request metadata within Gemini's 20 MB inline request limit.
    encoded_size = sum(4 * ((path.stat().st_size + 2) // 3) for path in (before, after))
    inline = encoded_size + len(prompt.encode("utf-8")) <= 18 * 1024 * 1024
    client = gemini_client()
    content = [{"type": "text", "text": prompt}]
    for label, path in (("A (baseline)", before), ("B (candidate)", after)):
        if use_dsp:
            summary = run_dsp_analysis(path)
            measurements = "\n".join(line for line in summary.splitlines() if not line.startswith("File: "))
            if measurements:
                label = f"{label}\n\n[DSP measurements]\n{measurements}"
        content.append({"type": "text", "text": label})
        content.append(audio_block(client, path, inline=inline))

    interaction = client.interactions.create(model=model, input=content, response_format=COMPARE_RESPONSE_FORMAT)
    if interaction.status != "completed":
        raise ValueError("Gemini did not complete the comparison.")
    try:
        result = json.loads(interaction.output_text or "")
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
    parser.add_argument("--duration", "-d", type=float, default=6.0, help="Recording duration in seconds (default: 6.0)")
    parser.add_argument("--output", "-o", type=Path, help="Save captured WAV to this path (implies keeping the file)")
    parser.add_argument("--process", "-p", default="ableton", help="Audio process bundle substring (default: ableton)")
    parser.add_argument("--all", action="store_true", help="Capture all system audio instead of only Ableton Live")
    parser.add_argument("--model", "-m", default="gemini-4-hydrogen", help="Gemini model (default: gemini-4-hydrogen)")
    parser.add_argument("--prompt", help="Custom single-clip listening prompt")
    parser.add_argument("--no-dsp", action="store_true", help="Skip analyze.py DSP stats")
    args = parser.parse_args()

    if args.compare:
        if not args.goal or not args.goal.strip():
            parser.error("--compare requires a non-empty --goal")
        if args.prompt is not None:
            parser.error("--compare uses --goal instead of --prompt")
        try:
            verdict = compare_wavs(*args.compare, args.goal, args.model, use_dsp=not args.no_dsp)
        except (OSError, EOFError, ValueError, wave.Error) as error:
            parser.exit(1, f"ERROR: {error}\n")
        print(json.dumps(verdict))
        return
    if args.goal is not None:
        parser.error("--goal requires --compare")

    tmp_file = None
    try:
        if args.file:
            audio_path = args.file.resolve()
            if not audio_path.exists():
                print(f"ERROR: File not found: {audio_path}", file=sys.stderr)
                sys.exit(1)
        else:
            if args.output:
                audio_path = args.output.resolve()
            else:
                fd, tmp_name = tempfile.mkstemp(prefix="ableton-ear-", suffix=".wav")
                os.close(fd)
                tmp_file = Path(tmp_name)
                audio_path = tmp_file
            capture_live_audio(audio_path, args.duration, args.process, args.all)

        dsp_summary = "" if args.no_dsp else run_dsp_analysis(audio_path)
        if dsp_summary:
            print("\n--- DSP Analysis ---")
            print(dsp_summary)

        print(f"\n--- Listening with {args.model} ---")
        prompt = args.prompt if args.prompt is not None else DEFAULT_PROMPT
        critique = ask_gemini(audio_path, prompt, args.model, dsp_summary)
        print(critique)
    finally:
        if tmp_file and tmp_file.exists():
            tmp_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
