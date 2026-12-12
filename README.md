# ableton-ear

English · [日本語](docs/ja/README.md)

ableton-ear lets an agent listen to Ableton Live playback or WAV files and give feedback on the mix, timbre, groove and arrangement. In Codex, GPT-6.3 Astra can listen directly without a separate API key. For edits in Live, the agent can use [Producer Pal](https://producer-pal.org/) to try a change and check how it sounds. [Producer Pal on GitHub](https://github.com/adamjmurray/producer-pal)

## Listen with GPT-6.3 Astra in Codex

From the repository root, link this checkout into your [Codex skills folder](https://developers.openai.com/codex/skills). Keep the checkout in place while using the skill.

```sh
(
  skill_dir="$HOME/.agents/skills/ableton-ear"
  if [ ! -f SKILL.md ] || [ ! -f scripts/codex.mjs ]; then
    echo "Run this from the updated ableton-ear repository root." >&2
    exit 1
  elif [ "$skill_dir" -ef "$PWD" ]; then
    echo "This checkout is already installed."
  elif [ -L "$skill_dir" ] || [ -e "$skill_dir" ]; then
    ls -ld "$skill_dir" >&2
    echo "Move the existing entry aside before installing this checkout." >&2
    exit 1
  else
    mkdir -p "$HOME/.agents/skills" && ln -s "$PWD" "$skill_dir"
  fi
)
```

If the installer shows an old or broken link, move the link itself to a backup location outside the skills folder and rerun the block. If it shows a regular file or directory, check for local changes and back it up before moving it.

Select GPT-6.3 Astra in a Codex session with `node_repl` audio input. Try one of these requests.

- “Listen to `mix.wav`. Does the bass cover the kick? Where do you hear it?”
- “Listen to what's playing in Live. How does the groove change when the synth comes in?”
- “Compare `before.wav` and `after.wav`. Is the vocal clearer in the second mix?”
- “Lower the bass a little in Live. Keep the change only if the kick comes through more clearly without thinning out the mix.”

**For existing WAVs**, give Codex the file paths. This works without Live, Producer Pal, a Swift build or Python packages. The [skill](SKILL.md#listen-in-codex-with-gpt-63-astra) passes the WAVs into the current session with `nodeRepl.emitAudio`. If audio input is unavailable, the agent tells you. It won't automatically send your recordings to Gemini.

For long recordings, export the passage you want to hear. The helper uses [Astra's audio input limits](https://developers.openai.com/api/docs/guides/audio-understanding) as local checks. It allows up to 20 minutes of PCM per clip, 50 MiB per encoded audio URL and 64 MiB of WAV files per call. A session with earlier audio may have less room.

**For Live playback**, use macOS 14.2 or later, build the recorder with `./build.sh` (Xcode Command Line Tools or Xcode), and allow system audio recording when prompted. You can play the section yourself. To let Codex choose the section, solo a track or edit the mix, [connect Producer Pal to Codex](https://producer-pal.org/installation/chatgpt-app).

## How the agent checks a requested edit

An A/B comparison means listening to the same passage before (A) and after (B) an edit. A request for feedback alone leaves the mix untouched.

1. Use Producer Pal to select the tracks and section to audition, then start playback.
2. Capture the baseline as a WAV file and note the original value of the setting you want to try.
3. Check that the original value still holds, apply one change with Producer Pal, verify it and capture the same passage again.
4. Keep the change if the audio clearly improves. Otherwise restore the original value only if the agent can verify its change is still in place. On a conflict, leave the parameter untouched and report it. Always restore the playback, loop and solo settings used for auditioning, even when keeping the edit. [Agent instructions](SKILL.md#run-an-ab-edit-loop)

The recorder uses macOS Core Audio Process Tap. It captures Live's audio without a virtual audio driver or changes to the Live Set for recording. [Apple's Core Audio Tap documentation](https://developer.apple.com/documentation/CoreAudio/capturing-system-audio-with-core-audio-taps)

## Comparison with Producer Pal's audio skills

Producer Pal provides two companion skills for this workflow. `ableton-export-audio` renders audio from Live. `ableton-analyze-audio` sends an existing audio file to Gemini for feedback. [Official export skill](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-export-audio/SKILL.md) · [Official analysis skill](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-analyze-audio/SKILL.md)

| | `ableton-ear` | Producer Pal export and analysis skills |
| --- | --- | --- |
| Audio capture | Uses Core Audio Process Tap to record Live's stereo output in real time as 16-bit PCM WAV. | Uses AppleScript to control the Export Audio/Video dialog in Live 12 and render an MP3. |
| Range and time | Captures the current playback for the requested duration. A six-second check takes about six seconds of playback. | Renders the full arrangement length, even for a single track or Session clip. The MP3 can include silence. Offline rendering can finish faster than playback. |
| UI and permissions | Uses macOS system audio recording permission. Capture runs in the background, independent of Live's UI language and keyboard shortcuts. | Uses macOS Accessibility permission. Live stays in the foreground, and the script assumes the English UI and default shortcuts. |
| Listening and measurements | Codex with GPT-6.3 Astra and Antigravity with audio-capable `read_file` can listen directly. Peak, RMS, crest factor and six-band energy are measured locally. The optional `listen.py` uses the Gemini API. | Export needs no API key. The analysis skill uses a Gemini API key to send the file and get qualitative feedback. |

- **Check a sound during editing.** Use `ableton-ear` to capture a few seconds of a soloed track or the mix, then repeat the check after an edit.
- **Render a whole-arrangement MP3 for review.** Use `ableton-export-audio`. Use `ableton-analyze-audio` if you want Gemini feedback on the rendered file.
- **Deliver a WAV with a precise bar range or a specific bit depth such as 24-bit.** Use Live's Export Audio/Video dialog to set the render start, length, and PCM format. Rendering time depends on the Set, and routing through external hardware can require real-time rendering. [Ableton Live export manual](https://www.ableton.com/en/live-manual/12/managing-files-and-sets/#exporting-audio-and-video)

You can install both Producer Pal audio skills alongside `ableton-ear` using Producer Pal's `producer-pal-all-skills.zip`. [Producer Pal companion skills and download](https://producer-pal.org/guide/skills#companion-skills)

## Set up Antigravity

Recording requires macOS 14.2 or later and Ableton Live. Building the recorder requires Xcode Command Line Tools or Xcode with a macOS 14.2 or later SDK. Use Python 3.11 or later for the Python examples.

Connect Producer Pal to Antigravity first. Its guide covers the Ableton Live requirements and connection steps. [Producer Pal setup for Antigravity](https://producer-pal.org/installation/antigravity)

Run these commands from the repository root to install ableton-ear as a global Antigravity skill. [Antigravity skill locations](https://antigravity.google/docs/skills)

```sh
skill_dir="$HOME/.gemini/config/skills/ableton-ear"
mkdir -p "$skill_dir/src" "$skill_dir/scripts"
cp SKILL.md build.sh requirements.txt LICENSE "$skill_dir/"
cp src/Info.plist src/main.swift "$skill_dir/src/"
cp scripts/analyze.py scripts/listen.py "$skill_dir/scripts/"
(cd "$skill_dir" && ./build.sh)
```

In Antigravity, invoke `/ableton-ear` or ask the agent to verify how its Producer Pal edits sound. When the session supports WAV input, the agent can listen to the recording directly. [Agent instructions](SKILL.md)

## Audition through Gemini

In a session configured to use the Gemini API, `scripts/listen.py` sends the audio to Gemini and returns the assessment to the agent on stdout. Install the Python dependencies and set the API key in the agent's environment.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export GEMINI_API_KEY="YOUR_API_KEY"
```

While Live is playing, the agent can capture and audition a section in one command.

```sh
python3 ./scripts/listen.py --duration 6
```

Use `--file` with an existing WAV or MP3. This mode runs without building the Swift recorder. The default assessment is in English. Use `--prompt` to supply your own instructions, including the response language.

```sh
python3 ./scripts/listen.py --file ./capture.wav --prompt "Check the timing and level balance between the drums and vocals."
```

The default model is `gemini-4-hydrogen`. Use `--model` to select another model and `--output` to save a WAV when capturing live audio. [Gemini audio input guide](https://aistudio.google.com/docs/audio)

Recording options (`--duration`, `--output`, `--process`, `--all`) cannot be used with `--file` or `--compare`. For a single clip, the helper prints any available DSP measurements before requesting an assessment, so you can still see them if the request fails.

For an A/B comparison, send two captures of the same passage and name the audible goal. The helper prints a JSON verdict. The agent follows the [same checks](SKILL.md#run-an-ab-edit-loop) before keeping the change on `keep` or restoring the saved value on `revert`, `inconclusive` or a comparison error.

```sh
python3 ./scripts/listen.py --compare ./before.wav ./after.wav \
  --goal "Make the kick more defined without losing bass weight."
```

For both listening modes the helper sets [`store=False`](https://aistudio.google.com/docs/interactions-overview#data-storage-retention) to disable Gemini interaction history and sets a 180-second timeout on the assessment request.

For large inputs the helper uploads recordings to the Gemini Files API. It polls for `ACTIVE` for up to 60 seconds per file, retrying temporary HTTP errors within that window. It accepts the last poll's result even if it arrives just after the deadline. If processing fails or times out, the helper skips the assessment.

The helper requests deletion of all uploads even on failure. It sets HTTP timeouts of 120 seconds per upload request and 15 seconds per deletion request. If deletion fails, check the warning on stderr for the file name.

## Run the tests

From the repository root, run both suites with Python 3.11+ and Node.js 22+. They use temporary recordings and mock the external services. No Live installation or API key is needed.

```sh
python3 -m unittest
node --test
```

## Check recording and analysis

Run these commands from the repository root to check the recording and analysis tools before integrating them with an agent. Run `xcode-select --install` first if you need the command-line tools.

```sh
./build.sh
./build/ableton-ear --list
# Run while Live is playing
./build/ableton-ear --duration 6 --output capture.wav
python3 ./scripts/analyze.py capture.wav
```

Use a new filename for the recording. If macOS prompts for system audio recording permission, grant it to the app running the recorder. If the WAV is silent, check that permission and confirm Live is playing. Playback remains audible through your speakers or headphones while recording.

Use `--process` with part of a bundle ID to capture another app, or `--all` to capture system-wide audio. `analyze.py` reports peak, RMS, crest factor, and the energy balance across six frequency bands for 16-bit PCM WAV files.

## Repository layout

- `src/` contains the Swift recorder and its audio recording permission description.
- `scripts/` contains the Codex audio helper (`codex.mjs`), local WAV analyzer (`analyze.py`) and Gemini helper (`listen.py`).
- `build/` is generated by the build and contains the macOS executable `ableton-ear`.

## License

MIT. [License text](LICENSE)
