"""
gen_crow.py - crow calls (bản 8): a few short, distant "caw" phrases the game plays now and then from the tree tops.

A crow's caw is a harsh, nasal call: a buzzy harmonic tone around 500-650 Hz whose pitch rises a little and then falls,
roughened by period doubling (every other glottal pulse weaker) and a breath of noise, coloured by the bird's vocal
tract (broad resonances near 1.2, 2.3 and 3.4 kHz). Calls come in phrases of 1-4 caws with uneven gaps; the files are
mixed as heard from 15-40 m away (air absorption, a short outdoor reflection tail).

    python3 gen_crow.py      -> audio_out/crow_caw_0..3.ogg
"""
import numpy as np

from audiolib import (SR, N, tvec, lowpass, highpass, resonator, smooth_noise, env_ar, make_ir, reverb, master, save,
                      mono)
from nature import distance_filter


def caw(rng, dur, f0, rise=1.12, fall=0.8, rough=0.55, breath=0.22, hoarse=1.0):
    n = N(dur)
    u = np.linspace(0.0, 1.0, n)
    # pitch: quick rise over the first third, slower fall to the end, a little wobble
    peak = 0.28 + 0.08 * rng.standard_normal()
    contour = np.where(u < peak, 1.0 + (rise - 1.0) * np.sin(0.5 * np.pi * u / peak),
                       rise - (rise - fall) * (np.clip(u - peak, 0.0, None) / (1 - peak)) ** 1.4)
    wob = 1.0 + 0.012 * smooth_noise(n, rng, 18.0) / (np.std(smooth_noise(n, rng, 18.0)) + 1e-9) * 0.5
    f = f0 * contour * wob
    ph = 2 * np.pi * np.cumsum(f) / SR
    # buzzy pulse source: harmonics with a gentle roll-off, up to ~7 kHz
    src = np.zeros(n)
    kmax = int(7000 / (f0 * rise))
    for k in range(1, kmax + 1):
        src += np.sin(k * ph + rng.uniform(0, 2 * np.pi)) / k ** 0.75
    # period doubling: every other cycle weaker -> the rasp
    sub = 0.5 * (1 + np.sin(ph / 2.0 + rng.uniform(0, 6.28)))
    src *= (1.0 - rough) + rough * sub
    # slight random amplitude flutter (irregular voicing)
    flut = 1.0 + 0.25 * hoarse * smooth_noise(n, rng, 70.0) / (np.std(smooth_noise(n, rng, 70.0)) + 1e-9) * 0.4
    src *= np.clip(flut, 0.3, 1.8)
    # breath noise riding on the voice
    nz = rng.standard_normal(n)
    nz = highpass(lowpass(nz, 5200, 2), 900, 2)
    src = src / (np.std(src) + 1e-9) + breath * nz / (np.std(nz) + 1e-9)
    # vocal tract: three broad resonances + a nasal dip-ish low cut
    y = (1.0 * resonator(src, 1180 * rng.uniform(0.95, 1.05), 3.2) +
         0.75 * resonator(src, 2250 * rng.uniform(0.95, 1.05), 4.0) +
         0.35 * resonator(src, 3400 * rng.uniform(0.95, 1.05), 5.0))
    y = highpass(y, 420, 2)
    env = env_ar(n, 0.018, 0.07, 2.0) * (0.85 + 0.15 * np.sin(np.pi * u) ** 0.5)
    return y * env


def phrase(rng, count, f0, gap=(0.28, 0.5), dur=(0.3, 0.42), dist=0.5):
    parts = []
    t = 0.05
    events = []
    for i in range(count):
        d = rng.uniform(*dur) * (0.92 if i == count - 1 else 1.0)
        ff = f0 * (1.0 + 0.03 * rng.standard_normal()) * (0.97 if i == count - 1 else 1.0)
        events.append((t, caw(rng, d, ff, rise=rng.uniform(1.08, 1.16), fall=rng.uniform(0.74, 0.84),
                              rough=rng.uniform(0.45, 0.65), breath=rng.uniform(0.15, 0.3)) * rng.uniform(0.8, 1.0)))
        t += d + rng.uniform(*gap)
    total = N(t + 1.4)
    y = np.zeros(total)
    for (t0, c) in events:
        i0 = N(t0)
        y[i0:i0 + len(c)] += c
    y = distance_filter(y, dist)
    ir = make_ir(0.9, rng, predelay=0.03, bright=0.35, stereo=False)
    y = mono(reverb(y, ir, wet=0.22 + 0.15 * dist, dry=1.0, circular=False, tail=False))
    return y[:total]


def main():
    specs = [
        ("crow_caw_0.ogg", 3, 560.0, 0.45, 11, "Crow, three harsh caws from a tree top some way off."),
        ("crow_caw_1.ogg", 2, 610.0, 0.35, 12, "Crow, two caws, a little closer."),
        ("crow_caw_2.ogg", 4, 520.0, 0.6, 13, "Crow, four caws far across the ruins."),
        ("crow_caw_3.ogg", 1, 590.0, 0.55, 14, "Crow, a single caw in the distance."),
    ]
    for name, count, f0, dist, seed, desc in specs:
        rng = np.random.default_rng(seed)
        y = phrase(rng, count, f0, dist=dist)
        save(name, master(y, loop=False, rms_db=-22.0 - 3.0 * dist, fade_out=0.4), False, desc, 0.6)


if __name__ == "__main__":
    main()
