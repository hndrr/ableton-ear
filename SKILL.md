---
name: ableton-ear
description: Listen to Ableton Live playback or existing WAV files for feedback on a mix, timbre, groove, or arrangement. Compare two recordings or verify a requested edit in Live with Producer Pal.
---

# ableton-ear

For feedback, listen and report what you hear. Only make production changes when the user asks for an edit.

- **Existing WAVs** — skip Live setup. Resolve paths relative to the user's project before changing directories. For two files, use the user's order and compare the same phrase without changing either file.
- **Live playback** — [record the section](#audition-a-section), then listen. If Live is already playing the requested mix, capture it without changing transport or solos.
- **Requested Live edit** — [compare before and after](#run-an-ab-edit-loop). Restore a rejected change only if you can verify it is still yours.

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

If a recording is too large, use a shorter excerpt covering the requested phrase. For comparisons, trim both clips to the same passage in new files and preserve the originals.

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

A is the sound before the edit. B is the same passage after the edit. Before editing, confirm that the session can listen to two WAVs directly or is set up for the Gemini comparison below. In Codex, run `nodeRepl.write(String(typeof nodeRepl.emitAudio === "function"))` in `node_repl` to check audio support. If neither route is available, explain the limitation and skip the edit. Run the restoration and cleanup in step 5 on every exit.

Tell the user which parameter you will try and ask them to leave it untouched until cleanup finishes. Each check and write is a separate operation. Both the trial and the restore can overwrite an edit made between the last check and the write. A later read cannot reveal an edit that was overwritten.

1. **Define the goal and save the state.** Choose one audible goal and one reversible track mixer or device parameter change. Read and save the original value and its stable Producer Pal target ID with `ppal-read-track` (include `mixer`) or `ppal-read-device` (include `params` and `param-values`, as supported). Use a parameter free of Arrangement automation and save the transport and solo settings you will change.
2. **Record A.** Play a short Arrangement loop containing the target material. Reuse a matching loop or read its original bounds and enabled state before changing it, using Producer Pal's Direct Live API when available. Start from the loop start and capture at least two complete passes so a late recorder start still captures the intended material. If you cannot read or reuse the loop, preserve the loop settings and start both takes from the same pre-roll position. Verify from audible cues that both takes contain the target phrase. Use the recorder command above with the chosen duration and save A as `before.wav` in a fresh temporary directory. Confirm it contains audible audio and stop the test playback before editing.
3. **Apply one candidate.**
   - Choose the exact candidate value. Immediately before writing, reread the saved parameter by ID. If the read fails or the value differs from the baseline, report the conflict and go to cleanup without writing.
   - Use `ppal-update-track` or `ppal-update-device` on that ID. Check that the write response confirms the requested value for that parameter. A missing value counts only when the [documented response for that version](https://producer-pal.org/guide/migration#write-results-say-less-in-2-4) unambiguously means the request succeeded as sent. A subsequent read alone cannot identify who made the change.
   - If the response does not confirm the write, tell the user which parameter (name and ID) may still have the unassessed candidate value. Report both the original and requested values, then go straight to cleanup without another write. Otherwise, read the parameter back by ID. If the read fails, skip B and go to step 5 to retry the read once for restoration. If the value is already at the baseline, go straight to cleanup. For any unexpected value, leave it untouched, report the conflict and go straight to cleanup. Never adopt it as the candidate.
   - Once confirmed, replay the same passage from the same start with the same solo settings and recording duration. Save `after.wav` and stop the test playback.
4. **Compare the actual audio.** In Codex, pass `before.wav` and `after.wav` together to `emitWavs` in that order. For Gemini, use the comparison command below. Judge the same musical content against the goal, account for overall loudness, and listen for regressions. If either recording is missing, silent or from a different phrase, the comparison is inconclusive.
5. **Keep or restore, then clean up.**
   - After a confirmed write, check the parameter by ID immediately before keeping or restoring it. If the read failed after the write in step 3 or fails here, end the trial and retry the failed read once. If the retry fails, leave the parameter untouched and report that you could not restore it and the candidate may still be active. If the value is back at the baseline, report that no restoration was needed. Leave any unexpected value untouched and report the conflict.
   - Proceed only if the latest read shows the confirmed candidate. Always restore the baseline after a retry, tie, regression, uncertain verdict, unusable capture or tool failure. Keep the candidate only for a clear audible improvement without a meaningful regression. To restore, use the same targeted update once, then read the value back and report any unverified restoration. This check cannot detect a concurrent edit overwritten during restoration.
   - On every exit, including conflicts, failure and successful edits, restore the transport, loop and solo settings changed for auditioning.

Repeat with a fresh baseline only if another candidate would help. Stop on a conflict or unverified restoration, when the goal is met or when there is no clear next edit. Report what you tried, what changed audibly and which settings you kept, restored or left untouched.

### Compare through Gemini

The command sends both WAVs together and prints a JSON object with a `verdict` and an audible `reason`. For `keep`, follow step 5 to keep the change. For `revert`, `inconclusive` or a failed command, follow the same step to check whether it is safe to restore.

```bash
python3 ./scripts/listen.py --compare /path/to/before.wav /path/to/after.wav \
  --goal "Give the kick more definition while preserving the bass weight."
```

## Audition through Gemini

When the session is set up to use the Gemini API, pass the WAV you just captured to the helper. It sends the audio to Gemini and returns the assessment on stdout. The environment needs the dependencies from `requirements.txt` and a Gemini API key.

```bash
python3 ./scripts/listen.py --file /path/to/capture.wav
```
