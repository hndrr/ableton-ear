#!/usr/bin/env python3
import cmath
import math
import struct
import sys
import wave


def fft(x):
    n = len(x)
    if n <= 1:
        return x
    even = fft(x[0::2])
    odd = fft(x[1::2])
    t = [cmath.exp(-2j * math.pi * k / n) * odd[k] for k in range(n // 2)]
    return [even[k] + t[k] for k in range(n // 2)] + [
        even[k] - t[k] for k in range(n // 2)
    ]


def analyze_wav(path):
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if len(raw) != nframes * ch * sw:
        sys.exit(f"Truncated WAV: {path}")
    if sw == 2:
        samples = (value for (value,) in struct.iter_unpack("<h", raw))
    elif sw == 3:
        # Signed high 16 bits and unsigned low byte of each little-endian sample.
        samples = ((high << 8) | low for low, high in struct.iter_unpack("<Bh", raw))
    else:
        print(f"Unsupported sample width: {sw} bytes")
        sys.exit(1)

    total_samples = nframes * ch
    full_scale = 1 << (8 * sw - 1)
    # Mix to mono float [-1, 1]
    mono = []
    peak = 0.0
    sq_sum = 0.0
    for _ in range(nframes):
        acc = 0.0
        for _ in range(ch):
            v = next(samples) / full_scale
            av = abs(v)
            if av > peak:
                peak = av
            sq_sum += v * v
            acc += v
        mono.append(acc / ch)

    dur = nframes / sr
    rms = math.sqrt(sq_sum / max(1, total_samples))
    peak_db = 20 * math.log10(peak) if peak > 1e-9 else float("-inf")
    rms_db = 20 * math.log10(rms) if rms > 1e-9 else float("-inf")
    crest = peak_db - rms_db if rms > 1e-9 else 0.0

    # Spectral bands via averaged 4096-pt Hann-windowed FFTs
    win_size = 4096
    hop = 2048
    hann = [0.5 * (1 - math.cos(2 * math.pi * i / (win_size - 1))) for i in range(win_size)]
    bands = [
        ("Sub (20-60Hz)", 20, 60),
        ("Bass (60-150Hz)", 60, 150),
        ("Low-Mid (150-400Hz)", 150, 400),
        ("Mid (400-2kHz)", 400, 2000),
        ("Presence (2k-6kHz)", 2000, 6000),
        ("Air (6k-16kHz)", 6000, 16000),
    ]
    band_energy = [0.0] * len(bands)
    n_hops = 0

    for start in range(0, len(mono) - win_size, hop):
        frame = [mono[start + i] * hann[i] for i in range(win_size)]
        spec = fft(frame)
        for k in range(1, win_size // 2):
            freq = k * sr / win_size
            mag2 = (spec[k].real ** 2 + spec[k].imag ** 2) / (win_size ** 2)
            for bi, (_, lo, hi) in enumerate(bands):
                if lo <= freq < hi:
                    band_energy[bi] += mag2
                    break
        n_hops += 1

    total_e = sum(band_energy) + 1e-18
    print(f"File: {path}")
    print(f"Duration: {dur:.2f}s | SR: {sr} Hz | Channels: {ch}")
    print(f"Peak: {peak_db:.1f} dBFS | RMS: {rms_db:.1f} dBFS | Crest: {crest:.1f} dB")
    print("Spectral Energy Balance:")
    for (label, _, _), e in zip(bands, band_energy):
        pct = 100.0 * e / total_e
        db_rel = 10 * math.log10((e / max(1, n_hops)) + 1e-18)
        bar = "#" * int(pct / 2.5)
        print(f"  {label:<20} {pct:5.1f}% ({db_rel:5.1f} dB) {bar}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: analyze.py <wav_path>")
        sys.exit(1)
    analyze_wav(sys.argv[1])
