---
name: ableton-ear
description: Audition Ableton Live playback while editing with Producer Pal. Use when choosing or verifying changes to timbre, rhythm, arrangement, or mix balance. Captures stereo audio from individual tracks or the master mix on macOS.
---

# ableton-ear

Use the recorded audio to decide what to change in Ableton Live and to verify how your edits sound.

## Prerequisites

- macOS 14.2 or later and Ableton Live
- Producer Pal connected to Ableton Live. [Producer Pal installation guide](https://producer-pal.org/installation)
- Xcode Command Line Tools or Xcode to build the recorder
- Python 3 to run the optional DSP analysis
- macOS system audio recording permission for the app running the recorder

Run `./build.sh` from the folder containing this skill if `build/ableton-ear` is missing or was built for a different CPU architecture. Run the commands below from that same folder.

## Audition a section

1. **Choose what to audition** using Producer Pal. Record the prior solo settings before changing them.
   - Single track check: `ppal-update-track(path="t0", solo=true)` (or compare 2 tracks: solo Vocal + Track X)
   - Full mix check: ensure all tracks have `solo=false`
2. **Start playback** at the target section:
   - `ppal-playback(action="play-arrangement", startTime="21|1", loop=true, loopStart="21|1", loopEnd="29|1")`
3. **Capture 4–8 seconds of live audio** from Ableton Live:
   ```bash
   capture_dir="$(mktemp -d)"
   wav_path="$capture_dir/ableton_capture.wav"
   ./build/ableton-ear --duration 6 --output "$wav_path" && printf '%s\n' "$wav_path"
   ```
   Verify stdout reports non-silent audio (e.g., `peak=-2.1 dBFS, rms=-14.0 dBFS`).
4. **Stop playback & restore solo state**:
   - `ppal-playback(action="stop")`
   - Restore the prior solo settings for each track you changed, including when recording fails.
5. **Listen to the recording and check the requested detail.**
   - Pass the printed WAV path to an audio-capable tool. In Antigravity, use `read_file` when it provides audio input. Use the Gemini route below if it is set up for the session.
   - Run `python3 ./scripts/analyze.py <wav-path>` for peak, RMS, crest factor, and six-band spectral energy balance when those measurements help. If you can only run the measurements, say so in your assessment.
6. **Verify any edits.** Capture the same section again after making a change. Listen for the intended difference and report what you heard.

## Audition through Gemini

When the session is set up to use the Gemini API, pass the WAV you just captured to the helper. It sends the audio to Gemini and returns the assessment on stdout. The environment needs the dependencies from `requirements.txt` and a Gemini API key.

```bash
python3 ./scripts/listen.py --file /path/to/capture.wav
```
