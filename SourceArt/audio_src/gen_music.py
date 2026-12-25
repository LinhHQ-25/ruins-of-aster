"""
gen_music.py - original score for Ruins of Aster (all melodies written for this project).

  mus_menu.ogg            D major pentatonic; pad + kalimba ostinato + bamboo flute (loop, 60 s)
  mus_explore.ogg         D minor pentatonic; drone, stone lithophone motifs, zither, distant flute,
                          lots of rests (loop, 120 s)
  mus_restored.ogg        the exploration theme re-harmonised in D major, brighter (loop, 90 s)
  mus_ending.ogg          uplifting finale ending on a sustained D(add9) chord (45 s)
  stinger_discovery.ogg   short hopeful flourish (6 s)

Loops are rendered on a circular timeline with circular reverb, so pads and
reverb tails at the end wrap around into the beginning.
"""
import numpy as np

from audiolib import (SR, N, Timeline, make_ir, reverb, master, save, db2a, rms, fft_filter,
                      mag_lp, mag_hp, mag_res, unit_curve, smooth_noise, stft_noise, pan_mono)
from instruments import pluck, kalimba, litho, bell, pad, drone, flute_line


class Score:
    """Beat-based multi-bus arranger with optional circular (loop) timeline."""

    def __init__(self, beats, bpm, rng, circular=True, tail=0.0):
        self.B = 60.0 / bpm
        self.rng = rng
        self.circular = circular
        self.total = beats * self.B
        self.n = N(self.total + (0 if circular else tail))
        self.bus = {}

    def _b(self, name):
        if name not in self.bus:
            self.bus[name] = Timeline(self.n, 2, circular=self.circular)
        return self.bus[name]

    def add(self, bus, sig, beat, pan=0.0, gain=1.0, jitter=0.006, sec=False):
        t = beat if sec else beat * self.B
        if jitter:
            t0 = t
            t += self.rng.normal(0, jitter)
            if t < 0 <= t0:  # never let a downbeat at the loop start wrap to the end
                t = t0 + abs(t - t0)
        if not self.circular:
            t = max(0.0, t)
        self._b(bus).add(sig, float(t), gain=gain, pan=pan)

    def mix(self, levels, ir, circular=True):
        """levels: bus -> (dry_gain, reverb_send)."""
        dry = np.zeros((self.n, 2))
        send = np.zeros((self.n, 2))
        for name, tl in self.bus.items():
            g, s = levels.get(name, (1.0, 0.3))
            dry += tl.buf * g
            send += tl.buf * s
        wet = reverb(send, ir, wet=1.0, dry=0.0, circular=circular, tail=False)
        out = dry + wet[:self.n]
        tot = rms(out)
        print("    bus levels (dry, dB re mix): " + ", ".join(
            f"{k} {20 * np.log10(rms(tl.buf * levels.get(k, (1, 0))[0]) / tot + 1e-12):.1f}"
            for k, tl in self.bus.items()) + f", reverb {20 * np.log10(rms(wet) / tot):.1f}")
        return out


def chord_pads(sc, chords, beats_each, attack=2.0, release=3.0, bright=0.45, amp=1.0, lead=0.25,
               bus="pad", lp=2600.0):
    for i, ch in enumerate(chords):
        dur = beats_each * sc.B
        p = pad(ch, dur + lead, sc.rng, attack=attack, release=release, bright=bright, amp=amp, lp=lp)
        sc.add(bus, p, i * beats_each - lead / sc.B, jitter=0)


def flute(sc, phrase, beat_offset=0.0, pan=0.1, gain=1.0, **kw):
    """phrase: list of (beat, dur_beats, midi, opts dict)."""
    notes = []
    for b, d, m, *opt in phrase:
        o = dict(opt[0]) if opt else {}
        o.update(t=(b + beat_offset) * sc.B, d=d * sc.B, m=m)
        notes.append(o)
    total = sc.n / SR + (0.0 if not sc.circular else 0.0)
    y = flute_line(notes, sc.rng, total, **kw)
    sc.add("flute", y, 0.0, pan=pan, gain=gain, jitter=0)


def seq(sc, bus, inst, phrase, offset=0.0, pan=0.0, gain=1.0, **kw):
    """phrase: list of (beat, dur_beats, midi[, vel]) rendered with instrument function."""
    for item in phrase:
        b, d, m = item[:3]
        v = item[3] if len(item) > 3 else 1.0
        y = inst(m, max(d * sc.B + 1.5, 1.2), sc.rng, **kw)
        sc.add(bus, y, b + offset, pan=pan, gain=gain * v * sc.rng.uniform(0.9, 1.0))


# ==========================================================================
# mus_menu
# ==========================================================================
def menu():
    rng = np.random.default_rng(7001)
    sc = Score(64, 64, rng, circular=True)
    chords = [[50, 57, 64, 66], [47, 54, 57, 62], [55, 59, 62, 66], [57, 62, 64],
              [54, 57, 62, 64], [54, 57, 61, 64], [55, 59, 62, 66, 69], [57, 62, 64]]
    basses = [38, 35, 43, 45, 42, 42, 43, 45]
    chord_pads(sc, chords, 8, attack=1.8, release=3.0, bright=0.45)
    # A major colour at the end of the Asus bar (sus resolves)
    sc.add("pad", pad([57, 61, 64], 2.6 * sc.B, rng, attack=1.0, release=2.5, bright=0.45, amp=0.6), 61.4,
           jitter=0)
    for i, b in enumerate(basses):
        sc.add("bass", pluck(b, 6.0, rng, bright=0.15, decay=3.5, pos=0.3), i * 8, gain=0.9)
        sc.add("bass", pluck(b, 4.0, rng, bright=0.1, decay=2.5, pos=0.3), i * 8 + 4.5, gain=0.5)
    # kalimba ostinato (8ths) on chord tones
    tones = [[62, 66, 69, 74], [59, 62, 66, 71], [62, 67, 71, 74], [62, 64, 69, 74],
             [62, 66, 69, 76], [61, 64, 69, 73], [62, 66, 71, 74], [61, 64, 69, 76]]
    pats = [[0, None, 2, 1, 3, None, 2, None, 0, None, 2, 1, 3, 2, None, None],
            [0, None, 2, None, 3, 1, 2, None, 1, None, 3, None, 2, None, 1, None]]
    for c, T in enumerate(tones):
        pat = pats[c % 2]
        for k, idx in enumerate(pat):
            if idx is None:
                continue
            v = (0.85 if k % 4 == 0 else 0.6) * rng.uniform(0.85, 1.0)
            sc.add("kal", kalimba(T[idx], 2.4, rng, decay=1.3), c * 8 + k * 0.5, pan=(idx - 1.5) * 0.25,
                   gain=v)
    # bamboo flute melody (two phrases)
    L = {"legato": True}
    A = [(8.0, 1.0, 69), (9.0, 0.5, 71, L), (9.5, 1.5, 74, L), (11.0, 0.5, 71), (11.5, 2.4, 69, L),
         (16.0, 1.0, 71, {"scoop": 1.0}), (17.0, 0.5, 74), (17.5, 1.5, 76, L), (19.0, 0.5, 74, L),
         (19.5, 0.5, 71, L), (20.0, 2.8, 74, {"grace": 76}),
         (24.0, 1.5, 76), (25.5, 0.5, 74, L), (26.0, 1.0, 71, L), (27.0, 3.6, 69, L)]
    Bp = [(40.0, 1.5, 78, {"scoop": 1.0}), (41.5, 0.5, 76, L), (42.0, 1.0, 69), (43.0, 0.5, 71),
          (43.5, 0.5, 69, L), (44.0, 2.8, 76, L),
          (48.0, 0.5, 74), (48.5, 0.5, 76, L), (49.0, 1.5, 78, L), (50.5, 0.5, 81, L), (51.0, 1.0, 78, L),
          (52.0, 1.0, 76), (53.0, 0.5, 74, L), (53.5, 0.5, 71, L), (54.0, 1.9, 74, {"grace": 76}),
          (56.0, 1.0, 76), (57.0, 0.5, 74, L), (57.5, 0.5, 71, L), (58.0, 3.4, 69, L)]
    flute(sc, A + Bp, pan=0.12, gain=1.0, vib_depth=0.17, breath=0.25)
    # soft temple chime at the top of each half
    for b in (0.0, 32.0):
        sc.add("bell", bell(74, 7.0, rng, soft=0.4, decay=4.0), b + 0.05, pan=-0.3)
    ir = make_ir(2.6, rng, predelay=0.025, bright=0.45, early=12, er_gain=0.4)
    levels = {"pad": (0.4, 0.2), "bass": (0.6, 0.08), "kal": (0.45, 0.22), "flute": (0.62, 0.3),
              "bell": (0.25, 0.35)}
    mix = sc.mix(levels, ir)
    mix = fft_filter(mix, lambda f: mag_hp(f, 35, 2) * mag_lp(f, 11000, 2))
    # start the file 80 ms before the downbeat (circular rotation: still seamless), so the loop
    # point sits in sustained material rather than on an attack
    mix = np.roll(mix, N(0.08), axis=0)
    mix = master(mix, loop=True, rms_db=-19.0)
    save("mus_menu.ogg", mix, True,
         "Menu theme (64 BPM, D major pentatonic): warm pads, kalimba ostinato, zither bass and an "
         "original bamboo-flute melody; seamless 16-bar loop.", 0.6)


# ==========================================================================
# shared exploration material (D minor pentatonic: D F G A C)
# ==========================================================================
M1 = [(0, .5, 69), (.5, .5, 72), (1, 1.5, 74), (2.5, .5, 72), (3, 1, 69), (4, 1, 67), (5, 3, 69)]
M1_MAJOR = [(0, .5, 69), (.5, .5, 71), (1, 1.5, 74), (2.5, .5, 71), (3, 1, 69), (4, 1, 66), (5, 3, 69)]


def explore():
    rng = np.random.default_rng(7002)
    sc = Score(120, 60, rng, circular=True)
    n = sc.n
    # drone D2 + A2 breathing slowly
    sc.bus["drone"] = Timeline(n, 2, circular=True)
    sc.bus["drone"].buf += drone([38, 45], n, rng, amp=1.0, breathe_cycles=5, lp=700)
    # dark pads with long swells
    chords = [([50, 57, 64, 65], 0, 32), ([46, 53, 57, 64], 32, 16), ([48, 55, 62, 67], 48, 16),
              ([50, 57, 60, 64, 65], 64, 32), ([46, 55, 57, 62], 96, 16), ([45, 52, 62, 64], 112, 8)]
    for ch, b, L in chords:
        p = pad(ch, L * sc.B + 1.0, rng, attack=4.0, release=4.5, bright=0.25, detune=9, lp=1500)
        sc.add("pad", p, b - 1.0, jitter=0)
    # stone lithophone motifs (the temple's voice)
    seq(sc, "litho", litho, M1, offset=8, pan=-0.2, gain=0.9, decay=1.1)
    M2 = [(0, .5, 62), (.5, .5, 65), (1, 1, 67), (2, 1.5, 69), (3.5, .5, 67), (4, 1, 65), (5, 3, 62)]
    seq(sc, "litho", litho, M2, offset=22, pan=0.25, gain=0.75, decay=1.1)
    seq(sc, "litho", litho, [(0, .5, 74), (.5, .5, 72), (1, 2.5, 69)], offset=70, pan=-0.3, gain=0.7)
    M1_low = [(b, d, {69: 67, 72: 69, 74: 72, 67: 65}[m]) for b, d, m in M1]
    seq(sc, "litho", litho, M1_low, offset=82, pan=0.2, gain=0.8, decay=1.1)
    seq(sc, "litho", litho, [(0, 2, 57, 0.6), (0.02, 2, 62, 0.5)], offset=115.2, pan=0.0, gain=0.7)
    # zither plucks with dan-tranh style bends
    zi = [(34.0, 65, dict(bend=(0.55, 0.25, 2.0)), -0.35, 0.8),
          (37.0, 69, dict(vib=(0.4, 5.5, 0.25)), 0.3, 0.7),
          (40.0, 74, dict(vib=(0.5, 5.0, 0.2)), -0.1, 0.65),
          (43.0, 72, dict(bend=[(0.5, 0.3, 2.0), (1.4, 0.4, -2.0)]), 0.35, 0.7),
          (58.0, 50, {}, 0.0, 0.6), (58.05, 57, {}, 0.1, 0.5),
          (75.0, 62, dict(bend=(0.6, 0.3, 1.0)), -0.4, 0.6), (77.5, 65, {}, 0.4, 0.5),
          (90.0, 57, dict(vib=(0.5, 5.0, 0.2)), 0.2, 0.55)]
    for b, m, kw, p, g in zi:
        sc.add("zither", pluck(m, 4.5, rng, bright=0.45, decay=2.8, **kw), b, pan=p, gain=g)
    # distant bamboo flute phrases
    L = {"legato": True}
    ph1 = [(49, 1.5, 67, {"scoop": 1.0}), (50.5, .5, 69, L), (51, 2.2, 72, L),
           (54, 1, 74, {"grace": 76}), (55, .5, 72, L), (55.5, .5, 69, L), (56, 3, 67, L)]
    ph2 = [(97, 1.5, 74, {"scoop": 1.5}), (98.5, .5, 77, L), (99, 2.5, 79, L),
           (102, .5, 77), (102.5, .5, 74, L), (103, 1, 72, L), (104, 3.8, 74, {"grace": 77}),
           (108.5, .5, 69, {"a": 0.7}), (109, 2.5, 67, {"legato": True, "a": 0.7})]
    flute(sc, ph1 + ph2, pan=0.3, gain=1.0, vib_depth=0.22, breath=0.3)
    # soft bells
    for b, m, p in ((0.5, 62, -0.4), (64.0, 57, 0.4), (112.0, 62, -0.2)):
        sc.add("bell", bell(m, 9.0, rng, soft=0.35, decay=5.5), b, pan=p)
    # pitched wind: very soft breathy swells tuned to the chord (circular STFT noise)
    sw = unit_curve(smooth_noise(n, rng, 0.04), 0, 1) ** 3

    def wind_mag(times, freqs):
        idx = np.clip((times * SR).astype(int), 0, n - 1)
        M = sum(mag_res(freqs[None, :], f, 40.0) ** 2 for f in (293.7, 440.0, 587.3, 659.3))
        return M * sw[idx][:, None]
    # frame 1920 -> hop 480 divides the loop length exactly, so the texture is circular
    w = stft_noise(n, rng, wind_mag, frame=1920, circular=True)
    sc.bus["wind"] = Timeline(n, 2, circular=True)
    sc.bus["wind"].buf += np.stack([w, np.roll(w, N(0.21))], axis=1) / (rms(w) + 1e-9)

    ir = make_ir(3.2, rng, predelay=0.03, bright=0.42, early=12, er_gain=0.45)
    levels = {"drone": (0.23, 0.08), "pad": (0.35, 0.2), "litho": (1.3, 0.6), "zither": (1.35, 0.7),
              "flute": (0.6, 0.6), "bell": (0.45, 0.5), "wind": (0.012, 0.03)}
    mix = sc.mix(levels, ir)
    mix = fft_filter(mix, lambda f: mag_hp(f, 30, 2) * mag_lp(f, 10000, 2))
    mix = master(mix, loop=True, rms_db=-20.0)
    save("mus_explore.ogg", mix, True,
         "Exploration (60 BPM, D minor pentatonic): soft drone and dark pads, stone-lithophone motifs, "
         "zither bends and a distant bamboo flute, separated by long rests; seamless 120 s loop.", 0.5)


# ==========================================================================
def restored():
    rng = np.random.default_rng(7003)
    sc = Score(96, 64, rng, circular=True)
    chords = [[50, 57, 62, 64, 66], [47, 54, 57, 62], [55, 59, 62, 66], [57, 62, 64],
              [54, 57, 62, 64], [55, 57, 59, 62], [54, 57, 62, 64], [57, 61, 64, 69],
              [55, 59, 62, 67], [54, 57, 62, 66], [52, 55, 59, 62], [57, 62, 64]]
    basses = [38, 35, 43, 45, 42, 43, 35, 45, 43, 42, 40, 45]
    chord_pads(sc, chords, 8, attack=1.6, release=2.8, bright=0.55)
    sc.add("pad", pad([57, 61, 64], 2.6 * sc.B, rng, attack=1.0, release=2.5, bright=0.5, amp=0.6), 93.4,
           jitter=0)
    for i, b in enumerate(basses):
        sc.add("bass", pluck(b, 6.0, rng, bright=0.15, decay=3.5, pos=0.3), i * 8, gain=0.9)
        sc.add("bass", pluck(b + 12 if b < 40 else b, 4.0, rng, bright=0.12, decay=2.5, pos=0.3),
               i * 8 + 3, gain=0.45)
        sc.add("bass", pluck(b, 4.0, rng, bright=0.12, decay=2.5, pos=0.3), i * 8 + 4.5, gain=0.5)
    # kalimba: quarter notes in the first and last third, flowing 8ths in the middle
    tones = [[62, 66, 69, 74], [59, 62, 66, 71], [62, 67, 71, 74], [62, 64, 69, 74],
             [62, 66, 69, 74], [62, 67, 69, 71], [59, 62, 66, 71], [61, 64, 69, 73],
             [62, 67, 71, 74], [62, 66, 69, 74], [59, 64, 67, 71], [62, 64, 69, 74]]
    for c, T in enumerate(tones):
        eighths = 4 <= c < 8
        steps = 16 if eighths else 8
        pat = [0, 2, 1, 3, 2, 1, 3, 2] if not eighths else [0, None, 2, 1, 3, None, 2, 1,
                                                             0, None, 3, 2, 1, None, 2, None]
        for k in range(steps):
            idx = pat[k % len(pat)]
            if idx is None:
                continue
            pos = k * (0.5 if eighths else 1.0)
            v = (0.85 if pos % 4 == 0 else 0.6) * rng.uniform(0.85, 1.0)
            sc.add("kal", kalimba(T[idx], 2.2, rng, decay=1.2), c * 8 + pos, pan=(idx - 1.5) * 0.3, gain=v)
    # lithophone states the theme, now in major
    seq(sc, "litho", litho, M1_MAJOR, offset=8, pan=-0.25, gain=0.85, decay=1.2, hard=0.5)
    up2 = {66: 71, 69: 74, 71: 76, 74: 78}  # two steps up the D major pentatonic scale
    seq(sc, "litho", litho, [(b, d, up2[m]) for b, d, m in M1_MAJOR], offset=64, pan=-0.2,
        gain=0.75, decay=1.2, hard=0.5)
    # zither counter-lines
    zi = [(34, 1, 69), (35, .5, 71), (35.5, .5, 69), (36, 2, 66), (40, 1, 74), (41, .5, 76), (41.5, .5, 74),
          (42, 2, 71)]
    for b, d, m in zi:
        sc.add("zither", pluck(m, 3.5, rng, bright=0.5, decay=2.4, vib=(0.6, 5.0, 0.12) if d >= 2 else None),
               b, pan=0.35, gain=0.6)
    # flute
    L = {"legato": True}
    fl = [(16, .5, 74), (16.5, .5, 76, L), (17, 1.5, 78, L), (18.5, .5, 76, L), (19, 1, 74, L), (20, 1, 71),
          (21, 2.8, 74, {"grace": 76}), (24, 1, 76), (25, .5, 78, L), (25.5, 1.5, 81, L), (27, .5, 78, L),
          (27.5, .5, 76, L), (28, 3.4, 74, L),
          (48, 1, 78, {"scoop": 1.0}), (49, .5, 76, L), (49.5, .5, 74, L), (50, 1.9, 76, L), (52, .5, 74),
          (52.5, .5, 71, L), (53, 1, 69, L), (54, .5, 71), (54.5, 1.4, 74, L), (56, 1, 76), (57, 1, 78, L),
          (58, 3.4, 81, {"grace": 83}),
          (80, 1, 71), (81, .5, 74, L), (81.5, 1.5, 76, L), (83, 1, 74, L), (84, .5, 71), (84.5, .5, 69, L),
          (85, 2.8, 71, L), (88, 1, 69), (89, .5, 71, L), (89.5, 1.5, 74, L), (91, 3.6, 76, {"grace": 78})]
    flute(sc, fl, pan=0.12, gain=1.0, vib_depth=0.17, breath=0.22, bright=0.4)
    for b in (0.0, 48.0):
        sc.add("bell", bell(74, 7.0, rng, soft=0.45, decay=4.0), b + 0.05, pan=-0.35)
        sc.add("bell", bell(81, 6.0, rng, soft=0.4, decay=3.5), b + 0.1, pan=0.35, gain=0.6)
    ir = make_ir(2.5, rng, predelay=0.022, bright=0.5, early=12, er_gain=0.4)
    levels = {"pad": (0.4, 0.22), "bass": (0.65, 0.1), "kal": (0.6, 0.3), "litho": (1.3, 0.6),
              "zither": (1.45, 0.7), "flute": (0.75, 0.45), "bell": (0.5, 0.6)}
    mix = sc.mix(levels, ir)
    mix = fft_filter(mix, lambda f: mag_hp(f, 35, 2) * mag_lp(f, 11000, 2))
    mix = np.roll(mix, N(0.08), axis=0)  # loop point 80 ms before the downbeat (see menu)
    mix = master(mix, loop=True, rms_db=-18.5)
    save("mus_restored.ogg", mix, True,
         "Restored (64 BPM, D major pentatonic): the exploration theme re-harmonised and brighter; "
         "flowing kalimba, lithophone theme, zither counter-lines and flute; seamless 24-bar loop.", 0.55)


# ==========================================================================
def ending():
    rng = np.random.default_rng(7004)
    sc = Score(32, 60, rng, circular=False, tail=13.0)
    chords = [([47, 54, 57, 62], 0, 4), ([55, 57, 59, 62], 4, 4), ([54, 57, 62, 64], 8, 4),
              ([57, 61, 64, 69], 12, 4), ([47, 54, 59, 62, 66], 16, 4), ([55, 59, 62, 66, 69], 20, 4),
              ([52, 59, 62, 67], 24, 4), ([57, 62, 64, 69], 28, 2), ([57, 61, 64, 69], 30, 2)]
    for ch, b, L in chords:
        p = pad(ch, L + 0.3, rng, attack=1.5 if b else 3.0, release=2.2, bright=0.5 + b / 100, amp=0.8 + b / 80)
        sc.add("pad", p, max(0, b - 0.3), jitter=0)
    final = pad([38, 50, 57, 62, 64, 66, 69], 9.0, rng, attack=1.2, release=4.0, bright=0.55, amp=1.1)
    sc.add("pad", final, 31.8, jitter=0)
    for b, m in ((0, 35), (4, 43), (8, 42), (12, 45), (16, 35), (20, 43), (24, 40), (28, 45), (32, 38)):
        sc.add("bass", pluck(m, 7.0 if b == 32 else 4.5, rng, bright=0.15, decay=4.0, pos=0.3), b, gain=0.9)
    # kalimba: sparse at first, flowing from bar 5, final arpeggio
    kal = [(0.5, 66), (1.5, 69), (2.5, 71), (3.5, 74), (4.5, 67), (5.5, 69), (6.5, 71), (7.5, 74)]
    for b, m in kal:
        sc.add("kal", kalimba(m, 2.5, rng), b, pan=(m - 70) * 0.06, gain=0.6)
    arp = {16: [59, 62, 66, 71], 20: [62, 67, 71, 74], 24: [59, 64, 67, 71], 28: [62, 64, 69, 74]}
    for b0, T in arp.items():
        for k in range(8):
            sc.add("kal", kalimba(T[[0, 2, 1, 3, 2, 1, 3, 2][k]], 2.2, rng), b0 + k * 0.5,
                   pan=([0, 2, 1, 3, 2, 1, 3, 2][k] - 1.5) * 0.3, gain=0.5 if k % 2 else 0.7)
    for k, m in enumerate([62, 66, 69, 74, 76, 78]):
        sc.add("kal", kalimba(m, 4.0, rng, decay=2.2), 32.0 + k * 0.18, pan=(k - 2.5) * 0.2, gain=0.6)
    # zither swells in the build-up
    for b, m in ((16, 71), (18, 74), (20, 74), (22, 76), (24, 79), (26, 78)):
        sc.add("zither", pluck(m, 3.0, rng, bright=0.5, decay=2.2), b + 0.5, pan=0.4, gain=0.45)
    L = {"legato": True}
    fl = [(8, .5, 69), (8.5, .5, 71, L), (9, 1.5, 74, L), (10.5, .5, 71, L), (11, 1, 69, L), (12, 1, 66),
          (13, 2.8, 69, {"grace": 71}),
          (16, .5, 74), (16.5, .5, 76, L), (17, 1.5, 78, L), (18.5, .5, 76, L), (19, 1, 74, L), (20, 1, 71),
          (21, 1, 74, L), (22, 1.8, 76, L),
          (24, 1, 78, {"scoop": 1.0}), (25, 2, 81, L), (27, 1, 83, L), (28, 2, 81, L), (30, .5, 78),
          (30.5, 1.4, 76, L), (32, 7.5, 74, {"grace": 76})]
    flute(sc, fl, pan=0.1, gain=1.0, vib_depth=0.2, breath=0.22, bright=0.45)
    sc.add("bell", bell(62, 10.0, rng, soft=0.4, decay=6.0), 0.0, pan=-0.3, gain=0.8)
    sc.add("bell", bell(74, 12.0, rng, soft=0.45, decay=6.5), 32.0, pan=-0.3)
    sc.add("bell", bell(81, 10.0, rng, soft=0.4, decay=5.5), 32.08, pan=0.35, gain=0.6)
    seq(sc, "litho", litho, [(b, d, m) for b, d, m in M1_MAJOR], offset=24, pan=-0.3, gain=0.5, hard=0.5)
    ir = make_ir(3.0, rng, predelay=0.025, bright=0.5, early=12, er_gain=0.4)
    levels = {"pad": (0.5, 0.3), "bass": (0.55, 0.15), "kal": (0.52, 0.35), "zither": (1.55, 0.8),
              "flute": (0.65, 0.45), "bell": (0.55, 0.7), "litho": (1.5, 0.8)}
    mix = sc.mix(levels, ir, circular=False)
    # gentle overall arc: start softly, fade the final chord
    n = mix.shape[0]
    t = np.arange(n) / SR
    arc = np.clip(0.55 + 0.45 * t / 24, 0, 1)
    fade_out = np.clip((45.0 - t) / 11.0, 0, 1) ** 1.6
    mix = mix * (arc * fade_out)[:, None]
    mix = mix[:N(45.0)]
    mix = fft_filter(mix, lambda f: mag_hp(f, 35, 2) * mag_lp(f, 11000, 2))
    mix = master(mix, loop=False, rms_db=-18.0, fade_out=0.5)
    save("mus_ending.ogg", mix, False,
         "Finale (60 BPM, D major): the theme returns on flute over rising harmony, builds, then resolves on "
         "a long D(add9) chord with bells that fades to silence. Not looped.", 0.7)


def stinger():
    rng = np.random.default_rng(7005)
    sc = Score(6, 60, rng, circular=False, tail=2.0)
    for k, m in enumerate([57, 62, 64, 66, 69, 74, 76]):
        sc.add("kal", kalimba(m, 3.0, rng, decay=1.6), 0.02 + k * 0.075, pan=(k - 3) * 0.2,
               gain=0.55 + 0.06 * k, jitter=0)
        sc.add("zither", pluck(m, 3.0, rng, bright=0.5, decay=2.0), 0.02 + k * 0.075, pan=-(k - 3) * 0.15,
               gain=0.35, jitter=0)
    sc.add("bell", bell(74, 6.0, rng, soft=0.45, decay=3.5), 0.55, pan=-0.3, jitter=0)
    sc.add("bell", bell(81, 5.0, rng, soft=0.4, decay=3.0), 0.6, pan=0.35, gain=0.6, jitter=0)
    for k, m in enumerate([86, 90, 93]):
        sc.add("kal", kalimba(m, 2.5, rng, decay=1.0, tine=0.1), 0.75 + k * 0.14, pan=0.4 - k * 0.3,
               gain=0.28, jitter=0)
    sc.add("pad", pad([50, 57, 62, 64, 66, 69], 2.2, rng, attack=0.45, release=2.6, bright=0.6), 0.15, jitter=0)
    ir = make_ir(3.0, rng, predelay=0.02, bright=0.5, early=12, er_gain=0.4)
    levels = {"pad": (0.45, 0.3), "kal": (0.48, 0.33), "zither": (0.8, 0.5), "bell": (0.58, 0.7)}
    mix = sc.mix(levels, ir, circular=False)[:N(6.0)]
    t = np.arange(mix.shape[0]) / SR
    mix *= (np.clip((6.0 - t) / 2.5, 0, 1) ** 1.5)[:, None]
    mix = fft_filter(mix, lambda f: mag_hp(f, 35, 2) * mag_lp(f, 11000, 2))
    mix = master(mix, loop=False, rms_db=-18.0, fade_out=0.3)
    save("stinger_discovery.ogg", mix, False,
         "Discovery stinger: rising kalimba/zither arpeggio, bronze bells and a blooming D(add9) pad (~6 s).", 0.7)


if __name__ == "__main__":
    import sys
    jobs = {"menu": menu, "explore": explore, "restored": restored, "ending": ending, "stinger": stinger}
    for k in (sys.argv[1:] or list(jobs)):
        print("music:", k)
        jobs[k]()
