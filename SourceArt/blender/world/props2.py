"""props2.py — remaining props (Part lists at the origin, resting on z=0, front -Y).

Complements /home/claude/work/blender/props/props.py (table, stool, bench, crates) which is used through
prop_parts(). Every function returns a list of propgeo.Part.
"""
import math, random, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
sys.path.insert(0, '/home/claude/work/blender/world')
import propgeo as G
import props as P0
import kit

TAU = math.tau


def prop_parts(fn, **kw):
    orig = P0._finish
    P0._finish = lambda name, parts, collection, seed, **k: parts
    try:
        return fn(**kw)
    finally:
        P0._finish = orig


def xform(parts, yaw_deg=0.0, pos=(0, 0, 0), scale=1.0):
    Rm = G.rz(math.radians(yaw_deg))
    out = []
    for p in parts:
        q = p.copy()
        if scale != 1.0:
            q.co = q.co * scale
        q.xf(Rm, pos)
        out.append(q)
    return out


def _board(size, c, grain, rng, bev=0.006, mat='M_Wood'):
    return G.box(size, bev=bev, mat=mat, grain=grain, rng=rng).move(*c)


# ----------------------------------------------------------------------------- lantern
def lantern(seed=1, hang=False):
    """Bronze lantern 0.36 tall. Returns (parts, flame_parts, light_offset)."""
    rng = random.Random(seed)
    parts = []
    base = G.lathe([(0, 0), (0.1, 0), (0.105, 0.02), (0.095, 0.035), (0.085, 0.04), (0, 0.04)], 8, 'M_Bronze', nmode='weighted', phase=math.pi / 8)
    parts.append(base)
    for k in range(4):
        a = TAU * k / 4 + math.pi / 4
        x, y = math.cos(a) * 0.082, math.sin(a) * 0.082
        parts.append(G.beam((x, y, 0.035), (x, y, 0.26), 0.014, 0.014, bev=0.003, mat='M_Bronze', up=(0, 1, 0)))
    roof = G.lathe([(0, 0.25), (0.11, 0.25), (0.115, 0.265), (0.06, 0.32), (0.025, 0.34), (0.03, 0.355), (0, 0.36)], 8, 'M_Bronze',
                   nmode='weighted', phase=math.pi / 8)
    parts.append(roof)
    ring = [(0.0, 0.045 * math.cos(TAU * i / 16), 0.39 + 0.035 * math.sin(TAU * i / 16)) for i in range(16)]
    parts.append(G.tube(ring, 0.006, sides=6, mat='M_Bronze', closed=True))
    glass = G.lathe([(0.07, 0.045), (0.074, 0.045), (0.074, 0.245), (0.07, 0.245)], 4, 'M_Glass', nmode='flat', phase=math.pi / 4)
    parts.append(glass)
    flame = [G.lathe([(0, 0.06), (0.018, 0.06), (0.018, 0.11), (0.0, 0.11)], 8, 'M_Paper', nmode='smooth'),
             G.lathe([(0, 0.11), (0.012, 0.125), (0.008, 0.15), (0, 0.165)], 8, 'M_Flame', nmode='smooth')]
    return parts, flame, (0, 0, 0.14)


# ----------------------------------------------------------------------------- tent / awning
def tent(seed=2, length=3.2, width=2.6, height=2.3):
    """A-frame canvas tent along X, front opening at -X end with tied-back flaps."""
    rng = random.Random(seed)
    parts = []
    hw = width / 2
    nu, nv = 18, 10
    Pp = []
    for j in range(nv):
        t = j / (nv - 1)            # 0 = left ground, 1 = right ground across the ridge
        row = []
        for i in range(nu):
            s = i / (nu - 1)
            x = -length / 2 + length * s
            if t <= 0.5:
                k = t / 0.5
                y = -hw * (1 - k)
                z = height * k
            else:
                k = (t - 0.5) / 0.5
                y = hw * k
                z = height * (1 - k)
            sag = 0.06 * math.sin(math.pi * s * 2) ** 2 * math.sin(math.pi * min(t, 1 - t) * 2)
            y -= math.copysign(sag, y) * 0.5
            z -= sag
            row.append((x, y, max(0.0, z) + 0.01))
        Pp.append(row)
    g = G.grid(np.array(Pp), mat='M_Canvas', nmode='smooth', wear=0.2)
    parts.append(g)          # open sheet: finalize adds the reversed copy, so both sides render in Unity
    # back wall triangle
    tri = [(length / 2, -hw, 0.01), (length / 2, hw, 0.01), (length / 2, 0, height)]
    parts.append(G.Part(np.array(tri), [(0, 1, 2)], [(0, 0), (2.6, 0), (1.3, 2.3)], 'M_Canvas', nmode='flat', wear=0))
    parts.append(G.Part(np.array(tri), [(2, 1, 0)], [(1.3, 2.3), (2.6, 0), (0, 0)], 'M_Canvas', nmode='flat', wear=0))
    # front flaps tied back (two triangular panels angled out)
    for sy in (-1, 1):
        fl = [(-length / 2, 0, height - 0.05), (-length / 2 - 0.35, sy * hw * 0.95, 0.05), (-length / 2 - 0.05, sy * hw * 0.55, 0.1)]
        q = G.Part(np.array(fl), [(0, 1, 2)], [(0, 1), (1, 0), (0.7, 0.1)], 'M_Canvas', nmode='flat', wear=0)
        parts += [q, q.copy().flip()]
    # poles and ridge
    for x in (-length / 2 - 0.02, length / 2 + 0.02):
        parts.append(G.beam((x, 0, 0), (x, 0, height + 0.12), 0.05, 0.05, bev=0.008, mat='M_Wood', up=(1, 0, 0), rng=rng))
    parts.append(G.beam((-length / 2 - 0.1, 0, height + 0.03), (length / 2 + 0.1, 0, height + 0.03), 0.05, 0.05, bev=0.008, mat='M_Wood', rng=rng))
    # guy ropes + pegs
    for x in (-length / 2 - 0.02, length / 2 + 0.02):
        for sy in (-1, 1):
            top = np.array([x, 0, height + 0.08])
            peg = np.array([x + math.copysign(0.9, x), sy * 0.6, 0.0])
            pts = [top + (peg - top) * t + np.array([0, 0, -0.08 * math.sin(math.pi * t)]) for t in np.linspace(0, 1, 6)]
            parts.append(G.tube(pts, 0.007, sides=5, mat='M_Rope', cap='flat'))
            parts.append(G.beam(peg + [0, 0, -0.05], peg + [0, 0, 0.12], 0.03, 0.03, bev=0.004, mat='M_Wood', rng=rng))
    return parts


def awning(seed=3, w=3.0, d=2.5, h=2.4):
    """Canvas awning on 4 posts (long side along X). Front (low side) toward -Y."""
    rng = random.Random(seed)
    parts = []
    hf, hb = h - 0.2, h + 0.15
    for sx in (-1, 1):
        for sy, hh in ((-1, hf), (1, hb)):
            parts.append(G.beam((sx * w / 2, sy * d / 2, 0), (sx * w / 2, sy * d / 2, hh + 0.08), 0.07, 0.07, bev=0.01, mat='M_Wood',
                                up=(0, 1, 0), rng=rng))
    for sy, hh in ((-1, hf), (1, hb)):
        parts.append(G.beam((-w / 2 - 0.1, sy * d / 2, hh), (w / 2 + 0.1, sy * d / 2, hh), 0.06, 0.08, bev=0.01, mat='M_Wood', rng=rng))
    nu, nv = 14, 9
    Pp = []
    for j in range(nv):
        t = j / (nv - 1)
        row = []
        for i in range(nu):
            s = i / (nu - 1)
            x = (-w / 2 - 0.12) + (w + 0.24) * s
            y = -d / 2 - 0.25 + (d + 0.35) * t
            z = hf + (hb - hf) * t + 0.06
            z -= 0.1 * math.sin(math.pi * s) * math.sin(math.pi * t) * 1.4
            if t < 0.12:
                z -= (0.12 - t) * 2.0   # valance drop at the front
            row.append((x, y, z))
        Pp.append(row)
    g = G.grid(np.array(Pp), mat='M_Canvas', nmode='smooth', wear=0.2)
    parts.append(g)          # open sheet: finalize adds the reversed copy, so both sides render in Unity
    for sx in (-1, 1):
        top = np.array([sx * w / 2, d / 2, hb + 0.08])
        peg = np.array([sx * (w / 2 + 0.5), d / 2 + 1.0, 0])
        parts.append(G.tube([top + (peg - top) * t + np.array([0, 0, -0.05 * math.sin(math.pi * t)]) for t in np.linspace(0, 1, 6)],
                            0.007, sides=5, mat='M_Rope', cap='flat'))
    return parts


# ----------------------------------------------------------------------------- containers
def barrel(seed=4, h=0.85, r=0.3):
    rng = random.Random(seed)
    prof = []
    for k in range(9):
        t = k / 8
        rr = r * (0.86 + 0.14 * math.sin(math.pi * t))
        prof.append((rr, h * t))
    prof = [(0, 0.02)] + prof + [(r * 0.82, h - 0.02), (0, h - 0.02)]
    body = G.lathe(prof, 20, 'M_Wood', uv='along', nmode='smooth', sharp=70)
    parts = [body]
    for t in (0.1, 0.32, 0.68, 0.9):
        rr = r * (0.86 + 0.14 * math.sin(math.pi * t)) + 0.006
        parts.append(kit.torus((0, 0, h * t), (0, 0, 1), rr, 0.012, seg=24, sides=4, mat='M_Iron'))
    return parts


def pot(kind='round', seed=5, s=1.0):
    if kind == 'amphora':
        prof = [(0, 0), (0.09, 0), (0.12, 0.05), (0.2, 0.22), (0.22, 0.36), (0.18, 0.52), (0.09, 0.6), (0.07, 0.66), (0.09, 0.7), (0.08, 0.71), (0.06, 0.66), (0, 0.62)]
    elif kind == 'tall':
        prof = [(0, 0), (0.1, 0), (0.13, 0.04), (0.15, 0.3), (0.12, 0.55), (0.08, 0.66), (0.1, 0.72), (0.09, 0.73), (0.07, 0.69), (0, 0.66)]
    elif kind == 'small':
        prof = [(0, 0), (0.08, 0), (0.12, 0.06), (0.14, 0.14), (0.11, 0.22), (0.08, 0.25), (0.09, 0.27), (0.07, 0.27), (0, 0.24)]
    else:
        prof = [(0, 0), (0.12, 0), (0.2, 0.08), (0.25, 0.2), (0.23, 0.33), (0.15, 0.42), (0.14, 0.45), (0.16, 0.47), (0.14, 0.48), (0.12, 0.45), (0, 0.42)]
    prof = [(r * s, z * s) for r, z in prof]
    return [G.lathe(prof, 18, 'M_Terracotta', nmode='smooth', sharp=60)]


def sack(seed=6):
    p = G.lathe([(0, 0), (0.18, 0), (0.23, 0.08), (0.22, 0.28), (0.14, 0.42), (0.06, 0.5), (0.08, 0.56), (0.03, 0.58), (0, 0.57)], 14, 'M_Canvas', nmode='smooth')
    nz = G.Noise3(seed, freq=6, octaves=2)
    p.co = p.co + nz(p.co) * 0.02 * np.array([1, 1, 0.5])
    p.co[:, 0] *= 1.15
    return [p]


def firepit(seed=7):
    rng = random.Random(seed)
    parts = []
    for k in range(11):
        a = TAU * k / 11 + rng.uniform(-0.1, 0.1)
        r = 0.55 + rng.uniform(-0.03, 0.03)
        st = kit.stone_block((0.26, 0.2, 0.17), rng, bev=0.05, seg=2, chip=0.6, mat='M_Rock')
        st.rot(G.rz(a + math.pi / 2)).move(math.cos(a) * r, math.sin(a) * r, 0.07)
        parts.append(st)
    for k in range(4):
        a = TAU * k / 4 + 0.4
        d = np.array([math.cos(a), math.sin(a), 0])
        parts.append(G.tube([d * 0.38 + [0, 0, 0.05], d * 0.05 + [0, 0, 0.16]], 0.045, sides=7, mat='M_WoodDark', cap='round'))
    ash = G.lathe([(0, 0.02), (0.42, 0.0), (0.0, 0.06)], 16, 'M_Iron', nmode='smooth')
    parts.append(ash)
    return parts


def bedroll(seed=8):
    p = G.lathe([(0, 0), (0.13, 0), (0.13, 0.85), (0, 0.85)], 14, 'M_Cloth', uv='around', nmode='smooth')
    p.rot(G.ry(math.pi / 2)).move(-0.42, 0, 0.13)
    straps = [kit.torus((x, 0, 0.13), (1, 0, 0), 0.133, 0.008, seg=18, sides=5, mat='M_Leather') for x in (-0.22, 0.22)]
    return [p] + straps


def rope_coil(seed=9):
    pts = []
    for i in range(80):
        t = i / 79
        a = t * TAU * 4.2
        r = 0.16 - 0.008 * (i // 20)
        pts.append((math.cos(a) * r, math.sin(a) * r, 0.02 + 0.03 * (i // 20) + 0.006 * math.sin(a * 0.5)))
    return [G.tube(pts, 0.016, sides=6, mat='M_Rope', cap='round', twist=6)]


def bucket(seed=10):
    p = G.lathe([(0, 0.01), (0.13, 0.01), (0.15, 0.3), (0.142, 0.3), (0.122, 0.03), (0, 0.03)], 16, 'M_Wood', uv='along', nmode='smooth')
    hoops = [kit.torus((0, 0, z), (0, 0, 1), 0.133 + z * 0.06, 0.008, seg=20, sides=4, mat='M_Iron') for z in (0.06, 0.24)]
    handle = G.tube([(0.15 * math.cos(a), 0, 0.3 + 0.12 * math.sin(a)) for a in np.linspace(0, math.pi, 10)], 0.006, sides=5, mat='M_Iron', cap='flat')
    return [p, handle] + hoops


def brazier(seed=11):
    parts = []
    bowl = G.lathe([(0, 0.62), (0.08, 0.62), (0.24, 0.7), (0.32, 0.84), (0.34, 0.88), (0.3, 0.88), (0.22, 0.76), (0, 0.72)], 18, 'M_Bronze', nmode='smooth')
    parts.append(bowl)
    for k in range(3):
        a = TAU * k / 3
        d = np.array([math.cos(a), math.sin(a), 0])
        parts.append(G.tube([d * 0.06 + [0, 0, 0.66], d * 0.26 + [0, 0, 0.3], d * 0.3 + [0, 0, 0.0]], 0.02, sides=7, mat='M_Bronze', cap='round'))
    parts.append(kit.torus((0, 0, 0.32), (0, 0, 1), 0.25, 0.012, seg=18, sides=5, mat='M_Bronze'))
    coals = G.lathe([(0, 0.8), (0.22, 0.78), (0.0, 0.86)], 12, 'M_Iron', nmode='smooth')
    parts.append(coals)
    flame = [G.lathe([(0, 0.8), (0.14, 0.82), (0.1, 0.95), (0.04, 1.1), (0, 1.15)], 10, 'M_Flame', nmode='smooth')]
    return parts, flame, (0, 0, 0.98)


# ----------------------------------------------------------------------------- workshop
def shelf_unit(seed=12, w=1.8, h=2.0, d=0.5, shelves=(0.08, 0.62, 1.16, 1.7)):
    rng = random.Random(seed)
    parts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(_board((0.07, 0.07, h), (sx * (w / 2 - 0.035), sy * (d / 2 - 0.035), h / 2), 2, rng, bev=0.008))
    for z in shelves:
        for k in range(3):
            pw = d / 3
            parts.append(_board((w - 0.02, pw - 0.008, 0.035), (0, -d / 2 + pw * (k + 0.5), z + 0.035), 0, rng))
        for sy in (-1, 1):
            parts.append(_board((w - 0.14, 0.025, 0.06), (0, sy * (d / 2 - 0.035), z), 0, rng))
    for s in (-1, 1):
        parts.append(G.beam((-w / 2 + 0.06, d / 2 - 0.02, 0.15 if s > 0 else h - 0.15), (w / 2 - 0.06, d / 2 - 0.02, h - 0.15 if s > 0 else 0.15),
                            0.06, 0.025, bev=0.005, mat='M_Wood', up=(0, 1, 0), rng=rng))
    return parts


def workbench(seed=13, w=2.2, d=0.9, h=0.9):
    rng = random.Random(seed)
    parts = []
    for k in range(3):
        pw = d / 3
        parts.append(_board((w, pw - 0.006, 0.09), (0, -d / 2 + pw * (k + 0.5), h - 0.045), 0, rng, bev=0.012))
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(_board((0.11, 0.11, h - 0.09), (sx * (w / 2 - 0.15), sy * (d / 2 - 0.1), (h - 0.09) / 2), 2, rng, bev=0.012))
        parts.append(_board((0.08, d - 0.1, 0.08), (sx * (w / 2 - 0.15), 0, 0.18), 1, rng))
    parts.append(_board((w - 0.3, d - 0.2, 0.04), (0, 0, 0.24), 0, rng))
    # vise
    parts.append(G.box((0.16, 0.12, 0.14), bev=0.015, mat='M_Iron', rng=rng).move(w / 2 - 0.25, -d / 2 - 0.02, h - 0.02))
    parts.append(kit.cylinder((w / 2 - 0.25, -d / 2 - 0.1, h - 0.06), (w / 2 - 0.25, -d / 2 - 0.38, h - 0.06), 0.015, 8, 'M_Iron'))
    parts.append(G.box((0.3, 0.02, 0.02), bev=0.003, mat='M_Iron').move(w / 2 - 0.25, -d / 2 - 0.38, h - 0.06))
    return parts


def tools(seed=14):
    rng = random.Random(seed)
    parts = []
    # hammer
    parts.append(G.beam((0, 0, 0.015), (0.28, 0, 0.015), 0.025, 0.025, bev=0.005, mat='M_Wood', rng=rng))
    parts.append(G.box((0.04, 0.11, 0.04), bev=0.008, mat='M_Iron').move(0.27, 0, 0.022))
    # wrench
    parts.append(G.beam((0.0, 0.14, 0.008), (0.24, 0.18, 0.008), 0.03, 0.012, bev=0.004, mat='M_Iron', rng=rng))
    parts.append(kit.torus((0.26, 0.185, 0.008), (0, 0, 1), 0.03, 0.01, seg=12, sides=5, mat='M_Iron'))
    # chisel
    parts.append(G.lathe([(0, 0), (0.012, 0), (0.012, 0.12), (0.016, 0.13), (0.016, 0.24), (0, 0.24)], 8, 'M_Iron').rot(G.ry(math.pi / 2)).move(0.02, -0.12, 0.016))
    # tongs
    for s in (-1, 1):
        parts.append(G.tube([(0.0, -0.2, 0.01), (0.15, -0.2 + s * 0.015, 0.01), (0.3, -0.2 + s * 0.03, 0.01)], 0.007, sides=5, mat='M_Iron', cap='round'))
    return parts


def toolbox(seed=15):
    rng = random.Random(seed)
    parts = []
    parts.append(_board((0.5, 0.24, 0.18), (0, 0, 0.09), 0, rng, bev=0.01))
    for s in (-1, 1):
        parts.append(_board((0.02, 0.24, 0.3), (s * 0.24, 0, 0.15), 1, rng))
    parts.append(kit.cylinder((-0.24, 0, 0.28), (0.24, 0, 0.28), 0.015, 8, 'M_WoodDark'))
    parts += xform(tools(seed), 0, (-0.15, 0.02, 0.18), 0.6)
    return parts


def cloth_sheet(seed=16, w=0.9, d=0.6, drape=0.2):
    nz = G.Noise3(seed, freq=7, octaves=2)
    nu, nv = 12, 9
    Pp = []
    for j in range(nv):
        row = []
        for i in range(nu):
            x = -w / 2 + w * i / (nu - 1)
            y = -d / 2 + d * j / (nv - 1)
            z = 0.004 + 0.01 * nz.scalar(np.array([x, y, 0.0]))
            if y < -d / 2 + 0.12:
                z -= (-d / 2 + 0.12 - y) * drape * 6
            row.append((x, y, z))
        Pp.append(row)
    g = G.grid(np.array(Pp), mat='M_Cloth', nmode='smooth', wear=0)
    return [g, g.copy().flip().move(0, 0, -0.003)]


def banner(cell=0, width=0.9, length=2.6, seed=17, standoff=0.17):
    """Hanging banner, origin = middle of the hanging rod. Cloth faces -Y and hangs straight down to -length;
    the wall it is mounted on is the plane y = +standoff. Two forged brackets carry the rod out from the wall, so the
    cloth (and its wind sway, B channel = 0 at the rod .. 1 at the hem) never touches the stone."""
    u0 = cell / 4.0
    u1 = (cell + 1) / 4.0
    nu, nv = 7, 16
    Pp = []
    uv = []
    nz = G.Noise3(seed, freq=3, octaves=1)
    for j in range(nv):
        row = []
        urow = []
        t = j / (nv - 1)
        for i in range(nu):
            s_ = i / (nu - 1)
            x = -width / 2 + width * s_
            z = -0.035 - (length - 0.035) * t
            # soft vertical folds that grow toward the hem, never more than 2.5 cm out of plane
            y = -0.018 * math.sin(math.pi * s_ * 2 + 0.3) * (0.25 + 0.75 * t) + 0.008 * nz.scalar(np.array([x, 0, z]))
            row.append((x, y, z))
            urow.append((u0 + (u1 - u0) * s_, 1 - t))
        Pp.append(row)
        uv.append(urow)
    sway = np.repeat((np.arange(nv) / (nv - 1)) ** 1.6, nu)
    g = G.grid(np.array(Pp), uv=np.array(uv), mat='M_Banner', nmode='smooth', wear=0)
    g.sway = sway
    g.flip()
    back = g.copy().flip().move(0, 0.004, 0)
    back.sway = sway.copy()
    # sleeve: the top of the cloth wraps the rod
    sleeve = kit.cylinder((-width / 2, 0.0, 0.0), (width / 2, 0.0, 0.0), 0.024, 10, 'M_Cloth')
    sleeve.sway = np.zeros(len(sleeve.co))
    rod = kit.cylinder((-width / 2 - 0.1, 0.0, 0.0), (width / 2 + 0.1, 0.0, 0.0), 0.016, 8, 'M_Bronze')
    caps = [G.lathe([(0, 0), (0.028, 0), (0.033, 0.03), (0, 0.06)], 8, 'M_Bronze').rot(G.ry(sx * math.pi / 2)).move(sx * (width / 2 + 0.1), 0.0, 0.0)
            for sx in (-1, 1)]
    parts = [g, back, sleeve, rod] + caps
    for sx in (-1, 1):
        x = sx * (width / 2 + 0.05)
        # wall plate, arm out to the rod, diagonal brace back to the wall
        parts.append(G.box((0.07, 0.02, 0.2), bev=0.004, mat='M_Iron').move(x, standoff - 0.01, -0.04))
        parts.append(kit.cylinder((x, standoff - 0.01, 0.0), (x, -0.02, 0.0), 0.011, 6, 'M_Iron'))
        parts.append(kit.cylinder((x, standoff - 0.01, -0.13), (x, 0.0, -0.012), 0.008, 6, 'M_Iron'))
        parts.append(G.lathe([(0, 0), (0.022, 0), (0.022, 0.025), (0, 0.025)], 8, 'M_Iron').rot(G.ry(math.pi / 2)).move(x - 0.012, 0.0, 0.0))
    for p_ in parts:
        if p_.sway is None:
            p_.sway = np.zeros(len(p_.co))
    return parts


def map_sheet(seed=18):
    import json
    u0, v0, u1, v1 = json.load(open('/home/claude/work/tex/T_Paper_atlas.json'))['regions']['survey_map']['uv']
    w, d = 0.42, 0.42 * (v1 - v0) / (u1 - u0)
    nu, nv = 7, 5
    Pp = []
    uv = []
    for j in range(nv):
        row = []
        ur = []
        for i in range(nu):
            s, t = i / (nu - 1), j / (nv - 1)
            z = 0.003 + 0.004 * abs(math.sin(s * math.pi * 3)) + 0.01 * (1 - abs(2 * s - 1)) ** 4 * 0
            row.append((-w / 2 + w * s, -d / 2 + d * t, z))
            ur.append((u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
        Pp.append(row)
        uv.append(ur)
    g = G.grid(np.array(Pp), uv=np.array(uv), mat='M_Paper', nmode='smooth', wear=0)
    return [g]


def lectern(seed=19):
    rng = random.Random(seed)
    parts = [kit.stone_block((0.5, 0.4, 0.9), rng, bev=0.04, seg=2).move(0, 0, 0.45),
             kit.stone_block((0.62, 0.5, 0.08), rng, bev=0.03, seg=2).rot(G.rx(-0.25)).move(0, 0, 0.95)]
    return parts


def stone_bench(seed=20, length=1.6):
    rng = random.Random(seed)
    return [kit.stone_block((length, 0.45, 0.12), rng, bev=0.03, seg=2).move(0, 0, 0.42),
            kit.stone_block((0.3, 0.36, 0.36), rng, bev=0.03, seg=2).move(-length / 2 + 0.25, 0, 0.18),
            kit.stone_block((0.3, 0.36, 0.36), rng, bev=0.03, seg=2).move(length / 2 - 0.25, 0, 0.18)]


def planter(seed=21, size=1.6, h=0.55):
    rng = random.Random(seed)
    parts = []
    for (dx, dy, sx, sy) in ((0, -size / 2, size, 0.22), (0, size / 2, size, 0.22), (-size / 2, 0, 0.22, size - 0.22), (size / 2, 0, 0.22, size - 0.22)):
        parts.append(kit.stone_block((sx, sy, h), rng, bev=0.03, seg=2, chip=0.4).move(dx, dy, h / 2))
    soil = G.box((size - 0.3, size - 0.3, 0.05), bev=0.0, mat='M_Ground').move(0, 0, h - 0.08)
    soil.uv = soil.uv * 0
    return parts, soil
