import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

import { emitWavs } from "../scripts/codex.mjs";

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
