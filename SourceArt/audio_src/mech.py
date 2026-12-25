"""
mech.py - synthesized mechanical / material elements: wooden creaks
(stick-slip friction), stone grinding, modal wood/bronze/stone impacts,
cloth and paper rustles, whooshes and ratchets.
"""
import numpy as np

from audiolib import (SR, N, tvec, lowpass, highpass, bandpass, resonator, res_bank, tv_filter,
                      smooth_noise, unit_curve, damped_modes, phase_from_freq, db2a, env_exp)
from nature import poisson_impulses


def _curve(x, n):
    """Accept scalar, callable(u) or array -> array of length n."""
    if callable(x):
        return x(np.linspace(0, 1, n))
    x = np.asarray(x, dtype=float)
    if x.ndim == 0:
        return np.full(n, float(x))
    if len(x) == n:
        return x
    return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(x)), x)


# --------------------------------------------------------------------------
# friction / creak
# --------------------------------------------------------------------------
def stick_slip(n, rate, rng, jitter=0.12, amp_jitter=0.35, amp=None):
    """Impulse train whose instantaneous rate (Hz) follows `rate` (array)."""
    x = np.zeros(n)
    amp = np.ones(n) if amp is None else amp
    t = 0.0
    while True:
        i = int(t * SR)
        if i >= n:
            break
        r = rate[i]
        if r < 1.0:
            t += 0.003
            continue
        x[i] += amp[i] * max(0.0, 1 + amp_jitter * rng.standard_normal())
        t += (1.0 / r) * max(0.2, 1 + jitter * rng.standard_normal())
    return x


WOOD_BODY = ([170, 330, 560, 820, 1180, 1650, 2400], [3.5, 6, 8, 9, 9, 8, 7],
             [0.7, 1.0, 0.9, 0.7, 0.5, 0.35, 0.2])


def creak(dur, rate, rng, body=WOOD_BODY, env=None, pitch=1.0, jitter=0.12, grain=0.0012, lp=4000.0,
          amp_jitter=0.3):
    """Wood creak: stick-slip pulses exciting a resonant body."""
    n = N(dur)
    rate = _curve(rate, n)
    env = np.ones(n) if env is None else _curve(env, n)
    x = stick_slip(n, rate, rng, jitter=jitter, amp_jitter=amp_jitter, amp=env)
    # each slip is a tiny noisy burst rather than a perfect impulse
    k = max(4, N(grain))
    burst = rng.standard_normal(k) * np.exp(-np.arange(k) / (k / 4))
    x = np.convolve(x, burst)[:n]
    fr, qs, gs = body
    y = res_bank(x, [f * pitch for f in fr], qs, gs)
    # resonator skirts leak the broadband slip pulses: keep the top end soft
    return lowpass(y, lp * pitch, 4)


# --------------------------------------------------------------------------
# grinding / scraping
# --------------------------------------------------------------------------
def grind(dur, intensity, rng, pitch=1.0, grit=1.0, body_amt=1.0, rumble=1.0, scrape=0.5,
          bright=4200.0):
    """Gritty stone-on-stone grind driven by an intensity curve (0..1)."""
    n = N(dur)
    I = np.clip(_curve(intensity, n), 0, 1)
    rough = unit_curve(smooth_noise(n, rng, 18.0), 0.35, 1.0)
    rate = (200 + 4200 * I) * rough
    g = poisson_impulses(n, rng, rate) * I
    crack = bandpass(g, 650, bright, 2)
    crack = lowpass(crack, bright * 0.9, 2)
    body = res_bank(g, [95 * pitch, 150 * pitch, 235 * pitch, 380 * pitch, 590 * pitch],
                    [2.5, 3, 3.5, 4, 4], [1.0, 0.9, 0.7, 0.5, 0.35])
    rmb = lowpass(rng.standard_normal(n), 220 * pitch, 3)
    rmb = highpass(rmb, 28, 2)
    rmb *= I * unit_curve(smooth_noise(n, rng, 9.0), 0.5, 1.0)
    scr = bandpass(rng.standard_normal(n), 350 * pitch, 2200 * pitch, 2)
    scr *= I * unit_curve(smooth_noise(n, rng, 40.0), 0.1, 1.0) ** 1.5
    parts = []
    for sig, amt in ((crack, grit), (body, body_amt), (rmb, rumble), (scr, scrape)):
        s = np.std(sig) + 1e-9
        parts.append(sig / s * amt)
    return sum(parts)


def metal_scrape(dur, intensity, rng, freqs=(1150, 2350, 3700, 5100), q=25.0, amt_noise=0.4):
    """Metal sliding on metal/stone: noise through narrow resonances, jittery."""
    n = N(dur)
    I = np.clip(_curve(intensity, n), 0, 1)
    rough = unit_curve(smooth_noise(n, rng, 35.0), 0.0, 1.0) ** 2
    exc = rng.standard_normal(n) * I * (0.3 + rough)
    tone = res_bank(exc, freqs, [q] * len(freqs), [1.0, 0.7, 0.45, 0.25])
    nz = bandpass(rng.standard_normal(n), 600, 4000, 2) * I * (0.4 + 0.6 * rough)
    y = tone / (np.std(tone) + 1e-9) + amt_noise * nz / (np.std(nz) + 1e-9)
    return lowpass(y, 6500, 2)


# --------------------------------------------------------------------------
# impacts (modal)
# --------------------------------------------------------------------------
def click_exc(rng, dur=0.003, lp=6000.0):
    k = max(4, N(dur))
    e = rng.standard_normal(k) * np.exp(-np.arange(k) / (k / 5))
    return lowpass(e, lp, 2)


def wood_knock(rng, f=220.0, dur=0.35, size=1.0, hard=1.0, click=0.5):
    ratios = np.array([1.0, 2.31, 3.86, 5.12, 6.9]) * (1 + 0.03 * rng.standard_normal(5))
    decays = np.array([0.07, 0.04, 0.025, 0.018, 0.012]) * size
    amps = np.array([1.0, 0.65, 0.45, 0.3, 0.18]) * np.array([1, hard, hard, hard ** 1.5, hard ** 2])
    y = damped_modes(f * ratios, amps, decays, dur, rng, attack=0.0006)
    c = click_exc(rng, 0.004, 3500 + 2500 * hard)
    y[:len(c)] += c * click * np.max(np.abs(y)) / (np.max(np.abs(c)) + 1e-9)
    return y


BRONZE = np.array([1.0, 1.48, 2.11, 2.59, 3.28, 4.09, 5.17, 6.3])


def metal_hit(rng, f=900.0, dur=0.8, decay=0.6, bright=0.6, ratios=BRONZE, damp_hi=1.6, click=0.3,
              doublet=0.004):
    """Bronze-ish modal hit with beating doublets."""
    k = len(ratios)
    r = ratios * (1 + 0.02 * rng.standard_normal(k))
    r[0] = 1.0
    decays = decay / (r ** damp_hi * 0.6 + 0.4)
    amps = (bright ** np.arange(k)) * rng.uniform(0.6, 1.0, k)
    amps[0] = 1.0
    fr = list(f * r) + list(f * r * (1 + doublet * rng.uniform(0.5, 1.5, k)))
    am = list(amps) + list(amps * 0.5)
    dc = list(decays) + list(decays * 0.9)
    y = damped_modes(fr, am, dc, dur, rng, attack=0.0004)
    c = click_exc(rng, 0.002, 7000)
    y[:len(c)] += c * click * np.max(np.abs(y)) / (np.max(np.abs(c)) + 1e-9)
    return lowpass(y, 9000, 2)


def thud(rng, f=60.0, dur=0.6, drop=0.35, decay=0.12, noise=0.6, nlp=500.0):
    """Heavy low impact: pitch-dropping sine + low-passed noise burst."""
    n = N(dur)
    t = tvec(n)
    fr = f * (1 + drop * np.exp(-t / 0.03))
    y = np.sin(phase_from_freq(fr)) * np.exp(-t / decay)
    nz = lowpass(rng.standard_normal(n), nlp, 2) * np.exp(-t / (decay * 0.4))
    y = y / (np.max(np.abs(y)) + 1e-9) + noise * nz / (np.max(np.abs(nz)) + 1e-9)
    a = N(0.002)
    y[:a] *= np.linspace(0, 1, a)
    return y


def stone_hit(rng, f=75.0, dur=0.8, weight=1.0, grit=0.5):
    """Stone block settling: thud + damped stone modes + gritty debris tail."""
    n = N(dur)
    y = thud(rng, f, dur, drop=0.4, decay=0.09 * weight + 0.04, noise=0.7, nlp=700)
    modes = damped_modes(np.array([2.1, 3.4, 5.3, 7.9]) * f * 2.2 * (1 + 0.04 * rng.standard_normal(4)),
                         [0.5, 0.35, 0.25, 0.15], [0.05, 0.035, 0.025, 0.015], dur, rng)
    y = y + modes
    # debris: decaying gritty crackle
    t = tvec(n)
    rate = 2500 * np.exp(-t / 0.08) + 150 * np.exp(-t / 0.35)
    g = poisson_impulses(n, rng, rate) * np.exp(-t / 0.25)
    deb = lowpass(bandpass(g, 900, 5000, 2), 4500, 2)
    y = y + grit * deb / (np.max(np.abs(deb)) + 1e-9) * 0.35
    return y


def ratchet(rng, times, f=2200.0, amp=1.0, body_f=700.0):
    """Pawl clicks at given times (s): small metal ticks with a body knock."""
    end = max(times) + 0.12
    y = np.zeros(N(end))
    for i, tt in enumerate(times):
        tick = metal_hit(rng, f * rng.uniform(0.95, 1.05), 0.08, decay=0.02, bright=0.4, click=0.25)
        tick = lowpass(tick, 6000, 2)
        body = wood_knock(rng, body_f, 0.08, size=0.4, hard=0.7, click=0.15) * 0.7
        s = N(tt)
        L = min(len(tick), len(y) - s)
        y[s:s + L] += (tick[:L] + body[:L]) * amp * rng.uniform(0.75, 1.0)
    return y


# --------------------------------------------------------------------------
# cloth, paper, whoosh
# --------------------------------------------------------------------------
def rustle(dur, rng, env, lo=300.0, hi=4000.0, crackle=300.0, crackle_amt=0.4, flutter=22.0):
    """Cloth / leather rustle: modulated band noise + soft crackle."""
    n = N(dur)
    e = _curve(env, n)
    fl = unit_curve(smooth_noise(n, rng, flutter), 0.15, 1.0) ** 1.5
    nz = bandpass(rng.standard_normal(n), lo, hi, 2) * e * fl
    g = poisson_impulses(n, rng, crackle * e * fl + 1) * e
    cr = bandpass(g, max(lo * 2, 900), min(hi * 1.5, 6000), 2)
    nz /= np.std(nz) + 1e-9
    cr /= np.std(cr) + 1e-9
    return lowpass(nz + crackle_amt * cr, hi * 1.2, 2)


def paper(dur, rng, env, crackle=900.0):
    """Paper handling: crisp crackles over a soft swish."""
    n = N(dur)
    e = _curve(env, n)
    fl = unit_curve(smooth_noise(n, rng, 30.0), 0.0, 1.0) ** 2
    g = poisson_impulses(n, rng, crackle * e * (0.2 + fl) + 1) * e
    cr = res_bank(g, [1800, 2900, 4300], [2, 2.5, 3], [1, 0.8, 0.5])
    sw = bandpass(rng.standard_normal(n), 700, 5000, 2) * e * (0.4 + 0.6 * fl)
    cr /= np.std(cr) + 1e-9
    sw /= np.std(sw) + 1e-9
    return lowpass(0.7 * cr + sw, 7000, 2)


def whoosh(dur, rng, f0, f1, q=1.2, env=None, lp=4500.0):
    """Band-pass noise sweep (paper/cloth air movement)."""
    n = N(dur)
    u = np.linspace(0, 1, n)
    fc = f0 * (f1 / f0) ** u
    e = np.sin(np.pi * u) ** 1.5 if env is None else _curve(env, n)
    y = tv_filter(rng.standard_normal(n), fc, q=q, kind="bp") * e
    return lowpass(y, lp, 4)
