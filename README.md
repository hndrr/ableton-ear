# ableton-ear

English · [日本語](docs/ja/README.md)

ableton-ear is an agent skill for listening to Ableton Live playback and local WAV files.\
Ask for feedback on the mix, timbre, groove or arrangement.

Connect [Producer Pal](https://producer-pal.org/) ([GitHub](https://github.com/adamjmurray/producer-pal)) to request edits in Live.\
The agent listens to the same passage before and after each change to check the result.

## Install

Run the [Skills CLI](https://github.com/vercel-labs/skills) in your project with Node.js 22.20 or later.

```sh
npx skills add hndrr/ableton-ear
```

Add `-g` to install across projects. Use `-a codex` or `-a antigravity` to choose an agent.

If you installed an older version manually, move the existing symlink or folder aside before installing.

## Usage

**For WAV files**, give the agent the paths. You can skip Live, Producer Pal and the recorder build.

- “Listen to `mix.wav`. Does the bass cover the kick?”
- “Compare `before.wav` and `after.wav`. Which vocal is easier to understand?”

**For Live playback**, play the section you want to check.\
Connect Producer Pal to [Codex](https://producer-pal.org/installation/chatgpt-app) or [Antigravity](https://producer-pal.org/installation/antigravity) to let the agent control playback, solo tracks or adjust the mix.

- “How does the groove change when the synth comes in?”
- “Lower the bass a little. Keep the change if the kick comes through without thinning out the mix.”

### Listening options

| Environment | How to listen |
| --- | --- |
| [Codex](https://developers.openai.com/codex/skills) | Select GPT-6.3 Astra in a session with `node_repl` audio input. No separate API key is needed. |
| [Antigravity](https://antigravity.google/docs/skills) | Invoke `/ableton-ear` in a session where `read_file` delivers audio. |
| [Gemini API](docs/cli.md#listen-through-gemini) | The bundled Python helper sends recordings to Gemini. Requires an API key. |

If direct audio input is unavailable, the agent tells you. It won't automatically send recordings to Gemini.

<details>
<summary>Long WAV files in Codex</summary>

The [Codex helper](skills/ableton-ear/scripts/codex.mjs) checks [Astra's audio input limits](https://developers.openai.com/api/docs/guides/audio-understanding) before passing audio to `nodeRepl.emitAudio`.

- 20 minutes of PCM per clip
- 50 MiB per encoded audio URL
- 64 MiB of WAV files per call

A session with earlier audio may have less room. Export a shorter excerpt if needed.

</details>

### Recording from Live

- Ableton Live on macOS 14.2 or later
- Xcode Command Line Tools or Xcode with a macOS 14.2 or later SDK
- System audio recording permission for the host app

The recorder builds automatically on first use.\
It uses [Core Audio Process Tap](https://developer.apple.com/documentation/CoreAudio/capturing-system-audio-with-core-audio-taps) without a virtual audio driver or an extra recording track in Live.

### How the agent checks a requested edit

The agent changes the mix only when you ask for an edit.

1. Save the original parameter value and record the baseline.
2. Check that the value still matches, then try one change with Producer Pal.
3. Verify the change, record the same passage again and compare both takes.
4. Keep a clear improvement. Otherwise, restore the original value only after verifying that the agent's own change is still in place.

If there's a conflict, the agent leaves the current value alone and reports it.\
It always restores the playback, loop and solo settings changed for auditioning.

[Full editing procedure](skills/ableton-ear/references/edits.md)

## Comparison with Producer Pal's audio skills

| Goal | What to use |
| --- | --- |
| Compare short passages while editing | `ableton-ear` captures Live's stereo output in real time as 16-bit PCM WAV |
| Render the entire arrangement as MP3 | [`ableton-export-audio`](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-export-audio/SKILL.md) |
| Send an audio file to Gemini for feedback | [`ableton-analyze-audio`](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-analyze-audio/SKILL.md) with an API key |
| Specify a bar range or deliver a 24-bit WAV | [Live's Export Audio/Video dialog](https://www.ableton.com/en/live-manual/12/managing-files-and-sets/#exporting-audio-and-video) |

You can install [Producer Pal's companion skills](https://producer-pal.org/guide/skills#companion-skills) alongside `ableton-ear`.

<details>
<summary>Recording versus rendering</summary>

`ableton-ear` records the requested duration in the background, independent of Live's UI language and keyboard shortcuts.

`ableton-export-audio` uses AppleScript to control Live 12's export dialog in the foreground. It requires macOS Accessibility permission, the English UI and default shortcuts.

Even a single track or Session clip renders at full arrangement length, which may include silence. Offline rendering can finish faster than playback. External hardware may require real-time rendering.

</details>

## Repository layout

The installable skill lives in [`skills/ableton-ear/`](skills/ableton-ear).

| Path | Purpose |
| --- | --- |
| [`SKILL.md`](skills/ableton-ear/SKILL.md) | Entry point for the agent |
| [`references/`](skills/ableton-ear/references) | Listening and editing procedures |
| [`scripts/`](skills/ableton-ear/scripts) | Recording, playback analysis and listening helpers |

[Check recording and analysis](docs/cli.md#check-recording-and-analysis) · [Set up Gemini](docs/cli.md#listen-through-gemini) · [Run the tests](docs/cli.md#run-the-tests)

## License

[MIT](LICENSE)
