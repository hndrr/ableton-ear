# Listen in Codex with GPT-6.3 Astra

Use a session with audio input. No separate API key is required.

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
