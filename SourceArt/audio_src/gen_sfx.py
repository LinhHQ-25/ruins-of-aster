"""
gen_sfx.py - mono one-shot sound effects (UI, items, mechanisms, water).

Built from the material models in mech.py / nature.py / instruments.py:
stick-slip creaks, granular stone grinding, modal bronze / wood / stone
impacts, filtered-noise cloth and paper, bubble-model water, plus a short
synthetic room reverb for body.
"""
import numpy as np

from audiolib import (SR, N, tvec, lowpass, highpass, bandpass, make_ir, reverb, master, save, rms, db2a,
                      smooth_noise, unit_curve, stft_noise, mag_lp, mag_bp, mag_hp, smoothstep, fft_filter,
                      res_bank, damped_modes, phase_from_freq)
from mech import (creak, grind, metal_scrape, wood_knock, metal_hit, thud, stone_hit, ratchet, rustle, paper,
                  whoosh, stick_slip, WOOD_BODY, click_exc)
from nature import bubble_layer, bubble, poisson_impulses
from instruments import kalimba, bell, litho

RNG = np.random.default_rng(8000)
IR_SMALL = make_ir(0.45, np.random.default_rng(8001), predelay=0.004, bright=0.4, stereo=False, early=10,
                   er_span=0.03, er_gain=0.6)
IR_ROOM = make_ir(1.1, np.random.default_rng(8002), predelay=0.012, bright=0.4, stereo=False, early=12,
                  er_span=0.06, er_gain=0.6)
IR_HALL = make_ir(2.2, np.random.default_rng(8003), predelay=0.022, bright=0.4, stereo=False, early=14,
                  er_span=0.08, er_gain=0.7)


def mix(dur, parts):
    """parts: list of (signal, start_s, gain) -> mono buffer of dur seconds."""
    y = np.zeros(N(dur))
    for sig, t, g in parts:
        sig = np.array(sig, dtype=float)
        k = min(N(0.012), len(sig) // 4)
        if k > 1:  # never truncate a part abruptly
            sig[-k:] *= np.cos(0.5 * np.pi * np.linspace(0, 1, k)) ** 2
        s = N(t)
        L = min(len(sig), len(y) - s)
        if L > 0:
            y[s:s + L] += sig[:L] * g
    return y


def pk(x):
    return x / (np.max(np.abs(x)) + 1e-12)


def room(x, ir, wet, length=None):
    y = reverb(x, ir, wet=wet, dry=1.0, circular=False, tail=True)
    return y[:N(length)] if length else y


def out(name, y, desc, vol=0.8, peak=-3.0, fade_out=0.03, lp=None):
    if lp:
        y = lowpass(y, lp, 2)
    y = master(y, loop=False, peak_db=peak, fade_out=fade_out)
    save(name, y, False, desc, vol)


def env_pts(dur, pts):
    """Piecewise-linear envelope from (time_s, value) points."""
    t = tvec(N(dur))
    tp, vp = zip(*pts)
    return np.interp(t, tp, vp)


# ==========================================================================
# UI
# ==========================================================================
def ui():
    r = np.random.default_rng(8101)
    k = wood_knock(r, 1350, 0.09, size=0.12, hard=0.45, click=0.25)
    tick = paper(0.03, r, lambda u: np.exp(-u * 6), crackle=3000)
    y = mix(0.1, [(pk(k), 0.0, 1.0), (pk(tick), 0.0, 0.25)])
    out("ui_click.ogg", y, "Soft wooden/paper UI click.", 0.5, lp=6500)

    r = np.random.default_rng(8102)
    w = whoosh(0.38, r, 450, 2300, q=0.9, env=lambda u: np.sin(np.pi * u ** 0.8) ** 1.6)
    c = rustle(0.38, r, lambda u: np.sin(np.pi * u) ** 2, lo=500, hi=4000, crackle=200, crackle_amt=0.3)
    y = mix(0.4, [(pk(w), 0.0, 1.0), (pk(c), 0.0, 0.35)])
    out("ui_open.ogg", y, "Panel open: soft rising paper/cloth whoosh.", 0.5, lp=6000)

    r = np.random.default_rng(8103)
    w = whoosh(0.3, r, 2100, 520, q=0.9, env=lambda u: np.sin(np.pi * u ** 1.2) ** 1.6)
    tap = wood_knock(r, 700, 0.12, size=0.25, hard=0.4, click=0.2)
    y = mix(0.42, [(pk(w), 0.0, 1.0), (pk(tap), 0.27, 0.45)])
    out("ui_close.ogg", y, "Panel close: soft falling whoosh ending in a light tap.", 0.5, lp=6000)

    r = np.random.default_rng(8104)
    b = metal_hit(r, 2350, 0.45, decay=0.13, bright=0.35, click=0.15, damp_hi=1.8)
    body = wood_knock(r, 900, 0.06, size=0.2, hard=0.4, click=0.1)
    y = mix(0.45, [(pk(b), 0.0, 1.0), (pk(body), 0.0, 0.25)])
    out("ui_select.ogg", y, "Gentle bronze tick for selecting a symbol.", 0.55, lp=7000)


# ==========================================================================
# items & journal
# ==========================================================================
def items():
    r = np.random.default_rng(8201)
    e = env_pts(0.8, [(0, 0), (0.04, 1), (0.18, 0.5), (0.3, 0.9), (0.5, 0.35), (0.8, 0)])
    cloth = rustle(0.8, r, e, lo=250, hi=3200, crackle=250, crackle_amt=0.35, flutter=18)
    u = np.linspace(0, 1, N(0.22))
    leather = creak(0.22, 35 + 30 * np.sin(np.pi * u), r, env=np.sin(np.pi * u),
                    body=([260, 520, 880, 1400], [3, 4, 4, 4], [1, 0.8, 0.5, 0.3]), lp=2500)
    buckle = metal_hit(r, 3100, 0.12, decay=0.035, bright=0.4, click=0.3)
    y = mix(0.85, [(pk(cloth), 0, 1.0), (pk(leather), 0.05, 0.45), (pk(buckle), 0.26, 0.12)])
    out("bag_open.ogg", y, "Cloth satchel / leather flap opened: soft rustle with a little leather creak.", 0.6,
        lp=6000)

    r = np.random.default_rng(8202)
    lift = paper(0.18, r, lambda u: np.sin(np.pi * u) ** 1.5, crackle=600)
    sw = whoosh(0.32, r, 700, 2600, q=0.8, env=lambda u: np.sin(np.pi * u) ** 1.4)
    swp = paper(0.32, r, lambda u: np.sin(np.pi * u) ** 2, crackle=350)
    land = lowpass(r.standard_normal(N(0.06)) * np.exp(-tvec(N(0.06)) / 0.012), 2500, 2)
    y = mix(0.7, [(pk(lift), 0.0, 0.5), (pk(sw), 0.12, 0.8), (pk(swp), 0.12, 0.45), (pk(land), 0.42, 0.35)])
    out("page_turn.ogg", y, "Journal page turned: lift crackle, airy swish, soft landing.", 0.6, lp=6500)

    r = np.random.default_rng(8203)
    rs = rustle(0.25, r, lambda u: np.sin(np.pi * u) ** 1.5, lo=300, hi=3500, crackle=300, crackle_amt=0.3)
    ch = kalimba(81, 0.9, r, decay=0.5, tine=0.12) + 0.45 * kalimba(88, 0.9, r, decay=0.35, tine=0.08)
    y = mix(1.0, [(pk(rs), 0.0, 0.55), (pk(ch), 0.07, 0.75)])
    y = room(y, IR_SMALL, 0.15, 1.0)
    out("pickup.ogg", y, "Item picked up: soft rustle with a tiny warm chime.", 0.7, lp=7000)

    r = np.random.default_rng(8204)
    c1 = metal_hit(r, 1650, 0.5, decay=0.22, bright=0.5, click=0.3)
    c2 = metal_hit(r, 1720, 0.4, decay=0.15, bright=0.45, click=0.3)
    rs = rustle(0.2, r, lambda u: np.sin(np.pi * u) ** 2, lo=300, hi=3000, crackle=150, crackle_amt=0.2)
    y = mix(0.6, [(pk(rs), 0.0, 0.3), (pk(c1), 0.03, 0.8), (pk(c2), 0.105, 0.45)])
    y = room(y, IR_SMALL, 0.12, 0.6)
    out("pickup_metal.ogg", y, "Bronze object picked up: soft metallic clink (double contact).", 0.7, lp=7500)

    r = np.random.default_rng(8205)
    cr = paper(0.35, r, env_pts(0.35, [(0, 0), (0.03, 1), (0.12, 0.4), (0.2, 0.8), (0.35, 0)]), crackle=900)
    fl = whoosh(0.2, r, 900, 2200, q=0.8)
    y = mix(0.45, [(pk(cr), 0.0, 0.8), (pk(fl), 0.15, 0.5)])
    out("pickup_paper.ogg", y, "Paper / note picked up: crinkle and a light flap.", 0.65, lp=6500)

    r = np.random.default_rng(8206)
    t1 = click_exc(r, 0.0015, 6000)
    body = res_bank(np.concatenate([t1, np.zeros(N(0.05))]), [950, 1850, 3100], [8, 10, 10], [1, 0.6, 0.35])
    spring = metal_hit(r, 4200, 0.05, decay=0.015, bright=0.3, click=0.1)
    t2 = res_bank(np.concatenate([click_exc(r, 0.001, 5000), np.zeros(N(0.04))]), [1100, 2300], [8, 9], [1, 0.5])
    y = mix(0.13, [(pk(body), 0.0, 1.0), (pk(spring), 0.002, 0.15), (pk(t2), 0.045, 0.35)])
    out("flashlight_click.ogg", y, "Flashlight switch: soft mechanical click.", 0.5, lp=7000)


# ==========================================================================
# stone
# ==========================================================================
def stone():
    r = np.random.default_rng(8301)
    d = 0.9
    I = env_pts(d, [(0, 0), (0.07, 0.9), (0.25, 0.75), (0.5, 0.95), (0.72, 0.6), (0.82, 0.0), (0.9, 0)])
    I *= unit_curve(smooth_noise(N(d), r, 9.0), 0.6, 1.0)
    g = grind(d, I, r, pitch=0.9, grit=0.7, body_amt=1.0, rumble=1.2, scrape=0.35, bright=3200)
    settle = stone_hit(r, 85, 0.5, weight=0.5, grit=0.4)
    y = mix(1.15, [(pk(g), 0, 1.0), (pk(settle), 0.8, 0.35)])
    y = room(y, IR_ROOM, 0.18, 1.15)
    out("stone_rotate.ogg", y, "Heavy stone drum turning one step: gritty grind with a soft settle.", 0.85)

    r = np.random.default_rng(8302)
    d = 2.5
    I = env_pts(d, [(0, 0), (0.05, 1.0), (0.18, 0.55), (0.4, 0.8), (1.2, 0.7), (1.6, 0.85), (2.1, 0.6),
                    (2.25, 0.0), (2.5, 0)])
    jud = 1 - 0.45 * (unit_curve(smooth_noise(N(d), r, 5.0), 0, 1) > 0.8)
    I = I * jud
    I = lowpass(I, 40, 1)
    g = grind(d, np.clip(I, 0, 1), r, pitch=0.75, grit=0.65, body_amt=1.1, rumble=1.4, scrape=0.45, bright=3000)
    stop = stone_hit(r, 65, 0.6, weight=1.2, grit=0.5)
    y = mix(2.7, [(pk(g), 0, 1.0), (pk(stop), 2.22, 0.55)])
    y = room(y, IR_ROOM, 0.2, 2.7)
    out("stone_slide.ogg", y, "Heavy stone slab / sluice gate sliding (~2.5 s) ending in a stop.", 0.85)

    r = np.random.default_rng(8303)
    h = stone_hit(r, 55, 1.2, weight=1.6, grit=0.6)
    h2 = thud(r, 42, 0.8, drop=0.3, decay=0.16, noise=0.4, nlp=250)
    y = mix(1.3, [(pk(h), 0, 1.0), (pk(h2), 0.0, 0.6)])
    y = room(y, IR_ROOM, 0.22, 1.3)
    out("stone_thud.ogg", y, "Heavy stone block settling into place: deep thud and debris trickle.", 0.9)


# ==========================================================================
# metal mechanisms
# ==========================================================================
def metal():
    r = np.random.default_rng(8401)
    sq = metal_scrape(0.16, lambda u: np.sin(np.pi * u), r, freqs=(1300, 2600, 3900, 5200), q=30)
    ticks = ratchet(r, list(np.cumsum([0.12, 0.085, 0.075, 0.065, 0.06, 0.055])), f=2700, body_f=650)
    cl = metal_hit(r, 420, 0.4, decay=0.14, bright=0.5, click=0.4)
    th = thud(r, 90, 0.3, drop=0.3, decay=0.05, noise=0.5)
    y = mix(0.85, [(pk(sq), 0.0, 0.2), (pk(ticks), 0.0, 0.5), (pk(cl), 0.6, 1.0), (pk(th), 0.6, 0.6)])
    y = room(y, IR_SMALL, 0.15, 0.85)
    out("lever_pull.ogg", y, "Bronze lever pulled: ratchet clicks then a solid clunk.", 0.85, lp=6500)

    r = np.random.default_rng(8402)
    I = env_pts(0.7, [(0, 0), (0.04, 0.8), (0.3, 0.6), (0.55, 0.9), (0.66, 0.2), (0.7, 0)])
    sl = metal_scrape(0.7, I, r, freqs=(820, 1630, 2700, 3900), q=28, amt_noise=0.5)
    clack = metal_hit(r, 900, 0.35, decay=0.09, bright=0.5, click=0.5)
    kn = stone_hit(r, 110, 0.3, weight=0.3, grit=0.2)
    y = mix(1.05, [(pk(sl), 0.0, 0.45), (pk(clack), 0.68, 1.0), (pk(kn), 0.68, 0.5)])
    y = room(y, IR_ROOM, 0.15, 1.05)
    out("bolt_release.ogg", y, "Metal lock bar sliding out and clacking free.", 0.85, lp=8000)

    r = np.random.default_rng(8403)
    sc = metal_scrape(0.12, lambda u: np.sin(np.pi * u), r, freqs=(900, 1900, 3100), q=22)
    cl = metal_hit(r, 520, 0.45, decay=0.18, bright=0.55, click=0.5)
    ch = thud(r, 150, 0.15, drop=0.2, decay=0.03, noise=0.6, nlp=900)
    rat = ratchet(r, [0.0, 0.07, 0.12], f=3000, amp=1.0, body_f=900)
    y = mix(0.8, [(pk(sc), 0.0, 0.3), (pk(cl), 0.12, 1.0), (pk(ch), 0.12, 0.6), (pk(rat), 0.3, 0.12)])
    y = room(y, IR_SMALL, 0.12, 0.8)
    out("valve_attach.ogg", y, "Metal handwheel slotted onto a square spindle: slide and solid clank.", 0.8,
        lp=8000)

    r = np.random.default_rng(8404)
    d = 1.8
    sq_parts = []
    for t0, L in ((0.05, 0.4), (0.62, 0.45), (1.2, 0.42)):
        u = np.linspace(0, 1, N(L))
        rate = 110 + 140 * np.sin(np.pi * u) ** 0.7 + 20 * r.standard_normal() * u
        s = creak(L, rate, r, env=np.sin(np.pi * u) ** 0.8,
                  body=([1150, 2250, 3400], [22, 25, 25], [1.0, 0.5, 0.25]), jitter=0.06, lp=5000)
        sq_parts.append((pk(s), t0, 0.35))
    ticks = ratchet(r, list(np.arange(0.1, 1.7, 0.19) + r.normal(0, 0.008, 9)), f=2500, body_f=600)
    rum = lowpass(r.standard_normal(N(d)), 160, 2) * env_pts(d, [(0, 0), (0.1, 1), (1.6, 1), (1.8, 0)])
    y = mix(d, sq_parts + [(pk(ticks), 0, 0.55), (pk(rum), 0, 0.12)])
    y = room(y, IR_SMALL, 0.15, d)
    out("valve_turn.ogg", y, "Handwheel turning: soft metallic squeaks over a steady ratchet.", 0.8, lp=6500)

    r = np.random.default_rng(8405)
    pins = []
    for i, t0 in enumerate((0.0, 0.09, 0.17, 0.27)):
        p = metal_hit(r, r.uniform(1900, 2600), 0.25, decay=0.09, bright=0.4, click=0.25)
        pins.append((pk(p), t0, 0.8 - 0.08 * i))
        pins.append((pk(metal_hit(r, r.uniform(1900, 2600), 0.12, decay=0.04, bright=0.35)), t0 + 0.028, 0.25))
    th = thud(r, 120, 0.25, drop=0.2, decay=0.04, noise=0.5, nlp=800)
    y = mix(0.62, pins + [(pk(th), 0.3, 0.4)])
    y = room(y, IR_SMALL, 0.12, 0.62)
    out("pins_lock.ogg", y, "Bronze pins dropping into place, one after another.", 0.8, lp=6500)

    r = np.random.default_rng(8406)
    sl = metal_scrape(0.2, lambda u: u ** 0.5 * (1 - u), r, freqs=(950, 1900, 3100), q=20)
    c1 = metal_hit(r, 700, 0.45, decay=0.22, bright=0.5, click=0.5)
    c2 = metal_hit(r, 1550, 0.3, decay=0.12, bright=0.45, click=0.3)
    th = thud(r, 110, 0.2, drop=0.2, decay=0.04, noise=0.5)
    rat = ratchet(r, [0.0, 0.07], f=3200, body_f=1000)
    y = mix(0.72, [(pk(sl), 0, 0.3), (pk(c1), 0.2, 1.0), (pk(c2), 0.2, 0.5), (pk(th), 0.2, 0.5),
                   (pk(rat), 0.36, 0.12)])
    y = room(y, IR_SMALL, 0.12, 0.72)
    out("gear_install.ogg", y, "Bronze gear slid onto its axle: short slide and metallic clank.", 0.85, lp=8000)

    r = np.random.default_rng(8407)
    c = metal_hit(r, 380, 0.3, decay=0.05, bright=0.3, click=0.3)
    k = wood_knock(r, 250, 0.25, size=0.7, hard=0.5, click=0.3)
    th = thud(r, 100, 0.25, drop=0.2, decay=0.04, noise=0.6, nlp=600)
    b = metal_hit(r, 400, 0.2, decay=0.04, bright=0.3, click=0.2)
    y = mix(0.5, [(pk(c), 0, 0.7), (pk(k), 0, 0.6), (pk(th), 0, 0.8), (pk(b), 0.12, 0.25)])
    y = room(y, IR_SMALL, 0.1, 0.5)
    out("gear_wrong.ogg", y, "Dull clunk: the gear does not fit.", 0.8, lp=3200)

    r = np.random.default_rng(8408)
    d = 2.5
    first = metal_hit(r, 520, 0.5, decay=0.15, bright=0.5, click=0.5)
    th = thud(r, 80, 0.4, drop=0.3, decay=0.07, noise=0.5)
    parts = [(pk(first), 0.0, 0.9), (pk(th), 0.0, 0.7)]
    t, k = 0.3, 0
    while t < d - 0.05:
        rate = 2.0 + 6.0 * smoothstep((t - 0.3) / 1.5)
        a = 0.35 + 0.25 * min(1.0, t / 1.2)
        tick = metal_hit(r, 1900 * r.uniform(0.98, 1.02), 0.09, decay=0.025, bright=0.45, click=0.4)
        knock = wood_knock(r, 420, 0.09, size=0.35, hard=0.6, click=0.2)
        parts.append((pk(pk(tick) * 0.6 + pk(knock) * 0.5), t, a * (1.0 if k % 4 == 0 else 0.75)))
        if k % 4 == 2:
            parts.append((pk(metal_hit(r, 620, 0.25, decay=0.07, bright=0.5)), t + 0.02, a * 0.6))
        t += 1.0 / rate
        k += 1
    rum = fft_filter(r.standard_normal(N(d)), lambda f: mag_bp(f, 30, 170, 2))
    rum *= env_pts(d, [(0, 0), (0.2, 0.3), (2.0, 1.0), (2.5, 0.8)])
    u = np.linspace(0, 1, N(0.9))
    groan = creak(0.9, 25 + 25 * u, r, env=np.sin(np.pi * u), body=([300, 640, 1100], [12, 14, 14], [1, .6, .3]),
                  lp=2500)
    parts += [(pk(rum), 0, 0.5), (pk(groan), 0.15, 0.25)]
    y = mix(d, parts)
    y = room(y, IR_ROOM, 0.18, d)
    out("mechanism_start.ogg", y, "Gear train engages: first clunk, ticks accelerating to speed, rising rumble.",
        0.85, fade_out=0.25)


# ==========================================================================
# wood / doors / shutter
# ==========================================================================
def doors():
    r = np.random.default_rng(8501)
    d = 4.0
    knock = wood_knock(r, 120, 0.5, size=2.2, hard=0.6, click=0.3)
    th = thud(r, 70, 0.5, drop=0.3, decay=0.08, noise=0.4)
    u = np.linspace(0, 1, N(2.7))
    wob = smooth_noise(N(2.7), r, 3.0)
    rateA = 70 + 60 * np.sin(np.pi * u) ** 0.7 + 22 * wob
    envA = np.sin(np.pi * u) ** 0.6 * unit_curve(smooth_noise(N(2.7), r, 2.5), 0.45, 1.0)
    cA = creak(2.7, np.maximum(rateA, 25), r, env=envA, pitch=0.7, jitter=0.02, amp_jitter=0.12)
    u2 = np.linspace(0, 1, N(1.7))
    rateB = 120 + 130 * np.sin(np.pi * u2) ** 1.2 + 25 * smooth_noise(N(1.7), r, 4.0)
    cB = creak(1.7, np.maximum(rateB, 40), r, env=np.sin(np.pi * u2) ** 1.2, pitch=1.0, jitter=0.015, amp_jitter=0.12)
    groan = creak(2.6, 9 + 6 * np.sin(np.linspace(0, np.pi, N(2.6))), r,
                  env=np.sin(np.linspace(0, np.pi, N(2.6))) ** 1.2,
                  body=([85, 135, 210, 320], [5, 6, 6, 6], [1, 0.8, 0.6, 0.4]), lp=900)
    I = env_pts(3.2, [(0, 0), (0.3, 0.3), (1.5, 0.35), (2.8, 0.25), (3.2, 0)])
    floor = grind(3.2, I, r, pitch=0.6, grit=0.4, body_amt=1.0, rumble=1.5, scrape=0.3, bright=3000)
    settle = wood_knock(r, 140, 0.4, size=2.0, hard=0.4, click=0.2)
    y = mix(d, [(pk(knock) + 0.6 * pk(th)[:len(knock)], 0.0, 0.7), (pk(cA), 0.35, 0.9), (pk(cB), 1.0, 0.45),
                (pk(groan), 0.5, 0.4), (pk(floor), 0.35, 0.3), (pk(settle), 3.55, 0.4)])
    y = room(y, IR_ROOM, 0.25, d)
    out("gate_open.ogg", y, "Heavy wooden double doors swinging open on old hinges: creaks, groans, low "
        "stone rumble.", 0.9, fade_out=0.2)

    r = np.random.default_rng(8502)
    d = 4.5
    boom = stone_hit(r, 48, 1.0, weight=1.8, grit=0.4)
    rel = wood_knock(r, 95, 0.6, size=2.6, hard=0.5, click=0.25)
    u = np.linspace(0, 1, N(3.3))
    rateA = 45 + 45 * np.sin(np.pi * u) ** 0.7 + 16 * smooth_noise(N(3.3), r, 2.5)
    envA = np.sin(np.pi * u) ** 0.6 * unit_curve(smooth_noise(N(3.3), r, 2.0), 0.5, 1.0)
    cA = creak(3.3, np.maximum(rateA, 18), r, env=envA, pitch=0.5, jitter=0.025, amp_jitter=0.12)
    u2 = np.linspace(0, 1, N(2.2))
    cB = creak(2.2, np.maximum(80 + 70 * np.sin(np.pi * u2) + 15 * smooth_noise(N(2.2), r, 3.0), 30), r,
               env=np.sin(np.pi * u2) ** 1.1, pitch=0.7, jitter=0.02, amp_jitter=0.12)
    gr = creak(3.2, 7 + 5 * np.sin(np.linspace(0, np.pi, N(3.2))), r,
               env=np.sin(np.linspace(0, np.pi, N(3.2))) ** 1.1,
               body=([62, 98, 150, 240], [5, 6, 6, 6], [1, 0.8, 0.6, 0.4]), lp=700)
    I = env_pts(3.7, [(0, 0), (0.3, 0.45), (1.8, 0.5), (3.3, 0.35), (3.7, 0)])
    floor = grind(3.7, I, r, pitch=0.5, grit=0.35, body_amt=1.2, rumble=1.8, scrape=0.25, bright=2600)
    settle = stone_hit(r, 60, 0.7, weight=1.2, grit=0.3)
    y = mix(d, [(pk(boom), 0.0, 0.6), (pk(rel), 0.02, 0.4), (pk(cA), 0.4, 0.85), (pk(cB), 1.3, 0.4),
                (pk(gr), 0.5, 0.5), (pk(floor), 0.4, 0.42), (pk(settle), 4.05, 0.45)])
    y = room(y, IR_HALL, 0.28, d)
    out("door_heavy_open.ogg", y, "Very heavy sanctuary doors opening: deep release boom, low slow creaks, "
        "stone floor rumble, hall reverb.", 0.95, fade_out=0.25)

    r = np.random.default_rng(8503)
    d = 0.8
    I = env_pts(0.6, [(0, 0), (0.06, 0.8), (0.4, 0.7), (0.55, 0.0), (0.6, 0)])
    g = grind(0.6, I, r, pitch=1.2, grit=0.8, body_amt=0.8, rumble=0.7, scrape=0.5)
    ring = metal_hit(r, 1240, 0.8, decay=0.45, bright=0.45, click=0.2)
    det = metal_hit(r, 2800, 0.1, decay=0.02, bright=0.4, click=0.4)
    y = mix(d, [(pk(g), 0, 0.8), (pk(ring), 0.52, 0.4), (pk(det), 0.52, 0.35)])
    y = room(y, IR_SMALL, 0.15, d)
    out("mirror_rotate.ogg", y, "Bronze mirror turning a notch on its stone pedestal: short grind, detent click, "
        "small metallic ring.", 0.8, fade_out=0.15)

    r = np.random.default_rng(8504)
    d = 2.0
    parts = []
    t = 0.1
    while t < 1.7:
        dens = np.sin(np.pi * (t - 0.1) / 1.6) ** 0.5
        k = wood_knock(r, r.uniform(500, 850), 0.06, size=0.25, hard=0.5, click=0.2)
        parts.append((pk(k), t, 0.25 * dens * r.uniform(0.5, 1.0)))
        t += 1.0 / (14 + 10 * dens) * r.uniform(0.7, 1.3)
    fr = rustle(1.6, r, lambda u: np.sin(np.pi * u) ** 0.7, lo=200, hi=2500, crackle=120, crackle_amt=0.2,
                flutter=10)
    u = np.linspace(0, 1, N(0.45))
    rope = creak(0.45, 70 + 80 * np.sin(np.pi * u), r, env=np.sin(np.pi * u),
                 body=([420, 900, 1500, 2300], [10, 12, 12, 10], [1, 0.7, 0.4, 0.2]), lp=3500)
    rope2 = creak(0.35, 60 + 60 * np.sin(np.pi * u[:N(0.35)] / u[N(0.35) - 1]), r,
                  env=np.sin(np.pi * np.linspace(0, 1, N(0.35))),
                  body=([420, 900, 1500, 2300], [10, 12, 12, 10], [1, 0.7, 0.4, 0.2]), lp=3500)
    stop = wood_knock(r, 260, 0.3, size=1.2, hard=0.6, click=0.3)
    parts += [(pk(fr), 0.1, 0.35), (pk(rope), 0.2, 0.4), (pk(rope2), 0.95, 0.3), (pk(stop), 1.72, 0.8)]
    y = mix(d, parts)
    y = room(y, IR_ROOM, 0.18, d)
    out("shutter_open.ogg", y, "Wooden roof shutter sliding along its rails, rope creaks, wooden stop.", 0.8,
        fade_out=0.15)


# ==========================================================================
# light, water, feedback
# ==========================================================================
def misc():
    r = np.random.default_rng(8601)
    d = 2.6
    n = N(d)
    t = tvec(n)
    y = np.zeros(n)
    for i, (f, a) in enumerate(((587.3, 0.7), (880.0, 0.55), (1174.7, 0.5), (1318.5, 0.35), (1480.0, 0.3),
                                (1760.0, 0.22), (2349.3, 0.12))):
        att = 0.25 + 0.12 * i
        e = smoothstep(t / att) * np.exp(-np.maximum(0, t - att) / 0.9)
        for det in (-1.2, 1.3):
            y += a * 0.5 * e * np.sin(2 * np.pi * (f + det) * t + r.uniform(0, 6))
    for k in range(14):
        tt = r.uniform(0.1, 1.6)
        m = r.choice([86, 88, 90, 93, 95, 98])
        y += mix(d, [(kalimba(m, 1.0, r, decay=0.4, tine=0.05), tt, 0.06 * r.uniform(0.5, 1.0))])
    air = bandpass(r.standard_normal(n), 1500, 6000, 2) * smoothstep(t / 0.9) * np.exp(-t / 0.9) * 0.03
    y = y + air
    y = room(y, IR_HALL, 0.35, d)
    out("light_receive.ogg", y, "Warm shimmering chime swell as sunlight reaches the receiver.", 0.75,
        fade_out=0.6, lp=9000)

    def water_surge(rr, d, peak_t, lp0, lp1, body_bp=(150, 6000)):
        n = N(d)
        hop = 512
        nn = int(np.ceil(n / hop)) * hop

        def mf(times, freqs):
            u = np.clip(times / peak_t, 0, 1)
            fc = lp0 * (lp1 / lp0) ** u
            M = mag_lp(freqs[None, :], fc[:, None], 2) * mag_hp(freqs[None, :], body_bp[0], 2)
            return M / np.sqrt(np.maximum(freqs[None, :], 100) / 100)
        nz = stft_noise(nn, rr, mf, frame=2048, circular=False)[:n]
        return nz

    r = np.random.default_rng(8602)
    d = 3.0
    thunk = wood_knock(r, 130, 0.4, size=1.8, hard=0.5, click=0.3)
    nz = water_surge(r, d, 0.45, 300, 5000)
    env = env_pts(d, [(0, 0), (0.15, 0.5), (0.55, 1.0), (1.2, 0.75), (2.4, 0.45), (3.0, 0.0)])
    mod = unit_curve(smooth_noise(N(d), r, 8.0), 0.6, 1.0)
    rate = env_pts(d, [(0, 0), (0.3, 0.6), (0.6, 1.0), (3.0, 0.3)])
    bub = bubble_layer(N(d), r, 900, 300, 2500, circular=False, rate_curve=rate, amp_exp=0.5)
    spl = bandpass(r.standard_normal(N(d)), 600, 5000, 2) * env_pts(d, [(0, 0), (0.2, 0), (0.35, 1), (0.9, 0.2),
                                                                      (1.5, 0)])
    y = mix(d, [(pk(thunk), 0.0, 0.5), (pk(nz * env * mod), 0.0, 0.9), (pk(bub), 0.0, 0.35),
                (pk(spl), 0.0, 0.25)])
    out("sluice_rush.ogg", y, "Sluice opens: water rushes into the channel, then settles to a steady flow.", 0.85,
        fade_out=0.4, lp=7000)

    r = np.random.default_rng(8603)
    d = 2.0
    nz = water_surge(r, d, 0.35, 250, 4500)
    env = env_pts(d, [(0, 0), (0.12, 0.6), (0.35, 1.0), (0.9, 0.55), (2.0, 0.0)])
    bub = bubble_layer(N(d), r, 1100, 250, 2200, circular=False,
                       rate_curve=env_pts(d, [(0, 0), (0.25, 1), (1.4, 0.4), (2.0, 0.05)]), amp_exp=0.4)
    spl = bandpass(r.standard_normal(N(d)), 400, 4500, 2) * env_pts(d, [(0, 0), (0.15, 0), (0.25, 1), (0.7, 0.1),
                                                                      (1.2, 0)])
    plunge = lowpass(r.standard_normal(N(d)), 180, 2) * env_pts(d, [(0, 0), (0.2, 1), (1.0, 0.3), (2.0, 0)])
    y = mix(d, [(pk(nz * env), 0.0, 0.8), (pk(bub), 0.0, 0.45), (pk(spl), 0.0, 0.3), (pk(plunge), 0, 0.3)])
    out("water_arrive.ogg", y, "Water surging into a pool: swell, splash, bubbling, settling.", 0.85,
        fade_out=0.4, lp=7000)

    r = np.random.default_rng(8604)
    th = wood_knock(r, 180, 0.4, size=1.3, hard=0.35, click=0.15)
    t1 = litho(50, 0.6, r, decay=0.2, hard=0.2)
    t2 = litho(45, 0.6, r, decay=0.24, hard=0.2)
    y = mix(0.65, [(pk(th), 0.0, 0.6), (pk(t1), 0.0, 0.6), (pk(t2), 0.13, 0.5)])
    y = room(y, IR_SMALL, 0.15, 0.65)
    out("fail_soft.ogg", y, "Gentle 'not quite': soft wooden thunk with a low muted two-note stone tone.", 0.6,
        lp=2500, fade_out=0.12, peak=-5.0)

    r = np.random.default_rng(8605)
    k1 = kalimba(69, 1.4, r, decay=0.9)
    k2 = kalimba(74, 1.4, r, decay=1.1)
    b = bell(86, 1.4, r, soft=0.35, decay=1.0)
    y = mix(1.55, [(pk(k1), 0.0, 0.7), (pk(k2), 0.12, 0.85), (pk(b), 0.13, 0.22)])
    y = room(y, IR_HALL, 0.25, 1.55)
    out("success_soft.ogg", y, "Gentle positive chime (rising fourth with a soft bell).", 0.65, fade_out=0.3,
        peak=-4.0)

    r = np.random.default_rng(8606)
    d = 1.0
    I = env_pts(0.82, [(0, 0), (0.06, 1.0), (0.4, 0.85), (0.7, 0.9), (0.8, 0.0), (0.82, 0)])
    g = grind(0.82, I, r, pitch=0.7, grit=0.65, body_amt=1.2, rumble=1.5, scrape=0.35, bright=3000)
    clunk = stone_hit(r, 72, 0.5, weight=1.0, grit=0.4)
    kn = wood_knock(r, 200, 0.3, size=1.0, hard=0.5)
    y = mix(1.15, [(pk(g), 0, 0.8), (pk(clunk), 0.8, 0.9), (pk(kn), 0.8, 0.3)])
    y = room(y, IR_ROOM, 0.18, 1.15)
    out("turntable_rotate.ogg", y, "Large stone channel segment rotating 90 degrees: heavy grind, clunk at the end.",
        0.85, fade_out=0.15)


if __name__ == "__main__":
    import sys
    jobs = {"ui": ui, "items": items, "stone": stone, "metal": metal, "doors": doors, "misc": misc}
    for k in (sys.argv[1:] or list(jobs)):
        print("sfx:", k)
        jobs[k]()
