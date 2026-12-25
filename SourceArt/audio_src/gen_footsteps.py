"""
gen_footsteps.py - leather-boot footsteps on five surfaces, 4 variations each.

Each step = heel strike + toe roll ~50-80 ms later. A step is built from a
soft boot impact (low thump + damped noise) plus a surface layer:
  stone  crisp short contact, faint grit scrape, tiny hard-room reflection
  dirt   dull thump with granular crunch
  grass  soft thump with a swishy rustle and a few blade snaps
  wood   hollow plank modes (+ an occasional small creak)
  wet    slap, small splash and bubbles, squelch on the toe roll
"""
import numpy as np

from audiolib import (SR, N, tvec, lowpass, highpass, bandpass, make_ir, reverb, master, save, db2a,
                      smooth_noise, unit_curve, phase_from_freq, damped_modes)
from mech import creak, wood_knock
from nature import poisson_impulses, bubble

IR_HARD = make_ir(0.35, np.random.default_rng(9001), predelay=0.003, bright=0.45, stereo=False, early=10,
                  er_span=0.025, er_gain=0.7)


def place(buf, sig, t, g=1.0):
    s = N(t)
    L = min(len(sig), len(buf) - s)
    if L > 0:
        buf[s:s + L] += sig[:L] * g


def thump(r, f=90.0, decay=0.03, drop=0.25, dur=0.15):
    n = N(dur)
    t = tvec(n)
    fr = f * (1 + drop * np.exp(-t / 0.012))
    y = np.sin(phase_from_freq(fr)) * np.exp(-t / decay)
    k = N(0.002)
    y[:k] *= np.linspace(0, 1, k)
    return y


def contact(r, lo, hi, decay, dur=0.1, attack=0.0008):
    n = N(dur)
    t = tvec(n)
    e = np.exp(-t / decay)
    k = max(2, N(attack))
    e[:k] *= np.linspace(0, 1, k)
    return bandpass(r.standard_normal(n), lo, hi, 2) * e


def crunch(r, dur, rate, decay, lo, hi, cap=1.6):
    n = N(dur)
    t = tvec(n)
    g = poisson_impulses(n, r, rate * np.exp(-t / decay), heavy=1.0, cap=cap)
    k = N(0.002)
    grain = r.standard_normal(k) * np.exp(-np.arange(k) / (k / 3))
    g = np.convolve(g, grain)[:n]
    return bandpass(g, lo, hi, 2) * np.exp(-t / (decay * 1.5))


def step(surface, r, v):
    pitch = r.uniform(0.92, 1.08)
    toe_t = r.uniform(0.05, 0.08)
    toe_g = r.uniform(0.4, 0.65)
    if surface == "stone":
        dur = r.uniform(0.2, 0.26)
        y = np.zeros(N(dur))
        for t0, g in ((0.0, 1.0), (toe_t, toe_g)):
            place(y, contact(r, 350 * pitch, 4200, 0.006 * r.uniform(0.8, 1.2)), t0, g)
            place(y, thump(r, 100 * pitch, 0.018), t0, 0.5 * g)
            place(y, crunch(r, 0.08, r.uniform(500, 1500), 0.025, 1800, 5000, cap=1.2), t0 + 0.004, 0.18 * g)
        y = lowpass(y, 5200, 2)
        y = reverb(y, IR_HARD, wet=0.22, dry=1.0, circular=False, tail=False)
    elif surface == "dirt":
        dur = r.uniform(0.24, 0.3)
        y = np.zeros(N(dur))
        for t0, g in ((0.0, 1.0), (toe_t, toe_g)):
            place(y, thump(r, 80 * pitch, 0.035), t0, 0.9 * g)
            place(y, lowpass(contact(r, 150, 1600, 0.012), 1400, 2), t0, 0.6 * g)
            place(y, crunch(r, 0.16, r.uniform(2500, 4000), 0.045, 450, 3200), t0 + 0.003, 0.55 * g)
        y = lowpass(y, 4500, 2)
    elif surface == "grass":
        dur = r.uniform(0.27, 0.34)
        y = np.zeros(N(dur))
        n = N(0.22)
        t = tvec(n)
        for t0, g in ((0.0, 1.0), (toe_t, toe_g * 0.9)):
            place(y, thump(r, 75 * pitch, 0.03), t0, 0.5 * g)
            e = (t / 0.03) ** 1.5 * np.exp(-t / 0.04)
            e /= e.max()
            fl = unit_curve(smooth_noise(n, r, 40.0), 0.3, 1.0)
            sw = bandpass(r.standard_normal(n), 1300, 6000, 2) * e * fl
            place(y, sw, t0, 0.55 * g)
            place(y, crunch(r, 0.15, r.uniform(250, 600), 0.05, 2500, 6000, cap=1.2), t0 + 0.01, 0.25 * g)
        y = lowpass(y, 5000, 2)
    elif surface == "wood":
        dur = r.uniform(0.26, 0.32)
        y = np.zeros(N(dur))
        f0 = r.uniform(95, 125) * pitch
        for t0, g in ((0.0, 1.0), (toe_t, toe_g)):
            modes = damped_modes([f0, f0 * 2.3, f0 * 3.9, f0 * 6.1], [1.0, 0.6, 0.35, 0.2],
                                 [0.07, 0.045, 0.03, 0.02], 0.2, r)
            place(y, modes, t0, 0.8 * g)
            place(y, contact(r, 250, 3000, 0.007), t0, 0.5 * g)
            place(y, thump(r, 85 * pitch, 0.03), t0, 0.5 * g)
        if v == 2:  # an occasional small board creak
            u = np.linspace(0, 1, N(0.12))
            c = creak(0.12, 60 + 40 * np.sin(np.pi * u), r, env=np.sin(np.pi * u), pitch=0.9, jitter=0.04,
                      amp_jitter=0.15, lp=3000)
            place(y, c / (np.max(np.abs(c)) + 1e-9), toe_t + 0.01, 0.08)
        y = lowpass(y, 4500, 2)
    else:  # wet
        dur = r.uniform(0.28, 0.34)
        y = np.zeros(N(dur))
        for t0, g in ((0.0, 1.0), (toe_t, toe_g)):
            place(y, thump(r, 85 * pitch, 0.03), t0, 0.6 * g)
            place(y, contact(r, 500, 4000, 0.03, dur=0.15, attack=0.003), t0, 0.55 * g)
            for _ in range(int(r.integers(3, 7))):
                f0 = np.exp(r.uniform(np.log(1000), np.log(3000)))
                place(y, bubble(f0, r, 1.0, xi=r.uniform(0.08, 0.2), max_dur=0.04), t0 + r.uniform(0.008, 0.06),
                      0.1 * g * r.uniform(0.4, 1))
        n = N(0.1)
        sq = lowpass(r.standard_normal(n), 900, 2) * np.sin(np.pi * np.linspace(0, 1, n)) ** 2
        sq *= unit_curve(smooth_noise(n, r, 30.0), 0.2, 1.0)
        place(y, sq, toe_t + 0.02, 0.35)
        y = lowpass(y, 5500, 2)
    y = highpass(y, 45, 2)
    return y


# per-surface trims so the five sets play back at similar loudness (stone is the peak-limited reference)
TRIM = {"stone": 0.0, "dirt": -1.9, "grass": -3.8, "wood": -4.3, "wet": -1.6}


def main():
    for surface, seed, desc, vol in (
            ("stone", 9100, "Leather boot on sandstone: soft heel/toe contact with a faint grit scrape.", 0.5),
            ("dirt", 9200, "Leather boot on packed dirt: dull thump with a granular crunch.", 0.5),
            ("grass", 9300, "Leather boot in grass: soft thump with a swishy rustle.", 0.45),
            ("wood", 9400, "Leather boot on wooden planks: hollow knock (variation 3 has a small creak).", 0.5),
            ("wet", 9500, "Leather boot on wet stone / shallow water: slap, small splash and bubbles.", 0.5)):
        r = np.random.default_rng(seed)
        steps = [step(surface, r, v) for v in range(4)]
        # equal loudness within a set (+-1.5 dB natural variation), loudest peak at -3 dBFS
        steps = [s / np.sqrt(np.mean(s[:N(0.12)] ** 2)) for s in steps]
        gains = [r.uniform(0.84, 1.0) for _ in steps]
        top = max(np.max(np.abs(s)) * g for s, g in zip(steps, gains))
        for v, (s, g) in enumerate(zip(steps, gains)):
            y = s * g / top * db2a(-3.0 + TRIM[surface])
            y = master(y, loop=False, peak_db=None, fade_out=0.03)
            save(f"step_{surface}_{v + 1}.ogg", y, False, desc + f" (variation {v + 1})", vol)


if __name__ == "__main__":
    main()
