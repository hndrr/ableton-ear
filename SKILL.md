---
name: ableton-ear
description: Capture stereo audio from Ableton Live on macOS and audition individual tracks or the master mix. Use with Producer Pal when arranging, designing sounds, or checking timbre, rhythm, and mix balance.
---

# ableton-ear (Listen to Ableton Live)

Never guess synth presets, drum timbres, or mix balance blind when working in Ableton Live. Use `ableton-ear` alongside Producer Pal to capture actual audio from `com.ableton.live` and **listen to it directly**.

## Prerequisites

- macOS 14.2 or later and Ableton Live
- Xcode Command Line Tools or Xcode to build the recorder
- Python 3 to run the optional DSP analysis
- macOS system audio recording permission for the app running the recorder

Run `./build.sh` from the folder containing this skill if `build/ableton-ear` is missing or was built for a different CPU architecture. Run the commands below from that same folder.

## Standard Listen-Verify Workflow (Antigravity Native — No API Key Needed)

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
5. **Listen and analyze**:
   - Use the WAV path printed in step 3 with `read_file` if it provides audio input in your Antigravity environment. If needed, ask the user to attach the WAV in Antigravity. Report when your assessment is based on measurements alone.
   - Run `python3 ./scripts/analyze.py <wav-path>` with that same path for peak, RMS, crest factor, and six-band spectral energy balance.
6. **Evaluate the mix**:
   - Check for muddiness (excess 150–400 Hz), harsh metallic/chiptune highs, Lo-Fi noise hiss, rhythm/groove clash against the vocal, or overpowered drums.
   - Fix any flaws you hear, re-capture to verify, and only then present the result.

## Standalone CLI Mode (Outside Antigravity)

With the dependencies from `requirements.txt` installed, run the following to send the audio to the Gemini API for review.

```bash
export GEMINI_API_KEY="your-api-key"
python3 ./scripts/listen.py --duration 6 --model gemini-4-hydrogen
```
