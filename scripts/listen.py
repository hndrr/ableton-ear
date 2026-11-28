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
import mimetypes
import os
import subprocess
import sys
import tempfile
from pathlib import Path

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


def ask_gemini(audio_path: Path, prompt: str, model: str, dsp_summary: str) -> str:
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

    audio_bytes = audio_path.read_bytes()
    mime_type = guess_mime_type(audio_path)

    full_prompt = prompt
    if dsp_summary:
        full_prompt = f"{prompt}\n\n[DSP measurements]\n{dsp_summary}"

    client = genai.Client()

    # Inline audio supports up to 20 MB; use Files API for larger files.
    if len(audio_bytes) <= 18 * 1024 * 1024:
        audio_block = {
            "type": "audio",
            "data": base64.b64encode(audio_bytes).decode("utf-8"),
            "mime_type": mime_type,
        }
    else:
        uploaded = client.files.upload(file=str(audio_path))
        audio_block = {
            "type": "audio",
            "uri": uploaded.uri,
            "mime_type": uploaded.mime_type or mime_type,
        }

    interaction = client.interactions.create(
        model=model,
        input=[
            {"type": "text", "text": full_prompt},
            audio_block,
        ],
    )
    return interaction.output_text or ""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Capture Ableton Live audio and let Gemini actually listen and critique it."
    )
    parser.add_argument("--file", "-f", type=Path, help="Analyze an existing audio file instead of recording live")
    parser.add_argument("--duration", "-d", type=float, default=6.0, help="Recording duration in seconds (default: 6.0)")
    parser.add_argument("--output", "-o", type=Path, help="Save captured WAV to this path (implies keeping the file)")
    parser.add_argument("--process", "-p", default="ableton", help="Audio process bundle substring (default: ableton)")
    parser.add_argument("--all", action="store_true", help="Capture all system audio instead of only Ableton Live")
    parser.add_argument("--model", "-m", default="gemini-4-hydrogen", help="Gemini model (default: gemini-4-hydrogen)")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT, help="Custom listening/critique prompt")
    parser.add_argument("--no-dsp", action="store_true", help="Skip analyze.py DSP stats")
    args = parser.parse_args()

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
        critique = ask_gemini(audio_path, args.prompt, args.model, dsp_summary)
        print(critique)
    finally:
        if tmp_file and tmp_file.exists():
            tmp_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
