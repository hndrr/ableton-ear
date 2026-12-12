import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, truncate, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

import { emitWavs } from "../skills/ableton-ear/scripts/codex.mjs";

// One stereo frame of 16-bit PCM at 48 kHz.
const first = Buffer.from("UklGRigAAABXQVZFZm10IBAAAAABAAIAgLsAAADuAgAEABAAZGF0YQQAAADoAxj8", "base64");
const second = Buffer.from(first);
second.writeInt16LE(2000, 44);

async function setup(t) {
  const dir = await mkdtemp(join(tmpdir(), "ableton-ear-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const a = join(dir, "mix A.wav");
  const b = join(dir, "mix B.wav");
  await writeFile(a, first);
  await writeFile(b, second);
  const audio = [];
  const repl = {
    write: t.mock.fn(),
    async emitAudio(url) {
      assert.match(url, /^data:audio\/wav;base64,/);
      audio.push(Buffer.from(url.split(",")[1], "base64"));
    },
  };
  return { a, b, audio, repl };
}

test("passes the original WAV to Codex as audio", async (t) => {
  const { a, audio, repl } = await setup(t);
  await emitWavs(repl, a);
  assert.deepEqual(audio, [first]);
});

test("accepts pipe WAVs with unknown lengths and padded metadata without altering audio", async (t) => {
  const { a, b, audio, repl } = await setup(t);
  const junk = Buffer.from("4a554e4b010000004100", "hex"); // JUNK, one byte and padding
  const piped = Buffer.concat([first.subarray(0, 36), junk, first.subarray(36)]);
  piped.writeUInt32LE(0xffffffff, 4);
  piped.writeUInt32LE(0xffffffff, 40 + junk.length);
  const zeroSize = Buffer.from(second);
  zeroSize.writeUInt32LE(0, 4);
  await writeFile(a, piped);
  await writeFile(b, zeroSize);
  await emitWavs(repl, a, b);
  const finalized = Buffer.from(piped);
  finalized.writeUInt32LE(piped.length - 8, 4);
  finalized.writeUInt32LE(4, 40 + junk.length);
  assert.deepEqual(audio, [finalized, second]);
  assert.deepEqual(await readFile(a), piped);
  assert.deepEqual(await readFile(b), zeroSize);
});

test("repairs a RIFF size that includes the header only when all audio is present", async (t) => {
  const { a, b, audio, repl } = await setup(t);
  const wav = Buffer.from(second);
  wav.writeUInt32LE(wav.length, 4);
  await writeFile(b, wav.subarray(0, -1));
  await assert.rejects(emitWavs(repl, a, b), /Truncated WAV/);
  const unknownData = Buffer.from(wav);
  unknownData.writeUInt32LE(0xffffffff, 40);
  await writeFile(b, unknownData);
  await assert.rejects(emitWavs(repl, a, b), /Truncated WAV/);
  assert.deepEqual(audio, []);
  await writeFile(b, wav);
  await emitWavs(repl, b);
  assert.deepEqual(audio, [second]);
  assert.deepEqual(await readFile(b), wav);
});

test("unknown RIFF size does not excuse missing, truncated, empty or silent audio", async (t) => {
  const { a, b, audio, repl } = await setup(t);
  const wav = Buffer.from(second);
  wav.writeUInt32LE(0xffffffff, 4);
  await writeFile(b, wav.subarray(0, 36));
  await assert.rejects(emitWavs(repl, a, b), /Missing WAV audio data/);
  await writeFile(b, wav.subarray(0, -1));
  await assert.rejects(emitWavs(repl, a, b), /Truncated WAV/);
  wav.writeUInt32LE(0, 40);
  await writeFile(b, wav.subarray(0, 44));
  await assert.rejects(emitWavs(repl, a, b), /Empty WAV/);
  wav.writeUInt32LE(0xffffffff, 40);
  await writeFile(b, wav.subarray(0, -1));
  await assert.rejects(emitWavs(repl, a, b), /truncated WAV frames/);
  wav.fill(0, 44);
  await writeFile(b, wav);
  await assert.rejects(emitWavs(repl, a, b), /Silent WAV/);
  assert.deepEqual(audio, []);
});

test("recognizes unsigned 8-bit PCM silence without rejecting a non-silent sample", async (t) => {
  const { a, audio, repl } = await setup(t);
  const wav = Buffer.from(first);
  wav.writeUInt32LE(96000, 28);
  wav.writeUInt16LE(2, 32);
  wav.writeUInt16LE(8, 34);
  wav.fill(128, 44);
  await writeFile(a, wav);
  await assert.rejects(emitWavs(repl, a), /Silent WAV/);
  wav[44] = 0;
  await writeFile(a, wav);
  await emitWavs(repl, a);
  assert.deepEqual(audio, [wav]);
});

for (const bits of [32, 64]) {
  test(`treats both signs of zero as silence in float${bits} WAVs`, async (t) => {
    const { a, b, audio, repl } = await setup(t);
    const frameSize = 2 * (bits / 8);
    const wav = Buffer.concat([first.subarray(0, 44), Buffer.alloc(frameSize)]);
    wav.writeUInt32LE(wav.length - 8, 4);
    wav.writeUInt16LE(3, 20); // IEEE float, stereo
    wav.writeUInt32LE(48000 * frameSize, 28);
    wav.writeUInt16LE(frameSize, 32);
    wav.writeUInt16LE(bits, 34);
    wav.writeUInt32LE(frameSize, 40);
    const write = bits === 32 ? wav.writeFloatLE.bind(wav) : wav.writeDoubleLE.bind(wav);
    write(-0, 44);
    for (const right of [-0, +0]) {
      write(right, 44 + bits / 8);
      await writeFile(b, wav);
      await assert.rejects(emitWavs(repl, a, b), /Silent WAV/);
      assert.deepEqual(audio, []);
    }
    write(-0.125, 44 + bits / 8);
    await writeFile(b, wav);
    await emitWavs(repl, b);
    assert.deepEqual(audio, [wav]);
  });
}

test("rejects oversized audio before reading or emitting either file", async (t) => {
  const { a, b, audio, repl } = await setup(t);
  await truncate(b, 38 * 1024 * 1024);
  await assert.rejects(emitWavs(repl, a, b), /shorter excerpt/);
  await truncate(a, 33 * 1024 * 1024);
  await truncate(b, 33 * 1024 * 1024);
  await assert.rejects(emitWavs(repl, a, b), /shorter matching excerpts/);
  assert.deepEqual(audio, []);
});

test("rejects excessive duration even for a small low-rate recording", async (t) => {
  const { a, audio, repl } = await setup(t);
  const long = Buffer.concat([first, Buffer.alloc(1200 * 4)]);
  long.writeUInt32LE(long.length - 8, 4);
  long.writeUInt32LE(1, 24);
  long.writeUInt32LE(4, 28);
  long.writeUInt32LE(long.length - 44, 40);
  await writeFile(a, long);
  await assert.rejects(emitWavs(repl, a), /20 minutes/);
  assert.deepEqual(audio, []);
});

test("labels the pair and emits two separate WAVs in the requested order", async (t) => {
  const { a, b, audio, repl } = await setup(t);
  await emitWavs(repl, b, a);
  assert.equal(repl.write.mock.callCount(), 1);
  assert.deepEqual(audio, [second, first]);
});

test("reports unavailable audio input before attempting to read a file", async () => {
  await assert.rejects(emitWavs({}, "missing.wav"), /audio input is unavailable/);
});

test("rejects invalid input without emitting a partial comparison", async (t) => {
  const { a, b, audio, repl } = await setup(t);
  await assert.rejects(emitWavs(repl), /one WAV/);
  await assert.rejects(emitWavs(repl, a, b, a), /two WAVs/);
  await assert.rejects(emitWavs(repl, a, b + ".missing"), { code: "ENOENT" });
  await writeFile(b, "not audio");
  await assert.rejects(emitWavs(repl, a, b), /Expected a WAV/);
  await writeFile(b, second.subarray(0, -1));
  await assert.rejects(emitWavs(repl, a, b), /Truncated WAV/);
  assert.deepEqual(audio, []);
});

test("propagates a failed audio delivery to the caller", async (t) => {
  const { a, b, repl } = await setup(t);
  const error = new Error("audio rejected");
  repl.emitAudio = async () => { throw error; };
  await assert.rejects(emitWavs(repl, a, b), error);
});
