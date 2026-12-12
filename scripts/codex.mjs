import { readFile } from "node:fs/promises";

async function readWav(path) {
  const wav = await readFile(path);
  if (wav.toString("latin1", 0, 4) !== "RIFF" || wav.toString("latin1", 8, 12) !== "WAVE") {
    throw new Error(`Expected a WAV recording: ${path}`);
  }
  if (wav.readUInt32LE(4) + 8 > wav.length) {
    throw new Error(`Truncated WAV recording: ${path}`);
  }
  return wav;
}

// Called inside Codex's node_repl. Keep the original channels, levels and sample rate.
export async function emitWavs(nodeRepl, ...paths) {
  if (typeof nodeRepl?.emitAudio !== "function") {
    throw new Error("Codex audio input is unavailable in this session (missing nodeRepl.emitAudio).");
  }
  if (paths.length !== 1 && paths.length !== 2) {
    throw new Error("Provide one WAV to audition or two WAVs in A, B order.");
  }

  // Read both files before emitting either. The REPL may group all text before the audio.
  const clips = await Promise.all(paths.map(readWav));
  if (clips.length === 2) {
    nodeRepl.write("First recording = A. Second recording = B.");
  }
  for (const clip of clips) {
    await nodeRepl.emitAudio(`data:audio/wav;base64,${clip.toString("base64")}`);
  }
}
