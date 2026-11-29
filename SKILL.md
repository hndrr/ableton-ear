---
name: ableton-ear
description: Audition Ableton Live playback while editing with Producer Pal. Use to compare before and after audio, keep changes that audibly improve the stated goal, and restore rejected changes. Captures stereo audio from individual tracks or the master mix on macOS.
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

## Run an A/B edit loop

Use this workflow when the user asks you to improve a sound or verify a proposed change in Live. Before editing, confirm that this session can listen to two WAVs directly or that the Gemini comparison below is configured. Run the restoration and cleanup in step 5 on every exit.

1. **Define the goal and save the state.** Choose one audible goal and one reversible track mixer or device parameter change. Read and save the original value and its stable Producer Pal target ID with `ppal-read-track` (include `mixer`) or `ppal-read-device` (include `params` and `param-values`, as supported). Use a parameter free of Arrangement automation and save the transport and solo settings you will change.
2. **Record A.** Play a short Arrangement loop containing the target material. Reuse a matching loop or read its original bounds and enabled state before changing it, using Producer Pal's Direct Live API when available. Start from the loop start and capture at least two complete passes so a late recorder start still captures the intended material. If you cannot read or reuse the loop, preserve the loop settings and start both takes from the same pre-roll position. Verify from audible cues that both takes contain the target phrase. Use the recorder command above with the chosen duration and save A as `before.wav` in a fresh temporary directory. Confirm it contains audible audio and stop the test playback before editing.
3. **Apply one candidate.** Use the matching `ppal-update-track` or `ppal-update-device` call, addressed by the saved ID. Read the target back and remember the value that actually landed. If the baseline value still holds, end that trial. Replay the same passage from the same start with the same solo settings and recording duration, then save the new audio as `after.wav`. Stop the test playback when the capture finishes.
4. **Compare the actual audio.** Listen to both WAVs against the original goal in the same comparison. If comparing directly, weigh the same musical content, account for level differences, and look for any regression. Use the Gemini command below if needed. Similar settings or favorable DSP numbers alone are insufficient to keep a candidate.
5. **Keep or restore.** Read the target again before acting on the verdict. Keep the candidate only when the audio clearly improved the goal without a meaningful regression. For a tie, regression, unusable capture, uncertain verdict, or tool failure after the edit, restore the saved value with the same targeted Producer Pal update and verify it with a read. If it is already at the baseline, it needs no write. If another edit changed the target after the candidate was read, preserve that value and report the conflict. On an unclear write outcome, use the readback to establish whether your candidate landed before restoring. Report any restoration you cannot verify. Restore the transport and solo settings changed for auditioning, including on failure.

Repeat with a fresh baseline if another candidate would help. Stop when the goal is met or the comparison gives no clear next edit. Report what was tried, what changed audibly, and whether you kept or restored the change.

### Compare through Gemini

The command sends both WAVs together and prints a JSON object with a `verdict` and an audible `reason`. `keep` supports keeping the change. `revert`, `inconclusive`, or a failed command require the restore step.

```bash
python3 ./scripts/listen.py --compare /path/to/before.wav /path/to/after.wav \
  --goal "Give the kick more definition while preserving the bass weight."
```

## Audition through Gemini

When the session is set up to use the Gemini API, pass the WAV you just captured to the helper. It sends the audio to Gemini and returns the assessment on stdout. The environment needs the dependencies from `requirements.txt` and a Gemini API key.

```bash
python3 ./scripts/listen.py --file /path/to/capture.wav
```
