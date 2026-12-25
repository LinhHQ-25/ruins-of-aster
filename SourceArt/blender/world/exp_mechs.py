"""exp_mechs.py — mechanisms, pickups, inscription panels and anchors added by the three-chapter expansion.

Every function returns objspec.Spec objects in WORLD coordinates (Blender: x east, y north, z up).
Naming contract (see CONTRACT.md and PLAN_EXPANSION.md):
  I_*  interactables (Rules.AllInteractables)        A_*  moving parts (manifest movers)
  G_*  glyph anchors: G_<Name> centre, G_<Name>_N normal tip (+1 m), G_<Name>_R right edge, G_<Name>_U top edge
  P_*  anchors for effects / cameras                  W_*  water surfaces
The glyphs themselves are drawn at runtime (GlyphPlate) from Core.Lexicon, so New Game+ permutations work.
"""
import math, random, sys
import numpy as np
sys.path.insert(0, '/home/claude/work/blender/props')
sys.path.insert(0, '/home/claude/work/blender/world')
import propgeo as G
import kit
import layout as L
import mechs as M
import props2 as P2
import props as P0
from objspec import Spec

TAU = math.tau
MOVERS = {}           # name -> manifest mover row (merged into WorldManifest by build_world)
SOLID_MOVERS = []     # movers that block the player while closed (runtime adds a bounds collider)


def mover(name, kind, **kw):
    row = {'type': kind}
    row.update(kw)
    MOVERS[name] = row


def corners(r):
    u0, v0, u1, v1 = r
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def V(*a):
    return np.array(a, float)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def frame(normal, right):
    """Columns (right, up, normal) for a panel facing `normal` with writing direction `right`."""
    n = unit(normal)
    r = unit(np.asarray(right, float) - n * np.dot(right, n))
    u = np.cross(n, r)
    return r, u, n


def glyph_anchor(name, c, normal, right, half_w, half_h):
    """Empties describing a glyph panel: centre, normal tip, right edge, top edge."""
    r, u, n = frame(normal, right)
    c = np.asarray(c, float)
    return [(name, tuple(c)), (name + '_N', tuple(c + n)), (name + '_R', tuple(c + r * half_w)), (name + '_U', tuple(c + u * half_h))]


def slab(c, normal, right, w, h, t, mat='M_Sandstone', seed=0, bev=0.03):
    """Stone slab centred at c whose front face (normal side) lies at c."""
    rng = random.Random(seed)
    r, u, n = frame(normal, right)
    b = kit.stone_block((w, t, h), rng, bev=bev, seg=2, chip=0.15, mat=mat)
    F = np.stack([r, -n, u], 1)                 # local x = right, local -y = normal (front faces -Y in the kit)
    b.xf(F, np.asarray(c, float) - n * t / 2)
    return b


def ins_panel(ins_id, anchor, c, normal, right, w=0.9, h=0.5, style='wall', seed=0, glyph_inset=0.006, floor=None):
    """Inscription node I_Ins_<id>: a carved panel (or paper / ink decal) plus the G_ anchor the runtime writes on.
    style: 'wall' thin stone plaque on a wall · 'stele' free-standing stone · 'paper' sheet · 'ink' invisible decal
    (UV ink, reflection) · 'none' anchor only (the panel belongs to another mesh)."""
    c = np.asarray(c, float)
    r, u, n = frame(normal, right)
    parts = []
    if style == 'wall':
        parts.append(slab(c, n, r, w + 0.12, h + 0.12, 0.08, seed=seed))
        fr = G.box((w + 0.2, 0.02, 0.05), bev=0.006, mat='M_Sandstone')
        for zz in (h / 2 + 0.085, -h / 2 - 0.085):
            q = fr.copy()
            q.xf(np.stack([r, -n, u], 1), c + u * zz - n * 0.005)
            parts.append(q)
    elif style == 'stele':
        # free-standing stele: a plinth on the floor, the inscribed body from the plinth up, a cap on top (it used to be
        # built around the text only, so every stele hung in the air above its floor)
        rng = random.Random(seed)
        top_z = c[2] + h / 2 + 0.25
        base_z = (c[2] - h / 2 - 0.25) if floor is None else floor
        plinth_h = 0.16
        plinth = kit.stone_block((w + 0.46, 0.5, plinth_h + 0.04), rng, bev=0.03, seg=2, chip=0.2)
        plinth.xf(np.stack([r, -n, u], 1), V(c[0], c[1], base_z + plinth_h / 2 - 0.02) - n * 0.16)
        parts.append(plinth)
        z0 = base_z + plinth_h - 0.01
        body_h = top_z - z0
        body = kit.stone_block((w + 0.24, 0.32, body_h), rng, bev=0.04, seg=2, chip=0.3)
        body.xf(np.stack([r, -n, u], 1), V(c[0], c[1], z0 + body_h / 2) - n * 0.16)
        parts.append(body)
        cap = kit.stone_block((w + 0.38, 0.42, 0.14), rng, bev=0.03, seg=2, chip=0.2)
        cap.xf(np.stack([r, -n, u], 1), V(c[0], c[1], top_z + 0.06) - n * 0.16)
        parts.append(cap)
    elif style == 'paper':
        q = M.quad(c - r * w / 2 - u * h / 2 + n * 0.003, c + r * w / 2 - u * h / 2 + n * 0.003, c + r * w / 2 + u * h / 2 + n * 0.003,
                   c - r * w / 2 + u * h / 2 + n * 0.003, corners(M.paper_rect('parchment_card')), 'M_Paper')
        if np.dot(np.cross(r, u), n) < 0:
            q.flip()
        parts.append(q)
    elif style == 'ink':
        q = M.quad(c - r * w / 2 - u * h / 2 + n * 0.004, c + r * w / 2 - u * h / 2 + n * 0.004, c + r * w / 2 + u * h / 2 + n * 0.004,
                   c - r * w / 2 + u * h / 2 + n * 0.004, [(0, 0), (1, 0), (1, 1), (0, 1)], 'M_GlyphInk')
        parts.append(q)
    empties = glyph_anchor('G_' + anchor, c + n * glyph_inset, n, r, w / 2, h / 2)
    return Spec('I_Ins_' + ins_id, parts, pivot=tuple(c), empties=empties, ao=False)


def note_spec(node, c, yaw, region='note_1', seed=1):
    """Paper story fragment lying on a surface (I_Story*)."""
    parts = P2.xform(M.note_item(region, seed), yaw, c)
    return Spec(node, parts, pivot=tuple(c))


def wall_note(node, c, normal, w=0.28, h=0.36, mat='M_Paper', region='note_2'):
    """Sheet pinned on a wall (story fragment, technical drawing)."""
    c = np.asarray(c, float)
    r, u, n = frame(normal, (-normal[1], normal[0], 0))
    q = M.quad(c - r * w / 2 - u * h / 2 + n * 0.006, c + r * w / 2 - u * h / 2 + n * 0.006, c + r * w / 2 + u * h / 2 + n * 0.006,
               c - r * w / 2 + u * h / 2 + n * 0.006, corners(M.paper_rect(region)), mat)
    if np.dot(np.cross(r, u), n) < 0:
        q.flip()
    pin = G.bolt(c + u * (h / 2 - 0.03) + n * 0.012, n, r=0.008, mat='M_Iron')
    return Spec(node, [q, pin], pivot=tuple(c))


def ink_mark(node, c, normal, w=0.5, h=0.4):
    """UV paint / UV ink decal (story fragments visible only under the UV lens)."""
    c = np.asarray(c, float)
    r, u, n = frame(normal, (-normal[1], normal[0], 0) if abs(normal[2]) < 0.9 else (1, 0, 0))
    q = M.quad(c - r * w / 2 - u * h / 2 + n * 0.005, c + r * w / 2 - u * h / 2 + n * 0.005, c + r * w / 2 + u * h / 2 + n * 0.005,
               c - r * w / 2 + u * h / 2 + n * 0.005, [(0, 0), (1, 0), (1, 1), (0, 1)], 'M_GlyphInk')
    return Spec(node, [q], pivot=tuple(c), ao=False)


def lever_spec(name, pivot, wall_normal, seed=0, angle=100.0):
    sp = M.lever(name, pivot, wall_normal, seed=seed)
    mover(name + '_Arm', 'hinge', angle=angle)
    return sp


def glow_part(c, r, mat='M_Lumen', sides=10):
    p = G.lathe([(0, -r), (r * 0.7, -r * 0.7), (r, 0), (r * 0.7, r * 0.7), (0, r)], sides, mat, nmode='smooth')
    return p.move(*c)


# ============================================================================ CAMP
def camp_additions():
    specs = []
    b = L.RUB_BOARD
    x, y = b['pos']
    yaw = b['yaw']
    # easel (two legs + crossbar) with a timber board; the rubbing sheet is the inscription panel
    rng = random.Random(3001)
    parts = []
    a = math.radians(yaw)
    fwd = unit(V(math.sin(a), -math.cos(a), 0))           # the board faces fwd (east for yaw 90, place() convention)
    right = unit(np.cross(V(0, 0, 1), fwd))               # the reader's right hand
    base = V(x, y, 0.0)
    for sx in (-1, 1):
        parts.append(G.beam(base + right * sx * 0.45 - fwd * 0.05, base + right * sx * 0.38 + V(0, 0, 1.75) - fwd * 0.18, 0.05, 0.05,
                            mat='M_Wood', rng=rng))
    parts.append(G.beam(base - fwd * 0.6, base + V(0, 0, 1.6) - fwd * 0.2, 0.045, 0.045, mat='M_Wood', rng=rng))
    board_c = base + V(0, 0, 1.18) - fwd * 0.12
    bd = G.box((1.05, 0.04, 0.75), bev=0.008, mat='M_Wood', rng=rng)
    bd.xf(np.stack([right, -fwd, V(0, 0, 1)], 1), board_c)
    parts.append(bd)
    parts.append(G.box((1.0, 0.06, 0.05), bev=0.006, mat='M_Wood', rng=rng).xf(np.stack([right, -fwd, V(0, 0, 1)], 1), board_c - V(0, 0, 0.42) + fwd * 0.02))
    specs.append(Spec('PROP_RubEasel', parts, pivot=tuple(base)))
    specs.append(ins_panel('rub_board', 'RubBoard', board_c + fwd * 0.025, fwd, right, w=0.92, h=0.62, style='paper'))
    # rubbing kit on a small crate
    kx, ky = L.RUB_KIT
    kit_parts = []
    roll = G.lathe([(0, 0), (0.035, 0), (0.035, 0.32), (0, 0.32)], 10, 'M_Paper', nmode='smooth')
    roll.rot(G.ry(math.pi / 2)).move(-0.16, 0.0, 0.035)
    kit_parts.append(roll)
    tie = kit.torus((0.0, 0.0, 0.035), (1, 0, 0), 0.037, 0.006, seg=12, sides=5, mat='M_Rope')
    kit_parts.append(tie)
    for k in range(3):
        ch = G.box((0.08, 0.018, 0.018), bev=0.004, mat='M_Iron').move(0.02 + k * 0.03, 0.08 + k * 0.012, 0.01)
        kit_parts.append(ch)
    pouch = G.lathe([(0, 0), (0.05, 0), (0.06, 0.04), (0.045, 0.08), (0, 0.09)], 10, 'M_Leather', nmode='smooth').move(0.12, -0.06, 0)
    kit_parts.append(pouch)
    # the crate stands on the real ground beside the easel (clear of the tent) and the kit lies ON its lid
    gz = forest_ground(kx, ky)
    crate = P2.xform(P2.prop_parts(P0.crate_small, seed=3002), 20, (kx, ky, gz - 0.01))
    top = max(float(p.co[:, 2].max()) for p in crate)
    kit_lo = min(float(p.co[:, 2].min()) for p in kit_parts)
    specs.append(Spec('PROP_RubKitCrate', crate, pivot=(kx, ky, gz)))
    specs.append(Spec('I_RubKit', P2.xform(kit_parts, 20, (kx, ky, top - kit_lo + 0.002)), pivot=(kx, ky, top)))
    # Mai's easel with the site sketch (story 12)
    e = L.MAI_EASEL
    ex, ey = e['pos']
    a = math.radians(e['yaw'])
    f2 = unit(V(math.sin(a), -math.cos(a), 0))
    r2 = unit(np.cross(V(0, 0, 1), f2))
    eb = V(ex, ey, 0)
    ep = []
    for sx in (-1, 1):
        ep.append(G.beam(eb + r2 * sx * 0.36, eb + r2 * sx * 0.3 + V(0, 0, 1.55) - f2 * 0.16, 0.04, 0.04, mat='M_Wood', rng=rng))
    ep.append(G.beam(eb - f2 * 0.5, eb + V(0, 0, 1.45) - f2 * 0.18, 0.04, 0.04, mat='M_Wood', rng=rng))
    ep.append(G.box((0.8, 0.05, 0.04), bev=0.006, mat='M_Wood', rng=rng).xf(np.stack([r2, -f2, V(0, 0, 1)], 1), eb + V(0, 0, 0.78) - f2 * 0.07))
    specs.append(Spec('PROP_MaiEasel', ep, pivot=tuple(eb)))
    sk = eb + V(0, 0, 1.1) - f2 * 0.1
    q = M.quad(sk - r2 * 0.34 - V(0, 0, 0.25) + f2 * 0.01, sk + r2 * 0.34 - V(0, 0, 0.25) + f2 * 0.01, sk + r2 * 0.34 + V(0, 0, 0.25) + f2 * 0.01,
               sk - r2 * 0.34 + V(0, 0, 0.25) + f2 * 0.01, corners(M.paper_rect('parchment_card')), 'M_Paper')
    if np.dot(np.cross(r2, V(0, 0, 1)), f2) < 0:
        q.flip()
    specs.append(Spec('I_Story12', [q, G.box((0.72, 0.03, 0.54), bev=0.005, mat='M_Wood', rng=rng).xf(np.stack([r2, -f2, V(0, 0, 1)], 1), sk - f2 * 0.012)],
                      pivot=tuple(sk)))
    # uv5 on the right gate pylon (UV ink)
    specs.append(ins_panel('uv5', 'Uv5', L.UV_GATE, (0, -1, 0), (1, 0, 0), w=0.8, h=0.36, style='ink'))
    return specs


# ============================================================================ TEMPLE OF LIGHT (hall) and the west garden
def hall_additions():
    specs = [M.mirror_unit(2)]
    for k in range(3):
        mover(f'A_MirrorYoke{k}', 'step', angle=45.0)
        mover(f'A_MirrorPin{k}', 'slide', distance=0.1)
    # amber glass on a swing frame beside mirror 0
    am = L.AMBER
    post = V(am['post'][0], am['post'][1], L.HALL_FLOOR)
    rng = random.Random(3101)
    st = [kit.cylinder(post, post + V(0, 0, 3.2), 0.06, 12, 'M_Bronze'),
          G.lathe([(0, 0), (0.2, 0), (0.22, 0.06), (0.12, 0.12), (0, 0.12)], 14, 'M_Sandstone', nmode='smooth').move(*post),
          kit.torus(tuple(post + V(0, 0, 3.2)), (0, 0, 1), 0.07, 0.02, seg=12, sides=5)]
    # crank handle on the post at hand height
    hp = post + V(0, 0, 1.15)
    st.append(G.lathe([(0, 0), (0.07, 0), (0.08, 0.04), (0.07, 0.08), (0, 0.08)], 12, 'M_Bronze', nmode='smooth').rot(G.rx(math.pi / 2)).move(*(hp + V(0, 0.04, 0))))
    pane_c = V(*am['pane_c'])
    arm_dir = unit(V(pane_c[0] - post[0], pane_c[1] - post[1], 0))
    side = np.cross(V(0, 0, 1), arm_dir)
    fr = []
    top = V(post[0], post[1], pane_c[2] + 0.45)
    fr.append(G.beam(top, V(pane_c[0], pane_c[1], top[2]), 0.04, 0.04, mat='M_Bronze', rng=rng))
    # pane: horizontal amber glass disc held under the arm end, in the skylight beam above mirror 0
    gl = G.lathe([(0, 0), (0.42, 0), (0.42, 0.012), (0, 0.012)], 28, 'M_Amber', nmode='smooth').move(pane_c[0], pane_c[1], pane_c[2])
    fr.append(gl)
    fr.append(kit.torus(tuple(pane_c + V(0, 0, 0.006)), (0, 0, 1), 0.43, 0.022, seg=32, sides=6))
    fr.append(G.tube([V(pane_c[0], pane_c[1], top[2]), pane_c + V(0, 0, 0.03)], 0.012, sides=6, mat='M_Bronze', cap='flat'))
    frame_spec = Spec('A_AmberFrame', fr, pivot=tuple(post), axis=(0, 0, 1))
    mover('A_AmberFrame', 'hinge', angle=am['open_deg'])
    specs.append(Spec('I_Amber', st, pivot=tuple(hp), children=[frame_spec]))
    # hall stele (mirror notches for mirrors 0 and 1) by the colonnade entrance
    specs.append(ins_panel('hall_stele', 'HallStele', (-10.75, -2.9, L.HALL_FLOOR + 1.15), (1, 0, 0), (0, 1, 0), w=0.7, h=0.75, style='stele', seed=3102, floor=L.HALL_FLOOR))
    # uv1 on the north wall inner face
    specs.append(ins_panel('uv1', 'Uv1', (-12.4, L.HALL['y'][1] - 0.01, L.HALL_FLOOR + 1.9), (0, -1, 0), (1, 0, 0), w=0.9, h=0.36, style='ink'))
    # liftable banner on the east end of the south wall + uv6 behind it
    bx = -12.2
    bparts = P2.xform(P2.banner(2, 1.0, 2.6, standoff=0.12), 0, (bx, L.HALL['y'][0] - 0.0 + 0.16, L.HALL['roof'] - 0.35))
    for p in bparts:
        p.co[:, 1] = 2 * (L.HALL['y'][0] + 0.16) - p.co[:, 1]          # mirror so the cloth faces north (into the hall)
        p.flip()
    banner = Spec('A_Banner', bparts, pivot=(bx, L.HALL['y'][0] + 0.12, L.HALL['roof'] - 0.35), axis=(1, 0, 0))
    mover('A_Banner', 'hinge', angle=72.0)          # lifts out into the hall (-72 swung it into the wall behind)
    # the interactable is the banner itself (WorldRig takes the trigger bounds from the children when the node has no mesh)
    specs.append(Spec('I_Banner', [], pivot=(bx, L.HALL['y'][0] + 0.3, L.HALL_FLOOR + 1.5), children=[banner], ao=False))
    specs.append(ins_panel('uv6', 'Uv6', (bx, L.HALL['y'][0] + 0.01, L.HALL_FLOOR + 2.1), (0, 1, 0), (-1, 0, 0), w=0.8, h=0.36, style='ink'))
    # lectern with Lê Hạnh's note moved away from the new receiver
    lx, ly = -18.4, 1.9
    specs.append(Spec('PROP_HallLectern', P2.xform(P2.lectern(19), 90, (lx, ly, L.HALL_FLOOR)), pivot=(lx, ly, L.HALL_FLOOR)))
    specs.append(Spec('I_Note1', P2.xform(M.note_item('note_2', 2), 100, (lx, ly, L.HALL_FLOOR + 1.0)), pivot=(lx, ly, L.HALL_FLOOR + 1.0)))
    # gear 4 (28 teeth) left on the stone bench, artifact 6 (bronze mirror shard) in the north-east corner
    gp = (-18.5, -3.2, L.HALL_FLOOR + 0.5 + 0.035)
    specs.append(Spec('I_Gear4', P2.xform(M.gear_item(4), 25, gp), pivot=gp))
    specs.append(artifact_spec(6, (-10.7, 3.85, L.HALL_FLOOR)))
    return specs


def garden_mechs():
    specs = []
    # postern door in the west wall
    po = L.POSTERN
    x = L.WEST_WALL_X
    y0, y1 = po['y'] - po['half'], po['y'] + po['half']
    rng = random.Random(3201)
    z0 = L.COURT + 0.02
    h = po['top'] - z0 - 0.04
    door = []
    n = 4
    for k in range(n):
        w = (y1 - y0) / n
        door.append(G.box((0.1, w - 0.012, h), bev=0.012, mat='M_WoodDark', grain=2, rng=rng).move(x - 0.32, y0 + w * (k + 0.5), z0 + h / 2))
    for zz in (z0 + 0.4, z0 + h - 0.4):
        door.append(G.box((0.03, y1 - y0 - 0.06, 0.1), bev=0.006, mat='M_Iron', rng=rng).move(x - 0.39, (y0 + y1) / 2, zz))
    door.append(kit.torus((x - 0.42, (y0 + y1) / 2 + 0.3, z0 + 1.0), (1, 0, 0), 0.06, 0.012, seg=12, sides=5, mat='M_Iron'))
    mover('A_Postern', 'hinge', angle=po['open_deg'])
    SOLID_MOVERS.append('A_Postern')
    specs.append(Spec('A_Postern', door, pivot=(x - 0.32, y0 + 0.06, z0), axis=(0, 0, 1)))     # hinge inside the opening: the leaf's thickness stays clear of the jamb
    # rose carving above the door (garden side) and the keepers' route on the north jamb
    gx = x + L.WALL_T / 2
    specs.append(ins_panel('postern_rose', 'PosternRose', (gx + 0.01, po['y'], po['top'] + 0.62), (1, 0, 0), (0, 1, 0), w=0.78, h=0.62, style='wall', seed=3202))
    specs.append(ins_panel('forest_route', 'ForestRoute', (gx + 0.01, y1 + 0.75, L.COURT + 1.45), (1, 0, 0), (0, 1, 0), w=0.62, h=0.42, style='wall', seed=3203))
    # lumen stones: five identical pedestals — a carved stone post on a plinth, a bronze cradle on top and, held in it, the
    # pale phosphorescent stone itself (fully exposed, so it reads at once as "the stone that keeps light")
    for k, (lx, ly, lz) in enumerate(L.LUMEN_STONES):
        rr = random.Random(3210)                     # same seed for all five: identical shapes
        st = []
        z0 = L.COURT
        st.append(kit.stone_block((0.56, 0.56, 0.14), rr, bev=0.03, seg=2, chip=0.15).move(lx, ly, z0 + 0.07))
        shaft_top = lz - 0.27
        st.append(kit.stone_block((0.34, 0.34, shaft_top - z0 - 0.14), rr, bev=0.035, seg=2, chip=0.2).move(lx, ly, (z0 + 0.14 + shaft_top) / 2))
        st.append(kit.stone_block((0.46, 0.46, 0.1), rr, bev=0.025, seg=2, chip=0.1).move(lx, ly, shaft_top + 0.05))
        # carved star ring on the four faces of the shaft (bronze inlay band)
        st.append(G.box((0.36, 0.36, 0.035), bev=0.006, mat='M_Bronze').move(lx, ly, shaft_top - 0.16))
        # bronze cradle: a ring on three curved prongs
        st.append(kit.torus((lx, ly, lz - 0.08), (0, 0, 1), 0.155, 0.018, seg=24, sides=6))
        for j in range(3):
            a = j * 2 * math.pi / 3 + 0.4
            st.append(G.tube([(lx + math.cos(a) * 0.09, ly + math.sin(a) * 0.09, shaft_top + 0.1),
                              (lx + math.cos(a) * 0.17, ly + math.sin(a) * 0.17, lz - 0.1),
                              (lx + math.cos(a) * 0.15, ly + math.sin(a) * 0.15, lz + 0.02)], 0.012, sides=5, mat='M_Bronze', cap='flat'))
        glow = [G.lathe([(0, -0.15), (0.1, -0.13), (0.15, -0.06), (0.16, 0.02), (0.13, 0.1), (0.07, 0.15), (0, 0.165)], 14, 'M_Lumen',
                        nmode='smooth').move(lx, ly, lz)]
        specs.append(Spec(f'I_Lumen{k}', st, pivot=(lx, ly, lz), children=[Spec(f'A_LumenGlow{k}', glow, pivot=(lx, ly, lz), ao=False)]))
    # forest sluice wheel (III-4), on the west wall inner face, south of the postern
    fs = L.FOREST_SLUICE
    wc = V(*fs['wheel'])
    st = [G.box((0.5, 0.16, 0.5), bev=0.03, seg=2, mat='M_Bronze', rng=rng).move(wc[0] - 0.06, wc[1], wc[2]),
          kit.cylinder(wc + V(-0.1, 0, 0), wc + V(0.2, 0, 0), 0.05, 12, 'M_Bronze')]
    wheel = M.handwheel_parts(0.32)
    M.orient(wheel, (1, 0, 0), wc + V(0.22, 0, 0), (0, 1, 0))
    gate = [G.box((0.08, 0.7, 0.6), bev=0.01, seg=2, mat='M_WoodDark', rng=rng).move(L.WEST_WALL_X - 0.62, fs['wheel'][1], 0.3),
            G.box((0.09, 0.76, 0.06), bev=0.008, mat='M_Bronze').move(L.WEST_WALL_X - 0.62, fs['wheel'][1], 0.62)]
    mover('A_ForestSluiceWheel', 'spin', angle=720.0)
    mover('A_ForestSluiceGate', 'slide', distance=0.62)
    specs.append(Spec('I_ForestSluice', st, pivot=tuple(wc), children=[Spec('A_ForestSluiceWheel', wheel, pivot=tuple(wc + V(0.22, 0, 0)), axis=(1, 0, 0)),
                                                                     Spec('A_ForestSluiceGate', gate, pivot=(L.WEST_WALL_X - 0.62, fs['wheel'][1], 0.3), axis=(0, 0, 1))]))
    # story 14: Mai's UV paint on the hall's north wall, garden side
    specs.append(ink_mark('I_Story14', (-17.4, L.HALL['y'][1] + 0.81, L.COURT + 1.55), (0, 1, 0), w=0.9, h=0.6))
    return specs


# ============================================================================ COURTYARD and the pool
def court_additions():
    specs = []
    rng = random.Random(3301)
    # stone stall with gear 32 and Mai's sketch (story 13)
    stl = L.STONE_STALL
    sx, sy = stl['pos']
    w, d, h = stl['size']
    st = [kit.stone_block((w, d, 0.12), rng, bev=0.03, seg=2).move(sx, sy, L.COURT + h - 0.06)]
    for k in (-1, 1):
        st.append(kit.stone_block((0.36, d - 0.1, h - 0.12), rng, bev=0.03, seg=2, chip=0.3).move(sx + k * (w / 2 - 0.25), sy, L.COURT + (h - 0.12) / 2))
    st.append(kit.stone_block((w - 0.9, 0.12, h - 0.3), rng, bev=0.02, seg=1).move(sx, sy + d / 2 - 0.08, L.COURT + (h - 0.3) / 2))
    specs.append(Spec('PROP_StoneStall', st, pivot=(sx, sy, L.COURT)))
    gp = (sx - 0.55, sy - 0.05, L.COURT + h + 0.035)
    specs.append(Spec('I_Gear5', P2.xform(M.gear_item(5), 10, gp), pivot=gp))
    specs.append(note_spec('I_Story13', (sx + 0.55, sy + 0.05, L.COURT + h + 0.002), -12, 'note_3', 13))
    # flagpole with a faded banner
    fx, fy = L.FLAGPOLE
    pole = [kit.cylinder((fx, fy, L.COURT), (fx, fy, L.COURT + 5.2), 0.06, 10, 'M_WoodDark'),
            kit.stone_block((0.5, 0.5, 0.3), rng, bev=0.03, seg=2).move(fx, fy, L.COURT + 0.15)]
    pole += P2.xform(P2.banner(1, 0.7, 1.8, standoff=0.0), 0, (fx + 0.42, fy, L.COURT + 5.0))
    specs.append(Spec('PROP_Flagpole', pole, pivot=(fx, fy, L.COURT)))
    # story 3 on the pool's south coping
    specs.append(note_spec('I_Story3', (2.6, -8.32, L.POOL['coping_top'] + 0.002), 5, 'note_1', 3))
    # uv0 on the south face of the pool coping
    specs.append(ins_panel('uv0', 'Uv0', (-2.0, -8.52, L.COURT + 0.05), (0, -1, 0), (1, 0, 0), w=0.9, h=0.22, style='ink'))
    # uv3 on the riser of the sanctuary steps
    specs.append(ins_panel('uv3', 'Uv3', (0.0, L.SANCT['steps_y'][0] - 0.01, L.COURT + 0.08), (0, -1, 0), (1, 0, 0), w=1.0, h=0.12, style='ink'))
    # eight rim stones on the south coping (octagonal drums, 8 carved faces, face k points north at step k)
    for i, (rx, ry) in enumerate(L.RING_STONES):
        rr = random.Random(3310 + i)
        base_z = L.POOL['coping_top']
        R_ = 0.24
        drum = []
        hgt = 0.42
        # octagon prism: face k normal at angle -90° - 45°*k (face 0 points south, toward the reader, at rest)
        cells = []
        for k in range(8):
            a0 = math.radians(-90 - 45 * k - 22.5)
            a1 = math.radians(-90 - 45 * k + 22.5)
            p0 = V(rx + R_ / math.cos(math.radians(22.5)) * math.cos(a1), ry + R_ / math.cos(math.radians(22.5)) * math.sin(a1), base_z + 0.06)
            p1 = V(rx + R_ / math.cos(math.radians(22.5)) * math.cos(a0), ry + R_ / math.cos(math.radians(22.5)) * math.sin(a0), base_z + 0.06)
            q = M.quad(p0, p1, p1 + V(0, 0, hgt), p0 + V(0, 0, hgt), [(0, 0), (1, 0), (1, 1), (0, 1)], 'M_Sandstone', nmode='flat')
            nrm = np.cross(p1 - p0, V(0, 0, 1))
            if np.dot(nrm, V(math.cos(math.radians(-90 - 45 * k)), math.sin(math.radians(-90 - 45 * k)), 0)) < 0:
                q.flip()
            q.uv = np.array([(0.1 * k, 0), (0.1 * k + 0.2, 0), (0.1 * k + 0.2, 0.4), (0.1 * k, 0.4)])
            drum.append(q)
        capt = G.lathe([(0, 0), (R_ * 1.12, 0), (R_ * 1.12, 0.05), (R_ * 0.6, 0.09), (0, 0.1)], 8, 'M_Sandstone', nmode='flat', phase=math.pi / 8)
        drum.append(capt.move(rx, ry, base_z + 0.06 + hgt))
        bot = G.lathe([(0, 0), (R_ * 1.06, 0), (R_ * 1.06, 0.06), (0, 0.06)], 8, 'M_Sandstone', nmode='flat', phase=math.pi / 8)
        drum.append(bot.move(rx, ry, base_z))
        empt = glyph_anchor(f'G_Ring{i}', (rx, ry - R_ - 0.004, base_z + 0.06 + hgt / 2), (0, -1, 0), (1, 0, 0), 0.15, 0.15)
        drum_spec = Spec(f'A_RingStone{i}', drum, pivot=(rx, ry, base_z), axis=(0, 0, -1), empties=empt)
        mover(f'A_RingStone{i}', 'step', angle=45.0)
        collar = [kit.torus((rx, ry, base_z + 0.02), (0, 0, 1), R_ + 0.07, 0.02, seg=16, sides=5)]
        specs.append(Spec(f'I_Ring{i}', collar, pivot=(rx, ry, base_z), children=[drum_spec]))
    # north lintel over the pool (carved underside) on two posts
    pl = L.POOL_LINTEL
    lt = []
    for px in pl['posts']:
        lt.append(kit.stone_block((0.42, 0.42, pl['under'] - L.POOL['coping_top']), rng, bev=0.04, seg=2, chip=0.3).move(px, pl['y'], (pl['under'] + L.POOL['coping_top']) / 2))
    lt.append(kit.stone_block((pl['x'][1] - pl['x'][0], 0.62, pl['top'] - pl['under']), rng, bev=0.05, seg=2, chip=0.25).move(0, pl['y'], (pl['top'] + pl['under']) / 2))
    lt.append(kit.sweep([(pl['x'][0] - 0.1, pl['y'] - 0.36, pl['top']), (pl['x'][1] + 0.1, pl['y'] - 0.36, pl['top'])], kit.cornice_profile(0.12, 0.16), cap=True))
    specs.append(Spec('ENV_PoolLintel', lt, pivot=(0, pl['y'], pl['under']),
                      empties=glyph_anchor('G_PoolRing', (0, pl['y'], pl['under'] - 0.004), (0, 0, -1), (1, 0, 0), 3.7, 0.24)))
    # the reflection strip on the water and the trigger to read it
    rx, ry = L.POOL_REFLECT
    specs.append(ins_panel('pool_ring', 'PoolReflect', (rx, ry, L.POOL['full'] + 0.004), (0, 0, 1), (1, 0, 0), w=7.6, h=0.5, style='ink'))
    # pool hatch: two bronze-bound stone leaves hinged on the long edges, dropping into the stairwell
    hx0, hx1 = L.POOL_HATCH['x']
    hy0, hy1 = L.POOL_HATCH['y']
    zf = L.POOL['floor']
    for side, name in ((-1, 'A_PoolHatchL'), (1, 'A_PoolHatchR')):
        xa, xb = (hx0, 0.0) if side < 0 else (0.0, hx1)
        # 7 cm slabs: at 14 cm their undersides sat 6 cm into the top stair and the underlay below the pool floor
        leaf = [kit.stone_block((xb - xa - 0.02, hy1 - hy0 - 0.02, 0.07), random.Random(3320 + side), bev=0.015, seg=1, chip=0.1, mat='M_Paving')
                .move((xa + xb) / 2, (hy0 + hy1) / 2, zf - 0.035)]
        for yy in np.linspace(hy0 + 0.3, hy1 - 0.3, 4):
            leaf.append(G.box((xb - xa - 0.1, 0.06, 0.02), bev=0.004, mat='M_Bronze').move((xa + xb) / 2, yy, zf + 0.005))
        hinge_x = hx0 if side < 0 else hx1
        sp = Spec(name, leaf, pivot=(hinge_x, (hy0 + hy1) / 2, zf), axis=(0, side * -1.0, 0))
        mover(name, 'hinge', angle=-100.0)
        SOLID_MOVERS.append(name)
        specs.append(sp)
    # the court-side hatch of the shortcut from the survey camp (iron lid)
    sc = L.SHORTCUT
    ox0, ox1, oy0, oy1 = sc['opening']
    zc = L.COURT
    lid = [G.box((ox1 - ox0 - 0.04, oy1 - oy0 - 0.04, 0.07), bev=0.012, seg=2, mat='M_Iron', rng=rng).move((ox0 + ox1) / 2, (oy0 + oy1) / 2, zc + 0.035)]
    for k in range(7):                                     # riveted cross straps
        xx = ox0 + 0.25 + k * (ox1 - ox0 - 0.5) / 6
        lid.append(G.box((0.06, oy1 - oy0 - 0.1, 0.025), bev=0.004, mat='M_Iron').move(xx, (oy0 + oy1) / 2, zc + 0.08))
        for yy in (oy0 + 0.15, (oy0 + oy1) / 2, oy1 - 0.15):
            lid.append(G.bolt((xx, yy, zc + 0.093), (0, 0, 1), r=0.014, h=0.01))
    for xx in (ox0 + 0.6, ox1 - 0.6):                      # drop rings on the south edge
        lid.append(kit.torus((xx, oy0 + 0.12, zc + 0.09), (0, 0, 1), 0.07, 0.012, seg=14, sides=5, mat='M_Iron'))
    # hinge knuckles along the north edge (against the podium wall)
    for k in range(4):
        xx = ox0 + 0.4 + k * (ox1 - ox0 - 0.8) / 3
        lid.append(kit.cylinder((xx - 0.12, oy1 - 0.02, zc + 0.05), (xx + 0.12, oy1 - 0.02, zc + 0.05), 0.035, 8, 'M_Iron'))
    mover('A_ShortcutHatch', 'hinge', angle=-92.0)
    SOLID_MOVERS.append('A_ShortcutHatch')
    # hinge axis = the north edge (+x); -92 deg (right-handed about +x) stands it up against the podium wall (-105 leant it into the plinth)
    specs.append(Spec('A_ShortcutHatch', lid, pivot=((ox0 + ox1) / 2, oy1 - 0.02, zc + 0.05), axis=(1, 0, 0)))
    return specs


# ============================================================================ ITEMS shared by several zones
ARTIFACT_STYLE = {
    0: 'mask', 1: 'jar', 2: 'tally', 3: 'gnomon', 4: 'bell', 5: 'lamp', 6: 'shard', 7: 'seal', 8: 'box', 9: 'bracelet', 10: 'statue', 11: 'seedjar',
}


def artifact_parts(k):
    """Small museum pieces (about 15-30 cm)."""
    style = ARTIFACT_STYLE[k]
    rng = random.Random(3400 + k)
    p = []
    if style == 'mask':
        face = G.lathe([(0, 0), (0.1, 0.0), (0.12, 0.04), (0.11, 0.1), (0.07, 0.14), (0, 0.15)], 16, 'M_Bronze', nmode='smooth')
        face.co[:, 1] *= 0.45
        p.append(face.rot(G.rx(math.pi / 2)).move(0, 0, 0.02))
        for a in range(8):
            ang = TAU * a / 8
            p.append(G.tube([(math.cos(ang) * 0.12, 0, 0.12 + math.sin(ang) * 0.12), (math.cos(ang) * 0.17, 0, 0.12 + math.sin(ang) * 0.17)], 0.01, sides=5, mat='M_Bronze', cap='round'))
    elif style == 'jar':
        p.append(G.lathe([(0, 0), (0.06, 0), (0.09, 0.05), (0.08, 0.16), (0.045, 0.2), (0.05, 0.23), (0, 0.23)], 18, 'M_Terracotta', nmode='smooth'))
        p.append(kit.torus((0, 0, 0.1), (0, 0, 1), 0.088, 0.006, seg=24, sides=4, mat='M_Cloth'))
    elif style == 'tally':
        for i in range(5):
            p.append(G.box((0.03, 0.22, 0.006), bev=0.002, mat='M_Wood', rng=rng).move(-0.06 + i * 0.03, 0, 0.004 + i * 0.001))
        p.append(G.box((0.17, 0.012, 0.012), bev=0.002, mat='M_Rope').move(0, 0.06, 0.01))
    elif style == 'gnomon':
        p.append(G.box((0.2, 0.2, 0.02), bev=0.004, mat='M_Bronze', rng=rng).move(0, 0, 0.01))
        tri = G.Part(np.array([(-0.08, 0, 0.02), (0.08, 0, 0.02), (-0.08, 0, 0.12)]), [(0, 1, 2), (2, 1, 0)], [(0, 0), (1, 0), (0, 1), (0, 1), (1, 0), (0, 0)], 'M_Bronze', nmode='flat')
        p.append(tri)
    elif style == 'bell':
        p.append(G.lathe([(0, 0.0), (0.07, 0.0), (0.075, 0.02), (0.05, 0.11), (0.02, 0.14), (0, 0.15)], 16, 'M_Rock', nmode='smooth'))
    elif style == 'lamp':
        p.append(G.lathe([(0, 0), (0.05, 0), (0.08, 0.03), (0.07, 0.05), (0.02, 0.06), (0.025, 0.08), (0, 0.08)], 16, 'M_Glass', nmode='smooth'))
        p.append(G.box((0.06, 0.02, 0.012), bev=0.004, mat='M_Glass').move(0.085, 0, 0.05))
    elif style == 'shard':
        sh = G.Part(np.array([(0, 0, 0.01), (0.12, 0.02, 0.012), (0.09, 0.11, 0.01), (-0.02, 0.08, 0.012)]), [(0, 1, 2, 3)],
                    [(0, 0), (1, 0), (1, 1), (0, 1)], 'M_Mirror', nmode='flat')
        p.append(sh)
        p.append(G.box((0.13, 0.11, 0.008), bev=0.002, mat='M_Bronze').move(0.05, 0.05, 0.004))
    elif style == 'seal':
        p.append(G.lathe([(0, 0), (0.035, 0), (0.035, 0.04), (0.02, 0.05), (0.025, 0.08), (0, 0.085)], 12, 'M_Jade', nmode='smooth'))
    elif style == 'box':
        p.append(G.box((0.2, 0.12, 0.08), bev=0.008, mat='M_WoodDark', rng=rng).move(0, 0, 0.04))
        p.append(G.box((0.21, 0.13, 0.02), bev=0.006, mat='M_Wood', rng=rng).move(0, 0, 0.088))
    elif style == 'bracelet':
        for i in range(14):
            a = TAU * i / 14
            p.append(G.lathe([(0, -0.012), (0.012, 0), (0, 0.012)], 8, 'M_Jade', nmode='smooth').move(math.cos(a) * 0.05, math.sin(a) * 0.05, 0.012))
    elif style == 'statue':
        p.append(G.lathe([(0, 0), (0.05, 0), (0.05, 0.02), (0.035, 0.05), (0.04, 0.14), (0.028, 0.2), (0.032, 0.23), (0, 0.26)], 14, 'M_Bronze', nmode='smooth'))
        p.append(G.box((0.11, 0.08, 0.03), bev=0.008, mat='M_Sandstone', rng=rng).move(0, 0, -0.015))
    elif style == 'seedjar':
        p.append(G.lathe([(0, 0), (0.04, 0), (0.05, 0.03), (0.045, 0.1), (0.025, 0.12), (0, 0.12)], 14, 'M_Glass', nmode='smooth'))
        p.append(G.lathe([(0, 0.12), (0.028, 0.12), (0.028, 0.14), (0, 0.14)], 10, 'M_Wood', nmode='smooth'))
    return p


def artifact_spec(k, pos, yaw=0.0, node=None):
    return Spec(node or f'I_Artifact{k}', P2.xform(artifact_parts(k), yaw, pos), pivot=tuple(pos))


def seal_half(k, pos, yaw=0.0):
    parts = artifact_parts(7)
    for q in parts:
        keep = q.co[:, 0] < 0 if k == 0 else q.co[:, 0] >= 0
        q.co[:, 0] = np.where(keep, q.co[:, 0], 0.0)
    return Spec(f'I_SealHalf{k}', P2.xform(parts, yaw, pos), pivot=tuple(pos))


# ============================================================================ TERRACE: splitter, weirs, settling basin, bucket and the workshop door
def terrace_mechs():
    specs = []
    rng = random.Random(3501)
    T = L.TERRACE
    # splitter: a square stone box with three openings (east inlet, west to the wheel, south to the basin)
    sp = L.SPLITTER
    cx, cy = sp['c']
    wl = sp['water']
    box = []
    h = 0.55
    zb = wl - 0.32
    for (dx, dy, sx, sy) in ((0, 0.52, 1.2, 0.16), (-0.52, 0.0, 0.16, 0.9), (0.52, 0.0, 0.16, 0.9), (0, -0.52, 1.2, 0.16)):
        if dy == -0.52:      # south wall: gap for the basin branch
            for k in (-1, 1):
                box.append(kit.stone_block((0.38, sy, h), rng, bev=0.02, seg=1).move(cx + k * 0.41, cy + dy, zb + h / 2))
            continue
        if dx == -0.52:      # west wall: gap for the wheel branch
            for k in (-1, 1):
                box.append(kit.stone_block((sx, 0.3, h), rng, bev=0.02, seg=1).move(cx + dx, cy + k * 0.38, zb + h / 2))
            continue
        if dx == 0.52:       # east wall: gap for the inlet
            for k in (-1, 1):
                box.append(kit.stone_block((sx, 0.3, h), rng, bev=0.02, seg=1).move(cx + dx, cy + k * 0.38, zb + h / 2))
            continue
        box.append(kit.stone_block((sx, sy, h), rng, bev=0.02, seg=1).move(cx + dx, cy + dy, zb + h / 2))
    box.append(kit.stone_block((1.2, 1.2, 0.14), rng, bev=0.02, seg=1).move(cx, cy, zb - 0.07))
    for k in range(4):
        box.append(kit.stone_block((0.3, 0.3, zb - 0.14 - T), rng, bev=0.02, seg=1).move(cx + (-0.4 if k % 2 else 0.4), cy + (-0.4 if k < 2 else 0.4), (zb - 0.14 + T) / 2))
    specs.append(Spec('ENV_Splitter', box, pivot=(cx, cy, zb)))
    # weir boards (slide up one notch at a time, 0..3), in bronze guides, with a capstan handle on top
    for wdef in L.WEIRS:
        k = wdef['id']
        wx, wy = wdef['c']
        across = (0, 1, 0) if wdef['axis'] == 'x' else (1, 0, 0)
        st = []
        for sgn in (-1, 1):
            g = V(wx, wy, 0) + V(*across) * sgn * 0.32
            st.append(G.box((0.06, 0.06, 0.9), bev=0.008, mat='M_Bronze', rng=rng).move(g[0], g[1], wl + 0.12))
        top = V(wx, wy, wl + 0.6)
        st.append(G.box((0.72 if wdef['axis'] == 'y' else 0.08, 0.08 if wdef['axis'] == 'y' else 0.72, 0.08), bev=0.01, mat='M_Bronze').move(*top))
        board = [G.box((0.06 if wdef['axis'] == 'x' else 0.6, 0.6 if wdef['axis'] == 'x' else 0.06, 0.46), bev=0.01, seg=2, mat='M_WoodDark', rng=rng).move(wx, wy, wl - 0.1),
                 kit.cylinder((wx, wy, wl + 0.13), (wx, wy, wl + 0.75), 0.022, 8, 'M_Iron'),
                 G.lathe([(0, 0), (0.06, 0), (0.07, 0.03), (0, 0.05)], 10, 'M_Bronze', nmode='smooth').move(wx, wy, wl + 0.75)]
        # notch marks 0..3 on the guide (runtime adds Aster digits next to them)
        for n in range(4):
            g = V(wx, wy, 0) + V(*across) * 0.36
            st.append(G.box((0.02, 0.02, 0.008), bev=0.002, mat='M_Bronze').move(g[0], g[1], wl - 0.02 + n * L.WEIR_STEP))
        mover(f'A_Weir{k}', 'slide', distance=L.WEIR_STEP)
        bspec = Spec(f'A_Weir{k}', board, pivot=(wx, wy, wl - 0.1), axis=(0, 0, 1))
        specs.append(Spec(f'I_Weir{k}', st, pivot=(wx, wy, wl), children=[bspec],
                          empties=glyph_anchor(f'G_WeirLabel{k}', tuple(top + V(0, 0, 0.12)), (0, -1, 0) if wdef['axis'] == 'y' else (1, 0, 0),
                                               (1, 0, 0) if wdef['axis'] == 'y' else (0, 1, 0), 0.2, 0.06)))
    # settling basin + overflow pipe to the counterweight bucket
    b = L.BASIN
    bx, by = b['c']
    hx, hy = b['half']
    bs = []
    for (a, c) in (((bx - hx, by - hy), (bx + hx, by - hy)), ((bx + hx, by - hy), (bx + hx, by + hy)), ((bx + hx, by + hy), (bx - hx, by + hy)),
                   ((bx - hx, by + hy), (bx - hx, by - hy))):
        bs.extend(kit.coursed_wall(a, c, T, b['rim'] - 0.12, 0.26, 3510 + len(bs), course=(0.24, 0.32), length=(0.5, 0.9), bev=0.025))
        if a[1] == c[1] == by + hy:
            # (round 4) north coping: a 0.56 m gap where FB2 pours in over the wall (the channel used to run into the coping)
            for (x0c, x1c) in ((bx - hx - 0.13, bx - 0.28), (bx + 0.28, bx + hx + 0.13)):
                bs.append(kit.stone_block((x1c - x0c, 0.32, 0.12), rng, bev=0.02, seg=1).move((x0c + x1c) / 2, a[1], b['rim'] - 0.06))
            bs.append(kit.stone_block((0.56, 0.3, 0.04), rng, bev=0.01, seg=1, mat='M_Bronze').move(bx, a[1], b['rim'] - 0.1))   # worn bronze lip
            continue
        bs.append(kit.stone_block((float(np.hypot(c[0] - a[0], c[1] - a[1])) + 0.26, 0.32, 0.12), rng, bev=0.02, seg=1)
                  .xf(kit.frame_from_dir((c[0] - a[0], c[1] - a[1], 0)), ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, b['rim'] - 0.06)))
    bs.append(G.box((2 * hx - 0.3, 2 * hy - 0.3, 0.08), bev=0.0, mat='M_Paving').move(bx, by, b['floor']))
    # (bản 9b) the basin walls are solid: they had no colliders and the explorer walked through them into the basin
    for (cx_, cy_, sx_, sy_) in ((bx, by - hy, 2 * hx + 0.32, 0.32), (bx, by + hy, 2 * hx + 0.32, 0.32),
                                 (bx - hx, by, 0.32, 2 * hy + 0.32), (bx + hx, by, 0.32, 2 * hy + 0.32)):
        __import__('zones').col('Stone', (cx_, cy_, (T + b['rim']) / 2), (sx_, sy_, b['rim'] - T))
    # pipe (bronze-bound terracotta) on short piers, over the court wall to the bucket
    path = [V(p[0], p[1], 0) for p in L.BASIN_PIPE]
    z0, z1 = L.BASIN_PIPE_Z
    tot = sum(np.linalg.norm(path[i + 1] - path[i]) for i in range(len(path) - 1))
    s = 0.0
    pts = []
    for i, p in enumerate(path):
        if i:
            s += np.linalg.norm(p - path[i - 1])
        pts.append(V(p[0], p[1], z0 + (z1 - z0) * s / tot))
    bs.append(G.tube(pts, 0.085, sides=10, mat='M_Terracotta', cap='flat', nmode='smooth'))
    for i in range(len(pts) - 1):
        n = max(1, int(np.linalg.norm(pts[i + 1] - pts[i]) / 1.5))
        for k in range(n + 1):
            q = pts[i] + (pts[i + 1] - pts[i]) * (k / n)
            bs.append(kit.torus(tuple(q), tuple(unit(pts[i + 1] - pts[i])), 0.09, 0.012, seg=12, sides=4))
            if q[0] > L.COURT_EAST_WALL_X + 0.4 and not (i > 0 and k == 0):     # (round 4) corners had two coincident piers (AO-black)
                bs.append(kit.stone_block((0.22, 0.22, q[2] - 0.09 - T), rng, bev=0.02, seg=1).move(q[0], q[1], (q[2] - 0.09 + T) / 2))
    # (round 4) collars where the pipe leaves the basin wall and where it passes through the court wall, an iron
    # bracket under the overhang on the court side, and colliders over the terrace run (you used to walk through it)
    import zones as Z
    xw = L.COURT_EAST_WALL_X
    bs.append(kit.torus((bx - hx - 0.14, pts[0][1], z0), (1, 0, 0), 0.115, 0.03, seg=14, sides=6, mat='M_Bronze'))
    for xf in (xw + 0.36, xw - 0.36):
        bs.append(kit.torus((xf, pts[-1][1], z1 + 0.005), (1, 0, 0), 0.115, 0.03, seg=14, sides=6, mat='M_Bronze'))
    br_x = (pts[-1][0] + xw - 0.35) / 2
    bs.append(G.tube([V(xw - 0.35, pts[-1][1], z1 - 0.42), V(br_x, pts[-1][1], z1 - 0.1)], 0.018, sides=6, mat='M_Iron', cap='flat'))
    bs.append(G.box((0.04, 0.2, 0.03), bev=0.004, mat='M_Iron').move(br_x, pts[-1][1], z1 - 0.095))
    for i in range(len(pts) - 1):
        a, b = pts[i].copy(), pts[i + 1].copy()
        if max(a[0], b[0]) <= xw + 0.36:
            continue
        if a[0] < xw + 0.36:
            a[0] = xw + 0.36
        if b[0] < xw + 0.36:
            b[0] = xw + 0.36
        d = b - a
        Z.col('Stone', ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (T + max(a[2], b[2]) + 0.1) / 2),
              (float(np.hypot(d[0], d[1])) + 0.24, 0.26, max(a[2], b[2]) + 0.1 - T), math.degrees(math.atan2(d[1], d[0])))
    spout = pts[-1]
    bs.append(G.lathe([(0.06, 0), (0.09, 0), (0.07, 0.16), (0.05, 0.16)], 10, 'M_Bronze', nmode='smooth').rot(G.rx(math.pi)).move(spout[0], spout[1], spout[2] - 0.02))
    specs.append(Spec('ENV_Basin', bs, pivot=(bx, by, T), empties=[('P_BucketSpout', tuple(spout - V(0, 0, 0.18)))]))
    # bucket on a chain over the gallows pulley; the door rises as the bucket sinks
    bk = L.BUCKET
    bxx, byy = bk['pos']
    bt = bk['top']
    # (bản 8) an open pail: up the outside, over the rim and down the inside to the inner floor (the old profile ran
    # straight back to the axis across the rim — a lid the basin's stream poured onto)
    bucket = [G.lathe([(0, 0), (0.22, 0), (0.27, 0.42), (0.28, 0.46), (0.245, 0.46), (0.235, 0.41), (0.2, 0.05), (0, 0.05)], 16, 'M_WoodDark',
                      nmode='smooth').move(bxx, byy, bt - 0.46)]
    for zz in (bt - 0.4, bt - 0.12):
        bucket.append(kit.torus((bxx, byy, zz), (0, 0, 1), 0.255 + (zz - bt + 0.4) * 0.07, 0.012, seg=18, sides=5, mat='M_Iron'))
    bucket.append(G.tube([(bxx - 0.27, byy, bt - 0.02), (bxx, byy, bt + 0.25), (bxx + 0.27, byy, bt - 0.02)], 0.012, sides=5, mat='M_Iron', cap='flat'))
    bucket.append(G.tube([(bxx, byy, bt + 0.25), (bxx, byy, 4.05)], 0.01, sides=4, mat='M_Iron', cap='flat'))
    mover('A_Bucket', 'slide', distance=bk['drop'])
    specs.append(Spec('A_Bucket', bucket, pivot=(bxx, byy, bt), axis=(0, 0, -1), empties=[('P_BucketWater', (bxx, byy, bt - 0.08))]))
    gal = [kit.timber((16.3, 9.2, 4.05), (16.3, 8.3, 4.05), 0.14, 0.16, 3520), kit.timber((16.3, 8.6, 4.05), (16.3, 9.15, 3.5), 0.08, 0.08, 3521),
           kit.timber((16.3, byy, 4.2), (bxx - 0.15, byy, 4.2), 0.12, 0.14, 3522),
           kit.torus((bxx, byy, 4.07), (1, 0, 0), 0.09, 0.025, seg=14, sides=5, mat='M_Iron'),
           G.tube([(bxx, byy, 4.13), (15.2, 8.95, 4.12), (14.75, 9.05, 3.0)], 0.009, sides=4, mat='M_Iron', cap='flat')]
    specs.append(Spec('ENV_Gallows', gal, pivot=(16.3, 8.6, 4.0)))
    # workshop door: a plank door hung on an iron rail OUTSIDE the frame; the counterweight pulls it sideways (west)
    # along the wall. (It used to rise straight up through the lintel beam and the plank wall above.)
    wd = L.WORKSHOP_DOOR
    dx0, dx1 = wd['x']
    dy = wd['y'] - 0.2                       # in front of the frame posts (y0 - 0.09 .. y0 + 0.05)
    door = []
    nb = 5
    x0d, x1d = dx0 - 0.1, dx1 + 0.1          # overlaps the jambs by 10 cm when shut
    for k in range(nb):
        w = (x1d - x0d) / nb
        door.append(G.box((w - 0.012, 0.07, wd['h'] + 0.1), bev=0.012, mat='M_Wood', grain=2, rng=rng).move(x0d + w * (k + 0.5), dy, L.COURT + (wd['h'] + 0.1) / 2 + 0.02))
    for zz in (L.COURT + 0.45, L.COURT + wd['h'] - 0.4):
        door.append(G.box((x1d - x0d - 0.08, 0.035, 0.12), bev=0.008, mat='M_WoodDark', rng=rng).move((x0d + x1d) / 2, dy - 0.05, zz))
    # diagonal brace, two hanger straps with rollers, and a ring pull
    door.append(G.beam(V(x0d + 0.15, dy - 0.05, L.COURT + 0.55), V(x1d - 0.15, dy - 0.05, L.COURT + wd['h'] - 0.5), 0.1, 0.035, mat='M_WoodDark', rng=rng))
    rail_z = L.COURT + wd['h'] + 0.32
    for hx in (x0d + 0.35, x1d - 0.35):
        door.append(G.box((0.06, 0.015, 0.42), bev=0.004, mat='M_Iron').move(hx, dy - 0.045, L.COURT + wd['h'] + 0.02))
        door.append(kit.cylinder(V(hx, dy - 0.07, rail_z + 0.04), V(hx, dy + 0.02, rail_z + 0.04), 0.045, 12, 'M_Iron'))
    door.append(kit.torus((x1d - 0.25, dy - 0.07, L.COURT + 1.05), (0, 1, 0), 0.06, 0.012, seg=12, sides=5, mat='M_Iron'))
    slide = (x1d - x0d) + 0.15
    mover('A_WorkshopDoor', 'slide', distance=slide)
    SOLID_MOVERS.append('A_WorkshopDoor')
    specs.append(Spec('A_WorkshopDoor', door, pivot=((x0d + x1d) / 2, dy, L.COURT), axis=(-1, 0, 0)))
    # the rail and its wall brackets (static), long enough for the open door
    rail = [G.box((x1d - x0d + slide + 0.4, 0.03, 0.05), bev=0.006, mat='M_Iron').move((x0d - slide + x1d) / 2, dy + 0.0, rail_z - 0.02)]
    bx = x0d - slide - 0.1
    while bx < x1d + 0.2:
        rail.append(G.box((0.05, 0.24, 0.05), bev=0.004, mat='M_Iron').move(bx, dy + 0.1, rail_z - 0.02))
        bx += 0.9
    rail.append(G.box((0.06, 0.08, 0.14), bev=0.004, mat='M_Iron').move(x0d - slide - 0.18, dy, rail_z - 0.02))     # end stop
    specs.append(Spec('PROP_WorkshopRail', rail, pivot=((x0d + x1d) / 2, dy, rail_z)))
    # valve stele and the route stele (the old engraved route slab keeps its map; the stele stands beside it)
    specs.append(ins_panel('valve_stele', 'ValveStele', (L.VALVE_STELE[0], L.VALVE_STELE[1], T + 1.05), (0, -1, 0), (1, 0, 0), w=0.62, h=0.5, style='stele', seed=3530, floor=T))
    rs = L.ROUTE_STELE
    # stands on its own south of the map slab, facing the turntables (it used to be pushed into the slab's west end)
    specs.append(ins_panel('route_stele', 'RouteStele', (rs[0], rs[1] - 0.95, T + 0.95), (0, -1, 0), (1, 0, 0), w=0.62, h=0.45, style='stele', seed=3531, floor=T))
    # uv4 on the reservoir's south wall face
    specs.append(ins_panel('uv4', 'Uv4', (29.6, L.RESERVOIR['y'][0] - 0.02, T + 0.95), (0, -1, 0), (1, 0, 0), w=0.9, h=0.3, style='ink'))
    # story 7 (Vũ's notebook on the shelter hook), gear 2 (20 teeth) on the shelter shelf
    mx, my = L.MAINT['x'], L.MAINT['y']
    # Vũ's notebook hangs on a small plank notice board on two stakes beside the shelf (it used to hang in mid-air)
    bx = mx + 1.16
    by0, by1 = my - 1.05, my - 0.25
    board = [G.box((0.03, by1 - by0, 0.72), bev=0.006, mat='M_WoodDark', grain=2, rng=rng).move(bx + 0.015, (by0 + by1) / 2, T + 1.45)]
    for yy in (by0 + 0.06, by1 - 0.06):
        board.append(G.beam((bx + 0.058, yy, T - 0.05), (bx + 0.058, yy, T + 1.9), 0.055, 0.055, bev=0.008, mat='M_Wood', rng=rng))
        for zz in (T + 1.17, T + 1.73):
            board.append(G.bolt((bx - 0.002, yy, zz), (-1, 0, 0), r=0.009, mat='M_Iron'))
    specs.append(Spec('PROP_MaintBoard', board, pivot=(bx, (by0 + by1) / 2, T + 1.45)))
    specs.append(wall_note('I_Story7', (bx - 0.003, (by0 + by1) / 2, T + 1.47), (-1, 0, 0), region='note_3'))
    gz = T + 0.08 + 0.07 + 0.035
    specs.append(Spec('I_Gear2', P2.xform(M.gear_item(2), 50, (mx + 0.9, my + 0.55, gz)), pivot=(mx + 0.9, my + 0.55, gz)))
    # fall gate: the loose slab on the reservoir's north rim (shown by Mai's mark), the chain and the gate on the cliff lip
    fg = L.FALL_GATE
    fx, fy = fg['slab']
    rim = L.RESERVOIR['rim']
    slabp = [kit.stone_block((0.6, 0.42, 0.08), rng, bev=0.015, seg=1, chip=0.4).move(fx, fy, rim + 0.04)]
    # the lever stands on the rim beside the slab, in an iron collar (it used to pass through the slab and, pulled, sweep
    # through the rim stone)
    lx = fx + 0.48
    lever = [kit.cylinder((lx, fy, rim + 0.02), (lx, fy, rim + 0.62), 0.025, 8, 'M_Iron'),
             G.lathe([(0, 0), (0.035, 0), (0.04, 0.12), (0, 0.13)], 8, 'M_WoodDark', nmode='smooth').move(lx, fy, rim + 0.62)]
    mover('A_FallSlab', 'hinge', angle=-110.0)
    mover('A_FallLever', 'hinge', angle=70.0)
    mover('A_FallGateTop', 'slide', distance=0.55)
    wf = L.WATERFALL
    # the gate hangs in two bronze guides on the facade face, right in front of the spout's mouth (it used to sit inside the
    # rock above the spout); closing it drops it 0.55 m over the mouth
    gy = wf['lip_y'] - 0.3
    top_gate = [G.box((1.3, 0.12, 0.6), bev=0.015, seg=2, mat='M_WoodDark', rng=rng).move(wf['x'], gy, wf['top'] + 0.62),
                G.box((1.36, 0.14, 0.08), bev=0.01, mat='M_Bronze').move(wf['x'], gy, wf['top'] + 0.95)]
    specs.append(Spec('A_FallGateTop', top_gate, pivot=(wf['x'], gy, wf['top'] + 0.62), axis=(0, 0, -1)))
    guides = []
    for sx in (-1, 1):
        guides.append(G.box((0.08, 0.36, 1.35), bev=0.01, mat='M_Bronze', rng=rng).move(wf['x'] + sx * 0.7, gy + 0.12, wf['top'] + 0.38))
    guides.append(G.box((1.52, 0.36, 0.08), bev=0.01, mat='M_Bronze').move(wf['x'], gy + 0.12, wf['top'] + 1.09))
    # the pull chain runs from the lever's collar up to an eye on the east guide's face (static: as part of the lever it swung
    # through the air when the lever was pulled, and its end sat inside the guide)
    eye = (wf['x'] + 0.7, gy - 0.085, wf['top'] + 0.15)
    guides.append(kit.torus(eye, (1, 0, 0), 0.03, 0.008, seg=12, sides=5, mat='M_Iron'))
    specs.append(Spec('PROP_FallGateGuides', guides, pivot=(wf['x'], gy, wf['top'])))
    specs.append(Spec('PROP_FallChain', [G.tube([(lx + 0.07, fy, rim + 0.07), (lx + 0.07, fy + 0.04, rim + 0.6), (fx - 0.2, fy + 0.6, rim + 2.0),
                                                 (eye[0], eye[1] - 0.03, eye[2] - 0.02)], 0.012, sides=4, mat='M_Iron', cap='flat')],
                      pivot=(lx, fy, rim)))
    specs.append(Spec('I_FallGate', [kit.torus((fx, fy, rim + 0.005), (0, 0, 1), 0.3, 0.012, seg=12, sides=4, mat='M_Iron'),
                                     G.lathe([(0, 0), (0.07, 0), (0.07, 0.06), (0.03, 0.07), (0, 0.07)], 12, 'M_Iron', nmode='flat').move(lx, fy, rim)],
                      pivot=(fx, fy, rim),
                      children=[Spec('A_FallSlab', slabp, pivot=(fx - 0.3, fy, rim), axis=(0, 1, 0)),
                                Spec('A_FallLever', lever, pivot=(lx, fy, rim + 0.06), axis=(1, 0, 0))],
                      empties=[('P_MaiMark1', (fx + 0.05, fy - 0.3, rim + 0.01))]))
    specs.append(note_spec('I_Story8', (fx - 0.62, fy, rim + 0.002), 30, 'note_3', 8))     # on the rim west of the slab (at +0.9 it hung over the corner)
    return specs


# ============================================================================ WORKSHOP: gears, drawer, gear dial, wall clock (shrine 2)
def workshop_mechs():
    specs = []
    rng = random.Random(3601)
    W = L.WORKSHOP
    bx, by = W['bench']
    specs.append(Spec('I_Gear3', P2.xform(M.gear_item(3), 15, (bx - 0.2, by - 0.05, L.COURT + 0.9 + 0.04)), pivot=(bx - 0.2, by - 0.05, L.COURT + 0.94)))
    sx, sy = W['shelf']
    shelf_z = L.COURT + 0.62 + 0.07
    specs.append(Spec('I_Gear1', P2.xform(M.gear_item(1), 40, (sx - 0.3, sy - 0.02, shelf_z + 0.035)), pivot=(sx - 0.3, sy - 0.02, shelf_z + 0.035)))
    cx, cy = W['crate']
    specs.append(Spec('I_Gear0', P2.xform(M.gear_item(0), 70, (cx + 0.05, cy + 0.02, L.COURT + 0.4)), pivot=(cx + 0.05, cy + 0.02, L.COURT + 0.4)))
    # gear dial (target ratio) on the board's top rail
    s0 = V(*L.SOCKET0)
    specs.append(ins_panel('gear_dial', 'GearDial', (L.GEAR_PLANE_X + 0.25, 12.6, 3.5), (-1, 0, 0), (0, -1, 0), w=0.7, h=0.22, style='wall', seed=3602))   # clear of the bronze top bar
    # drawer under the workbench: three Aster digit wheels, slides out when the code is right
    dc = V(*L.DRAWER['c'])
    body = [G.box((0.62, 0.05, 0.22), bev=0.01, mat='M_WoodDark', rng=rng).move(dc[0], dc[1] - 0.02, dc[2]),
            G.box((0.58, 0.42, 0.04), bev=0.006, mat='M_Wood', rng=rng).move(dc[0], dc[1] + 0.2, dc[2] - 0.09),
            kit.torus((dc[0] + 0.22, dc[1] - 0.06, dc[2]), (0, 1, 0), 0.03, 0.008, seg=10, sides=4, mat='M_Bronze')]
    # (bản 9b) a real drawer box: sides and a back (it was a front board on a tray)
    for sx_ in (-1, 1):
        body.append(G.box((0.02, 0.4, 0.15), bev=0.004, mat='M_Wood', rng=rng).move(dc[0] + sx_ * 0.28, dc[1] + 0.21, dc[2] - 0.0))
    body.append(G.box((0.54, 0.02, 0.15), bev=0.004, mat='M_Wood', rng=rng).move(dc[0], dc[1] + 0.4, dc[2] - 0.0))
    wheels = []
    for k in range(3):
        wx = dc[0] - 0.16 + k * 0.1
        wh = G.lathe([(0, -0.025), (0.05, -0.025), (0.055, 0), (0.05, 0.025), (0, 0.025)], 8, 'M_Bronze', nmode='flat', phase=math.pi / 8)
        wh.rot(G.ry(math.pi / 2)).move(wx, dc[1] - 0.07, dc[2] + 0.02)
        wheels.append(Spec(f'A_DrawerWheel{k}', [wh], pivot=(wx, dc[1] - 0.07, dc[2] + 0.02), axis=(1, 0, 0)))
        mover(f'A_DrawerWheel{k}', 'step', angle=45.0)
    # (bản 8) the lens lies in the drawer as its own pickup (I_DrawerLens, moves out with the drawer): opening the drawer
    # shows it, E takes it
    lens = [G.lathe([(0, 0), (0.04, 0), (0.042, 0.012), (0, 0.016)], 16, 'M_Glass', nmode='smooth').move(dc[0] - 0.05, dc[1] + 0.2, dc[2] - 0.07),
            kit.torus((dc[0] - 0.05, dc[1] + 0.2, dc[2] - 0.062), (0, 0, 1), 0.043, 0.008, seg=16, sides=5)]
    lens_spec = Spec('I_DrawerLens', lens, pivot=(dc[0] - 0.05, dc[1] + 0.2, dc[2] - 0.065))
    drawer = Spec('A_Drawer', body, pivot=tuple(dc), axis=(0, -1, 0), children=wheels + [lens_spec])
    mover('A_Drawer', 'slide', distance=0.34)
    # (bản 9b) the drawer runs in a closed carcass hung under the bench top (sides, back, bottom, a front rail), so the lock
    # means something: there was nothing round the drawer, it could be reached from either side
    zb_, zt_ = dc[2] - 0.135, L.COURT + 0.81
    carcass = [G.box((0.025, 0.5, zt_ - zb_), bev=0.004, mat='M_WoodDark', rng=rng).move(dc[0] + sx_ * 0.335, dc[1] + 0.25, (zb_ + zt_) / 2) for sx_ in (-1, 1)]
    carcass.append(G.box((0.695, 0.5, 0.025), bev=0.004, mat='M_WoodDark', rng=rng).move(dc[0], dc[1] + 0.25, zb_ - 0.0125))
    carcass.append(G.box((0.695, 0.025, zt_ - zb_ + 0.025), bev=0.004, mat='M_WoodDark', rng=rng).move(dc[0], dc[1] + 0.5, (zb_ + zt_) / 2 - 0.0125))
    carcass.append(G.box((0.72, 0.035, 0.03), bev=0.005, mat='M_WoodDark', rng=rng).move(dc[0], dc[1] + 0.012, zb_ - 0.01))
    specs.append(Spec('I_Drawer', carcass, pivot=tuple(dc), children=[drawer],
                      empties=glyph_anchor('G_DrawerPlate', (dc[0], dc[1] - 0.075, dc[2] + 0.085), (0, -1, 0), (1, 0, 0), 0.2, 0.03)))
    specs.append(Spec('I_Ins_drawer_plate', [G.box((0.44, 0.012, 0.06), bev=0.002, mat='M_Bronze').move(dc[0], dc[1] - 0.07, dc[2] + 0.085)],
                      pivot=(dc[0], dc[1] - 0.07, dc[2] + 0.085)))
    # Vũ's drawing on the west wall, uv2 near the board
    specs.append(wall_note('I_Story6', (W['x'][0] + 0.32, 17.4, L.COURT + 1.65), (1, 0, 0), w=0.5, h=0.4, region='note_2'))
    specs.append(ins_panel('uv2', 'Uv2', (L.GEAR_PLANE_X + 0.44, 15.35, L.COURT + 1.65), (-1, 0, 0), (0, -1, 0), w=0.8, h=0.3, style='ink'))   # on the wall face, above the machine lever
    # wall clock with two hands (shrine 2)
    gc = L.GEAR_CLOCK
    c = V(*gc['c'])
    face = [kit.torus(tuple(c), (-1, 0, 0), gc['r'], 0.04, seg=36, sides=8),
            G.lathe([(0, 0), (gc['r'], 0), (gc['r'], 0.03), (0, 0.03)], 32, 'M_Sandstone', nmode='smooth').rot(G.ry(-math.pi / 2)).move(c[0] + 0.03, c[1], c[2])]
    for k in range(8):
        a = TAU * k / 8
        face.append(G.box((0.02, 0.05, 0.05), bev=0.005, mat='M_Bronze').move(c[0] - 0.01, c[1] + math.sin(a) * gc['r'] * 0.82, c[2] + math.cos(a) * gc['r'] * 0.82))
    hands = []
    for k, (ln, wd_) in enumerate(((0.3, 0.05), (0.44, 0.03))):
        hp = [G.box((0.012, wd_, ln), bev=0.004, mat='M_Bronze').move(c[0] - 0.03 - k * 0.015, c[1], c[2] + ln / 2 - 0.04)]
        # (round 5) axis +x: seen from the room (looking +x) each step turns the hand CLOCKWISE (it used to run backwards)
        hands.append(Spec(f'A_Shrine2Hand{k}', hp, pivot=tuple(c), axis=(1, 0, 0)))
        mover(f'A_Shrine2Hand{k}', 'step', angle=45.0)
    panel = [G.box((0.04, 0.42, 0.3), bev=0.006, mat='M_WoodDark', rng=rng).move(c[0] - 0.02, c[1], c[2] - gc['r'] - 0.3)]
    mover('A_Shrine2Panel', 'slide', distance=0.32)
    specs.append(Spec('ENV_Shrine2Clock', face, pivot=tuple(c), children=hands + [Spec('A_Shrine2Panel', panel, pivot=(c[0], c[1], c[2] - gc['r'] - 0.3), axis=(0, 1, 0))],
                      empties=[('P_ShrineReward2', (c[0] - 0.12, c[1], c[2] - gc['r'] - 0.32))]))
    for k in range(2):
        hc = c + V(-0.12, (1 - k * 2) * (gc['r'] + 0.25), -0.25)       # hour knob (0) on the viewer's left, minute knob on the right
        specs.append(Spec(f'I_Shrine2_{k}', [G.lathe([(0, 0), (0.06, 0), (0.07, 0.04), (0.05, 0.08), (0, 0.08)], 10, 'M_Bronze', nmode='smooth')
                                                .rot(G.ry(-math.pi / 2)).move(*hc)], pivot=tuple(hc)))
    specs.append(ins_panel('shrine2', 'Shrine2', c + V(-0.01, 0, gc['r'] + 0.32), (-1, 0, 0), (0, -1, 0), w=0.7, h=0.24, style='wall', seed=3603))
    return specs


# ============================================================================ SANCTUARY: valves, regulator, diorama, dawn ritual, altar
def sanctuary_mechs():
    specs = [M.final_valve(i) for i in range(3)] + M.regulator_gates()
    for i in range(3):
        mover(f'A_FinalWheel{i}', 'spin', angle=540.0)
        mover(f'A_Regulator{i}', 'slide', distance=0.45)
    # the diorama becomes an interactable (bronze rail around the miniature); the miniature itself stays ENV_Diorama
    S = L.SANCT
    dx, dy = S['diorama']
    sx_, sy_ = S['diorama_size']
    top = S['diorama_top']
    rail = []
    for (a, b) in (((dx - sx_ / 2, dy - sy_ / 2), (dx + sx_ / 2, dy - sy_ / 2)), ((dx + sx_ / 2, dy + sy_ / 2), (dx - sx_ / 2, dy + sy_ / 2))):
        rail.append(G.tube([(a[0], a[1], top + 0.05), (b[0], b[1], top + 0.05)], 0.02, sides=6, mat='M_Bronze', cap='round'))
    specs.append(Spec('I_Diorama', rail, pivot=(dx, dy, top), empties=[('P_DioramaView', (dx, dy - 2.6, top + 1.2))]))
    # dawn mirrors (cloth-covered until chapter III), the star basin and its sluice
    dw = L.dawn()
    zf = L.PODIUM
    for k, (m, n0) in enumerate(zip(dw['mirrors'], dw['normal0'])):
        rr = random.Random(3700 + k)
        c = V(m[0], m[1], L.DAWN_Z['mirror'])
        st = [kit.stone_block((0.6, 0.6, c[2] - 0.45 - zf), rr, bev=0.04, seg=2, chip=0.2).move(c[0], c[1], (zf + c[2] - 0.45) / 2),
              kit.stone_block((0.72, 0.72, 0.08), rr, bev=0.02, seg=2).move(c[0], c[1], c[2] - 0.41)]
        st.append(kit.torus((c[0], c[1], c[2] - 0.36), (0, 0, 1), 0.22, 0.02, seg=24, sides=6))
        n = V(*n0)
        side = np.cross(V(0, 0, 1), n)
        yk = [G.lathe([(0, 0), (0.2, 0), (0.21, 0.04), (0.16, 0.07), (0, 0.08)], 20, 'M_Bronze', nmode='smooth').move(c[0], c[1], c[2] - 0.36)]
        for sx in (-1, 1):
            tp = c + side * sx * 0.45
            bp = V(c[0], c[1], c[2] - 0.28) + side * sx * 0.12
            yk.append(G.tube([bp, tp], 0.025, sides=7, mat='M_Bronze', cap='round'))
        yk.append(kit.torus(tuple(c), tuple(n), 0.4, 0.04, seg=36, sides=8))
        gl = G.lathe([(0, 0), (0.38, 0), (0.38, 0.012), (0, 0.016)], 36, 'M_Mirror', nmode='smooth')
        gl.xf(G.frame_z(n), c - n * 0.006)
        yk.append(gl)
        bk = G.lathe([(0, 0), (0.37, 0), (0.32, 0.04), (0.1, 0.06), (0, 0.065)], 28, 'M_Bronze', nmode='smooth')
        bk.xf(G.frame_z(-n), c - n * 0.012)
        yk.append(bk)
        yoke = Spec(f'A_DawnYoke{k}', yk, pivot=tuple(c), axis=(0, 0, 1), empties=[(f'A_DawnYoke{k}_N', tuple(c + n))])
        mover(f'A_DawnYoke{k}', 'step', angle=45.0)
        cloth = []
        cl = G.lathe([(0, -0.5), (0.48, -0.42), (0.52, 0.1), (0.4, 0.45), (0, 0.55)], 14, 'M_Canvas', nmode='smooth').move(c[0], c[1], c[2] - 0.05)
        cloth.append(cl)
        cloth.append(kit.torus((c[0], c[1], c[2] - 0.42), (0, 0, 1), 0.47, 0.012, seg=16, sides=4, mat='M_Rope'))
        mover(f'A_DawnCloth{k}', 'slide', distance=1.2)
        specs.append(Spec(f'I_DawnMirror{k}', st, pivot=(c[0], c[1], zf), children=[yoke, Spec(f'A_DawnCloth{k}', cloth, pivot=tuple(c), axis=(0, 0, 1))]))
    sb = L.STAR_BASIN
    tc = V(sb['c'][0], sb['c'][1], zf)
    plat = [G.lathe([(0, 0), (sb['platform_r'], 0), (sb['platform_r'], sb['top'] - zf - 0.05), (sb['platform_r'] - 0.06, sb['top'] - zf), (0, sb['top'] - zf)],
                    8, 'M_Sandstone', nmode='weighted', phase=math.pi / 8).move(*tc)]
    # eight-pointed star rim (bronze inlay) around the basin
    star = []
    for k in range(16):
        a = TAU * k / 16
        rr = sb['r'] * (1.0 if k % 2 == 0 else 0.62)
        star.append((tc[0] + math.cos(a) * rr, tc[1] + math.sin(a) * rr, sb['top'] + 0.012))
    plat.append(G.tube(star, 0.025, sides=6, mat='M_Bronze', closed=True, nmode='smooth'))
    plat.append(G.lathe([(0, 0), (sb['r'] * 0.7, 0), (sb['r'] * 0.72, 0.02), (0, 0.02)], 16, 'M_Rock', nmode='smooth').move(tc[0], tc[1], sb['top'] - 0.22))
    for s_ in range(4):
        a = TAU * s_ / 4 + TAU / 8
        plat.append(G.box((0.12, 0.12, 0.03), bev=0.01, mat='M_Bronze').move(tc[0] + math.cos(a) * (sb['platform_r'] - 0.18), tc[1] + math.sin(a) * (sb['platform_r'] - 0.18), sb['top'] + 0.015))
    specs.append(Spec('ENV_StarBasin', plat, pivot=tuple(tc), empties=[(f'P_StarSegment{s_}', (tc[0] + math.cos(TAU * s_ / 4 + TAU / 8) * (sb['platform_r'] - 0.18),
                                                                                         tc[1] + math.sin(TAU * s_ / 4 + TAU / 8) * (sb['platform_r'] - 0.18), sb['top'] + 0.04)) for s_ in range(4)]
                      + [('P_StarCentre', (tc[0], tc[1], sb['top'] + 0.05))]))
    ss = L.STAR_SLUICE
    # (bản 8) the lever's bronze plate is fixed flat on the front face of a waist-high stone post turned to face the
    # basin. The lever used to sit on the top corner of an axis-aligned block whose faces were 45 deg off the lever's own
    # facing: half the plate stood up in the air above the block, the other half sank into its corner.
    ln = unit(V(-1, -1, 0))
    piv = V(ss[0], ss[1], zf + 0.95)
    lv = lever_spec('I_StarSluice', tuple(piv), tuple(ln), seed=3710)
    post_h = 1.32
    pc = piv - ln * (0.1375 + 0.2)
    Fp = kit.frame_from_dir(ln)
    rr = random.Random(3711)
    lv.parts.append(kit.stone_block((0.4, 0.46, post_h), rr, bev=0.03, seg=2, chip=0.2).xf(Fp, V(pc[0], pc[1], zf + post_h / 2)))
    lv.parts.append(kit.stone_block((0.48, 0.54, 0.07), rr, bev=0.02, seg=2, chip=0.1).xf(Fp, V(pc[0], pc[1], zf + post_h + 0.035)))
    lv.parts.append(kit.stone_block((0.5, 0.56, 0.08), rr, bev=0.02, seg=2, chip=0.1).xf(Fp, V(pc[0], pc[1], zf + 0.04)))
    import zones as Z
    Z.col('Stone', (pc[0], pc[1], zf + (post_h + 0.07) / 2), (0.42, 0.5, post_h + 0.07), math.degrees(math.atan2(ln[1], ln[0])))
    specs.append(lv)
    # sun drum on the roof ridge + the four ceiling apertures (bronze oculi)
    sd = L.SUN_DRUM
    dcn = V(*sd['c'])
    drum = [kit.cylinder(dcn - V(0.0, 0.0, 0.45), dcn + V(0, 0, 0.45), sd['r'], 20, 'M_Bronze'),
            kit.torus(tuple(dcn + V(0, 0, 0.46)), (0, 0, 1), sd['r'] + 0.02, 0.04, seg=24, sides=6)]
    for k in range(4):
        a = TAU * k / 4
        drum.append(G.box((0.3, 0.06, 0.4), bev=0.01, mat='M_Glass').move(dcn[0] + math.cos(a) * (sd['r'] + 0.01), dcn[1] + math.sin(a) * (sd['r'] + 0.01), dcn[2]))
    mover('A_SunDrum', 'spin', angle=90.0)
    specs.append(Spec('A_SunDrum', drum, pivot=tuple(dcn), axis=(0, 0, 1)))
    ap_parts = []
    ap_empties = []
    zc = L.DAWN_Z['aperture']
    for k, a in enumerate(dw['apertures']):
        ap_parts.append(kit.torus((a[0], a[1], zc), (0, 0, 1), 0.22, 0.04, seg=24, sides=6))
        ap_parts.append(G.lathe([(0, 0), (0.2, 0), (0.2, 0.01), (0, 0.01)], 16, 'M_Glass', nmode='smooth').move(a[0], a[1], zc + 0.02))
        ap_empties.append((f'P_DawnAperture{k}', (a[0], a[1], zc - 0.05)))
        # (round 5) a bronze light well from each oculus up through the roof: the rings used to hang in the dark,
        # 1-2.5 m under the roof, with nothing above them
        S_ = L.SANCT
        e_, r_ = S_['roof_eave'] + 0.1, S_['ridge'] + 0.05
        half = S_['walls_x'][1] + 0.1
        ztop = e_ + (r_ - e_) * (1 - abs(a[0]) / half) - 0.04
        hh = ztop - (zc + 0.03)
        ap_parts.append(G.lathe([(0.2, 0.002), (0.25, 0), (0.25, hh), (0.2, hh), (0.2, 0.004)], 18, 'M_Bronze', nmode='smooth').move(a[0], a[1], zc + 0.03))
    specs.append(Spec('ENV_DawnApertures', ap_parts, pivot=(0, 19.4, zc), empties=ap_empties, ao=False))
    # the altar slab (bệ thờ) over the stair from the stele room; in chapter III its chain tips it up against the east wall
    al = L.ALTAR
    sx_, sy_, sz_ = al['size']
    ac = V(al['c'][0], al['c'][1], zf)
    rr = random.Random(3720)
    altar = [kit.stone_block((sx_, sy_, sz_), rr, bev=0.04, seg=2, chip=0.15).move(ac[0], ac[1], zf + sz_ / 2)]
    # raised border + carved sun on the top face, two bronze offering bowls and an incense trough (they ride with the slab)
    for (a, b) in (((ac[0] - sx_ / 2 + 0.06, ac[1] - sy_ / 2 + 0.06), (ac[0] + sx_ / 2 - 0.06, ac[1] - sy_ / 2 + 0.06)),
                   ((ac[0] + sx_ / 2 - 0.06, ac[1] + sy_ / 2 - 0.06), (ac[0] - sx_ / 2 + 0.06, ac[1] + sy_ / 2 - 0.06))):
        altar.append(G.box((abs(b[0] - a[0]) + 0.04, 0.06, 0.03), bev=0.01, mat='M_Sandstone').move((a[0] + b[0]) / 2, a[1], zf + sz_ + 0.015))
    u0, v0, u1, v1 = M.carved_cell('sun')
    altar.append(M.quad((ac[0] - 0.42, ac[1] - 0.42, zf + sz_ + 0.004), (ac[0] + 0.42, ac[1] - 0.42, zf + sz_ + 0.004),
                        (ac[0] + 0.42, ac[1] + 0.42, zf + sz_ + 0.004), (ac[0] - 0.42, ac[1] + 0.42, zf + sz_ + 0.004),
                        [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 'M_Carved'))
    for k, dy in enumerate((-1.15, 1.15)):
        altar.append(G.lathe([(0, 0), (0.09, 0), (0.13, 0.05), (0.14, 0.08), (0.12, 0.085), (0, 0.03)], 16, 'M_Bronze', nmode='smooth')
                     .move(ac[0], ac[1] + dy, zf + sz_))
    altar.append(G.box((0.5, 0.12, 0.06), bev=0.015, mat='M_Terracotta').move(ac[0] - 0.2, ac[1] + 0.7, zf + sz_ + 0.03))
    # chain eyes on the east edge (the counterweight chain runs down through the wall)
    for dy in (-1.2, 1.2):
        altar.append(kit.torus((ac[0] + sx_ / 2 - 0.05, ac[1] + dy, zf + sz_ - 0.02), (0, 1, 0), 0.05, 0.012, seg=12, sides=5, mat='M_Iron'))
    mover('A_Altar', 'hinge', angle=al['angle'])
    SOLID_MOVERS.append('A_Altar')
    specs.append(Spec('A_Altar', altar, pivot=(al['hinge_x'], ac[1], zf), axis=(0, 1, 0)))
    specs.append(artifact_spec(8, (-5.4, 23.0, zf), yaw=30))
    return specs


# ============================================================================ BEHIND THE FALL and the OBSERVATORY
def fall_obs_mechs():
    specs = []
    rng = random.Random(3801)
    al = L.ALCOVE
    T = al['floor']
    # four bronze eyes (lit by the focus beam in direction order)
    for k, (ex, ey, ez) in L.EYES.items():
        to_c = unit(V(al['c'][0] - ex, al['c'][1] - ey, 0))
        st = [kit.torus((ex, ey, ez), tuple(to_c), 0.2, 0.05, seg=24, sides=8),
              G.lathe([(0, 0), (0.16, 0), (0.17, 0.05), (0.12, 0.1), (0, 0.11)], 18, 'M_Bronze', nmode='smooth').xf(G.frame_z(-to_c), (ex, ey, ez) - to_c * 0.02)]
        for a in range(8):
            ang = TAU * a / 8
            F = G.frame_z(to_c)
            p0 = V(ex, ey, ez) + F @ V(math.cos(ang) * 0.26, math.sin(ang) * 0.26, 0)
            p1 = V(ex, ey, ez) + F @ V(math.cos(ang) * 0.36, math.sin(ang) * 0.36, 0)
            st.append(G.tube([p0, p1], 0.014, sides=5, mat='M_Bronze', cap='round'))
        glow = [G.lathe([(0, 0), (0.1, 0), (0.08, 0.04), (0, 0.06)], 14, 'M_Lumen', nmode='smooth').xf(G.frame_z(to_c), (ex, ey, ez) + to_c * 0.04)]
        specs.append(Spec(f'I_Eye{k}', st, pivot=(ex, ey, ez), children=[Spec(f'A_EyeGlow{k}', glow, pivot=(ex, ey, ez), ao=False)]))
    # iron grate in the passage through the facade: shut while the fall runs (the alcove belongs to the night chapter)
    ag = L.ALCOVE_GRATE
    gx = al['c'][0]
    grate = []
    nb = 11
    for i in range(nb):
        x = gx - ag['half'] + 0.06 + i * (2 * ag['half'] - 0.12) / (nb - 1)
        grate.append(G.box((0.032, 0.032, ag['h'] - 0.04), bev=0.004, mat='M_Iron').move(x, ag['y'], T + ag['h'] / 2 + 0.02))
        grate.append(G.lathe([(0, 0), (0.022, 0), (0, 0.07)], 6, 'M_Iron', nmode='flat').move(x, ag['y'], T + 0.01 - 0.07))
    for zz in (T + 0.32, T + 1.3, T + ag['h'] - 0.08):
        grate.append(G.box((2 * ag['half'] - 0.02, 0.05, 0.06), bev=0.006, mat='M_Iron').move(gx, ag['y'], zz))
    for sx in (-1, 1):
        grate.append(G.box((0.06, 0.07, ag['h']), bev=0.008, mat='M_Iron').move(gx + sx * (ag['half'] - 0.03), ag['y'], T + ag['h'] / 2))
    mover('A_AlcoveGrate', 'slide', distance=ag['lift'])
    SOLID_MOVERS.append('A_AlcoveGrate')
    specs.append(Spec('A_AlcoveGrate', grate, pivot=(gx, ag['y'], T), axis=(0, 0, 1)))
    # bronze door at the back of the alcove (slides up into the rock), carved with the order of the eyes
    dy = al['door_y']
    door = [G.box((1.3, 0.14, 2.2), bev=0.02, seg=2, mat='M_Bronze', rng=rng).move(al['c'][0], dy, T + 1.12)]
    for zz in (T + 0.35, T + 1.9):
        door.append(G.box((1.36, 0.05, 0.08), bev=0.01, mat='M_Bronze').move(al['c'][0], dy - 0.09, zz))
    mover('A_ObsDoor', 'slide', distance=2.25)
    SOLID_MOVERS.append('A_ObsDoor')
    # (bản 8) the carving belongs to the door: it rides up into the rock with it (it was a separate panel that stayed
    # hanging in the doorway once the door had lifted)
    eyes_panel = ins_panel('eyes_order', 'EyesOrder', (al['c'][0], dy - 0.08, T + 1.25), (0, -1, 0), (1, 0, 0), w=0.9, h=0.3, style='none')
    specs.append(Spec('A_ObsDoor', door, pivot=(al['c'][0], dy, T + 0.02), axis=(0, 0, 1), children=[eyes_panel]))
    specs.append(note_spec('I_Story9', (al['c'][0] - 1.1, al['c'][1] - 0.6, T + 0.002), 20, 'note_2', 9))
    # observatory: stele, armillary sphere, star rule, sky seat, moon mirror, statue (artifact 10)
    O = L.OBS
    zf = O['floor']
    specs.append(ins_panel('obs_stele', 'ObsStele', (L.OBS_STELE[0], L.OBS_STELE[1], zf + 1.15), (0, -1, 0), (1, 0, 0), w=0.8, h=0.6, style='stele', seed=3802, floor=zf))
    am = L.ARMILLARY
    ac = V(am['c'][0], am['c'][1], zf + 1.35)
    base = [G.lathe([(0, 0), (0.42, 0), (0.42, 0.18), (0.18, 0.3), (0.12, 0.9), (0.2, 1.0), (0, 1.0)], 16, 'M_Sandstone', nmode='weighted').move(ac[0], ac[1], zf)]
    base.append(kit.torus(tuple(ac), (0, 0, 1), am['r'] + 0.08, 0.025, seg=40, sides=6))
    for k in range(8):
        a = TAU * k / 8
        base.append(G.box((0.05, 0.05, 0.03), bev=0.006, mat='M_Bronze').move(ac[0] + math.cos(a) * (am['r'] + 0.1), ac[1] + math.sin(a) * (am['r'] + 0.1), ac[2] + 0.03))
    ring_az = [kit.torus(tuple(ac), (0, 0, 1), am['r'], 0.03, seg=40, sides=6),
               G.box((0.06, 0.12, 0.06), bev=0.01, mat='M_Bronze').move(ac[0] + am['r'], ac[1], ac[2])]
    ring_alt = [kit.torus(tuple(ac), (0, 1, 0), am['r'] * 0.78, 0.028, seg=36, sides=6),
                kit.cylinder(ac - V(0, 0, am['r'] * 0.78), ac + V(0, 0, am['r'] * 0.78), 0.015, 8, 'M_Iron'),
                G.lathe([(0, 0), (0.08, 0), (0.06, 0.06), (0, 0.08)], 10, 'M_Bronze', nmode='smooth').move(ac[0] + am['r'] * 0.78, ac[1], ac[2])]
    mover('A_ArmRing0', 'step', angle=45.0)
    mover('A_ArmRing1', 'step', angle=45.0)
    alt_spec = Spec('A_ArmRing1', ring_alt, pivot=tuple(ac), axis=(0, 1, 0))
    az_spec = Spec('A_ArmRing0', ring_az, pivot=tuple(ac), axis=(0, 0, 1), children=[alt_spec])
    specs.append(Spec('ENV_Armillary', base, pivot=(ac[0], ac[1], zf), children=[az_spec]))
    for k, off in enumerate((V(0.0, -1.25, -0.5), V(1.25, 0.0, -0.5))):
        hc = ac + off
        specs.append(Spec(f'I_Armillary{k}', [G.lathe([(0, 0), (0.07, 0), (0.08, 0.05), (0.05, 0.1), (0, 0.1)], 12, 'M_Bronze', nmode='smooth').move(*hc),
                                              kit.stone_block((0.3, 0.3, hc[2] - zf), random.Random(3810 + k), bev=0.03, seg=2).move(hc[0], hc[1], (hc[2] + zf) / 2)],
                          pivot=tuple(hc)))
    sr = L.STAR_RULE
    rule = [G.box((0.5, 0.05, 0.012), bev=0.004, mat='M_Bronze', rng=rng).move(0, 0, 0.006)]
    for k in range(9):
        rule.append(G.box((0.01, 0.04 if k % 2 else 0.05, 0.004), bev=0.0, mat='M_Iron').move(-0.22 + k * 0.055, 0, 0.014))
    specs.append(Spec('I_StarRule', P2.xform(rule, 15, sr), pivot=tuple(sr)))
    seat = V(L.SKY_SEAT[0], L.SKY_SEAT[1], zf)
    st = [kit.stone_block((1.2, 0.6, 0.45), rng, bev=0.04, seg=2).move(seat[0], seat[1], zf + 0.22),
          kit.stone_block((1.2, 0.18, 0.95), rng, bev=0.04, seg=2).rot(G.rx(-0.35)).move(seat[0], seat[1] + 0.32, zf + 0.75)]
    specs.append(Spec('I_SkyAr', st, pivot=tuple(seat + V(0, 0, 0.6)), empties=[('P_SkyView', tuple(seat + V(0, -0.2, 1.3)))]))
    mm = L.MOON_MIRROR
    mc = V(*mm['c'])
    to_pool = unit(V(L.POOL['center'][0] - mc[0], L.POOL['center'][1] - mc[1], L.POOL['full'] - mc[2]))
    rest = unit(V(0.2, 1.0, 0.25))           # faces the sky (away from the pool) until the armillary is set
    mount = [kit.stone_block((0.9, 0.9, mc[2] - zf - 0.9), rng, bev=0.04, seg=2).move(mc[0], mc[1], (mc[2] - 0.9 + zf) / 2),
             kit.torus((mc[0], mc[1], mc[2] - 0.86), (0, 0, 1), 0.36, 0.035, seg=24, sides=6)]
    mir = [kit.torus(tuple(mc), tuple(rest), mm['r'] + 0.02, 0.05, seg=40, sides=8)]
    g2 = G.lathe([(0, 0), (mm['r'], 0), (mm['r'], 0.015), (0, 0.02)], 40, 'M_Mirror', nmode='smooth')
    g2.xf(G.frame_z(rest), mc - rest * 0.008)
    mir.append(g2)
    b2 = G.lathe([(0, 0), (mm['r'], 0), (mm['r'] * 0.8, 0.06), (0, 0.08)], 32, 'M_Bronze', nmode='smooth')
    b2.xf(G.frame_z(-rest), mc - rest * 0.016)
    mir.append(b2)
    # hinge about a tilted axis that takes `rest` onto the bisector toward the pool
    target = unit(to_pool + V(0, 0, 0.0))
    axis = unit(np.cross(rest, target))
    ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(rest, target))))))
    mover('A_MoonMirror', 'hinge', angle=ang)
    specs.append(Spec('ENV_MoonMount', mount, pivot=(mc[0], mc[1], zf), children=[Spec('A_MoonMirror', mir, pivot=tuple(mc), axis=tuple(axis))],
                      empties=[('P_MoonBeamFrom', tuple(mc)), ('P_MoonBeamTo', (L.POOL['center'][0], L.POOL['center'][1], L.POOL['full']))]))
    specs.append(artifact_spec(10, (L.OBS_DOME['c'][0] + 0.9, L.OBS_DOME['c'][1] + 0.6, zf + 0.75), yaw=200))
    return specs


# ============================================================================ CISTERN, SURVEY CAMP, STELE ROOM, DIG
def cistern_mechs():
    specs = []
    rng = random.Random(3901)
    C = L.CISTERN
    zf = C['floor']
    # sluice levers (shared counterweight chain) and their flood gates
    for k, (lx, ly) in L.LEVERS.items():
        specs.append(lever_spec(f'I_Sluice{k}', (lx, ly, zf + 1.25), (-1, 0, 0), seed=3910 + k))
        ch = [G.tube([(lx - 0.09, ly + 0.1, zf + 1.6), (lx - 0.09, ly + 0.1, C['crown'] - 0.3)], 0.012, sides=4, mat='M_Iron', cap='flat')]
        specs.append(Spec(f'ENV_SluiceChain{k}', ch, pivot=(lx, ly, zf + 2.0)))
    for name, cor, axis in (('A_FloodGate0', L.CORRIDORS['B'], 'y'), ('A_FloodGate1', L.CORRIDORS['C'], 'x')):
        x0, x1 = cor['x']
        y0, y1 = cor['y']
        # the gate shuts the inlet in the corridor's side wall (it never blocks the walkway itself)
        if axis == 'y':
            gx, gy = x0 - 0.03, (y0 + y1) / 2
            g = [G.box((0.1, 1.0, 0.9), bev=0.01, seg=2, mat='M_WoodDark', rng=rng).move(gx, gy, C['corridor_floor'] + 0.45)]
            g += [G.box((0.12, 1.06, 0.06), bev=0.006, mat='M_Iron').move(gx, gy, C['corridor_floor'] + zz) for zz in (0.2, 0.7)]
        else:
            gx, gy = (x0 + x1) / 2, y1 + 0.03
            g = [G.box((1.0, 0.1, 0.9), bev=0.01, seg=2, mat='M_WoodDark', rng=rng).move(gx, gy, C['corridor_floor'] + 0.45)]
            g += [G.box((1.06, 0.12, 0.06), bev=0.006, mat='M_Iron').move(gx, gy, C['corridor_floor'] + zz) for zz in (0.2, 0.7)]
        piv = (gx, gy, C['corridor_floor'])
        mover(name, 'slide', distance=0.9)
        specs.append(Spec(name, g, pivot=piv, axis=(0, 0, 1)))
    specs.append(note_spec('I_Story10', (-13.2, 6.8, zf + 0.002), 40, 'note_3', 10))
    specs.append(seal_half(1, (-13.1, 18.9, zf + 0.002), 30))
    # survey camp
    sc = L.SURVEY_CAMP
    rx, ry = sc['recorder']
    cr = P2.xform(P2.prop_parts(P0.crate_large, seed=3920), 10, (rx, ry, zf))
    specs.append(Spec('PROP_CampCrate', cr, pivot=(rx, ry, zf)))
    rec = [G.box((0.26, 0.18, 0.1), bev=0.012, mat='M_Leather', rng=rng).move(0, 0, 0.05)]
    for sx in (-1, 1):
        rec.append(G.lathe([(0, 0), (0.05, 0), (0.05, 0.012), (0, 0.012)], 14, 'M_Iron', nmode='smooth').move(sx * 0.07, 0, 0.1))
    rec.append(G.box((0.2, 0.02, 0.02), bev=0.004, mat='M_Bronze').move(0, -0.09, 0.06))
    specs.append(Spec('I_Recorder', P2.xform(rec, 15, (rx, ry, zf + 0.62)), pivot=(rx, ry, zf + 0.62)))
    lx, ly = sc['letter']
    table = P2.xform(P2.prop_parts(P0.camp_table, length=1.2, depth=0.7, height=0.76, seed=3921), 0, (lx, ly, zf))
    specs.append(Spec('PROP_CampTable', table, pivot=(lx, ly, zf)))
    specs.append(note_spec('I_Story4', (lx - 0.2, ly - 0.05, zf + 0.765), 8, 'note_1', 4))
    tx, ty = sc['crate']
    tc = [G.box((1.1, 0.7, 0.55), bev=0.015, mat='M_Wood', rng=rng).move(0, 0, 0.275)]
    for k in range(6):
        tc.append(kit.stone_block((0.3, 0.06, 0.4), random.Random(3930 + k), bev=0.01, seg=1, chip=0.2).rot(G.rx(0.15)).move(-0.42 + k * 0.17, 0.0, 0.62))
    specs.append(Spec('I_TabletCrate', P2.xform(tc, 0, (tx, ty, zf)), pivot=(tx, ty, zf + 0.5)))
    for k, (bx, by) in enumerate(sc['bedrolls']):
        specs.append(Spec(f'PROP_CampBedroll{k}', P2.xform(P2.bedroll(3940 + k), 90 * k, (bx, by, zf + 0.02)), pivot=(bx, by, zf)))
    # shortcut iron door (camp side) at the foot of the stair to the court
    # shortcut iron door in the camp's south wall (the stair to the court rises behind it); barred on the camp side
    sd = L.SHORTCUT
    dx_, dy_ = sd['door']
    door = [G.box((1.2, 0.08, 2.2), bev=0.012, seg=2, mat='M_Iron', rng=rng).move(dx_, dy_, zf + 1.12)]
    for zz in (zf + 0.35, zf + 1.1, zf + 1.85):
        door.append(G.box((1.22, 0.1, 0.07), bev=0.008, mat='M_Iron').move(dx_, dy_, zz))
        for xx in np.linspace(dx_ - 0.5, dx_ + 0.5, 5):
            door.append(G.bolt((xx, dy_ + 0.055, zz), (0, 1, 0), r=0.012, h=0.008))
    by_ = dy_ + 0.38          # (round 6) on the camp face of the wall (y 12.02): at dy_+0.12 the bar's ends and pivot were inside the jambs
    bar = [G.box((1.44, 0.06, 0.1), bev=0.01, mat='M_Iron').move(dx_ + 0.03, by_, zf + 1.1)]
    mover('A_ShortcutDoor', 'hinge', angle=-88.0)         # swings south, onto the landing (round 6: 100 put its end into the stair)
    mover('A_ShortcutBar', 'hinge', angle=80.0)
    SOLID_MOVERS.append('A_ShortcutDoor')
    specs.append(Spec('A_ShortcutDoor', door, pivot=(dx_ - 0.55, dy_ - 0.06, zf), axis=(0, 0, 1)))    # hinge on the leaf's south face
    specs.append(Spec('I_Shortcut', [G.box((0.12, 0.12, 0.2), bev=0.01, mat='M_Iron').move(dx_ - 0.7, by_, zf + 1.1)], pivot=(dx_, by_, zf + 1.1),
                      children=[Spec('A_ShortcutBar', bar, pivot=(dx_ - 0.7, by_ + 0.07, zf + 1.1), axis=(0, -1, 0))]))
    # tablet door (slides north into the wall) with five slots and the pictogram row; slot anchors for the tablets
    td = L.TABLET_DOOR
    ty0, ty1 = td['y']
    tdc = V(td['x'], (ty0 + ty1) / 2, zf)
    slab_ = [kit.stone_block((0.3, ty1 - ty0, td['h']), rng, bev=0.03, seg=2, chip=0.1).move(td['x'], tdc[1], zf + td['h'] / 2)]
    slots = []
    for k in range(5):
        sz = zf + 0.55 + k * 0.33
        slab_.append(G.box((0.04, 0.42, 0.26), bev=0.004, mat='M_Rock').move(td['x'] - 0.15, tdc[1], sz))
        slots.append((f'P_TabletSlot{k}', (td['x'] - 0.17, tdc[1], sz)))
    mover('A_TabletDoor', 'slide', distance=(ty1 - ty0) + 0.05)
    SOLID_MOVERS.append('A_TabletDoor')
    specs.append(Spec('A_TabletDoor', slab_, pivot=tuple(tdc), axis=(0, 1, 0), empties=slots))
    # bronze rail and the pictogram row sit ON the camp-side face of the wall (x = door centre - 0.3), not inside it
    wface = td['x'] - 0.3
    specs.append(Spec('I_TabletDoor', [G.box((0.05, ty1 - ty0 + 0.2, 0.1), bev=0.005, mat='M_Bronze').move(wface - 0.025, tdc[1], zf + td['h'] + 0.07)],
                      pivot=(wface - 0.025, tdc[1], zf + 1.3)))
    # the pictogram row hangs at eye height beside the door (above it the wall gives way to the vault)
    specs.append(ins_panel('tablet_door', 'TabletDoor', (wface - 0.04, ty1 + 0.95, zf + 1.55), (-1, 0, 0), (0, -1, 0), w=1.5, h=0.32, style='wall', seed=3950))
    # stele: broken stub (chapters I/II) and the restored stele (shown once the five fragments are joined)
    S_ = L.STELE
    sx, sy = S_['c']
    stub = [kit.stone_block(S_['base'], rng, bev=0.04, seg=2, chip=0.2).move(sx, sy, zf + S_['base'][2] / 2),
            kit.stone_block((S_['body'][0], S_['body'][1], 0.55), rng, bev=0.03, seg=2, chip=0.9).move(sx, sy, zf + S_['base'][2] + 0.27)]
    for k in range(5):
        stub.append(kit.stone_block((0.25, 0.18, 0.12), random.Random(3960 + k), bev=0.02, seg=1, chip=0.8).rot(G.rz(k)).move(sx - 0.8 + k * 0.35, sy - 0.7 + (k % 2) * 1.3, zf + 0.06))
    body_h = S_['body'][2]
    restored = [kit.stone_block(S_['body'], random.Random(3961), bev=0.04, seg=2, chip=0.0).move(sx, sy, zf + S_['base'][2] + body_h / 2),
                kit.stone_block((S_['body'][0] + 0.16, S_['body'][1] + 0.16, 0.16), random.Random(3962), bev=0.03, seg=2).move(sx, sy, zf + S_['base'][2] + body_h + 0.08)]
    fz = zf + S_['base'][2] + body_h / 2
    faces = []
    hw, hd = S_['body'][0] / 2, S_['body'][1] / 2
    for name, cpos, nrm, rgt, w in (('SteleFront', (sx, sy - hd - 0.005, fz), (0, -1, 0), (1, 0, 0), 0.8),
                                   ('SteleBack', (sx, sy + hd + 0.005, fz), (0, 1, 0), (-1, 0, 0), 0.8),
                                   ('SteleLeft', (sx - hw - 0.005, sy, fz), (-1, 0, 0), (0, -1, 0), 0.34),
                                   ('SteleRight', (sx + hw + 0.005, sy, fz), (1, 0, 0), (0, 1, 0), 0.34)):
        faces += glyph_anchor('G_' + name, cpos, nrm, rgt, w / 2, 0.85)
    mover('A_SteleRestored', 'slide', distance=0.0)
    specs.append(Spec('I_Stele', stub, pivot=(sx, sy, zf + 0.6), children=[Spec('A_SteleRestored', restored, pivot=(sx, sy, zf), axis=(0, 0, 1), empties=faces)]))
    sr = L.STELE_ROOM
    specs.append(note_spec('I_Story5', (sr['letter'][0], sr['letter'][1], zf + 0.012), -10, 'note_2', 5))
    bx, by = sr['bedroll']
    specs.append(Spec('I_Bedroll', P2.xform(P2.bedroll(3970), 0, (bx, by, zf + 0.02)), pivot=(bx, by, zf + 0.15)))
    lv = lever_spec('I_AltarPassage', (sr['lever'][0], sr['lever'][1] - 0.1, zf + 1.2), (0, -1, 0), seed=3971)
    specs.append(lv)
    # dig site in the collapsed chamber
    dg = L.DIG
    dcx, dcy = dg['c']
    h = dg['half']
    pit = []
    for (a, b) in (((dcx - h, dcy - h), (dcx + h, dcy - h)), ((dcx + h, dcy - h), (dcx + h, dcy + h)), ((dcx + h, dcy + h), (dcx - h, dcy + h)),
                   ((dcx - h, dcy + h), (dcx - h, dcy - h))):
        pit.append(G.tube([(a[0], a[1], zf + 0.08), (b[0], b[1], zf + 0.08)], 0.012, sides=4, mat='M_Rope', cap='flat'))
    for (px, py) in ((dcx - h, dcy - h), (dcx + h, dcy - h), (dcx + h, dcy + h), (dcx - h, dcy + h)):
        pit.append(G.box((0.04, 0.04, 0.3), bev=0.005, mat='M_Wood').move(px, py, zf + 0.15))
    soil = G.lathe([(0, 0), (h * 1.3, 0), (h * 1.1, 0.12), (0, 0.16)], 12, 'M_Ground', nmode='smooth').move(dcx, dcy, zf)
    mover('A_DigSoil', 'slide', distance=0.3)
    specs.append(Spec('I_DigSite', pit, pivot=(dcx, dcy, zf + 0.3), children=[Spec('A_DigSoil', [soil], pivot=(dcx, dcy, zf), axis=(0, 0, -1))]))
    specs.append(ink_mark('I_Story17', (12.95, 15.2, zf + 1.6), (-1, 0, 0), w=1.0, h=0.7))
    specs.append(artifact_spec(11, (12.2, 18.3, zf), yaw=40))
    return specs


# ============================================================================ FOREST
def forest_mechs():
    specs = []
    rng = random.Random(4001)
    gz = 0.0
    # junction posts: a squat stone pillar per junction with the four direction glyphs on its faces
    for j, (jx, jy) in enumerate(L.JUNCTIONS):
        z = forest_ground(jx, jy)
        post = [kit.stone_block((0.5, 0.5, 1.35), random.Random(4010 + j), bev=0.05, seg=2, chip=0.5, mat='M_Rock').move(jx, jy, z + 0.67),
                kit.stone_block((0.64, 0.64, 0.12), random.Random(4011 + j), bev=0.03, seg=2, chip=0.4).move(jx, jy, z + 1.4)]
        emp = []
        for w, nrm, rgt in ((16, (0, 1, 0), (-1, 0, 0)), (17, (0, -1, 0), (1, 0, 0)), (18, (1, 0, 0), (0, 1, 0)), (19, (-1, 0, 0), (0, -1, 0))):
            c = V(jx, jy, z + 1.0) + V(*nrm) * 0.255
            emp += glyph_anchor(f'G_Word{w}_J{j}', c, nrm, rgt, 0.16, 0.16)
        specs.append(Spec(f'PROP_JunctionPost{j}', post, pivot=(jx, jy, z), empties=emp))
    # story 15 (UV paint) on the post of junction 2
    j2 = L.JUNCTIONS[2]
    specs.append(ink_mark('I_Story15', (j2[0] + 0.26, j2[1], forest_ground(*j2) + 0.75), (1, 0, 0), w=0.4, h=0.45))
    # canopy shrine items (backpack, sketchbook, seal half, uv7 at the roots)
    ts = L.TREE_SHRINE
    sc = V(ts['c'][0], ts['c'][1], ts['floor'] + forest_ground(*ts['c']))
    bp = []
    bp.append(G.box((0.32, 0.2, 0.42), bev=0.05, seg=2, mat='M_Canvas', rng=rng).move(0, 0, 0.21))
    bp.append(G.box((0.26, 0.08, 0.2), bev=0.03, seg=2, mat='M_Canvas', rng=rng).move(0, -0.13, 0.16))
    for sx in (-1, 1):
        bp.append(G.box((0.04, 0.02, 0.38), bev=0.006, mat='M_Leather').move(sx * 0.1, 0.11, 0.22))
    specs.append(Spec('I_Backpack', P2.xform(bp, 160, (sc[0] + 1.1, sc[1] - 0.6, sc[2])), pivot=(sc[0] + 1.1, sc[1] - 0.6, sc[2] + 0.2)))
    specs.append(note_spec('I_Story16', (sc[0] + 0.5, sc[1] - 1.1, sc[2] + 0.002), 70, 'note_2', 16))
    specs.append(seal_half(0, (sc[0] - 0.9, sc[1] + 0.9, sc[2] + 0.002), 10))
    # uv7: UV paint on the back board of the canopy shrine hut (faces south, into the hut)
    hx, hy = ts['c'][0] - 1.6, ts['c'][1] + 1.4
    specs.append(ins_panel('uv7', 'Uv7', (hx, hy + 0.66, sc[2] + 1.45), (0, -1, 0), (1, 0, 0), w=0.8, h=0.32, style='ink'))
    # buried artifact 9 (a low mound; visible only after the second star map)
    bx, by = L.BURIED
    specs.append(artifact_spec(9, (bx, by, forest_ground(bx, by) + 0.02), yaw=20))
    # bell stones (shrine 4): timber frame with 8 hanging stone bells, plaque and a reward chest
    bc = L.BELLS['c']
    bz = forest_ground(*bc)
    fr = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            fr.append(kit.timber((bc[0] + sx * 2.1, bc[1] + sy * 0.5, bz), (bc[0] + sx * 2.0, bc[1], bz + 2.4), 0.14, 0.14, 4020 + sx + sy * 3))
    fr.append(kit.timber((bc[0] - 2.2, bc[1], bz + 2.35), (bc[0] + 2.2, bc[1], bz + 2.35), 0.16, 0.18, 4025))
    specs.append(Spec('PROP_BellFrame', fr, pivot=(bc[0], bc[1], bz)))
    for k in range(8):
        x = bc[0] - 1.75 + k * 0.5
        size = 0.34 - k * 0.018
        bell = [G.lathe([(0, 0), (size * 0.5, 0), (size * 0.52, 0.03), (size * 0.36, size * 0.75), (size * 0.12, size), (0, size * 1.02)], 14, 'M_Rock', nmode='smooth')
                .move(x, bc[1], bz + 1.55 - size * 0.4)]
        bell.append(G.tube([(x, bc[1], bz + 1.55 - size * 0.4 + size), (x, bc[1], bz + 2.26)], 0.01, sides=4, mat='M_Rope', cap='flat'))
        mover(f'A_Shrine4Bell{k}', 'hinge', angle=14.0)
        specs.append(Spec(f'I_Shrine4_{k}', [], pivot=(x, bc[1], bz + 1.55 - size * 0.4 + size * 0.5),
                          children=[Spec(f'A_Shrine4Bell{k}', bell, pivot=(x, bc[1], bz + 2.26), axis=(1, 0, 0))]))
    specs.append(ins_panel('shrine4', 'Shrine4', (bc[0], bc[1] - 1.4, bz + 0.95), (0, -1, 0), (1, 0, 0), w=0.8, h=0.3, style='stele', seed=4026, floor=forest_ground(bc[0], bc[1] - 1.4)))
    specs.append(reward_chest(4, (bc[0] + 2.7, bc[1] + 0.3, bz)))
    return specs


def forest_ground(x, y):
    import dress as D
    return float(D.terrain_height(np.array([x]), np.array([y]))[0])


def reward_chest(n, pos, yaw=0.0):
    """Small bronze-bound chest that opens when shrine n is solved (P_ShrineReward<n> = where the reward appears)."""
    rng = random.Random(4100 + n)
    body = [G.box((0.6, 0.4, 0.32), bev=0.02, seg=2, mat='M_WoodDark', rng=rng).move(0, 0, 0.16)]
    for xx in (-0.22, 0.22):
        body.append(G.box((0.04, 0.42, 0.34), bev=0.006, mat='M_Bronze').move(xx, 0, 0.17))
    lid = [G.box((0.62, 0.42, 0.1), bev=0.02, seg=2, mat='M_WoodDark', rng=rng).move(0, 0, 0.37)]
    p = P2.xform(body, yaw, pos)
    l_ = P2.xform(lid, yaw, pos)
    a = math.radians(yaw)
    # hinge on the back edge (local +y turned by yaw); the old formula put it on the FRONT for yaw 90, so chest 0's lid swung down
    # through the floor
    hinge = V(pos[0] - math.sin(a) * 0.2, pos[1] + math.cos(a) * 0.2, pos[2] + 0.32)
    mover(f'A_ShrineChest{n}', 'hinge', angle=-82.0)     # stands up just short of vertical: -100 laid it back into the wall behind
    return Spec(f'PROP_ShrineChest{n}', p, pivot=tuple(pos), children=[Spec(f'A_ShrineChest{n}', l_, pivot=tuple(hinge), axis=(math.cos(a), math.sin(a), 0))],
                empties=[(f'P_ShrineReward{n}', (pos[0], pos[1], pos[2] + 0.45))])


# ============================================================================ OPTIONAL SHRINES (rooms are built by exp_zones; here the mechanisms)
def shrine_mechs():
    specs = []
    # 0 mirror maze: three small double-sided mirrors on posts, source crystal by the door, target eye on the south wall
    mz = L.MAZE
    z = mz['z']
    for k, (mx, my) in enumerate(mz['mirrors']):
        rr = random.Random(4200 + k)
        post = [kit.stone_block((0.3, 0.3, z - 0.25 - L.COURT), rr, bev=0.03, seg=2).move(mx, my, (z - 0.25 + L.COURT) / 2),
                kit.torus((mx, my, z - 0.24), (0, 0, 1), 0.14, 0.015, seg=14, sides=5)]
        m = [G.box((0.5, 0.025, 0.4), bev=0.004, mat='M_Mirror').move(mx, my, z),
             G.box((0.54, 0.04, 0.03), bev=0.004, mat='M_Bronze').move(mx, my, z + 0.21),
             G.box((0.54, 0.04, 0.03), bev=0.004, mat='M_Bronze').move(mx, my, z - 0.21),
             kit.cylinder((mx, my, z - 0.24), (mx, my, z - 0.2), 0.03, 8, 'M_Bronze')]
        mover(f'A_Shrine0Mirror{k}', 'step', angle=45.0)
        specs.append(Spec(f'I_Shrine0_{k}', post, pivot=(mx, my, z - 0.3), children=[Spec(f'A_Shrine0Mirror{k}', m, pivot=(mx, my, z), axis=(0, 0, 1))]))
    sxx, syy = mz['source']
    specs.append(Spec('ENV_Shrine0Source', [kit.stone_block((0.3, 0.3, z - L.COURT - 0.12), random.Random(4210), bev=0.03, seg=2).move(sxx, syy, (z - 0.12 + L.COURT) / 2),
                                            glow_part((sxx, syy, z), 0.12)], pivot=(sxx, syy, z), empties=[('P_Shrine0Source', (sxx, syy, z))]))
    txx, tyy = mz['target']
    eye = [kit.torus((txx, tyy, z), (0, 1, 0), 0.16, 0.035, seg=20, sides=6)]
    specs.append(Spec('ENV_Shrine0Target', eye, pivot=(txx, tyy, z), children=[Spec('A_Shrine0Eye', [glow_part((txx, tyy + 0.02, z), 0.09)], pivot=(txx, tyy, z), ao=False)]))
    r0 = L.SHRINE_ROOMS[0]
    specs.append(ins_panel('shrine0', 'Shrine0', (r0['x'][1] - 0.32, r0['y'][1] - 0.62, L.COURT + 1.4), (-1, 0, 0), (0, -1, 0), w=0.6, h=0.3, style='wall', seed=4211))
    specs.append(reward_chest(0, (r0['x'][0] + 0.75, r0['y'][1] - 0.85, L.COURT), yaw=90))
    # 3 shadow room: three statues on turntables before a plastered wall
    sh = L.SHADOW
    for k, (sx, sy) in enumerate(sh['statues']):
        rr = random.Random(4220 + k)
        base = [kit.stone_block((0.5, 0.5, 0.3), rr, bev=0.03, seg=2).move(sx, sy, L.COURT + 0.15)]
        figure = []
        if k == 0:
            figure.append(G.lathe([(0, 0), (0.14, 0), (0.12, 0.5), (0.18, 0.62), (0.08, 0.8), (0.1, 0.9), (0, 0.95)], 10, 'M_Sandstone', nmode='smooth'))
            figure.append(G.box((0.5, 0.06, 0.08), bev=0.01, mat='M_Sandstone').move(0.12, 0, 0.6))
        elif k == 1:
            figure.append(G.box((0.12, 0.12, 0.85), bev=0.02, mat='M_Sandstone').move(0, 0, 0.42))
            figure.append(G.box((0.36, 0.1, 0.1), bev=0.02, mat='M_Sandstone').move(-0.12, 0, 0.7).rot(G.ry(0.5)))
        else:
            figure.append(G.lathe([(0, 0), (0.2, 0), (0.22, 0.2), (0.1, 0.5), (0.2, 0.7), (0, 0.8)], 8, 'M_Sandstone', nmode='flat'))
            figure.append(G.box((0.06, 0.4, 0.06), bev=0.01, mat='M_Sandstone').move(0, 0.14, 0.45))
        figure = [f.move(sx, sy, L.COURT + 0.3) for f in figure]
        mover(f'A_Shrine3Statue{k}', 'step', angle=90.0)
        specs.append(Spec(f'I_Shrine3_{k}', base, pivot=(sx, sy, L.COURT + 0.3), children=[Spec(f'A_Shrine3Statue{k}', figure, pivot=(sx, sy, L.COURT + 0.3), axis=(0, 0, 1))]))
    r3 = L.SHRINE_ROOMS[3]
    specs.append(Spec('ENV_Shrine3Wall', [G.box((0.04, 2.6, 2.0), bev=0.0, mat='M_Plaster').move(sh['wall_x'], 24.9, L.COURT + 1.25)], pivot=(sh['wall_x'], 24.9, L.COURT + 1.25),
                      empties=glyph_anchor('G_Shrine3Wall', (sh['wall_x'] + 0.03, 24.9, L.COURT + 1.3), (1, 0, 0), (0, 1, 0), 1.2, 0.9) + [('P_Shrine3Lamp', (sh['lamp'][0], sh['lamp'][1], L.COURT + 1.4))]))
    specs.append(ins_panel('shrine3', 'Shrine3', (r3['x'][1] - 0.32, r3['y'][0] + 0.75, L.COURT + 1.4), (-1, 0, 0), (0, -1, 0), w=0.6, h=0.3, style='wall', seed=4221))
    specs.append(reward_chest(3, (r3['x'][1] - 0.9, r3['y'][1] - 0.7, L.COURT), yaw=0))
    # 1 water lock on the terrace: three gates (each at the upstream end of its chamber), a stone boat, plaque and chest
    wl = L.WATER_LOCK
    lk = L.LOCK
    cx, cy = wl['c']
    T = wl['floor']
    gx = (lk['x'][1] - lk['x'][0]) / 2 - lk['wall_t'] / 2          # wall inner face offset
    for k in range(3):
        y = lk['gates'][k]
        sill = lk['floors'][k + 1]
        rr = random.Random(4230 + k)
        st = []
        for sxx_ in (-1, 1):
            st.append(G.box((0.05, 0.12, lk['wall_top'] + 0.45 - sill), bev=0.008, mat='M_Bronze', rng=rr)
                      .move(cx + sxx_ * (gx - 0.025), y, (sill + lk['wall_top'] + 0.45) / 2))
        st.append(G.box((2 * gx + 0.1, 0.1, 0.07), bev=0.01, mat='M_Bronze').move(cx, y, lk['wall_top'] + 0.45))
        board = [G.box((2 * gx - 0.1, 0.07, 0.5), bev=0.01, seg=2, mat='M_WoodDark', rng=rr).move(cx, y, sill + 0.25),
                 G.box((2 * gx - 0.14, 0.08, 0.05), bev=0.006, mat='M_Iron').move(cx, y, sill + 0.44),
                 kit.cylinder((cx, y, sill + 0.5), (cx, y, lk['wall_top'] + 0.62), 0.018, 8, 'M_Iron'),
                 G.lathe([(0, 0), (0.05, 0), (0.055, 0.025), (0, 0.04)], 10, 'M_Bronze', nmode='smooth').move(cx, y, lk['wall_top'] + 0.62)]
        mover(f'A_Shrine1Board{k}', 'slide', distance=0.12)
        specs.append(Spec(f'I_Shrine1_{k}', st, pivot=(cx + gx, y, lk['wall_top']), children=[Spec(f'A_Shrine1Board{k}', board, pivot=(cx, y, sill), axis=(0, 0, 1))]))
    # the stone boat sits on the floor of chamber 0 and floats up when the lock fills
    boat = [G.lathe([(0, 0), (0.16, 0.02), (0.2, 0.11), (0, 0.13)], 12, 'M_Sandstone', nmode='smooth')]
    boat[0].co[:, 1] *= 2.0
    bz = lk['floors'][0] + 0.005
    by = (lk['y'][0] + lk['gates'][0]) / 2
    boat = [b_.move(cx, by, bz) for b_ in boat]
    mover('A_Shrine1Boat', 'slide', distance=lk['rise'] * 3 + lk['rest'] - 0.03)
    specs.append(Spec('A_Shrine1Boat', boat, pivot=(cx, by, bz), axis=(0, 0, 1)))
    # the plaque faces west, toward whoever walks up to the lock (it used to face the south wall 0 m behind it)
    specs.append(ins_panel('shrine1', 'Shrine1', (cx - 1.35, cy - 1.6, T + 0.95), (-1, 0, 0), (0, -1, 0), w=0.7, h=0.3, style='stele', seed=4231, floor=T))
    specs.append(reward_chest(1, (cx + 1.5, cy + 2.0, T), yaw=0))
    # 5 lumen run in the cistern gallery
    for k, (lx, ly) in enumerate(L.LUMEN_RUN):
        # (bản 8) the lumen stone itself now sits ON the pillar in a bronze cradle, like the five in the court: its glow
        # orb used to be buried inside a rock block (r 0.14 in a 0.3 m cube), so a charged stone showed only as a few
        # green slivers at the block's edges
        z = L.CISTERN['floor'] + 1.3
        fl = L.CISTERN['floor']
        top = z - 0.15
        rr = random.Random(4250 + k)
        st = [kit.stone_block((0.36, 0.36, top - 0.08 - fl), rr, bev=0.03, seg=2, chip=0.3).move(lx, ly, (top - 0.08 + fl) / 2),
              kit.stone_block((0.44, 0.44, 0.08), rr, bev=0.025, seg=2, chip=0.1).move(lx, ly, top - 0.04),
              kit.torus((lx, ly, top + 0.05), (0, 0, 1), 0.135, 0.016, seg=22, sides=6)]
        for j in range(3):
            a = j * 2 * math.pi / 3 + 0.4 + k
            st.append(G.tube([(lx + math.cos(a) * 0.08, ly + math.sin(a) * 0.08, top + 0.002),
                              (lx + math.cos(a) * 0.15, ly + math.sin(a) * 0.15, top + 0.05),
                              (lx + math.cos(a) * 0.13, ly + math.sin(a) * 0.13, top + 0.13)], 0.011, sides=5, mat='M_Bronze', cap='flat'))
        glow = [G.lathe([(0, -0.13), (0.085, -0.115), (0.13, -0.05), (0.14, 0.02), (0.11, 0.09), (0.06, 0.13), (0, 0.145)], 14, 'M_Lumen',
                        nmode='smooth').move(lx, ly, top + 0.13)]
        specs.append(Spec(f'I_Shrine5_{k}', st, pivot=(lx, ly, z), children=[Spec(f'A_RunGlow{k}', glow, pivot=(lx, ly, z), ao=False)]))
    run = L.CORRIDORS['RUN']
    specs.append(ins_panel('shrine5', 'Shrine5', ((run['x'][0] + run['x'][1]) / 2, run['y'][1] - 0.32, L.CISTERN['floor'] + 1.5), (0, -1, 0), (1, 0, 0), w=0.7, h=0.3, style='wall', seed=4241))
    specs.append(reward_chest(5, ((run['x'][0] + run['x'][1]) / 2, run['y'][0] + 0.6, L.CISTERN['floor']), yaw=0))
    # 6 water clock (survey camp, New Game+) and 7 star bells (observatory, New Game+)
    ck = V(L.SURVEY_CAMP['clock'][0], L.SURVEY_CAMP['clock'][1] + 0.1, L.CISTERN['floor'] + 1.8)
    face = [kit.torus(tuple(ck), (0, -1, 0), 0.45, 0.035, seg=32, sides=6),
            G.lathe([(0, 0), (0.45, 0), (0.45, 0.02), (0, 0.02)], 28, 'M_Sandstone', nmode='smooth').rot(G.rx(math.pi / 2)).move(ck[0], ck[1] + 0.02, ck[2])]
    hands = []
    for k, ln in enumerate((0.26, 0.38)):
        hands.append(Spec(f'A_Shrine6Hand{k}', [G.box((0.04, 0.012, ln), bev=0.004, mat='M_Bronze').move(ck[0], ck[1] - 0.03 - k * 0.012, ck[2] + ln / 2 - 0.03)],
                          pivot=tuple(ck), axis=(0, 1, 0)))       # (round 5) clockwise as seen from the room
        mover(f'A_Shrine6Hand{k}', 'step', angle=45.0)
    specs.append(Spec('ENV_Shrine6Clock', face, pivot=tuple(ck), children=hands, empties=[('P_ShrineReward6', (ck[0], ck[1] - 0.3, ck[2] - 0.7))]))
    for k in range(2):
        hc = ck + V((k * 2 - 1) * 0.7, -0.12, -0.3)
        specs.append(Spec(f'I_Shrine6_{k}', [G.lathe([(0, 0), (0.06, 0), (0.07, 0.04), (0.05, 0.08), (0, 0.08)], 10, 'M_Bronze', nmode='smooth').rot(G.rx(math.pi / 2)).move(*hc)],
                          pivot=tuple(hc)))
    specs.append(ins_panel('shrine6', 'Shrine6', ck + V(0, -0.02, 0.62), (0, -1, 0), (1, 0, 0), w=0.7, h=0.24, style='wall', seed=4250))
    sb = L.STAR_BELLS['c']
    zf = L.OBS['floor']
    rack = [kit.timber((sb[0] - 1.9, sb[1], zf), (sb[0] - 1.9, sb[1], zf + 1.9), 0.1, 0.1, 4260), kit.timber((sb[0] + 1.9, sb[1], zf), (sb[0] + 1.9, sb[1], zf + 1.9), 0.1, 0.1, 4261),
            kit.timber((sb[0] - 2.0, sb[1], zf + 1.85), (sb[0] + 2.0, sb[1], zf + 1.85), 0.12, 0.12, 4262)]
    specs.append(Spec('PROP_StarBellRack', rack, pivot=(sb[0], sb[1], zf)))
    for k in range(8):
        x = sb[0] - 1.6 + k * 0.46
        size = 0.2 - k * 0.012
        bell = [G.lathe([(0, 0), (size * 0.5, 0), (size * 0.36, size * 0.75), (0, size)], 12, 'M_Bronze', nmode='smooth').move(x, sb[1], zf + 1.3),
                G.tube([(x, sb[1], zf + 1.3 + size), (x, sb[1], zf + 1.8)], 0.008, sides=4, mat='M_Rope', cap='flat')]
        mover(f'A_Shrine7Bell{k}', 'hinge', angle=16.0)
        specs.append(Spec(f'I_Shrine7_{k}', [], pivot=(x, sb[1], zf + 1.4), children=[Spec(f'A_Shrine7Bell{k}', bell, pivot=(x, sb[1], zf + 1.8), axis=(1, 0, 0))]))
    specs.append(ins_panel('shrine7', 'Shrine7', (sb[0], sb[1] - 0.9, zf + 0.9), (0, -1, 0), (1, 0, 0), w=0.7, h=0.24, style='stele', seed=4263, floor=zf))
    specs.append(reward_chest(7, (sb[0] + 2.32, sb[1] + 0.38, zf)))
    return specs


# ============================================================================ VIRTUAL ARCHAEOLOGIST'S DESK (PC / editor stand-in for the AR scenes)
def desk_set():
    """A tent interior far away from the site: big table, lantern, trays; the runtime parks the camera here for AR-1..5."""
    D = L.DESK
    o = V(*D['origin'])
    w, d, h = D['size']
    rng = random.Random(4300)
    parts = []
    # canvas walls (a closed box tent) and a plank floor
    parts += [p.move(*o) for p in kit.plank_floor(-w / 2, w / 2, -d / 2, d / 2, 0.0, 'x', seed=4301)]
    for (cx, cy, sx, sy) in ((0, -d / 2, w, 0.04), (0, d / 2, w, 0.04), (-w / 2, 0, 0.04, d), (w / 2, 0, 0.04, d)):
        parts.append(G.box((sx, sy, h), bev=0.0, mat='M_Canvas', rng=rng).move(o[0] + cx, o[1] + cy, o[2] + h / 2))
    ridge = [o + V(-w / 2, 0, h + 0.9), o + V(w / 2, 0, h + 0.9)]
    for sy in (-1, 1):
        roof = G.Part(np.array([o + V(-w / 2, sy * d / 2, h), o + V(w / 2, sy * d / 2, h), ridge[1], ridge[0]]), [(0, 1, 2, 3) if sy < 0 else (3, 2, 1, 0)],
                      [(0, 0), (1, 0), (1, 1), (0, 1)], 'M_Canvas', nmode='flat')
        parts.append(roof)
    # (bản 8) the two gable ends were open (daylight showed in wedges above the end walls) and the plank floor had nothing
    # under it (light lines between the boards): closed gables and a board base under the floor
    for sx in (-1, 1):
        gco = np.array([o + V(sx * w / 2, -d / 2, h - 0.02), o + V(sx * w / 2, d / 2, h - 0.02), o + V(sx * w / 2, 0, h + 0.92)])
        g = G.Part(gco, [(0, 1, 2) if sx > 0 else (2, 1, 0)], [(0, 0), (1, 0), (0.5, 1)], 'M_Canvas', nmode='flat')
        parts.append(g)
        g2 = G.Part(gco.copy(), [(2, 1, 0) if sx > 0 else (0, 1, 2)], [(0, 0), (1, 0), (0.5, 1)], 'M_Canvas', nmode='flat')
        parts.append(g2)
    parts.append(G.box((w + 0.1, d + 0.1, 0.06), bev=0.0, mat='M_WoodDark').move(o[0], o[1], o[2] - 0.08))
    for xx in (-w / 2 + 0.2, 0, w / 2 - 0.2):
        parts.append(kit.timber(tuple(o + V(xx, -d / 2 + 0.1, 0)), tuple(o + V(xx, -d / 2 + 0.1, h)), 0.08, 0.08, 4302))
        parts.append(kit.timber(tuple(o + V(xx, d / 2 - 0.1, 0)), tuple(o + V(xx, d / 2 - 0.1, h)), 0.08, 0.08, 4303))
    tbl = P2.xform(P2.prop_parts(P0.camp_table, length=2.4, depth=1.3, height=0.8, seed=4304), 0, tuple(o))
    parts += tbl
    parts += P2.xform(P2.map_sheet(), 8, tuple(o + V(-0.6, 0.3, 0.8)))
    tray = [G.box((0.8, 0.6, 0.08), bev=0.01, mat='M_Wood', rng=rng).move(0, 0, 0.04), G.box((0.74, 0.54, 0.05), bev=0.0, mat='M_Ground').move(0, 0, 0.065)]
    parts += P2.xform(tray, 0, tuple(o + V(0.8, -0.2, 0.8)))
    lan, fl, lo = P2.lantern(4305)
    parts += P2.xform(lan, 0, tuple(o + V(-1.0, -0.4, 0.8)))
    empties = [('P_DeskCam', tuple(o + V(0, -1.9, 1.75))), ('P_DeskCenter', tuple(o + V(0, 0, 0.8))), ('P_DeskTray', tuple(o + V(0.8, -0.2, 0.9))),
               ('P_DeskStele', tuple(o + V(0, 2.3, 0))), ('P_DeskDoor', tuple(o + V(0, 2.2, 0))), ('P_DeskLantern', tuple(o + V(-1.0, -0.4, 0.8 + lo[2])))]
    return Spec('DESK_Set', parts, pivot=tuple(o), empties=empties, ao=False)


# ============================================================================ colliders for the solid bodies of the new props
NO_AUTO_COL = ('I_Diorama', 'I_Ring', 'I_Eye', 'I_Weir', 'ENV_DawnApertures', 'ENV_StarBasin', 'I_DigSite', 'DESK_',
               'PROP_FallChain')     # a diagonal chain: its bounding box walled off the reservoir's north rim


def auto_colliders(specs, kind='Stone'):
    """One box collider per solid part (stone blocks, pedestals, posts, crates) of every non-moving spec; thin or small parts
    (paper, inlays, rings, rods) are skipped. Movers (A_*) get their bounds collider from the runtime (SOLID_MOVERS)."""
    import zones as Z
    n = 0
    for sp in specs:
        if sp.name.startswith(('A_', 'W_')) or sp.name.startswith(NO_AUTO_COL):
            continue
        for p in sp.parts:
            lo, hi = p.bbox
            s = hi - lo
            if s[2] < 0.36 or min(s[0], s[1]) < 0.14 or s[0] * s[1] < 0.05:
                continue
            if p.mat == 'M_Rope':
                continue                       # ropes: a box round a diagonal line is mostly air
            k = 'Wood' if p.mat in ('M_Wood', 'M_WoodDark', 'M_Canvas', 'M_Rope') else kind
            c = (lo + hi) / 2
            Z.col(k, tuple(c), (max(0.1, s[0] - 0.04), max(0.1, s[1] - 0.04), s[2]))
            n += 1
    return n
