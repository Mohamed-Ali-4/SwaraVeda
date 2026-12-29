"""Original background music for the SwaraVeda intro video (25 s, 96 BPM).

Everything is synthesised here from sine waves, noise and a plucked-string
model, so the track is our own work and free of any copyright claim:
a tanpura-style drone on D (Pa, Sa', Sa', Sa), a soft pad, a plucked melody
in raga Bhupali (D E F# A B) and light tabla-like percussion.

usage: python make_music.py OUT.wav
"""
import sys
import wave

import numpy as np

SR = 44100
DUR = 25.0
BPM = 96
BEAT = 60 / BPM            # 0.625 s; the video cuts on these beats
N = int(SR * DUR)
rng = np.random.default_rng(7)
SA = 146.83                # D3


def t_of(n):
    return np.arange(n) / SR


def env(n, attack, decay):
    t = t_of(n)
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def add(buf, start, sig, gain=1.0, pan=0.0):
    i = int(start * SR)
    if i >= N:
        return
    sig = sig[: N - i] * gain
    buf[0, i:i + len(sig)] += sig * np.cos((pan + 1) * np.pi / 4)
    buf[1, i:i + len(sig)] += sig * np.sin((pan + 1) * np.pi / 4)


def tanpura(freq, dur=3.2):
    """A plucked drone string: many harmonics, the upper ones swelling slowly
    and beating against a detuned copy, like the buzz of a tanpura bridge."""
    n = int(dur * SR)
    t = t_of(n)
    out = np.zeros(n)
    for h in range(1, 16):
        amp = 1 / h ** 1.1
        swell = (1 - np.exp(-t / (0.15 + 0.05 * h))) if h > 3 else 1.0
        det = 1 + 0.0009 * (h % 3)
        out += amp * swell * (np.sin(2 * np.pi * freq * h * t) + 0.6 * np.sin(2 * np.pi * freq * h * det * t + h))
    return out * env(n, 0.01, 1.3) / 6


def pluck(freq, dur=1.6, bright=0.5):
    """Karplus-Strong plucked string (a santoor / sitar-like note)."""
    n = int(dur * SR)
    period = int(SR / freq)
    buf = rng.uniform(-1, 1, period)
    out = np.empty(n)
    k = 0.5 + 0.49 * bright
    for i in range(n):
        j = i % period
        out[i] = buf[j]
        buf[j] = 0.996 * (k * buf[j] + (1 - k) * buf[j - 1])
    return out * env(n, 0.002, 0.9)


def bayan(dur=0.6):
    """Low drum stroke with a rising pitch glide (like the tabla's bayan)."""
    n = int(dur * SR)
    t = t_of(n)
    f = 70 + 25 * (1 - np.exp(-t / 0.08))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.003, 0.18)


def dayan(dur=0.35, f=820):
    """Short ringing treble stroke (like the tabla's dayan 'na')."""
    n = int(dur * SR)
    t = t_of(n)
    tone = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.02 * t)
    click = rng.normal(0, 1, n) * np.exp(-t / 0.004)
    return (tone * np.exp(-t / 0.09) + 0.3 * click) * 0.6


def shaker(dur=0.08):
    n = int(dur * SR)
    noise = rng.normal(0, 1, n)
    noise = np.diff(noise, prepend=0)  # brighter
    return noise * env(n, 0.004, 0.025) * 0.25


def pad(freqs, dur):
    n = int(dur * SR)
    t = t_of(n)
    out = np.zeros(n)
    for f in freqs:
        for d in (-0.003, 0.0, 0.003):
            out += np.sin(2 * np.pi * f * (1 + d) * t + rng.uniform(0, 6))
    fade = np.minimum(1, np.minimum(t / 1.5, (dur - t) / 1.5))
    return out * fade / (3 * len(freqs))


def reverb(x, seconds=1.8, mix=0.25):
    n = int(seconds * SR)
    t = t_of(n)
    ir = rng.normal(0, 1, (2, n)) * np.exp(-t / (seconds / 5))
    ir[:, : int(0.012 * SR)] = 0
    size = 1 << int(np.ceil(np.log2(x.shape[1] + n)))
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:, : x.shape[1]]
    wet *= np.sqrt(np.mean(x ** 2) / max(np.mean(wet ** 2), 1e-12))
    return (1 - mix) * x + mix * wet


drone = np.zeros((2, N))
music = np.zeros((2, N))
drums = np.zeros((2, N))

# Tanpura: Pa (low A), Sa', Sa', Sa (low D), one stroke per beat, all the way through.
cycle = [SA * 0.75, SA, SA, SA / 2]
for b in range(int(DUR / BEAT) + 1):
    add(drone, b * BEAT, tanpura(cycle[b % 4]), 0.55, pan=-0.25 if b % 2 else 0.25)

# Pad on Sa and Pa, swelling in from the start.
add(music, 0.0, pad([SA, SA * 1.5, SA * 2], DUR), 0.22)

# Melody in Bhupali, in eighth notes; None holds the previous note.
S, R, G, P, D = SA * 2, SA * 2 * 9 / 8, SA * 2 * 5 / 4, SA * 2 * 3 / 2, SA * 2 * 5 / 3
S2, R2 = SA * 4, SA * 4 * 9 / 8
phrases = [
    [G, P, D, S2, D, P, G, None],
    [R, G, P, G, R, S, None, None],
    [G, P, D, S2, R2, S2, D, P],
    [G, P, G, R, S, None, D / 2, S],
    [P, D, S2, None, D, S2, R2, S2],
    [D, P, G, P, D, None, P, G],
    [R, G, P, D, P, G, R, G],
    [P, D, S2, D, P, G, R, None],     # cadence; a G-R pickup then lands on Sa
]
EIGHTH = BEAT / 2
start = 4 * BEAT                       # enter on the second bar (2.5 s)
for k, bar in enumerate(phrases + [[G, R]]):  # 8 bars from 2.5 s, then the pickup at 22.5 s
    t0 = start + k * 4 * BEAT
    for j, note in enumerate(bar):
        if note:
            vel = 0.9 if j % 2 == 0 else 0.7
            add(music, t0 + j * EIGHTH + rng.uniform(0, 0.008), pluck(note, 1.4, 0.55), 0.5 * vel, pan=0.15)
# Final resolution on Sa at the outro (23.125 s), with the octave beneath.
add(music, 37 * BEAT, pluck(S, 2.0, 0.6), 0.5, pan=0.1)
add(music, 37 * BEAT + 0.02, pluck(SA, 2.0, 0.5), 0.35, pan=-0.1)

# Percussion from the second bar until the outro: dha on 1 and 3, na off-beat, shaker eighths.
for b in range(4, 37):
    t0 = b * BEAT
    if b % 4 in (0, 2):
        add(drums, t0, bayan(), 0.36)
    if b % 4 in (1, 3):
        add(drums, t0, dayan(f=820), 0.22, pan=0.2)
    if b % 2 == 1:
        add(drums, t0 + EIGHTH, dayan(f=1040, dur=0.2), 0.12, pan=-0.2)
    add(drums, t0 + EIGHTH, shaker(), 1.0, pan=0.35)

mix = reverb(drone * 0.5 + music, 2.2, 0.3) + reverb(drums, 0.8, 0.12)
# Fade in over 1 s, out over the last 2 s.
t = t_of(N)
mix *= np.minimum(1, t / 1.0) * np.minimum(1, (DUR - t) / 2.0)
mix = np.tanh(1.2 * mix / np.max(np.abs(mix))) / np.tanh(1.2) * 0.89

with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix.T * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1])
