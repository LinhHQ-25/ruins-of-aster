"""
gen_ambience.py - stereo ambience beds (seamless loops).

  amb_forest_day.ogg      wind in leaves + distant varied birds + faint insects
  amb_forest_birds.ogg    sparse closer bird calls only (crossfade layer)
  amb_insects_warm.ogg    warm afternoon cicada / cricket bed
  amb_temple_interior.ogg stone hall room tone, wind moan, distant drips
  amb_camp.ogg            canvas flaps, wood creaks, lantern hiss, soft forest

All layers are generated circularly (periodic noise, wrapped events, circular
reverb), so the loop end flows into the start.
"""
import numpy as np

from audiolib import (SR, N, loop_len, tvec, fft_filter, mag_bp, mag_lp, mag_hp, mag_res,
                      smooth_noise, unit_curve, Timeline, make_ir, reverb, pan_mono, master,
                      save, db2a, rms, pink, brown, stft_noise, rotate_for_seam, seam_metrics,
                      stereo_width, lowpass)
from nature import (Bird, distance_filter, cicada, cricket_layer, leaves, wind_body, drip,
                    bubble_layer)
from mech import creak, WOOD_BODY, rustle


def schedule(rng, total, mean_gap, length, margin=0.6, first=None, jitter=(0.45, 1.6)):
    """Event start times inside [margin, total - margin - length]."""
    times = []
    t = first if first is not None else rng.uniform(margin, mean_gap)
    while t + length < total - margin:
        times.append(t)
        t += length + mean_gap * rng.uniform(*jitter)
    return times


def bird_bus(n, rng, flock, total, busy, ir, wet_scale=1.0):
    """Render a set of bird individuals into a stereo bus with distance + reverb."""
    dry = Timeline(n, 2, circular=True)
    send = Timeline(n, 2, circular=True)
    for bird, pan, dist, gap, gain in flock:
        # estimate a typical song length for scheduling
        t = rng.uniform(0.8, gap)
        while True:
            song = bird.sing(rng)
            L = len(song) / SR + 0.3
            if t + L > total - 0.7:
                break
            y = distance_filter(song, dist) * gain * rng.uniform(0.7, 1.0)
            p = float(np.clip(pan + rng.normal(0, 0.05), -1, 1))
            dry.add(y * (1 - 0.55 * dist), t, pan=p)
            send.add(y * (0.35 + 0.65 * dist) * wet_scale, t, pan=p)
            busy[N(t):N(t + L)] = True
            # occasional reply from a neighbour of the same species
            if rng.random() < 0.18 and t + 2 * L + 1.5 < total - 0.7:
                t2 = t + L + rng.uniform(0.3, 1.2)
                y2 = distance_filter(bird.sing(rng), min(1, dist + 0.15)) * gain * 0.7
                dry.add(y2 * 0.5, t2, pan=-p * 0.8)
                send.add(y2 * 0.8 * wet_scale, t2, pan=-p * 0.8)
                busy[N(t2):N(t2 + L)] = True
                t = t2
            t += L + gap * rng.uniform(0.5, 1.7)
    wet = reverb(send.buf, ir, wet=1.9, dry=0.0, circular=True)
    return dry.buf + wet


# ==========================================================================
def _gibbon(rng):
    """Distant gibbon great-call: rising whoops that speed up into a bubbling climax."""
    from nature import _elem, _seq
    k = rng.integers(7, 11)
    parts = []
    for i in range(k):
        u = i / (k - 1)
        f0 = 480 + 220 * u + rng.uniform(-20, 20)
        f1 = f0 * (1.55 + 0.35 * u)
        d = 0.42 - 0.22 * u
        parts.append((_elem(d, f0, f1, shape="arch", peak=0.45, amp=0.6 + 0.4 * u, harm=((1, 1.0), (2, 0.18), (3, 0.05))),
                      0.28 - 0.18 * u))
    for i in range(rng.integers(4, 7)):
        parts.append((_elem(0.11, 1050, 1350, shape="arch", peak=0.4, amp=0.9, harm=((1, 1.0), (2, 0.12))), 0.04))
    parts.append((_elem(0.5, 900, 520, shape="slur", peak=0.2, amp=0.6, harm=((1, 1.0), (2, 0.15))), 0.0))
    return _seq(parts)


def _barbet(rng):
    """Barbet: a long run of hollow 'took' notes."""
    from nature import _elem, _seq
    f = rng.uniform(560, 720)
    k = rng.integers(10, 22)
    gap = rng.uniform(0.22, 0.32)
    return _seq([(_elem(0.075, f * 1.04, f, shape="lin", peak=0.15, amp=1.0, harm=((1, 1.0), (2, 0.25), (3, 0.08))), gap) for _ in range(k)])


def _koel(rng):
    """Koel: 'ko-el' pairs climbing in pitch."""
    from nature import _elem, _seq
    parts = []
    base = rng.uniform(640, 720)
    for i in range(rng.integers(4, 7)):
        f = base * (1 + 0.07 * i)
        parts.append((_elem(0.16, f * 0.85, f, shape="exp", peak=0.3, amp=0.8), 0.05))
        parts.append((_elem(0.32, f, f * 1.45, shape="slur", peak=0.55, amp=1.0, harm=((1, 1.0), (2, 0.1))), 0.42 - 0.03 * i))
    return _seq(parts)


def _woodpecker(rng):
    """Woodpecker drum on dead wood: a fast decelerating roll."""
    k = rng.integers(14, 22)
    rate = rng.uniform(16, 22)
    t = np.cumsum(np.full(k, 1.0 / rate) * np.linspace(0.9, 1.15, k))
    n = N(t[-1] + 0.15)
    y = np.zeros(n)
    for i, tt in enumerate(t):
        j = N(tt)
        if j < n:
            y[j] = (1.0 - 0.45 * i / k) * rng.uniform(0.8, 1.0)
    grain = np.exp(-np.arange(N(0.012)) / N(0.003)) * rng.standard_normal(N(0.012))
    y = np.convolve(y, grain)[:n]
    return fft_filter(y, lambda f: mag_bp(f, 500, 3200, 2) * (0.4 + mag_res(f, 1150, 4.0)))


def forest_day():
    """Wild forest, sunny afternoon: wind in the high canopy (smooth gusts, not patter), many birds, a distant gibbon troop,
    barbets, a koel, a woodpecker and faint cicadas. Chapter I is dry and sunny, so nothing in this bed may read as rain."""
    rng = np.random.default_rng(1001)
    n = loop_len(90)
    total = n / SR
    g = unit_curve(smooth_noise(n, rng, 0.05), 0, 1) ** 1.4
    g = 0.12 + 0.88 * g
    gl, gr = g, np.roll(g, N(1.3))
    # canopy: mostly continuous, low-passed hiss (cont high, few micro-impacts) so it reads as wind, never as rain
    lv = np.stack([leaves(n, rng, gl, lo=500, hi=3600, density=90, cont=1.6), leaves(n, rng, gr, lo=500, hi=3600, density=90, cont=1.6)], axis=1)
    lv = fft_filter(lv, lambda f: mag_lp(f, 2600, 3))
    body = np.stack([wind_body(n, rng, gl, fc=300), wind_body(n, rng, gr, fc=300)], axis=1)
    bed = lv / rms(lv) * 0.8 + body / rms(body) * 0.6
    bed = fft_filter(bed, lambda f: mag_lp(f, 4500, 3) * mag_hp(f, 35, 2))
    bed_rms = rms(bed)

    ins = cicada(n, rng, fc=3700, q=10, pulse_rate=150, noise=0.6)
    ins *= unit_curve(smooth_noise(n, rng, 0.03), 0.3, 1.0)
    ins = fft_filter(ins, lambda f: mag_lp(f, 5000, 2))
    insects = np.stack([ins, np.roll(ins, N(0.37))], axis=1)
    insects = insects / rms(insects) * bed_rms * db2a(-15)

    ir = make_ir(1.8, rng, predelay=0.025, bright=0.35, early=6, er_gain=0.3)
    busy = np.zeros(n, bool)
    B = lambda sp, p=1.0: Bird(sp, rng, p)
    peak = bed_rms * db2a(13)
    flock = [  # bird, pan, distance, mean gap (s), gain
        (B("whistler"), -0.6, 0.6, 8.0, peak),
        (B("dove", 0.95), 0.45, 0.8, 14.0, peak * 0.9),
        (B("trill"), 0.72, 0.7, 11.0, peak * 0.8),
        (B("warbler"), -0.15, 0.72, 12.0, peak * 0.75),
        (B("bulbul"), -0.85, 0.55, 10.0, peak * 0.9),
        (B("pewee"), 0.2, 0.85, 16.0, peak * 0.8),
        (B("rising"), 0.55, 0.9, 28.0, peak * 0.8),
        (B("chip"), -0.4, 0.55, 9.0, peak * 0.5),
        (B("whistler", 1.15), 0.85, 0.85, 18.0, peak * 0.7),
    ]
    birds = bird_bus(n, rng, flock, total, busy, ir)

    # wildlife: placed calls (distance-filtered, panned, reverberated) on a circular timeline
    dry = Timeline(n, 2, circular=True)
    send = Timeline(n, 2, circular=True)

    def place(sig, t, pan, dist, gain):
        y = distance_filter(sig / (np.max(np.abs(sig)) + 1e-9), dist) * gain
        dry.add(y * (1 - 0.6 * dist), t, pan=pan)
        send.add(y * (0.4 + 0.6 * dist), t, pan=pan)
        busy[N(t):min(n, N(t + len(sig) / SR + 0.3))] = True

    for t0, pan in ((6.0, 0.7), (51.0, -0.55)):                         # two gibbon bouts from different hills
        t = t0
        for _ in range(rng.integers(2, 4)):
            c = _gibbon(rng)
            place(c, t, pan + rng.normal(0, 0.05), 0.88, peak * 0.9)
            t += len(c) / SR + rng.uniform(1.0, 2.5)
    for t0 in (20.0, 66.0):
        place(_barbet(rng), t0, rng.uniform(-0.8, -0.3), 0.7, peak * 0.55)
    place(_koel(rng), 35.0, 0.35, 0.75, peak * 0.7)
    place(_koel(rng), 79.0, -0.2, 0.8, peak * 0.6)
    for t0 in (13.0, 44.0, 72.0):
        place(_woodpecker(rng), t0, rng.uniform(-0.9, 0.9), 0.65, peak * 0.45)
    wild = dry.buf + reverb(send.buf, ir, wet=1.9, dry=0.0, circular=True)

    mix = bed + insects + birds + wild
    mix = reverb(mix, ir, wet=0.15, dry=1.0, circular=True)
    mix, _ = rotate_for_seam(mix, busy)
    mix = master(mix, loop=True, rms_db=-22.0)
    save("amb_forest_day.ogg", mix, True,
         "Wild forest, sunny afternoon: canopy wind in slow gusts, varied birdsong, a distant gibbon troop, barbets, a koel, "
         "a woodpecker and faint cicadas (no rain-like patter).", 0.8)


# ==========================================================================
def forest_birds():
    rng = np.random.default_rng(2002)
    n = loop_len(75)
    total = n / SR
    ir = make_ir(1.2, rng, predelay=0.015, bright=0.4, early=8, er_gain=0.4)
    busy = np.zeros(n, bool)
    B = lambda sp, p=1.0: Bird(sp, rng, p)
    flock = [
        (B("bulbul"), -0.55, 0.2, 24.0, 1.0),
        (B("whistler", 1.05), 0.6, 0.25, 26.0, 0.95),
        (B("warbler"), 0.15, 0.3, 30.0, 0.8),
        (B("pewee"), -0.3, 0.35, 34.0, 0.85),
        (B("dove"), 0.8, 0.45, 38.0, 0.9),
        (B("chip"), 0.35, 0.25, 22.0, 0.55),
        (B("trill", 0.95), -0.75, 0.35, 36.0, 0.75),
    ]
    birds = bird_bus(n, rng, flock, total, busy, ir, wet_scale=0.6)
    # an almost inaudible air bed so the layer is never digital silence
    air = fft_filter(pink(n, rng, 2), lambda f: mag_bp(f, 200, 3000, 2))
    air = air / rms(air) * np.max(np.abs(birds)) * db2a(-52)
    mix = birds + air
    mix, _ = rotate_for_seam(mix, busy)
    mix = master(mix, loop=True, peak_db=-5.0)
    save("amb_forest_birds.ogg", mix, True,
         "Sparse layer of closer bird calls (7 individuals, occasional replies) with long silences; "
         "crossfade in near the forest edge / after restoration.", 0.6)


# ==========================================================================
def periodic_swells(n, period_s, rng, base=0.12, rise=0.3, amps=None, phase=0.0):
    """Repeating smooth swell envelope with integer cycles over the loop."""
    t = tvec(n)
    total = n / SR
    cycles = int(round(total / period_s))
    period = total / cycles
    amps = amps if amps is not None else [rng.uniform(0.7, 1.0) for _ in range(cycles)]
    u = ((t / period) + phase) % 1.0
    idx = (((t / period) + phase) // 1).astype(int) % cycles
    # shape: rise, hold, fall
    sh = np.where(u < rise, np.sin(0.5 * np.pi * u / rise) ** 2,
                  np.where(u < 0.65, 1.0, np.cos(0.5 * np.pi * np.clip((u - 0.65) / 0.3, 0, 1)) ** 2))
    a = np.asarray(amps)[idx]
    e = base + (1 - base) * sh * a
    return fft_filter(e, lambda f: mag_lp(f, 2.0, 2))


def insects_warm():
    rng = np.random.default_rng(3003)
    n = loop_len(45)
    # cicada A (left-centre), swelling every ~15 s
    a = cicada(n, rng, fc=3500, q=13.0, pulse_rate=138, noise=0.35)
    a *= periodic_swells(n, 15.0, rng, base=0.1, phase=0.1)
    # cicada B (right), pulsing, swelling every ~22 s
    b = cicada(n, rng, fc=4200, q=16.0, pulse_rate=185, am_rate=7.5, am_depth=0.6)
    b *= periodic_swells(n, 22.5, rng, base=0.05, phase=0.55)
    # distant chorus (decorrelated L/R)
    cl = cicada(n, rng, fc=3100, q=6.0, pulse_rate=120, noise=0.8)
    cr = cicada(n, rng, fc=3200, q=6.0, pulse_rate=127, noise=0.8)
    ch = np.stack([cl, cr], axis=1) * unit_curve(smooth_noise(n, rng, 0.06), 0.5, 1.0)[:, None]
    # crickets
    k1 = cricket_layer(n, rng, f=4250, rate=2.1)
    k2 = cricket_layer(n, rng, f=4650, rate=2.7)
    warm = fft_filter(pink(n, rng, 2), lambda f: mag_bp(f, 60, 900, 2))
    mix = (pan_mono(a, -0.35) * 1.0 + pan_mono(b, 0.55) * 0.5 + ch * 0.3
           + pan_mono(k1, -0.7) * 0.22 * np.std(a) / (np.std(k1) + 1e-9)
           + pan_mono(k2, 0.8) * 0.12 * np.std(a) / (np.std(k2) + 1e-9)
           + warm * 0.25)
    mix = fft_filter(mix, lambda f: mag_lp(f, 6000, 2) * mag_hp(f, 40, 2))
    ir = make_ir(1.4, rng, predelay=0.02, bright=0.3, early=6, er_gain=0.3)
    mix = reverb(mix, ir, wet=0.65, dry=0.8, circular=True)
    mix, _ = rotate_for_seam(mix)
    mix = master(mix, loop=True, rms_db=-24.0)
    save("amb_insects_warm.ogg", mix, True,
         "Gentle warm-afternoon insect bed: two swelling cicadas, a soft distant chorus and two faint crickets.",
         0.5)


# ==========================================================================
def temple_interior():
    rng = np.random.default_rng(4004)
    n = loop_len(60, block=2048)
    total = n / SR
    modes = [62, 87, 118, 151, 196, 263, 340]
    room = brown(n, rng, 2)
    room = fft_filter(room, lambda f: mag_bp(f, 28, 520, 2) *
                      (0.35 + sum(mag_res(f, m, 7.0) * (1.0 - 0.08 * i) for i, m in enumerate(modes))))
    room = room / rms(room)
    air = fft_filter(pink(n, rng, 2), lambda f: mag_bp(f, 180, 2400, 2))
    air = air / rms(air) * unit_curve(smooth_noise(n, rng, 0.04), 0.5, 1.0)[:, None]

    # wind moans through openings: narrow resonant noise with drifting centre (STFT synthesis)
    def moan(f0, drift_rate, q, seed_gain):
        drift = smooth_noise(n, rng, drift_rate)
        level = unit_curve(smooth_noise(n, rng, 0.035), 0.0, 1.0) ** 2.2
        hop = 2048
        fr_t = (np.arange(n // hop) * hop) / SR

        def mf(times, freqs):
            idx = np.clip((times * SR).astype(int), 0, n - 1)
            fc = f0 * (1 + 0.025 * drift[idx])
            lv = level[idx]
            M = (mag_res(freqs[None, :], fc[:, None], q) ** 2 +
                 0.35 * mag_res(freqs[None, :], 2.01 * fc[:, None], q) ** 2 +
                 0.06 * mag_bp(freqs[None, :], 120, 900, 1))
            return M * lv[:, None]
        y = stft_noise(n, rng, mf, frame=8192, circular=True)
        return y / (rms(y) + 1e-9) * seed_gain

    m1 = moan(176.0, 0.08, 14.0, 1.0)
    m2 = moan(247.0, 0.06, 12.0, 0.8)
    moans = pan_mono(m1, -0.55) + pan_mono(m2, 0.6)

    hall = make_ir(3.4, rng, predelay=0.028, bright=0.42, lf=1.15, early=14, er_span=0.09, er_gain=0.8)
    busy = np.zeros(n, bool)
    # drips from three fixed spots with their own pitch
    drips = Timeline(n, 2, circular=True)
    spots = [(1250, -0.5, 5.5), (1720, 0.35, 11.0), (930, 0.78, 8.0)]
    for f0, pan, gap in spots:
        for tt in schedule(rng, total, gap, 0.3, margin=0.8):
            y = drip(rng, f0 * rng.uniform(0.96, 1.04))
            drips.add(y * rng.uniform(0.55, 1.0), tt, pan=pan)
            busy[N(tt):N(tt + 0.3)] = True
            if rng.random() < 0.25 and tt + 0.9 < total - 0.8:  # a quick second drop
                drips.add(drip(rng, f0 * rng.uniform(0.97, 1.03)) * 0.5, tt + rng.uniform(0.35, 0.6), pan=pan)
    # faint birds outside, heard through the openings
    outside = Timeline(n, 2, circular=True)
    for sp, tt, pan in (("whistler", 9.0, -0.8), ("dove", 27.0, 0.75), ("bulbul", 44.0, -0.6)):
        y = lowpass(Bird(sp, rng).sing(rng), 2200, 2)
        outside.add(y, tt, pan=pan)
        busy[N(tt):N(tt + 2.5)] = True

    base_rms = rms(room)
    dr = drips.buf / (np.max(np.abs(drips.buf)) + 1e-9) * base_rms * db2a(13)
    ob = outside.buf / (np.max(np.abs(outside.buf)) + 1e-9) * base_rms * db2a(-2)
    wet_src = dr * 1.0 + moans * base_rms * db2a(-8) + ob
    wet = reverb(wet_src, hall, wet=1.9, dry=0.0, circular=True)
    mix = (room * 0.8 + air * base_rms * db2a(-10) + dr * 0.22 + moans * base_rms * db2a(-12)
           + ob * 0.15 + wet * 0.85)
    mix = fft_filter(mix, lambda f: mag_lp(f, 7000, 2) * mag_hp(f, 25, 2))
    mix, _ = rotate_for_seam(mix, busy)
    mix = master(mix, loop=True, rms_db=-25.0)
    save("amb_temple_interior.ogg", mix, True,
         "Enclosed sandstone hall: resonant low room tone, faint drifting wind moans through openings, "
         "occasional water drips from three spots with long stone reverb, birds faintly outside.", 0.8)


# ==========================================================================
def camp():
    rng = np.random.default_rng(5005)
    n = loop_len(45)
    total = n / SR
    g = 0.2 + 0.8 * unit_curve(smooth_noise(n, rng, 0.07), 0, 1) ** 1.6
    # soft forest behind the camp
    lv = np.stack([leaves(n, rng, g, density=500), leaves(n, rng, np.roll(g, N(1.0)), density=500)], axis=1)
    body = np.stack([wind_body(n, rng, g), wind_body(n, rng, np.roll(g, N(1.0)))], axis=1)
    bg = lv / rms(lv) + body / rms(body) * 0.5
    bg = fft_filter(bg, lambda f: mag_lp(f, 6000, 2))
    ref = rms(bg)
    busy = np.zeros(n, bool)

    # canvas: continuous flutter + flaps on gust peaks
    flut = unit_curve(smooth_noise(n, rng, 9.0), 0.0, 1.0) ** 2
    canvas_cont = fft_filter(rng.standard_normal(n), lambda f: mag_bp(f, 150, 2200, 2))
    canvas_cont *= (g ** 2) * (0.3 + 0.7 * flut)
    canvas_cont /= rms(canvas_cont)
    flaps = Timeline(n, 1, circular=True)
    tt = 1.0
    while tt < total - 1.5:
        gi = g[N(tt)]
        if rng.random() < gi ** 1.5:
            k = int(rng.integers(1, 4 + int(3 * gi)))
            t2 = tt
            for _ in range(k):
                L = rng.uniform(0.06, 0.14)
                env = np.exp(-tvec(N(L + 0.15)) / (L * 0.5))
                env[:N(0.004)] *= np.linspace(0, 1, N(0.004))
                f = lowpass(rng.standard_normal(len(env)), rng.uniform(900, 1800), 2) * env
                thump = np.sin(2 * np.pi * rng.uniform(90, 150) * tvec(len(env))) * env ** 2 * 0.6
                flaps.add(f / (np.max(np.abs(f)) + 1e-9) + thump, t2, gain=rng.uniform(0.4, 1.0) * gi)
                t2 += rng.uniform(0.08, 0.26)
            busy[N(tt):N(t2 + 0.3)] = True
            tt = t2 + rng.uniform(0.6, 2.5)
        else:
            tt += rng.uniform(0.3, 1.0)
    canvas = canvas_cont * 0.6 + flaps.buf / (rms(flaps.buf) + 1e-9) * 0.6
    canvas = fft_filter(canvas, lambda f: mag_hp(f, 70, 2) * mag_lp(f, 4000, 2))
    # wood creaks (tent pole, camp chair)
    creaks = Timeline(n, 1, circular=True)
    for tt in schedule(rng, total, 9.0, 1.0, margin=1.0):
        d = rng.uniform(0.35, 0.8)
        u = np.linspace(0, 1, N(d))
        rate = (25 + rng.uniform(15, 50) * np.sin(np.pi * u) ** 0.7)
        env = np.sin(np.pi * u) ** 1.2
        c = creak(d, rate, rng, env=env, pitch=rng.uniform(0.8, 1.2), jitter=0.05, amp_jitter=0.2)
        creaks.add(c / (np.max(np.abs(c)) + 1e-9), tt, gain=rng.uniform(0.5, 1.0))
        busy[N(tt):N(tt + d)] = True
    # lantern hiss: steady pressure hiss with slight flicker
    hiss = fft_filter(rng.standard_normal(n), lambda f: mag_bp(f, 1200, 5500, 2))
    hiss *= unit_curve(smooth_noise(n, rng, 6.0), 0.85, 1.0)
    hiss /= rms(hiss)
    # a far bird or two
    birds = Timeline(n, 2, circular=True)
    for sp, tt, pan in (("whistler", 12.0, 0.7), ("dove", 31.0, -0.75)):
        y = distance_filter(Bird(sp, rng).sing(rng), 0.85)
        birds.add(y, tt, pan=pan)
        busy[N(tt):N(tt + 2.5)] = True

    mix = (bg * 0.55
           + pan_mono(canvas, -0.25) * ref * 1.0
           + pan_mono(creaks.buf, 0.35) * ref * db2a(4)
           + pan_mono(hiss, 0.15) * ref * db2a(-21)
           + birds.buf * ref * db2a(6))
    ir = make_ir(0.6, rng, predelay=0.006, bright=0.4, early=10, er_gain=0.5)
    mix = reverb(mix, ir, wet=0.22, dry=1.0, circular=True)
    mix = fft_filter(mix, lambda f: mag_lp(f, 7500, 2) * mag_hp(f, 35, 2))
    mix, _ = rotate_for_seam(mix, busy)
    mix = master(mix, loop=True, rms_db=-23.0)
    save("amb_camp.ogg", mix, True,
         "Survey camp: soft canvas flutter and flaps in the breeze, occasional wooden creaks, "
         "very faint lantern hiss, gentle forest behind.", 0.7)


# ==========================================================================
def rain_light():
    """Gentle drizzle on a forest: fine high hiss, soft patter on leaves, now and then a fat drop off a leaf."""
    rng = np.random.default_rng(6006)
    n = loop_len(48, block=2048)
    total = n / SR
    swell = unit_curve(smooth_noise(n, rng, 0.05), 0.65, 1.0)
    hiss = fft_filter(pink(n, rng, 2), lambda f: mag_bp(f, 1800, 9500, 2) * (0.6 + 0.4 * mag_lp(f, 6000, 1)))
    hiss = hiss / rms(hiss) * swell[:, None]
    body = fft_filter(brown(n, rng, 2), lambda f: mag_bp(f, 90, 700, 2))
    body = body / rms(body) * swell[:, None]
    # patter: many tiny filtered ticks (drops on leaves), density follows the swell
    pat = Timeline(n, 2, circular=True)
    busy = np.zeros(n, bool)
    t = 0.05
    while t < total - 0.1:
        k = N(rng.uniform(0.004, 0.012))
        tick = rng.standard_normal(k) * np.exp(-np.arange(k) / (0.0012 * SR))
        tick = fft_filter(tick, lambda f, c=rng.uniform(2200, 6500): mag_bp(f, c * 0.6, c * 1.4, 1))
        pat.add(tick / (np.max(np.abs(tick)) + 1e-9) * rng.uniform(0.15, 0.6), t, pan=float(rng.uniform(-0.9, 0.9)))
        t += rng.exponential(1.0 / (110.0 * swell[min(n - 1, N(t))]))
    # fat drops from leaves and the canvas, a couple of seconds apart
    drops = Timeline(n, 2, circular=True)
    for tt in schedule(rng, total, 2.2, 0.3, margin=0.5):
        drops.add(drip(rng, rng.uniform(700, 1600)) * rng.uniform(0.3, 0.8), tt, pan=float(rng.uniform(-0.8, 0.8)))
        busy[N(tt):N(tt + 0.25)] = True
    ref = rms(hiss)
    mix = (hiss * 0.8 + body * ref * db2a(-14) + pat.buf / (rms(pat.buf) + 1e-9) * ref * db2a(-6)
           + drops.buf / (np.max(np.abs(drops.buf)) + 1e-9) * ref * db2a(3))
    ir = make_ir(0.9, rng, predelay=0.01, bright=0.45, early=10, er_gain=0.4)
    mix = reverb(mix, ir, wet=0.25, dry=1.0, circular=True)
    mix = fft_filter(mix, lambda f: mag_lp(f, 11000, 2) * mag_hp(f, 60, 2))
    mix = stereo_width(mix, 1.15)
    mix, _ = rotate_for_seam(mix, busy)
    mix = master(mix, loop=True, rms_db=-27.0)
    save("amb_rain_light.ogg", mix, True,
         "Light drizzle in the forest: fine high hiss, soft patter on leaves, occasional heavy drops off leaves.", 0.7)


if __name__ == "__main__":
    import sys
    jobs = {"forest_day": forest_day, "forest_birds": forest_birds, "insects": insects_warm,
            "temple": temple_interior, "camp": camp, "rain": rain_light}
    sel = sys.argv[1:] or list(jobs)
    for k in sel:
        print("ambience:", k)
        jobs[k]()
