"""mechs.py — interactive mechanisms and pickup items (Part geometry + Spec definitions).

Every function returns Spec objects (see objspec.py) placed in world coordinates using layout.py.
Rotation conventions are expressed in BLENDER terms (right-handed, Z up). Unity converts them.
"""
import math, random, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
sys.path.insert(0, '/home/claude/work/blender/world')
import propgeo as G
import kit
import layout as L
from objspec import Spec

TAU = math.tau
CARVED = None


def carved_cell(name):
    global CARVED
    if CARVED is None:
        import json
        CARVED = json.load(open('/home/claude/work/tex/T_Carved_atlas.json'))['cells']
    return CARVED[name]['uv']


def paper_rect(name):
    import json
    return json.load(open('/home/claude/work/tex/T_Paper_atlas.json'))['regions'][name]['uv']


def remap_uv(part, rect, src=(0, 0, 1, 1)):
    u0, v0, u1, v1 = rect
    s0, t0, s1, t1 = src
    uv = part.uv.copy()
    uv[:, 0] = u0 + (uv[:, 0] - s0) / (s1 - s0) * (u1 - u0)
    uv[:, 1] = v0 + (uv[:, 1] - t0) / (t1 - t0) * (v1 - v0)
    part.uv = uv
    return part


def quad(p0, p1, p2, p3, uv, mat, nmode='flat'):
    co = np.array([p0, p1, p2, p3], float)
    return G.Part(co, [(0, 1, 2, 3)], uv, mat, nmode=nmode, wear=0)


# ============================================================================ generic bronze bits
def rivets_ring(c, normal, radius, n, r=0.018, mat='M_Bronze'):
    parts = []
    F = G.frame_z(normal)
    for i in range(n):
        a = TAU * i / n
        p = np.array(c) + F @ np.array([math.cos(a) * radius, math.sin(a) * radius, 0])
        parts.append(G.bolt(p, normal, r=r, h=r * 0.7, mat=mat))
    return parts


def square_plate_with_hole(c, normal, half, hole_r, thick, mat='M_Bronze', segs=32, xhint=(1, 0, 0)):
    """Flat square plate (side 2*half) with a round hole, extruded `thick` along normal."""
    F = G.frame_z(normal, xhint)
    outer = []
    inner = []
    for i in range(segs):
        a = TAU * i / segs + math.pi / 4
        d = np.array([math.cos(a), math.sin(a)])
        # project ray to square boundary
        t = half / max(abs(d[0]), abs(d[1]))
        outer.append(d * t)
        inner.append(d * hole_r)
    co = []
    for z in (0.0, thick):
        for p in outer:
            co.append((p[0], p[1], z))
        for p in inner:
            co.append((p[0], p[1], z))
    co = np.array(co)
    n = segs
    faces = []
    # front (z=thick): outer ring idx 2n.., inner 3n..
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i))   # top
        faces.append((i, n + i, n + j, j))                           # bottom
        faces.append((i, j, 2 * n + j, 2 * n + i))                   # outer side
        faces.append((n + i, 3 * n + i, 3 * n + j, n + j))           # inner side
    uv = []
    for f in faces:
        for k in f:
            uv.append((co[k][0] * 2, co[k][1] * 2 + co[k][2]))
    p = G.Part(co, faces, uv, mat, nmode='weighted', sharp=50, wear=1.0)
    p.xf(F, c)
    return p


def handwheel_parts(r=0.34, spokes=5, mat='M_Bronze'):
    """Handwheel in local coords: axis = +Z, centred at origin, front face toward +Z."""
    parts = []
    rim = G.tube([(r * math.cos(TAU * i / 36), r * math.sin(TAU * i / 36), 0) for i in range(36)], r * 0.085,
                 sides=10, mat=mat, closed=True, nmode='smooth', ell=(1.0, 1.25))
    parts.append(rim)
    for k in range(spokes):
        a = TAU * k / spokes
        p0 = (math.cos(a) * r * 0.16, math.sin(a) * r * 0.16, 0)
        p1 = (math.cos(a) * r * 0.95, math.sin(a) * r * 0.95, 0)
        sp = G.tube([p0, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, r * 0.03), p1], r * 0.045, sides=7, mat=mat,
                    nmode='smooth', cap=None)
        parts.append(sp)
    hub = G.lathe([(0, -r * 0.13), (r * 0.17, -r * 0.13), (r * 0.2, -r * 0.05), (r * 0.2, r * 0.07),
                   (r * 0.15, r * 0.14), (r * 0.06, r * 0.15), (0, r * 0.15)], 14, mat, nmode='smooth', sharp=60)
    parts.append(hub)
    # crank knob on rim
    kn = G.lathe([(0, 0), (r * 0.07, 0.0), (r * 0.08, r * 0.15), (r * 0.1, r * 0.3), (r * 0.06, r * 0.4), (0, r * 0.4)],
                 10, 'M_WoodDark', nmode='smooth')
    kn.move(r * 0.95, 0, r * 0.05)
    parts.append(kn)
    return parts


def orient(parts, axis, pos, xhint=(1, 0, 0)):
    F = G.frame_z(axis, xhint)
    for p in parts:
        p.xf(F, pos)
    return parts


# ============================================================================ gear geometry
def gear_parts(teeth, module, thick=0.075, bore=0.035, mat='M_Bronze', spokes=5, seed=0):
    """Spur gear in local coords: axis +Z, centred, faces at z=+-thick/2."""
    rng = random.Random(seed)
    rp = teeth * module / 2
    ra = rp + module
    rf = rp - 1.25 * module
    rim_in = rf - max(0.035, module * 1.6)
    n_per = 10
    pts = []
    for i in range(teeth):
        a0 = TAU * i / teeth
        da = TAU / teeth
        # tooth profile: root -> flank -> tip -> flank -> root
        prof = [(0.00, rf), (0.10, rf), (0.20, rp * 0.995), (0.29, ra - module * 0.08), (0.33, ra), (0.67, ra),
                (0.71, ra - module * 0.08), (0.80, rp * 0.995), (0.90, rf), (1.0, rf)]
        for t, rr in prof[:-1]:
            a = a0 + t * da
            pts.append((rr * math.cos(a), rr * math.sin(a)))
    pts = np.array(pts)
    N = len(pts)
    ch = min(0.008, thick * 0.12)

    def offset(poly, d):
        # move points toward centre radially by d (good enough for convex-ish star)
        r = np.linalg.norm(poly, axis=1, keepdims=True)
        return poly * (r - d) / r

    layers = [(-thick / 2, offset(pts, ch)), (-thick / 2 + ch, pts), (thick / 2 - ch, pts), (thick / 2, offset(pts, ch))]
    # inner rim circle with same count
    ang = np.arctan2(pts[:, 1], pts[:, 0])
    inner = np.stack([np.cos(ang) * rim_in, np.sin(ang) * rim_in], 1)
    co = []
    for z, poly in layers:
        for p in poly:
            co.append((p[0], p[1], z))
    for z in (-thick / 2, thick / 2):
        for p in inner:
            co.append((p[0], p[1], z))
    co = np.array(co)
    faces = []
    for l in range(3):
        for i in range(N):
            j = (i + 1) % N
            faces.append((l * N + i, l * N + j, (l + 1) * N + j, (l + 1) * N + i))
    base_in = 4 * N
    # front face ring (layer 3 -> inner top), back face ring (layer0 -> inner bottom)
    for i in range(N):
        j = (i + 1) % N
        faces.append((3 * N + i, 3 * N + j, base_in + N + j, base_in + N + i))
        faces.append((0 * N + j, 0 * N + i, base_in + i, base_in + j))
        faces.append((base_in + i, base_in + N + i, base_in + N + j, base_in + j))   # inner wall
    faces = [f[::-1] for f in faces]
    uv = []
    for f in faces:
        for k in f:
            uv.append((co[k][0] * 2 + co[k][2], co[k][1] * 2))
    parts = [G.Part(co, faces, uv, mat, nmode='weighted', sharp=40, wear=1.3)]
    parts[0].flip()
    # check winding by normal of first front face
    # hub
    hub_r = max(bore * 2.3, rp * 0.22)
    hub = G.lathe([(bore, -thick * 0.75), (hub_r, -thick * 0.75), (hub_r * 1.05, -thick * 0.6), (hub_r * 1.05, thick * 0.6),
                   (hub_r, thick * 0.75), (bore, thick * 0.75), (bore, -thick * 0.75)], 18, mat, nmode='smooth', sharp=55)
    parts.append(hub)
    # spokes / web
    if rim_in - hub_r > 0.05:
        for k in range(spokes):
            a = TAU * k / spokes + rng.uniform(-0.02, 0.02)
            d = np.array([math.cos(a), math.sin(a), 0])
            p0 = d * hub_r * 0.95
            p1 = d * (rim_in + 0.01)
            sp = G.beam(p0, p1, max(0.03, rp * 0.13), thick * 0.62, bev=0.008, mat=mat)
            parts.append(sp)
    return parts


# ============================================================================ GATE
def gate_dials():
    """Three rotating 5-face drums behind bronze-framed windows on the gate panel."""
    specs = []
    static = []
    g = L.GATE
    yface = L.SOUTH_WALL_Y - L.WALL_T / 2 - g['panel_size'][2]      # panel front plane (y)
    marks = ('mark_spiral', 'mark_eye', 'mark_dots')
    sym_cells = ('leaf', 'water', 'sun', 'mountain')
    Rc = 0.42
    ap = Rc * math.cos(math.pi / 5)
    side = 2 * Rc * math.sin(math.pi / 5)
    width = 0.5
    for i, x in enumerate(g['dials_x']):
        z = g['dial_z']
        centre = np.array([x, yface + ap + 0.005, z])
        parts = []
        # pentagon prism around X axis; face k normal direction at angle -90deg - k*72 in the (y,z) plane:
        # face 0 points toward -Y (front). rotating the drum by +k*72deg about +X brings face k to the front.
        verts = []
        for k in range(5):
            ang = math.radians(180 + 36 - 72 * k)          # face k normal at 180-72k deg in the (y,z) plane
            verts.append((math.cos(ang) * Rc, math.sin(ang) * Rc))     # (y, z) offsets
        for k in range(5):
            cells = marks[i] if k == 0 else sym_cells[k - 1]
            (yA, zA), (yB, zB) = verts[k], verts[(k + 1) % 5]
            # face spans from vertex k to k+1 ; corners in world
            p0 = centre + np.array([-width / 2, yA, zA])
            p1 = centre + np.array([width / 2, yA, zA])
            p2 = centre + np.array([width / 2, yB, zB])
            p3 = centre + np.array([-width / 2, yB, zB])
            u0, v0, u1, v1 = carved_cell(cells)
            cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
            hs = (u1 - u0) * 0.5 * 0.80
            # orientation: when face is at front, "up" on texture must be +Z. For face 0 at front,
            # vertex k (A) is the bottom edge?  A angle = -90-36 -> lower-front ; B = -90+36 -> upper-front
            q = quad(p0, p1, p2, p3, [(cu - hs, cv - hs), (cu + hs, cv - hs), (cu + hs, cv + hs), (cu - hs, cv + hs)],
                     'M_Carved')
            # ensure outward normal
            n = np.cross(p1 - p0, p3 - p0)
            mid = (p0 + p2) / 2
            if np.dot(n, mid - centre) < 0:
                q.flip()
            parts.append(q)
        # caps (pentagon ends) + rounded edges approximated by caps only
        for sx in (-1, 1):
            co = [centre + np.array([sx * width / 2, y, z]) for (y, z) in verts]
            f = tuple(range(5)) if sx > 0 else tuple(reversed(range(5)))
            cap = G.Part(np.array(co), [f], [(0.02 + 0.01 * k, 0.27) for k in range(5)], 'M_Carved', nmode='flat', wear=0)
            n = np.cross(co[1] - co[0], co[2] - co[0])
            if np.dot(n, np.array([sx, 0, 0])) < 0:
                cap.flip()
            parts.append(cap)
        # axle stub (hidden inside wall) bronze
        parts.append(kit.cylinder(centre + np.array([-width / 2 - 0.04, 0, 0]), centre + np.array([width / 2 + 0.04, 0, 0]),
                                  0.05, 10, 'M_Bronze'))
        drum = Spec(f'A_DialDrum{i}', parts, pivot=centre, axis=(1, 0, 0),
                    empties=[(f'A_DialDrum{i}_Front', tuple(centre + np.array([0, -1, 0])))])
        # bronze window frame: square plate with hole + ring + rivets  (static, but part of the interactable)
        front = np.array([x, yface, z])
        fr = []
        fr.append(square_plate_with_hole(front + np.array([0, -0.004, 0]), (0, -1, 0), 0.37, 0.30, 0.03))
        fr.append(kit.torus(front + np.array([0, -0.035, 0]), (0, -1, 0), 0.285, 0.03, seg=40, sides=10))
        for (rx_, rz_) in ((-0.31, -0.31), (0.31, -0.31), (0.31, 0.31), (-0.31, 0.31)):
            fr.append(G.bolt(front + np.array([rx_, -0.034, rz_]), (0, -1, 0), r=0.022))
        frame = Spec(f'I_Dial{i}', fr, pivot=front, children=[drum], ao_dist=0.2)
        specs.append(frame)
    return specs


def lever(name, pivot, wall_normal, seed=0, plate=(0.30, 0.52)):
    """Wall lever. wall_normal: direction pointing out of the wall toward the player.
    Rest: arm points up, tilted 20deg toward the player. Pull = +100deg about axis (see return)."""
    n = np.array(wall_normal, float)
    n /= np.linalg.norm(n)
    up = np.array([0, 0, 1.0])
    side = np.cross(up, n)               # horizontal along the wall
    piv = np.array(pivot, float)
    st = []
    # base plate (bronze, riveted) mounted on wall
    plate_c = piv - n * 0.12
    pl = G.box((plate[0], 0.035, plate[1]), bev=0.01, seg=2, mat='M_Bronze')
    F = np.stack([side, n, up], 1)
    pl.xf(F, plate_c)
    st.append(pl)
    for sx in (-1, 1):
        for sz in (-1, 1):
            st.append(G.bolt(plate_c + side * sx * plate[0] * 0.38 + up * sz * plate[1] * 0.42 + n * 0.018, n, r=0.016))
    # bearing lugs
    for sx in (-1, 1):
        lug = G.box((0.035, 0.1, 0.1), bev=0.008, seg=1, mat='M_Bronze')
        lug.xf(F, piv + side * sx * 0.07 - n * 0.06)
        st.append(lug)
    st.append(kit.cylinder(piv - side * 0.1, piv + side * 0.1, 0.022, 10, 'M_Iron'))
    # arm (moving)
    arm = []
    tilt = math.radians(20)
    d0 = up * math.cos(tilt) + n * math.sin(tilt)
    hubp = G.lathe([(0, -0.045), (0.05, -0.045), (0.055, 0.0), (0.05, 0.045), (0, 0.045)], 12, 'M_Bronze', nmode='smooth')
    hubp.xf(G.frame_z(side), piv)
    arm.append(hubp)
    shaft = G.tube([piv, piv + d0 * 0.38], 0.022, sides=9, mat='M_Bronze', cap='flat')
    arm.append(shaft)
    grip = G.lathe([(0, 0), (0.034, 0), (0.042, 0.03), (0.04, 0.16), (0.03, 0.2), (0, 0.205)], 10, 'M_WoodDark', nmode='smooth')
    grip.xf(G.frame_z(d0), piv + d0 * 0.36)
    arm.append(grip)
    for k in (0.33, 0.39):
        col = kit.torus(piv + d0 * k, d0, 0.028, 0.009, seg=14, sides=6)
        arm.append(col)
    # pull axis: rotating +100deg about `axis` must move the arm toward the player then down
    # rotation about side axis: R(side, +a) takes up -> up*cos + (side x up)*sin = n?  side x up = -(up x side)
    axis = side if np.dot(np.cross(side, up), n) > 0 else -side
    armspec = Spec(name + '_Arm', arm, pivot=piv, axis=tuple(axis))
    return Spec(name, st, pivot=piv, children=[armspec])


def gate_doors():
    g = L.GATE
    specs = []
    y = g['leaf_y']
    t = g['leaf_t']
    z0 = L.COURT + 0.02
    z1 = z0 + g['leaf_h']
    rng = random.Random(77)
    for side in (-1, 1):
        name = 'A_GateDoorL' if side < 0 else 'A_GateDoorR'
        hinge = np.array([side * g['open_half'], y, z0])
        parts = []
        x_in, x_out = side * g['open_half'], 0.0
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        # vertical planks
        nplank = 6
        w = (xb - xa) / nplank
        for k in range(nplank):
            cx = xa + w * (k + 0.5)
            pl = G.box((w - 0.012, t, g['leaf_h']), bev=0.012, mat='M_WoodDark', grain=2, rng=rng)
            pl.move(cx, y, (z0 + z1) / 2)
            parts.append(pl)
        # horizontal battens (back side) and bronze straps (front)
        for zz in (z0 + 0.45, z0 + 1.55, z0 + 3.1):
            st = G.box((xb - xa - 0.06, 0.02, 0.12), bev=0.006, mat='M_Bronze', rng=rng)
            st.move((xa + xb) / 2, y - t / 2 - 0.01, zz)
            parts.append(st)
            for k in range(6):
                parts.append(G.bolt((xa + 0.12 + k * (xb - xa - 0.24) / 5, y - t / 2 - 0.02, zz), (0, -1, 0), r=0.018))
            bt = G.box((xb - xa - 0.08, 0.05, 0.16), bev=0.01, mat='M_WoodDark', rng=rng)
            bt.move((xa + xb) / 2, y + t / 2 + 0.025, zz)
            parts.append(bt)
        # half sun emblem (bronze ring arc + rays) near centre edge
        cz = z0 + 2.25
        arc = []
        for k in range(17):
            a = -math.pi / 2 + math.pi * k / 16
            arc.append((0.42 * math.cos(a) * (-side) * -1 * side * side, y - t / 2 - 0.03, cz + 0.42 * math.sin(a)))
        pts = [(side * 0.0 + (-side) * 0 + (0.42 * math.cos(-math.pi / 2 + math.pi * k / 16)) * side * 1.0, y - t / 2 - 0.03,
                cz + 0.42 * math.sin(-math.pi / 2 + math.pi * k / 16)) for k in range(17)]
        parts.append(G.tube(pts, 0.03, sides=8, mat='M_Bronze', cap='flat'))
        pts2 = [(0.2 * math.cos(-math.pi / 2 + math.pi * k / 12) * side, y - t / 2 - 0.03,
                 cz + 0.2 * math.sin(-math.pi / 2 + math.pi * k / 12)) for k in range(13)]
        parts.append(G.tube(pts2, 0.022, sides=8, mat='M_Bronze', cap='flat'))
        for k in range(5):
            a = -math.pi / 2 + math.pi * (k + 0.5) / 5
            p0 = np.array([0.26 * math.cos(a) * side, y - t / 2 - 0.03, cz + 0.26 * math.sin(a)])
            p1 = np.array([0.36 * math.cos(a) * side, y - t / 2 - 0.03, cz + 0.36 * math.sin(a)])
            parts.append(G.tube([p0, p1], 0.018, sides=6, mat='M_Bronze', cap='flat'))
        # hinge straps
        for zz in (z0 + 0.6, z0 + 3.3):
            hs = G.box((0.7, 0.025, 0.09), bev=0.006, mat='M_Iron', rng=rng)
            hs.move(side * (g['open_half'] - 0.35), y - t / 2 - 0.013, zz)
            parts.append(hs)
            parts.append(kit.cylinder((side * g['open_half'], y, zz - 0.12), (side * g['open_half'], y, zz + 0.12), 0.035, 10, 'M_Iron'))
        # bolt staples on the front at lock height
        for xx in (side * 0.5, side * 1.2):
            stp = G.box((0.06, 0.06, 0.16), bev=0.01, mat='M_Bronze', rng=rng)
            stp.move(xx, y - t / 2 - 0.05, z0 + 1.2)
            parts.append(stp)
        ang = g['open_deg'] * (1 if side < 0 else -1)
        # (round 6) hinge on the leaf's back face, 9 cm in from the pylon: about the mid-plane the front straps swung 10 cm
        # into the pylon as the leaf opened
        piv = hinge + np.array([-side * (t / 2 + 0.02), t / 2 + 0.02, 0.0])
        specs.append(Spec(name, parts, pivot=tuple(piv), axis=(0, 0, 1),
                          empties=[(name + '_Open', tuple(piv))]))
        specs[-1].open_angle = ang
    # sliding bolt bar across both leaves (slides +X into the right pylon)
    bar = []
    y_b = y - t / 2 - 0.085
    bz = z0 + 1.2
    b = G.box((2.6, 0.06, 0.09), bev=0.012, seg=2, mat='M_Bronze', rng=rng)
    b.move(0.15, y_b, bz)
    bar.append(b)
    knob = G.lathe([(0, 0), (0.04, 0), (0.05, 0.05), (0.035, 0.09), (0, 0.1)], 10, 'M_Bronze', nmode='smooth')
    knob.xf(G.frame_z((0, -1, 0)), (-0.9, y_b - 0.03, bz))
    bar.append(knob)
    specs.append(Spec('A_GateBolt', bar, pivot=(0.15, y_b, bz), axis=(1, 0, 0)))
    return specs


# ============================================================================ MIRROR HALL
def mirror_unit(i):
    c = np.array(L.MIRROR_CENTERS[i])
    yaw0, tilt = L.mirror_yaw_and_tilt()[i]
    floor = L.MIRROR_FLOORS[i]
    ped_top = c[2] - 0.58
    rng = random.Random(300 + i)
    static = []
    # stone pedestal with carved sun panels (ref 0774)
    ph = ped_top - 0.1 - floor - 0.12
    blk = kit.stone_block((0.78, 0.78, ph), rng, bev=0.04, seg=2, chip=0.2)
    blk.move(c[0], c[1], floor + 0.12 + ph / 2)
    static.append(blk)
    cap = kit.stone_block((0.92, 0.92, 0.1), rng, bev=0.03, seg=2, chip=0.1)
    cap.move(c[0], c[1], ped_top - 0.05)
    static.append(cap)
    base = kit.stone_block((0.98, 0.98, 0.12), rng, bev=0.03, seg=2, chip=0.1)
    base.move(c[0], c[1], floor + 0.06)
    static.append(base)
    u0, v0, u1, v1 = carved_cell('sun')
    for k in range(4):
        a = k * math.pi / 2
        nrm = np.array([math.cos(a), math.sin(a), 0])
        tang = np.array([-math.sin(a), math.cos(a), 0])
        pc = np.array([c[0], c[1], floor + 0.12 + min(0.3, ph / 2)]) + nrm * 0.392
        hs = 0.22
        q = quad(pc - tang * hs - [0, 0, hs], pc + tang * hs - [0, 0, hs], pc + tang * hs + [0, 0, hs], pc - tang * hs + [0, 0, hs],
                 [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 'M_Carved')
        static.append(q)
    # bronze turntable collar (static ring)
    static.append(kit.torus((c[0], c[1], ped_top + 0.015), (0, 0, 1), 0.26, 0.025, seg=28, sides=8))
    # yoke + mirror (moving, rotate about vertical axis through c)
    mv = []
    turn = G.lathe([(0, 0), (0.24, 0), (0.25, 0.04), (0.2, 0.08), (0.08, 0.1), (0, 0.1)], 24, 'M_Bronze', nmode='smooth')
    turn.move(c[0], c[1], ped_top + 0.02)
    mv.append(turn)
    # local frame: mirror normal n (yaw0, tilt)
    yr, tr = math.radians(yaw0), math.radians(tilt)
    n = np.array([math.cos(yr) * math.cos(tr), math.sin(yr) * math.cos(tr), math.sin(tr)])
    hdir = np.array([math.cos(yr), math.sin(yr), 0])
    side = np.cross((0, 0, 1), hdir)
    # yoke arms from turntable up to trunnions at the mirror sides
    R_ = L.MIRROR_RADIUS
    for sx in (-1, 1):
        tp = c + side * sx * (R_ + 0.07)
        bp = np.array([c[0], c[1], ped_top + 0.09]) + side * sx * 0.16
        mv.append(G.tube([bp, bp + (tp - bp) * 0.5 + np.array([0, 0, -0.05]), tp], 0.03, sides=8, mat='M_Bronze', cap='round'))
        mv.append(kit.cylinder(tp - side * sx * 0.06, tp + side * sx * 0.02, 0.045, 12, 'M_Bronze'))
    # mirror frame torus + glass disc
    mv.append(kit.torus(tuple(c), n, R_ + 0.015, 0.045, seg=40, sides=10))
    gl = G.lathe([(0, 0), (R_, 0), (R_, 0.012), (0, 0.016)], 40, 'M_Mirror', nmode='smooth')
    gl.xf(G.frame_z(n), c - n * 0.006)
    mv.append(gl)
    back = G.lathe([(0, 0), (R_ * 0.98, 0), (R_ * 0.85, 0.05), (0.12, 0.07), (0, 0.075)], 32, 'M_Bronze', nmode='smooth')
    back.xf(G.frame_z(-n), c - n * 0.012)
    mv.append(back)
    yoke = Spec(f'A_MirrorYoke{i}', mv, pivot=tuple(c), axis=(0, 0, 1),
                empties=[(f'A_MirrorYoke{i}_N', tuple(c + n))])
    # lock pin (drops into collar when solved)
    pin = [kit.cylinder((0, 0, 0), (0, 0, 0.16), 0.02, 8, 'M_Bronze'),
           G.lathe([(0, 0.16), (0.035, 0.16), (0.04, 0.19), (0, 0.2)], 10, 'M_Bronze', nmode='smooth')]
    pp = np.array([c[0], c[1], ped_top]) + np.array([0.33, 0.33, 0.12]) * 0.9
    for p in pin:
        p.move(*pp)
    pinspec = Spec(f'A_MirrorPin{i}', pin, pivot=tuple(pp), axis=(0, 0, -1))
    return Spec(f'I_Mirror{i}', static, pivot=(c[0], c[1], floor), children=[yoke, pinspec], ao_dist=0.4)


def receiver():
    """Sun stele with the bronze sun disc, against the south wall of the hall, facing north (RECEIVER_N)."""
    r = np.array(L.RECEIVER)
    n = np.array(L.RECEIVER_N, float)
    rng = random.Random(41)
    st = []
    back = r - n * 0.2
    st.append(kit.stone_block((1.2, 0.3, 2.4), rng, bev=0.04, seg=2).move(back[0], back[1], L.HALL_FLOOR + 1.2))
    st.append(kit.stone_block((1.4, 0.38, 0.22), rng, bev=0.03, seg=2).move(back[0], back[1], L.HALL_FLOOR + 2.5))
    st.append(kit.stone_block((1.35, 0.4, 0.2), rng, bev=0.03, seg=2).move(back[0], back[1], L.HALL_FLOOR + 0.1))
    u0, v0, u1, v1 = carved_cell('sun_lock')
    disc = G.lathe([(0, 0), (0.33, 0), (0.34, 0.02), (0.33, 0.045), (0, 0.05)], 40, 'M_CarvedBronze', nmode='smooth')
    co_loops = np.array([disc.co[vi] for f in disc.faces for vi in f])
    disc.uv = np.stack([u0 + (u1 - u0) * (0.5 + co_loops[:, 0] / 0.72), v0 + (v1 - v0) * (0.5 + co_loops[:, 1] / 0.72)], 1)
    disc.xf(G.frame_z(n, (1, 0, 0)), r - n * 0.05)
    glow = Spec('A_ReceiverGlow', [disc], pivot=tuple(r))
    st += rivets_ring(tuple(r - n * 0.04), tuple(n), 0.42, 8, r=0.02)
    st.append(kit.torus(tuple(r - n * 0.03), tuple(n), 0.37, 0.03, seg=40, sides=8))
    return Spec('A_Receiver', st, pivot=tuple(r), children=[glow], empties=[('P_ReceiverTarget', tuple(r + n * 0.06))])


def shutter():
    sk = L.skylight_point()
    h = L.SKYLIGHT_HALF
    z = L.HALL['roof'] + L.HALL['roof_t'] + 0.02
    parts = []
    rng = random.Random(5)
    for k in range(6):
        w = (2 * h + 0.3) / 6
        x = sk[0] - h - 0.15 + w * (k + 0.5)
        parts.append(G.box((w - 0.01, 2 * h + 0.3, 0.06), bev=0.008, mat='M_WoodDark', grain=1, rng=rng).move(x, sk[1], z + 0.03))
    for yy in (sk[1] - h * 0.7, sk[1] + h * 0.7):
        parts.append(G.box((2 * h + 0.34, 0.1, 0.05), bev=0.008, mat='M_Wood', rng=rng).move(sk[0], yy, z + 0.085))
    parts.append(G.box((0.08, 0.08, 0.1), bev=0.01, mat='M_Bronze').move(sk[0] + h + 0.1, sk[1], z + 0.13))
    return Spec('A_Shutter', parts, pivot=(sk[0], sk[1], z), axis=(1, 0, 0),
                empties=[('P_Skylight', (sk[0], sk[1], L.HALL['roof'] + 0.05))])


# ============================================================================ WATERWORKS
def turntable(tt):
    cx, cy = tt['c']
    wl = tt['water']
    top = wl + 0.1
    base_top = wl - 0.22
    rng = random.Random(500 + tt['id'])
    h = L.TT_RADIUS
    static = []
    # pedestal drum
    ped = G.lathe([(0, 0), (0.55, 0), (0.58, 0.06), (0.52, 0.12), (0.5, base_top - L.TERRACE - 0.2), (0.56, base_top - L.TERRACE - 0.12),
                   (0.56, base_top - L.TERRACE - 0.06), (0, base_top - L.TERRACE - 0.06)], 24, 'M_Sandstone', nmode='smooth', sharp=55)
    ped.move(cx, cy, L.TERRACE)
    static.append(ped)
    # catch basin (square, low walls) — open drain grate
    bh = 0.36
    for (dx, dy, sx, sy) in ((0, -1.05, 2.25, 0.16), (0, 1.05, 2.25, 0.16), (-1.05, 0, 0.16, 1.95), (1.05, 0, 0.16, 1.95)):
        static.append(kit.stone_block((sx, sy, bh), rng, bev=0.03, seg=1, chip=0.3).move(cx + dx, cy + dy, L.TERRACE + bh / 2))
    # (bản 9b) the basin floor drains where the overflow lands: a small built drain under each overflow notch, the floor
    # flags fitted round it (the overflow used to pour onto a plain floor and vanish)
    drains = [d for d in L.DRAIN_PITS if d.get('tt') == tt['id']]
    pieces = [(cx - 1.0, cx + 1.0, cy - 1.0, cy + 1.0)]
    for d in drains:
        pieces = [q for p_ in pieces for q in kit._rect_minus(p_, L.DRAIN_RECTS[d['name']])]
        dp, _ = kit.drain_pit(d['c'][0], d['c'][1], d['top'], rng, half=d['half'], depth=d['depth'], out=d['out'],
                              frame=d['frame'], bars=d['bars'], mat='M_Sandstone')
        static.extend(dp)
    for (a0, a1, b0, b1) in pieces:
        if a1 - a0 > 0.01 and b1 - b0 > 0.01:
            static.append(G.box((a1 - a0, b1 - b0, 0.06), bev=0.0, mat='M_Sandstone').move((a0 + a1) / 2, (b0 + b1) / 2, L.TERRACE + 0.03))
    # rotor block with trough: a round drum (radius just under h) with circle-clipped walls, so the block clears the fixed
    # channel ends while it turns (the old square block swept its corners 6 cm into them at 45 deg)
    rot = []
    floor_z = wl - 0.2
    rr = h - 0.015
    circ = [(rr * math.cos(2 * math.pi * k / 40), rr * math.sin(2 * math.pi * k / 40)) for k in range(40)]
    rot.append(G.prism(circ, floor_z - base_top, bev=0.02, mat='M_Sandstone').move(cx, cy, base_top))
    cw = 0.25

    def clip(poly, nx, ny, d):            # keep the part with nx*x + ny*y <= d
        out = []
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            da, db = nx * a[0] + ny * a[1] - d, nx * b[0] + ny * b[1] - d
            if da <= 0:
                out.append(a)
            if da * db < 0:
                t = da / (da - db)
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        return out

    def wall(x0, x1, y0, y1):
        poly = list(circ)
        for (nx, ny, d) in ((1, 0, x1), (-1, 0, -x0), (0, 1, y1), (0, -1, -y0)):
            poly = clip(poly, nx, ny, d)
        return G.prism(poly, top - floor_z, bev=0.025, mat='M_Sandstone').move(cx, cy, floor_z)

    water = []
    if tt['piece'] == 'straight':        # base N-S
        rot.append(wall(-h, -cw, -h, h))
        rot.append(wall(cw, h, -h, h))
        water.append(('strip', [(cx, cy + h), (cx, cy - h)]))
    else:                                 # elbow base N-E
        rot.append(wall(-h, -cw, -h, h))
        rot.append(wall(-cw, h, -h, -cw))
        rot.append(wall(cw, h, cw, h))
        water.append(('strip', [(cx, cy + h), (cx, cy), (cx + h, cy)]))
    # bronze capstan handle on the large wall block (kept inside the drum's circle)
    hp = np.array([cx - 0.4, cy - 0.4, top])
    rot.append(G.lathe([(0, 0), (0.09, 0), (0.1, 0.03), (0.07, 0.06), (0.05, 0.2), (0.07, 0.24), (0, 0.25)], 14, 'M_Bronze', nmode='smooth').move(*hp))
    rot.append(G.tube([hp + [-0.2, 0, 0.17], hp + [0.2, 0, 0.17]], 0.022, sides=8, mat='M_Bronze', cap='round'))
    # direction arrows carved on top (use carved border cell as decoration) skipped; bronze rim band
    # (round 4) the rim band went: a fixed stone collar now hugs the drum instead
    # fixed collar (round 4): fills the corners between the round drum and the square ends of the fixed channels, so the
    # trough walls run on unbroken at every port; only a 1 cm running gap is left around the drum
    rc = h - 0.005
    yc = math.sqrt(rc * rc - cw * cw)
    a0, a1 = math.atan2(cw, yc), math.atan2(yc, cw)

    def arc(t0, t1, n):
        return [(rc * math.sin(t0 + (t1 - t0) * k / n), rc * math.cos(t0 + (t1 - t0) * k / n)) for k in range(n + 1)]
    hz = h - 0.003
    for (qx, qy) in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        poly = [(cw, hz), (hz, hz), (hz, cw)] + arc(a1, a0, 10)[0:]
        poly = [(qx * x, qy * y) for (x, y) in poly]
        static.append(G.prism(poly, top + 0.02 - (base_top - 0.1), bev=0.012, mat='M_Sandstone').move(cx, cy, base_top - 0.1))
    for k in range(4):                   # port floors under the gap between drum and channel end
        poly = [(-cw - 0.01, hz), (cw + 0.01, hz)] + arc(a0 + 0.02, -a0 - 0.02, 8)
        ang = k * math.pi / 2
        ca, sa = math.cos(ang), math.sin(ang)
        poly = [(x * ca - y * sa, x * sa + y * ca) for (x, y) in poly]
        static.append(G.prism(poly, (wl - 0.205) - (base_top - 0.1), bev=0.0, mat='M_Sandstone').move(cx, cy, base_top - 0.1))
    rotor = Spec(f'A_TurnRotor{tt["id"]}', rot, pivot=(cx, cy, top), axis=(0, 0, 1))
    rotor.water_paths = water
    # lock pin post
    pin = [kit.cylinder((0, 0, 0), (0, 0, 0.22), 0.025, 8, 'M_Bronze'),
           G.lathe([(0, 0.22), (0.045, 0.22), (0.05, 0.26), (0, 0.27)], 10, 'M_Bronze', nmode='smooth')]
    # the post stands in the basin corner farthest from the overflow drain(s)
    corners = [(sx_, sy_) for sx_ in (1, -1) for sy_ in (1, -1)]
    if drains:
        corners.sort(key=lambda c_: -min((cx + c_[0] * (h + 0.12) - d['c'][0]) ** 2 + (cy + c_[1] * (h + 0.12) - d['c'][1]) ** 2 for d in drains))
    pp = np.array([cx + corners[0][0] * (h + 0.12), cy + corners[0][1] * (h + 0.12), top + 0.05])
    # (bản 9b) the post stands on the floor of the catch basin (it used to start at the basin walls' height, in mid-air)
    post = kit.stone_block((0.18, 0.18, top + 0.05 - L.TERRACE - 0.06), rng, bev=0.02, seg=1).move(pp[0], pp[1], (top + 0.05 + L.TERRACE + 0.06) / 2)
    static.append(post)
    for p in pin:
        p.move(*pp)
    pinspec = Spec(f'A_TurnPin{tt["id"]}', pin, pivot=tuple(pp), axis=(0, 0, -1))
    return Spec(f'I_Turn{tt["id"]}', static, pivot=(cx, cy, L.TERRACE), children=[rotor, pinspec], ao_dist=0.5), rotor


def trough_parts(path, zs, width=0.5, depth=0.25, wall=0.12, mat='M_Sandstone', piers_to=None, seed=0, notch=None):
    """Fixed stone trough along a polyline (2D points) with water levels zs=(z_start, z_end).
    Bottom inner at water-0.18. Returns parts."""
    rng = random.Random(seed)
    P = [np.array(p, float) for p in path]
    lens = [np.linalg.norm(P[i + 1] - P[i]) for i in range(len(P) - 1)]
    tot = sum(lens)
    parts = []
    s = 0.0
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        d = (b - a) / lens[i]
        za = zs[0] + (zs[1] - zs[0]) * s / tot
        zb = zs[0] + (zs[1] - zs[0]) * (s + lens[i]) / tot
        s += lens[i]
        F = kit.frame_from_dir(d)
        # (round 5) corner joints: the OUTER wall and the floor of the upstream piece cover the corner square; the INNER
        # walls stop where they meet. Both walls used to run on past the corner, so the upstream piece's inner wall stood
        # right across the downstream channel (at F3's turn onto the wheel it dammed the lip), and the corner square was
        # built three times over.
        def cross2(u, v):
            return u[0] * v[1] - u[1] * v[0]
        turn0 = np.sign(cross2(P[i] - P[i - 1], d)) if i > 0 else 0.0
        turn1 = np.sign(cross2(d, P[i + 2] - P[i + 1])) if i < len(P) - 2 else 0.0
        hw, full = width / 2, width / 2 + wall
        zm = (za + zb) / 2
        floor_z = zm - 0.18
        tilt = math.atan2(za - zb, lens[i])
        Rt = G.ry(tilt)
        mid0 = (a + b) / 2

        def put(u0, u1, lat, size_yz, zc):
            blk = kit.stone_block((u1 - u0, size_yz[0], size_yz[1]), rng, bev=0.02, seg=1, chip=0.1, mat=mat)
            blk.move((u0 + u1) / 2 - lens[i] / 2, 0, 0)
            blk.rot(Rt)
            blk.xf(F, np.array([mid0[0], mid0[1], 0]) + F @ np.array([0, lat, 0]) + np.array([0, 0, zc]))
            parts.append(blk)

        for sx in (-1, 1):
            if turn0 == 0:
                e0 = 0.0
            else:
                e0 = -full if sx == turn0 else hw
            if turn1 == 0:
                e1 = 0.0
            else:
                e1 = -hw if sx == turn1 else full - 0.006
            u_a, u_b = -e0, lens[i] + e1
            if notch is not None and i == len(P) - 2 and (sx > 0) == (notch[2] > 0):
                # (round 4) overflow notch near the channel end: the wall drops to 1 cm under the water line for
                # notch[0]..notch[1] metres back from the end, so a closed turntable makes the water spill sideways here
                cuts = [(u_a, u_b - notch[1], depth + 0.1), (u_b - notch[1], u_b - notch[0], 0.22), (u_b - notch[0], u_b, depth + 0.1)]
            else:
                cuts = [(u_a, u_b, depth + 0.1)]
            for (u0, u1, hh) in cuts:
                put(u0, u1, sx * (hw + wall / 2), (wall, hh), floor_z + hh / 2 - 0.05)
        f0 = -full if turn0 != 0 else 0.0
        f1 = full - 0.006 if turn1 != 0 else 0.0
        put(-f0, lens[i] + f1, 0.0, (width + 2 * wall, 0.12), floor_z - 0.06)
        if piers_to is not None:
            n = max(1, int(lens[i] / 1.6))
            for k in range(n):
                t = (k + 0.5) / n
                pp = a + (b - a) * t
                zz = za + (zb - za) * t - 0.18 - 0.12
                base = piers_to(pp[0], pp[1]) if callable(piers_to) else piers_to
                if base is None or zz - base < 0.3:
                    continue
                pr = kit.stone_block((0.42, 0.42, zz - base), rng, bev=0.03, seg=1, chip=0.2, mat=mat)
                pr.move(pp[0], pp[1], (zz + base) / 2)
                parts.append(pr)
    return parts


def valve_and_sluice():
    v = L.VALVE
    sl = L.SLUICE
    rng = random.Random(91)
    st = []
    px, py = v['x'], v['y']
    st.append(kit.stone_block((0.5, 0.5, 0.95), rng, bev=0.04, seg=2).move(px, py, L.TERRACE + 0.475))
    st.append(kit.stone_block((0.62, 0.62, 0.1), rng, bev=0.03, seg=2).move(px, py, L.TERRACE + 1.0))
    wc = np.array([px, py - 0.34, v['wheel_z']])
    # bronze gearbox on top, spindle toward -y (square tip)
    st.append(G.box((0.3, 0.32, 0.26), bev=0.03, seg=2, mat='M_Bronze', rng=rng).move(px, py - 0.05, v['wheel_z']))
    st.append(kit.cylinder((px, py - 0.2, v['wheel_z']), (px, py - 0.3, v['wheel_z']), 0.05, 12, 'M_Bronze'))
    sq = G.box((0.045, 0.1, 0.045), bev=0.004, mat='M_Iron').move(px, py - 0.35, v['wheel_z'])
    st.append(sq)
    # vertical transmission rod up to the sluice frame
    rod_top = L.RESERVOIR['rim'] + 0.55
    st.append(kit.cylinder((px, py - 0.05, v['wheel_z'] + 0.13), (px, py - 0.05, rod_top), 0.03, 10, 'M_Iron'))
    st.append(kit.cylinder((px, py - 0.05, rod_top), (sl['x'] + 0.05, py - 0.05, rod_top), 0.03, 10, 'M_Iron'))
    st.append(G.box((0.16, 0.16, 0.16), bev=0.02, mat='M_Bronze').move(px, py - 0.05, rod_top))
    # sluice frame on reservoir wall
    fx, fy = sl['x'], L.RESERVOIR['y'][0]
    for sx in (-1, 1):
        st.append(G.box((0.08, 0.1, 1.1), bev=0.012, mat='M_Bronze').move(fx + sx * (sl['w'] / 2 + 0.05), fy - 0.06, L.RESERVOIR['rim'] + 0.0))
    st.append(G.box((sl['w'] + 0.22, 0.12, 0.1), bev=0.015, mat='M_Bronze').move(fx, fy - 0.06, L.RESERVOIR['rim'] + 0.55))
    st.append(G.box((0.2, 0.2, 0.2), bev=0.02, mat='M_Bronze').move(fx + 0.05, py - 0.05 if False else fy - 0.06, rod_top))
    gate = [G.box((sl['w'] + 0.04, 0.05, 0.55), bev=0.01, seg=2, mat='M_WoodDark', rng=rng).move(fx, fy - 0.06, L.RESERVOIR['water'] - 0.12),
            G.box((sl['w'] + 0.06, 0.06, 0.06), bev=0.01, mat='M_Bronze').move(fx, fy - 0.06, L.RESERVOIR['water'] + 0.17),
            kit.cylinder((fx, fy - 0.06, L.RESERVOIR['water'] + 0.17), (fx, fy - 0.06, L.RESERVOIR['rim'] + 0.5), 0.022, 8, 'M_Iron')]
    sluice = Spec('A_Sluice', gate, pivot=(fx, fy - 0.06, L.RESERVOIR['water']), axis=(0, 0, 1))
    wheel_installed = Spec('A_ValveWheel', [], pivot=tuple(wc), axis=(0, -1, 0), mesh_from='I_Handle',
                           rot_euler=(math.pi / 2, 0, 0))
    return Spec('I_Valve', st, pivot=(px, py, L.TERRACE), children=[wheel_installed, sluice],
                empties=[('P_ValveMount', tuple(wc))], ao_dist=0.4)


def waterwheel():
    W = L.WHEEL
    c = np.array([W['x'], W['y'], W['z']])
    r = W['r']
    wd = W['width']
    rng = random.Random(611)
    parts = []
    # two rims made of curved wooden segments (as a ring sweep) + iron bands
    for sx in (-1, 1):
        x = c[0] + sx * wd / 2
        ring = [(x, c[1] + r * math.cos(TAU * i / 48), c[2] + r * math.sin(TAU * i / 48)) for i in range(48)]
        parts.append(G.tube(ring, 0.06, sides=4, mat='M_Wood', closed=True, nmode='weighted', ell=(1.0, 1.6), phase=math.pi / 4))
        ring2 = [(x, c[1] + (r - 0.22) * math.cos(TAU * i / 40), c[2] + (r - 0.22) * math.sin(TAU * i / 40)) for i in range(40)]
        parts.append(G.tube(ring2, 0.045, sides=4, mat='M_Wood', closed=True, nmode='weighted', ell=(1.0, 1.4), phase=math.pi / 4))
        band = [(x + sx * 0.06, c[1] + (r + 0.0) * math.cos(TAU * i / 48), c[2] + (r + 0.0) * math.sin(TAU * i / 48)) for i in range(48)]
        parts.append(G.tube(band, 0.02, sides=6, mat='M_Iron', closed=True, nmode='smooth'))
        for k in range(8):
            a = TAU * k / 8 + 0.2
            d = np.array([0, math.cos(a), math.sin(a)])
            parts.append(G.beam(np.array([x, c[1], c[2]]) + d * 0.12, np.array([x, c[1], c[2]]) + d * (r - 0.05), 0.08, 0.1,
                                bev=0.012, mat='M_Wood', up=(1, 0, 0), rng=rng))
    # paddles / buckets
    n = W['paddles']
    for k in range(n):
        a = TAU * k / n
        d = np.array([0, math.cos(a), math.sin(a)])
        tdir = np.array([0, -math.sin(a), math.cos(a)])
        p0 = c + d * (r - 0.26)
        p1 = c + d * (r + 0.02)
        pad = G.box((wd + 0.02, 0.035, 0.3), bev=0.008, mat='M_Wood', rng=rng)
        F = np.stack([np.array([1, 0, 0]), tdir, d], 1)
        pad.xf(F, (p0 + p1) / 2)
        parts.append(pad)
        lip = G.box((wd + 0.02, 0.12, 0.03), bev=0.006, mat='M_Wood', rng=rng)
        lip.xf(F, p1 - d * 0.015 + tdir * 0.05)
        parts.append(lip)
    # hub + axle section
    parts.append(kit.cylinder(c - [wd / 2 + 0.15, 0, 0], c + [wd / 2 + 0.15, 0, 0], 0.17, 16, 'M_WoodDark'))
    for sx in (-1, 1):
        parts.append(kit.torus(tuple(c + [sx * (wd / 2 + 0.05), 0, 0]), (1, 0, 0), 0.17, 0.025, seg=20, sides=6, mat='M_Iron'))
    parts.append(kit.cylinder((W['axle_from'], c[1], c[2]), (W['axle_to'], c[1], c[2]), 0.06, 14, 'M_Iron'))
    return Spec('A_Wheel', parts, pivot=tuple(c), axis=(1, 0, 0), ao_dist=0.5)


def gears_and_board():
    """Two-stage change-gear board on the workshop east wall (lathe-style banjo):
    socket 0 on the water-wheel axle, socket 3 on the line shaft to the sanctuary (both fixed); sockets 1 and 2 share
    one stud that rides in the slot of the swinging banjo arm, so any pair of gears can be brought into mesh.
    Gears themselves are spawned by the runtime from the pickup meshes I_Gear0..5."""
    specs = []
    static = []
    rng = random.Random(733)
    x = L.GEAR_PLANE_X
    s0 = np.array(L.SOCKET0)
    s3 = np.array(L.SOCKET3)
    y0, y1, z0, z1 = 10.75, 14.45, 1.2, 3.75
    board = kit.stone_block((0.18, y1 - y0, z1 - z0), rng, bev=0.04, seg=2, chip=0.15)
    board.move(x + 0.36, (y0 + y1) / 2, (z0 + z1) / 2)
    static.append(board)
    for zz in (z0, z1):
        static.append(G.box((0.12, y1 - y0 + 0.16, 0.1), bev=0.015, mat='M_Bronze', rng=rng).move(x + 0.27, (y0 + y1) / 2, zz))
    for yy in (y0, y1):
        static.append(G.box((0.12, 0.1, z1 - z0 + 0.1), bev=0.015, mat='M_Bronze', rng=rng).move(x + 0.27, yy, (z0 + z1) / 2))
    # fixed bearings: wheel axle through the wall, output shaft bearing
    static.append(kit.cylinder(s0 + [0.27, 0, 0], s0 + [-0.06, 0, 0], 0.045, 14, 'M_Iron'))
    static.append(kit.torus(tuple(s0 + [0.25, 0, 0]), (1, 0, 0), 0.09, 0.025, seg=18, sides=6))
    static.append(kit.cylinder(s3 + [0.41, 0, 0], s3 + [-0.06, 0, 0], 0.04, 14, 'M_Iron'))
    static.append(kit.torus(tuple(s3 + [0.39, 0, 0]), (1, 0, 0), 0.085, 0.024, seg=18, sides=6))
    # engraved arc scale behind the banjo (aesthetic) and the socket rings with number plates
    for k in range(9):
        a = math.radians(70 + k * 12.5)
        p0 = s0 + np.array([0.262, math.cos(a) * 1.05, math.sin(a) * 1.05])
        p1 = s0 + np.array([0.262, math.cos(a) * 1.16, math.sin(a) * 1.16])
        static.append(G.tube([p0, p1], 0.008, sides=5, mat='M_Bronze', cap='flat'))
    # the banjo: bronze arm pivoting on the wheel axle, slotted; the carriage with the compound stud slides along it
    v = s3 - s0
    base_ang = math.atan2(v[2], v[1]) + math.radians(28)
    d = np.array([0.0, math.cos(base_ang), math.sin(base_ang)])
    side = np.cross(np.array([1.0, 0, 0]), d)
    arm = []
    for sx in (-1, 1):
        a0 = s0 + side * sx * 0.06 + np.array([0.19, 0, 0])
        arm.append(G.beam(a0 + d * 0.12, a0 + d * 1.32, 0.03, 0.035, bev=0.006, mat='M_Bronze', up=(1, 0, 0), rng=rng))
    arm.append(kit.torus(tuple(s0 + [0.19, 0, 0]), (1, 0, 0), 0.11, 0.03, seg=20, sides=6))
    arm.append(G.beam(s0 + [0.19, 0, 0] + d * 1.32 - side * 0.08, s0 + [0.19, 0, 0] + d * 1.32 + side * 0.08, 0.04, 0.04, bev=0.006,
                      mat='M_Bronze', up=(1, 0, 0), rng=rng))
    c0 = s0 + d * 0.72
    car = [G.box((0.12, 0.16, 0.16), bev=0.02, seg=2, mat='M_Bronze', rng=rng).move(c0[0] + 0.16, c0[1], c0[2]),
           kit.cylinder(c0 + [0.24, 0, 0], c0 + [-0.2, 0, 0], 0.034, 12, 'M_Iron'),
           G.lathe([(0, 0), (0.05, 0), (0.06, 0.02), (0.05, 0.04), (0, 0.04)], 12, 'M_Bronze', nmode='smooth').rot(G.ry(-math.pi / 2)).move(c0[0] + 0.25, c0[1], c0[2])]
    carriage = Spec('A_BanjoCarriage', car, pivot=tuple(c0), axis=tuple(d),
                    children=[Spec('I_Socket1', [], pivot=(x, c0[1], c0[2])), Spec('I_Socket2', [], pivot=(L.STAGE2_X, c0[1], c0[2]))])
    specs.append(Spec('A_Banjo', arm, pivot=tuple(s0), axis=(1, 0, 0), children=[carriage],
                      empties=[('A_Banjo_Dir', tuple(s0 + d))]))
    specs.append(Spec('I_Socket0', [], pivot=tuple(s0)))
    specs.append(Spec('I_Socket3', [], pivot=tuple(s3)))
    # line shaft from the output socket west to the sanctuary door
    ls = L.LINE_SHAFT
    sh = [kit.cylinder((s3[0] + 0.05, ls['y'], ls['z']), (ls['x_to'], ls['y'], ls['z']), 0.04, 12, 'M_Iron')]
    for k in range(9):
        xx = s3[0] - 1.2 - k * ((s3[0] - ls['x_to'] - 1.6) / 8)
        sh.append(kit.torus((xx, ls['y'], ls['z']), (1, 0, 0), 0.045, 0.014, seg=12, sides=6, mat='M_Bronze'))
    specs.append(Spec('A_LineShaft', sh, pivot=(s3[0], ls['y'], ls['z']), axis=(1, 0, 0)))
    # right-angle gearbox at the shaft's west end: carries the motion forward (-y) to the lock bar's pivot
    lb = L.LOCK_BAR
    gx0, gx1 = lb['pivot'][0] - 0.2, ls['x_to'] + 0.04
    gy0, gy1 = lb['pivot'][1] + 0.06, L.SANCT['walls_y'][0] - 0.02
    static.append(G.box((gx1 - gx0, gy1 - gy0, 0.36), bev=0.025, seg=2, mat='M_Bronze').move((gx0 + gx1) / 2, (gy0 + gy1) / 2, ls['z']))
    for yy in (gy0 + 0.08, gy1 - 0.1):
        static.append(G.box((gx1 - gx0 + 0.04, 0.05, 0.4), bev=0.01, mat='M_Iron').move((gx0 + gx1) / 2, yy, ls['z']))
    static.append(kit.cylinder((lb['pivot'][0], gy0 + 0.01, ls['z']), (lb['pivot'][0], lb['pivot'][1] - 0.01, ls['z']), 0.05, 12, 'M_Iron'))
    for k in range(7):
        xx = s3[0] - 0.8 - k * ((s3[0] - ls['x_to'] - 0.8) / 6.0)
        static.append(G.box((0.1, 0.12, 0.12), bev=0.015, mat='M_Bronze').move(xx, ls['y'], ls['z']))
        if xx < L.SANCT['walls_x'][1] + 0.5:
            static.append(G.box((0.08, 0.18, 0.06), bev=0.01, mat='M_Bronze').move(xx, (ls['y'] + L.SANCT['walls_y'][0]) / 2, ls['z']))
        else:
            static.append(G.box((0.06, 0.06, 4.2 - ls['z'] + L.COURT), bev=0.01, mat='M_Bronze').move(xx, ls['y'], (ls['z'] + 4.2 + L.COURT) / 2))
    return specs, static


def lock_bar():
    lb = L.LOCK_BAR
    p = np.array(lb['pivot'])
    rng = random.Random(14)
    parts = [G.box((lb['length'], 0.08, 0.11), bev=0.015, seg=2, mat='M_Bronze', rng=rng).move(p[0] - lb['length'] / 2 + 0.05, p[1] - 0.02, p[2])]
    # quadrant gear at the pivot meshing with the shaft pinion
    q = gear_parts(18, 0.035, thick=0.04, bore=0.03, spokes=3, seed=3)
    for part in q:
        part.xf(G.frame_z((0, 1, 0), (1, 0, 0)), p + [0, 0.02, 0])
    parts += q
    parts.append(G.lathe([(0, 0), (0.05, 0), (0.06, 0.05), (0, 0.06)], 10, 'M_Bronze', nmode='smooth').move(p[0] - lb['length'] + 0.1, p[1] - 0.07, p[2]))
    # pivot axis along y: lifting the west end = rotating about +Y by -80deg? +rotation about +Y takes +X toward -Z.
    # bar extends toward -X from pivot; we want it to rise (+Z): rotate about +Y by +80deg takes -X to +Z.
    # (round 5) two hooks on the pilasters' faces carry the bar while it is down (static)
    hooks = []
    for hx in lb['hooks_x']:
        yf = lb['pilaster_face_y']
        hooks.append(G.box((0.09, yf - (p[1] - 0.09) + 0.02, 0.035), bev=0.006, mat='M_Bronze', rng=rng).move(hx, (yf + p[1] - 0.09) / 2 + 0.01, p[2] - 0.075))
        hooks.append(G.box((0.09, 0.03, 0.12), bev=0.006, mat='M_Bronze', rng=rng).move(hx, p[1] - 0.085, p[2] - 0.03))
        hooks.append(G.box((0.12, 0.03, 0.2), bev=0.006, mat='M_Bronze', rng=rng).move(hx, yf - 0.01, p[2] - 0.06))
    return Spec('A_LockBar', parts, pivot=tuple(p), axis=(0, 1, 0)), Spec('PROP_LockBarHooks', hooks, pivot=(0.0, p[1], p[2]))


def sanct_doors():
    S = L.SANCT
    y = S['walls_y'][0] + 0.3
    t = 0.16
    z0 = L.PODIUM + 0.02
    h = S['door_top'] - z0 - 0.04
    rng = random.Random(88)
    specs = []
    for side in (-1, 1):
        name = 'A_SanctDoorL' if side < 0 else 'A_SanctDoorR'
        hinge = np.array([side * S['door_half'], y, z0])
        xa, xb = (min(side * S['door_half'], 0), max(side * S['door_half'], 0))
        parts = []
        for k in range(5):
            w = (xb - xa) / 5
            parts.append(G.box((w - 0.01, t, h), bev=0.014, mat='M_WoodDark', grain=2, rng=rng).move(xa + w * (k + 0.5), y, z0 + h / 2))
        for zz in (z0 + 0.5, z0 + 3.2):
            parts.append(G.box((xb - xa - 0.06, 0.02, 0.12), bev=0.006, mat='M_Bronze', rng=rng).move((xa + xb) / 2, y - t / 2 - 0.01, zz))
            for k in range(6):
                parts.append(G.bolt((xa + 0.12 + k * (xb - xa - 0.24) / 5, y - t / 2 - 0.02, zz), (0, -1, 0), r=0.018))
        # half of the bronze sun-and-moon disc (left leaf: the day half, right leaf: the night half)
        u0, v0, u1, v1 = carved_cell('sun_moon_lock')
        cz = z0 + 2.0
        rr = 0.62
        co = [(0, y - t / 2 - 0.02, cz)]
        segs = 16
        for k in range(segs + 1):
            a = -math.pi / 2 + math.pi * k / segs
            co.append((side * rr * math.cos(a), y - t / 2 - 0.02, cz + rr * math.sin(a)))
        faces = [(0, k + 1, k + 2) for k in range(segs)]
        if side > 0:
            faces = [f[::-1] for f in faces]
        cw = np.array(co)
        uv = []
        for f in faces:
            for vi in f:
                uv.append((u0 + (u1 - u0) * (0.5 + cw[vi][0] / (2 * rr * 1.04)), v0 + (v1 - v0) * (0.5 + (cw[vi][2] - cz) / (2 * rr * 1.04))))
        hd = G.Part(cw, faces, uv, 'M_CarvedBronze', nmode='flat', wear=0)
        f0 = faces[0]
        if np.cross(cw[f0[1]] - cw[f0[0]], cw[f0[2]] - cw[f0[0]])[1] > 0:   # must face the visitor (-y): Unity culls back faces
            hd.flip()
        parts.append(hd)
        # (round 5) the bar no longer rests on the leaves (it lies in front of the pilasters, on hooks): no staples here
        ang = 84.0 * (1 if side < 0 else -1)      # opened against the passage walls, not into them
        # (round 6) hinge on the leaf's inner face, 9 cm in from the jamb: about the leaf's mid-plane the hinge-side
        # corner swung 4 cm into the jamb/lintel corner
        sp = Spec(name, parts, pivot=(hinge[0] - side * (t / 2 + 0.01), hinge[1] + t / 2 + 0.01, hinge[2]), axis=(0, 0, 1))
        sp.open_angle = ang
        specs.append(sp)
    return specs


def final_valve(i=0):
    """Bronze main-valve wheel i (0 north, 1 middle, 2 south) on a pedestal by the sanctuary's east wall."""
    v = L.FINAL_VALVES[i]
    rng = random.Random(901 + i)
    st = []
    st.append(kit.stone_block((0.62, 0.62, 1.0), rng, bev=0.04, seg=2).move(v[0], v[1], L.PODIUM + 0.5))
    st.append(kit.stone_block((0.74, 0.74, 0.12), rng, bev=0.03, seg=2).move(v[0], v[1], L.PODIUM + 1.06))
    cell = ('leaf', 'water', 'sun')[i]
    u0, v0, u1, v1 = carved_cell(cell)
    pc = np.array([v[0] - 0.315, v[1], L.PODIUM + 0.52])
    st.append(quad(pc + [0, 0.22, -0.22], pc + [0, -0.22, -0.22], pc + [0, -0.22, 0.22], pc + [0, 0.22, 0.22],
                   [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 'M_Carved'))
    wc = np.array([v[0] - 0.42, v[1], L.PODIUM + 1.42])
    st.append(G.box((0.36, 0.36, 0.3), bev=0.03, seg=2, mat='M_Bronze', rng=rng).move(v[0] - 0.05, v[1], L.PODIUM + 1.27))
    st.append(kit.cylinder(wc + [0.1, 0, 0], wc + [0.38, 0, 0], 0.055, 12, 'M_Bronze'))
    st.append(kit.cylinder((v[0] - 0.05, v[1], L.PODIUM + 1.27), (L.SANCT['walls_x'][1] + 0.9, v[1], L.PODIUM + 1.27), 0.035, 10, 'M_Iron'))
    wheel = handwheel_parts(0.36 if i != 1 else 0.4)
    orient(wheel, (-1, 0, 0), wc, (0, 1, 0))
    wsp = Spec(f'A_FinalWheel{i}', wheel, pivot=tuple(wc), axis=(-1, 0, 0))
    return Spec(f'I_FinalValve{i}', st, pivot=(v[0], v[1], L.PODIUM), children=[wsp], ao_dist=0.4)


def regulator_gates():
    """Three weir gates on the regulator basin (east of the sanctuary), one per main valve."""
    R_ = L.REGULATOR
    cx, cy = R_['c']
    specs = []
    for i, dx in enumerate((-0.42, 0.0, 0.42)):
        rng = random.Random(77 + i)
        x = cx + dx
        # boards 0.28 wide so they slide clear of the stone piers (0.34 rubbed the pier between gates 1 and 2)
        gate = [G.box((0.28, 0.06, 0.5), bev=0.01, seg=2, mat='M_WoodDark', rng=rng).move(x, cy - R_['half'] + 0.05, R_['water'] - 0.05),
                G.box((0.28, 0.08, 0.06), bev=0.01, mat='M_Bronze').move(x, cy - R_['half'] + 0.05, R_['water'] + 0.22),
                kit.cylinder((x, cy - R_['half'] + 0.05, R_['water'] + 0.22), (x, cy - R_['half'] + 0.05, L.PODIUM + 1.1), 0.02, 8, 'M_Iron')]
        specs.append(Spec(f'A_Regulator{i}', gate, pivot=(x, cy - R_['half'] + 0.05, R_['water']), axis=(0, 0, 1)))
    return specs


# ============================================================================ ITEMS
def disc_item():
    """Stone disc: radius 0.13, thickness 0.04, front (aster) faces +Z, back (clue) faces -Z."""
    r0 = 0.13
    th = 0.04
    n = 64
    rng = random.Random(1234)
    rad = []
    for i in range(n):
        a = TAU * i / n
        rr = r0 * (1 + 0.012 * math.sin(3 * a + 0.8) + 0.008 * math.sin(7 * a))
        rr -= r0 * 0.06 * math.exp(-((math.degrees(a) - 53) / 9) ** 2)
        rr -= r0 * 0.04 * math.exp(-((math.degrees(a) - 212) / 6) ** 2)
        rad.append(rr)
    layers = [(-th / 2, 0.93), (-th / 2 + 0.007, 1.0), (th / 2 - 0.007, 1.0), (th / 2, 0.93)]
    co = []
    for z, k in layers:
        for i in range(n):
            a = TAU * i / n
            co.append((math.cos(a) * rad[i] * k, math.sin(a) * rad[i] * k, z))
    co.append((0, 0, th / 2))
    co.append((0, 0, -th / 2))
    co = np.array(co)
    faces = []
    uv = []
    fu0, fv0, fu1, fv1 = carved_cell('disc_front')
    bu0, bv0, bu1, bv1 = carved_cell('disc_back')
    s = 0.5 / (r0 * 1.04)
    for l in range(3):
        for i in range(n):
            j = (i + 1) % n
            f = (l * n + i, l * n + j, (l + 1) * n + j, (l + 1) * n + i)
            faces.append(f)
            for vi in f:
                a = math.atan2(co[vi][1], co[vi][0])
                uv.append((fu0 + 0.01 + 0.03 * (a / TAU + 0.5), fv0 + 0.01 + 0.08 * (co[vi][2] / th + 0.5)))
    top = 4 * n
    bot = 4 * n + 1
    for i in range(n):
        j = (i + 1) % n
        f = (3 * n + i, 3 * n + j, top)
        faces.append(f)
        for vi in f:
            uv.append((fu0 + (fu1 - fu0) * (0.5 + co[vi][0] * s), fv0 + (fv1 - fv0) * (0.5 + co[vi][1] * s)))
        f = (j, i, bot)
        faces.append(f)
        for vi in f:
            # back face seen from -Z: mirror x so the text reads correctly
            uv.append((bu0 + (bu1 - bu0) * (0.5 - co[vi][0] * s), bv0 + (bv1 - bv0) * (0.5 + co[vi][1] * s)))
    p = G.Part(co, faces, uv, 'M_Carved', nmode='weighted', sharp=45, wear=1.4)
    return [p]


def handle_item():
    return handwheel_parts(L.VALVE['wheel_r'])      # axis +Z


def journal_item():
    rng = random.Random(3)
    parts = []
    w, d, h = 0.16, 0.22, 0.035
    cov = G.box((w, d, 0.006), bev=0.002, mat='M_Paper', rng=rng)
    u0, v0, u1, v1 = paper_rect('journal_cover')
    co = cov.co
    k = 0
    uv = cov.uv.copy()
    for f in cov.faces:
        for vi in f:
            uv[k] = (u0 + (u1 - u0) * (0.5 + co[vi][0] / w), v0 + (v1 - v0) * (0.5 + co[vi][1] / d))
            k += 1
    cov.uv = uv
    parts.append(cov.move(0, 0, h - 0.003))
    back = G.box((w, d, 0.006), bev=0.002, mat='M_Leather', rng=rng).move(0, 0, 0.003)
    parts.append(back)
    pages = G.box((w - 0.01, d - 0.012, h - 0.012), bev=0.002, mat='M_Paper', rng=rng).move(0.004, 0, h / 2)
    pu0, pv0, pu1, pv1 = paper_rect('parchment_card')
    pages.uv = np.full_like(pages.uv, ((pu0 + pu1) / 2, pv0 + 0.02))
    parts.append(pages)
    spine = G.lathe([(0, 0), (h / 2, 0), (h / 2, d), (0, d)], 10, 'M_Leather', uv='along')
    spine.rot(G.rx(-math.pi / 2)).move(-w / 2, d / 2, h / 2)
    parts.append(spine)
    strap = G.box((0.02, d + 0.004, h + 0.004), bev=0.003, mat='M_Leather', rng=rng).move(w * 0.3, 0, h / 2)
    parts.append(strap)
    return parts


def flashlight_item():
    parts = []
    L_ = 0.24
    body = G.lathe([(0, 0), (0.019, 0), (0.02, 0.01), (0.02, 0.15), (0.024, 0.17), (0.031, 0.2), (0.031, 0.235), (0.027, 0.24), (0, 0.24)],
                   16, 'M_Iron', nmode='smooth', sharp=50)
    parts.append(body)
    bez = G.lathe([(0.026, 0.2), (0.034, 0.2), (0.035, 0.24), (0.028, 0.243), (0.026, 0.2)], 16, 'M_Bronze', nmode='smooth')
    parts.append(bez)
    cap = G.lathe([(0, -0.004), (0.021, -0.004), (0.022, 0.02), (0.02, 0.02)], 16, 'M_Bronze', nmode='smooth')
    parts.append(cap)
    lens = G.lathe([(0, 0.239), (0.027, 0.239), (0, 0.242)], 16, 'M_Glass', nmode='smooth')
    parts.append(lens)
    sw = G.box((0.012, 0.02, 0.03), bev=0.003, mat='M_Bronze').move(0, 0.021, 0.13)
    parts.append(sw)
    for z in (0.05, 0.075, 0.1):
        parts.append(kit.torus((0, 0, z), (0, 0, 1), 0.0205, 0.0025, seg=16, sides=5, mat='M_Bronze'))
    # lie along +X on the table: rotate
    for p in parts:
        p.rot(G.ry(math.pi / 2))
        p.move(-0.12, 0, 0.035)
    return parts


def note_item(region, seed):
    rng = random.Random(seed)
    u0, v0, u1, v1 = paper_rect(region)
    w, d = 0.15, 0.2
    P = []
    for j in range(6):
        row = []
        for i in range(5):
            x = -w / 2 + w * i / 4
            y = -d / 2 + d * j / 5
            z = 0.002 + 0.006 * math.sin(i / 4 * math.pi) * 0.5 + 0.004 * (j / 5) ** 2
            row.append((x, y, z))
        P.append(row)
    uv = np.array([[(u0 + (u1 - u0) * i / 4, v0 + (v1 - v0) * j / 5) for i in range(5)] for j in range(6)])
    g = G.grid(P, uv=uv, mat='M_Paper', nmode='smooth', wear=0)
    under = g.copy()
    under.flip()
    under.move(0, 0, -0.0015)
    return [g, under]


def gear_item(i):
    """Gear i of the six (12, 16, 20, 24, 28, 32 teeth). Its tooth count is engraved in Aster digits (runtime G_ anchors)."""
    t = L.GEAR_TEETH6[i]
    return gear_parts(t, L.GEAR_MODULE, thick=0.07 if t >= 24 else 0.062, bore=0.034, seed=40 + i,
                      spokes=(0, 0, 4, 5, 5, 6)[i])


def side_gate():
    sg = L.SIDE_GATE
    x = L.COURT_EAST_WALL_X
    z0 = L.COURT + 0.02
    h = sg['height'] - 0.06
    rng = random.Random(1717)
    specs = []
    for side in (-1, 1):            # -1 = south leaf, +1 = north leaf
        name = 'A_SideGateS' if side < 0 else 'A_SideGateN'
        hy = sg['y'] + side * sg['half']
        # pivot on the court-side face, 3 cm inside the opening: about the wall's centre line the leaf's hinge corner swung
        # 11 cm into the jamb masonry when opened
        hinge = np.array([x - 0.14, hy - side * 0.03, z0])
        ya, yb = sorted((hy, sg['y']))
        parts = []
        n = 5
        w = (yb - ya) / n
        for k in range(n):
            parts.append(G.box((0.1, w - 0.012, h), bev=0.012, mat='M_Wood', grain=2, rng=rng).move(x, ya + w * (k + 0.5), z0 + h / 2))
        for zz in (z0 + 0.35, z0 + h - 0.35):
            parts.append(G.box((0.06, yb - ya - 0.05, 0.14), bev=0.01, mat='M_WoodDark', rng=rng).move(x - 0.08, (ya + yb) / 2, zz))
        parts.append(G.beam((x - 0.08, ya + 0.1, z0 + 0.45), (x - 0.08, yb - 0.1, z0 + h - 0.45), 0.12, 0.05, bev=0.008, mat='M_WoodDark',
                            up=(-1, 0, 0), rng=rng))
        # half bronze sun on the courtyard side
        cz = z0 + h * 0.62
        pts = [(x - 0.07, sg['y'] + side * 0.3 * math.cos(a) * 1.0 * -1 * -1 if False else sg['y'] - side * 0.0 + (0.3 * math.cos(a)) * (-side) * -1,
                cz + 0.3 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 13)]
        pts = [(x - 0.07, sg['y'] + side * 0.3 * math.cos(a), cz + 0.3 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 13)]
        parts.append(G.tube(pts, 0.025, sides=7, mat='M_Bronze', cap='flat'))
        for a in np.linspace(-math.pi / 2 + 0.3, math.pi / 2 - 0.3, 4):
            p0 = np.array([x - 0.07, sg['y'] + side * 0.36 * math.cos(a), cz + 0.36 * math.sin(a)])
            p1 = np.array([x - 0.07, sg['y'] + side * 0.5 * math.cos(a), cz + 0.5 * math.sin(a)])
            parts.append(G.tube([p0, p1], 0.018, sides=6, mat='M_Bronze', cap='flat'))
        for zz in (z0 + 0.5, z0 + h - 0.5):
            parts.append(kit.cylinder((hinge[0], hinge[1], zz - 0.1), (hinge[0], hinge[1], zz + 0.1), 0.03, 8, 'M_Iron'))
        sp = Spec(name, parts, pivot=tuple(hinge), axis=(0, 0, 1))
        # the leaves swing back into the courtyard (west), flat against the jambs; swinging east they ran into the stairs
        sp.open_angle = 88.0 if side < 0 else -88.0
        specs.append(sp)
    return specs
