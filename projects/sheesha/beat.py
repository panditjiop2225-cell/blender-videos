"""Original placeholder beat at 84 BPM (no samples, no song material). python3 beat.py out.wav"""
import sys
import wave

import numpy as np

from timing import BEATS, BPM, FRAMES, FPS, HARD, WHIPS as WHIP_DIR

SR = 48000
B = 60 / BPM
WHIPS = [b for b in WHIP_DIR if b < BEATS]
CUTS = sorted([0, *WHIPS, *HARD])
N = round(FRAMES / FPS * SR)
rng = np.random.default_rng(1)
mix = np.zeros((N, 2))


def t(d):
    return np.arange(int(d * SR)) / SR


def put(beat, x, g=1.0, pan=0.0):
    """Tails wrap round to the start so the reel loops without a gap."""
    i = (round(beat * B * SR) + np.arange(len(x))) % N
    np.add.at(mix[:, 0], i, x * g * (1 - max(0, pan)))
    np.add.at(mix[:, 1], i, x * g * (1 + min(0, pan)))


def noise(d, lo, hi):
    n = int(d * SR)
    F = np.fft.rfft(rng.normal(size=n))
    f = np.fft.rfftfreq(n, 1 / SR)
    F[(f < lo) | (f > hi)] = 0
    x = np.fft.irfft(F, n)
    return x / abs(x).max()


def dhol_low():
    s = t(.42)
    return np.sin(2 * np.pi * (58 * s + 9 * (1 - np.exp(-s * 26)))) * np.exp(-s * 8) + .25 * noise(.42, 60, 400) * np.exp(-s * 40)


def dhol_high():
    s = t(.16)
    return (np.sin(2 * np.pi * 330 * s) * .5 + np.sin(2 * np.pi * 517 * s) * .3 + .6 * noise(.16, 900, 5000)) * np.exp(-s * 34)


def pluck(f, d=.9):
    s = t(d)
    return sum(np.sin(2 * np.pi * f * k * s + .3 * k) * np.exp(-s * (4 + 2.6 * k)) / k ** 1.1 for k in range(1, 8))


def bell(f):
    s = t(1.3)
    return sum(np.sin(2 * np.pi * f * r * s) * np.exp(-s * d) * a for r, d, a in ((1, 4, 1), (2.76, 6, .5), (5.4, 9, .25)))


low, high, hat = dhol_low(), dhol_high(), noise(.05, 6000, 14000) * np.exp(-t(.05) * 80)
for b in range(BEATS):
    if b < 31:
        put(b, low, .75)
        put(b + .75, low, .42)
    put(b + .5, high, .40, .2)
    for q in (.25, .66, .92):
        put(b + q, high, .16, -.25)
    for q in range(4):
        put(b + q / 4, hat, .10 if q % 2 else .16, .3)
D = 146.83
chords = [[0, 4, 7], [9, 12, 16], [5, 9, 12], [7, 11, 14]]
tune = [12, 14, 16, 19, 16, 14, 12, 9, 12, 14, 16, 21, 19, 16, 14, 16]       # original pentatonic hook
for b in range(BEATS):
    ch = chords[(b // 2) % 4]
    for n in ch:
        put(b, pluck(D * 2 ** (n / 12), 1.2), .07, (n % 5 - 2) * .15)
    s = t(B * .95)
    put(b, np.sin(2 * np.pi * D / 2 * 2 ** ((ch[0] % 12) / 12) * s) * np.minimum(1, s * 60) * np.exp(-s * 2), .20)
    for h in range(2):
        if (b * 2 + h) % 8 != 7:
            put(b + h / 2, pluck(D * 2 * 2 ** (tune[(b * 2 + h) % 16] / 12), .7), .13, .12 if h else -.12)
for c in CUTS:                                                                # accent on every scene change
    put(c, noise(.9, 3000, 15000) * np.exp(-t(.9) * 5), .20)
    put(c, low, .5)
    put(c, bell(1174.7), .10, .2)
for w in WHIPS + [BEATS]:                                                        # whoosh into every whip pan
    n = noise(.38, 400, 6000)
    put(w - .38 / B, n * np.linspace(0, 1, len(n)) ** 3, .30)
for i, n in enumerate((0, 4, 7, 12)):
    put(29.2 + i * .12, bell(1174.7 * 2 ** (n / 12)), .10, i * .2 - .3)
mix = np.tanh(mix * 1.15)
mix *= .82 / abs(mix).max()
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
