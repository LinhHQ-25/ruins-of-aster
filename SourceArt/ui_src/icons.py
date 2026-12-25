"""Ruins of Aster - UI icon generator. Writes ui_out/icons/<name>.png (128x128, white on transparent).

All icons share one stroke weight (STROKE = 6.5 px at 128, round caps and joins), a ~10 px safe
margin and are drawn at 4x then LANCZOS-downsampled. Symbol icons (leaf, water, sun, mountain,
mark_spiral, mark_eye, mark_dots, aster) follow the symbol designs of CONTRACT.md.

build(out_root) -> list of manifest entries. Nothing runs at import time.
"""
import os

import numpy as np

from uikit import Canvas, save_mask, arc_pts, bezier, rrect_pts, rotate, translate, smoothstep

S = 128
STROKE = 6.5


class Pen:
    def __init__(self):
        self.c = Canvas(S, S)
        self.m = np.zeros(self.c.X.shape, np.float32)

    # --- primitives -> coverage
    def _line(self, pts, w=STROKE, closed=False):
        return self.c.cov(self.c.dist_path(pts, closed=closed, maxd=w) - w / 2)

    def _fill(self, pts, round_=0.0):
        cov = self.c.cov(self.c.sd_poly(pts, maxd=max(4.0, round_ + 2)))
        if round_ > 0:
            cov = np.maximum(cov, self._line(pts, 2 * round_, closed=True))
        return cov

    # --- additive ops
    def add(self, cov):
        self.m = np.maximum(self.m, cov)
        return self

    def sub(self, cov):
        self.m = self.m * (1 - cov)
        return self

    def line(self, pts, w=STROKE, closed=False):
        return self.add(self._line(pts, w, closed))

    def fill(self, pts, round_=0.0):
        return self.add(self._fill(pts, round_))

    def circle(self, cx, cy, r, w=STROKE):
        return self.add(self.c.cov(np.abs(self.c.sd_circle(cx, cy, r)) - w / 2))

    def disc(self, cx, cy, r):
        return self.add(self.c.cov(self.c.sd_circle(cx, cy, r)))

    def rrect(self, x0, y0, x1, y1, r, w=STROKE):
        return self.add(self.c.cov(np.abs(self.c.sd_rrect(x0, y0, x1, y1, r)) - w / 2))

    def rrect_fill(self, x0, y0, x1, y1, r):
        return self.add(self.c.cov(self.c.sd_rrect(x0, y0, x1, y1, r)))

    def arc(self, cx, cy, r, a0, a1, w=STROKE):
        return self.line(arc_pts(cx, cy, r, a0, a1, 120), w)

    def outline_sd(self, sd, w=STROKE):
        return self.add(self.c.cov(np.abs(sd) - w / 2))

    def center(self, axis="xy", target=(64.0, 64.0)):
        """Shift content so its bounding box is centred (integer sub-pixel shift)."""
        ys, xs = np.nonzero(self.m > 0.02)
        if not len(xs):
            return self
        ss = self.c.ss
        if "x" in axis:
            cx = (xs.min() + xs.max() + 1) / 2 / ss
            self.m = np.roll(self.m, int(round((target[0] - cx) * ss)), axis=1)
        if "y" in axis:
            cy = (ys.min() + ys.max() + 1) / 2 / ss
            self.m = np.roll(self.m, int(round((target[1] - cy) * ss)), axis=0)
        return self


# ============================================================================ symbols (CONTRACT.md)
def leaf_geometry(length=86.0, half=24.0):
    """Pointed oval leaf, tip up, base at y=+length/2 (local, centred at 0,0)."""
    t = np.linspace(0, 1, 90)
    hw = half * np.sin(np.pi * t ** 0.85) ** 0.95
    y = length / 2 - length * t
    left = np.stack([-hw, y], 1)
    right = np.stack([hw, y], 1)
    outline = np.vstack([right, left[::-1][1:]])
    yt = lambda tt: length / 2 - length * tt
    hwt = lambda tt: half * np.sin(np.pi * tt ** 0.85) ** 0.95
    midrib = np.array([(0, yt(0.06)), (0, yt(0.84))])
    veins = []
    for t0 in (0.24, 0.43, 0.62):
        t1 = t0 + 0.13
        for sgn in (-1, 1):
            veins.append(np.array([(0, yt(t0)), (sgn * 0.70 * hwt(t1), yt(t1))]))
    stem = bezier((0, length / 2 - 4), (0, length / 2 + 6), (-1, length / 2 + 12), (-4, length / 2 + 16), 30)
    return outline, midrib, veins, stem


def icon_leaf(p):
    outline, midrib, veins, stem = leaf_geometry()
    R = lambda pts: translate(rotate(pts, 35.0), 64, 60)
    p.fill(R(outline), 1.0)
    cut = 4.6
    p.sub(p._line(R(midrib), cut))
    for v in veins:
        p.sub(p._line(R(v), cut * 0.9))
    p.line(R(stem), STROKE)
    p.center()


def icon_water(p):
    x = np.linspace(18, 110, 240)
    for yc in (40.0, 64.0, 88.0):
        y = yc + 6.5 * np.sin(2 * np.pi * (x - 18) / 30.0 - np.pi / 2) * -1
        p.line(np.stack([x, y], 1))


def icon_sun(p):
    p.disc(64, 64, 16.5)
    for k in range(8):
        a = np.radians(k * 45 - 90)
        r1 = 46.0 if k % 2 == 0 else 39.0
        p.line([(64 + 26 * np.cos(a), 64 + 26 * np.sin(a)), (64 + r1 * np.cos(a), 64 + r1 * np.sin(a))])


def icon_mountain(p):
    base = 102.0
    L = [(10.0, base), (50.0, 22.0), (90.0, base)]
    p.line(L + [L[0]], closed=False)
    # right (smaller) peak, behind the left one: hide its part inside the big triangle
    Rr = [(66.0, base), (88.0, 52.0), (118.0, base)]
    rp = p._line([Rr[0], Rr[1], Rr[2]])
    inside_big = p.c.cov(p.c.sd_poly(L) + STROKE / 2)
    p.add(rp * (1 - inside_big))
    p.line([(10.0, base), (118.0, base)])
    # snow-cap zigzag across the big peak
    yz = 50.0
    xl = 50 - (yz - 22) * 40 / 80
    xr = 50 + (yz - 22) * 40 / 80
    p.line([(xl, yz), (43.0, 58.0), (50.0, 50.0), (57.0, 58.0), (xr, yz)])
    p.center()


def icon_mark_spiral(p):
    turns = 2.75
    th = np.linspace(0, turns * 2 * np.pi, 900)
    r = 3.0 + (44.0 - 3.0) * th / th[-1]
    a = th + np.radians(90)
    p.line(np.stack([64 + r * np.cos(a), 64 + r * np.sin(a)], 1))


def icon_mark_eye(p):
    half, sag = 50.0, 28.0
    R = (half ** 2 + sag ** 2) / (2 * sag)
    ang = np.degrees(np.arcsin(half / R))
    up = arc_pts(64, 64 + (R - sag), R, -90 - ang, -90 + ang, 160)
    lo = arc_pts(64, 64 - (R - sag), R, 90 - ang, 90 + ang, 160)
    p.line(np.vstack([up, lo]), closed=True)
    p.disc(64, 64, 12.0)


def icon_mark_dots(p):
    p.circle(64, 64, 46.0)
    for k in range(3):
        a = np.radians(-90 + k * 120)
        p.disc(64 + 19.5 * np.cos(a), 66 + 19.5 * np.sin(a), 9.0)


def aster_petals(p, cx, cy, r_in, r_out, half_w):
    for k in range(8):
        t = np.linspace(0, 1, 50)
        w = half_w * np.sin(np.pi * t ** 0.75) ** 0.9
        axis_r = r_in + (r_out - r_in) * t
        poly = np.vstack([np.stack([axis_r, w], 1), np.stack([axis_r, -w], 1)[::-1]])
        poly = translate(rotate(poly, -90 + k * 45), cx, cy)
        p.fill(poly, 0.6)


def icon_aster(p):
    p.circle(64, 64, 48.0)
    aster_petals(p, 64, 64, 9.0, 38.5, 7.6)
    p.disc(64, 64, 5.0)


# ============================================================================ UI icons
def icon_bag(p):
    p.rrect(28, 42, 100, 112, 16)
    p.arc(64, 42, 14, 180, 360)
    p.rrect(42, 70, 86, 100, 8)
    p.line([(42, 81), (86, 81)])


def icon_journal(p):
    for s in (-1, 1):
        top = bezier((64, 36), (64 + s * 20, 26), (64 + s * 34, 27), (64 + s * 46, 30), 50)
        bot = bezier((64 + s * 46, 96), (64 + s * 34, 93), (64 + s * 20, 92), (64, 102), 50)
        p.line(np.vstack([top, bot, [(64, 36)]]))
    p.line([(64, 36), (64, 102)])


def icon_target(p):
    p.circle(64, 64, 44)
    p.circle(64, 64, 24)
    p.disc(64, 64, 8)


def icon_hint(p):
    cx, cy, r = 64.0, 56.0, 25.0
    a0, a1 = 128.0, 412.0
    arc = arc_pts(cx, cy, r, a0, a1, 160)
    left = arc[0]
    right = arc[-1]
    p.line(np.vstack([[(53.5, 84.0)], [left], arc, [right], [(74.5, 84.0)], [(53.5, 84.0)]]))
    p.line([(54.0, 95.0), (74.0, 95.0)])
    p.line([(57.5, 106.0), (70.5, 106.0)])
    for ang in (180, 225, 270, 315, 360):
        a = np.radians(ang)
        p.line([(cx + 34 * np.cos(a), cy + 34 * np.sin(a)), (cx + 42 * np.cos(a), cy + 42 * np.sin(a))])
    p.center("y")


def icon_flashlight(p):
    body = [(-44, -10), (4, -10), (10, -17), (28, -17), (28, 17), (10, 17), (4, 10), (-44, 10)]
    T = lambda pts: translate(rotate(np.asarray(pts, float), -45), 64, 64)
    p.line(T(body), closed=True)
    p.line(T([(-8, -10), (-8, 10)]))
    for ang in (-32, 0, 32):
        a = np.radians(ang)
        p.line(T([(30 + 9 * np.cos(a), 9 * np.sin(a)), (30 + 21 * np.cos(a), 21 * np.sin(a))]))
    p.center()


def icon_pause(p):
    p.rrect_fill(38, 30, 54, 98, 5)
    p.rrect_fill(74, 30, 90, 98, 5)


def icon_play(p):
    p.fill([(50, 36), (50, 92), (96, 64)], 6.0)


def icon_settings(p):
    cx = cy = 64.0
    p.disc(cx, cy, 33.0)
    for k in range(8):
        tooth = np.array([(24, -8.5), (40, -6.5), (40, 6.5), (24, 8.5)])
        p.fill(translate(rotate(tooth, k * 45 + 22.5), cx, cy), 3.5)
    p.sub(p.c.cov(p.c.sd_circle(cx, cy, 13.0)))


def icon_hand(p):
    fingers = [((45, 72), (45, 30)), ((60, 72), (60, 21)), ((75, 72), (75, 25)), ((89, 74), (91, 39))]
    for a, b in fingers:
        p.line([a, b], 12.0)
    palm = np.vstack([[(39.0, 60.0), (96.5, 60.0)],
                      bezier((96.5, 60.0), (97.0, 84.0), (95.0, 96.0), (84.0, 110.0), 30),
                      bezier((84.0, 110.0), (72.0, 113.0), (60.0, 113.0), (52.0, 110.0), 20),
                      bezier((52.0, 110.0), (44.0, 104.0), (39.5, 96.0), (39.0, 82.0), 30)])
    p.fill(palm, 3.0)
    p.line([(46, 94), (21, 63)], 13.0)
    # finger separations
    for x in (52.5, 67.5, 82.5):
        p.sub(p.c.cov(p.c.dist_path([(x, 28), (x, 60)], maxd=4) - 1.2) * smoothstep(64, 56, p.c.Y))
    p.center()


def icon_gear(p):
    th = np.linspace(0, 2 * np.pi, 1440, endpoint=False)
    r = 33.0 + 10.5 * smoothstep(-0.25, 0.30, np.cos(10 * th))
    p.line(np.stack([64 + r * np.cos(th), 64 + r * np.sin(th)], 1), closed=True)
    p.circle(64, 64, 11.0)


def icon_check(p):
    p.line([(28, 66), (52, 90), (100, 40)])


def icon_close(p):
    p.line([(36, 36), (92, 92)])
    p.line([(92, 36), (36, 92)])


def icon_back(p):
    p.line([(76, 30), (42, 64), (76, 98)])


def icon_next(p):
    p.line([(52, 30), (86, 64), (52, 98)])


def icon_camera(p):
    p.rrect(16, 42, 112, 104, 12)
    p.line([(42, 42), (49, 28), (79, 28), (86, 42)])
    p.circle(64, 73, 18)
    p.disc(96, 56, 4.2)


def icon_ar_card(p):
    p.rrect(41, 30, 87, 98, 7)
    p.circle(64, 57, 10)
    p.line([(53, 81), (75, 81)])
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        x0 = 64 - sx * 46
        y0 = 64 - sy * 50
        p.line([(x0, y0 + sy * 15), (x0, y0), (x0 + sx * 15, y0)])


def icon_zoom(p, plus):
    p.circle(54, 54, 31)
    p.line([(77, 77), (104, 104)], STROKE + 1.5)
    p.line([(41, 54), (67, 54)])
    if plus:
        p.line([(54, 41), (54, 67)])


def icon_rotate(p, left):
    cx, cy, r = 64.0, 66.0, 36.0
    p.arc(cx, cy, r, -90, 180)
    tip = np.array([cx - 2.0, cy - r])
    p.line([tip + (11, -11), tip, tip + (11, 11)])
    if not left:
        p.m = p.m[:, ::-1].copy()
    p.center()


def icon_flip(p):
    p.line([(54, 34), (54, 94), (16, 94), (54, 34)])
    p.fill([(74, 34), (74, 94), (112, 94)], STROKE / 2)
    for y0 in np.arange(16, 112, 15):
        p.line([(64, y0), (64, min(y0 + 6, 110))], 4.5)


def ellipse_pts(cx, cy, rx, ry, rot, n=96):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    pts = np.stack([rx * np.cos(a), ry * np.sin(a)], 1)
    return translate(rotate(pts, rot), cx, cy)


def icon_music(p):
    p.fill(ellipse_pts(38, 92, 12.5, 9.5, -22))
    p.fill(ellipse_pts(86, 82, 12.5, 9.5, -22))
    p.line([(49.0, 89.0), (49.0, 34.0)])
    p.line([(97.0, 79.0), (97.0, 24.0)])
    p.fill([(46, 31), (100, 21), (100, 33), (46, 43)], 2.0)
    p.center()


def icon_sound(p):
    p.fill([(22, 50), (38, 50), (60, 31), (60, 97), (38, 78), (22, 78)], 3.0)
    p.arc(60, 64, 22, -42, 42)
    p.arc(60, 64, 38, -45, 45)
    p.center("x")


def icon_sensitivity(p):
    p.circle(64, 64, 31)
    for k in range(4):
        a = np.radians(k * 90)
        p.line([(64 + 20 * np.cos(a), 64 + 20 * np.sin(a)), (64 + 47 * np.cos(a), 64 + 47 * np.sin(a))])
    p.disc(64, 64, 5.5)


def icon_clock(p):
    p.circle(64, 64, 46)
    p.line([(64, 36), (64, 64), (84, 76)])


def icon_puzzle(p):
    c = p.c
    sq = c.sd_rrect(30, 38, 92, 100, 7)
    k1 = c.sd_circle(61, 30, 11.5)
    k2 = c.sd_circle(100, 69, 11.5)
    notch = c.sd_circle(30, 69, 10.5)
    sd = np.maximum(np.minimum(np.minimum(sq, k1), k2), -notch)
    p.outline_sd(sd)
    p.center()


def icon_scroll(p):
    p.rrect(24, 16, 104, 36, 10)
    p.rrect(24, 92, 104, 112, 10)
    p.line([(34, 36), (34, 92)])
    p.line([(94, 36), (94, 92)])
    p.line([(48, 51), (80, 51)])
    p.line([(48, 64), (80, 64)])
    p.line([(48, 77), (68, 77)])


def icon_map(p):
    p.line([(16, 30), (46, 20), (82, 32), (112, 22), (112, 98), (82, 108), (46, 96), (16, 106)], closed=True)
    p.line([(46, 20), (46, 96)])
    p.line([(82, 32), (82, 108)])


def icon_info(p):
    p.circle(64, 64, 46)
    p.disc(64, 41, 5.5)
    p.line([(64, 58), (64, 89)])


def icon_lock(p, locked=True):
    p.rrect(30, 58, 98, 110, 10)
    if locked:
        p.line(np.vstack([[(44, 58)], arc_pts(64, 42, 20, 180, 360, 80), [(84, 58)]]))
    else:
        p.line(np.vstack([[(44, 42)], arc_pts(64, 34, 20, 180, 360, 80), [(84, 58)]]))
    p.disc(64, 79, 6.5)
    p.line([(64, 82), (64, 94)], 6.0)


def icon_save(p):
    p.line([(20, 20), (90, 20), (108, 38), (108, 108), (20, 108)], closed=True)
    p.line([(40, 20), (40, 42), (82, 42), (82, 20)])
    p.rrect(36, 66, 92, 108, 4)


def icon_home(p):
    p.line([(14, 62), (64, 18), (114, 62)])
    p.line([(28, 50), (28, 108), (100, 108), (100, 50)])
    p.line([(54, 108), (54, 82), (74, 82), (74, 108)])


def icon_compass(p):
    p.circle(64, 64, 46)
    nd = translate(rotate(np.array([(0, -30), (10, 0), (0, 30), (-10, 0)], float), 45), 64, 64)
    p.line(nd, closed=True)
    p.fill(translate(rotate(np.array([(0, -30), (10, 0), (-10, 0)], float), 45), 64, 64), 1.5)
    p.disc(64, 64, 3.0)


def icon_valve(p):
    p.circle(64, 64, 42)
    p.circle(64, 64, 10)
    for k in range(5):
        a = np.radians(-90 + k * 72)
        p.line([(64 + 13 * np.cos(a), 64 + 13 * np.sin(a)), (64 + 40 * np.cos(a), 64 + 40 * np.sin(a))])


def icon_arrow_right(p):
    p.line([(22, 64), (102, 64)])
    p.line([(76, 38), (102, 64), (76, 90)])


ICONS = [
    ("bag", icon_bag), ("journal", icon_journal), ("target", icon_target), ("leaf", icon_leaf),
    ("water", icon_water), ("sun", icon_sun), ("mountain", icon_mountain),
    ("mark_spiral", icon_mark_spiral), ("mark_eye", icon_mark_eye), ("mark_dots", icon_mark_dots),
    ("aster", icon_aster), ("hint", icon_hint), ("flashlight", icon_flashlight), ("pause", icon_pause),
    ("play", icon_play), ("settings", icon_settings), ("hand", icon_hand), ("gear", icon_gear),
    ("check", icon_check), ("close", icon_close), ("back", icon_back), ("next", icon_next),
    ("camera", icon_camera), ("ar_card", icon_ar_card), ("zoom_in", lambda p: icon_zoom(p, True)),
    ("zoom_out", lambda p: icon_zoom(p, False)), ("rotate_left", lambda p: icon_rotate(p, True)),
    ("rotate_right", lambda p: icon_rotate(p, False)), ("flip", icon_flip), ("music", icon_music),
    ("sound", icon_sound), ("sensitivity", icon_sensitivity), ("clock", icon_clock),
    ("puzzle", icon_puzzle), ("scroll", icon_scroll), ("map", icon_map), ("info", icon_info),
    ("lock", lambda p: icon_lock(p, True)), ("unlock", lambda p: icon_lock(p, False)),
    ("save", icon_save), ("home", icon_home), ("compass", icon_compass), ("valve", icon_valve),
    ("arrow_right", icon_arrow_right),
]


from icons_exp import EXP_ICONS  # noqa: E402
ICONS = ICONS + EXP_ICONS


def build(out_root, only=None):
    out = os.path.join(out_root, "icons")
    os.makedirs(out, exist_ok=True)
    entries = []
    for name, fn in ICONS:
        if only and name not in only:
            continue
        p = Pen()
        fn(p)
        save_mask(np.clip(p.m, 0, 1), S, S, os.path.join(out, name + ".png"))
        entries.append({"file": "icons/%s.png" % name})
    return entries


if __name__ == "__main__":
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.join(here, "..", "ui_out")
    only = sys.argv[1:] or None
    for e in build(root, only):
        print(e["file"])
