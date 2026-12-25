"""
gen_spatial.py - mono spatial loops (placed in 3D by Unity).

  loop_stream.ogg       narrow stone channel, burbling water
  loop_waterfall.ogg    small cliff waterfall into a basin
  loop_splash.ogg       water spilling onto a water wheel / small cascade
  loop_fountain.ogg     spout pouring into a pool
  loop_wheel_creak.ogg  slow wooden water wheel: creaks, knocks, drips (2 cycles of 4 s)
  loop_mechanism.ogg    bronze gear train: meshing ticks, clunks, rumble, bearings

Everything is built circularly so the loops are seamless.
"""
import numpy as np

from audiolib import (SR, N, loop_len, tvec, fft_filter, mag_bp, mag_lp, mag_hp, mag_res,
                      smooth_noise, unit_curve, Timeline, make_ir, reverb, master, save, db2a, rms,
                      pink, brown, rotate_for_seam, lowpass, bandpass)
from nature import bubble_layer, water_noise, bubble, drip, poisson_impulses
from mech import creak, wood_knock, metal_hit, thud, WOOD_BODY


def norm(x):
    return x / (rms(x) + 1e-12)


def stream():
    rng = np.random.default_rng(6001)
    n = loop_len(20)
    b1 = unit_curve(smooth_noise(n, rng, 2.5), 0, 1) ** 2
    b2 = unit_curve(smooth_noise(n, rng, 4.0), 0, 1) ** 2
    low = bubble_layer(n, rng, 140, 300, 900, rate_curve=0.04 + b1 ** 1.5, amp_exp=0.3, xi=(0.1, 0.3),
                       spread=0.6)
    mid = bubble_layer(n, rng, 300, 600, 2200, rate_curve=0.1 + b2, amp_exp=0.6, xi=(0.1, 0.35),
                       spread=0.5)
    flow = water_noise(n, rng, 160, 4500, tilt=0.7, mod_rate=7.0, mod_depth=0.55)
    gur = fft_filter(rng.standard_normal(n),
                     lambda f: mag_res(f, 190, 4) + 0.8 * mag_res(f, 300, 4) + 0.6 * mag_res(f, 470, 4))
    gur = norm(gur) * unit_curve(smooth_noise(n, rng, 3.0), 0.1, 1.0) ** 2
    hiss = water_noise(n, rng, 1800, 7000, tilt=1.0, mod_rate=10, mod_depth=0.5)
    mix = norm(low) * 1.0 + norm(mid) * 0.6 + flow * 0.33 + gur * 0.3 + hiss * 0.08
    mix = fft_filter(mix, lambda f: mag_lp(f, 7000, 2) * mag_hp(f, 60, 2))
    mix, _ = rotate_for_seam(mix)
    mix = master(mix, loop=True, rms_db=-12.0)
    save("loop_stream.ogg", mix, True,
         "Water running in a narrow stone channel: burbling bubble clusters over a soft flowing body.", 0.7)


def waterfall():
    rng = np.random.default_rng(6002)
    n = loop_len(20)
    body = water_noise(n, rng, 120, 9000, tilt=0.9, mod_rate=9.0, mod_depth=0.25)
    body = fft_filter(body, lambda f: 1.0 + 0.8 * mag_res(f, 1300, 0.9))
    plunge = fft_filter(brown(n, rng), lambda f: mag_bp(f, 35, 260, 2))
    plunge = norm(plunge) * unit_curve(smooth_noise(n, rng, 1.5), 0.6, 1.0)
    bub = bubble_layer(n, rng, 1400, 300, 2800, amp_exp=0.5, xi=(0.05, 0.25))
    spl = water_noise(n, rng, 1500, 6500, tilt=0.5, mod_rate=18.0, mod_depth=0.8)
    mix = body * 1.0 + plunge * 0.55 + norm(bub) * 0.45 + spl * 0.3
    mix = fft_filter(mix, lambda f: mag_lp(f, 6500, 2) * mag_hp(f, 30, 2))
    mix, _ = rotate_for_seam(mix)
    mix = master(mix, loop=True, rms_db=-12.0)
    save("loop_waterfall.ogg", mix, True,
         "Small cliff waterfall falling into a basin: full soft white-water body, low plunge, dense bubbles.",
         0.9)


def splash():
    rng = np.random.default_rng(6003)
    n = loop_len(8)
    tl = Timeline(n, 1, circular=True)
    pour = water_noise(n, rng, 200, 5000, tilt=0.8, mod_rate=8.0, mod_depth=0.5)
    t = 0.1
    while t < n / SR:
        L = rng.uniform(0.12, 0.3)
        m = N(L + 0.1)
        tt = tvec(m)
        env = np.exp(-tt / (L * 0.35))
        env[:N(0.006)] *= np.linspace(0, 1, N(0.006))
        burst = bandpass(rng.standard_normal(m), rng.uniform(250, 500), rng.uniform(3500, 6000), 2) * env
        tl.add(norm(burst) * rng.uniform(0.4, 1.0), t)
        # bubbles stirred up by the slap
        for _ in range(int(rng.integers(6, 18))):
            f0 = np.exp(rng.uniform(np.log(400), np.log(2400)))
            tl.add(bubble(f0, rng, rng.uniform(0.2, 0.8)) * 3.0, t + rng.uniform(0.005, 0.18))
        t += rng.uniform(0.18, 0.55)
    drops = bubble_layer(n, rng, 35, 1400, 3800, amp_exp=0.3, xi=(0.3, 0.7))
    mix = norm(tl.buf) * 1.0 + pour * 0.55 + norm(drops) * 0.25
    mix = fft_filter(mix, lambda f: mag_lp(f, 7000, 2) * mag_hp(f, 70, 2))
    mix, _ = rotate_for_seam(mix)
    mix = master(mix, loop=True, rms_db=-12.0)
    save("loop_splash.ogg", mix, True,
         "Splashy water spilling onto a water wheel / small cascade: irregular slaps, stirred bubbles, droplets.",
         0.8)


def fountain():
    rng = np.random.default_rng(6004)
    n = loop_len(12)
    jet = water_noise(n, rng, 250, 5000, tilt=0.8, mod_rate=3.0, mod_depth=0.2)
    jet = fft_filter(jet, lambda f: 1.0 + 0.7 * mag_res(f, 900, 1.0))
    plunge = bubble_layer(n, rng, 900, 280, 1500, amp_exp=0.35, xi=(0.1, 0.35),
                          rate_curve=0.5 + unit_curve(smooth_noise(n, rng, 2.0), 0, 1))
    gur = fft_filter(rng.standard_normal(n), lambda f: mag_res(f, 150, 3) + 0.7 * mag_res(f, 240, 3))
    gur = norm(gur) * unit_curve(smooth_noise(n, rng, 1.2), 0.3, 1.0)
    drops = bubble_layer(n, rng, 25, 1300, 3200, amp_exp=0.3, xi=(0.3, 0.6))
    mix = jet * 0.8 + norm(plunge) * 0.8 + gur * 0.3 + norm(drops) * 0.18
    mix = fft_filter(mix, lambda f: mag_lp(f, 6500, 2) * mag_hp(f, 60, 2))
    mix, _ = rotate_for_seam(mix)
    mix = master(mix, loop=True, rms_db=-12.0)
    save("loop_fountain.ogg", mix, True,
         "Water spout pouring steadily into a stone pool: smooth jet, plunging bubbles, gentle gurgle.", 0.8)


def wheel_creak():
    rng = np.random.default_rng(6005)
    n = loop_len(8)
    cycle = n / SR / 2  # two cycles of ~4 s
    tl = Timeline(n, 1, circular=True)
    for c in range(2):
        t0 = c * cycle + rng.normal(0, 0.03)
        # paddle / cam knock
        k = wood_knock(rng, rng.uniform(140, 160), 0.5, size=2.2, hard=0.6, click=0.3)
        k = k / np.max(np.abs(k)) + 0.6 * thud(rng, 70, 0.5, drop=0.2, decay=0.08, noise=0.3)[:len(k)]
        tl.add(k, t0 + 0.05, gain=0.9)
        # main axle creak (long, low)
        d = rng.uniform(1.0, 1.3)
        u = np.linspace(0, 1, N(d))
        rate = 22 + 38 * np.sin(np.pi * u) ** 0.8 + 8 * np.sin(2 * np.pi * 3 * u + c)
        env = np.sin(np.pi * u) ** 0.9
        cr = creak(d, rate, rng, env=env, pitch=0.75 + 0.05 * c, jitter=0.04, amp_jitter=0.15)
        tl.add(cr / np.max(np.abs(cr)), t0 + 0.45, gain=0.75)
        # second, smaller knock and a short higher creak
        k2 = wood_knock(rng, rng.uniform(210, 240), 0.35, size=1.4, hard=0.7, click=0.3)
        tl.add(k2 / np.max(np.abs(k2)), t0 + 2.15 + rng.normal(0, 0.03), gain=0.45)
        d2 = rng.uniform(0.35, 0.55)
        u2 = np.linspace(0, 1, N(d2))
        cr2 = creak(d2, 50 + 50 * np.sin(np.pi * u2), rng, env=np.sin(np.pi * u2), pitch=1.05, jitter=0.04,
                    amp_jitter=0.15)
        tl.add(cr2 / np.max(np.abs(cr2)), t0 + 2.55, gain=0.4)
    # drips from paddles + faint trickle (keeps the loop alive between knocks)
    drips = Timeline(n, 1, circular=True)
    for _ in range(int(8 * n / SR)):
        drips.add(drip(rng, rng.uniform(1100, 2600)) * rng.uniform(0.2, 1.0), float(rng.uniform(0, n / SR)))
    trickle = water_noise(n, rng, 300, 4000, tilt=0.8, mod_rate=6.0, mod_depth=0.6)
    mix = tl.buf + drips.buf / np.max(np.abs(drips.buf)) * 0.16 + trickle * 0.02
    ir = make_ir(0.5, rng, predelay=0.005, bright=0.4, stereo=False, early=8, er_gain=0.5)
    mix = reverb(mix, ir, wet=0.28, dry=1.0, circular=True)
    mix = fft_filter(mix, lambda f: mag_lp(f, 7000, 2) * mag_hp(f, 40, 2))
    mix, _ = rotate_for_seam(mix)
    mix = master(mix, loop=True, rms_db=-21.0)
    save("loop_wheel_creak.ogg", mix, True,
         "Slow wooden water wheel turning (one cycle every ~4 s): axle creaks, paddle knocks, dripping water.",
         0.8)


def mechanism():
    rng = np.random.default_rng(6006)
    n = loop_len(6)
    total = n / SR
    tl = Timeline(n, 1, circular=True)
    # fast meshing teeth: 8 per second, 4-beat accent, one worn tooth
    nt = int(round(8 * total))
    for i in range(nt):
        t = i * total / nt + rng.normal(0, 0.002)
        acc = 1.0 if i % 4 == 0 else 0.7
        f = 1900 if i % 13 != 7 else 1500
        tick = metal_hit(rng, f * rng.uniform(0.98, 1.02), 0.09, decay=0.025, bright=0.45, click=0.4)
        knock = wood_knock(rng, 420, 0.09, size=0.35, hard=0.6, click=0.2)
        tl.add((tick / np.max(np.abs(tick)) * 0.6 + knock / np.max(np.abs(knock)) * 0.5) * acc, t, gain=0.5)
    # heavier secondary gear: 2 per second
    for i in range(int(round(2 * total))):
        t = i * 0.5 * total / (round(2 * total) * 0.5) + 0.06
        cl = metal_hit(rng, 620 * rng.uniform(0.98, 1.02), 0.3, decay=0.07, bright=0.5, click=0.3)
        th = thud(rng, 95, 0.3, drop=0.2, decay=0.05, noise=0.4)
        tl.add(cl / np.max(np.abs(cl)) * 0.6 + th * 0.5, t, gain=0.75)
    # slow escapement tock with a soft bronze ring (4 per loop)
    for i in range(4):
        t = i * total / 4 + 0.31
        ring = metal_hit(rng, 392 * (1.0 if i % 2 == 0 else 1.06), 0.8, decay=0.35, bright=0.55, click=0.2)
        tl.add(ring / np.max(np.abs(ring)), t, gain=0.4)
    # low rumble, modulated by the rotation
    t_ = tvec(n)
    rot = 0.6 + 0.25 * np.sin(2 * np.pi * 2 * t_ / total * 6) + 0.15 * np.sin(2 * np.pi * t_ / total * 4)
    rumble = fft_filter(brown(n, rng), lambda f: mag_bp(f, 28, 160, 2)) * rot
    # bearings: soft rolling grit
    grit = poisson_impulses(n, rng, 900 * (0.5 + 0.5 * rot)) * 0.5
    grit = fft_filter(grit, lambda f: mag_bp(f, 700, 3000, 2))
    bear = fft_filter(rng.standard_normal(n), lambda f: mag_bp(f, 500, 2200, 2)) * \
        unit_curve(smooth_noise(n, rng, 25.0), 0.2, 1.0)
    base = rms(tl.buf)
    mix = tl.buf + norm(rumble) * base * 0.8 + norm(grit) * base * 0.12 + norm(bear) * base * 0.08
    ir = make_ir(0.8, rng, predelay=0.008, bright=0.4, stereo=False, early=10, er_gain=0.6)
    mix = reverb(mix, ir, wet=0.34, dry=1.0, circular=True)
    mix = fft_filter(mix, lambda f: mag_lp(f, 6500, 2) * mag_hp(f, 30, 2))
    mix, _ = rotate_for_seam(mix)
    mix = master(mix, loop=True, rms_db=-17.0)
    save("loop_mechanism.ogg", mix, True,
         "Ancient bronze gear train turning: rhythmic meshing ticks (8/s), heavier clunks (2/s), "
         "soft bronze tock, low rumble and bearing grit.", 0.75)


if __name__ == "__main__":
    import sys
    jobs = {"stream": stream, "waterfall": waterfall, "splash": splash, "fountain": fountain,
            "wheel": wheel_creak, "mechanism": mechanism}
    for k in (sys.argv[1:] or list(jobs)):
        print("spatial:", k)
        jobs[k]()
