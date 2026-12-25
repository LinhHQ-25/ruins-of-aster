"""water.py — water surface meshes. Each returns a Spec with Parts using water materials.

Water vertex colour (Col): R = position along the flow 0..1 (fill front), G = foam, B = depth 0..1, A = edge alpha.
UV0: U across 0..1, V along the flow in metres (scrolling).
"""
import math, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
sys.path.insert(0, '/home/claude/work/blender/world')
import propgeo as G
import layout as L
from objspec import Spec

TAU = math.tau


class WPart(G.Part):
    pass


def _part(co, faces, uv, col, mat):
    p = G.Part(co, faces, uv, mat, nmode='smooth', wear=0, ao=False)
    p.water_col = np.asarray(col, float)
    return p


def strip(path3, width, mat='M_WaterFlow', foam_ends=(0.0, 0.0), seg_len=0.35, edge=0.12, depth=0.45):
    """Ribbon along a 3D polyline (horizontal width). Corners are mitred (round 5: the ribbon used to pinch to 70 % of its
    width at a right-angle corner, leaving dry triangles in the elbow of a turntable)."""
    P = [np.array(p, float) for p in path3]
    pts = [P[0]]
    corner = {}
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        n = max(1, int(np.linalg.norm(b - a) / seg_len))
        for k in range(1, n + 1):
            pts.append(a + (b - a) * k / n)
        if i < len(P) - 2:
            corner[len(pts) - 1] = i + 1
    pts = np.array(pts)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    tot = s[-1] if s[-1] > 0 else 1
    co = []
    col = []
    uvv = []
    nu = 4
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        t[2] = 0
        t /= max(np.linalg.norm(t), 1e-6)
        side = np.array([-t[1], t[0], 0])
        if i in corner:
            j = corner[i]
            t1 = P[j] - P[j - 1]
            t1[2] = 0
            t1 /= max(np.linalg.norm(t1), 1e-6)
            side = side / max(0.3, float(np.dot(side, np.array([-t1[1], t1[0], 0]))))
        for j in range(nu):
            u = j / (nu - 1)
            co.append(p + side * (u - 0.5) * width)
            f = s[i] / tot
            foam = max(foam_ends[0] * max(0, 1 - s[i] / 0.6), foam_ends[1] * max(0, 1 - (tot - s[i]) / 0.6))
            ea = min(1.0, min(u, 1 - u) / edge) if edge > 0 else 1.0
            col.append((f, foam, depth, 0.55 + 0.45 * ea))
            uvv.append((u, s[i]))
    faces = []
    uv = []
    cl = []
    for i in range(len(pts) - 1):
        for j in range(nu - 1):
            a = i * nu + j
            f = (a, a + 1, a + nu + 1, a + nu)
            faces.append(f)
            for vi in f:
                uv.append(uvv[vi])
    co = np.array(co)
    p = _part(co, faces, uv, col, mat)
    # make normals point up
    n = np.cross(co[faces[0][1]] - co[faces[0][0]], co[faces[0][3]] - co[faces[0][0]])
    if n[2] < 0:
        p.flip()
    return p


def sheet(top_pts, bottom_pts, mat='M_WaterFall', rows=8, foam_bottom=1.0, bulge=0.0, facing=None, arc=False, soft=0.34, loop=False):
    """Falling sheet between a top polyline and bottom polyline (same point count). V grows downstream (metres), like the
    channels, so the shader's streaks run down the sheet. arc=True: a free jet leaving a spout horizontally (the horizontal
    offset grows linearly, the drop with the square), instead of a straight slope."""
    T = np.array(top_pts, float)
    B = np.array(bottom_pts, float)
    nu = len(T)
    co = []
    col = []
    uvv = []
    h = float(np.mean(np.linalg.norm(T - B, axis=1)))
    for r in range(rows):
        t = r / (rows - 1)
        k = t * t                       # accelerate (falls)
        for j in range(nu):
            d = B[j] - T[j]
            if arc:
                p = T[j] + np.array([d[0] * t, d[1] * t, d[2] * t * t])
            else:
                p = T[j] + d * t
            if bulge:
                p = p + np.array([0, 0, 0]) + (facing if facing is not None else np.zeros(3)) * bulge * math.sin(math.pi * t) * 0.5
            co.append(p)
            # (round 4) the sides feather out (soft, ragged edges in the shader) instead of ending as the hard edge of a pane;
            # a closed loop (a round jet) has no sides
            if loop:
                ea = 1.0
            else:
                e = min(j, nu - 1 - j) / max(1e-6, (nu - 1) * soft)
                e = min(1.0, e)
                ea = 0.12 + 0.88 * e * e * (3 - 2 * e)
            col.append((t, foam_bottom * max(0.0, (t - 0.7) / 0.3) + 0.25 * (1 - min(1, t * 4)), 0.2, ea))
            uvv.append((j / (nu - 1), h * t))
    faces = []
    uv = []
    for r in range(rows - 1):
        for j in range(nu - 1):
            a = r * nu + j
            f = (a, a + 1, a + nu + 1, a + nu)
            faces.append(f)
            for vi in f:
                uv.append(uvv[vi])
    return _part(np.array(co), faces, uv, col, mat)


def rect(x0, x1, y0, y1, z, mat='M_Water', n=8, foam_at=None, depth=0.6):
    co = []
    col = []
    uvv = []
    for j in range(n + 1):
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            y = y0 + (y1 - y0) * j / n
            co.append((x, y, z))
            ed = min(i, n - i, j, n - j) / (n / 2)
            foam = 0.0
            if foam_at is not None:
                d = math.hypot(x - foam_at[0], y - foam_at[1])
                foam = max(0.0, 1 - d / foam_at[2])
            col.append((1.0, max(foam, 0.35 * max(0, 1 - ed * 6)), depth * min(1, ed * 3), 1.0))
            uvv.append((x, y))
    faces = []
    uv = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            f = (a, a + 1, a + n + 2, a + n + 1)
            faces.append(f)
            for vi in f:
                uv.append(uvv[vi])
    return _part(np.array(co), faces, uv, col, mat)


def channel_specs():
    specs = []
    T = L.TERRACE
    chz = {c['id']: c for c in L.CHANNELS}
    for cid, c in chz.items():
        path3 = []
        tot = sum(np.linalg.norm(np.array(c['path'][i + 1]) - np.array(c['path'][i])) for i in range(len(c['path']) - 1))
        s = 0
        for i, p in enumerate(c['path']):
            if i > 0:
                s += np.linalg.norm(np.array(p) - np.array(c['path'][i - 1]))
            path3.append((p[0], p[1], c['z'][0] + (c['z'][1] - c['z'][0]) * s / tot))
        specs.append(Spec(f'W_{cid}', [strip(path3, 0.48)], pivot=path3[0], ao=False))
    # spills at channel ends (closed turntable side): fall into the turntable catch basin
    # (round 4) a shut turntable makes the water pour sideways out of the overflow notch in the channel's left wall, an arc
    # into the catch basin (the old sheet hung from the channel end and fell straight through the channel floor)
    n0, n1, sgn = L.SPILL_NOTCH
    for cid in L.SPILL_CHANNELS:
        c = chz[cid]
        end = np.array(c['path'][-1], float)
        prev = np.array(c['path'][-2], float)
        d = (end - prev) / np.linalg.norm(end - prev)
        side = np.array([-d[1], d[0]]) * sgn
        z = c['z'][1]
        top = []
        bot = []
        for k in range(6):
            s_ = n0 + 0.015 + (n1 - n0 - 0.03) * k / 5
            pt = end - d * s_ + side * 0.38
            top.append((pt[0], pt[1], z - 0.012))
            # (bản 9b) it lands on the grille of the small drain in the basin floor under the notch
            dc = np.array([dd_['c'] for dd_ in L.DRAIN_PITS if dd_['name'] == 'S' + cid][0], float)
            pb = dc - d * ((k / 5 - 0.5) * 0.2) + side * 0.03
            bot.append((pb[0], pb[1], T + 0.045))
        # thin film over the notch sill, joining the channel water to the falling sheet
        q = [end - d * (n0 + 0.012) + side * 0.21, end - d * (n1 - 0.012) + side * 0.21, end - d * (n1 - 0.012) + side * 0.385,
             end - d * (n0 + 0.012) + side * 0.385]
        lco = np.array([(p_[0], p_[1], z - 0.004 - 0.008 * (k_ >= 2)) for k_, p_ in enumerate(q)])
        lcol = [(0.0, 0.3, 0.1, 0.7), (0.0, 0.3, 0.1, 0.7), (0.02, 0.45, 0.1, 0.9), (0.02, 0.45, 0.1, 0.9)]
        lip = _part(lco, [(0, 1, 2, 3)], [(0, 0), (0, 0.22), (1, 0.22), (1, 0)], lcol, 'M_WaterFall')
        if np.cross(lco[1] - lco[0], lco[3] - lco[0])[2] < 0:
            lip.flip()
        specs.append(Spec(f'W_Spill{cid}', [sheet(top, bot, rows=9, arc=True), lip], pivot=(end[0], end[1], z), ao=False))
    for cid, pos in L.DRAINS.items():
        c = chz[cid]
        end = np.array(c['path'][-1], float)
        prev = np.array(c['path'][-2], float)
        d = (end - prev) / np.linalg.norm(end - prev)
        side = np.array([-d[1], d[0]])
        z = c['z'][1]
        # (round 4) a free arc off the channel lip into the grate (it was a flat slanted pane)
        dd = float(np.dot(np.array(pos, float) - end, d))
        top = [((end + d * 0.01 + side * u)[0], (end + d * 0.01 + side * u)[1], z - 0.015) for u in np.linspace(-0.22, 0.22, 6)]
        bot = [((end + d * dd + side * u * 1.15)[0], (end + d * dd + side * u * 1.15)[1], T - 0.04) for u in np.linspace(-0.22, 0.22, 6)]
        specs.append(Spec(f'W_Spill{cid}', [sheet(top, bot, rows=10, arc=True)], pivot=(end[0], end[1], z), ao=False))
    return specs


def rotor_water(rotor_spec, tt):
    """Water inside a turntable trough (child of the rotor)."""
    out = []
    for kind, path in rotor_spec.water_paths:
        p3 = [(x, y, tt['water']) for x, y in path]
        out.append(strip(p3, 0.48, seg_len=0.2))
    return Spec(f'W_T{tt["id"]}', out, pivot=(tt['c'][0], tt['c'][1], tt['water']), ao=False)


def wheel_and_return_specs():
    specs = []
    W = L.WHEEL
    f3 = [c for c in L.CHANNELS if c['id'] == 'F3'][0]
    end = f3['path'][-1]
    z = f3['z'][1]
    # (round 5) the water now reads as it works: (1) a jet off the F3 lip, across the full trough width, falling into the
    # buckets on the wheel's upper south side (it ends inside the bucket ring, hidden by the paddles); (2) the loaded buckets
    # tip out lower down the descending side: three short streams drop from the bucket ring into the pit. The old W_Chute was
    # a band wrapped round the outside of the rim, which the paddles cut through as they turned.
    cx, cy, cz, r = W['x'], W['y'], W['z'], W['r']
    yl = end[1] + 0.3
    zl = cz + math.sqrt(max(0.0, (r - 0.12) ** 2 - (yl - cy) ** 2))
    top = [(cx + u, end[1] + 0.015, z - 0.015) for u in np.linspace(-0.22, 0.22, 7)]
    bot = [(cx + u * 1.1, yl, zl) for u in np.linspace(-0.22, 0.22, 7)]
    jet = sheet(top, bot, rows=8, arc=True)
    jet.water_col[:, 0] *= 0.55
    parts = [jet]
    ys = cy - (r - 0.02) * math.cos(math.radians(40))
    zs = cz - (r - 0.02) * math.sin(math.radians(40))
    ang = [TAU * k / 10 for k in range(11)]
    for k, dx in enumerate((-0.26, 0.02, 0.27)):
        z0 = zs + 0.05 * (k - 1)
        tp_ = [(cx + dx + 0.04 * math.cos(a), ys - 0.03 + 0.04 * math.sin(a), z0) for a in ang]
        bt_ = [(cx + dx + 0.07 * math.cos(a), ys - 0.1 + 0.07 * math.sin(a), L.PIT['water'] - 0.05) for a in ang]
        st = sheet(tp_, bt_, rows=5, loop=True)
        st.water_col[:, 0] = 0.55 + 0.45 * st.water_col[:, 0]
        parts.append(st)
    specs.append(Spec('W_Chute', parts, pivot=(cx, end[1], z), ao=False))
    P = L.PIT
    specs.append(Spec('W_Pit', [rect(P['x'][0] + 0.15, P['x'][1] - 0.15, P['y'][0] + 0.15, P['y'][1] - 0.15, P['water'], 'M_Water',
                                     foam_at=(cx, cy - (r - 0.1) * math.cos(math.radians(40)), 1.1), depth=0.4)], pivot=(cx, cy, P['water']), ao=False))
    tz = L.TAILRACE['z']
    tp = L.TAILRACE['path']
    specs.append(Spec('W_Tail', [strip([(tp[0][0], tp[0][1], tz[0]), (tp[1][0], tp[1][1], (tz[0] + tz[1]) / 2), (tp[2][0], tp[2][1], tz[1])], 0.46)],
                      pivot=(tp[0][0], tp[0][1], tz[0]), ao=False))
    rc = L.REGULATOR['c']
    h = L.REGULATOR['half']
    specs.append(Spec('W_Regulator', [rect(rc[0] - h + 0.1, L.TAILRACE['path'][-1][0], rc[1] - h + 0.1, rc[1] + h - 0.1, L.REGULATOR['water'], 'M_Water',
                                           foam_at=(L.TAILRACE['path'][-1][0], L.TAILRACE['path'][-1][1], 0.5), depth=0.3)],
                      pivot=(rc[0], rc[1], L.REGULATOR['water']), ao=False))
    # (bản 9b) out of the overflow pipe in the north wall, an arc into the yard drain
    dc = [d_ for d_ in L.DRAIN_PITS if d_['name'] == 'Reg'][0]['c']
    top = [(rc[0] + u, rc[1] + h + 0.21, L.REGULATOR['water'] - 0.06 + abs(u) * 0.2) for u in np.linspace(-0.045, 0.045, 4)]
    bot = [(rc[0] + u * 2.2, dc[1] - 0.05, L.COURT - 0.12) for u in np.linspace(-0.045, 0.045, 4)]
    specs.append(Spec('W_Overflow', [sheet(top, bot, rows=8, arc=True)], pivot=(rc[0], rc[1] + h, L.REGULATOR['water']), ao=False))
    rz = L.RELEASE['z']
    rp = L.RELEASE['path']
    specs.append(Spec('W_Release', [strip([(rp[0][0], rp[0][1], rz[0]), (rp[1][0], rp[1][1], rz[1])], 0.36)], pivot=(rp[0][0], rp[0][1], rz[0]), ao=False))
    c0 = L.CASCADE['top']
    c1 = L.CASCADE['bottom']
    top = [(c0[0] + u, c0[1], rz[1] - 0.01) for u in np.linspace(-0.18, 0.18, 4)]
    bot = [(c1[0] + u, c1[1] - 0.15, L.RILL['z'][0]) for u in np.linspace(-0.2, 0.2, 4)]
    specs.append(Spec('W_Cascade', [sheet(top, bot, rows=7)], pivot=(c0[0], c0[1], rz[1]), ao=False))
    Rl = L.RILL
    pz = Rl['z']
    pth = Rl['path']
    # (round 5) the rill runs on through the notch in the pool's east wall, over the bronze sill, to the inner face
    x_in = L.POOL['center'][0] + L.POOL['half'][0] + 0.01
    specs.append(Spec('W_Rill', [strip([(pth[0][0], pth[0][1], pz[0]), (pth[1][0], pth[1][1], (pz[0] + pz[1]) / 2), (pth[2][0], pth[2][1], pz[1]),
                                        (x_in, pth[2][1], pz[1] - 0.025)], Rl['width'] - 0.02, seg_len=0.5)], pivot=(pth[0][0], pth[0][1], pz[0]), ao=False))
    sp = L.SPOUT['at']
    top = [(x_in + 0.005, sp[1] + u, pz[1] - 0.03) for u in np.linspace(-0.19, 0.19, 6)]
    bot = [(x_in - 0.45, sp[1] + u * 1.3, L.POOL['floor'] + 0.05) for u in np.linspace(-0.19, 0.19, 6)]
    specs.append(Spec('W_Spout', [sheet(top, bot, rows=9, arc=True)], pivot=(sp[0], sp[1], pz[1]), ao=False))
    Pq = L.POOL
    cx, cy = Pq['center']
    hx, hy = Pq['half']
    # pool surface modelled at FULL level; Unity lowers it to the floor and raises it while filling
    specs.append(Spec('W_Pool', [rect(cx - hx - 0.02, cx + hx + 0.02, cy - hy - 0.02, cy + hy + 0.02, Pq['full'], 'M_Water', n=12,
                                      foam_at=(sp[0], sp[1], 0.9), depth=1.0)],
                      pivot=(cx, cy, Pq['full']), ao=False))
    return specs


def reservoir_and_fall():
    specs = []
    R_ = L.RESERVOIR
    wf = L.WATERFALL
    specs.append(Spec('W_Reservoir', [rect(R_['x'][0] + 0.45, R_['x'][1] - 0.45, R_['y'][0] + 0.45, R_['y'][1] - 0.45, R_['water'], 'M_Water', n=10,
                                           foam_at=(wf['x'], wf['land_y'], 1.2), depth=0.9)],
                      pivot=((R_['x'][0] + R_['x'][1]) / 2, (R_['y'][0] + R_['y'][1]) / 2, R_['water']), ao=False))
    # the fall leaves the spout on the alcove facade and arcs out over the walkway into the reservoir (the walkway is behind it)
    # a jet leaving the spout: parabolic, spreading as it falls, many rows so the curve and the streaks read smoothly
    # (round 4) a round jet (a closed oval shell that fattens as it falls) instead of one curved ribbon, which seen from the
    # side was a thin glassy line arcing through the air
    n = 20
    ang = [TAU * k / n for k in range(n + 1)]
    top = [(wf['x'] + 0.36 * math.cos(a), wf['lip_y'] - 0.12 + 0.11 * math.sin(a), wf['top'] - 0.12) for a in ang]
    bot = [(wf['x'] + 0.85 * math.cos(a), wf['land_y'] - 0.08 + 0.38 * math.sin(a), R_['water'] - 0.47) for a in ang]     # reaches below the lowered level too
    specs.append(Spec('W_Fall', [sheet(top, bot, rows=26, arc=True, loop=True)], pivot=(wf['x'], wf['lip_y'], wf['top']), ao=False))
    return specs


def disc(c, r, z, mat='M_Water', n=24, depth=0.5):
    co = [(c[0], c[1], z)] + [(c[0] + math.cos(TAU * k / n) * r, c[1] + math.sin(TAU * k / n) * r, z) for k in range(n)]
    col = [(1.0, 0.0, depth, 1.0)] + [(1.0, 0.3, depth * 0.3, 1.0)] * n
    faces = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    uv = [(co[v][0], co[v][1]) for f in faces for v in f]
    return _part(np.array(co), faces, uv, col, mat)


def expansion_specs():
    """Water of the expansion mechanisms (all modelled FULL; the runtime lowers/raises them)."""
    specs = []
    bs = L.BASIN
    c = bs['c']
    hx, hy = bs['half']
    specs.append(Spec('W_Basin', [rect(c[0] - hx + 0.12, c[0] + hx - 0.12, c[1] - hy + 0.12, c[1] + hy - 0.12, bs['full'], n=6, depth=0.5)],
                      pivot=(c[0], c[1], bs['full']), ao=False))
    # (round 4) FB2 pours over the lip in the basin's north coping (the basin used to fill with no visible inflow)
    fb2 = [ch for ch in L.CHANNELS if ch['id'] == 'FB2'][0]
    ex, ey = fb2['path'][-1]
    ez = fb2['z'][1]
    top = [(ex + u, ey + 0.02, ez - 0.02) for u in np.linspace(-0.22, 0.22, 5)]
    bot = [(ex + u * 1.25, c[1] + hy - 0.62, bs['floor'] + 0.05) for u in np.linspace(-0.22, 0.22, 5)]
    specs.append(Spec('W_BasinPour', [sheet(top, bot, rows=8, arc=True)], pivot=(ex, ey, ez), ao=False))
    sp = L.BASIN_PIPE[-1]
    z0 = L.BASIN_PIPE_Z[1] - 0.12
    bk = L.BUCKET
    # (round 4) a little round stream out of the spout (a 6 cm flat strip read as a green pole)
    ang = [TAU * k / 10 for k in range(11)]
    top = [(sp[0] + 0.035 * math.cos(a), sp[1] + 0.035 * math.sin(a), z0 - 0.04) for a in ang]
    # (round 5) modelled down to the bucket's LOWEST position; the runtime cuts it off at the bucket's rim wherever the
    # bucket hangs (it used to end at the raised rim, so once the bucket sank the stream stopped in mid-air)
    bot = [(bk['pos'][0] + 0.07 * math.cos(a), bk['pos'][1] - 0.08 + 0.07 * math.sin(a), bk['top'] - bk['drop'] - 0.08) for a in ang]
    specs.append(Spec('W_BucketPour', [sheet(top, bot, rows=14, loop=True)], pivot=(sp[0], sp[1], z0), ao=False))
    # (round 4) the splitter box had no water of its own, so it stayed dry between the wet inlet and branches
    sp_ = L.SPLITTER
    scx, scy = sp_['c']
    # (round 5) out to the channel ends at +-0.55 (inside the wall openings) so it meets the channel water edge to edge, no rim
    # foam; UV runs westward (U = y, V = -x) so the running-water pattern carries straight on from the east inlet
    n_ = 8
    co, col, uvv = [], [], []
    for j in range(n_ + 1):
        for i in range(n_ + 1):
            x = scx - 0.55 + 1.1 * i / n_
            y = scy - 0.55 + 1.0 * j / n_
            co.append((x, y, sp_['water']))
            col.append((float(np.clip((scx + 0.55 - x) / 1.1, 0, 1)), 0.35 * max(0.0, 1 - math.hypot(x - scx - 0.55, y - scy) / 0.4), 0.45, 1.0))
            uvv.append((y, -x))
    faces, uv = [], []
    for j in range(n_):
        for i in range(n_):
            a = j * (n_ + 1) + i
            f = (a, a + 1, a + n_ + 2, a + n_ + 1)
            faces.append(f)
            uv.extend(uvv[v] for v in f)
    sw = _part(np.array(co), faces, uv, col, 'M_WaterFlow')
    specs.append(Spec('W_Split', [sw], pivot=(scx, scy, sp_['water']), ao=False))
    sb = L.STAR_BASIN
    specs.append(Spec('W_StarBasin', [disc(sb['c'], sb['r'] - 0.03, sb['water'], depth=0.4)], pivot=(sb['c'][0], sb['c'][1], sb['water']), ao=False))
    # water lock (shrine 1): one plane per chamber, inside its walls, at its notch-0 level (the runtime raises it per notch)
    wl = L.WATER_LOCK
    lk = L.LOCK
    cx, cy = wl['c']
    inner = lk['wall_t'] / 2
    xa, xb = lk['x'][0] + inner + 0.01, lk['x'][1] - inner - 0.01
    edges = [lk['y'][0] + inner] + list(lk['gates']) + [lk['y'][1] - inner]
    for k in range(3):
        z = lk['floors'][k] + lk['rest']
        ya, yb = edges[k] + 0.05, edges[k + 1] - 0.05
        specs.append(Spec(f'W_Lock{k}', [rect(xa, xb, ya, yb, z, n=6, foam_at=(cx, yb, 0.5), depth=0.25)], pivot=(cx, (ya + yb) / 2, z), ao=False))
    # water running under each raised gate: a short sheet from the upstream level down to this chamber's (shown by the runtime
    # only while the gate is open and the chamber above holds water)
    for k in range(3):
        gy = lk['gates'][k]
        zu = (lk['floors'][k + 1] + 0.28) if k == 2 else (lk['floors'][k + 1] + lk['rest'] + 0.1)
        zd = lk['floors'][k] + lk['rest'] + 0.02
        sill = lk['floors'][k + 1]
        us = np.linspace(xa - cx + 0.02, xb - cx - 0.02, 4)
        # (a) the upstream water standing against the board: a curtain just behind it, from the sill up to the upstream level,
        #     so the slot under a raised board shows water (it showed the dry floor behind, read as grass)
        cur = sheet([(cx + u, gy + 0.045, zu - 0.01) for u in us], [(cx + u, gy + 0.045, sill) for u in us], rows=3, foam_bottom=0.3)
        # (b) the jet leaving the slot over the sill and dropping into this chamber
        jet = sheet([(cx + u, gy - 0.04, sill + 0.05) for u in us], [(cx + u, gy - 0.26, zd) for u in us], rows=4)
        specs.append(Spec(f'W_LockFlow{k}', [cur, jet], pivot=(cx, gy, zu), ao=False))
    zh = lk['floors'][3] + 0.28
    specs.append(Spec('W_LockHead', [rect(xa, xb, edges[3] + 0.05, edges[4] - 0.01, zh, n=4, foam_at=(cx, edges[4], 0.4), depth=0.3)],
                      pivot=(cx, (edges[3] + edges[4]) / 2, zh), ao=False))
    sy = lk['y'][1] - inner - 0.2
    top = [(cx + u, sy, lk['wall_top'] - 0.17) for u in np.linspace(-0.04, 0.04, 3)]
    bot = [(cx + u * 2.2, sy - 0.12, zh + 0.01) for u in np.linspace(-0.04, 0.04, 3)]
    specs.append(Spec('W_LockSpout', [sheet(top, bot, rows=5)], pivot=(cx, sy, lk['wall_top'] - 0.17), ao=False))
    return specs
