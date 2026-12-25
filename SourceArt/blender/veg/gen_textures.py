"""Generate the painterly vegetation textures for Ruins of Aster.

Run:  python3 /home/claude/work/blender/veg/gen_textures.py
Writes into /home/claude/work/tex/:
  T_Foliage_A.png (2048, RGBA cutout atlas) + T_Foliage_N.png (OpenGL normal)
  T_Grass_A.png   (2048, RGBA cutout atlas)
  T_Ivy_A.png     (1024, RGBA cutout atlas)
  T_Lily_A.png    (1024, RGBA cutout atlas)
  T_Bark_A.png / T_Bark_N.png (1024, seamless tiling)
  VEG_ATLAS.json  (region rects, pixel + UV)
Deterministic (fixed seeds).
"""
import os
import sys
import json
import math
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import veg_paint as P            # noqa: E402
from veg_paint import hexc, mix   # noqa: E402
import veg_atlas as A             # noqa: E402

OUT = A.TEX_DIR

# ---------------------------------------------------------------- palette
F_LIT = hexc('#8DBB4A')
F_MID = hexc('#4F8A2E')
F_DARK = hexc('#2C5420')
F_HI = hexc('#B4D266')      # yellow-green highlight
F_DEEP = hexc('#1F3F1E')
F_YEL = hexc('#9CC24C')
TWIG = hexc('#5A3E28')
LIGHT = (-0.35, -1.0)       # light from top (slightly left) in image space


def green(rng, f, warm=0.0):
    """f in 0..1: dark -> mid -> lit -> highlight."""
    if f < 0.45:
        c = mix(F_DARK, F_MID, f / 0.45)
    elif f < 0.85:
        c = mix(F_MID, F_LIT, (f - 0.45) / 0.4)
    else:
        c = mix(F_LIT, F_HI, (f - 0.85) / 0.15)
    c = c + warm * np.array([0.05, 0.03, -0.03], np.float32)
    return P.jitter(c, rng, 0.05, 0.03)


def rect_of(tex, reg):
    return A.ATLAS[tex]["regions"][reg]


# ---------------------------------------------------------------- foliage
def paint_cluster(w, h, seed, n_leaves=95, Lr=(120, 190), warm=0.0, shape_p=0.8,
                  twigs=6, margin=14, light_bias=0.0, cy_off=0.0):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    cx, cy = w * 0.5, h * 0.5 + cy_off * h
    Rc = min(w, h) * 0.5 - margin
    # twigs (visible through gaps)
    for k in range(twigs):
        th = rng.uniform(0, 2 * math.pi)
        r1 = Rc * rng.uniform(0.45, 0.75)
        mid = (cx + math.cos(th + 0.3) * r1 * 0.5, cy + math.sin(th + 0.3) * r1 * 0.5)
        end = (cx + math.cos(th) * r1, cy + math.sin(th) * r1)
        cv.line([(cx, cy + Rc * 0.15), mid, end], 9, 3, TWIG * 0.85, TWIG)
    leaves = []
    for i in range(n_leaves):
        L = rng.uniform(*Lr)
        rmax = max(Rc - L, 1.0)
        front = i >= int(n_leaves * 0.78)      # last ~22 %: leaves on top of the dome centre
        if front:
            r = rmax * 0.55 * rng.uniform(0.0, 1.0) ** 0.7
        else:
            r = rmax * rng.uniform(0.0, 1.0) ** 0.45
        th = rng.uniform(0, 2 * math.pi)
        x, y = cx + r * math.cos(th), cy + r * math.sin(th)
        rel = r / max(rmax, 1.0)
        ang = th + rng.normal(0, 0.6) if rel > 0.2 else rng.uniform(0, 2 * math.pi)
        # depth: rim leaves are behind, centre in front
        depth = (rel if not front else rel * 0.4) + rng.normal(0, 0.15)
        leaves.append((depth, x, y, ang, L, rel))
    leaves.sort(key=lambda t: -t[0])
    for depth, x, y, ang, L, rel in leaves:
        up = (cy - y) / Rc                     # +1 top, -1 bottom
        f = 0.44 + 0.42 * (1 - min(max(depth, 0), 1.2)) + 0.18 * up + light_bias
        f += rng.normal(0, 0.09)
        f = float(np.clip(f, 0.02, 1.0))
        c = green(rng, f, warm)
        tip = np.clip(c * 1.10 + np.array([0.05, 0.05, -0.01]), 0, 1)
        W = L * rng.uniform(0.42, 0.52)
        cv.shape((x, y), ang, L, W, P.hw_leaf(shape_p, 0.9), c, tip_col=tip,
                 bend=rng.uniform(-0.12, 0.12), light=LIGHT, side_amt=0.11,
                 edge_dark=0.16, edge_px=2.2, rib=0.12, rib_px=1.3, dome=0.6,
                 veins=3, vein_amt=0.05, rng=rng)
    return cv


def paint_sprig(w, h, seed, n=26, warm=0.0):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    # twig curve from bottom centre to the top
    pts = []
    sway = rng.uniform(-0.12, 0.12) * w
    for i in range(9):
        t = i / 8.0
        x = w * 0.5 + sway * math.sin(t * math.pi * 0.9) + rng.normal(0, 4)
        y = h - 8 - t * (h - 90)
        pts.append((x, y))
    cv.line(pts, 11, 3, TWIG * 0.9, TWIG * 1.15)
    pts = np.array(pts)
    leaves = []
    for i in range(n):
        t = 0.18 + 0.82 * (i / (n - 1)) ** 0.85
        seg = t * 8
        k = min(int(seg), 7)
        fr = seg - k
        p = pts[k] * (1 - fr) + pts[k + 1] * fr
        side = 1 if i % 2 == 0 else -1
        L = rng.uniform(120, 175) * (1.0 - 0.25 * t)
        ang = -math.pi / 2 + side * rng.uniform(0.75, 1.35) * (1.2 - 0.55 * t)
        # keep inside cell
        tipx = p[0] + math.cos(ang) * L
        if tipx < 10 or tipx > w - 10:
            L *= 0.7
        depth = rng.uniform(0, 1)
        leaves.append((depth, p[0], p[1], ang, L, t))
    # crown leaves at the top
    top = pts[-1]
    for j in range(5):
        ang = -math.pi / 2 + rng.uniform(-0.6, 0.6)
        leaves.append((rng.uniform(0, 1), top[0], top[1] + 20, ang, rng.uniform(70, 110), 1.0))
    leaves.sort(key=lambda t: -t[0])
    for depth, x, y, ang, L, t in leaves:
        f = 0.38 + 0.4 * (1 - depth) + 0.15 * t + rng.normal(0, 0.08)
        c = green(rng, float(np.clip(f, 0, 1)), warm)
        tip = np.clip(c * 1.1 + np.array([0.05, 0.05, -0.01]), 0, 1)
        cv.shape((x, y), ang, L, L * rng.uniform(0.42, 0.5), P.hw_leaf(0.8, 0.9), c, tip_col=tip,
                 bend=rng.uniform(-0.15, 0.15), light=LIGHT, side_amt=0.11, edge_dark=0.16,
                 edge_px=2.2, rib=0.12, rib_px=1.3, veins=3, vein_amt=0.05)
    return cv


def paint_blobfill(w, h, seed):
    """Opaque dense leaf mass (for the canopy volumes)."""
    rng = np.random.default_rng(seed)
    bg = hexc('#2B521F')
    cv = P.Canvas(w, h, bg=bg)
    # low-frequency value variation so the mass is not uniform
    lf = P.fft_noise(h, w, beta=3.2, seed=seed + 7)
    passes = [(1000, 0.18, (40, 60)), (900, 0.42, (42, 64)), (650, 0.64, (44, 66)), (300, 0.84, (46, 68))]
    for cnt, fbase, Lr in passes:
        for i in range(cnt):
            x, y = rng.uniform(-20, w + 20), rng.uniform(-20, h + 20)
            L = rng.uniform(*Lr)
            ang = rng.uniform(0, 2 * math.pi)
            xi, yi = int(np.clip(x, 0, w - 1)), int(np.clip(y, 0, h - 1))
            f = fbase + 0.18 * float(lf[yi, xi]) + rng.normal(0, 0.06)
            c = green(rng, float(np.clip(f, 0, 0.97)))
            tip = np.clip(c * 1.08 + np.array([0.04, 0.04, -0.01]), 0, 1)
            cv.shape((x, y), ang, L, L * rng.uniform(0.42, 0.52), P.hw_leaf(0.8, 0.9), c, tip_col=tip,
                     bend=rng.uniform(-0.12, 0.12), light=LIGHT, side_amt=0.10, edge_dark=0.18,
                     edge_px=1.6, rib=0.10, rib_px=0.8, dome=0.6)
    return cv


def paint_leaf_single(w, h, seed, col=None, tip=None, veins=7, W=0.46):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    col = F_MID * 1.12 if col is None else col
    tip = F_LIT if tip is None else tip
    L = h - 40
    cv.line([(w * 0.5, h - 4), (w * 0.5, h - 30)], 10, 8, TWIG, TWIG)
    cv.shape((w * 0.5, h - 22), -math.pi / 2, L, L * W, P.hw_leaf(0.75, 0.85), col, tip_col=tip,
             tip_pow=1.4, bend=0.04, light=LIGHT, side_amt=0.10, edge_dark=0.18, edge_px=3,
             rib=0.22, rib_px=3.0, dome=0.5, veins=veins, vein_amt=0.12, base_dark=0.1)
    return cv


def gen_foliage():
    tex = "T_Foliage_A"
    at = P.Atlas(A.ATLAS[tex]["size"])
    R = lambda r: rect_of(tex, r)  # noqa: E731
    at.put(R("clusterA"), paint_cluster(1024, 1024, 11, n_leaves=105, Lr=(125, 195)))
    at.put(R("clusterB"), paint_cluster(1024, 1024, 23, n_leaves=95, Lr=(120, 190), warm=0.6, light_bias=0.06))
    at.put(R("blobFill"), paint_blobfill(1024, 1024, 31))
    at.put(R("sprig"), paint_sprig(512, 1024, 41))
    at.put(R("clusterSmall"), paint_cluster(512, 512, 53, n_leaves=60, Lr=(70, 110), warm=0.3, twigs=4, margin=10))
    at.put(R("leafSingle"), paint_leaf_single(512, 512, 61))
    at.save(os.path.join(OUT, "T_Foliage_A.png"), os.path.join(OUT, "T_Foliage_N.png"))


# ---------------------------------------------------------------- grass atlas
G_BASE = hexc('#3D6A26')
G_TIP = hexc('#A9C85A')
G_MID = hexc('#6E9E3A')


def paint_tuft(w, h, seed, n=40, hmin=0.45, hmax=0.95, spread=0.6, wmin=22, wmax=38, yellow=0.0):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    blades = []
    for i in range(n):
        bx = w * 0.5 + rng.normal(0, w * 0.09)
        ang = -math.pi / 2 + rng.normal(0, spread * 0.55)
        ang = float(np.clip(ang, -math.pi / 2 - 1.2, -math.pi / 2 + 1.2))
        L = h * rng.uniform(hmin, hmax) * (1.0 - 0.35 * abs(ang + math.pi / 2))
        # keep inside
        tx = bx + math.cos(ang) * L
        if tx < 8 or tx > w - 8:
            L *= 0.65
        Wb = rng.uniform(wmin, wmax)
        blades.append((rng.uniform(0, 1), bx, ang, L, Wb))
    blades.sort(key=lambda t: t[0])
    for depth, bx, ang, L, Wb in blades:
        f = rng.uniform(0.0, 1.0)
        base = P.jitter(mix(G_BASE * 0.8, G_BASE, depth), rng, 0.06, 0.03)
        tip = P.jitter(mix(G_MID, G_TIP, 0.4 + 0.6 * depth), rng, 0.06, 0.03)
        tip = tip + yellow * np.array([0.08, 0.05, -0.03])
        bend = rng.uniform(0.04, 0.22) * (1 if ang > -math.pi / 2 else -1)
        cv.shape((bx, h - 2), ang, L, Wb, P.hw_blade(0.9), base, tip_col=np.clip(tip, 0, 1), tip_pow=0.9,
                 bend=bend, light=LIGHT, side_amt=0.12, edge_dark=0.10, edge_px=1.5, rib=0.10,
                 rib_px=1.0, rib_end=0.9, base_dark=0.25, dome=0.5)
    return cv


def paint_frond(w, h, seed, pairs=17, col=None, tip=None):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    col = hexc('#4E8C2F') if col is None else col
    tip = hexc('#93C352') if tip is None else tip
    # rachis
    pts = []
    sway = rng.uniform(-0.1, 0.1) * w
    for i in range(11):
        t = i / 10
        pts.append((w * 0.5 + sway * math.sin(t * 2.6), h - 6 - t * (h - 30)))
    pts = np.array(pts)
    pin = []
    for i in range(pairs):
        t = 0.10 + 0.88 * i / (pairs - 1)
        seg = t * 10
        k = min(int(seg), 9)
        fr = seg - k
        p = pts[k] * (1 - fr) + pts[k + 1] * fr
        env = math.sin(math.pi * min(1.0, (t - 0.05) / 0.98) ** 0.65)
        L = (w * 0.5 - 12) * env * rng.uniform(0.92, 1.05) / math.sin(1.05)
        for side in (-1, 1):
            ang = -math.pi / 2 + side * rng.uniform(0.95, 1.12)
            Lc = min(L, (w * 0.5 - 10) / max(abs(math.cos(ang)), 0.3))
            pin.append((t, side, p, ang, Lc))
    for t, side, p, ang, L in pin:
        c = P.jitter(mix(col, tip, t ** 1.3), rng, 0.05, 0.02)
        cv.shape((p[0], p[1]), ang, max(L, 8), max(L, 8) * 0.30, P.hw_leaf(0.6, 0.8), c * 0.92,
                 tip_col=np.clip(c * 1.15, 0, 1), tip_pow=1.5, bend=-side * 0.10, light=LIGHT,
                 side_amt=0.10, edge_dark=0.14, edge_px=1.5, rib=0.14, rib_px=1.0, dome=0.5,
                 lobes=6, lobe_amt=0.32, base_dark=0.15)
    cv.line(pts, 9, 2.5, hexc('#5E7F32'), hexc('#7FA845'))
    return cv


def paint_reeds(w, h, seed):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    for i in range(7):
        bx = w * 0.5 + rng.normal(0, w * 0.08)
        ang = -math.pi / 2 + rng.normal(0, 0.10)
        L = h * rng.uniform(0.6, 0.97)
        base = P.jitter(hexc('#4C7A2E'), rng)
        tip = P.jitter(hexc('#A7BF5E'), rng)
        cv.shape((bx, h - 2), ang, L, rng.uniform(16, 24), P.hw_blade(0.7), base, tip_col=tip,
                 tip_pow=1.0, bend=rng.uniform(-0.08, 0.08), light=LIGHT, side_amt=0.12,
                 edge_dark=0.12, rib=0.12, rib_end=0.95, base_dark=0.2)
    # cattails
    for j in range(2):
        sx = w * (0.38 + 0.24 * j)
        top = h * (0.10 + 0.08 * j)
        cv.line([(sx, h - 2), (sx + rng.normal(0, 5), h * 0.55), (sx + rng.normal(0, 6), top)], 6, 4,
                hexc('#5B7A35'), hexc('#7C8F45'))
        cy0 = top + 40
        cv.shape((sx, cy0 + 150), -math.pi / 2, 150, 30, P.hw_round(), hexc('#6B4426'),
                 tip_col=hexc('#7E5432'), light=LIGHT, side_amt=0.18, edge_dark=0.15, rib=0,
                 base_dark=0.05, dome=0.7)
    return cv


def paint_broadleaf(w, h, seed, col, tip, W=0.47, p=0.75):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    stem_top = h - 150
    cv.line([(w * 0.5, h - 2), (w * 0.5 + 3, stem_top)], 16, 12, hexc('#4E7E2E'), hexc('#5F9437'))
    L = stem_top - 16
    cv.shape((w * 0.5 + 3, stem_top + 20), -math.pi / 2, L + 20, min(L * W, w - 24), P.hw_leaf(p, 0.85),
             col, tip_col=tip, tip_pow=1.3, bend=rng.uniform(-0.04, 0.04), light=LIGHT, side_amt=0.12,
             edge_dark=0.18, edge_px=3.5, rib=0.25, rib_px=4.0, rib_end=0.92, dome=0.45, veins=8,
             vein_amt=0.14, base_dark=0.15)
    return cv


def paint_daisy_side(cv, rng, x, y, r, petal, centre, tilt=0.45):
    n = 13
    for i in range(n):
        th = 2 * math.pi * i / n + rng.uniform(-0.1, 0.1)
        dx, dy = math.cos(th), math.sin(th) * tilt
        ang = math.atan2(dy, dx)
        L = r * math.hypot(dx, dy) + 2
        if L < 3:
            continue
        cv.shape((x, y), ang, L, r * 0.42, P.hw_petal(), P.jitter(petal, rng, 0.04, 0.01),
                 light=LIGHT, side_amt=0.06, edge_dark=0.10, rib=0.05, base_dark=0.12, dome=0.4)
    cv.blob(x, y - r * 0.08, r * 0.36, centre, shade_top=0.2)


def paint_flowers_side(w, h, seed, petal, centre, kind='daisy'):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    heads = []
    for i in range(5):
        bx = w * 0.5 + rng.normal(0, w * 0.06)
        hx = w * (0.18 + 0.64 * i / 4) + rng.normal(0, 12)
        hy = h * rng.uniform(0.12, 0.45)
        mid = ((bx + hx) * 0.5 + rng.normal(0, 10), (h + hy) * 0.5)
        cv.line([(bx, h - 2), mid, (hx, hy)], 7, 5, hexc('#4C7A2E'), hexc('#6E9E3A'))
        # small leaves on stem
        for k in range(2):
            t = rng.uniform(0.45, 0.8)
            lx = bx + (mid[0] - bx) * t * 2 if t < 0.5 else mid[0] + (hx - mid[0]) * (t - 0.5) * 2
            ly = h - (h - hy) * t
            side = rng.choice([-1, 1])
            cv.shape((lx, ly), -math.pi / 2 + side * rng.uniform(0.6, 1.1), rng.uniform(40, 60), 20,
                     P.hw_leaf(0.7, 0.9), P.jitter(G_MID, rng), tip_col=G_TIP, light=LIGHT)
        heads.append((hx, hy))
    for hx, hy in heads:
        r = rng.uniform(44, 58)
        if kind == 'daisy':
            paint_daisy_side(cv, rng, hx, hy, r, petal, centre)
        else:
            for k in range(5):
                th = -math.pi / 2 + (k - 2) * 0.62 + rng.uniform(-0.1, 0.1)
                cv.shape((hx, hy + r * 0.25), th, r * 0.95, r * 0.8, P.hw_round(), P.jitter(petal, rng, 0.04, 0.01),
                         light=LIGHT, side_amt=0.1, edge_dark=0.12, rib=0, base_dark=0.2, dome=0.6)
            cv.blob(hx, hy, r * 0.28, centre, shade_top=0.2)
    return cv


def paint_head_top(w, h, seed, petal, centre, n=14, round_petals=False, plen=0.46):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    cx, cy = w * 0.5, h * 0.5
    L = w * plen
    for layer in range(2 if not round_petals else 1):
        for i in range(n):
            th = 2 * math.pi * (i + 0.5 * layer) / n + rng.uniform(-0.06, 0.06)
            hwf = P.hw_round() if round_petals else P.hw_petal()
            Wp = L * (0.75 if round_petals else 0.30)
            c = P.jitter(petal * (0.92 if layer == 0 and not round_petals else 1.0), rng, 0.04, 0.01)
            cv.shape((cx, cy), th, L * (0.93 if layer else 1.0), Wp, hwf, c, light=LIGHT, side_amt=0.06,
                     edge_dark=0.12, rib=0.05, base_dark=0.25, dome=0.4)
    cv.blob(cx, cy, w * 0.13, centre, shade_top=0.25)
    # stamen dots
    for i in range(18):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0, w * 0.10)
        cv.blob(cx + math.cos(a) * rr, cy + math.sin(a) * rr, 3.2, np.clip(centre * 1.15, 0, 1), soft=1)
    return cv


def paint_clover(w, h, seed):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    for i in range(9):
        x, y = rng.uniform(50, w - 50), rng.uniform(50, h - 50)
        base = rng.uniform(0, 2 * math.pi)
        c = P.jitter(mix(G_MID, hexc('#8DBB4A'), rng.uniform(0, 1)), rng)
        for k in range(3):
            cv.shape((x, y), base + k * 2.094, 42, 40, P.hw_round(), c, tip_col=c * 1.08, light=LIGHT,
                     side_amt=0.08, edge_dark=0.15, rib=0.1, base_dark=0.2)
    return cv


def gen_grass():
    tex = "T_Grass_A"
    at = P.Atlas(A.ATLAS[tex]["size"])
    R = lambda r: rect_of(tex, r)  # noqa: E731
    at.put(R("grassTuftA"), paint_tuft(1024, 512, 101, n=38))
    at.put(R("grassTuftB"), paint_tuft(1024, 512, 102, n=30, hmin=0.55, hmax=0.98, spread=0.75, yellow=0.6))
    at.put(R("fernFrondA"), paint_frond(384, 1024, 103))
    at.put(R("fernFrondB"), paint_frond(384, 1024, 104, pairs=15, col=hexc('#3F7A2A'), tip=hexc('#7FB447')))
    at.put(R("reeds"), paint_reeds(256, 1024, 105))
    at.put(R("broadLeafA"), paint_broadleaf(512, 1024, 106, hexc('#5C9A35'), hexc('#97C657')))
    at.put(R("broadLeafB"), paint_broadleaf(512, 1024, 107, hexc('#4A8A2E'), hexc('#7FB447'), W=0.40, p=0.7))
    at.put(R("flowersWhite"), paint_flowers_side(512, 512, 108, hexc('#F4F0E4'), hexc('#E8B73A')))
    at.put(R("flowersYellow"), paint_flowers_side(512, 512, 109, hexc('#F2C94C'), hexc('#D9822B'), kind='butter'))
    at.put(R("headWhite"), paint_head_top(256, 256, 110, hexc('#F4F0E4'), hexc('#E8B73A')))
    at.put(R("headYellow"), paint_head_top(256, 256, 111, hexc('#F2C94C'), hexc('#D9822B'), n=5, round_petals=True, plen=0.42))
    at.put(R("headPink"), paint_head_top(256, 256, 112, hexc('#EBA3B8'), hexc('#F2D27A'), n=8, plen=0.45))
    at.put(R("cloverSprig"), paint_clover(256, 256, 113))
    at.put(R("grassTuftC"), paint_tuft(512, 512, 114, n=34, hmin=0.35, hmax=0.75, spread=0.9, wmin=14, wmax=24))
    at.save(os.path.join(OUT, "T_Grass_A.png"))


# ---------------------------------------------------------------- ivy
I_LIT = hexc('#8DBB4A')
I_MID = hexc('#5E9A38')
I_DARK = hexc('#356628')


def ivy_col(rng, f):
    c = mix(I_DARK, I_MID, f / 0.5) if f < 0.5 else mix(I_MID, I_LIT, (f - 0.5) / 0.5)
    return P.jitter(c, rng, 0.05, 0.03)


def paint_strand(w, h, seed):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    pts = []
    ph = rng.uniform(0, 6.28)
    for i in range(14):
        t = i / 13
        pts.append((w * 0.5 + math.sin(ph + t * 7.0) * w * 0.07, 2 + t * (h - 30)))
    pts = np.array(pts)
    cv.line(pts, 6, 3, hexc('#4A5A2A'), hexc('#5E7A35'))
    leaves = []
    y = 6.0
    i = 0
    while y < h - 40:
        t = y / h
        k = min(int(t * 13), 12)
        fr = t * 13 - k
        p = pts[k] * (1 - fr) + pts[k + 1] * fr
        side = 1 if i % 2 == 0 else -1
        L = rng.uniform(62, 88) * (1.0 - 0.45 * t ** 1.5)
        # hang down/outward
        ang = math.pi / 2 - side * rng.uniform(0.55, 1.25)
        tx = p[0] + math.cos(ang) * L
        if tx < 6 or tx > w - 6:
            L *= 0.75
        leaves.append((rng.uniform(0, 1), p[0], p[1], ang, L, t))
        # denser near the top
        y += rng.uniform(26, 36) * (0.65 + 0.7 * t)
        i += 1
    leaves.sort(key=lambda q: q[0])
    for depth, x, y0, ang, L, t in leaves:
        f = 0.35 + 0.5 * depth + rng.normal(0, 0.08)
        c = ivy_col(rng, float(np.clip(f, 0, 1)))
        cv.shape((x, y0), ang, L, L * 0.78, P.hw_ivy(), c, tip_col=np.clip(c * 1.08, 0, 1),
                 bend=rng.uniform(-0.1, 0.1), light=LIGHT, side_amt=0.10, edge_dark=0.16, edge_px=2,
                 rib=0.12, rib_px=1.2, dome=0.55, veins=3, vein_amt=0.06)
    return cv


def paint_ivy_clump(w, h, seed, n=40):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    cx, cy = w * 0.5, h * 0.5
    R = w * 0.5 - 8
    lv = []
    for i in range(n):
        L = rng.uniform(42, 64)
        rmax = R - L
        r = rmax * rng.uniform(0, 1) ** 0.6
        th = rng.uniform(0, 2 * math.pi)
        lv.append((r / rmax + rng.normal(0, 0.2), cx + r * math.cos(th), cy + r * math.sin(th),
                   th + rng.normal(0, 0.5), L))
    lv.sort(key=lambda q: -q[0])
    for d, x, y, ang, L in lv:
        f = 0.75 - 0.45 * d + 0.15 * (cy - y) / R + rng.normal(0, 0.08)
        c = ivy_col(rng, float(np.clip(f, 0, 1)))
        cv.shape((x, y), ang, L, L * 0.78, P.hw_ivy(), c, tip_col=np.clip(c * 1.08, 0, 1),
                 light=LIGHT, side_amt=0.10, edge_dark=0.16, rib=0.12, dome=0.55, veins=3, vein_amt=0.06)
    return cv


def gen_ivy():
    tex = "T_Ivy_A"
    at = P.Atlas(A.ATLAS[tex]["size"])
    R = lambda r: rect_of(tex, r)  # noqa: E731
    for k, s in zip("ABCD", (201, 202, 203, 204)):
        at.put(R("strand" + k), paint_strand(192, 1024, s))
    at.put(R("clumpA"), paint_ivy_clump(256, 256, 205))
    at.put(R("clumpB"), paint_ivy_clump(256, 256, 206, n=34))
    at.put(R("clumpC"), paint_ivy_clump(256, 256, 207, n=46))
    at.put(R("leaf"), paint_leaf_single(256, 256, 208, col=I_MID, tip=I_LIT, veins=4, W=0.7))
    at.save(os.path.join(OUT, "T_Ivy_A.png"))


# ---------------------------------------------------------------- lily
def paint_pad(w, h, seed, c_in, c_out, notch_deg=16):
    rng = np.random.default_rng(seed)
    cv = P.Canvas(w, h)
    cx, cy = w * 0.5, h * 0.5
    R = w * 0.5 - 10
    X, Y = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    dx, dy = X - cx, Y - cy
    r = np.sqrt(dx * dx + dy * dy)
    th = np.arctan2(-dy, dx)          # 0 along +u (right), ccw
    wob = 1 + 0.015 * np.sin(th * 5 + 1.3) + 0.01 * np.sin(th * 9)
    Rr = R * wob
    cov = np.clip(Rr - r + 0.5, 0, 1)
    nh = math.radians(notch_deg) * 0.5
    ang_d = np.abs(th) - nh * np.clip(r / R, 0.15, 1.0)
    cov *= np.clip(ang_d * np.maximum(r, 1) + 0.5, 0, 1)
    t = np.clip(r / R, 0, 1)
    col = c_in[None, None, :] * (1 - t[..., None] ** 1.5) + c_out[None, None, :] * t[..., None] ** 1.5
    # radial veins
    nv = 22
    vein = np.exp(-((np.mod(th * nv / (2 * math.pi) + 0.5, 1.0) - 0.5) * (r * 2 * math.pi / nv) / 1.8) ** 2)
    vein *= (t > 0.08) * (t < 0.93)
    shade = 1 + 0.07 * vein
    shade *= 1 - 0.18 * np.clip((t - 0.9) / 0.1, 0, 1)            # darker rim
    lf = P.fft_noise(h, w, beta=3.0, seed=seed)
    shade *= 1 + 0.06 * lf
    col = np.clip(col * shade[..., None], 0, 1)
    cv.rgb = col * cov[..., None]
    cv.a = cov.astype(np.float32)
    cv.n[..., 2] = cov
    # a few warm spots
    for i in range(5):
        a = rng.uniform(0.5, 6.0)
        rr = rng.uniform(0.3, 0.8) * R
        cv.blob(cx + math.cos(a) * rr, cy - math.sin(a) * rr, rng.uniform(6, 12), hexc('#A8A047'), alpha=0.35)
    return cv


def paint_petal(w, h, seed, base, tip):
    cv = P.Canvas(w, h)
    cv.shape((w * 0.5, h - 6), -math.pi / 2, h - 16, w * 0.52, P.hw_petal(), base, tip_col=tip, tip_pow=1.2,
             light=LIGHT, side_amt=0.06, edge_dark=0.08, rib=0.08, rib_px=2, dome=0.5, veins=5,
             vein_amt=0.05, base_dark=0.08)
    return cv


def gen_lily():
    tex = "T_Lily_A"
    at = P.Atlas(A.ATLAS[tex]["size"])
    R = lambda r: rect_of(tex, r)  # noqa: E731
    at.put(R("padA"), paint_pad(512, 512, 301, hexc('#9CC453'), hexc('#6E9C3A')))
    at.put(R("padB"), paint_pad(512, 512, 302, hexc('#A9C85A'), hexc('#7FA543'), notch_deg=20))
    at.put(R("petalWhite"), paint_petal(256, 256, 303, hexc('#F1E7DA'), hexc('#FFFDF8')))
    at.put(R("petalPink"), paint_petal(256, 256, 304, hexc('#F3D3DC'), hexc('#E592AD')))
    fc = P.Canvas(256, 256)
    fc.blob(128, 128, 100, hexc('#E9B83E'), shade_top=0.2)
    rng = np.random.default_rng(305)
    for i in range(40):
        a = rng.uniform(0, 6.28)
        rr = rng.uniform(0, 85)
        fc.blob(128 + math.cos(a) * rr, 128 + math.sin(a) * rr, rng.uniform(6, 10), hexc('#F6D46A'), soft=1.5)
    at.put(R("flowerCentre"), fc)
    at.put(R("padSmall"), paint_pad(256, 256, 306, hexc('#A3C657'), hexc('#76A03F'), notch_deg=22))
    at.save(os.path.join(OUT, "T_Lily_A.png"))


# ---------------------------------------------------------------- bark
def gen_bark(size=1024):
    """Stylised bark: vertical plates separated by wavy dark fissures, a few
    horizontal breaks; seamless (all noise periodic, integer column counts)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    w1 = P.fft_noise(size, size, beta=3.4, seed=401, sx=1.0, sy=0.5)
    w2 = P.fft_noise(size, size, beta=3.0, seed=402, sx=1.0, sy=0.35)
    gw = P.fft_noise(size, size, beta=2.8, seed=403, sx=1.0, sy=0.3)
    n3 = P.fft_noise(size, size, beta=2.0, seed=404, sx=1.0, sy=0.15)   # fibre grain
    n4 = P.fft_noise(size, size, beta=3.6, seed=405)                     # colour patches
    N = 7
    u = xx * N + 0.55 * w1 + 0.25 * w2
    col_id = np.floor(u)
    p = u - col_id                                     # 0..1 across a plate
    gwid = 0.10 + 0.07 * gw                            # groove half width (plate units)
    dgro = np.minimum(p, 1 - p)
    groove = np.clip(1.0 - dgro / gwid, 0, 1) ** 1.6
    # horizontal breaks: per column random phase (periodic: integer rows)
    rngp = np.random.default_rng(406)
    ph = rngp.uniform(0, 1, 64)
    M = 3
    v = yy * M + ph[(col_id.astype(int)) % 64] + 0.15 * w2
    q = v - np.floor(v)
    brk = np.clip(1.0 - np.minimum(q, 1 - q) / 0.025, 0, 1) ** 1.5 * (np.abs(p - 0.5) < 0.42)
    plate = np.sin(np.pi * np.clip(p, 0, 1)) ** 0.6     # rounded plate profile
    hgt = plate * (1 - groove) * (1 - 0.8 * brk) + 0.06 * n3
    hgt = np.clip(hgt, 0, None)
    hgt = (hgt - hgt.min()) / (hgt.max() - hgt.min())
    dark = hexc('#2E1E14')
    base = hexc('#6B4A30')
    light = hexc('#8F6B48')
    t = hgt[..., None]
    col = np.where(t < 0.5, dark + (base - dark) * (t / 0.5) ** 0.8, base + (light - base) * ((t - 0.5) / 0.5))
    col = col * (1 + 0.06 * n4[..., None]) * (1 + 0.05 * n3[..., None])
    lich = np.clip((n4 - 0.45) * 3, 0, 1)[..., None] * np.clip(t - 0.5, 0, 1) * 1.4
    col = col * (1 - 0.35 * lich) + hexc('#86895A') * 0.35 * lich
    col = np.clip(col, 0, 1)
    Image.fromarray((col * 255 + 0.5).astype(np.uint8), 'RGB').save(os.path.join(OUT, "T_Bark_A.png"), optimize=True)
    nrm = P.height_to_normal(hgt, strength=7.0, wrap=True)
    P.save_normal(nrm, os.path.join(OUT, "T_Bark_N.png"))


# ---------------------------------------------------------------- json
def write_json():
    out = {"_note": ("Pixel rects are [x, y, w, h] with y from the TOP of the image. "
                     "uv rects are [u0, v0, u1, v1] with v from the BOTTOM (Unity/Blender UV). "
                     "Albedo is sRGB with straight alpha (cutout threshold 0.5), edges dilated."),
           "textures": {}}
    for tex, d in A.ATLAS.items():
        regs = {}
        for name, r in d["regions"].items():
            regs[name] = {"px": list(r), "uv": [round(x, 6) for x in A.uv_rect(tex, name)]}
        out["textures"][tex] = {"size": d["size"], "file": tex + ".png", "regions": regs}
    out["textures"]["T_Foliage_N"] = {"size": 2048, "file": "T_Foliage_N.png",
                                      "note": "OpenGL tangent-space normal map, same layout as T_Foliage_A"}
    out["textures"]["T_Bark_A"] = {"size": 1024, "file": "T_Bark_A.png", "note": "seamless tiling, 1 tile = 1 m"}
    out["textures"]["T_Bark_N"] = {"size": 1024, "file": "T_Bark_N.png", "note": "seamless tiling, OpenGL"}
    with open(os.path.join(OUT, "VEG_ATLAS.json"), "w") as f:
        json.dump(out, f, indent=1)


def main(which=None):
    os.makedirs(OUT, exist_ok=True)
    jobs = {"foliage": gen_foliage, "grass": gen_grass, "ivy": gen_ivy, "lily": gen_lily, "bark": gen_bark}
    for k, fn in jobs.items():
        if which and k not in which:
            continue
        fn()
        print("done", k, flush=True)
    write_json()


if __name__ == "__main__":
    main(sys.argv[1:] or None)
