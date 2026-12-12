---
name: ableton-ear
description: Listen to Ableton Live playback or existing WAV files for feedback on a mix, timbre, groove, or arrangement. Compare two recordings or verify a requested edit in Live with Producer Pal.
---

# ableton-ear

For feedback, listen and report what you hear. Only make production changes when the user asks for an edit.

- **Existing WAVs** — skip Live setup. Resolve paths relative to the user's project before changing directories. For two files, use the user's order and compare the same phrase without changing either file.
- **Live playback** — [record the section](#audition-a-section), then listen. If Live is already playing the requested mix, capture it without changing transport or solos.
- **Requested Live edit** — [compare before and after](#run-an-ab-edit-loop) and restore a rejected change.

## Listen in Codex with GPT-6.3 Astra

For local setup, link the repository at `~/.agents/skills/ableton-ear` and select GPT-6.3 Astra in a Codex session with audio input. For example, “Listen to mix.wav. Does the bass cover the kick?” No separate API key is needed.

Use the `node_repl` tool. Substitute the absolute path to the folder containing this skill and the actual WAV paths. Run one of the two calls per audition.

```js
{
  const { emitWavs } = await import("/path/to/ableton-ear/scripts/codex.mjs")
  await emitWavs(nodeRepl, "/path/to/mix.wav")
  // For a comparison, use the following call instead.
  // await emitWavs(nodeRepl, "/path/to/before.wav", "/path/to/after.wav")
}
```

The helper uses `nodeRepl.emitAudio` to return each WAV to this session. If the tool runner wraps the result, forward each audio block in order with `audio(block)` when available. Never print the base64 data. For a comparison, listen to both clips in the same call, first A (before), then B (after).

If audio input is missing, the call fails, or fewer clips arrive than expected, tell the user what you couldn't hear. A path, text output or measurements alone cannot establish an audible improvement. Do not silently send the files to Gemini. In Antigravity, use `read_file` when it delivers audio. Use the [Gemini helper](#audition-through-gemini) for sessions set up to listen through Gemini.

## Give musical feedback

Answer the user's question first. Point to a timestamp or recurring phrase and explain the effect you hear. For example, listen for how an attack or tail shapes the timbre, where the bass lands against the kick, whether parts mask one another, or how a new layer changes the energy. For arrangement questions, include the transition in the recording. Limit conclusions to the passage you heard. If a change would help, suggest what to try and what to listen for on replay.

For optional measurements on 16-bit PCM WAVs, run `python3 ./scripts/analyze.py <wav-path>` from the skill folder. Distinguish peak, RMS, crest factor and six-band energy from listening impressions. If you only measured the file, say so.

## Audition a section

Recording Live requires macOS 14.2 or later and system audio recording permission for the host app. Run the shell commands below from the skill folder. If the recorder is missing or built for another CPU architecture, run `./build.sh` with Xcode Command Line Tools or Xcode.

[Connect Producer Pal](https://producer-pal.org/installation) to control playback, solos or edits. For “Listen to what's playing now,” go straight to step 3 and leave playback running.

1. **Choose what to audition** using Producer Pal. Save the transport, loop and solo settings you will change.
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
4. **Restore the audition settings.** Stop any playback you started with `ppal-playback(action="stop")`. Restore the transport, loop and solo settings you changed, including when recording fails.
5. **Listen to the recording.** In Codex, pass the printed WAV path to `emitWavs`. If the recording is silent, check playback and recording permission before assessing it.

## Run an A/B edit loop

A is the sound before the edit. B is the same passage after the edit. Before editing, confirm that the session can listen to two WAVs directly or is set up for the Gemini comparison below. In Codex, run `nodeRepl.write(typeof nodeRepl.emitAudio === "function")` in `node_repl` to check audio support. If neither route is available, explain the limitation and skip the edit. Run the restoration and cleanup in step 5 on every exit.

1. **Define the goal and save the state.** Choose one audible goal and one reversible track mixer or device parameter change. Read and save the original value and its stable Producer Pal target ID with `ppal-read-track` (include `mixer`) or `ppal-read-device` (include `params` and `param-values`, as supported). Use a parameter free of Arrangement automation and save the transport and solo settings you will change.
2. **Record A.** Play a short Arrangement loop containing the target material. Reuse a matching loop or read its original bounds and enabled state before changing it, using Producer Pal's Direct Live API when available. Start from the loop start and capture at least two complete passes so a late recorder start still captures the intended material. If you cannot read or reuse the loop, preserve the loop settings and start both takes from the same pre-roll position. Verify from audible cues that both takes contain the target phrase. Use the recorder command above with the chosen duration and save A as `before.wav` in a fresh temporary directory. Confirm it contains audible audio and stop the test playback before editing.
3. **Apply one candidate.** Use the matching `ppal-update-track` or `ppal-update-device` call, addressed by the saved ID. Read the target back and remember the value that actually landed. If the baseline value still holds, end that trial. Replay the same passage from the same start with the same solo settings and recording duration, then save the new audio as `after.wav`. Stop the test playback when the capture finishes.
4. **Compare the actual audio.** In Codex, pass `before.wav` and `after.wav` together to `emitWavs` in that order. For Gemini, use the comparison command below. Judge the same musical content against the goal, account for overall loudness, and listen for regressions. If either recording is missing, silent or from a different phrase, the comparison is inconclusive.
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
