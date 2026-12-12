# Record Live

Recording Live requires macOS 14.2 or later and system audio recording permission for the host app. Run the shell commands below from the skill folder. The first run builds the recorder with Xcode Command Line Tools or Xcode. Before starting timed playback, run `bash scripts/record.sh --list` to finish the build and check for Live.

[Connect Producer Pal](https://producer-pal.org/installation) to control playback, solos or edits. For “Listen to what's playing now,” go straight to step 3 and leave playback running.

1. **Choose what to audition** using Producer Pal. Save the transport, loop and solo settings you will change.
   - Single track check: `ppal-update-track(path="t0", solo=true)` (or compare 2 tracks: solo Vocal + Track X)
   - Full mix check: ensure all tracks have `solo=false`
2. **Start playback** at the target section:
   - `ppal-playback(action="play-arrangement", startTime="21|1", loop=true, loopStart="21|1", loopEnd="29|1")`
3. **Capture the passage.** For a quick listen, 4–8 seconds is usually enough. For [A/B edits](edits.md), replace the example duration with the time needed for two full loops plus a margin for startup.
   ```bash
   capture_dir="$(mktemp -d)"
   wav_path="$capture_dir/ableton_capture.wav"
   bash scripts/record.sh --duration 6 --output "$wav_path" && printf '%s\n' "$wav_path"
   ```
   Verify stdout reports non-silent audio (e.g., `peak=-2.1 dBFS, rms=-14.0 dBFS`).
4. **Restore the audition settings.** Stop any playback you started with `ppal-playback(action="stop")`. Restore the transport, loop and solo settings you changed, including when recording fails.
5. **Listen to the recording.** Use the [configured listening method](../SKILL.md#listen-to-the-audio) with the printed WAV path. If the recording is silent, check playback and recording permission before assessing it.
