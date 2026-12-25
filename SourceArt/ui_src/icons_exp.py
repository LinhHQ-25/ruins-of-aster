"""Expansion UI icons (journal tabs, torch lenses, battery, day/night, AR, desk, difficulty, map markers, finds).

Same rules as icons.py: 128x128, white on transparent, STROKE 6.5 px, round caps, ~10 px margin. Imported by icons.py.
"""
import numpy as np

from uikit import arc_pts, bezier, rotate, translate

STROKE = 6.5


def icon_tab_quest(p):                       # scroll with a tick: objectives
    p.rrect(30, 22, 98, 106, 8)
    p.line([(42, 46), (86, 46)])
    p.line([(42, 62), (78, 62)])
    p.line([(44, 84), (56, 94), (84, 72)], w=8)


def icon_tab_dict(p):                        # open book with an Aster glyph on the right page
    for s in (-1, 1):
        top = bezier((64, 34), (64 + s * 18, 26), (64 + s * 32, 27), (64 + s * 44, 30), 40)
        bot = bezier((64 + s * 44, 98), (64 + s * 32, 95), (64 + s * 18, 94), (64, 102), 40)
        p.line(np.vstack([top, bot, [(64, 34)]]))
    p.line([(64, 34), (64, 102)])
    p.line([(76, 52), (96, 52)], w=5)
    p.line([(86, 52), (86, 82)], w=5)
    p.line([(76, 82), (96, 82)], w=5)
    p.line([(34, 50), (52, 50)], w=4)
    p.line([(34, 62), (52, 62)], w=4)
    p.line([(34, 74), (48, 74)], w=4)


def icon_tab_notes(p):                       # two stacked notes
    p.rrect(38, 20, 100, 92, 6)
    p.rrect(26, 34, 88, 108, 6)
    for y in (54, 68, 82):
        p.line([(38, 54 + (y - 54)), (74, 54 + (y - 54))], w=5)


def icon_tab_finds(p):                       # amphora: artifacts
    body = np.vstack([bezier((52, 34), (30, 52), (34, 90), (56, 106), 40), [(72, 106)],
                      bezier((72, 106), (94, 90), (98, 52), (76, 34), 40)])
    p.line(body)
    p.line([(52, 34), (52, 24), (76, 24), (76, 34)])
    p.arc(46, 44, 10, 120, 260, w=5)
    p.arc(82, 44, 10, -80, 60, w=5)
    p.line([(44, 66), (84, 66)], w=4)


def _beam(p, spread, dots=False, ring=False):
    # torch body on the left pointing right, the light cone opening to the right
    p.rrect(12, 54, 44, 74, 4)
    p.rrect(44, 48, 56, 80, 3)
    p.line([(60, 52), (114, 52 - spread)], w=5)
    p.line([(60, 76), (114, 76 + spread)], w=5)
    if dots:
        for (x, y) in ((76, 64), (92, 52), (98, 74), (108, 62)):
            p.disc(x, y, 4.5)
    if ring:
        p.circle(100, 64, 10, w=5)


def crescent(p, cx, cy, r, off=0.42):
    p.disc(cx, cy, r)
    p.sub(p.c.cov(p.c.sd_circle(cx + r * off, cy - r * 0.18, r * 0.86)))


def icon_lens_white(p):
    _beam(p, 22)


def icon_lens_uv(p):
    _beam(p, 18, dots=True)


def icon_lens_focus(p):
    _beam(p, 2, ring=True)


def icon_battery(p):
    p.rrect(18, 40, 102, 88, 8)
    p.rrect_fill(104, 54, 112, 74, 2)
    for k in range(3):
        p.rrect_fill(28 + k * 24, 50, 46 + k * 24, 78, 3)


def icon_crank(p):                           # hand-crank dynamo: wheel + handle
    p.circle(56, 70, 28)
    p.disc(56, 70, 7)
    p.line([(56, 70), (88, 40)])
    p.line([(88, 40), (102, 40)], w=10)


def icon_day(p):
    p.circle(64, 64, 20)
    for k in range(8):
        a = np.radians(k * 45)
        p.line([(64 + 30 * np.cos(a), 64 + 30 * np.sin(a)), (64 + 44 * np.cos(a), 64 + 44 * np.sin(a))])


def icon_night(p):
    crescent(p, 58, 66, 40)
    for (x, y, r) in ((96, 30, 4.5), (108, 54, 3.5)):
        p.disc(x, y, r)


def icon_dawn(p):
    p.line([(16, 84), (112, 84)])
    p.arc(64, 84, 26, 180, 360)
    for ang in (200, 235, 270, 305, 340):
        a = np.radians(ang)
        p.line([(64 + 34 * np.cos(a), 84 + 34 * np.sin(a)), (64 + 46 * np.cos(a), 84 + 46 * np.sin(a))])
    p.line([(36, 100), (92, 100)], w=5)


def icon_phone_ar(p):                        # phone with AR corner brackets around a glyph
    p.rrect(36, 14, 92, 114, 10)
    p.line([(56, 102), (72, 102)], w=5)
    for (x, y, dx, dy) in ((46, 30, 1, 1), (82, 30, -1, 1), (46, 86, 1, -1), (82, 86, -1, -1)):
        p.line([(x, y + dy * 12), (x, y), (x + dx * 12, y)], w=5)
    p.disc(64, 58, 9)


def icon_desk(p):                            # archaeologist's desk: table, lamp and a stele
    p.line([(14, 84), (114, 84)])
    p.line([(26, 84), (26, 112)])
    p.line([(102, 84), (102, 112)])
    p.rrect(70, 44, 94, 84, 4)
    p.line([(30, 84), (38, 56), (58, 50)], w=5)
    p.line([(50, 42), (66, 50), (54, 60)], w=5)


def icon_mode_explore(p):                    # footprints
    for (cx, cy, rot) in ((48, 80, -12), (80, 46, 12)):
        pts = translate(rotate(np.array([[0, -16], [10, -4], [8, 14], [0, 18], [-8, 14], [-10, -4]], float), rot), cx, cy)
        p.fill(pts, round_=2)
        for k in range(3):
            q = translate(rotate(np.array([[-8 + k * 8, -26]], float), rot), cx, cy)[0]
            p.disc(q[0], q[1], 3.5)


def icon_mode_archaeologist(p):              # brush and trowel crossed
    p.line([(28, 100), (90, 38)])
    p.fill([(84, 30), (104, 26), (98, 46), (90, 44)], round_=2)
    p.line([(100, 100), (48, 48)])
    p.fill([(38, 30), (56, 36), (50, 56), (30, 50)], round_=3)


def icon_mode_scholar(p):                    # book + magnifier
    p.rrect(20, 34, 82, 104, 6)
    p.line([(32, 56), (70, 56)], w=5)
    p.line([(32, 72), (62, 72)], w=5)
    p.circle(88, 46, 18)
    p.line([(100, 60), (114, 76)], w=8)


def icon_marker_player(p):
    p.fill([(64, 14), (102, 108), (64, 86), (26, 108)], round_=3)


def icon_marker_flag(p):
    p.line([(40, 112), (40, 18)])
    p.fill([(40, 20), (98, 34), (40, 52)], round_=2)


def icon_marker_shrine(p):                   # small temple
    p.fill([(18, 52), (64, 22), (110, 52)], round_=2)
    p.line([(30, 58), (30, 100)])
    p.line([(64, 58), (64, 100)])
    p.line([(98, 58), (98, 100)])
    p.line([(18, 106), (110, 106)])


def icon_marker_question(p):
    p.arc(64, 44, 20, 180, 405)
    p.line([(64 + 20 * np.cos(np.radians(405)), 44 + 20 * np.sin(np.radians(405))), (64, 76)])
    p.disc(64, 98, 6)


def icon_find_seal(p):                       # half of a round seal
    p.fill(np.vstack([arc_pts(60, 64, 40, 90, 270, 80), [(60, 24)]]))
    p.line([(70, 22), (74, 40), (66, 56), (74, 74), (68, 90), (72, 106)], w=5)


def icon_find_tablet(p):
    p.rrect(32, 18, 96, 110, 10)
    for y in (40, 58, 76, 94):
        p.line([(46, y), (82, y)], w=5)


def icon_find_fragment(p):                   # broken stele piece
    p.fill([(30, 108), (30, 40), (52, 22), (70, 34), (78, 26), (98, 46), (98, 108)], round_=3)


def icon_rubbing(p):                          # paper with a charcoal stick
    p.rrect(18, 26, 86, 108, 4)
    p.line([(30, 50), (72, 50)], w=4)
    p.line([(30, 66), (64, 66)], w=4)
    p.line([(70, 104), (110, 64)], w=10)


def icon_lever(p):
    p.line([(30, 104), (98, 104)])
    p.arc(64, 104, 18, 180, 360)
    p.line([(64, 104), (92, 34)])
    p.disc(94, 30, 9)


def icon_bell(p):
    p.line(np.vstack([[(64, 18)], bezier((64, 26), (40, 30), (38, 70), (24, 94), 40), [(104, 94)],
                      bezier((104, 94), (90, 70), (88, 30), (64, 26), 40)]))
    p.disc(64, 104, 7)


def icon_star(p):
    pts = [(64 + (44 if k % 2 == 0 else 18) * np.cos(np.radians(-90 + k * 45)), 64 + (44 if k % 2 == 0 else 18) * np.sin(np.radians(-90 + k * 45))) for k in range(8)]
    p.fill(pts, round_=1)


def icon_eye(p):
    a = arc_pts(64, 98, 56, 220, 320, 60)
    b = arc_pts(64, 30, 56, 40, 140, 60)
    p.line(np.vstack([a, b]), closed=True)
    p.circle(64, 64, 14)
    p.disc(64, 64, 6)


def icon_dig(p):                             # trowel
    p.fill([(70, 20), (104, 40), (82, 74), (58, 52)], round_=3)
    p.line([(64, 62), (30, 100)], w=10)


def icon_rest(p):                            # bedroll + moon: rest until night/dawn
    p.rrect(16, 78, 112, 102, 10)
    p.circle(30, 90, 6, w=5)
    crescent(p, 76, 40, 22)


def icon_recorder(p):                        # cassette recorder
    p.rrect(16, 34, 112, 100, 8)
    p.circle(44, 64, 12)
    p.circle(84, 64, 12)
    p.line([(44, 84), (84, 84)], w=5)


EXP_ICONS = [
    ("tab_quest", icon_tab_quest), ("tab_dict", icon_tab_dict), ("tab_notes", icon_tab_notes), ("tab_finds", icon_tab_finds),
    ("lens_white", icon_lens_white), ("lens_uv", icon_lens_uv), ("lens_focus", icon_lens_focus), ("battery", icon_battery),
    ("crank", icon_crank), ("day", icon_day), ("night", icon_night), ("dawn", icon_dawn), ("phone_ar", icon_phone_ar),
    ("desk", icon_desk), ("mode_explore", icon_mode_explore), ("mode_archaeologist", icon_mode_archaeologist),
    ("mode_scholar", icon_mode_scholar), ("marker_player", icon_marker_player), ("marker_flag", icon_marker_flag),
    ("marker_shrine", icon_marker_shrine), ("marker_question", icon_marker_question), ("find_seal", icon_find_seal),
    ("find_tablet", icon_find_tablet), ("find_fragment", icon_find_fragment), ("rubbing", icon_rubbing), ("lever", icon_lever),
    ("bell", icon_bell), ("star", icon_star), ("eye", icon_eye), ("dig", icon_dig), ("rest", icon_rest), ("recorder", icon_recorder),
]
