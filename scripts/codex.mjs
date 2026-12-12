import { readFile, stat } from "node:fs/promises";

// Use Astra's documented audio input budgets as local limits. The active
// session may have less room if it already contains audio.
const WAV_PREFIX = "data:audio/wav;base64,";
const MAX_URL_BYTES = 50 * 1024 * 1024;
const MAX_TOTAL_BYTES = 64 * 1024 * 1024;
const MAX_SECONDS = 20 * 60;
const UNKNOWN_SIZE = 0xffffffff;

function checkSizes(sizes) {
  if (sizes.some(bytes => WAV_PREFIX.length + 4 * Math.ceil(bytes / 3) > MAX_URL_BYTES)) {
    throw new Error("WAV exceeds the 50 MiB audio URL budget. Export a shorter excerpt.");
  }
  if (sizes.reduce((total, bytes) => total + bytes, 0) > MAX_TOTAL_BYTES) {
    throw new Error("WAVs exceed the combined 64 MiB budget. Export shorter matching excerpts.");
  }
}

function checkSamples(wav, start, end, format, path) {
  if (start === end) throw new Error(`Empty WAV recording: ${path}`);
  if (!format) throw new Error(`Missing WAV format: ${path}`);
  const { encoding, rate, frameSize, bits } = format;
  // Block alignment describes a single sample frame for PCM and IEEE float.
  if (encoding !== 1 && encoding !== 3) return;
  if (!rate || !frameSize || (end - start) % frameSize !== 0) {
    throw new Error(`Invalid or truncated WAV frames: ${path}`);
  }
  if ((end - start) / frameSize > MAX_SECONDS * rate) {
    throw new Error(`WAV exceeds 20 minutes. Export a shorter excerpt: ${path}`);
  }
  if (encoding === 3) {
    // IEEE float has two encodings for zero. Compare samples numerically.
    const width = bits / 8;
    if ((bits !== 32 && bits !== 64) || frameSize % width !== 0) {
      throw new Error(`Invalid float WAV format: ${path}`);
    }
    for (let offset = start; offset < end; offset += width) {
      const sample = bits === 32 ? wav.readFloatLE(offset) : wav.readDoubleLE(offset);
      if (sample !== 0) return;
    }
  } else {
    const silence = bits === 8 ? 128 : 0;
    if (wav.subarray(start, end).some(byte => byte !== silence)) return;
  }
  throw new Error(`Silent WAV recording: ${path}`);
}

async function readWav(path) {
  const wav = await readFile(path);
  if (wav.toString("latin1", 0, 4) !== "RIFF" || wav.toString("latin1", 8, 12) !== "WAVE") {
    throw new Error(`Expected a WAV recording: ${path}`);
  }
  // A pipe writer cannot seek back to fill in RIFF and data lengths.
  const size = wav.readUInt32LE(4);
  // Some writers include the eight-byte RIFF header in the declared size.
  // Still require each chunk, in particular the complete data chunk, to fit.
  const unknownSize = size === 0 || size === UNKNOWN_SIZE;
  const limit = unknownSize ? wav.length : Math.min(size + 8, wav.length);

  let format;
  for (let offset = 12; offset + 8 <= limit;) {
    const id = wav.toString("latin1", offset, offset + 4);
    const length = wav.readUInt32LE(offset + 4);
    const start = offset + 8;
    const end = id === "data" && length === UNKNOWN_SIZE ? limit : start + length;
    if (end > limit) throw new Error(`Truncated WAV chunk: ${path}`);
    if (id === "fmt " && length >= 16) {
      const tag = wav.readUInt16LE(start);
      format = {
        // WAVE_FORMAT_EXTENSIBLE stores the subformat GUID after 24 bytes.
        encoding: tag === 0xfffe && length >= 40 ? wav.readUInt16LE(start + 24) : tag,
        rate: wav.readUInt32LE(start + 4),
        frameSize: wav.readUInt16LE(start + 12),
        bits: wav.readUInt16LE(start + 14),
      };
    } else if (id === "data") {
      if (!unknownSize && size + 8 > wav.length && length === UNKNOWN_SIZE) {
        throw new Error(`Truncated WAV recording: ${path}`);
      }
      checkSamples(wav, start, end, format, path);
      // Repair lengths only in the in-memory copy sent to the audio decoder.
      if (size !== limit - 8) wav.writeUInt32LE(limit - 8, 4);
      if (length === UNKNOWN_SIZE) wav.writeUInt32LE(end - start, offset + 4);
      return wav;
    }
    offset = end + (length % 2); // RIFF chunks are padded to even offsets.
  }
  throw new Error(`Missing WAV audio data: ${path}`);
}

// Called inside Codex's node_repl. Keep the original channels, levels and sample rate.
export async function emitWavs(nodeRepl, ...paths) {
  if (typeof nodeRepl?.emitAudio !== "function") {
    throw new Error("Codex audio input is unavailable in this session (missing nodeRepl.emitAudio).");
  }
  if (paths.length !== 1 && paths.length !== 2) {
    throw new Error("Provide one WAV to audition or two WAVs in A, B order.");
  }

  checkSizes(await Promise.all(paths.map(async path => (await stat(path)).size)));
  // Read both files before emitting either and recheck sizes in case a file changed.
  const clips = await Promise.all(paths.map(readWav));
  checkSizes(clips.map(clip => clip.length));
  if (clips.length === 2) {
    // The REPL may group all text before the audio.
    nodeRepl.write("First recording = A. Second recording = B.");
  }
  for (const clip of clips) {
    await nodeRepl.emitAudio(WAV_PREFIX + clip.toString("base64"));
  }
}
