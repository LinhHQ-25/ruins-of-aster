"""
gen_expansion.py - sounds for the expanded game (night, cistern, dawn ritual, shrines, torch, AR), all synthesized.

  one-shots   stone_click hinge_creak cloth_rustle weir_board chain_pull door_lift water_drain banjo_slide drawer_open
              lumen_charge lumen_chain eye_light door_iron dig_brush water_surge ritual_segment sun_drum drum_turn
              clock_tick shrine_solved chest_open sparkle flame_ignite forest_chime forest_wrong torch_lens torch_off
              torch_dead uv_reveal recorder_click rubbing star_chime group_confirm camera_shutter pickup_cloth
              gear_jam brake_clunk bell_stone_0..7 bell_bronze_0..7
  stingers    stinger_chapter stinger_dusk stinger_mystery stinger_ritual stinger_secret
  beds        amb_night_insects amb_night_forest amb_cave amb_wind_high amb_dawn_birds
  loops       loop_bridge loop_bucket loop_crank loop_drip loop_hum loop_surge loop_wind
  music       mus_night mus_dawn mus_dusk

Same models and conventions as gen_sfx / gen_ambience / gen_spatial / gen_music (circular loops, fixed seeds).
"""
import numpy as np

from audiolib import (SR, N, loop_len, tvec, fft_filter, mag_bp, mag_lp, mag_hp, mag_res, smooth_noise, unit_curve,
                      Timeline, make_ir, reverb, master, save, db2a, rms, pink, brown, rotate_for_seam, lowpass, highpass,
                      bandpass, pan_mono, stft_noise)
from mech import (creak, grind, metal_scrape, wood_knock, metal_hit, thud, stone_hit, ratchet, rustle, paper, whoosh,
                  WOOD_BODY)
from nature import (Bird, distance_filter, cicada, cricket_layer, leaves, wind_body, drip, bubble_layer, water_noise,
                    bubble, poisson_impulses, _elem)
from instruments import kalimba, bell, litho, pad, drone, pluck, flute_line
from gen_sfx import mix, pk, room, out, env_pts, IR_SMALL, IR_ROOM, IR_HALL
from gen_ambience import bird_bus, periodic_swells
from gen_music import Score, seq, flute, chord_pads

IR_CAVE = make_ir(3.4, np.random.default_rng(9001), predelay=0.03, bright=0.3, stereo=False, early=14, er_span=0.1,
                  er_gain=0.75)


def norm(x):
    return x / (rms(x) + 1e-12)


# ==========================================================================
# one-shots
# ==========================================================================
def mechanisms():
    r = np.random.default_rng(9101)
    h = stone_hit(r, 140, 0.35, weight=0.4, grit=0.35)
    k = wood_knock(r, 900, 0.12, size=0.2, hard=0.8, click=0.6)
    y = mix(0.4, [(pk(h), 0, 0.8), (pk(k), 0.0, 0.5)])
    out("stone_click.ogg", room(y, IR_SMALL, 0.2, 0.4), "Small stone piece clicking into its seat.", 0.7, lp=6000)

    r = np.random.default_rng(9102)
    u = np.linspace(0, 1, N(1.6))
    c = creak(1.6, 18 + 40 * np.sin(np.pi * u) ** 2 + 10 * u, r, env=np.sin(np.pi * u ** 0.8) ** 0.8, pitch=0.8, lp=3200)
    out("hinge_creak.ogg", room(c, IR_ROOM, 0.2, 1.8), "Old iron hinge creaking open slowly.", 0.7, fade_out=0.2)

    r = np.random.default_rng(9103)
    e = env_pts(0.7, [(0, 0), (0.06, 1), (0.25, 0.6), (0.4, 0.9), (0.7, 0)])
    out("cloth_rustle.ogg", rustle(0.7, r, e, lo=280, hi=3600, crackle=240, crackle_amt=0.3, flutter=16),
        "Cloth cover pulled away: soft rustle.", 0.6, lp=6000)

    r = np.random.default_rng(9104)
    u = np.linspace(0, 1, N(0.9))
    sl = creak(0.9, 60 + 120 * u, r, env=np.sin(np.pi * u) ** 0.6, pitch=1.2, lp=3000)
    kn = wood_knock(r, 260, 0.35, size=0.8, hard=0.7, click=0.4)
    sp = bubble_layer(N(0.6), r, 60, 400, 1800, circular=False, amp_exp=0.5)
    y = mix(1.4, [(pk(sl), 0, 0.6), (pk(kn), 0.85, 0.9), (pk(sp), 0.82, 0.35)])
    out("weir_board.ogg", room(y, IR_SMALL, 0.15, 1.4), "Wooden weir board slid down its stone groove, slight slosh.", 0.75)

    r = np.random.default_rng(9105)
    times = np.cumsum(r.uniform(0.07, 0.11, 14))
    rt = ratchet(r, times, f=1800, amp=0.8, body_f=500)
    sc = metal_scrape(1.6, lambda u: np.sin(np.pi * u) ** 0.5, r, freqs=(900, 1800, 2900, 4100), q=18)
    links = mix(1.8, [(pk(metal_hit(r, r.uniform(2200, 3200), 0.15, decay=0.05, bright=0.4, click=0.4)), t, 0.3) for t in times[::2]])
    y = mix(1.8, [(pk(rt), 0, 0.7), (pk(sc), 0.05, 0.35), (links, 0, 0.6)])
    out("chain_pull.ogg", room(y, IR_ROOM, 0.2, 1.8), "Chain hauled through a bronze pulley: links and ratchet.", 0.8)

    r = np.random.default_rng(9106)
    I = env_pts(2.4, [(0, 0), (0.2, 0.7), (1.8, 1.0), (2.2, 0.5), (2.4, 0)])
    g = grind(2.4, I, r, pitch=0.6, grit=0.6, body_amt=1.3, rumble=1.6, scrape=0.3, bright=2800)
    t = stone_hit(r, 60, 0.9, weight=1.2, grit=0.5)
    y = mix(3.0, [(pk(g), 0, 0.75), (pk(t), 2.3, 1.0)])
    out("door_lift.ogg", room(y, IR_HALL, 0.22, 3.0), "Heavy stone door lifted on chains, settling at the top.", 0.9, fade_out=0.2)

    r = np.random.default_rng(9107)
    n = N(4.5)
    lvl = env_pts(4.5, [(0, 0), (0.3, 1), (3.0, 0.8), (4.5, 0)])
    w = water_noise(n, r, 120, 3500, tilt=0.8, mod_rate=6, mod_depth=0.5) * lvl
    cut = env_pts(4.5, [(0, 3500), (4.5, 500)])
    w = lowpass(w, 2600, 2) * 0.6 + lowpass(w, 900, 2) * 0.6
    gl = bubble_layer(n, r, 90, 180, 700, circular=False, rate_curve=lvl ** 2, amp_exp=0.4)
    sw = whoosh(4.5, r, 900, 140, q=1.4, env=lambda u: np.sin(np.pi * u) ** 1.2, lp=2000)
    y = norm(w) * 0.8 + norm(gl) * 0.7 + norm(sw) * 0.25
    out("water_drain.ogg", room(y, IR_HALL, 0.25, 5.0), "Pool draining through a hatch: swirling gurgle that dies away.", 0.85, fade_out=0.6)

    r = np.random.default_rng(9108)
    sc = metal_scrape(0.8, lambda u: np.sin(np.pi * u) ** 0.7, r, freqs=(1300, 2600, 3900), q=22)
    g = grind(0.8, lambda u: np.sin(np.pi * u), r, pitch=1.4, grit=0.3, body_amt=0.5, rumble=0.4, scrape=0.2)
    out("banjo_slide.ogg", mix(0.9, [(pk(sc), 0, 0.6), (pk(g), 0, 0.4)]), "Bronze idler carriage sliding in its slot.", 0.7, lp=6000)

    r = np.random.default_rng(9109)
    u = np.linspace(0, 1, N(0.7))
    sl = creak(0.7, 140 + 80 * u, r, env=np.sin(np.pi * u) ** 0.5, pitch=1.4, lp=3500)
    bump = wood_knock(r, 320, 0.3, size=0.6, hard=0.6, click=0.3)
    clink = metal_hit(r, 2800, 0.4, decay=0.15, bright=0.4, click=0.2)
    y = mix(1.2, [(pk(sl), 0, 0.6), (pk(bump), 0.68, 0.9), (pk(clink), 0.72, 0.25)])
    out("drawer_open.ogg", room(y, IR_ROOM, 0.15, 1.2), "Wooden drawer sliding open; something metal inside clinks.", 0.75)

    r = np.random.default_rng(9110)
    h1 = wood_knock(r, 1600, 0.06, size=0.1, hard=1.0, click=0.8)
    h2 = metal_hit(r, 3200, 0.2, decay=0.04, bright=0.3, click=0.5)
    y = mix(0.65, [(pk(h1), 0, 0.8), (pk(h2), 0.0, 0.3), (pk(h1), 0.33, 0.6), (pk(h2), 0.33, 0.2)])
    out("clock_tick.ogg", room(y, IR_SMALL, 0.2, 0.65), "Escapement tick-tock of a stone clock hand.", 0.6, lp=7000)

    r = np.random.default_rng(9111)
    u = np.linspace(0, 1, N(1.1))
    lid = creak(1.1, 30 + 60 * np.sin(np.pi * u), r, env=np.sin(np.pi * u) ** 0.7, pitch=0.9, lp=2800)
    latch = metal_hit(r, 2400, 0.3, decay=0.08, bright=0.4, click=0.6)
    thunk = wood_knock(r, 180, 0.4, size=1.2, hard=0.5)
    y = mix(1.6, [(pk(latch), 0, 0.6), (pk(lid), 0.1, 0.7), (pk(thunk), 1.2, 0.6)])
    out("chest_open.ogg", room(y, IR_ROOM, 0.2, 1.6), "Small offering chest: latch, creaking lid, lid resting open.", 0.75)

    r = np.random.default_rng(9112)
    sc = metal_scrape(1.8, lambda u: np.sin(np.pi * u ** 0.7) ** 0.6, r, freqs=(420, 860, 1500, 2300), q=12, amt_noise=0.6)
    cr = creak(1.8, lambda u: 12 + 30 * np.sin(np.pi * u), r, pitch=0.5, lp=1800)
    th = thud(r, 55, 0.9, drop=0.3, decay=0.2, noise=0.8)
    y = mix(2.6, [(pk(sc), 0, 0.5), (pk(cr), 0, 0.5), (pk(th), 1.75, 1.0)])
    out("door_iron.ogg", room(y, IR_HALL, 0.25, 2.6), "Rusted iron door dragged open on its hinges and bumping the wall.", 0.85)

    r = np.random.default_rng(9113)
    I = env_pts(3.4, [(0, 0), (0.4, 0.8), (2.8, 1.0), (3.2, 0.3), (3.4, 0)])
    g = grind(3.4, I, r, pitch=0.5, grit=0.5, body_amt=1.4, rumble=2.0, scrape=0.25, bright=2400)
    clunks = mix(4.0, [(pk(stone_hit(r, 55, 0.6, weight=1.0, grit=0.3)), t, 1.0) for t in (1.1, 2.2, 3.3)])
    y = mix(4.0, [(pk(g), 0, 0.75), (clunks, 0, 0.45)])
    out("sun_drum.ogg", room(y, IR_HALL, 0.3, 4.0), "The louvred sun drum turning in the clerestory: long grind, three settles.", 0.85, fade_out=0.3)

    r = np.random.default_rng(9114)
    I = env_pts(1.1, [(0, 0), (0.1, 1), (0.8, 0.8), (1.0, 0)])
    g = grind(1.1, I, r, pitch=0.6, grit=0.5, body_amt=1.2, rumble=1.5, scrape=0.2, bright=2600)
    s = stone_hit(r, 62, 0.6, weight=0.9, grit=0.3)
    out("drum_turn.ogg", room(mix(1.6, [(pk(g), 0, 0.7), (pk(s), 0.95, 0.8)]), IR_HALL, 0.28, 1.6),
        "Sun drum stepping to its next opening.", 0.75, fade_out=0.2)

    r = np.random.default_rng(9115)
    I = env_pts(0.5, [(0, 0), (0.05, 1), (0.3, 1), (0.5, 0)])
    g = grind(0.5, I, r, pitch=1.6, grit=1.0, body_amt=0.6, rumble=0.3, scrape=0.6)
    k = metal_hit(r, 700, 0.6, decay=0.2, bright=0.5, click=0.6)
    out("gear_jam.ogg", mix(0.8, [(pk(g), 0, 0.7), (pk(k), 0.4, 0.8)]), "Gear teeth jamming with a hard bronze knock.", 0.8)

    r = np.random.default_rng(9116)
    t = thud(r, 70, 0.6, drop=0.2, decay=0.12, noise=0.5)
    k = metal_hit(r, 520, 0.5, decay=0.15, bright=0.3, click=0.5)
    out("brake_clunk.ogg", room(mix(0.8, [(pk(t), 0, 0.8), (pk(k), 0.0, 0.5)]), IR_ROOM, 0.2, 0.8),
        "Overspeed brake slamming on.", 0.8)


def water():
    r = np.random.default_rng(9201)
    n = N(4.0)
    sw = env_pts(4.0, [(0, 0), (1.2, 0.6), (2.0, 1.0), (3.0, 0.7), (4.0, 0)])
    rum = fft_filter(brown(n, r), lambda f: mag_bp(f, 25, 220, 2)) * sw
    rush = water_noise(n, r, 150, 5000, tilt=0.7, mod_rate=8, mod_depth=0.5) * sw ** 1.5
    bub = bubble_layer(n, r, 400, 200, 1600, circular=False, rate_curve=sw, amp_exp=0.4)
    y = norm(rum) * 0.9 + norm(rush) * 0.6 + norm(bub) * 0.4
    out("water_surge.ogg", reverb(y, IR_CAVE, wet=0.35, dry=1.0)[:N(5.0)], "Water surging through a flooded corridor.", 0.95, fade_out=0.8)

    r = np.random.default_rng(9202)
    e = env_pts(1.3, [(0, 0), (0.05, 1), (0.3, 0.5), (0.45, 0.9), (0.7, 0.4), (0.9, 0.8), (1.3, 0)])
    sc = rustle(1.3, r, e, lo=900, hi=6000, crackle=500, crackle_amt=0.7, flutter=30)
    pp = paper(1.3, r, e, crackle=1400)
    out("rubbing.ogg", mix(1.3, [(pk(sc), 0, 0.7), (pk(pp), 0, 0.5)]), "Charcoal rubbed over paper laid on carved stone.", 0.6, lp=7000)

    r = np.random.default_rng(9203)
    e = env_pts(0.75, [(0, 0), (0.08, 1), (0.25, 0.4), (0.4, 0.9), (0.6, 0.3), (0.75, 0)])
    b = rustle(0.75, r, e, lo=1500, hi=7000, crackle=1200, crackle_amt=0.9, flutter=40)
    grit = poisson_impulses(N(0.75), r, 600) * e
    out("dig_brush.ogg", mix(0.75, [(pk(b), 0, 0.7), (pk(highpass(grit, 2000, 2)), 0, 0.3)]), "Brush sweeping loose soil off a fragment.", 0.6, lp=8000)


def light():
    r = np.random.default_rng(9301)
    sw = whoosh(1.6, r, 300, 3200, q=2.5, env=lambda u: u ** 1.5 * np.sin(np.pi * u ** 0.6), lp=6000)
    ch = mix(2.0, [(pk(kalimba(m, 1.2, r, decay=0.7, tine=0.15)), t, g) for m, t, g in ((79, 0.9, 0.5), (86, 1.15, 0.45), (91, 1.35, 0.35))])
    y = mix(2.0, [(pk(sw), 0, 0.5), (ch, 0, 0.8)])
    out("lumen_charge.ogg", room(y, IR_HALL, 0.35, 2.2), "Lumen stone drinking the focused beam and glowing up.", 0.7, fade_out=0.4)

    r = np.random.default_rng(9302)
    parts = []
    for k, m in enumerate((69, 72, 74, 76, 81)):
        parts.append((pk(bell(m, 3.0, r, soft=0.5, decay=2.0)), 0.25 * k, 0.5 + 0.05 * k))
    sw = pad([57, 64, 69, 72], 3.5, r, attack=1.0, release=1.5, bright=0.5).mean(axis=1)
    parts.append((pk(sw), 0.0, 0.35))
    out("lumen_chain.ogg", room(mix(4.0, parts), IR_HALL, 0.4, 4.5), "Five lumen stones answering one another; the postern unlocks.", 0.75, fade_out=0.5)

    r = np.random.default_rng(9303)
    b = metal_hit(r, 1240, 1.6, decay=0.9, bright=0.55, click=0.2)
    sw = whoosh(0.8, r, 600, 2400, q=2.0, env=lambda u: np.sin(np.pi * u) ** 2)
    out("eye_light.ogg", room(mix(1.8, [(pk(sw), 0, 0.4), (pk(b), 0.15, 0.7)]), IR_HALL, 0.35, 2.0),
        "Bronze eye lighting up with a ringing tone.", 0.7, fade_out=0.3)

    r = np.random.default_rng(9304)
    chord = [(74, 0.0), (78, 0.04), (81, 0.08), (86, 0.14)]
    parts = [(pk(bell(m, 4.0, r, soft=0.5, decay=2.6)), t, 0.5) for m, t in chord]
    sh = whoosh(2.5, r, 2000, 7000, q=3.0, env=lambda u: np.sin(np.pi * u) ** 2, lp=9000)
    parts.append((pk(sh), 0.0, 0.25))
    out("ritual_segment.ogg", room(mix(4.0, parts), IR_HALL, 0.45, 4.5), "A star segment blazing up in the basin: bright bell chord.", 0.8, fade_out=0.5)

    r = np.random.default_rng(9305)
    parts = [(pk(kalimba(m, 1.6, r, decay=0.9)), 0.09 * k, 0.6) for k, m in enumerate((62, 66, 69, 74, 78))]
    parts.append((pk(bell(86, 2.5, r, soft=0.4, decay=1.6)), 0.5, 0.35))
    out("shrine_solved.ogg", room(mix(2.4, parts), IR_HALL, 0.3, 2.6), "Keeper's shrine solved: rising kalimba run and a bell.", 0.75, fade_out=0.4)

    r = np.random.default_rng(9306)
    parts = [(pk(kalimba(int(m), 1.0, r, decay=0.5, tine=0.3)), t, g) for m, t, g in
             ((93, 0.0, 0.5), (98, 0.06, 0.4), (101, 0.13, 0.35), (105, 0.2, 0.25), (96, 0.28, 0.2))]
    out("sparkle.ogg", room(mix(1.2, parts), IR_HALL, 0.35, 1.3), "Glittering little sparkle.", 0.55, fade_out=0.3)

    r = np.random.default_rng(9307)
    out("star_chime.ogg", room(pk(bell(88, 2.0, r, soft=0.35, decay=1.2)), IR_HALL, 0.4, 2.2), "Single high star chime.", 0.55, fade_out=0.3)

    r = np.random.default_rng(9308)
    a = litho(69, 1.6, r, decay=0.9, hard=0.5)
    b = bell(74, 2.2, r, soft=0.4, decay=1.4)
    out("group_confirm.ogg", room(mix(2.2, [(pk(a), 0, 0.7), (pk(b), 0.14, 0.5)]), IR_HALL, 0.3, 2.3),
        "Dictionary group confirmed: stone and bronze answer.", 0.65, fade_out=0.3)

    r = np.random.default_rng(9309)
    parts = [(pk(kalimba(m, 1.5, r, decay=0.9, tine=0.1)), t, 0.5) for m, t in ((76, 0), (81, 0.18), (83, 0.36))]
    parts.append((pk(whoosh(1.0, r, 1500, 4000, q=2.0, env=lambda u: np.sin(np.pi * u) ** 2)), 0.0, 0.2))
    out("forest_chime.ogg", room(mix(2.0, parts), IR_HALL, 0.5, 2.3), "Fireflies streaming down the right path: airy chime.", 0.6, fade_out=0.4)

    r = np.random.default_rng(9310)
    w = whoosh(2.0, r, 1600, 220, q=1.2, env=lambda u: np.sin(np.pi * u ** 0.7) ** 1.5, lp=3000)
    l = litho(57, 2.0, r, decay=1.0, hard=0.3)
    l2 = litho(56, 2.0, r, decay=1.0, hard=0.3)
    out("forest_wrong.ogg", room(mix(2.4, [(pk(w), 0, 0.6), (pk(l), 0.3, 0.4), (pk(l2), 0.55, 0.35)]), IR_HALL, 0.45, 2.6),
        "The trail turning back on itself: falling wind and a low uneasy stone tone.", 0.65, fade_out=0.5)

    r = np.random.default_rng(9311)
    n = N(1.3)
    sw = whoosh(1.3, r, 700, 3800, q=1.8, env=lambda u: np.sin(np.pi * u) ** 1.5, lp=7000)
    gl = bell(91, 1.3, r, soft=0.3, decay=0.8)
    out("uv_reveal.ogg", mix(1.3, [(pk(sw), 0, 0.5), (pk(gl), 0.3, 0.35)]), "Fluorescent ink appearing under the violet lens.", 0.6, fade_out=0.3)


def torch():
    r = np.random.default_rng(9401)
    c = wood_knock(r, 2400, 0.04, size=0.05, hard=1.0, click=1.0)
    g = metal_scrape(0.18, lambda u: np.sin(np.pi * u), r, freqs=(2800, 4600, 6200), q=30, amt_noise=0.2)
    out("torch_lens.ogg", mix(0.3, [(pk(c), 0, 0.6), (pk(g), 0.03, 0.35), (pk(c), 0.2, 0.4)]), "Lens filter swung in front of the bulb.", 0.5, lp=8000)

    r = np.random.default_rng(9402)
    c = wood_knock(r, 1700, 0.05, size=0.08, hard=1.0, click=0.9)
    out("torch_off.ogg", mix(0.2, [(pk(c), 0, 0.7)]), "Flashlight switched off.", 0.45, lp=7000)

    r = np.random.default_rng(9403)
    c = wood_knock(r, 1600, 0.05, size=0.08, hard=1.0, click=0.9)
    n = N(0.6)
    buzz = np.sin(2 * np.pi * 110 * tvec(n)) * (r.random(n) > 0.6) * np.exp(-tvec(n) / 0.2)
    out("torch_dead.ogg", mix(0.6, [(pk(c), 0, 0.6), (pk(lowpass(buzz, 1800, 2)), 0.04, 0.15)]), "Flashlight clicks but the battery is flat.", 0.45)

    r = np.random.default_rng(9404)
    c = wood_knock(r, 1200, 0.08, size=0.15, hard=1.0, click=0.9)
    n = N(1.0)
    hiss = bandpass(r.standard_normal(n), 2000, 7000, 2) * env_pts(1.0, [(0, 0), (0.1, 1), (1.0, 0.6)]) * 0.15
    motor = np.sin(2 * np.pi * 60 * tvec(n) + 0.4 * np.sin(2 * np.pi * 7 * tvec(n))) * 0.05
    out("recorder_click.ogg", mix(1.0, [(pk(c), 0, 0.8), (hiss, 0.05, 1.0), (motor, 0.05, 1.0)]), "Old cassette recorder: play button, tape hiss.", 0.6, fade_out=0.2)

    r = np.random.default_rng(9405)
    a = metal_hit(r, 3000, 0.08, decay=0.02, bright=0.3, click=0.8)
    b = wood_knock(r, 1800, 0.05, size=0.06, hard=1.0, click=1.0)
    w = whoosh(0.08, r, 3000, 5000, q=2.0)
    out("camera_shutter.ogg", mix(0.3, [(pk(b), 0, 0.6), (pk(w), 0.01, 0.2), (pk(a), 0.09, 0.5), (pk(b), 0.1, 0.4)]),
        "Camera shutter click-clack.", 0.55, lp=9000)

    r = np.random.default_rng(9406)
    w = whoosh(0.7, r, 300, 1800, q=0.9, env=lambda u: np.sin(np.pi * u ** 0.5) ** 1.2, lp=4000)
    cr = poisson_impulses(N(0.9), r, 120)
    cr = bandpass(cr, 1500, 6000, 2) * env_pts(0.9, [(0, 0), (0.2, 1), (0.9, 0.2)])
    out("flame_ignite.ogg", mix(0.9, [(pk(w), 0, 0.6), (pk(cr), 0.1, 0.4)]), "Lantern wick catching: soft whoomp and crackle.", 0.6, fade_out=0.2)

    r = np.random.default_rng(9407)
    e = env_pts(0.9, [(0, 0), (0.05, 1), (0.3, 0.5), (0.5, 0.8), (0.9, 0)])
    cloth = rustle(0.9, r, e, lo=250, hi=3000, crackle=200, crackle_amt=0.3, flutter=14)
    buckle = metal_hit(r, 2600, 0.15, decay=0.04, bright=0.4, click=0.3)
    out("pickup_cloth.ogg", mix(0.95, [(pk(cloth), 0, 1.0), (pk(buckle), 0.4, 0.15)]), "Canvas backpack lifted.", 0.6, lp=6000)


def bells():
    pitches = [62, 64, 66, 69, 71, 74, 76, 78]
    for k, m in enumerate(pitches):
        r = np.random.default_rng(9500 + k)
        y = litho(m, 2.6, r, decay=1.3, hard=0.6)
        out(f"bell_stone_{k}.ogg", room(pk(y), IR_HALL, 0.3, 2.8), f"Forest bell stone {k} (MIDI {m}).", 0.75, fade_out=0.4)
    for k, m in enumerate(pitches):
        r = np.random.default_rng(9510 + k)
        y = bell(m + 12, 4.0, r, soft=0.5, decay=2.6)
        out(f"bell_bronze_{k}.ogg", room(pk(y), IR_HALL, 0.35, 4.2), f"Observatory star bell {k} (MIDI {m + 12}).", 0.7, fade_out=0.6)


# ==========================================================================
# stingers (stereo)
# ==========================================================================
def stingers():
    def finish(sc, levels, ir, dur, name, desc, vol, rms_db=-18.0):
        m = sc.mix(levels, ir, circular=False)[:N(dur)]
        t = np.arange(m.shape[0]) / SR
        m *= (np.clip((dur - t) / (dur * 0.4), 0, 1) ** 1.5)[:, None]
        m = fft_filter(m, lambda f: mag_hp(f, 35, 2) * mag_lp(f, 11000, 2))
        save(name, master(m, loop=False, rms_db=rms_db, fade_out=0.3), False, desc, vol)

    rng = np.random.default_rng(9601)
    sc = Score(8, 60, rng, circular=False, tail=2.0)
    sc.add("gong", bell(38, 8.0, rng, soft=0.8, decay=5.0), 0.0, jitter=0)
    sc.add("gong", bell(50, 7.0, rng, soft=0.6, decay=4.0), 0.02, gain=0.5, jitter=0)
    sc.add("pad", pad([38, 45, 50, 57, 62], 5.0, rng, attack=1.5, release=3.0, bright=0.3), 0.1, jitter=0)
    sc.add("litho", litho(62, 3.0, rng, decay=1.4), 1.5, pan=-0.3, jitter=0)
    sc.add("litho", litho(57, 3.0, rng, decay=1.4), 2.2, pan=0.3, gain=0.8, jitter=0)
    ir = make_ir(3.5, rng, predelay=0.03, bright=0.4, early=12, er_gain=0.4)
    finish(sc, {"gong": (0.6, 0.6), "pad": (0.4, 0.3), "litho": (1.0, 0.6)}, ir, 8.0, "stinger_chapter.ogg",
           "Chapter card: deep bronze gong, low pad and two stone tones.", 0.75)

    rng = np.random.default_rng(9602)
    sc = Score(8, 60, rng, circular=False, tail=2.0)
    for k, (ch, b) in enumerate((([50, 57, 62, 65], 0), ([46, 53, 58, 62], 2.5), ([45, 52, 57, 60], 5))):
        sc.add("pad", pad(ch, 3.0, rng, attack=1.2, release=2.5, bright=0.35, amp=0.9 - 0.15 * k), b, jitter=0)
    for k, m in enumerate((74, 72, 69, 65, 62)):
        sc.add("bell", bell(m, 4.0, rng, soft=0.4, decay=2.5), 0.4 + k * 0.7, pan=0.4 - k * 0.2, gain=0.5, jitter=0)
    ir = make_ir(3.0, rng, predelay=0.025, bright=0.35, early=12, er_gain=0.4)
    finish(sc, {"pad": (0.45, 0.3), "bell": (0.6, 0.7)}, ir, 8.0, "stinger_dusk.ogg",
           "Dusk falls: descending bells over darkening pads.", 0.7)

    rng = np.random.default_rng(9603)
    sc = Score(6, 60, rng, circular=False, tail=2.0)
    sc.add("drone", drone([38, 44], N(6.0), rng, amp=1.0, breathe_cycles=1, lp=600), 0, jitter=0)
    for t, m, p in ((0.3, 63, -0.4), (1.1, 62, 0.4), (2.0, 68, -0.1), (2.8, 67, 0.2)):
        sc.add("litho", litho(m, 3.0, rng, decay=1.6, hard=0.4), t, pan=p, jitter=0)
    ir = make_ir(3.6, rng, predelay=0.03, bright=0.3, early=12, er_gain=0.4)
    finish(sc, {"drone": (0.3, 0.2), "litho": (1.0, 0.7)}, ir, 6.0, "stinger_mystery.ogg",
           "Mystery: low drone and uneasy stone half-steps.", 0.65)

    rng = np.random.default_rng(9604)
    sc = Score(9, 60, rng, circular=False, tail=2.0)
    sc.add("pad", pad([50, 57, 62, 66, 69, 76], 6.0, rng, attack=2.0, release=3.0, bright=0.6), 0.0, jitter=0)
    for k, m in enumerate((62, 66, 69, 74, 78, 81, 86)):
        sc.add("kal", kalimba(m, 2.5, rng, decay=1.4), 0.6 + k * 0.18, pan=(k - 3) * 0.2, gain=0.6, jitter=0)
    sc.add("bell", bell(74, 7.0, rng, soft=0.5, decay=4.0), 2.0, pan=-0.3, jitter=0)
    sc.add("bell", bell(81, 6.0, rng, soft=0.4, decay=3.5), 2.1, pan=0.3, gain=0.7, jitter=0)
    ir = make_ir(3.2, rng, predelay=0.025, bright=0.5, early=12, er_gain=0.4)
    finish(sc, {"pad": (0.45, 0.3), "kal": (0.5, 0.35), "bell": (0.6, 0.7)}, ir, 9.0, "stinger_ritual.ogg",
           "The dawn ritual completes: blooming D major pad, rising kalimba, bells.", 0.75)

    rng = np.random.default_rng(9605)
    sc = Score(4, 60, rng, circular=False, tail=1.5)
    for k, m in enumerate((81, 86, 88, 93, 98)):
        sc.add("kal", kalimba(m, 1.8, rng, decay=0.9, tine=0.2), k * 0.08, pan=(k - 2) * 0.3, gain=0.5, jitter=0)
    sc.add("bell", bell(86, 3.5, rng, soft=0.4, decay=2.0), 0.45, jitter=0)
    ir = make_ir(2.8, rng, predelay=0.02, bright=0.55, early=12, er_gain=0.4)
    finish(sc, {"kal": (0.5, 0.4), "bell": (0.55, 0.7)}, ir, 4.0, "stinger_secret.ogg",
           "Secret found: quick sparkling run and a high bell.", 0.65)


# ==========================================================================
# ambience beds (stereo loops)
# ==========================================================================
def beds():
    # ---- night insects: dense crickets, a far cicada chorus, a few frogs
    rng = np.random.default_rng(9701)
    n = loop_len(48)
    ks = []
    for f, rate, p in ((4300, 2.4, -0.7), (4700, 2.9, 0.6), (3900, 1.9, -0.2), (5100, 3.3, 0.35), (4500, 2.2, 0.9)):
        k = cricket_layer(n, rng, f=f, rate=rate)
        ks.append(pan_mono(norm(k), p))
    cr = sum(ks) / len(ks)
    ch = cicada(n, rng, fc=2900, q=5.0, pulse_rate=110, noise=0.9)
    ch = np.stack([ch, np.roll(ch, N(0.3))], axis=1) * unit_curve(smooth_noise(n, rng, 0.05), 0.4, 1.0)[:, None]
    frogs = Timeline(n, 2, circular=True)
    for t in np.arange(1.0, 47.0, 2.7) + rng.uniform(-0.6, 0.6, len(np.arange(1.0, 47.0, 2.7))):
        f = rng.uniform(380, 520)
        croak = _elem(rng.uniform(0.12, 0.22), f, f * 0.85, "arch", peak=0.2, amp=1.0, harm=((1, 1.0), (2, 0.5), (3, 0.3)))
        frogs.add(lowpass(croak, 1500, 2) * rng.uniform(0.3, 0.7), float(t), pan=rng.uniform(-0.8, 0.8))
    mix = cr * 1.0 + norm(ch) * 0.18 + norm(frogs.buf) * 0.12
    mix = fft_filter(mix, lambda f: mag_lp(f, 7000, 2) * mag_hp(f, 60, 2))
    ir = make_ir(1.6, rng, predelay=0.02, bright=0.3, early=6, er_gain=0.3)
    mix = reverb(mix, ir, wet=0.5, dry=0.9, circular=True)
    mix, _ = rotate_for_seam(mix)
    save("amb_night_insects.ogg", master(mix, loop=True, rms_db=-25.0), True,
         "Night bed: many crickets, far cicada chorus, a few frogs.", 0.55)

    # ---- night forest: soft wind, owls, distant crickets
    rng = np.random.default_rng(9702)
    n = loop_len(64)
    total = n / SR
    g = 0.1 + 0.6 * unit_curve(smooth_noise(n, rng, 0.04), 0, 1) ** 1.6
    lv = np.stack([leaves(n, rng, g, density=350), leaves(n, rng, np.roll(g, N(1.1)), density=350)], axis=1)
    body = np.stack([wind_body(n, rng, g, fc=280), wind_body(n, rng, np.roll(g, N(1.1)), fc=280)], axis=1)
    bed = norm(lv) * 0.6 + norm(body) * 0.5
    owls = Timeline(n, 2, circular=True)
    for t, pan, f in ((7.0, -0.6, 420), (9.2, -0.6, 410), (29.0, 0.7, 380), (31.4, 0.7, 372), (50.0, -0.2, 440)):
        hoot = _seq_hoot(rng, f)
        owls.add(distance_filter(hoot, 0.6), t, pan=pan)
    far = cricket_layer(n, rng, f=4100, rate=2.0)
    far = np.stack([far, np.roll(far, N(0.5))], axis=1)
    mix = bed + norm(owls.buf) * 0.22 + norm(far) * 0.08
    ir = make_ir(2.2, rng, predelay=0.03, bright=0.3, early=8, er_gain=0.3)
    mix = reverb(mix, ir, wet=0.4, dry=1.0, circular=True)
    mix = fft_filter(mix, lambda f: mag_lp(f, 6000, 2) * mag_hp(f, 30, 2))
    mix, _ = rotate_for_seam(mix)
    save("amb_night_forest.ogg", master(mix, loop=True, rms_db=-24.0), True,
         "Night forest: soft wind in the canopy, distant owls, faint crickets.", 0.7)

    # ---- cave: low room tone, slow water, echoing drips
    rng = np.random.default_rng(9703)
    n = loop_len(56, block=2048)
    tone = fft_filter(brown(n, rng, 2), lambda f: mag_bp(f, 25, 400, 2) * (0.4 + mag_res(f, 70, 6) + 0.7 * mag_res(f, 115, 6)))
    tone *= unit_curve(smooth_noise(n, rng, 0.05), 0.6, 1.0)[:, None]
    flow = water_noise(n, rng, 100, 1800, tilt=0.8, mod_rate=2.0, mod_depth=0.3)
    drips = Timeline(n, 2, circular=True)
    t = 0.5
    while t < n / SR - 0.5:
        drips.add(drip(rng, dist=rng.uniform(0.3, 0.8)) * rng.uniform(0.3, 1.0), t, pan=rng.uniform(-0.9, 0.9))
        t += rng.uniform(0.5, 2.6)
    ir = make_ir(3.6, rng, predelay=0.035, bright=0.3, early=12, er_gain=0.5)
    wet = reverb(norm(drips.buf) * 0.4, ir, wet=1.4, dry=0.0, circular=True)
    mix = norm(tone) * 0.6 + pan_mono(norm(flow), -0.3) * 0.1 + norm(drips.buf) * 0.35 + wet
    mix = fft_filter(mix, lambda f: mag_lp(f, 5000, 2) * mag_hp(f, 22, 2))
    mix, _ = rotate_for_seam(mix)
    save("amb_cave.ogg", master(mix, loop=True, rms_db=-23.0), True,
         "Underground cistern: low stone room tone, slow water, echoing drips.", 0.75)

    # ---- high wind (observatory, tree shrine)
    rng = np.random.default_rng(9704)
    n = loop_len(50)
    g = 0.2 + 0.8 * unit_curve(smooth_noise(n, rng, 0.07), 0, 1) ** 1.3

    def whistle(times, freqs):
        idx = np.clip((times * SR).astype(int), 0, n - 1)
        M = sum(mag_res(freqs[None, :], f, 25.0) ** 2 for f in (520.0, 780.0, 1150.0))
        return (0.3 + M) * g[idx][:, None]
    w = stft_noise(n, rng, whistle, frame=2048, circular=True)
    body = np.stack([wind_body(n, rng, g, fc=420), wind_body(n, rng, np.roll(g, N(0.9)), fc=440)], axis=1)
    mix = norm(body) * 0.7 + np.stack([w, np.roll(w, N(0.4))], axis=1) / (rms(w) + 1e-9) * 0.35
    mix = fft_filter(mix, lambda f: mag_lp(f, 5000, 2) * mag_hp(f, 40, 2))
    mix, _ = rotate_for_seam(mix)
    save("amb_wind_high.ogg", master(mix, loop=True, rms_db=-24.0), True,
         "Exposed high wind with gusts and a hollow stone whistle.", 0.7)

    # ---- dawn chorus
    rng = np.random.default_rng(9705)
    n = loop_len(60)
    total = n / SR
    g = 0.1 + 0.5 * unit_curve(smooth_noise(n, rng, 0.05), 0, 1)
    lv = np.stack([leaves(n, rng, g, density=400), leaves(n, rng, np.roll(g, N(1.2)), density=400)], axis=1)
    bed = norm(lv) * 0.5
    bed_rms = rms(bed)
    ir = make_ir(1.8, rng, predelay=0.02, bright=0.35, early=6, er_gain=0.3)
    busy = np.zeros(n, bool)
    B = lambda sp, p=1.0: Bird(sp, rng, p)
    peak = bed_rms * db2a(14)
    flock = [(B("whistler"), -0.5, 0.45, 5.0, peak), (B("warbler"), 0.3, 0.5, 6.0, peak * 0.9),
             (B("bulbul"), -0.8, 0.5, 6.5, peak), (B("trill"), 0.7, 0.6, 7.0, peak * 0.8),
             (B("whistler", 1.2), 0.85, 0.65, 8.0, peak * 0.8), (B("dove"), -0.2, 0.75, 12.0, peak * 0.8),
             (B("pewee"), 0.15, 0.6, 9.0, peak * 0.8), (B("chip"), -0.4, 0.5, 6.0, peak * 0.6),
             (B("warbler", 1.1), -0.65, 0.7, 9.0, peak * 0.7), (B("rising"), 0.5, 0.8, 20.0, peak * 0.7)]
    birds = bird_bus(n, rng, flock, total, busy, ir)
    mix = bed + birds
    mix = reverb(mix, ir, wet=0.12, dry=1.0, circular=True)
    mix, _ = rotate_for_seam(mix, busy)
    save("amb_dawn_birds.ogg", master(mix, loop=True, rms_db=-21.0), True,
         "Dawn chorus: many birds waking, light breeze.", 0.75)


def _seq_hoot(rng, f):
    a = _elem(0.32, f, f * 0.96, "arch", peak=0.35, amp=1.0, harm=((1, 1.0), (2, 0.12)))
    b = _elem(0.5, f * 0.98, f * 0.9, "arch", peak=0.4, amp=0.8, harm=((1, 1.0), (2, 0.1)))
    gap = np.zeros(N(0.18))
    return lowpass(np.concatenate([a, gap, b]), 1600, 2)


# ==========================================================================
# spatial loops (mono)
# ==========================================================================
def loops():
    rng = np.random.default_rng(9801)
    n = loop_len(16)
    tl = Timeline(n, 1, circular=True)
    t = 0.4
    while t < 15.5:
        d = rng.uniform(0.5, 1.4)
        u = np.linspace(0, 1, N(d))
        c = creak(d, 15 + 35 * np.sin(np.pi * u), rng, env=np.sin(np.pi * u) ** 0.8, pitch=rng.uniform(0.7, 1.1), lp=2600)
        tl.add(c * rng.uniform(0.4, 1.0), t)
        t += d + rng.uniform(1.0, 3.5)
    y = reverb(tl.buf, IR_SMALL, wet=0.2, dry=1.0, circular=True)
    y, _ = rotate_for_seam(y)
    save("loop_bridge.ogg", master(y, loop=True, rms_db=-20.0), True, "Rope-and-plank bridge creaking under its own weight.", 0.6)

    rng = np.random.default_rng(9802)
    n = loop_len(12)
    pour = water_noise(n, rng, 300, 6000, tilt=0.5, mod_rate=12, mod_depth=0.6)
    bub = bubble_layer(n, rng, 500, 250, 2200, amp_exp=0.5)
    slosh = water_noise(n, rng, 80, 700, tilt=1.0, mod_rate=1.5, mod_depth=0.7)
    y = norm(pour) * 0.6 + norm(bub) * 0.6 + norm(slosh) * 0.3
    y = fft_filter(y, lambda f: mag_lp(f, 6500, 2) * mag_hp(f, 50, 2) * (1 + 0.8 * mag_res(f, 900, 3)))
    y, _ = rotate_for_seam(y)
    save("loop_bucket.ogg", master(y, loop=True, rms_db=-14.0), True, "Water pouring from a spout into a counterweight bucket.", 0.7)

    rng = np.random.default_rng(9803)
    n = loop_len(2.0, block=512)
    tl = Timeline(n, 1, circular=True)
    rate = 14.0
    for k in range(int(2.0 * rate)):
        tl.add(pk(metal_hit(rng, rng.uniform(2600, 3200), 0.05, decay=0.012, bright=0.3, click=0.9)) * rng.uniform(0.5, 0.8), k / rate)
    t = tvec(n)
    whine = np.sin(2 * np.pi * 180 * t) * 0.3 + np.sin(2 * np.pi * 360 * t) * 0.12
    whine *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * t)
    grind_ = fft_filter(rng.standard_normal(n), lambda f: mag_bp(f, 300, 1800, 2)) * 0.15
    y = tl.buf + lowpass(whine, 1200, 2) * 0.35 + grind_
    y = np.roll(y, -N(0.5 / rate))          # the seam falls between two pawl ticks
    save("loop_crank.ogg", master(y, loop=True, rms_db=-18.0), True, "Hand-cranked dynamo: pawl ticks and a soft whine.", 0.55)

    rng = np.random.default_rng(9804)
    n = loop_len(14)
    tl = Timeline(n, 1, circular=True)
    t = 0.3
    while t < 13.7:
        tl.add(drip(rng, dist=rng.uniform(0.2, 0.6)) * rng.uniform(0.4, 1.0), t)
        t += rng.uniform(0.6, 2.2)
    y = reverb(tl.buf, IR_CAVE, wet=0.8, dry=1.0, circular=True)
    y, _ = rotate_for_seam(y)
    save("loop_drip.ogg", master(y, loop=True, rms_db=-22.0), True, "Water dripping from a vault into puddles, echoing.", 0.6)

    rng = np.random.default_rng(9805)
    n = loop_len(10)
    hiss = fft_filter(rng.standard_normal(n), lambda f: mag_bp(f, 1500, 8000, 2)) * unit_curve(smooth_noise(n, rng, 1.5), 0.7, 1.0)
    pops = poisson_impulses(n, rng, 3.0)
    pops = bandpass(pops, 1200, 5000, 2)
    t = tvec(n)
    hum = np.sin(2 * np.pi * 100 * t) * 0.02
    y = norm(hiss) * 0.4 + norm(pops) * 0.15 + hum
    save("loop_hum.ogg", master(y, loop=True, rms_db=-26.0), True, "Storm lantern: soft gas hiss with tiny pops.", 0.4)

    rng = np.random.default_rng(9806)
    n = loop_len(16)
    rum = fft_filter(brown(n, rng), lambda f: mag_bp(f, 22, 200, 2))
    rush = water_noise(n, rng, 120, 3000, tilt=0.9, mod_rate=5, mod_depth=0.4)
    y = norm(rum) * 0.9 + norm(rush) * 0.5
    y = reverb(y, IR_CAVE, wet=0.4, dry=1.0, circular=True)
    y, _ = rotate_for_seam(y)
    save("loop_surge.ogg", master(y, loop=True, rms_db=-14.0), True, "Low roar of the cistern tide moving through the chambers.", 0.9)

    rng = np.random.default_rng(9807)
    n = loop_len(20)
    g = 0.25 + 0.75 * unit_curve(smooth_noise(n, rng, 0.12), 0, 1) ** 1.2
    w = wind_body(n, rng, g, fc=520)
    tone = fft_filter(rng.standard_normal(n), lambda f: mag_res(f, 640, 30) + 0.6 * mag_res(f, 960, 30)) * g
    y = norm(w) * 0.8 + norm(tone) * 0.25
    y, _ = rotate_for_seam(y)
    save("loop_wind.ogg", master(y, loop=True, rms_db=-18.0), True, "Wind around the observatory parapet, hollow whistle.", 0.6)


# ==========================================================================
# music
# ==========================================================================
def music_night():
    rng = np.random.default_rng(9901)
    sc = Score(96, 52, rng, circular=True)
    n = sc.n
    sc.bus["drone"] = Timeline(n, 2, circular=True)
    sc.bus["drone"].buf += drone([38, 45, 50], n, rng, amp=1.0, breathe_cycles=4, lp=600)
    chords = [([50, 57, 60, 65], 0, 24), ([46, 53, 58, 62], 24, 24), ([48, 55, 60, 63], 48, 24), ([45, 52, 57, 60], 72, 24)]
    for ch, b, L in chords:
        sc.add("pad", pad(ch, L * sc.B + 1.0, rng, attack=5.0, release=5.0, bright=0.2, detune=9, lp=1200), b - 1.0, jitter=0)
    motif = [(0, 1, 74), (1, 1, 72), (2, 2, 69), (4, 1, 72), (5, 3, 65)]
    seq(sc, "litho", litho, motif, offset=6, pan=-0.3, gain=0.7, decay=1.4, hard=0.4)
    seq(sc, "litho", litho, [(b, d, m - 3 if m != 65 else 62) for b, d, m in motif], offset=54, pan=0.3, gain=0.65, decay=1.4, hard=0.4)
    for b, m, p in ((12, 81, 0.5), (14.5, 79, -0.4), (36, 86, 0.2), (62, 84, -0.5), (64.5, 81, 0.4), (88, 77, 0.0)):
        sc.add("bell", bell(m, 6.0, rng, soft=0.3, decay=3.5), b, pan=p, gain=0.5)
    L = {"legato": True}
    fl = [(30, 2, 62, {"scoop": 1.0}), (32, 1, 65, L), (33, 3, 67, L), (37, 1, 65), (38, 4, 62, L),
          (78, 2, 69, {"scoop": 1.5}), (80, 1, 67, L), (81, 2, 65, L), (83, 5, 62, L)]
    flute(sc, fl, pan=0.25, gain=0.8, vib_depth=0.25, breath=0.35, bright=0.2)
    ir = make_ir(4.2, rng, predelay=0.04, bright=0.32, early=12, er_gain=0.45)
    levels = {"drone": (0.22, 0.1), "pad": (0.35, 0.25), "litho": (1.2, 0.7), "bell": (0.5, 0.8), "flute": (0.5, 0.7)}
    m = sc.mix(levels, ir)
    m = fft_filter(m, lambda f: mag_hp(f, 30, 2) * mag_lp(f, 9000, 2))
    save("mus_night.ogg", master(m, loop=True, rms_db=-21.0), True,
         "Night (52 BPM, D minor): deep drone, dark pads, sparse lithophone, far bells and a breathy flute; seamless loop.", 0.5)


def music_dawn():
    rng = np.random.default_rng(9902)
    sc = Score(80, 60, rng, circular=True)
    chords = [[50, 57, 62, 64], [55, 59, 62, 66, 68], [50, 57, 62, 66, 69], [52, 57, 61, 64, 68],
              [55, 59, 62, 64, 68], [50, 57, 62, 64, 69], [47, 54, 61, 64], [52, 59, 62, 66, 68],
              [50, 57, 62, 66], [55, 59, 64, 68]]
    chord_pads(sc, chords, 8, attack=2.5, release=3.0, bright=0.45)
    tones = [[62, 64, 69, 74], [62, 66, 68, 71], [62, 66, 69, 74], [61, 64, 68, 73], [62, 64, 68, 71],
             [62, 64, 69, 76], [61, 64, 66, 73], [62, 66, 68, 74], [62, 66, 69, 74], [64, 68, 71, 76]]
    for c, T in enumerate(tones):
        dens = 4 if c < 3 else 8
        for k in range(dens):
            pos = k * (8 / dens)
            idx = [0, 2, 1, 3, 2, 1, 3, 2][k % 8]
            sc.add("kal", kalimba(T[idx], 2.0, rng, decay=1.1), c * 8 + pos, pan=(idx - 1.5) * 0.3, gain=0.5 + 0.03 * c)
    L = {"legato": True}
    fl = [(24, 2, 74, {"scoop": 1.0}), (26, 1, 76, L), (27, 2, 78, L), (29, 1, 76, L), (30, 2, 74, L),
          (48, 1, 76), (49, 1, 78, L), (50, 2, 81, L), (52, 1, 80, L), (53, 3, 78, {"grace": 81}),
          (64, 2, 81), (66, 1, 80, L), (67, 1, 78, L), (68, 4, 74, L)]
    flute(sc, fl, pan=0.15, gain=0.9, vib_depth=0.18, breath=0.22, bright=0.42)
    for b in (0.0, 40.0):
        sc.add("bell", bell(74, 7.0, rng, soft=0.45, decay=4.0), b, pan=-0.3, gain=0.6)
    ir = make_ir(2.8, rng, predelay=0.022, bright=0.5, early=12, er_gain=0.4)
    levels = {"pad": (0.42, 0.25), "kal": (0.6, 0.3), "flute": (0.75, 0.45), "bell": (0.5, 0.6)}
    m = sc.mix(levels, ir)
    m = fft_filter(m, lambda f: mag_hp(f, 35, 2) * mag_lp(f, 11000, 2))
    save("mus_dawn.ogg", master(m, loop=True, rms_db=-19.5), True,
         "Dawn (60 BPM, D Lydian colour): warming pads, kalimba that thickens, a rising flute; seamless loop.", 0.55)


def music_dusk():
    rng = np.random.default_rng(9903)
    sc = Score(48, 56, rng, circular=True)
    chords = [[50, 57, 62, 66], [47, 54, 59, 62], [46, 53, 58, 62], [45, 52, 57, 60], [50, 57, 60, 65], [45, 52, 57, 61]]
    chord_pads(sc, chords, 8, attack=2.5, release=3.5, bright=0.35)
    for b, m in ((0, 74), (8, 71), (16, 70), (24, 69), (32, 65), (40, 64)):
        sc.add("litho", litho(m, 3.0, rng, decay=1.3, hard=0.4), b + 2, pan=0.3 - (b / 48) * 0.6, gain=0.7)
        sc.add("zither", pluck(m - 12, 4.0, rng, bright=0.35, decay=2.6), b + 5, pan=-0.3, gain=0.5)
    ir = make_ir(3.0, rng, predelay=0.025, bright=0.38, early=12, er_gain=0.4)
    levels = {"pad": (0.42, 0.28), "litho": (1.1, 0.6), "zither": (1.2, 0.6)}
    m = sc.mix(levels, ir)
    m = fft_filter(m, lambda f: mag_hp(f, 35, 2) * mag_lp(f, 10000, 2))
    save("mus_dusk.ogg", master(m, loop=True, rms_db=-20.0), True,
         "Dusk (56 BPM): the major theme sinking into minor as the sun sets; stone and zither over pads; loop.", 0.5)


if __name__ == "__main__":
    import sys
    jobs = {"mech": mechanisms, "water": water, "light": light, "torch": torch, "bells": bells, "stingers": stingers,
            "beds": beds, "loops": loops, "night": music_night, "dawn": music_dawn, "dusk": music_dusk}
    for k in (sys.argv[1:] or list(jobs)):
        print("expansion:", k)
        jobs[k]()
