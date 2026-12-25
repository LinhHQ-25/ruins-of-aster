"""Ruins of Aster - UI sprite generator (uGUI). Writes ui_out/sprites/*.png.

build(out_dir) -> list of manifest entries {file,size,border,pivot,notes}
Border order follows Unity's Sprite.border / spriteBorder: (left, bottom, right, top) in px.
Nothing runs at import time.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from uikit import Canvas, finalize, hexc, smoothstep, value_noise, arc_pts, bezier, resample

# ---------------------------------------------------------------- palette (CONTRACT.md UI + refs)
# Aged-temple palette (v3): weathered dark sandstone panels, worn antique brass with verdigris, foxed parchment.
PANEL = hexc("#231C15")
PANEL_TOP = hexc("#3A3127")
PANEL_BOT = hexc("#1E1913")
GOLD = hexc("#B8955A")
GOLD_HI = hexc("#CDAE6E")
GOLD_LO = hexc("#82663A")
GOLD_BRIGHT = hexc("#DDBE7C")
VERDIGRIS = hexc("#6F9A85")
CREAM = hexc("#EADBC0")
CARD = hexc("#362D23")
CARD_EDGE = hexc("#5A4A36")
TEAL_BTN = hexc("#2E261D")
PRIM_TOP = hexc("#B89155")
PRIM_BOT = hexc("#6E5230")
GREEN = hexc("#6E9A55")
PAPER = hexc("#E2D2AE")
WHITE = np.ones(3, np.float32)
BLACK = np.zeros(3, np.float32)


def _grain(pm, amount, seed, cell=1.2):
    """Faint luminance grain on a premultiplied image (keeps rgb <= alpha)."""
    h, w = pm.shape[:2]
    n = value_noise(h, w, cell, seed=seed, octaves=2)
    pm[..., :3] *= (1.0 + amount * n)[..., None]
    pm[..., :3] = np.clip(pm[..., :3], 0, pm[..., 3:4])
    return pm


# ======================================================================= weathering helpers (v3)
def _worn_sd(c, sd, seed, amp=1.1, fine=0.45, cell=22):
    """Chipped, uneven outline: the shape's SDF pushed in and out by noise (final px)."""
    n1 = value_noise(c.H, c.W, cell * c.ss, seed=seed, octaves=3)
    n2 = value_noise(c.H, c.W, 5 * c.ss, seed=seed + 1, octaves=2)
    chips = np.clip(value_noise(c.H, c.W, 9 * c.ss, seed=seed + 2, octaves=2) - 0.45, 0, 1) * 6.0
    return sd + amp * n1 + fine * n2 + chips * smoothstep(-6.0, 0.0, sd)


def _stone_fill(c, top, bot, seed, y0=0.0, y1=None, stains=0.22, speck=0.06):
    """Mottled weathered stone: vertical gradient, broad blotches, darker water stains and fine speckle."""
    y1 = c.h if y1 is None else y1
    col = c.vgrad(top, bot, y0, y1)
    mott = value_noise(c.H, c.W, 34 * c.ss, seed=seed, octaves=4)
    col = col * (1.0 + 0.12 * mott)[..., None]
    st = smoothstep(0.15, 0.6, value_noise(c.H, c.W, 18 * c.ss, seed=seed + 7, octaves=3))
    col = col * (1.0 - stains * st)[..., None]
    # streaks running down from the top edge (rain marks on an abandoned slab)
    streak = smoothstep(0.35, 0.8, value_noise(c.H, c.W, 3 * c.ss, seed=seed + 9, octaves=1)) * smoothstep(c.h * 0.9, 0.0, c.Y)
    col = col * (1.0 - 0.10 * streak)[..., None]
    sp = np.random.default_rng(seed + 11).random(c.X.shape) < 0.012
    col = col * (1.0 - speck * 4.0 * sp)[..., None]
    return np.clip(col, 0, 1)


def _brass(c, seed, y0=0.0, y1=None):
    """Antique brass colour field with verdigris blooms."""
    y1 = c.h if y1 is None else y1
    col = c.vgrad(GOLD_HI, GOLD_LO, y0, y1)
    pat = smoothstep(0.25, 0.65, value_noise(c.H, c.W, 10 * c.ss, seed=seed, octaves=3))
    col = col * (1 - 0.7 * pat)[..., None] + VERDIGRIS[None, None, :] * (0.7 * pat)[..., None]
    tarn = value_noise(c.H, c.W, 24 * c.ss, seed=seed + 3, octaves=2)
    return np.clip(col * (1.0 + 0.10 * tarn)[..., None], 0, 1)


def _worn_mask(c, seed, keep=0.78, cell=14):
    """1 where a gilded/brass line survives, 0 where it has worn away (gaps along the line)."""
    n = value_noise(c.H, c.W, cell * c.ss, seed=seed, octaves=2)
    return smoothstep(keep - 1.0, keep - 0.85, -n).astype(np.float32)


def _bevel(c, sd, body, depth=5.0, light=0.10, dark=0.30):
    """Carved-slab bevel: lit upper inner rim, shadowed lower inner rim."""
    rim = smoothstep(-depth, 0.0, sd) * body
    up = smoothstep(c.h * 0.6, 0.0, c.Y)
    c.paint(rim * up, hexc("#F4E6C8"), light)
    c.paint(rim * (1 - up), BLACK, dark)


def _entry(name, size, border, pivot=(0.5, 0.5), notes=""):
    return {"file": "sprites/" + name, "size": list(size),
            "border": list(border) if border else None, "pivot": list(pivot), "notes": notes}


# ======================================================================= 9-slice sprites
def panel(out, gold=True):
    S, R, I = 128, 14, 2.0
    c = Canvas(S, S)
    sd = _worn_sd(c, c.sd_rrect(I, I, S - I, S - I, R), seed=101 if gold else 111, amp=0.9)
    body = c.cov(sd)
    c.paint(body, _stone_fill(c, PANEL_TOP, PANEL_BOT, seed=102 if gold else 112, y0=I, y1=S - I), 0.94)
    _bevel(c, sd, body, depth=4.0, light=0.08, dark=0.35)
    c.paint(c.cov(c.band(sd, -1.0, 0.0)), hexc("#120E0A"), 0.55)
    if gold:
        line = c.cov(c.band(sd, -6.5, -4.8)) * _worn_mask(c, seed=103, keep=0.88)
        c.paint(line, _brass(c, seed=104, y0=4, y1=S - 4), 0.95)
    pm = _grain(c.downsample(), 0.06, seed=11)
    name = "ui_panel.png" if gold else "ui_panel_plain.png"
    finalize(pm, os.path.join(out, name))
    return _entry(name, (S, S), (24, 24, 24, 24), notes=(
        "Image Type Sliced. Weathered dark sandstone slab (chipped outline, mottling, water stains, carved bevel)"
        + (", worn antique-brass inlay line 5 px inside the edge, verdigris blooms, gaps where it wore away." if gold else ".")))


def card(out):
    S, R, I = 96, 10, 1.5
    c = Canvas(S, S)
    sd = _worn_sd(c, c.sd_rrect(I, I, S - I, S - I, R), seed=121, amp=0.7)
    body = c.cov(sd)
    c.paint(body, _stone_fill(c, hexc("#4A3F32"), hexc("#342B22"), seed=122, y0=I, y1=S - I, stains=0.18), 0.92)
    _bevel(c, sd, body, depth=3.0, light=0.10, dark=0.25)
    c.paint(c.cov(c.band(sd, -1.0, 0.0)), CARD_EDGE, 0.9)
    pm = _grain(c.downsample(), 0.05, seed=12)
    finalize(pm, os.path.join(out, "ui_card.png"))
    return _entry("ui_card.png", (S, S), (16, 16, 16, 16),
                  notes="Sliced. Lighter weathered stone tile with chipped edge and soft bevel.")


def slot(out, selected=False):
    S, P, R = 128, 6, 10
    c = Canvas(S, S)
    sd = _worn_sd(c, c.sd_rrect(P, P, S - P, S - P, R), seed=131, amp=0.6)
    inside = c.cov(sd)
    if selected:
        d = np.maximum(sd, 0)
        glow = np.exp(-(d / 2.6) ** 2) * (sd > -0.5)
        c.paint(glow.astype(np.float32), GOLD_BRIGHT, 0.5)
        c.erase(inside)
    c.paint(inside, _stone_fill(c, hexc("#17120D"), hexc("#2A2219"), seed=132, y0=P, y1=S - P, stains=0.15), 0.9)
    # recessed well: shadow under the top rim, faint lit lower edge
    sd_shift = c.sd_rrect(P, P + 3.0, S - P, S - P + 3.0, R)
    c.paint(inside * smoothstep(-8.0, 1.0, sd_shift), BLACK, 0.45)
    low = smoothstep(S * 0.55, S - P, c.Y)
    c.paint(c.cov(c.band(sd, -2.2, -1.0)) * low, hexc("#8C7A5E"), 0.35)
    if selected:
        inner = np.exp(-np.maximum(-sd, 0) / 5.0) * inside
        c.paint(inner.astype(np.float32), GOLD_BRIGHT, 0.14)
        c.paint(c.cov(c.band(sd, -2.2, 0.0)), _brass(c, seed=133, y0=P, y1=S - P), 1.0)
    else:
        c.paint(c.cov(c.band(sd, -1.0, 0.0)) * _worn_mask(c, seed=134, keep=0.85), hexc("#5E4D38"), 1.0)
    pm = _grain(c.downsample(), 0.05, seed=13)
    name = "ui_slot_selected.png" if selected else "ui_slot.png"
    finalize(pm, os.path.join(out, name))
    return _entry(name, (S, S), (24, 24, 24, 24), notes=(
        "Sliced. Body inset 6 px (padding holds the selected glow); both slots share geometry. Recessed stone well; "
        + ("selected: worn brass rim + warm glow." if selected else "worn bronze-brown rim.")))


def button(out, kind):
    W, H, R, I = 160, 64, 10, 1.5
    c = Canvas(W, H)
    sd = _worn_sd(c, c.sd_rrect(I, I, W - I, H - I, R), seed={'primary': 141, 'secondary': 142}.get(kind, 143), amp=0.7, cell=18)
    body = c.cov(sd)
    if kind == "primary":
        # a worn bronze plaque: tarnished gradient, verdigris in the corners, polished where hands rubbed it
        col = _brass(c, seed=144, y0=I, y1=H - I) * 0.55 + c.vgrad(PRIM_TOP, PRIM_BOT, I, H - I) * 0.45
        rub = np.exp(-(((c.X - W / 2) / (W * 0.32)) ** 2 + ((c.Y - H * 0.42) / (H * 0.35)) ** 2))
        col = col * (1 - 0.35 * rub)[..., None] + hexc("#D9B878")[None, None, :] * (0.35 * rub)[..., None]
        c.paint(body, col, 1.0)
        _bevel(c, sd, body, depth=3.5, light=0.22, dark=0.40)
        # fine scratches
        rng = np.random.default_rng(145)
        lay = Image.new("L", (c.W, c.H), 0)
        dr = ImageDraw.Draw(lay)
        for _ in range(26):
            x, y = rng.uniform(6, W - 6) * c.ss, rng.uniform(6, H - 6) * c.ss
            a = rng.normal(0.2, 0.5)
            L = rng.uniform(5, 20) * c.ss
            dr.line([(x, y), (x + np.cos(a) * L, y + np.sin(a) * L)], fill=int(rng.uniform(90, 200)), width=1)
        m = np.asarray(lay.filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32) / 255.0
        c.paint(m * body, hexc("#F2DDA6"), 0.25)
        c.paint(c.cov(c.band(sd, -1.0, 0.0)), hexc("#3E2C17"), 0.7)
        notes = "Sliced. Worn bronze plaque (tarnish, verdigris, rubbed centre, scratches), carved bevel. Dark text."
    elif kind == "secondary":
        c.paint(body, _stone_fill(c, hexc("#3A3127"), hexc("#28211A"), seed=146, y0=I, y1=H - I, stains=0.15), 0.96)
        _bevel(c, sd, body, depth=3.0, light=0.08, dark=0.3)
        c.paint(c.cov(c.band(sd, -2.0, 0.0)) * _worn_mask(c, seed=147, keep=0.82), _brass(c, seed=148, y0=I, y1=H - I), 1.0)
        notes = "Sliced. Dark weathered stone with a worn brass rim. Cream text."
    else:
        c.paint(body, hexc("#1A140E"), 0.35)
        c.paint(c.cov(c.band(sd, -1.8, 0.0)) * _worn_mask(c, seed=149, keep=0.8), _brass(c, seed=150, y0=I, y1=H - I), 1.0)
        notes = "Sliced. Faint dark wash with a worn brass outline. Brass or cream text."
    pm = _grain(c.downsample(), 0.05, seed=151)
    name = "ui_button_%s.png" % kind
    finalize(pm, os.path.join(out, name))
    return _entry(name, (W, H), (22, 22, 22, 22), notes=notes)


def tab(out, active=False):
    W, H, R, I = 160, 64, 8, 1.5
    c = Canvas(W, H)
    sd = _worn_sd(c, c.sd_rrect(I, I, W - I, H - I, R), seed=161 if active else 162, amp=0.6, cell=18)
    body = c.cov(sd)
    if active:
        c.paint(body, _stone_fill(c, hexc("#4A3E30"), hexc("#352C22"), seed=163, y0=I, y1=H - I), 0.97)
        _bevel(c, sd, body, depth=3.0, light=0.12, dark=0.25)
        c.paint(c.cov(c.band(sd, -2.0, 0.0)) * _worn_mask(c, seed=164, keep=0.85), _brass(c, seed=165, y0=I, y1=H - I), 1.0)
        notes = "Sliced. Active tab: lighter worn stone, brass rim."
    else:
        c.paint(body, _stone_fill(c, hexc("#2A231B"), hexc("#1F1A14"), seed=166, y0=I, y1=H - I), 0.8)
        c.paint(c.cov(c.band(sd, -1.0, 0.0)), CARD_EDGE, 0.9)
        notes = "Sliced. Idle tab: dark worn stone @80%, bronze-brown edge. Muted text."
    pm = _grain(c.downsample(), 0.05, seed=167)
    name = "ui_tab_active.png" if active else "ui_tab.png"
    finalize(pm, os.path.join(out, name))
    return _entry(name, (W, H), (20, 20, 20, 20), notes=notes)


def toast(out):
    W, H, I = 160, 72, 1.5
    R = (H - 2 * I) / 2
    c = Canvas(W, H)
    sd = _worn_sd(c, c.sd_rrect(I, I, W - I, H - I, R), seed=171, amp=0.7, cell=16)
    body = c.cov(sd)
    c.paint(body, _stone_fill(c, hexc("#352C22"), hexc("#221C15"), seed=172, y0=I, y1=H - I), 0.95)
    _bevel(c, sd, body, depth=3.0, light=0.08, dark=0.3)
    c.paint(c.cov(c.band(sd, -1.4, 0.0)) * _worn_mask(c, seed=173, keep=0.8), _brass(c, seed=174, y0=I, y1=H - I), 0.8)
    pm = _grain(c.downsample(), 0.05, seed=14)
    finalize(pm, os.path.join(out, "ui_toast.png"))
    return _entry("ui_toast.png", (W, H), (40, 36, 40, 36), notes=(
        "Sliced pill of worn stone with a broken brass edge (top+bottom borders = full height, keeps the round ends)."))


def objective(out):
    W, H, R, I = 192, 96, 10, 1.5
    c = Canvas(W, H)
    sd = _worn_sd(c, c.sd_rrect(I, I, W - I, H - I, R), seed=181, amp=0.8)
    body = c.cov(sd)
    c.paint(body, _stone_fill(c, hexc("#3A3127"), hexc("#231D16"), seed=182, y0=I, y1=H - I), 0.93)
    _bevel(c, sd, body, depth=3.5, light=0.08, dark=0.3)
    c.paint(c.cov(c.band(sd, -1.0, 0.0)), hexc("#120E0A"), 0.5)
    # brass accent bar on the left, pitted and greened
    bx0, bx1, by0, by1 = 7.0, 11.0, 13.0, H - 13.0
    bar = _worn_sd(c, c.sd_rrect(bx0, by0, bx1, by1, 1.5), seed=183, amp=0.35, fine=0.2, cell=6)
    c.paint(c.cov(bar), _brass(c, seed=184, y0=by0, y1=by1), 1.0)
    pm = _grain(c.downsample(), 0.05, seed=15)
    finalize(pm, os.path.join(out, "ui_objective.png"))
    return _entry("ui_objective.png", (W, H), (24, 20, 16, 20), notes=(
        "Sliced. Objective tablet of weathered stone, carved bevel, pitted brass bar at x=7..11."))


def paper(out):
    S, I, R = 256, 3.0, 6.0
    c = Canvas(S, S)
    # irregular edge: perturb the SDF with low-frequency noise sampled at SS resolution
    n1 = value_noise(c.H, c.W, 28 * c.ss, seed=21, octaves=3)
    n2 = value_noise(c.H, c.W, 6 * c.ss, seed=22, octaves=2)
    sd = c.sd_rrect(I, I, S - I, S - I, R) + 1.1 * n1 + 0.35 * n2
    body = c.cov(sd)
    # base colour with soft mottling + aged edges
    mott = value_noise(c.H, c.W, 40 * c.ss, seed=23, octaves=3)
    base = PAPER[None, None, :] * (1 + 0.025 * mott)[..., None]
    edge_t = 1 - smoothstep(0.0, 26.0, -sd)
    aged = hexc("#D6BF94")
    col = base * (1 - 0.75 * edge_t)[..., None] + aged[None, None, :] * (0.75 * edge_t)[..., None]
    c.paint(body, col, 1.0)
    c.paint(c.cov(c.band(sd, -1.4, 0.0)), hexc("#B99B6A"), 0.65)
    # fibres: drawn with PIL at SS resolution, blurred a touch, painted faintly
    rng = np.random.default_rng(24)
    for col_f, alpha, count in ((hexc("#A88E63"), 0.16, 90), (hexc("#FFF8E8"), 0.30, 70)):
        lay = Image.new("L", (c.W, c.H), 0)
        dr = ImageDraw.Draw(lay)
        for _ in range(count):
            x, y = rng.uniform(8, S - 8, 2) * c.ss
            ang = rng.normal(0, 0.45) + (np.pi if rng.random() < 0.5 else 0)
            L = rng.uniform(8, 34) * c.ss
            bend = rng.normal(0, 0.25)
            pts = []
            for t in np.linspace(0, 1, 12):
                a = ang + bend * (t - 0.5)
                pts.append((x + np.cos(a) * L * t, y + np.sin(a) * L * t))
            dr.line(pts, fill=int(rng.uniform(120, 255)), width=max(1, int(rng.uniform(1.6, 3.0))))
        lay = lay.filter(ImageFilter.GaussianBlur(1.2))
        m = np.asarray(lay).astype(np.float32) / 255.0
        c.paint(m * body * (1 - edge_t * 0.6), col_f, alpha)
    # foxing: small brown age spots, and a tea-coloured stain or two
    fox = smoothstep(0.55, 0.85, value_noise(c.H, c.W, 4 * c.ss, seed=26, octaves=2)) * body
    c.paint(fox, hexc("#9C7A4A"), 0.35)
    stain = smoothstep(0.3, 0.75, value_noise(c.H, c.W, 60 * c.ss, seed=27, octaves=3)) * body
    c.paint(stain, hexc("#C9A971"), 0.25)
    c.paint(c.cov(c.band(sd, -2.6, 0.0)), hexc("#7A5A33"), 0.45)
    pm = _grain(c.downsample(), 0.04, seed=25, cell=1.0)
    finalize(pm, os.path.join(out, "ui_paper.png"))
    return _entry("ui_paper.png", (S, S), (48, 48, 48, 48), notes=(
        "Sliced. Cream parchment #EBDDBE, slightly irregular edges, aged rim inside the 48 px borders, "
        "faint fibres + mottling. Dark text #102326 / #3B2A1A on it."))


def slider_track(out, fill=False):
    W, H, I = 64, 24, 1.0
    R = (H - 2 * I) / 2
    c = Canvas(W, H)
    sd = c.sd_rrect(I, I, W - I, H - I, R)
    body = c.cov(sd)
    if fill:
        c.paint(body, c.vgrad(hexc("#F4CD7C"), hexc("#D29D48"), I, H - I), 1.0)
        c.paint(c.cov(c.band(sd, -2.4, -1.2)) * np.clip((H * 0.5 - c.Y) / (H * 0.3), 0, 1),
                hexc("#FFF4D2"), 0.70)
        c.paint(c.cov(c.band(sd, -1.0, 0.0)) * np.clip((c.Y - H * 0.4) / (H * 0.4), 0, 1),
                hexc("#9C6E2C"), 0.55)
        name, notes = "ui_slider_fill.png", "Sliced pill. Gold fill #F4CD7C->#D29D48 with top highlight."
    else:
        c.paint(body, hexc("#120E0A"), 0.8)
        sh = body * smoothstep(-5.0, 0.5, c.sd_rrect(I, I + 2.5, W - I, H - I + 2.5, R))
        c.paint(sh, BLACK, 0.35)
        c.paint(c.cov(c.band(sd, -1.0, 0.0)), CARD_EDGE, 0.95)
        name, notes = "ui_slider_track.png", "Sliced pill. Dark inset track #031315 @78%, 1 px #2C5A5C rim."
    finalize(c.downsample(), os.path.join(out, name))
    return _entry(name, (W, H), (12, 12, 12, 12), notes=notes + (
        " Borders = half height (zero-height centre row) so it stays a pill at any length."))


def progress_pip(out):
    S = 32
    c = Canvas(S, S)
    sd = c.sd_circle(16, 16, 11)
    c.paint(c.cov(sd), WHITE, 1.0)
    c.paint(c.cov(c.band(sd, -1.25, 0.0)), hexc("#C9C9C9"), 1.0)
    finalize(c.downsample(), os.path.join(out, "ui_progress_pip.png"))
    return _entry("ui_progress_pip.png", (S, S), (16, 16, 16, 16), notes=(
        "White pip (r=11) with slightly darker rim; tint in Unity: gold #E3B866 = done, "
        "#9DB3AD @40% = pending. Borders 16 so it can also stretch into a pill segment."))


# ======================================================================= simple sprites
def button_round(out):
    S, C = 160, 80.0
    c = Canvas(S, S)
    d = np.hypot(c.X - C, c.Y - C)
    shadow = (1 - smoothstep(72.0, 80.0, d)) * (d > 70)
    c.paint(shadow.astype(np.float32), BLACK, 0.3)
    sd = _worn_sd(c, d - 73.0, seed=191, amp=0.8, cell=20)
    body = c.cov(sd)
    c.paint(body, _stone_fill(c, hexc("#3D342A"), hexc("#221C15"), seed=192, y0=7, y1=S - 7), 0.94)
    _bevel(c, sd, body, depth=5.0, light=0.07, dark=0.3)
    ring = c.cov(c.band(sd, -4.0, -0.5)) * _worn_mask(c, seed=193, keep=0.86, cell=18)
    c.paint(ring, _brass(c, seed=194, y0=7, y1=S - 7), 1.0)
    pm = _grain(c.downsample(), 0.05, seed=195)
    finalize(pm, os.path.join(out, "ui_button_round.png"))
    return _entry("ui_button_round.png", (S, S), None, notes=(
        "Simple. Round worn-stone button with a pitted brass ring and soft shadow. White icon on top, tinted cream."))


def joystick_base(out):
    S, C = 320, 160.0
    c = Canvas(S, S)
    d = np.hypot(c.X - C, c.Y - C)
    sd = d - 156.0
    a = 0.30 + 0.14 * smoothstep(60, 156, d)
    c.paint(c.cov(sd) * a / 0.44, hexc("#0A1E22"), 0.44)
    c.paint(c.cov(c.band(sd, -6.0, -3.0)) * 1.0, hexc("#0A1E22"), 0.25)
    c.paint(c.cov(c.band(d - 152.0, -1.75, 1.75)), CREAM, 0.60)
    c.paint(c.cov(c.band(d - 99.0, -0.75, 0.75)), CREAM, 0.16)
    chev = np.zeros(c.X.shape, np.float32)
    for ang in (-90, 0, 90, 180):
        a_ = np.radians(ang)
        ux, uy = np.cos(a_), np.sin(a_)           # outward
        px, py = -uy, ux                           # perpendicular
        cx, cy = C + ux * 128, C + uy * 128
        pts = [(cx - ux * 4 + px * 9, cy - uy * 4 + py * 9), (cx + ux * 5, cy + uy * 5),
               (cx - ux * 4 - px * 9, cy - uy * 4 - py * 9)]
        chev = np.maximum(chev, c.cov(c.dist_path(pts, maxd=8) - 1.9))
    c.paint(chev, CREAM, 0.72)
    finalize(c.downsample(), os.path.join(out, "ui_joystick_base.png"))
    return _entry("ui_joystick_base.png", (S, S), None, notes=(
        "Simple. Translucent dark disc (~30-44% alpha), soft cream ring at r=152, faint inner travel ring "
        "r=99 (knob travel radius), 4 cream chevrons at r=128."))


def joystick_knob(out):
    S, C = 140, 70.0
    c = Canvas(S, S)
    d = np.hypot(c.X - C, c.Y - C)
    sh = (1 - smoothstep(60.0, 69.0, np.hypot(c.X - C, c.Y - C - 2.0)))
    c.paint(sh.astype(np.float32), BLACK, 0.22)
    sd = d - 62.0
    c.erase(c.cov(sd))
    fill = c.radial(hexc("#E8EFEC"), hexc("#AFBDB9"), C - 8, C - 14, 80)
    a = 0.62 - 0.12 * smoothstep(0, 62, d)
    c.paint(c.cov(sd) * a / 0.62, fill, 0.62)
    hl = (1 - smoothstep(0, 40, np.hypot((c.X - C) * 0.9, (c.Y - C + 26) * 1.6)))
    c.paint(hl.astype(np.float32) * c.cov(sd), WHITE, 0.18)
    c.paint(c.cov(c.band(sd, -2.5, 0.0)), WHITE, 0.80)
    finalize(c.downsample(), os.path.join(out, "ui_joystick_knob.png"))
    return _entry("ui_joystick_knob.png", (S, S), None, notes=(
        "Simple. Light translucent knob (r=62, ~50-62% alpha) with white 2.5 px rim and soft shadow."))


def slider_handle(out):
    S, C = 64, 32.0
    c = Canvas(S, S)
    shd = np.hypot(c.X - C, c.Y - C - 2.0) - 22.0
    c.paint(c.cov(shd, soft=6.0), BLACK, 0.40)
    sd = np.hypot(c.X - C, c.Y - C) - 22.0
    c.erase(c.cov(sd))
    c.paint(c.cov(sd), c.vgrad(hexc("#FFF6E2"), hexc("#E6D1A8"), C - 22, C + 22), 1.0)
    c.paint(c.cov(c.band(sd, -2.5, 0.0)), c.vgrad(hexc("#D9B46C"), hexc("#B58B47"), C - 22, C + 22), 1.0)
    finalize(c.downsample(), os.path.join(out, "ui_slider_handle.png"))
    return _entry("ui_slider_handle.png", (S, S), None, notes=(
        "Simple. Cream disc r=22 (#FFF6E2->#E6D1A8) with 2.5 px gold rim, soft drop shadow."))


def divider(out):
    W, H, CY = 512, 32, 16.0
    c = Canvas(W, H)
    dx = np.abs(c.X - W / 2)
    fade = smoothstep(6, 150, c.X) * smoothstep(W - 6, W - 150, c.X)
    line = c.cov(np.abs(c.Y - CY) - 0.9) * fade * (dx > 24)
    c.paint(line.astype(np.float32), GOLD, 1.0)
    diamond = (dx + np.abs(c.Y - CY) - 6.5) / np.sqrt(2)
    c.paint(c.cov(diamond), c.vgrad(GOLD_BRIGHT, GOLD_LO, CY - 7, CY + 7), 1.0)
    for sx in (-15.5, 15.5):
        c.paint(c.cov(c.sd_circle(W / 2 + sx, CY, 1.9)), GOLD, 1.0)
    finalize(c.downsample(), os.path.join(out, "ui_divider.png"))
    return _entry("ui_divider.png", (W, H), None, notes=(
        "Simple (Preserve Aspect or fixed height 32). 1.8 px gold line fading at both ends, small "
        "diamond + two dots in the middle."))


def aster_mask(c, cx, cy, r_in, r_out, half_w, ring_r=None, ring_w=0.0, center_r=0.0, rot=-90.0):
    """8-petal star flower (contract ASTER emblem). Returns coverage."""
    m = np.zeros(c.X.shape, np.float32)
    for k in range(8):
        a = rot + k * 45.0
        t = np.linspace(0, 1, 40)
        w = half_w * np.sin(np.pi * t ** 0.75) ** 0.9
        axis = np.stack([r_in + (r_out - r_in) * t, np.zeros_like(t)], 1)
        left = axis + np.stack([np.zeros_like(t), w], 1)
        right = axis - np.stack([np.zeros_like(t), w], 1)
        poly = np.vstack([left, right[::-1]])
        ar = np.radians(a)
        rot_m = np.array([[np.cos(ar), -np.sin(ar)], [np.sin(ar), np.cos(ar)]])
        poly = poly @ rot_m.T + (cx, cy)
        m = np.maximum(m, c.cov(c.sd_poly(poly, maxd=6)))
    if center_r > 0:
        m = np.maximum(m, c.cov(c.sd_circle(cx, cy, center_r)))
    if ring_r:
        m = np.maximum(m, c.cov(np.abs(np.hypot(c.X - cx, c.Y - cy) - ring_r) - ring_w / 2))
    return m


def ornament_top(out):
    W, H = 256, 96
    CX, CY, RM, LY = 128.0, 46.0, 36.0, 62.0
    c = Canvas(W, H)
    d = np.hypot(c.X - CX, c.Y - CY)
    sd = d - RM
    gold = c.vgrad(GOLD_BRIGHT, GOLD_LO, 8, 86)
    # flourish lines at panel-border height
    fade = smoothstep(8, 70, c.X) * smoothstep(W - 8, W - 70, c.X)
    c.paint((c.cov(np.abs(c.Y - LY) - 1.0) * fade * (sd > 0)).astype(np.float32), GOLD, 1.0)
    # small scroll curls next to the medallion
    curl = np.zeros(c.X.shape, np.float32)
    for side in (-1, 1):
        x0 = CX + side * 33.0
        p = bezier((x0, LY - 1), (x0 + side * 8, LY - 1), (x0 + side * 14, LY - 9),
                   (x0 + side * 22, LY - 9), n=40)
        sp = []
        cxs, cys = x0 + side * 22, LY - 4.5
        for t in np.linspace(0, 1.15, 60):
            ang = -90 + (t * 300 if side > 0 else -t * 300)
            r = 4.5 * (1 - 0.55 * t)
            sp.append((cxs + r * np.cos(np.radians(ang)), cys + r * np.sin(np.radians(ang))))
        path = np.vstack([p, np.array(sp)])
        curl = np.maximum(curl, c.cov(c.dist_path(path, maxd=6) - 0.85))
        # tiny diamond accent on the line
        xd = CX + side * 70
        curl = np.maximum(curl, c.cov((np.abs(c.X - xd) + np.abs(c.Y - LY) - 3.6) / np.sqrt(2)))
    c.paint(curl * (sd > 0), GOLD, 1.0)
    # medallion
    shadow = (1 - smoothstep(RM, RM + 5, d)) * (sd > 0)
    c.paint(shadow.astype(np.float32), BLACK, 0.25)
    c.paint(c.cov(sd), c.vgrad(hexc("#3A3127"), hexc("#221C15"), CY - RM, CY + RM), 0.97)
    c.paint(c.cov(c.band(sd, -2.6, 0.0)), gold, 1.0)
    em = aster_mask(c, CX, CY, 5.5, 24.0, 4.4, ring_r=29.0, ring_w=1.4, center_r=3.0)
    c.paint(em, gold, 1.0)
    finalize(c.downsample(), os.path.join(out, "ui_ornament_top.png"))
    return _entry("ui_ornament_top.png", (W, H), None, pivot=(0.5, round((H - LY) / H, 4)), notes=(
        "Simple. Crest for the top edge of the results card: dark medallion (r=36) with gold ring and the "
        "ASTER emblem (8 petals in a ring), gold flourish line at y=62 px from top with scroll curls. "
        "Pivot sits on that line: anchor the pivot on the panel's gold border line (top-centre)."))


def crosshair(out):
    # four rounded bars around an open centre: white fill, black outline, soft drop shadow (reads on sky and on stone).
    # The game tints it gold and spreads it a little when the crosshair is on something usable.
    S, C = 96, 48.0
    GAP, LEN, HW, OUT = 9.0, 24.0, 4.2, 2.6       # inner radius, bar length, half width, outline
    c = Canvas(S, S)
    segs = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a = (C + dx * (GAP + HW), C + dy * (GAP + HW))
        b = (C + dx * (GAP + LEN - HW), C + dy * (GAP + LEN - HW))
        segs.append(resample(np.array([a, b]), 0.25 / c.ss))
    pts = np.vstack(segs)
    d = c.dist_pts(pts, maxd=16)
    # shadow: the same shape, shifted down-right and blurred
    sh = c.dist_pts(pts + np.array([1.6, 2.0]), maxd=16)
    c.paint(c.cov(sh - (HW + OUT), soft=3.5), BLACK, 0.42)
    c.paint(c.cov(d - (HW + OUT)), BLACK, 1.0)
    c.paint(c.cov(d - HW), WHITE, 1.0)
    finalize(c.downsample(), os.path.join(out, "ui_crosshair.png"))
    return _entry("ui_crosshair.png", (S, S), None, notes=(
        "Four rounded white bars (9 px gap, 24 px long, 8.4 px wide) with a 2.6 px black outline and a soft "
        "drop shadow. Shown at 44 px, 52 px and gold-tinted when it points at something usable."))


def scan_frame(out):
    S, M, ARM, R, SW = 512, 22.0, 112.0, 26.0, 10.0
    c = Canvas(S, S)
    path = np.vstack([[(M, M + ARM)], arc_pts(M + R, M + R, R, 180, 270, 40), [(M + ARM, M)]])
    allp = []
    for fx in (False, True):
        for fy in (False, True):
            p = path.copy()
            if fx:
                p[:, 0] = S - p[:, 0]
            if fy:
                p[:, 1] = S - p[:, 1]
            allp.append(resample(p, 0.25 / c.ss))
    d = c.dist_pts(np.vstack(allp), maxd=20)
    c.paint(c.cov(d - SW / 2 - 1.0, soft=5.0), BLACK, 0.22)
    c.paint(c.cov(d - SW / 2), WHITE, 1.0)
    finalize(c.downsample(), os.path.join(out, "ui_scan_frame.png"))
    return _entry("ui_scan_frame.png", (S, S), (150, 150, 150, 150), notes=(
        "Sliced (centre empty, uncheck Fill Center). Four white AR corner brackets, 10 px stroke, rounded "
        "caps and corners, faint soft shadow for bright backgrounds. Slicing keeps the brackets crisp at "
        "any aspect ratio."))


def vignette(out):
    S = 512
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    r = np.hypot((xs + 0.5 - S / 2) / (S / 2), (ys + 0.5 - S / 2) / (S / 2))
    a = 0.88 * smoothstep(0.35, 1.38, r) ** 1.35
    rng = np.random.default_rng(31)
    a = np.clip(a + rng.uniform(-0.5, 0.5, a.shape) / 255.0 * (a > 0.003), 0, 1)
    col = hexc("#140F0A")
    pm = np.dstack([np.ones((S, S, 3), np.float32) * col * a[..., None], a]).astype(np.float32)
    finalize(pm, os.path.join(out, "ui_vignette.png"))
    return _entry("ui_vignette.png", (S, S), None, notes=(
        "Simple, stretch to full screen. Radial transparent centre -> dark teal #081D21 (max ~88% in the "
        "corners), dithered against banding. Behind menus/pause."))


def check_badge(out):
    S, C = 64, 32.0
    c = Canvas(S, S)
    d = np.hypot(c.X - C, c.Y - C)
    c.paint(c.cov(np.hypot(c.X - C, c.Y - C - 1.2) - 28.0, soft=3.0), BLACK, 0.25)
    sd = d - 28.0
    c.erase(c.cov(sd))
    c.paint(c.cov(sd), c.vgrad(hexc("#4CB97A"), hexc("#35955C"), 4, 60), 1.0)
    c.paint(c.cov(c.band(sd, -1.8, 0.0)), hexc("#93DDB3"), 0.95)
    chk = c.dist_path([(20.0, 33.0), (28.5, 41.5), (44.5, 24.5)], maxd=8)
    c.paint(c.cov(chk - 3.0), WHITE, 1.0)
    finalize(c.downsample(), os.path.join(out, "ui_check_badge.png"))
    return _entry("ui_check_badge.png", (S, S), None, notes=(
        "Simple. Green #3FA66B disc (r=28) with light mint rim and white check, soft shadow. Toasts "
        "('Cổng đã mở!'), 'Đã lưu'."))


def glow(out):
    S, C = 128, 64.0
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    r = np.hypot(xs + 0.5 - C, ys + 0.5 - C) / C
    a = 0.85 * np.exp(-3.4 * r ** 2) * (1 - smoothstep(0.80, 1.0, r))
    rng = np.random.default_rng(41)
    a = np.clip(a + rng.uniform(-0.5, 0.5, a.shape) / 255.0 * (a > 0.003), 0, 1)
    col = hexc("#F2C873")
    pm = np.dstack([np.ones((S, S, 3), np.float32) * col * a[..., None], a]).astype(np.float32)
    finalize(pm, os.path.join(out, "ui_glow.png"))
    return _entry("ui_glow.png", (S, S), None, notes=(
        "Simple. Soft radial gold #F2C873 glow (85% centre -> 0 at the edge). Behind selected items, "
        "pickups, the results crest; works with normal or additive UI material."))


def build(out_root):
    out = os.path.join(out_root, "sprites")
    os.makedirs(out, exist_ok=True)
    entries = [
        panel(out, True), panel(out, False), card(out), slot(out, False), slot(out, True),
        button(out, "primary"), button(out, "secondary"), button(out, "ghost"),
        tab(out, False), tab(out, True), toast(out), objective(out), paper(out),
        slider_track(out, False), slider_track(out, True), progress_pip(out),
        button_round(out), joystick_base(out), joystick_knob(out), slider_handle(out), divider(out),
        ornament_top(out), crosshair(out), scan_frame(out), vignette(out), check_badge(out), glow(out),
    ]
    return entries


if __name__ == "__main__":
    import json
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ui_out")
    print(json.dumps(build(root), indent=1, ensure_ascii=False))
