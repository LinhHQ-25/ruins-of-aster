"""
nature.py - synthesized natural sound elements: birds, insects, wind, leaves
and water (bubble model + filtered noise).
"""
import numpy as np

from audiolib import (SR, N, tvec, phase_from_freq, fft_filter, mag_bp, mag_lp, mag_hp,
                      mag_res, smooth_noise, unit_curve, Timeline, white, pink, brown,
                      lowpass, db2a)

# ==========================================================================
# Birds
# ==========================================================================


def _elem(dur, f0, f1, shape="lin", peak=0.3, amp=1.0, vib=(0.0, 0.0),
          harm=((1, 1.0), (2, 0.05)), fm=(0.0, 0.0), rng=None):
    """One tonal syllable with a frequency trajectory and smooth envelope."""
    n = max(8, N(dur))
    u = np.linspace(0, 1, n)
    t = tvec(n)
    if shape == "lin":
        f = f0 + (f1 - f0) * u
    elif shape == "exp":
        f = f0 * (f1 / f0) ** u
    elif shape == "arch":
        f = f0 + (f1 - f0) * np.sin(np.pi * u)
    elif shape == "hook":
        f = f0 + (f1 - f0) * u ** 3
    elif shape == "slur":
        f = f0 + (f1 - f0) * (0.5 - 0.5 * np.cos(np.pi * u))
    else:
        f = np.full(n, f0)
    if vib[1] > 0:
        f = f * (1 + vib[1] * np.sin(2 * np.pi * vib[0] * t))
    if fm[1] > 0:  # "liquid" fast FM
        f = f * (1 + fm[1] * np.sin(2 * np.pi * fm[0] * t + 1.0))
    ph = phase_from_freq(f)
    y = np.zeros(n)
    for k, a in harm:
        y += a * np.sin(k * ph)
    env = np.where(u < peak, np.sin(0.5 * np.pi * u / peak) ** 2,
                   np.cos(0.5 * np.pi * np.clip((u - peak) / (1 - peak), 0, 1)) ** 1.5)
    return y * env * amp


def _seq(parts):
    """parts: list of (signal, gap_after_sec) -> concatenated signal."""
    out = []
    for sig, gap in parts:
        out.append(sig)
        out.append(np.zeros(N(max(gap, 0.0))))
    return np.concatenate(out)


class Bird:
    """A bird individual: species + persistent song template, renders varied songs."""

    SPECIES = ["whistler", "trill", "warbler", "dove", "bulbul", "pewee", "chip", "rising"]

    def __init__(self, species, rng, pitch=1.0):
        self.sp = species
        self.pitch = pitch
        r = rng
        if species == "whistler":
            k = r.integers(3, 6)
            self.tpl = []
            for _ in range(k):
                f0 = r.uniform(1900, 3300) * pitch
                self.tpl.append(dict(f0=f0, f1=f0 * r.uniform(0.8, 1.25),
                                     shape=r.choice(["lin", "arch", "slur", "exp"]),
                                     dur=r.uniform(0.12, 0.32), gap=r.uniform(0.04, 0.13),
                                     vib=(r.uniform(25, 45), r.uniform(0, 0.018)),
                                     amp=r.uniform(0.6, 1.0)))
        elif species == "trill":
            fh = r.uniform(3800, 4800) * pitch
            self.tpl = dict(fh=fh, fl=fh * r.uniform(0.62, 0.78), ed=r.uniform(0.026, 0.04),
                            rate=r.uniform(11, 17), count=int(r.integers(8, 15)),
                            drift=r.uniform(0.9, 1.05))
        elif species == "warbler":
            self.tpl = []
            for _ in range(r.integers(7, 12)):
                f0 = r.uniform(2600, 4800) * pitch
                self.tpl.append(dict(f0=f0, f1=f0 * r.uniform(0.7, 1.35),
                                     shape=r.choice(["lin", "arch", "hook", "exp"]),
                                     dur=r.uniform(0.03, 0.085), gap=r.uniform(0.012, 0.035),
                                     amp=r.uniform(0.5, 1.0)))
        elif species == "dove":
            self.tpl = dict(f=r.uniform(470, 590) * pitch, reps=int(r.integers(1, 3)))
        elif species == "bulbul":
            self.tpl = []
            for _ in range(r.integers(4, 7)):
                f0 = r.uniform(1500, 2900) * pitch
                up = r.random() < 0.6
                self.tpl.append(dict(f0=f0, f1=f0 * (r.uniform(1.15, 1.5) if up else r.uniform(0.7, 0.88)),
                                     shape=r.choice(["arch", "hook", "slur"]),
                                     dur=r.uniform(0.07, 0.18), gap=r.uniform(0.02, 0.07),
                                     fm=(r.uniform(60, 140), r.uniform(0.03, 0.09)),
                                     amp=r.uniform(0.6, 1.0)))
        elif species == "pewee":
            self.tpl = dict(f=r.uniform(2500, 3100) * pitch, reps=int(r.integers(2, 4)))
        elif species == "chip":
            self.tpl = dict(f=r.uniform(3400, 4600) * pitch)
        elif species == "rising":
            self.tpl = dict(f=r.uniform(850, 1250) * pitch, reps=int(r.integers(3, 6)))

    def sing(self, r):
        sp, T = self.sp, self.tpl
        j = lambda s=0.025: 1 + r.normal(0, s)
        harm_pure = ((1, 1.0), (2, 0.04), (3, 0.01))
        if sp == "whistler":
            notes = T if r.random() > 0.3 else T[:-1]
            parts = []
            for nt in notes:
                parts.append((_elem(nt["dur"] * j(0.06), nt["f0"] * j(), nt["f1"] * j(), nt["shape"],
                                    peak=0.25, amp=nt["amp"] * j(0.1), vib=nt["vib"], harm=harm_pure),
                              nt["gap"] * j(0.1)))
            y = _seq(parts)
        elif sp == "trill":
            cnt = max(5, T["count"] + int(r.integers(-2, 3)))
            per = 1.0 / (T["rate"] * j(0.04))
            parts = []
            for i in range(cnt):
                u = i / max(1, cnt - 1)
                sc = 1 + (T["drift"] - 1) * u
                a = np.sin(np.pi * (0.15 + 0.8 * u)) ** 0.7
                e = _elem(T["ed"], T["fh"] * sc * j(0.01), T["fl"] * sc * j(0.01), "exp",
                          peak=0.2, amp=a, harm=harm_pure)
                parts.append((e, per - T["ed"]))
            y = _seq(parts)
        elif sp == "warbler":
            parts = []
            for nt in T:
                if r.random() < 0.15:
                    continue
                f0 = nt["f0"] * j(0.03)
                parts.append((_elem(nt["dur"] * j(0.08), f0, nt["f1"] * j(0.03), nt["shape"],
                                    peak=0.3, amp=nt["amp"], harm=harm_pure), nt["gap"] * j(0.1)))
            y = _seq(parts)
        elif sp == "dove":
            f = T["f"] * j(0.01)
            hh = ((1, 1.0), (2, 0.22), (3, 0.05))
            phrase = _seq([
                (_elem(0.2 * j(0.05), f * 0.97, f * 1.02, "arch", peak=0.4, amp=0.6, harm=hh), 0.07),
                (_elem(0.42 * j(0.05), f * 1.04, f * 0.97, "slur", peak=0.3, amp=1.0, harm=hh,
                       vib=(28, 0.012)), 0.1),
                (_elem(0.33 * j(0.05), f * 0.98, f * 0.9, "lin", peak=0.3, amp=0.7, harm=hh), 0.0)])
            reps = T["reps"] + (1 if r.random() < 0.3 else 0)
            y = _seq([(phrase, 0.75 * j(0.05))] * reps)
            # breathy component
            br = fft_filter(r.standard_normal(len(y)), lambda ff: mag_res(ff, f * 1.3, 2.0))
            env = np.abs(y)
            env = fft_filter(env, lambda ff: mag_lp(ff, 30, 2))
            y = y + 0.18 * br * env / (np.max(env) + 1e-9)
        elif sp == "bulbul":
            parts = []
            for nt in T:
                parts.append((_elem(nt["dur"] * j(0.06), nt["f0"] * j(0.02), nt["f1"] * j(0.02),
                                    nt["shape"], peak=0.3, amp=nt["amp"], fm=nt["fm"],
                                    harm=((1, 1.0), (2, 0.08), (3, 0.02))), nt["gap"] * j(0.1)))
            y = _seq(parts)
        elif sp == "pewee":
            f = T["f"] * j(0.015)
            call = _seq([(_elem(0.17 * j(0.05), f * 0.9, f * 1.18, "slur", peak=0.6, harm=harm_pure), 0.05),
                         (_elem(0.28 * j(0.05), f * 1.12, f * 0.78, "slur", peak=0.2, amp=0.85,
                                harm=harm_pure), 0.0)])
            reps = max(1, T["reps"] + int(r.integers(-1, 2)))
            y = _seq([(call, 0.45 * j(0.05))] * reps)
        elif sp == "chip":
            parts = []
            for _ in range(int(r.integers(1, 4))):
                f = T["f"] * j(0.03)
                parts.append((_elem(r.uniform(0.012, 0.02), f, f * 0.72, "exp", peak=0.15, harm=harm_pure),
                              r.uniform(0.09, 0.3)))
            y = _seq(parts)
        elif sp == "rising":
            parts = []
            reps = max(2, T["reps"] + int(r.integers(-1, 2)))
            for i in range(reps):
                f = T["f"] * (1.045 ** i) * j(0.01)
                syl = _seq([(_elem(0.11, f, f * 1.05, "lin", peak=0.3, amp=0.7,
                                   harm=((1, 1.0), (2, 0.1), (3, 0.03))), 0.04),
                            (_elem(0.28, f * 0.98, f * 1.32, "slur", peak=0.45, amp=0.9 + 0.05 * i,
                                   harm=((1, 1.0), (2, 0.1), (3, 0.03))), 0.0)])
                parts.append((syl, 0.6 * j(0.05)))
            y = _seq(parts)
        else:
            y = np.zeros(N(0.1))
        # tiny amplitude flutter, normalise
        fl = 1 + 0.08 * np.sin(2 * np.pi * r.uniform(8, 18) * tvec(len(y)) + r.uniform(0, 6))
        y = y * fl
        return y / (np.max(np.abs(y)) + 1e-12)


def distance_filter(y, dist):
    """dist 0 (close) .. 1 (far): air absorption low-pass + gentle high-pass."""
    fc = 9500 * (1 - 0.62 * dist)
    y = lowpass(y, fc, 2)
    return y


# ==========================================================================
# Insects
# ==========================================================================


def pulse_train(n, rate, rng, jitter=0.05, amp_jit=0.2):
    """Impulse train (circular) at `rate` Hz with timing/amplitude jitter."""
    x = np.zeros(n)
    t = rng.uniform(0, 1.0 / rate)
    while t * SR < n:
        x[int(t * SR)] += 1 + amp_jit * rng.standard_normal()
        t += (1.0 / rate) * (1 + jitter * rng.standard_normal())
    return x


def cicada(n, rng, fc=4200.0, q=14.0, pulse_rate=160.0, am_rate=0.0, am_depth=0.0, noise=0.25):
    """
    Cicada-like buzz: a regular tymbal click train exciting a fairly narrow
    abdominal resonance (circular / loopable), plus a little noisy hiss.
    """
    p = pulse_train(n, pulse_rate, rng, jitter=0.03, amp_jit=0.12)
    y = fft_filter(p, lambda f: (mag_res(f, fc, q) + 0.35 * mag_res(f, fc * 1.48, q * 0.8))
                   * mag_lp(f, 7000, 2))
    y /= np.std(y) + 1e-9
    nz = fft_filter(rng.standard_normal(n), lambda f: mag_res(f, fc, 4.0) * mag_lp(f, 6500, 2))
    y = y + noise * nz / (np.std(nz) + 1e-9)
    if am_rate > 0:
        t = tvec(n)
        y *= 1 - am_depth * (0.5 + 0.5 * np.sin(2 * np.pi * am_rate * t)) ** 2
    return y / (np.std(y) + 1e-9)


def cricket_chirp(rng, f=4500.0, pulses=3, pulse_dur=0.016, pulse_gap=0.022):
    parts = []
    for i in range(pulses):
        e = _elem(pulse_dur * (1 + 0.05 * rng.standard_normal()), f, f * 0.985, "lin", peak=0.35,
                  amp=1.0 - 0.12 * i, harm=((1, 1.0), (2, 0.02)))
        parts.append((e, pulse_gap))
    return _seq(parts)


def cricket_layer(n, rng, f=4500.0, rate=2.2, jitter=0.06, circular=True):
    tl = Timeline(n, 1, circular=circular)
    t = rng.uniform(0, 1 / rate)
    pulses = int(rng.integers(3, 5))
    while t < n / SR:
        a = 0.85 + 0.15 * rng.random()
        tl.add(cricket_chirp(rng, f * (1 + 0.003 * rng.standard_normal()), pulses), t, gain=a)
        t += (1 / rate) * (1 + jitter * rng.standard_normal())
    return tl.buf


# ==========================================================================
# Wind and leaves
# ==========================================================================


def poisson_impulses(n, rng, rate_curve, heavy=1.5, cap=2.0):
    """Sparse random impulses, rate_curve in events/s (array or scalar)."""
    p = np.broadcast_to(np.asarray(rate_curve, dtype=float), (n,)) / SR
    mask = rng.random(n) < p
    amps = np.minimum(rng.pareto(3.0, n) * heavy + 0.3, cap)
    sign = rng.choice([-1.0, 1.0], n)
    return mask * amps * sign


def leaves(n, rng, gust, lo=1300, hi=6500, density=900.0, cont=0.6):
    """Leaf rustle: dense filtered micro-impacts + continuous hiss, follows gust (0..1)."""
    flutter = unit_curve(smooth_noise(n, rng, 5.0), 0.25, 1.0)
    rate = 40 + density * gust ** 1.6 * flutter
    g = poisson_impulses(n, rng, rate, heavy=1.0, cap=1.6) * (0.25 + 0.75 * gust)
    # spread every impulse into a ~3 ms decaying noise grain (circular convolution)
    k = N(0.003)
    grain = np.zeros(n)
    grain[:k] = rng.standard_normal(k) * np.exp(-np.arange(k) / (k / 3))
    g = np.fft.irfft(np.fft.rfft(g) * np.fft.rfft(grain), n)
    # each micro-impact is a soft ~3 ms grain, not a bare impulse
    ticks = fft_filter(g, lambda f: mag_bp(f, lo, hi, 2) * mag_res(f, 2800, 0.8) * mag_lp(f, hi * 0.8, 4))
    hiss = fft_filter(rng.standard_normal(n), lambda f: mag_bp(f, lo * 0.8, hi, 2) / np.sqrt(np.maximum(f, 200) / 1000))
    hiss *= (0.15 + 0.85 * gust) * (0.6 + 0.4 * flutter)
    ticks /= np.std(ticks) + 1e-9
    hiss /= np.std(hiss) + 1e-9
    return ticks * 0.5 + hiss * cont


def wind_body(n, rng, gust, fc=380.0):
    w = fft_filter(rng.standard_normal(n), lambda f: mag_bp(f, 40, fc, 2) / np.sqrt(np.maximum(f, 40) / 100))
    w /= np.std(w) + 1e-9
    return w * (0.25 + 0.75 * gust)


# ==========================================================================
# Water
# ==========================================================================


def bubble(f0, rng, amp=1.0, xi=None, max_dur=0.2):
    """Single bubble (van den Doel style): rising damped sinusoid."""
    d = 0.043 * f0 + 0.0014 * f0 ** 1.5
    tau = 1.0 / d
    xi = rng.uniform(0.08, 0.35) if xi is None else xi
    n = max(16, N(min(5.5 * tau, max_dur)))
    t = tvec(n)
    f = f0 * (1 + xi * d * t)
    y = np.sin(phase_from_freq(f)) * np.exp(-t / tau)
    k = min(n, max(3, N(0.0006)))
    y[:k] *= np.linspace(0, 1, k)
    return amp * y


def bubble_layer(n, rng, rate, fmin, fmax, circular=True, rate_curve=None, amp_exp=0.6,
                 xi=(0.08, 0.35), lo_bias=1.0, spread=0.0):
    """Many bubbles with log-distributed sizes. rate_curve (0..1 array) modulates density."""
    tl = Timeline(n, 1, circular=circular)
    total = int(rate * n / SR)
    if rate_curve is not None:
        cdf = np.cumsum(rate_curve + 1e-6)
        cdf /= cdf[-1]
        pos = np.searchsorted(cdf, rng.random(total))
    else:
        pos = rng.integers(0, n, total)
    lf0, lf1 = np.log(fmin), np.log(fmax)
    for p in pos:
        u = rng.random() ** lo_bias
        f0 = np.exp(lf0 + (lf1 - lf0) * u)
        a = (fmin / f0) ** amp_exp * (rng.lognormal(0, spread) if spread > 0 else rng.uniform(0.3, 1.0))
        tl.add(bubble(f0, rng, a, xi=rng.uniform(*xi)), int(p))
    return tl.buf


def water_noise(n, rng, lo, hi, tilt=0.5, mod_rate=4.0, mod_depth=0.4):
    """Broadband flowing-water noise with fast random level modulation (circular)."""
    w = fft_filter(rng.standard_normal(n),
                   lambda f: mag_bp(f, lo, hi, 2) / (np.maximum(f, lo) / lo) ** (tilt * 0.5))
    w /= np.std(w) + 1e-9
    m = unit_curve(smooth_noise(n, rng, mod_rate), 1 - mod_depth, 1.0)
    return w * m


def drip(rng, f0=None, dist=0.5):
    """Water drop into a puddle: tiny impact + rising bubble 'plink'."""
    f0 = f0 or rng.uniform(900, 2200)
    b = bubble(f0, rng, 1.0, xi=rng.uniform(0.25, 0.6), max_dur=0.12)
    imp = np.zeros(len(b))
    k = N(0.003)
    imp[:k] = rng.standard_normal(k) * np.exp(-np.arange(k) / (0.0006 * SR)) * 0.4
    imp = lowpass(imp, 5000, 2)
    y = b + imp
    # sometimes a second smaller bubble shortly after
    if rng.random() < 0.5:
        b2 = bubble(f0 * rng.uniform(1.2, 1.8), rng, 0.35, max_dur=0.06)
        o = N(rng.uniform(0.01, 0.03))
        y2 = np.zeros(max(len(y), o + len(b2)))
        y2[:len(y)] += y
        y2[o:o + len(b2)] += b2
        y = y2
    return y / (np.max(np.abs(y)) + 1e-9)
