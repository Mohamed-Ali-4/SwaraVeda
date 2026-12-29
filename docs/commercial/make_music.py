"""Original jazz for the 30 s SwaraVeda commercial (medium swing, 120 BPM, key of D).

Synthesised from scratch, so it is our own work: an FM electric piano, a plucked
upright bass, a vibraphone, ride cymbal, brushes, hi-hat and finger snaps.
0-8 s   electric piano chords under each title, snaps on 2 and 4, the bass creeping in,
        a piano run into the logo
8 s     the trio swings in: walking bass, ride, brushes, comping, vibraphone melody
23 s    piano and bass alone under the research numbers
26 s    a D6/9 chord on the logo, ringing out to the end

The changes land on the cuts in ad.html (one bar = 2 s).
usage: python make_music.py OUT.wav
"""
import sys
import wave

import numpy as np

SR, DUR, BEAT = 44100, 30.0, 0.5
SWING = 2 / 3                      # the swung eighth falls two thirds into the beat
N = int(SR * DUR)
rng = np.random.default_rng(5)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tt(n):
    return np.arange(n) / SR


def add(bus, start, sig, gain=1.0, pan=0.0):
    start += rng.normal(0, 0.004)  # a little human timing
    i = int(round(start * SR))
    if i >= N:
        return
    if i < 0:
        sig, i = sig[-i:], 0
    sig = sig[: N - i] * gain
    bus[0, i:i + len(sig)] += sig * np.cos((pan + 1) * np.pi / 4) * 1.414
    bus[1, i:i + len(sig)] += sig * np.sin((pan + 1) * np.pi / 4) * 1.414


def smooth(x, k):
    if k <= 1:
        return x
    c = np.cumsum(np.concatenate([np.zeros(k), x]))
    return (c[k:] - c[:-k]) / k


def hp(x):
    return np.diff(x, prepend=0)


# ---------------------------------------------------------------- instruments
def epiano(m, dur, vel=0.8):
    """FM electric piano: a 1:1 modulator for the bark, a fast bell tine on top."""
    f = hz(m)
    n = int((dur + 0.6) * SR)
    t = tt(n)
    index = (1.6 * vel) * np.exp(-t / 0.45) + 0.25
    tone = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * f * t))
    tine = 0.18 * vel * np.sin(2 * np.pi * f * 6.9 * t) * np.exp(-t / 0.06)
    env = np.minimum(1, t / 0.003) * np.exp(-t / 1.8)
    rel = np.clip(1 - (t - dur) / 0.25, 0, 1)
    trem = 1 + 0.08 * np.sin(2 * np.pi * 4.6 * t)
    return (tone + tine) * env * rel * trem * vel * (1.0 + 0.6 * (m < 60))


def chord(bus, start, notes, dur, vel=0.7, roll=0.012, pan=-0.15):
    for k, m in enumerate(notes):
        add(bus, start + k * roll, epiano(m, dur, vel * rng.uniform(0.9, 1.05)), 0.22, pan + 0.06 * k)


def bass(m, dur=0.48, vel=0.9):
    """Upright bass: a soft plucked string plus a round fundamental."""
    f = hz(m)
    n = int((dur + 0.25) * SR)
    t = tt(n)
    period = max(2, int(SR / f))
    buf = smooth(rng.uniform(-1, 1, period + 8), 8)[:period]
    ks = np.empty(n)
    for i in range(n):
        j = i % period
        ks[i] = buf[j]
        buf[j] = 0.997 * (0.5 * buf[j] + 0.5 * buf[j - 1])
    body = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t)
    env = np.minimum(1, t / 0.006) * np.exp(-t / 0.55)
    rel = np.clip(1 - (t - dur) / 0.08, 0, 1)
    thump = np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.02) * 0.3
    return (0.6 * ks + 0.7 * body + thump) * env * rel * vel


def vibes(m, dur=1.2, vel=0.8):
    f = hz(m)
    n = int((dur + 1.0) * SR)
    t = tt(n)
    x = np.sin(2 * np.pi * f * t) + 0.28 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.25) \
        + 0.06 * np.sin(2 * np.pi * 10 * f * t) * np.exp(-t / 0.05)
    click = hp(rng.normal(0, 1, n)) * np.exp(-t / 0.002) * 0.15
    env = np.minimum(1, t / 0.002) * np.exp(-t / 1.3) * np.clip(1 - (t - dur) / 0.4, 0, 1)
    motor = 1 + 0.22 * np.sin(2 * np.pi * 5.2 * t)
    return (x * motor + click) * env * vel


METAL = np.array([1.0, 1.342, 1.733, 2.112, 2.531, 2.983]) * 3100


def ride(vel=0.6, bell=False, length=1.2):
    n = int(length * SR)
    t = tt(n)
    metal = sum(np.sign(np.sin(2 * np.pi * f * t + p)) for f, p in zip(METAL, rng.uniform(0, 6, 6))) / 6
    wash = hp(hp(rng.normal(0, 1, n))) * 0.5
    ping = np.sin(2 * np.pi * (5200 if bell else 4300) * t) * np.exp(-t / (0.12 if bell else 0.03))
    x = hp(metal) * 0.6 + wash
    return (x * np.exp(-t / 0.7) * 0.6 + ping * 0.5) * vel * 0.12


def crash(vel=0.8, length=2.5):
    n = int(length * SR)
    t = tt(n)
    metal = sum(np.sign(np.sin(2 * np.pi * f * 0.8 * t + p)) for f, p in zip(METAL, rng.uniform(0, 6, 6))) / 6
    x = hp(metal) * 0.5 + hp(hp(rng.normal(0, 1, n))) * 0.7
    return x * np.minimum(1, t / 0.01) * np.exp(-t / 0.9) * vel * 0.1


def swell(length):
    """Mallet roll on a cymbal, growing into the final chord."""
    n = int(length * SR)
    t = tt(n)
    x = hp(hp(rng.normal(0, 1, n))) * 0.5 + hp(sum(np.sin(2 * np.pi * f * 0.7 * t) for f in METAL)) * 0.05
    return x * (t / length) ** 2.5 * 0.12


def chick():
    n = int(0.06 * SR)
    t = tt(n)
    return (hp(hp(rng.normal(0, 1, n))) * 0.5 + np.sin(2 * np.pi * 420 * t) * 0.2) * np.exp(-t / 0.014) * 0.25


def snap():
    n = int(0.08 * SR)
    t = tt(n)
    x = hp(smooth(rng.normal(0, 1, n), 3)) * np.exp(-t / 0.008) + np.sin(2 * np.pi * 1750 * t) * np.exp(-t / 0.015) * 0.4
    return x * 0.5


def brush_tap(vel=0.5):
    n = int(0.12 * SR)
    t = tt(n)
    return hp(smooth(rng.normal(0, 1, n), 2)) * np.exp(-t / 0.03) * vel * 0.22


def kick(vel=0.5):
    n = int(0.3 * SR)
    t = tt(n)
    f = 55 + 40 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.16) * vel


# ---------------------------------------------------------------- harmony
CH = {
    "Em9": [55, 59, 62, 66], "A13": [55, 59, 61, 66], "Dmaj9": [54, 57, 61, 64], "Bm9": [57, 61, 62, 66],
    "F#m7": [57, 61, 64], "B7b9": [57, 60, 63, 66], "Gmaj9": [54, 57, 59, 62], "D69": [50, 54, 59, 64, 69, 74],
}
keys = np.zeros((2, N))
low = np.zeros((2, N))
drums = np.zeros((2, N))
vib = np.zeros((2, N))

# ---- intro, 0-8 s: piano under each title, snaps on 2 and 4, the bass creeping in
chord(keys, 0.25, CH["Em9"], 1.7, 0.6)
chord(keys, 2.0, CH["A13"], 1.8, 0.65)
chord(keys, 4.0, CH["F#m7"], 0.9, 0.7)
chord(keys, 5.0, CH["B7b9"], 0.9, 0.7)
chord(keys, 6.0, CH["Em9"], 0.9, 0.75)
chord(keys, 7.0, CH["A13"], 0.4, 0.75)
for t0 in np.arange(2.5, 8.0, 1.0):
    add(drums, t0, snap(), 2.4 if t0 < 6 else 1.8, pan=0.35)
for t0, m, d in ((4.0, 42, 0.9), (5.0, 47, 0.9), (6.0, 40, 0.45), (6.5, 43, 0.45), (7.0, 33, 0.45), (7.5, 37, 0.45)):
    add(low, t0, bass(m, d), 0.55)
for k in range(16):                                    # brushes fade in under "Until now."
    add(drums, 6.0 + k * BEAT / 2 + (BEAT / 2 * (SWING - 0.5) if k % 2 else 0), brush_tap(0.25 + 0.03 * k), 1.0, pan=-0.2)
for k, m in enumerate([69, 71, 73, 76, 78, 79]):        # triplet run up into the logo
    add(keys, 7.0 + k * BEAT / 3, epiano(m, 0.3, 0.6 + 0.04 * k), 0.22, pan=0.1)

# ---- the band, 8-23 s
BARS = [  # (start, [(beat, chord)], walking bass)
    (8.0, [(0, "Dmaj9")], [38, 42, 45, 46]),
    (10.0, [(0, "Bm9")], [47, 45, 42, 41]),
    (12.0, [(0, "Em9")], [40, 43, 47, 44]),
    (14.0, [(0, "A13")], [45, 49, 47, 43]),
    (16.0, [(0, "F#m7"), (2, "B7b9")], [42, 45, 35, 39]),
    (18.0, [(0, "Em9"), (2, "A13")], [40, 43, 45, 37]),
    (20.0, [(0, "Dmaj9")], [38, 42, 45, 42]),
    (22.0, [(0, "Gmaj9")], [43, 47]),
]
add(drums, 8.0, crash(0.8), 1.0, pan=0.3)
add(drums, 8.0, kick(0.7))
for start, changes, walk in BARS:
    for b, m in enumerate(walk):                          # walking bass in quarters
        add(low, start + b * BEAT, bass(m, 0.47, 0.95 if b == 0 else 0.8), 0.6)
    # comping: Charleston rhythm, or one chord per half bar
    if len(changes) == 1:
        chord(keys, start, CH[changes[0][1]], 0.32, 0.6)
        chord(keys, start + (1 + SWING) * BEAT, CH[changes[0][1]], 0.22, 0.5)
    else:
        chord(keys, start, CH[changes[0][1]], 0.32, 0.6)
        chord(keys, start + (1 + SWING) * BEAT, CH[changes[1][1]], 0.6, 0.6)
    nb = len(walk)
    for b in range(nb):                                   # ride: ding, ding-a, ding, ding-a
        t0 = start + b * BEAT
        add(drums, t0, ride(0.75 if b % 2 else 0.6), 1.0, pan=0.3)
        if b % 2 == 1:
            add(drums, t0 + SWING * BEAT, ride(0.45), 1.0, pan=0.3)
            add(drums, t0, chick(), 1.0, pan=-0.3)
        add(drums, t0, kick(0.12))                        # feathered bass drum
        if rng.random() < 0.35:
            add(drums, t0 + SWING * BEAT, brush_tap(0.5), 1.0, pan=-0.15)
# a soft accent from the band on the cuts that fall mid-bar
for t0, name in ((13.0, "Em9"), (15.5, "A13"), (20.5, "Dmaj9")):
    add(drums, t0, ride(0.9, bell=True), 1.0, pan=0.3)
    add(drums, t0, kick(0.4))
    chord(keys, t0, CH[name], 0.18, 0.55)

# brushes swirling under the whole band
nb = int(15 * SR)
tb = tt(nb)
swirl = hp(smooth(rng.normal(0, 1, nb), 6)) * (0.55 + 0.45 * np.sin(np.pi * tb / BEAT) ** 2) * 0.035
add(drums, 8.0, swirl, 1.0, pan=-0.25)

# vibraphone melody (beat offsets within each bar, swung eighths at +2/3)
MEL = {
    8.0: [(1 + SWING, 78, 0.3), (2.0, 81, 0.3), (2 + SWING, 85, 1.0)],
    10.0: [(0.0, 83, 0.9), (1 + SWING, 81, 0.3), (2.0, 78, 0.3), (2 + SWING, 76, 1.0)],
    12.0: [(SWING, 79, 0.3), (1.0, 83, 0.3), (1 + SWING, 86, 0.3), (2.0, 88, 1.2)],
    14.0: [(0.0, 86, 0.3), (SWING, 85, 0.3), (1.0, 83, 0.3), (1 + SWING, 79, 0.3), (2.0, 78, 1.2)],
    16.0: [(0.0, 81, 0.5), (1.0, 76, 0.3), (1 + SWING, 78, 0.3), (2.0, 84, 0.6), (3.0, 81, 0.6)],
    18.0: [(0.0, 79, 0.3), (SWING, 78, 0.3), (1.0, 76, 0.6), (2.0, 73, 0.3), (2 + SWING, 76, 0.3), (3.0, 79, 0.6)],
    20.0: [(0.0, 78, 1.4), (2.0, 74, 0.3), (2 + SWING, 76, 0.3), (3.0, 78, 0.8)],
    22.0: [(0.0, 83, 1.6)],
}
for start, notes in MEL.items():
    for beat, m, d in notes:
        add(vib, start + beat * BEAT, vibes(m, d, rng.uniform(0.7, 0.85)), 0.32, pan=0.2)

# ---- breakdown, 23-26 s: piano and bass alone
chord(keys, 23.0, CH["Gmaj9"], 0.95, 0.6)
chord(keys, 24.0, CH["F#m7"], 0.95, 0.6)
chord(keys, 25.0, CH["Em9"], 0.45, 0.6)
chord(keys, 25.5, CH["A13"], 0.45, 0.62)
for t0, m, d in ((23.0, 74, 0.6), (23.0 + (1 + SWING) * BEAT, 76, 0.2), (24.0, 73, 0.6), (24.0 + (1 + SWING) * BEAT, 69, 0.2), (25.0, 71, 0.4)):
    add(keys, t0, epiano(m, d, 0.65), 0.24, pan=0.15)
for k, m in enumerate([73, 76, 79]):
    add(keys, 25.5 + k * BEAT / 3, epiano(m, 0.2, 0.6), 0.22, pan=0.15)
for t0, m, d in ((23.0, 43, 0.95), (24.0, 42, 0.95), (25.0, 40, 0.45), (25.5, 33, 0.45)):
    add(low, t0, bass(m, d), 0.6)
for t0 in (23.5, 24.5, 25.5):
    add(drums, t0, chick(), 0.7, pan=-0.3)
add(drums, 25.2, swell(0.8), 1.0, pan=0.25)

# ---- the logo, 26-30 s: one rolled D6/9, the band's last word
chord(keys, 26.0, CH["D69"], 3.6, 0.75, roll=0.035)
add(low, 26.0, bass(38, 3.0, 1.0), 0.65)
add(low, 26.0, bass(26, 3.0, 0.7), 0.4)
add(drums, 26.0, crash(0.7, 3.5), 1.0, pan=0.3)
add(drums, 26.0, kick(0.5))
for t0, m, d in ((26.5, 78, 0.3), (26.5 + SWING * BEAT, 81, 0.3), (27.0, 83, 0.4), (27.5, 86, 1.8)):
    add(vib, t0, vibes(m, d, 0.75), 0.3, pan=0.2)


# ---------------------------------------------------------------- mix
def room(x, seconds, mix):
    n = int(seconds * SR)
    ir = rng.normal(0, 1, (2, n)) * np.exp(-tt(n) / (seconds / 5))
    ir[:, : int(0.02 * SR)] = 0
    size = 1 << int(np.ceil(np.log2(x.shape[1] + n)))
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:, : x.shape[1]]
    wet *= np.sqrt(np.mean(x ** 2) / max(np.mean(wet ** 2), 1e-12))
    return (1 - mix) * x + mix * wet


mix = room(keys, 1.6, 0.28) * 1.15 + room(low, 0.8, 0.12) * 0.88 + room(drums, 1.2, 0.18) * 1.0 + room(vib, 2.0, 0.32) * 0.9
t_all = tt(N)
mix *= np.minimum(1, t_all / 0.15) * np.minimum(1, (DUR - t_all) / 1.6)
mix = np.tanh(1.1 * mix / np.percentile(np.abs(mix), 99.97)) / np.tanh(1.1) * 0.9

with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1).T * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1])
