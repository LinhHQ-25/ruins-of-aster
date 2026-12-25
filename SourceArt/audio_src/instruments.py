"""
instruments.py - small synthesized instruments for the score.

  pluck()    plucked zither (dan tranh-like) - additive string with pitch bends
  kalimba()  thumb-piano tine - fundamental + inharmonic tine partial
  litho()    stone lithophone bar (dan da-like) - free-bar modes with doublets
  bell()     soft bronze temple bell - hum/prime/tierce/quint/nominal partials
  pad()      warm detuned additive pad (stereo)
  drone()    soft sustained low drone (stereo, periodic over a loop)
  flute_line()  bamboo flute (sao-like) phrase: continuous pitch with slides,
                delayed vibrato, breath noise and tonguing chiff
"""
import numpy as np
import scipy.signal as sps

from audiolib import (SR, N, tvec, midi2hz, lowpass, bandpass, smoothstep, phase_from_freq,
                      fft_filter, mag_lp, mag_res, pan_mono)


def _ramp_in(y, sec=0.0015):
    k = min(len(y), max(2, N(sec)))
    y[:k] *= np.linspace(0, 1, k)
    return y


def _fade_end(y, sec=0.05):
    k = min(len(y), N(sec))
    y[-k:] *= np.cos(0.5 * np.pi * np.linspace(0, 1, k)) ** 2
    return y


def pluck(m, dur, rng, bright=0.5, decay=2.6, pos=0.17, bend=None, vib=None, inharm=0.00012, amp=1.0):
    """
    Plucked string. m: MIDI note. bend=(t_start, t_len, semitones) slides the
    pitch (dan tranh style 'nhan'); vib=(t_start, rate_hz, depth_semitones).
    """
    f0 = float(midi2hz(m))
    n = N(dur)
    t = tvec(n)
    semis = np.zeros(n)
    if bend is not None:
        for b in (bend if isinstance(bend[0], (tuple, list)) else [bend]):
            ts, tl, st = b
            semis += st * smoothstep((t - ts) / tl)
    if vib is not None:
        ts, rate, depth = vib
        semis += depth * np.sin(2 * np.pi * rate * t) * smoothstep((t - ts) / 0.4)
    ratio = 2.0 ** (semis / 12.0)
    ph = phase_from_freq(f0 * ratio)
    K = int(max(1, min(32, 7500 / f0)))
    y = np.zeros(n)
    for k in range(1, K + 1):
        a = abs(np.sin(k * np.pi * pos)) / k ** 1.05
        a /= 1 + (k * f0 / (1200 + 2600 * bright)) ** 2
        tau = decay / (1 + (k * f0 / 1700.0) ** 1.4)
        stretch = k * np.sqrt(1 + inharm * k * k)
        y += a * np.sin(stretch * ph + rng.uniform(0, 2 * np.pi)) * np.exp(-t / tau)
    # pick noise
    k = N(0.006)
    nz = bandpass(rng.standard_normal(k), 1500, 5000, 2) * np.exp(-np.arange(k) / (k / 4))
    y = y / (np.max(np.abs(y)) + 1e-9)
    y[:k] += nz * 0.05 * bright
    y = _ramp_in(y)
    return _fade_end(y) * amp


def kalimba(m, dur, rng, decay=1.6, amp=1.0, tine=0.2):
    f0 = float(midi2hz(m))
    n = N(dur)
    t = tvec(n)
    f = f0 * (1 + 0.004 * np.exp(-t / 0.04))
    ph = phase_from_freq(f)
    dec = decay * (440.0 / f0) ** 0.3
    y = np.sin(ph) * np.exp(-t / dec)
    y += 0.07 * np.sin(2 * ph + 0.3) * np.exp(-t / (dec * 0.3))
    if 5.93 * f0 < 12000:
        y += tine * np.sin(5.93 * ph + rng.uniform(0, 6)) * np.exp(-t / 0.08)
    if 11.7 * f0 < 12000:
        y += 0.04 * np.sin(11.7 * ph + rng.uniform(0, 6)) * np.exp(-t / 0.025)
    k = N(0.004)
    tick = lowpass(rng.standard_normal(k), 3500, 2) * np.exp(-np.arange(k) / (k / 4))
    y[:k] += tick * 0.08
    y = _ramp_in(y, 0.001)
    return _fade_end(y, 0.08) * amp


def litho(m, dur, rng, decay=1.0, hard=0.6, amp=1.0):
    """Stone bar: free-free modes 1 : 2.756 : 5.404 : 8.933 with slight mode splitting."""
    f0 = float(midi2hz(m))
    n = N(dur)
    t = tvec(n)
    ratios = [1.0, 2.756, 5.404, 8.933]
    amps = [1.0, 0.1 + 0.4 * hard, 0.18 * hard, 0.07 * hard]
    decs = [decay * (330.0 / f0) ** 0.35, decay * 0.3, decay * 0.12, decay * 0.06]
    y = np.zeros(n)
    for r, a, d in zip(ratios, amps, decs):
        fr = f0 * r
        if fr > 12000:
            continue
        sp = rng.uniform(0.002, 0.006)
        y += a * np.sin(2 * np.pi * fr * t + rng.uniform(0, 6)) * np.exp(-t / d)
        y += 0.35 * a * np.sin(2 * np.pi * fr * (1 + sp) * t + rng.uniform(0, 6)) * np.exp(-t / (d * 0.8))
    k = N(0.008)
    tok = lowpass(rng.standard_normal(k), 2200, 2) * np.exp(-np.arange(k) / (k / 4))
    y = y / (np.max(np.abs(y)) + 1e-9)
    y[:k] += tok * 0.25 * hard
    y = _ramp_in(y, 0.001)
    return _fade_end(y, 0.1) * amp


def bell(m, dur, rng, soft=0.6, decay=5.0, amp=1.0):
    """Soft bronze bell; m is the strike (prime) pitch."""
    f0 = float(midi2hz(m))
    n = N(dur)
    t = tvec(n)
    parts = [(0.5, 0.7, 1.4), (1.0, 1.0, 1.0), (1.19, 0.45, 0.7), (1.5, 0.3, 0.55), (2.0, 0.5 * soft, 0.4),
             (2.52, 0.22 * soft, 0.25), (3.0, 0.15 * soft, 0.18), (4.07, 0.07 * soft, 0.1)]
    y = np.zeros(n)
    for r, a, dfac in parts:
        fr = f0 * r
        if fr > 12000:
            continue
        beat = rng.uniform(0.3, 1.6)
        d = decay * dfac
        y += a * np.sin(2 * np.pi * fr * t + rng.uniform(0, 6)) * np.exp(-t / d)
        y += 0.5 * a * np.sin(2 * np.pi * (fr + beat) * t + rng.uniform(0, 6)) * np.exp(-t / d)
    k = N(0.01)
    strike = lowpass(rng.standard_normal(k), 2500, 2) * np.exp(-np.arange(k) / (k / 4))
    y = y / (np.max(np.abs(y)) + 1e-9)
    y[:k] += strike * 0.12
    y = _ramp_in(y, 0.002)
    return _fade_end(y, 0.3) * amp


def pad(midis, dur, rng, attack=2.0, release=2.5, bright=0.5, detune=7.0, voices=3, amp=1.0,
        width=0.9, lp=2600.0):
    """Warm additive pad, stereo. Returns length dur + release."""
    n = N(dur + release)
    t = tvec(n)
    env = np.ones(n)
    na = N(attack)
    env[:na] = np.sin(0.5 * np.pi * np.linspace(0, 1, na)) ** 2
    nr = N(release)
    env[n - nr:] *= np.cos(0.5 * np.pi * np.linspace(0, 1, nr)) ** 2
    out = np.zeros((n, 2))
    fmax = 1400 + 2200 * bright
    for m in midis:
        f = float(midi2hz(m))
        K = int(max(1, min(14, fmax / f)))
        for v in range(voices):
            c = (v - (voices - 1) / 2) * detune + rng.normal(0, 1.0)
            fv = f * 2 ** (c / 1200)
            drift = 1 + 0.0007 * np.sin(2 * np.pi * rng.uniform(0.08, 0.25) * t + rng.uniform(0, 6))
            ph = phase_from_freq(fv * drift)
            s = np.zeros(n)
            for k in range(1, K + 1):
                a = 1.0 / k ** 1.7 / (1 + (k * f / fmax) ** 2)
                s += a * np.sin(k * ph + rng.uniform(0, 2 * np.pi))
            s *= 1 + 0.12 * np.sin(2 * np.pi * rng.uniform(0.1, 0.3) * t + rng.uniform(0, 6))
            p = ((v / max(1, voices - 1)) - 0.5) * 2 * width if voices > 1 else 0.0
            out += pan_mono(s, p)
    out *= env[:, None]
    out = lowpass(out, lp, 2)
    return out / (len(midis) * voices) * amp * 3.0


def drone(midis, n, rng, amp=1.0, breathe_cycles=6, lp=900.0):
    """Sustained soft drone over n samples, periodic (for loops)."""
    t = tvec(n)
    total = n / SR
    out = np.zeros((n, 2))
    for i, m in enumerate(midis):
        f = float(midi2hz(m))
        # snap frequency so the drone is exactly periodic over the loop
        f = round(f * total) / total
        for side, p in ((0, -0.5), (1, 0.5)):
            fv = f + (round(0.15 * total) / total) * (1 if side else -1)
            s = np.zeros(n)
            for k, a in ((1, 1.0), (2, 0.35), (3, 0.12), (4, 0.06), (5, 0.03)):
                s += a * np.sin(2 * np.pi * k * fv * t + rng.uniform(0, 6))
            br = 0.75 + 0.25 * np.sin(2 * np.pi * (breathe_cycles + i) * t / total + rng.uniform(0, 6))
            out += pan_mono(s * br, p)
    out = fft_filter(out, lambda ff: mag_lp(ff, lp, 2))
    return out / len(midis) * amp


def flute_line(notes, rng, total, vib_rate=5.2, vib_depth=0.2, breath=0.22, bright=0.3, port=0.018):
    """
    Bamboo-flute phrase. notes: list of dicts with keys
      t (s), d (s), m (MIDI), a (amp, default 1), legato (bool),
      grace (MIDI of a short upper grace note), scoop (semitones bend-in).
    Returns mono signal of length `total` seconds.
    """
    n = N(total)
    t = tvec(n)
    pitch = np.full(n, np.nan)
    amp = np.zeros(n)
    vibe = np.zeros(n)
    chiff = np.zeros(n)
    notes = sorted(notes, key=lambda x: x["t"])
    for i, nt in enumerate(notes):
        s, e = N(nt["t"]), min(n, N(nt["t"] + nt["d"]))
        if e <= s:
            continue
        m = nt["m"]
        L = e - s
        seg = np.full(L, float(m))
        if nt.get("scoop"):
            k = min(L, N(0.14))
            seg[:k] = m - nt["scoop"] * (1 - smoothstep(np.linspace(0, 1, k)))
        if nt.get("grace") is not None:
            k = min(L // 2, N(0.07))
            seg[:k] = nt["grace"]
        pitch[s:e] = seg
        a = nt.get("a", 1.0)
        legato = nt.get("legato", False)
        att = N(0.02 if legato else 0.07)
        rel = N(0.12)
        env = np.ones(L + rel)
        env[:att] = np.sin(0.5 * np.pi * np.linspace(0, 1, att)) ** 2 if att > 0 else 1
        u = np.linspace(0, 1, L)
        env[:L] *= 0.9 + 0.1 * np.sin(np.pi * u)  # gentle swell
        if L > N(1.5):  # long notes: a soft decay-swell
            env[:L] *= 1 - 0.18 * u + 0.12 * smoothstep((u - 0.6) / 0.4)
        env[L:] = np.cos(0.5 * np.pi * np.linspace(0, 1, rel)) ** 2
        env *= a
        ee = min(n, s + len(env))
        amp[s:ee] = np.maximum(amp[s:ee], env[:ee - s])
        vs = N(0.3)
        vibe[s:e] = smoothstep((np.arange(L) - vs) / N(0.5))
        if not legato:
            k = min(N(0.05), n - s)
            tt = np.arange(k) / SR
            chiff[s:s + k] += a * (1 - np.exp(-tt / 0.004)) * np.exp(-tt / 0.012)
    # fill pitch gaps (hold previous) and glide between notes
    idx = np.where(~np.isnan(pitch), np.arange(n), 0)
    np.maximum.accumulate(idx, out=idx)
    first = np.argmax(~np.isnan(pitch))
    pitch[:first] = pitch[first]
    pitch = pitch[idx]
    alpha = 1 - np.exp(-1.0 / (port * SR))
    pitch = sps.lfilter([alpha], [1, alpha - 1], pitch - pitch[0]) + pitch[0]
    vib = vib_depth * vibe * np.sin(2 * np.pi * vib_rate * t + 0.6 * np.sin(2 * np.pi * 0.3 * t))
    f = midi2hz(pitch + vib)
    ph = phase_from_freq(f)
    amp_s = sps.lfilter([1 - np.exp(-1 / (0.008 * SR))], [1, -np.exp(-1 / (0.008 * SR))], amp)
    tone = (np.sin(ph) + (0.18 + 0.25 * bright * amp_s) * np.sin(2 * ph + 0.4)
            + 0.07 * amp_s * np.sin(3 * ph + 1.1) + 0.025 * np.sin(4 * ph + 2.0))
    nb = lowpass(rng.standard_normal(n), 180, 2)
    nb /= np.std(nb) + 1e-9
    pitched_breath = nb * np.sin(ph) * 0.35
    air = bandpass(rng.standard_normal(n), 1200, 5500, 2)
    air /= np.std(air) + 1e-9
    y = (tone + breath * pitched_breath + breath * 0.06 * air) * amp_s
    ch = bandpass(rng.standard_normal(n) * chiff, 1800, 5000, 2) * 0.25
    y = y + ch
    return lowpass(y, 7000, 2)
