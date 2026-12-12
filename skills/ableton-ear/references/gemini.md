# Audition through Gemini

Use this helper only when the session is configured to send audio to Gemini. Run it from the skill folder with the dependencies in `scripts/requirements.txt` and a Gemini API key.

Pass the user's listening question as a single quoted `--prompt` argument. Replace the example question and path. Omit `--prompt` for general feedback.

```bash
python3 scripts/listen.py --file /path/to/capture.wav --prompt "Does the bass mask the kick?"
```

## Compare through Gemini

Compare the same passage in the user's order. Use 16-bit or 24-bit PCM WAVs with the same channel count and sample rate, within 0.25 seconds of each other in duration. Pass the user's goal with `--goal`.

The helper returns a JSON `verdict` and `reason`. For a requested Live edit, follow [step 5 of the edit procedure](edits.md) to verify whether to keep the change on `keep` or restore it on `revert`, `inconclusive` or failure.

```bash
python3 ./scripts/listen.py --compare /path/to/before.wav /path/to/after.wav \
  --goal "Give the kick more definition while preserving the bass weight."
```
