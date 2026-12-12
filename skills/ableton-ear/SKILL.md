---
name: ableton-ear
description: Listen to Ableton Live playback or existing WAV files for feedback on a mix, timbre, groove, or arrangement. Compare two recordings or verify a requested edit in Live with Producer Pal.
---

# ableton-ear

Listen before giving feedback. Only edit the Live Set when the user requests an edit.
Resolve input paths relative to the user's project before changing directories. Run commands from the folder containing this SKILL.md.

## Choose the source

- **Existing WAVs** — skip Live setup. For two files, compare the same phrase in the user's order and preserve both originals.
- **Live playback** — follow [Record Live](references/live.md). If the requested mix is already playing, leave the transport and solos alone.
- **Requested Live edit** — read [A/B editing](references/edits.md) before touching any settings. Verify that you can compare two recordings, try one reversible change, and restore audition settings on every exit. Revert a rejected edit only if you can verify the change is still yours.

## Listen to the audio

- **Codex** — use [GPT-6.3 Astra with node_repl](references/codex.md).
- **Antigravity** — use `read_file` when it delivers audio.
- **Gemini API** — use [the Gemini helper](references/gemini.md) only when the session is configured to send audio to Gemini. Pass the user's question with `--prompt` for one clip or the comparison goal with `--goal` for two. Never switch to an external service silently.

For oversized recordings, use shorter excerpts in new files. Trim both sides of a comparison to the same passage.
If audio input is missing, a call fails or a clip is missing, tell the user what you couldn't hear. A file path or measurements alone cannot establish an audible improvement.

## Give musical feedback

Answer the user's question first. Point to a timestamp or recurring phrase and explain the effect you hear. For example, listen for how an attack or tail shapes the timbre, where the bass lands against the kick, whether parts mask one another, or how a new layer changes the energy. For arrangement questions, include the transition in the recording. Limit conclusions to the passage you heard. If a change would help, suggest what to try and what to listen for on replay.

For optional measurements on 16-bit or 24-bit PCM WAVs, run `python3 ./scripts/analyze.py <wav-path>` from the skill folder. Distinguish peak, RMS, crest factor and six-band energy from listening impressions. If you only measured the file, say so.
