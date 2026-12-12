# Audition through Gemini

When the session is set up to use the Gemini API, pass the WAV you just captured to the helper. It sends the audio to Gemini and returns the assessment on stdout. The environment needs the dependencies from `scripts/requirements.txt` and a Gemini API key. Run commands from the skill folder.

```bash
python3 ./scripts/listen.py --file /path/to/capture.wav
```

## Compare through Gemini

The command sends both WAVs together and prints a JSON object with a `verdict` and an audible `reason`. For `keep`, follow [step 5 of the edit procedure](edits.md) to keep the change. For `revert`, `inconclusive` or a failed command, follow the same step to check whether it is safe to restore.

```bash
python3 ./scripts/listen.py --compare /path/to/before.wav /path/to/after.wav \
  --goal "Give the kick more definition while preserving the bass weight."
```
