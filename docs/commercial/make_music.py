"""Original, hard-hitting music for the 30 s SwaraVeda commercial (120 BPM).

Synthesised from scratch (sines, noise, additive saws), so it is our own work:
0-8 s  dark drone, ticking, a boom on every title; a riser and a silent gap
8 s    the drop: kick, clap, hats, dhol-style toms, bass riff, chord stabs
23 s   breakdown under the research numbers, then a riser and a gap
26 s   final hit on the logo, ringing out to the end

Every hit lands on a cut in ad.html; HITS lists them.
usage: python make_music.py OUT.wav
"""
import sys
import wave

import numpy as np

SR, DUR, BEAT = 44100, 30.0, 0.5
N = int(SR * DUR)
rng = np.random.default_rng(11)
L = np.zeros((2, N))

# Notes of D major pentatonic (raga Bhupali): D E F# A B
D1, D2, D3, D4 = 36.71, 73.42, 146.83, 293.66
NOTE = {"D": 1.0, "E": 9 / 8, "F#": 5 / 4, "A": 3 / 2, "B": 5 / 3}


def tt(n):
    return np.arange(n) / SR


def add(start, sig, gain=1.0, pan=0.0, bus=None):
    bus = L if bus is None else bus
    i = int(round(start * SR))
    if i >= N or i + len(sig) <= 0:
        return
    if i < 0:
        sig, i = sig[-i:], 0
    sig = sig[: N - i] * gain
    bus[0, i:i + len(sig)] += sig * np.cos((pan + 1) * np.pi / 4) * 1.414
    bus[1, i:i + len(sig)] += sig * np.sin((pan + 1) * np.pi / 4) * 1.414


def smooth(x, k):
    """Cheap low-pass: moving average of k samples."""
    if k <= 1:
        return x
    c = np.cumsum(np.concatenate([np.zeros(k), x]))
    return (c[k:] - c[:-k]) / k


def highpass(x):
    return np.diff(x, prepend=0)


# ---------------------------------------------------------------- instruments
def kick(gain=1.0):
    n = int(0.45 * SR)
    t = tt(n)
    f = 46 + 110 * np.exp(-t / 0.035)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.22)
    click = highpass(rng.normal(0, 1, n)) * np.exp(-t / 0.003) * 0.4
    return np.tanh(2.2 * (body + click)) * gain


def boom(length=2.2):
    n = int(length * SR)
    t = tt(n)
    f = 30 + 70 * np.exp(-t / 0.12)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.7)
    rumble = smooth(rng.normal(0, 1, n), 60) * np.exp(-t / 0.5) * 3
    return np.tanh(1.6 * (sub + rumble))


def crash(length=2.0):
    n = int(length * SR)
    t = tt(n)
    x = highpass(highpass(rng.normal(0, 1, n)))
    return x * np.exp(-t / 0.55) * 0.18


def clap():
    n = int(0.3 * SR)
    t = tt(n)
    x = highpass(rng.normal(0, 1, n))
    e = np.zeros(n)
    for k, d in enumerate((0, 0.009, 0.019)):
        i = int(d * SR)
        e[i:] += np.exp(-(t[: n - i]) / (0.012 if k < 2 else 0.13))
    return x * e * 0.5


def hat(open_=False):
    n = int((0.12 if open_ else 0.05) * SR)
    t = tt(n)
    x = highpass(highpass(rng.normal(0, 1, n)))
    return x * np.exp(-t / (0.04 if open_ else 0.012)) * 0.12


def tick():
    n = int(0.02 * SR)
    t = tt(n)
    return np.sin(2 * np.pi * 2400 * t) * np.exp(-t / 0.003) * 0.25


def dhol(f0=110, slap=0.5):
    n = int(0.35 * SR)
    t = tt(n)
    f = f0 * (1 + 0.35 * np.exp(-t / 0.02))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.13)
    s = highpass(rng.normal(0, 1, n)) * np.exp(-t / 0.008) * slap
    return np.tanh(1.8 * (body + s)) * 0.6


def saw(freq, dur, harmonics=14, bright=1.0, detune=0.0):
    n = int(dur * SR)
    t = tt(n)
    x = np.zeros(n)
    for h in range(1, harmonics + 1):
        if freq * h > 9000:
            break
        x += np.sin(2 * np.pi * freq * (1 + detune) * h * t) / h * np.exp(-h / (4 * bright))
    return x


def bass(freq, dur):
    n = int(dur * SR)
    t = tt(n)
    env = np.minimum(1, t / 0.004) * np.exp(-t / 0.35) * np.minimum(1, (dur - t) / 0.01).clip(0)
    return np.tanh(1.5 * (saw(freq, dur, 10, 0.9) + 0.6 * np.sin(2 * np.pi * freq / 2 * t))) * env


def stab(root, dur=0.3):
    n = int(dur * SR)
    t = tt(n)
    env = np.minimum(1, t / 0.003) * np.exp(-t / 0.09)
    x = sum(saw(root * r, dur, 12, 1.4, d) for r in (1, 5 / 4, 3 / 2) for d in (-0.004, 0.004))
    return x * env / 4


def pluck(freq, dur=1.2):
    n = int(dur * SR)
    period = int(SR / freq)
    buf = rng.uniform(-1, 1, period)
    out = np.empty(n)
    for i in range(n):
        j = i % period
        out[i] = buf[j]
        buf[j] = 0.995 * (0.75 * buf[j] + 0.25 * buf[j - 1])
    return out * np.exp(-tt(n) / 0.7)


def pad(freqs, dur, fade=1.0):
    n = int(dur * SR)
    t = tt(n)
    x = np.zeros(n)
    for f in freqs:
        for d in (-0.004, 0, 0.004):
            x += saw(f, dur, 6, 0.6, d) * 0.5 + np.sin(2 * np.pi * f * (1 + d) * t + rng.uniform(0, 6))
    env = np.minimum(1, np.minimum(t / fade, (dur - t) / fade).clip(0))
    return x * env / (4 * len(freqs))


def riser(dur):
    n = int(dur * SR)
    t = tt(n)
    k = t / dur
    f = 180 * (8 ** k)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
    noise = highpass(rng.normal(0, 1, n)) * 0.25
    return (tone + noise) * k ** 2.2


def roll(start, dur):
    """Snare roll that speeds up into the drop."""
    t = 0.0
    while t < dur:
        k = t / dur
        add(start + t, clap() * (0.25 + 0.6 * k), 1.0, pan=0.1)
        t += 0.125 * (1 - 0.7 * k)


def whoosh(at, dur=0.35):
    n = int(dur * SR)
    t = tt(n)
    x = smooth(rng.normal(0, 1, n), 8) * (t / dur) ** 2
    add(at - dur, x, 0.35, pan=-0.3)


# ---------------------------------------------------------------- arrangement
drums = np.zeros((2, N))
music = np.zeros((2, N))
fx = np.zeros((2, N))

HITS = [0.25, 2.0, 4.0, 6.0]                    # titles in the intro
CUTS = [10.0, 13.0, 15.5, 18.0, 20.5]           # scene cuts in the drop

# Intro: drone, ticks, a boom under each title.
add(0, pad([D1 * 2, D2, D2 * 1.5], 8.0, 1.2), 0.9, bus=music)
for k in range(int(7.75 / (BEAT / 2))):
    add(k * BEAT / 2, tick(), 0.9 if k % 2 == 0 else 0.5, pan=0.25 * (-1) ** k, bus=drums)
for h in HITS:
    add(h, boom(1.8), 0.55 if h < 1 else 0.75, bus=fx)
    add(h, pluck(D3 * (1 if h < 5 else 1.5), 1.6), 0.25, bus=music)
for b in range(8, 15):                          # heartbeat kicks under the build
    add(b * BEAT, kick(0.35 + 0.05 * (b - 8)), bus=drums)
add(6.0, riser(1.75), 0.9, bus=fx)
roll(6.5, 1.25)

# The drop at 8.0 s: impact, then the groove until 23 s.
add(8.0, boom(2.4), 1.0, bus=fx)
add(8.0, crash(2.4), 1.0, bus=fx)
RIFF = ["D", "D", "A", "D", "B", "D", "F#", "E"]          # eighths, one bar = 2 s
STAB_ROOTS = [D4, D4, D4 * 5 / 4 * 0.8, D4 * 3 / 4 * 4 / 3]
kicks = []
for b in range(16, 46):
    t0 = b * BEAT
    kicks.append(t0)
    add(t0, kick(1.0), bus=drums)
    if b % 2 == 1:
        add(t0, clap(), 1.0, bus=drums)
    add(t0 + BEAT / 2, hat(open_=(b % 4 == 3)), 1.0, pan=0.3, bus=drums)
    add(t0 + BEAT / 4, hat(), 0.6, pan=-0.3, bus=drums)
    add(t0 + 3 * BEAT / 4, hat(), 0.6, pan=-0.3, bus=drums)
    # dhol pattern: na-dhin with a pickup on the last sixteenth of each bar
    add(t0 + BEAT * 0.75, dhol(190, 0.6), 0.55, pan=0.35, bus=drums)
    if b % 4 == 3:
        add(t0 + BEAT * 0.5, dhol(120), 0.7, pan=-0.35, bus=drums)
        add(t0 + BEAT * 0.875, dhol(150), 0.5, pan=-0.2, bus=drums)
    note = RIFF[(b * 2) % 8]
    add(t0, bass(D2 * NOTE[note], BEAT / 2 * 0.9), 0.55, bus=music)
    note2 = RIFF[(b * 2 + 1) % 8]
    add(t0 + BEAT / 2, bass(D2 * NOTE[note2], BEAT / 2 * 0.9), 0.45, bus=music)
    if b >= 20:                                   # stabs come in on the second bar
        add(t0 + BEAT / 2, stab(STAB_ROOTS[(b // 4) % 4]), 0.5, pan=0.15 * (-1) ** b, bus=music)
for c in CUTS:
    whoosh(c)
    add(c, boom(1.2), 0.5, bus=fx)
add(8.0, pad([D3, D3 * 1.5, D4 * 9 / 8], 15.0, 2.0), 0.35, bus=music)

# Breakdown 23-26 s under the research numbers.
add(23.0, boom(2.0), 0.6, bus=fx)
add(23.0, pad([D2, D3, D3 * 1.5, D4 * 5 / 4], 3.0, 0.4), 0.8, bus=music)
for k, (note, octv) in enumerate([("F#", 2), ("A", 2), ("B", 2), ("D", 4), ("B", 2), ("A", 2)]):
    add(23.25 + k * 0.42, pluck(D3 * NOTE[note] * (octv / 2), 1.3), 0.45, pan=0.2, bus=music)
for k in range(10):
    add(23.0 + k * 0.25, tick(), 0.5, bus=drums)
add(24.25, riser(1.6), 0.9, bus=fx)
roll(25.0, 0.85)

# Final hit on the logo at 26 s, then a ringing chord to the end.
add(26.0, kick(1.0), bus=drums)
add(26.0, boom(3.5), 1.1, bus=fx)
add(26.0, crash(3.0), 1.0, bus=fx)
add(26.0, pad([D2, D3, D3 * 1.5, D4, D4 * 5 / 4], 4.0, 0.05), 0.9, bus=music)
add(26.0, stab(D4, 1.2), 0.6, bus=music)
for k, note in enumerate(["D", "F#", "A", "D"]):
    add(26.6 + k * 0.32, pluck(D4 * NOTE[note] * (2 if k == 3 else 1), 1.8), 0.35, pan=-0.2 + 0.13 * k, bus=music)

# Sidechain: the groove ducks under every kick.
duck = np.ones(N)
t_all = tt(N)
for k0 in kicks:
    i = int(k0 * SR)
    seg = t_all[: min(N - i, int(0.3 * SR))]
    duck[i:i + len(seg)] = np.minimum(duck[i:i + len(seg)], 1 - 0.55 * np.exp(-seg / 0.09))

# Gaps of silence before the two drops make the hits hit harder.
gate = np.ones(N)
for g0, g1 in ((7.78, 8.0), (25.86, 26.0)):
    gate[int(g0 * SR):int(g1 * SR)] = 0.0
    gate[int(g0 * SR) - 200:int(g0 * SR)] = np.linspace(1, 0, 200)


def verb(x, seconds, mix):
    n = int(seconds * SR)
    ir = rng.normal(0, 1, (2, n)) * np.exp(-tt(n) / (seconds / 5))
    ir[:, : int(0.015 * SR)] = 0
    size = 1 << int(np.ceil(np.log2(x.shape[1] + n)))
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:, : x.shape[1]]
    wet *= np.sqrt(np.mean(x ** 2) / max(np.mean(wet ** 2), 1e-12))
    return (1 - mix) * x + mix * wet


mix = verb(music, 2.0, 0.25) * duck * 0.9 + verb(drums, 0.6, 0.1) * 1.0 + verb(fx, 2.5, 0.3) * 0.9
mix *= gate
mix *= np.minimum(1, (DUR - t_all) / 1.6)       # fade over the last 1.6 s
mix = np.tanh(1.6 * mix / np.percentile(np.abs(mix), 99.95)) / np.tanh(1.6) * 0.9

with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1).T * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1])
