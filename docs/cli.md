# Bundled tools

[README](../README.md) · [日本語](ja/cli.md)

## Listen through Gemini

Use Python 3.11 or later and run the commands from the skill folder.

- Project install — `.agents/skills/ableton-ear/`
- Global install — `~/.agents/skills/ableton-ear/`
- Repository checkout — `skills/ableton-ear/`

```sh
python3 -m venv ~/.venvs/ableton-ear
source ~/.venvs/ableton-ear/bin/activate
python3 -m pip install -r scripts/requirements.txt
export GEMINI_API_KEY="YOUR_API_KEY"
```

Make sure the agent has access to this Python environment and the API key.

```sh
# Before playback, let the first build finish and check that Live is listed
bash scripts/record.sh --list

# Start playback in Live, then record six seconds
python3 scripts/listen.py --duration 6 --prompt "Does the bass mask the kick?"

# Listen to a WAV or MP3
python3 scripts/listen.py --file /path/to/mix.wav --prompt "Check the balance between drums and vocals."

# Compare the same passage before and after an edit
python3 scripts/listen.py --compare /path/to/before.wav /path/to/after.wav \
  --goal "Make the kick more defined without losing bass weight."
```

### Options and comparison results

- `--model` selects a model. The default is `gemini-4-hydrogen`.
- `--prompt` specifies a question or response language. The default assessment is in English.
- `--output` saves the recording as a WAV. Recording options (`--duration`, `--output`, `--process`, `--all`) cannot be used with `--file` or `--compare`.
- For a single clip, the helper prints available DSP measurements before requesting feedback. They remain visible if the API call fails.

Compare two 16-bit or 24-bit PCM WAVs with matching channel counts and sample rates. Their durations must be within 0.25 seconds.\
`--compare` returns a JSON verdict and reason. The agent follows the [editing procedure](../skills/ableton-ear/references/edits.md) to keep a change on `keep` or try to restore the original on `revert`, `inconclusive` or a comparison error.

### Audio handling

The [Gemini API](https://aistudio.google.com/docs/audio) helper sets [`store=False`](https://aistudio.google.com/docs/interactions-overview#data-storage-retention) to disable interaction history.\
For large recordings it uses the Files API and requests deletion of every upload, even when assessment fails.

### Timeouts and deletion failures

Requests time out after 180 seconds for assessment, 120 seconds for upload and 15 seconds for deletion.\
If deletion fails, the warning on stderr identifies the file.

The helper polls for `ACTIVE` for up to 60 seconds per file, retrying temporary HTTP errors during that window. It accepts the last poll's result even if it arrives after the deadline. If processing fails or times out, the helper skips assessment.

## Check recording and analysis

Check the [recording requirements](../README.md#recording-from-live) and run the commands from the repository root.\
Install the command-line tools with `xcode-select --install` if needed.

The first run builds the recorder in `~/Library/Caches/ableton-ear/` or `$XDG_CACHE_HOME/ableton-ear/` if set. A successful build cleans up stale binaries and temporary build files for the same CPU architecture.

Choose a new output filename. The recorder overwrites an existing file.

```sh
bash skills/ableton-ear/scripts/record.sh --list
# Wait for the build to finish, then start playback in Live
bash skills/ableton-ear/scripts/record.sh --duration 6 --output capture.wav
python3 skills/ableton-ear/scripts/analyze.py capture.wav
```

Playback remains audible while recording. If the WAV is silent, check recording permission and playback in Live.\
Use `--process` with part of a bundle ID to capture another app or `--all` for system-wide audio.

`analyze.py` measures peak, RMS, crest factor and energy across six frequency bands locally for 16-bit and 24-bit PCM WAVs.

## Run the tests

Run both suites from the repository root with Python 3.11+ and Node.js 22+. No Live installation or API key is needed.

```sh
python3 -m unittest
node --test
```
