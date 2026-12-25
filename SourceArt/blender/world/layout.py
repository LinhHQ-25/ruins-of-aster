"""layout.py — single source of truth for the Ruins of Aster site plan.

Blender coordinates: metres, X = east, Y = north, Z = up.
Unity receives the FBX as (-X, Z, -Y) (verified from the previous project data);
the Unity code never relies on that mapping: it reads anchors and derives axes.

Everything the puzzles need (positions, heights, solutions) is defined here and
exported to layout.json, which the pure C# tests read.
"""
import math, json
import numpy as np

# ----------------------------------------------------------------------------- sun
SUN_AZIMUTH_DEG = 25.0      # travel direction, clockwise from north (toward NNE)
SUN_ELEVATION_DEG = 50.0      # high afternoon sun: short shadows keep the camp clearing sunlit
_az, _el = math.radians(SUN_AZIMUTH_DEG), math.radians(SUN_ELEVATION_DEG)
SUN_DIR = (math.sin(_az) * math.cos(_el), math.cos(_az) * math.cos(_el), -math.sin(_el))

# ----------------------------------------------------------------------------- levels
GROUND = 0.0                # forest / camp ground (terrain undulates around it)
COURT = 0.45                # courtyard paving top
HALL_FLOOR = 0.75           # mirror hall floor
PODIUM = 1.65               # sanctuary podium / floor
TERRACE = 2.5               # waterworks terrace

# ----------------------------------------------------------------------------- precinct
WALL_H = 4.6                # precinct wall top above outside ground
WALL_T = 1.2
SOUTH_WALL_Y = -18.0        # centre line of the south (gate) wall
WEST_WALL_X = -19.7         # centre line of the west wall
PRECINCT_X = (-20.3, 34.0)
PRECINCT_Y = (-18.6, 28.0)

# ----------------------------------------------------------------------------- camp
CAMP = dict(
    spawn=(1.6, -38.0), spawn_look=(0.4, -18.0, 2.0),
    menu_cam=(-2.6, -36.2, 1.58), menu_look=(2.4, -17.6, 2.9),
    awning=(-4.6, -30.2, 18.0),          # x, y, yaw deg (front faces toward +x/+y)
    tent=(-7.6, -32.4, 195.0),          # opening faces the camp centre
    table=(-4.5, -30.0, 18.0),
    firepit=(1.8, -31.2),
    desk=(4.4, -28.4, -20.0),            # crate desk with Note0
    crates=[(-7.2, -27.6, 10.0), (-8.1, -28.4, 35.0), (-6.4, -34.5, -15.0), (5.6, -29.6, 5.0)],
    barrels=[(-7.6, -26.6), (5.9, -27.3)],
    path=[(1.0, -39.0), (0.6, -35.0), (-0.2, -31.0), (0.0, -26.0), (0.3, -22.5), (0.0, -20.4)],
    clearing_center=(-0.5, -30.5), clearing_radius=11.5,
)

# ----------------------------------------------------------------------------- gate
GATE = dict(
    open_half=1.6, open_top=COURT + 4.0,
    pylon_x=(1.6, 3.3), pylon_proj=0.45, pylon_top=5.5, lintel=(COURT + 4.0, 5.5),
    leaf_w=1.6, leaf_h=3.96, leaf_t=0.14, leaf_y=SOUTH_WALL_Y + 0.38, open_deg=88.0,
    steps=3, step_rise=0.15, step_run=0.48,
    panel_c=(5.7, 1.78), panel_size=(3.0, 1.25, 0.22),
    dials_x=(4.75, 5.7, 6.65), dial_z=1.78, dial_r=0.31,
    lever=(7.75, 1.32),
    disc_pedestal=(-4.7, -20.3),
)
GATE_SOLUTION = (0, 1, 2)          # leaf, water, sun ; 3 = mountain ; 4 = ancient mark (initial)
SYMBOLS = ("LÁ", "NƯỚC", "MẶT TRỜI", "NÚI", "ẤN CỔ")

# ----------------------------------------------------------------------------- courtyard
POOL = dict(center=(0.0, -5.0), half=(4.4, 3.0), coping=0.5, coping_top=0.62,
            floor=-0.30, full=0.32)
SIDE_GATE = dict(x=16.2, y=-4.3, half=1.3, height=3.0, stairs_to_x=20.6)
COURT_EAST_WALL_X = 16.2

# ----------------------------------------------------------------------------- mirror hall
HALL = dict(x=(-19.1, -9.8), y=(-8.6, 4.6), roof=5.2, roof_t=0.35,
            columns=[(-9.8, -6.2), (-9.8, -2.0), (-9.8, 2.2)])
MIRROR_Z = HALL_FLOOR + 1.40
M1 = (-12.5, 1.2, MIRROR_Z)          # I_Mirror0, under the skylight
M2 = (-15.8, -6.2, MIRROR_Z)         # I_Mirror1, south-west corner
M3 = (-16.0, 8.6, MIRROR_Z)          # I_Mirror2, outside in the west garden, seen through the north-wall window
RECEIVER = (-17.4, -8.32, MIRROR_Z)  # sun stele on the SOUTH wall, facing north
RECEIVER_N = (0.0, 1.0, 0.0)
HALL_WINDOW = dict(x=(-16.85, -15.45), z=(HALL_FLOOR + 0.95, HALL_FLOOR + 2.35))   # in the north wall (y = HALL y1 + 0.4)
SKYLIGHT_HALF = 0.68
MIRROR_RADIUS = 0.45
MIRROR_STEPS = 8                   # 45 degree notches
MIRROR_INITIAL = (0, 0, 0)
MIRROR_SOLUTION = (5, 3, 6)        # notches from the initial pose (Blender +yaw direction)
MIRROR_CENTERS = (M1, M2, M3)
MIRROR_FLOORS = (HALL_FLOOR, HALL_FLOOR, COURT)
AMBER = dict(post=(-11.55, 2.25), pane_c=(-12.32, 1.45, MIRROR_Z + 0.95), open_deg=-85.0)   # swing frame beside mirror 0
SHUTTER_LEVER = (-9.95, -4.1)      # on a column face


def _norm(v):
    l = math.sqrt(sum(c * c for c in v))
    return tuple(c / l for c in v)


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def skylight_point():
    t = (HALL['roof'] - M1[2]) / -SUN_DIR[2]
    return tuple(M1[i] - SUN_DIR[i] * t for i in range(3))


def mirror_normals_solved():
    o1 = _norm(_sub(M2, M1))
    n1 = _norm(_sub(o1, SUN_DIR))
    o2 = _norm(_sub(M3, M2))
    n2 = _norm(_sub(o2, o1))
    o3 = _norm(_sub(RECEIVER, M3))
    n3 = _norm(_sub(o3, o2))
    return n1, n2, n3


def mirror_yaw_and_tilt():
    """Returns ((yaw0_deg, tilt_deg) for M1, M2) where yaw0 is the INITIAL yaw (step 0)."""
    out = []
    for n, sol in zip(mirror_normals_solved(), MIRROR_SOLUTION):
        yaw = math.degrees(math.atan2(n[1], n[0]))
        tilt = math.degrees(math.asin(n[2]))
        out.append((yaw - sol * 360.0 / MIRROR_STEPS, tilt))
    return out

# ----------------------------------------------------------------------------- sanctuary
SANCT_BRAZIERS = [(-5.3, 16.5), (-5.3, 21.0), (5.3, 16.0), (-3.0, 25.1), (3.0, 25.1)]
SANCT = dict(podium_x=(-8.0, 8.0), podium_y=(10.5, 27.6), walls_x=(-7.0, 7.0), walls_y=(12.0, 26.8),
             wall_t=1.0, door_half=1.6, door_top=PODIUM + 3.8, steps_y=(7.0, 10.5), steps=8,
             roof_eave=PODIUM + 6.2, ridge=PODIUM + 8.6,
             columns=[(sx * 3.7, y) for sx in (-1, 1) for y in (15.6, 19.2, 22.8)],
             diorama=(0.0, 19.4), diorama_size=(4.2, 2.8), diorama_top=PODIUM + 0.95,
             final_valve=(5.55, 21.0), window=(7.0, 21.0))

STEP_BRAZIER_DY = 0.75     # the two braziers at the foot of the sanctuary steps stand this far in front of the cheek walls

# ----------------------------------------------------------------------------- workshop / machine
WORKSHOP = dict(x=(9.4, 16.9), y=(9.2, 20.0), floor=COURT, eave=COURT + 3.9, ridge=COURT + 5.9,
                bench=(12.6, 19.15), shelf=(15.2, 19.45), crate=(10.35, 18.9), desk=(10.6, 10.4))
WHEEL = dict(x=18.4, y=13.0, z=COURT + 1.55, r=1.25, width=0.8, paddles=16,
             axle_from=15.75, axle_to=19.75)
GEAR_PLANE_X = 16.0
GEAR_TEETH = (24, 16, 12)
GEAR_MODULE = 0.04
GEAR_R = tuple(t * GEAR_MODULE / 2 for t in GEAR_TEETH)     # pitch radii 0.48 0.32 0.24
_L = (WHEEL['y'], WHEEL['z'])
_M = (_L[0] - (GEAR_R[0] + GEAR_R[1]) * math.cos(math.radians(40)),
      _L[1] + (GEAR_R[0] + GEAR_R[1]) * math.sin(math.radians(40)))
_S = (_M[0] - (GEAR_R[1] + GEAR_R[2]) * math.cos(math.radians(20)),
      _M[1] + (GEAR_R[1] + GEAR_R[2]) * math.sin(math.radians(20)))
GEAR_CENTERS = tuple((GEAR_PLANE_X, c[0], c[1]) for c in (_L, _M, _S))   # (x, y, z)
# (round 5) the shaft stops east of the sanctuary door's right pilaster (it used to run on through the pilaster) in a
# bronze right-angle gearbox; the lock bar pivots on the gearbox's front, in front of both pilasters, and rests on two hooks
LINE_SHAFT = dict(y=_S[0], z=_S[1], x_from=GEAR_PLANE_X, x_to=3.32)
MACHINE_LEVER = (16.45, 14.85, COURT + 0.85)    # on the east wall just north of the gear board (it used to sit inside the board's corner)
LOCK_BAR = dict(pivot=(2.98, 11.0, _S[1]), length=5.3, hooks_x=(-2.1, 2.1), pilaster_face_y=11.19)

# ----------------------------------------------------------------------------- waterworks
RESERVOIR = dict(x=(26.5, 32.5), y=(17.5, 22.8), rim=3.95, water=3.72, floor=2.9, wall=0.5)
WATERFALL = dict(x=30.2, top=9.4, y_cliff=24.3, lip_y=22.85)
SLUICE = dict(x=28.0, y=17.5, w=0.6)
VALVE = dict(x=26.85, y=16.85, wheel_z=TERRACE + 1.18, wheel_r=0.34)
MAINT = dict(x=32.3, y=14.6)       # maintenance shelter: handwheel + Note2
TT_RADIUS = 0.7                    # half size of rotor block
TURNTABLES = [
    dict(id=0, c=(28.0, 13.3), piece='elbow', water=3.62, initial=1, solution=(3,)),
    dict(id=1, c=(24.0, 13.3), piece='straight', water=3.52, initial=0, solution=(1, 3)),
    dict(id=2, c=(21.5, 13.3), piece='elbow', water=3.42, initial=2, solution=(1,)),
]
# Piece base connections at rotation 0 (sides N,E,S,W) ; rotation r turns clockwise (seen from above) r*90deg
PIECES = {'elbow': ('N', 'E'), 'straight': ('N', 'S')}
# Fixed channels: from -> to ; endpoints are 'SRC', 'T<i>.<side>', 'DRAIN<i>', 'WHEEL'
# (round 5) every channel's water meets the turntable / splitter water at exactly the same level (they used to step
# 2-4 cm at each joint, which read as separate pieces of water)
CHANNELS = [
    # (bản 8) F0 starts at the reservoir's inner wall face (y 18.0 - 0.05) and runs out through the sluice opening and under the
    # gate: it used to start 0.25 m short of the gate, so the water stopped in mid-air with bare ground between it and the gate
    dict(id='F0', a='SRC', b='T0.N', path=[(28.0, 17.95), (28.0, 14.0)], z=(3.71, 3.62)),
    dict(id='F1', a='T0.W', b='T1.E', path=[(27.3, 13.3), (24.7, 13.3)], z=(3.60, 3.56)),
    dict(id='F2', a='T1.W', b='T2.E', path=[(23.3, 13.3), (22.2, 13.3)], z=(3.52, 3.42)),
    dict(id='F3', a='T2.S', b='WHEEL', path=[(21.5, 12.6), (21.5, 11.75), (WHEEL['x'], 11.75), (WHEEL['x'], 12.12)], z=(3.42, 3.33)),
    # (round 4) F3 now ends IN the wheel's plane, heading north, so its lip pours across the full width of the buckets on
    # the wheel's south (descending) side; it used to run in along the axle and stop over half of the wheel
    dict(id='D0', a='T0.E', b='DRAIN0', path=[(28.7, 13.3), (30.0, 13.3)], z=(3.62, 3.52)),     # (bản 9b) ends short of the maintenance shelter
    dict(id='D2', a='T2.N', b='DRAIN2', path=[(21.5, 14.0), (21.5, 15.7)], z=(3.42, 3.30)),
]
PIT = dict(x=(17.0, 20.0), y=(11.0, 15.0), floor=COURT - 0.15, water=COURT + 0.40, wall_top=COURT + 0.62)
# regulator + tailrace 0.6 m north and 0.1 m east of where they were first laid out: the basin's south-east corner sat inside the
# workshop's north-west corner (its third gate slid up into the workshop wall) and its west wall's inner face was 9 cm inside the
# podium's retaining wall
# (bản 8) the tailrace starts at the pit's inner wall face, through an opening in the pit's north wall (the wall and its
# coping used to stand right across the trough's head)
TAILRACE = dict(path=[(18.4, 14.85), (18.4, 21.6), (9.82, 21.6)], z=(COURT + 0.40, COURT + 0.33))
# (round 5) the tailrace ends at the regulator's inner face, through an opening in its east wall, at the regulator's own
# water level (it used to stop inside a solid wall: the regulator had no visible inflow)
REGULATOR = dict(c=(9.1, 21.6), half=0.8, water=COURT + 0.33)
RELEASE = dict(path=[(9.0, 20.8), (9.0, 10.2)], z=(COURT + 0.30, COURT + 0.27))
CASCADE = dict(top=(9.0, 10.2), bottom=(9.0, 9.7))
RILL = dict(path=[(9.0, 9.7), (9.0, -5.0), (POOL['center'][0] + POOL['half'][0] + POOL['coping'], -5.0)],
            z=(COURT - 0.06, COURT - 0.08), width=0.42)
SPOUT = dict(at=(POOL['center'][0] + POOL['half'][0] + 0.1, -5.0))

# ----------------------------------------------------------------------------- pickups & notes
ITEMS = dict(
    I_Journal=dict(at=(-4.85, -29.95), on='table'),
    I_Flashlight=dict(at=(-3.85, -30.25), on='table'),
    I_Disc=dict(at=GATE['disc_pedestal'], on='pedestal'),
    I_Handle=dict(at=(MAINT['x'], MAINT['y']), on='maint_shelf'),
    I_Gear0=dict(at=WORKSHOP['bench'], on='bench'),
    I_Gear1=dict(at=WORKSHOP['shelf'], on='shelf'),
    I_Gear2=dict(at=WORKSHOP['crate'], on='crate'),
    I_Note0=dict(at=CAMP['desk'][:2], on='desk'),
    I_Note1=dict(at=(-18.4, -7.6), on='lectern'),
    I_Note2=dict(at=(MAINT['x'] + 0.2, MAINT['y'] - 0.9), on='maint_table'),
)

# ----------------------------------------------------------------------------- checkpoints (x, y, z, look x, y)
CHECKPOINTS = [
    (CAMP['spawn'][0], CAMP['spawn'][1], GROUND, 0.4, -18.0),     # 0 camp
    (0.0, -15.2, COURT, 0.0, 10.0),                                # 1 inside gate
    (12.2, -4.3, COURT, 20.0, -4.3),                               # 2 courtyard, side gate
    (12.6, 6.6, COURT, 12.6, 14.0),                                # 3 in front of the workshop
    (0.0, 5.6, COURT, 0.0, 14.0),                                  # 4 sanctuary steps
]
END_CAMERA = dict(pos=(4.2, -12.0, 1.85), look=(-0.8, 3.0, 1.0))   # low over the pool: spout right, sanctuary behind


# ============================================================================= EXPANSION (save v3: three chapters)
# Everything below was added for the three-chapter expansion. Coordinates are Blender metres (x east, y north, z up).

# ----------------------------------------------------------------------------- camp additions
RUB_BOARD = dict(pos=(-9.0, -30.5), yaw=90.0)            # Lê Hạnh's rubbing board on an easel, faces east
RUB_KIT = (-8.45, -29.55)                                # small crate with the rubbing paper and charcoal (beside the easel, clear of the tent)
MAI_EASEL = dict(pos=(5.9, -34.1), yaw=30.0)             # Mai's sketch of the site (story 12)
UV_GATE = (2.46, -19.32, 2.15)                           # uv5 on the right pylon, faces south

# ----------------------------------------------------------------------------- courtyard additions
STONE_STALL = dict(pos=(-11.6, -16.35), yaw=0.0, size=(2.4, 0.9, 0.95))   # gear 32 + Mai's sketch
FLAGPOLE = (-13.5, -16.4)
RING_STONES = [(-3.5 + i * 1.0, -8.25) for i in range(8)]  # on the south coping, west → east, faces north
RING_STONE_TOP = POOL['coping_top'] + 0.46
POOL_LINTEL = dict(y=-1.95, x=(-4.2, 4.2), under=1.52, top=1.92, posts=(-4.0, 4.0))   # carved underside (G_PoolRing)
POOL_REFLECT = (0.0, -5.2)                               # where the eight upside-down glyphs lie on the water
POOL_HATCH = dict(x=(-1.0, 1.0), y=(-6.25, -2.25))         # two leaves hinge on the x edges and drop into the stairwell
# (bản 8) a grated drain sump in the pool floor right under the spout: with the pool drained the rill still pours in, and
# the water fell onto dry flagstones and vanished; now it drops through a bronze grate into the sump (the pool's drain)
POOL_SUMP = dict(x=(3.45, 4.35), y=(-5.4, -4.6), depth=0.45)
POOL_STEPS = dict(y=(-6.3, -4.9), x_front=-2.95, n=4, run=0.36)       # inside the west wall: pool floor -> coping
POOL_STAIR = dict(x=(-0.9, 0.9), y_top=-6.2, z_top=POOL['floor'], n=24, rise=0.175, run=0.26)   # (bản 8) 0.28 -> 0.26: more head room where the stair goes under the pool floor

# ----------------------------------------------------------------------------- west garden
GARDEN = dict(x=(-19.1, -8.6), y=(5.4, 27.4))
POSTERN = dict(y=16.0, half=0.72, top=COURT + 2.4, open_deg=-88.0)   # door in the precinct west wall (round 5: 96 deg drove the leaf into the south jamb)
PLANTER_BIG = dict(c=(-14.0, 15.0), half=1.25, top=COURT + 0.8)      # vantage point for the lumen stones
# five identical lumen pedestals standing on the garden floor in a ring around the big planter (all visible from its rim);
# z = centre of the glowing stone. (They used to sit on wall tops, corbels and pillars at five different heights.)
LUMEN_STONES = [(-13.2, 9.0, COURT + 1.22), (-16.7, 11.9, COURT + 1.22), (-16.9, 20.4, COURT + 1.22), (-12.2, 21.2, COURT + 1.22),
                (-10.5, 15.8, COURT + 1.22)]
FOREST_SLUICE = dict(wheel=(-18.72, 13.0, COURT + 1.05), outlet=(-20.9, 13.0))
GARDEN_TREES = [(-17.6, 10.4, 0.8), (-12.6, 24.0, 0.72), (-11.5, 26.2, 0.85), (-11.0, 8.6, 0.55)]
GARDEN_DRUMS = [(-17.2, 13.6, 20), (-10.8, 12.6, 75), (-16.6, 18.4, -30)]

# ----------------------------------------------------------------------------- workshop enclosure, door and counterweight
WORKSHOP_DOOR = dict(x=(13.45, 15.65), y=WORKSHOP['y'][0], h=2.45, lift=2.3)
BUCKET = dict(pos=(15.45, 8.4), top=2.55, drop=1.35)       # hangs from a gallows arm, clear of the court wall (it used to hang inside it)
BASIN = dict(c=(23.0, 6.6), half=(1.2, 0.8), rim=TERRACE + 0.85, floor=TERRACE + 0.3, full=TERRACE + 0.72)
BASIN_PIPE = [(21.85, 6.6), (17.1, 6.6), (17.1, 8.25), (15.45, 8.25)]
# (round 4) an overflow pipe: it leaves the basin wall just under the full level (TERRACE + 0.72), runs downhill on piers
# and passes THROUGH the court wall in a bronze-collared sleeve (it used to start above the water and ride the coping)
BASIN_PIPE_Z = (TERRACE + 0.68, TERRACE + 0.6)

# ----------------------------------------------------------------------------- gear train (two stages, banjo arm)
GEAR_TEETH6 = (12, 16, 20, 24, 28, 32)
GEAR_R6 = tuple(t * GEAR_MODULE / 2 for t in GEAR_TEETH6)          # 0.24 .. 0.64
SOCKET0 = (GEAR_PLANE_X, WHEEL['y'], WHEEL['z'])                    # on the wheel axle
SOCKET3 = (GEAR_PLANE_X - 0.14, 11.86, 2.70)                        # output: the line shaft to the sanctuary
STAGE2_X = GEAR_PLANE_X - 0.14
GEAR_ITEMS = {0: ('workshop_crate',), 1: ('workshop_shelf',), 2: ('maint_shelter',), 3: ('workshop_bench',), 4: ('hall_bench',), 5: ('court_stall',)}
GEAR_CLOCK = dict(c=(GEAR_PLANE_X + 0.38, 17.6, COURT + 1.9), r=0.55)      # shrine 2, east wall inner face (faces -x)
DRAWER = dict(c=(12.6, 18.66, COURT + 0.72))                        # under the workbench, faces south

# ----------------------------------------------------------------------------- terrace: splitter, second branch, settling basin
SPLITTER = dict(c=(26.0, 13.3), water=3.58)
TURNTABLES += [
    dict(id=3, c=(26.0, 10.0), piece='elbow', water=3.50, initial=0, solution=(3,)),
    dict(id=4, c=(23.0, 10.0), piece='elbow', water=3.44, initial=0, solution=(1,)),
]
CHANNELS = [c for c in CHANNELS if c['id'] != 'F1'] + [
    dict(id='F1a', a='T0.W', b='SPL', path=[(27.3, 13.3), (26.55, 13.3)], z=(3.62, 3.58)),
    dict(id='F1b', a='SPL.A', b='T1.E', path=[(25.45, 13.3), (24.7, 13.3)], z=(3.58, 3.52)),
    dict(id='FB0', a='SPL.B', b='T3.N', path=[(26.0, 12.75), (26.0, 10.7)], z=(3.58, 3.50)),
    dict(id='FB1', a='T3.W', b='T4.E', path=[(25.3, 10.0), (23.7, 10.0)], z=(3.50, 3.44)),
    dict(id='FB2', a='T4.S', b='BASIN', path=[(23.0, 9.3), (23.0, 7.56)], z=(3.44, 3.40)),     # ends at the basin wall's outer face; pours over a gap in the coping
    dict(id='D3', a='T3.E', b='DRAIN3', path=[(26.7, 10.0), (28.0, 10.0)], z=(3.50, 3.42)),
    dict(id='D4', a='T4.N', b='DRAIN4', path=[(23.0, 10.7), (23.0, 11.45)], z=(3.44, 3.38)),
]
SPILL_CHANNELS = ('F0', 'F1b', 'F2', 'FB0', 'FB1')      # end at a turntable: overflow there when its rotor is shut
SPILL_NOTCH = (0.03, 0.25, 1)                           # metres back from the end (from, to), left wall of the flow
DRAINS = {'D0': (30.45, 13.3), 'D2': (21.5, 16.1), 'D3': (28.45, 10.0), 'D4': (23.0, 11.75)}
# (bản 9b) every drain is a built pit (kit.drain_pit): flush stone frame, iron grille, stone-lined pit, outlet pipe.
DRAIN_HALF = 0.3            # decoy-channel drains on the terrace: 0.6 m opening, 0.13 m frame
DRAIN_FRAME = 0.13
WEIRS = [dict(id=0, c=(25.62, 13.3), axis='x', label='về guồng'), dict(id=1, c=(26.0, 12.92), axis='y', label='về bể lắng')]
WEIR_STEP = 0.075                                         # lift per notch (0..3)
VALVE_STELE = (25.85, 17.55)
ROUTE_STELE = (25.4, 16.4)                                # the old engraved route slab, now the route stele
FALL_GATE = dict(slab=(31.6, RESERVOIR['y'][1] - 0.25), lever=(31.6, RESERVOIR['y'][1] - 0.25))  # loose slab ON the reservoir's north rim, east of the fall (Mai's mark)

# ----------------------------------------------------------------------------- waterfall (moved onto the cliff lip) and the eyes alcove
WATERFALL = dict(x=30.2, top=9.4, y_cliff=24.35, lip_y=24.35, land_y=RESERVOIR['y'][1] - 1.45)   # (round 5) lands in open water, clear of the rim wall
FALL_CURTAIN = dict(c=(30.2, 24.55, TERRACE + 1.3), size=(2.2, 0.7, 2.6))
ALCOVE = dict(c=(30.2, 26.6), r=2.0, floor=TERRACE, door_y=28.55, entry_y=24.6, top=TERRACE + 3.2)
# eye 1 hangs on the facade's inner (north) face above the passage (it used to sit inside the lintel block, half buried);
# eye 0 sits clear above the observatory door's opening
EYES = {0: (30.2, 27.88, TERRACE + 2.62), 1: (30.2, 25.62, TERRACE + 3.05), 2: (32.05, 26.6, TERRACE + 1.7), 3: (28.35, 26.6, TERRACE + 1.7)}
# (bản 8) the north eye sits centred over the north door, on the face of the stair shaft's wall (it used to be set 0.3 m
# behind that face, inside the stone, and could not be seen)
ALCOVE_GRATE = dict(y=24.47, half=0.72, h=2.56, lift=2.5)        # iron grate in the passage behind the fall, up once the fall is stopped
OBS_SPIRAL = dict(c=(30.2, 30.0), r=1.45, z0=TERRACE, z1=10.8, turns=2.314, start=-90.0)   # enters from the alcove (south), tops out facing north-east

# ----------------------------------------------------------------------------- observatory on the plateau
OBS = dict(x=(25.0, 36.8), y=(25.4, 36.2), floor=10.8)          # over the cliff tops (10.2 / 10.7) and the plateau (9.6)
OBS_DOME = dict(c=(34.0, 33.4), r=2.4)
ARMILLARY = dict(c=(27.5, 32.2), r=0.9)
OBS_STELE = (29.6, 34.6)
SKY_SEAT = (26.4, 34.8)
MOON_MIRROR = dict(c=(26.2, 27.75, OBS['floor'] + 1.6), r=0.9)
STAR_RULE = (33.3, 33.95, OBS['floor'] + 1.05)                  # on a lectern inside the dome
STAR_BELLS = dict(c=(34.6, 29.6))                         # shrine 7 (New Game+)

# ----------------------------------------------------------------------------- sanctuary additions
# (bản 8) the three moved 1.7 / 1.45 / 1.2 m south: valve 0 stood right in front of the altar stair's top step (y 22.6), so the
# only way down was a sideways step from the nave onto a 25 cm tread; now 2 m of the aisle in front of the stair is clear
# (valve 0's linkage rod stays south of the east window, y 20.25 .. 21.75)
FINAL_VALVES = [(5.55, 20.1), (5.55, 18.75), (5.55, 17.4)]   # I_FinalValve0 (north) .. 2 (south); north end of the east aisle = altar stair
STAR_BASIN = dict(c=(0.0, 23.8), r=0.85, platform_r=1.35, top=PODIUM + 0.35, water=PODIUM + 0.28)
STAR_SLUICE = (1.75, 25.05)
# the altar slab (bệ thờ) lies over the top of the stair from the stele room; in chapter III its counterweight tips it up against
# the east wall (hinge on its east edge), opening a 1.0 x 3.15 m stairwell
ALTAR = dict(c=(5.15, 24.18), size=(1.1, 3.25, 0.26), hinge_x=5.7, angle=82.0, opening=(4.7, 5.7, 22.6, 25.75))   # (round 6) 90 put its bowls 6 cm into the east wall
SUN_DRUM = dict(c=(0.0, 19.4, SANCT['ridge'] + 0.55), r=0.75)

# ----------------------------------------------------------------------------- cistern under the court (chapter II/III)
CISTERN = dict(floor=-4.5, walk=-4.35, crown=-0.35, corridor_floor=-4.8, surge=-3.55, low=-4.75)
CHAMBERS = {
    'C0': dict(x=(-4.0, 4.0), y=(0.5, 7.0)),       # entry hall at the foot of the pool stair
    'C1': dict(x=(-14.0, -8.0), y=(-2.0, 8.0)),    # west chamber: sluice lever 0
    'C2': dict(x=(-14.0, -8.0), y=(12.0, 20.0)),   # north-west chamber: sluice lever 1
    'C3': dict(x=(-5.0, 0.2), y=(12.0, 20.0)),     # the survey team's last camp (shares its east wall with SR, centred on x 0.5)
    'SR': dict(x=(0.8, 7.0), y=(12.0, 20.0)),      # stele room under the sanctuary
    'DC': dict(x=(8.0, 13.0), y=(13.0, 19.0)),     # collapsed east chamber: the dig
}
CORRIDORS = {
    'A': dict(x=(-8.0, -4.0), y=(3.0, 4.6)),       # floods with every surge
    'B': dict(x=(-11.6, -10.0), y=(8.0, 12.0)),    # old flood channel: dry only while lever 0 is pulled
    'C': dict(x=(-8.0, -5.0), y=(18.0, 19.6)),     # to the camp: dry while lever 1 is pulled (or at low tide)
    'D': dict(x=(3.35, 4.4), y=(20.0, 21.35)),     # stele room → foot of the altar stair (chapter III)
    'E': dict(x=(7.0, 8.0), y=(15.4, 16.6)),       # crack into the collapsed chamber
    'RUN': dict(x=(-18.6, -14.6), y=(-10.0, -0.4)),   # lumen-run gallery (shrine 5), opens off C1's west wall
}
# shortcut: a straight stair under the court strip west of the sanctuary steps, descending east to a landing in front of the camp's
# south door; the court end is an iron lid (4.3 x 1.4 m) hinged on its north edge against the podium wall
SHORTCUT = dict(y=(8.7, 10.1), x_top=-9.2, x_front=-1.4, n=28, z_top=COURT, landing=(-1.4, 0.2, 8.7, 11.4), door=(-0.6, 11.7),
                opening=(-9.2, -4.9, 8.7, 10.1))
# (bản 8) the opening (and its iron lid) runs 0.7 m further east, over the 13th step: where it ended at x -5.6 the court slab's
# underside was only 1.67 m above the 16th step, less than the explorer's height, so you stuck there climbing up
FLOOR_HOLES = [(-9.2, -4.9, 8.7, 10.1)]                  # court-level openings (paving, floor colliders, underlay skip them)
# (bản 9) light wells over the two flood chambers: a square shaft through the crown of the vault, lined with stone, up to a
# worn stone well-head with a rusted iron grille in the court (C1) and in the west garden (C2). Sky light (never direct sun:
# the shaft is too deep and narrow) falls down them softly. They replace two flat iron grids that lay in the paving and in
# the grass with a warm beam under them at every hour (C1's sat under the hall roof, where no sky could reach it).
LIGHT_WELLS = [dict(c=(-11.0, 6.95), surf=COURT, name='1'),     # court strip north of the hall, over C1 (lever 0)
               dict(c=(-11.0, 17.0), surf=COURT, name='2')]     # west garden, over C2 (lever 1)
WELL = dict(inner=0.32, wall=0.2, curb=0.42)    # half opening, curb wall thickness, curb height above the floor


def well_rect(w, pad=0.0):
    h = WELL['inner'] + WELL['wall'] + pad
    return (w['c'][0] - h, w['c'][0] + h, w['c'][1] - h, w['c'][1] + h)


WELL_RECTS = [well_rect(w) for w in LIGHT_WELLS]
TERRAIN_COL_HOLES = [(-1.3, 1.3, -6.6, 1.0), (-9.6, 0.6, 8.3, 11.8), (3.1, 6.1, 19.8, 27.9), (28.0, 32.4, 27.6, 32.4)]
TABLET_DOOR = dict(x=0.5, y=(15.2, 16.8), h=2.1)        # top below the vault springing (-2.25): it used to cut into the ceiling
# dog-leg stair under the sanctuary's east aisle: flight A rises north from the stele room, flight B rises south to the altar opening
ALTAR_STAIR = dict(a_x=(3.35, 4.4), a_front=21.35, a_n=19, b_x=(4.7, 5.7), b_front=26.1, b_n=14, run=0.25, b_rise=0.185,
                   landing=(3.35, 5.7, 26.1, 27.2), landing_z=PODIUM - 14 * 0.185, ceiling=PODIUM - 0.25, divider=(4.4, 4.7))
ALTAR_STAIR_FOOT = (3.1, 5.95, 21.0, 27.45)                 # podium area above the stairwell (thin ceiling collider there)
SURVEY_CAMP = dict(recorder=(-2.6, 18.6), letter=(-1.2, 18.9), crate=(-3.9, 13.4), bedrolls=[(-4.0, 16.5), (-1.0, 13.4)],
                   lanterns=[(-2.0, 16.0), (-0.2, 19.2)], clock=(-2.5, 19.85))
STELE = dict(c=(3.9, 17.4), base=(1.3, 0.75, 0.35), body=(1.0, 0.42, 2.0))
STELE_ROOM = dict(letter=(1.4, 13.0), bedroll=(5.9, 13.2), lever=(5.0, 19.7))
DIG = dict(c=(10.6, 16.0), half=0.6)
LEVERS = {0: (-8.06, 6.6), 1: (-8.06, 13.2)}               # I_Sluice0 in C1, I_Sluice1 in C2 (east walls)

# ----------------------------------------------------------------------------- forest (outside the west wall)
FOREST_START = (-23.2, 16.0)
JUNCTIONS = [(-30.0, 16.0), (-38.0, 16.0), (-38.0, 25.0)]
FOREST_ROUTE = (19, 16, 19)
# exits per junction: word -> end point of the path stub (correct exits continue to the next node)
JUNCTION_EXITS = [
    {19: (-38.0, 16.0), 16: (-30.0, 21.5), 17: (-30.0, 10.0)},
    {16: (-38.0, 25.0), 17: (-38.0, 10.0), 19: (-44.0, 16.0)},
    {19: (-44.0, 25.0), 16: (-38.0, 31.0), 18: (-34.0, 25.0)},      # 19 ends at the foot of the stair tree
]
TREE_STAIR = dict(c=(-47.5, 25.0), trunk_r=1.25, top=12.2, r=(3.0, 4.0), start=0.0, turns=1.361, deck_r=4.3, scale=0.85, proto='stg0', yaw=220.0)   # (round 6) yaw 40 -> 220: a crown cluster hung across the last turn of the stair at head height
TREE_SHRINE = dict(c=(-57.0, 31.0), trunk_r=1.0, floor=13.2, r=3.4, scale=0.95, proto='stg1', yaw=200.0)   # floor is above the local ground
BRIDGE = None                                                           # rope bridge: computed from the two decks (exp_zones.forest)
BELLS = dict(c=(-23.8, 8.8))                                             # shrine 4 clearing beside the dry stream, off the first trail
STREAM = [(-20.9, 13.0), (-24.0, 12.6), (-30.0, 11.8), (-36.0, 10.2), (-42.0, 10.6), (-50.0, 12.4), (-58.0, 13.0)]
BURIED = (-36.4, 19.6)                                                  # artifact 9 (after the second star map)
FOREST_REGION = (-64.0, -19.5, 3.0, 36.0)                              # x0, x1, y0, y1 kept free of far-ring trees

# ----------------------------------------------------------------------------- optional shrines (rooms)
SHRINE_ROOMS = {
    0: dict(x=(-19.1, -13.6), y=(-13.9, -9.4), floor=COURT, door=('E', -11.6)),     # mirror maze, south of the hall
    3: dict(x=(-19.1, -14.6), y=(22.6, 27.2), floor=COURT, door=('E', 24.9)),       # shadow room, garden north-west
}
MAZE = dict(source=(-14.45, -11.6), mirrors=[(-15.6, -11.6), (-15.6, -10.35), (-18.0, -10.35)], target=(-18.0, -13.45),
            answer=(3, 3, 1), z=COURT + 1.2)
SHADOW = dict(statues=[(-17.6, 24.0), (-17.6, 24.9), (-17.6, 25.8)], wall_x=-18.65, lamp=(-15.2, 24.9))
WATER_LOCK = dict(c=(30.9, -15.0), floor=TERRACE)                       # shrine 1
# shrine 1, a three-step lock fed from the north: head pool (always full, fed by a spout) -> gate 2 -> chamber 2 -> gate 1 ->
# chamber 1 -> gate 0 -> chamber 0. Gate k sits at the upstream (north) end of chamber k; its notch sets how full chamber k is.
_wc = WATER_LOCK['c']
LOCK = dict(x=(_wc[0] - 0.75, _wc[0] + 0.75), y=(_wc[1] - 2.4, _wc[1] + 2.95), wall_t=0.22, wall_top=TERRACE + 0.85,
            gates=(_wc[1] - 0.8, _wc[1] + 0.8, _wc[1] + 2.25),                       # y of gate 0, 1, 2
            floors=(TERRACE + 0.09, TERRACE + 0.21, TERRACE + 0.33, TERRACE + 0.45),   # top of chamber 0, 1, 2 and the head pool
            rest=0.03, rise=0.1)                                                       # water above the floor at notch 0, per notch
LUMEN_RUN = [(-15.25, -1.8), (-17.95, -2.7), (-15.25, -3.8), (-17.95, -4.8), (-15.25, -5.8), (-17.95, -6.8), (-15.25, -7.8), (-17.95, -8.9)]

# ----------------------------------------------------------------------------- virtual archaeologist's desk (PC/editor stand-in for AR)
# (bản 8) a bigger tent (was 6 x 5 x 2.8): walking the camera round the stele (AR-5, 2 m away) put it outside the back wall
DESK = dict(origin=(200.0, 0.0, -40.0), size=(8.0, 9.0, 3.0))

# ----------------------------------------------------------------------------- checkpoints of the expansion (5..11)
CHECKPOINTS += [
    (0.0, 5.2, COURT, 0.0, 14.0),                 # 5 sanctuary steps at dusk
    (-11.2, 17.0, COURT, -19.0, 16.0),           # 6 west garden (postern)
    (-42.6, 25.8, None, -47.5, 25.0),            # 7 foot of the stair tree (z = local ground)
    (28.2, 28.6, OBS['floor'], 0.0, -5.0),       # 8 observatory, beside the stairhead
    (0.0, -9.6, COURT, 0.0, -5.0),               # 9 pool, south rim
    (-3.0, 17.4, CISTERN['floor'], 0.5, 16.0),   # 10 survey camp
    (2.2, 15.0, CISTERN['floor'], 4.0, 17.4),    # 11 stele room
]


# ----------------------------------------------------------------------------- solvers / checks for the expansion
def _ang(v):
    return math.atan2(v[1], v[0])


def _wrap(a, period):
    return (a + period / 2) % period - period / 2


def dawn_ritual_solve(seed=7, tries=6000):
    """Finds 3 dawn-mirror positions and 4 ceiling-aperture positions (xy) in the sanctuary so that for every drum
    stage each mirror reaches the star basin at exactly one of its 8 notches, with a margin; returns the table.
    Light from aperture A to mirror M is reflected toward the star T when the mirror normal bisects (A - M) and (T - M).
    The mirrors are spread around the star (≥ 60° apart as seen from it) so the three beams converge from three sides."""
    import random as _r
    rng = _r.Random(seed)
    T = np.array(STAR_BASIN['c'], float)
    step = math.pi / 4

    def free(p):
        x, y = p
        if not (-5.4 < x < 5.4 and 14.2 < y < 25.3):
            return False
        if math.hypot(x - T[0], y - T[1]) < STAR_BASIN['platform_r'] + 0.9:
            return False
        if abs(x - SANCT['diorama'][0]) < SANCT['diorama_size'][0] / 2 + 0.75 and abs(y - SANCT['diorama'][1]) < SANCT['diorama_size'][1] / 2 + 0.75:
            return False
        for (cx, cy) in SANCT['columns']:
            if math.hypot(x - cx, y - cy) < 0.95:
                return False
        if x > 4.3 and 18.4 < y < 23.6:
            return False
        for (bx, by) in ((-6.0, 16.5), (-6.0, 21.5), (6.0, 16.0), (-3.0, 25.6), (3.0, 25.6), ALTAR['c'], STAR_SLUICE):
            if math.hypot(x - bx, y - by) < 1.0:
                return False
        return True

    xs = np.arange(-5.2, 5.21, 0.25)
    ys = np.arange(13.8, 25.41, 0.25)
    AX, AY = np.meshgrid(xs, ys)
    A = np.stack([AX.ravel(), AY.ravel()], 1)
    A = A[~((np.abs(A[:, 0]) < 1.2) & (np.abs(A[:, 1] - SUN_DRUM['c'][1]) < 1.2))]
    best = None
    for _ in range(tries):
        ms = []
        for _k in range(400):
            p = (rng.uniform(-5.2, 5.2), rng.uniform(14.4, 25.2))
            if not free(p) or not (1.9 < math.hypot(p[0] - T[0], p[1] - T[1]) < 5.5):
                continue
            ang = math.atan2(p[1] - T[1], p[0] - T[0])
            if any(abs(_wrap(ang - math.atan2(q[1] - T[1], q[0] - T[0]), 2 * math.pi)) < math.radians(60) for q in ms):
                continue
            ms.append(p)
            if len(ms) == 3:
                break
        if len(ms) < 3:
            continue
        M_ = np.array(ms)
        U = A[:, None, :] - M_[None, :, :]                       # (n, 3, 2) mirror -> aperture
        V = (T[None, :] - M_)[None, :, :]
        du = np.arctan2(U[..., 1], U[..., 0])
        dv = np.arctan2(V[..., 1], V[..., 0])
        diff = (du - dv + math.pi) % (2 * math.pi) - math.pi
        good = (np.abs(diff) > math.radians(25)) & (np.abs(diff) < math.radians(155)) & (np.linalg.norm(U, axis=2) > 1.2)
        ok = good.all(1)
        if ok.sum() < 4:
            continue
        P = (dv + diff / 2)[ok]                                   # required normal angle per aperture and mirror
        Ap = A[ok]
        tol = np.array([0.42 * math.asin(min(0.99, STAR_BASIN['r'] / float(np.linalg.norm(T - m)))) for m in M_])
        for i0 in range(0, len(Ap), 2):
            ref = P[i0]
            d = (P - ref + step / 2) % step - step / 2
            inside = (np.abs(d) < tol).all(1)
            cand = np.nonzero(inside)[0]
            if len(cand) < 4:
                continue
            rows = {}
            for k in cand:
                row = tuple(int(round((P[k, j] - ref[j] - d[k, j]) / step)) % 8 for j in range(3))
                rows.setdefault(row, []).append(k)
            if len(rows) < 4:
                continue
            keys = sorted(rows, key=lambda r: -len(rows[r]))
            pick = []
            for r in keys:
                k = min(rows[r], key=lambda k: float(np.max(np.abs(d[k]) / tol)))
                if all(np.hypot(*(Ap[k] - Ap[q])) > 2.0 for q, _ in pick):
                    pick.append((k, r))
                if len(pick) == 4:
                    break
            if len(pick) < 4:
                continue
            if any(sum(1 for j in range(3) if pick[i][1][j] != pick[(i + 1) % 4][1][j]) < 2 for i in range(4)):
                continue
            margin = min(1 - float(np.max(np.abs(d[k]) / tol)) for k, _ in pick)
            if best is None or margin > best[0]:
                best = (margin, ms, [tuple(map(float, Ap[k])) for k, _ in pick], [r for _, r in pick], ref.copy())
        if best is not None and best[0] > 0.5:
            break
    if best is None:
        raise RuntimeError('dawn ritual: no layout found')
    margin, ms, apertures, rows, ref = best
    shift = [0, 0, 0]
    for j in range(3):
        used = {r[j] for r in rows}
        for s_ in (2, 3, 5, 1, 6, 4, 7):
            if all((u + s_) % 8 != 0 for u in used):
                shift[j] = s_
                break
    table = [[(r[j] + shift[j]) % 8 for j in range(3)] for r in rows]
    normal0 = []
    for j in range(3):
        a0 = float(ref[j]) - shift[j] * step
        normal0.append((math.cos(a0), math.sin(a0), 0.0))
    return dict(margin=float(margin), mirrors=[tuple(map(float, m)) for m in ms], apertures=apertures, table=table, normal0=normal0)


def maze_check():
    """Mirror maze (shrine 0): double-sided mirrors with 4 poses (plane angle 45° * pose). Returns the poses that bring
    the beam from the source crystal to the target eye (must be exactly MAZE['answer'])."""
    sols = []
    for a in range(4):
        for b in range(4):
            for c in range(4):
                poses = (a, b, c)
                p = np.array(MAZE['source'], float)
                d = np.array([-1.0, 0.0])
                hit = False
                used = set()
                for _ in range(8):
                    best = None
                    for i, mc in enumerate(MAZE['mirrors']):
                        if i in used and False:
                            continue
                        q = np.array(mc) - p
                        t = q @ d
                        if t < 1e-3 or np.linalg.norm(q - d * t) > 0.12:
                            continue
                        if best is None or t < best[0]:
                            best = (t, i)
                    tq = np.array(MAZE['target']) - p
                    tt = tq @ d
                    if tt > 1e-3 and np.linalg.norm(tq - d * tt) < 0.15 and (best is None or tt < best[0]):
                        hit = True
                        break
                    if best is None:
                        break
                    t, i = best
                    p = p + d * t
                    al = math.radians(45.0 * poses[i])
                    w = np.array([math.cos(al), math.sin(al)])
                    d = 2 * (d @ w) * w - d
                    d = d / np.linalg.norm(d)
                if hit:
                    sols.append(poses)
    return sols


# Result of dawn_ritual_solve() (takes several minutes; run `python3 layout.py --solve-dawn` to regenerate). The table is
# copied into Core/Difficulty.cs (Solutions.RitualTable) and checked by the C# LightModel test against layout.json.
DAWN_FIXED = {'margin': 0.128, 'mirrors': [(1.288730360805424, 21.562563748293453), (-1.9004050895252877, 21.703983962691968),
                                           (-1.9406611003665852, 25.043963674180972)],
              'apertures': [(-3.95, 25.05), (-0.45, 18.05), (-2.45, 23.05), (4.3, 24.3)],
              'table': [[2, 3, 2], [3, 1, 3], [2, 3, 3], [1, 2, 4]],
              'normal0': [(0.7296283857406155, 0.6838438555120193, 0.0), (0.6380400803263533, -0.7700031531735053, 0.0),
                          (-0.9592351090535355, 0.28260928073765007, 0.0)]}
DAWN_Z = dict(mirror=PODIUM + 1.15, aperture=SANCT['roof_eave'] - 0.2)
DAWN = None


def dawn():
    global DAWN
    if DAWN is None:
        import sys as _s
        DAWN = dawn_ritual_solve() if '--solve-dawn' in _s.argv else DAWN_FIXED
    return DAWN


def export_json(path):
    ns = mirror_normals_solved()
    dw = dawn()
    data = dict(
        sun_dir=SUN_DIR, skylight=skylight_point(), skylight_half=SKYLIGHT_HALF,
        mirrors=[dict(c=c, r=MIRROR_RADIUS, normal_solved=n, initial=MIRROR_INITIAL[i], solution=MIRROR_SOLUTION[i])
                 for i, (c, n) in enumerate(zip(MIRROR_CENTERS, ns))],
        mirror_steps=MIRROR_STEPS, receiver=RECEIVER, receiver_n=RECEIVER_N, receiver_r=0.32,
        dawn=dict(star=STAR_BASIN['c'], star_r=STAR_BASIN['r'], openings=[(a[0], a[1]) for a in dw['apertures']],
                  mirrors=[dict(c=m, normal0=n, r=0.4) for m, n in zip(dw['mirrors'], dw['normal0'])], table=dw['table']),
        maze=MAZE, cistern=CISTERN, chambers=CHAMBERS, corridors=CORRIDORS, junctions=JUNCTIONS, route=FOREST_ROUTE,
        hall=HALL, hall_floor=HALL_FLOOR,
        gate_solution=GATE_SOLUTION, turntables=TURNTABLES, pieces=PIECES, channels=CHANNELS,
        gear_teeth=GEAR_TEETH, gear_r=GEAR_R, gear_centers=GEAR_CENTERS,
        levels=dict(ground=GROUND, court=COURT, podium=PODIUM, terrace=TERRACE),
        reservoir=RESERVOIR, wheel=WHEEL, pit=PIT, tailrace=TAILRACE, regulator=REGULATOR,
        release=RELEASE, rill=RILL, pool=POOL,
    )
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1, ensure_ascii=False)


# ----------------------------------------------------------------------------- drain pits (bản 9b)
def _drain_pits():
    """Every drain on the site, as built pits: the four decoy drains on the terrace, one under each turntable overflow
    notch (in the catch basin floor, where the overflow lands), the pool sump under the spout and the regulator overflow."""
    out = []
    chz = {c['id']: c for c in CHANNELS}
    for dn, pos in DRAINS.items():
        c = chz[dn]
        e, p = np.array(c['path'][-1], float), np.array(c['path'][-2], float)
        d = (e - p) / np.linalg.norm(e - p)
        out.append(dict(name=dn, c=tuple(pos), top=TERRACE, half=DRAIN_HALF, frame=DRAIN_FRAME, depth=0.85,
                        out=(float(d[0]), float(d[1])), bars='x' if abs(d[0]) > abs(d[1]) else 'y'))
    n0, n1, sgn = SPILL_NOTCH
    for cid in SPILL_CHANNELS:
        c = chz[cid]
        e, p = np.array(c['path'][-1], float), np.array(c['path'][-2], float)
        d = (e - p) / np.linalg.norm(e - p)
        side = np.array([-d[1], d[0]]) * sgn
        q = e - d * 0.05 + side * 0.67
        tt = min(TURNTABLES, key=lambda t: (t['c'][0] - q[0]) ** 2 + (t['c'][1] - q[1]) ** 2)
        out.append(dict(name='S' + cid, c=(float(q[0]), float(q[1])), top=TERRACE + 0.06, half=0.15, frame=0.06, depth=0.6,
                        out=(float(side[0]), float(side[1])), bars='x' if abs(d[0]) > abs(d[1]) else 'y', tt=tt['id']))
    ps = POOL_SUMP
    out.append(dict(name='Sump', c=((ps['x'][0] + ps['x'][1]) / 2, (ps['y'][0] + ps['y'][1]) / 2), top=POOL['floor'], half=0.3, frame=0.2,
                    depth=0.9, out=(1.0, 0.0), bars='y'))
    rc = REGULATOR['c']
    out.append(dict(name='Reg', c=(rc[0], rc[1] + REGULATOR['half'] + 0.5), top=COURT - 0.05, half=0.25, frame=0.12, depth=0.8,
                    out=(0.0, 1.0), bars='x'))
    return out


DRAIN_PITS = _drain_pits()
DRAIN_RECTS = {d['name']: (d['c'][0] - d['half'] - d['frame'], d['c'][0] + d['half'] + d['frame'],
                           d['c'][1] - d['half'] - d['frame'], d['c'][1] + d['half'] + d['frame']) for d in DRAIN_PITS}


if __name__ == '__main__':
    import sys
    export_json(sys.argv[1] if len(sys.argv) > 1 else 'layout.json')
    print('skylight', skylight_point())
    print('drains', DRAIN_PITS)
    print('mirror yaw0/tilt', mirror_yaw_and_tilt())
    print('maze solutions', maze_check())
    print('dawn', dawn())
    print('gear centers', GEAR_CENTERS)
    print('line shaft', LINE_SHAFT)
