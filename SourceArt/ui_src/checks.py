"""Ruins of Aster - UI kit visual checks: contact sheets + mockups (ui_out/check/).

build(out_root, manifest_entries) renders:
  check/contact_sprites.png  every sprite on sand / dark / sky backgrounds + 9-slice stretch tests
  check/contact_icons.png    every icon at 128 / 32 / 24 px, light-on-dark and dark-on-paper
  check/mockup_hud.png       1600x900 in-game HUD (objective, pause, joystick, interact, crosshair)
  check/mockup_inventory.png 1600x900 bag panel with tabs, 8 slots, detail card + "Quan sát"
  check/mockup_dialogs.png   1600x900 results card + crest, settings sliders, toasts, journal, AR scan
Sprites are composed exactly like uGUI would (Sliced with the manifest borders) to validate them.
Nothing runs at import time.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from uikit import nine_slice, tint

REF_DIR = "/home/claude/src/02_ANH_MAU"
CREAM = (241, 227, 198)
MUTED = (157, 179, 173)
GOLD_TXT = (227, 184, 102)
DARK_TXT = (16, 35, 38)
# concept-art UI in IMG_0773 frame 03 (objective, pause, joystick, look pad, hand, label)
HUD_ERASE = [(10, 543, 212, 610), (720, 568, 30), (98, 840, 90), (645, 818, 66), (713, 876, 38),
             (676, 902, 752, 932)]
C01 = lambda c: tuple(v / 255.0 for v in c)


class Kit:
    def __init__(self, root, entries):
        self.root = root
        self.entries = entries
        self.border = {os.path.basename(e["file"])[:-4]: e.get("border") for e in entries}
        self.cache = {}
        self.fonts = os.path.join(root, "fonts")

    def sprite(self, name):
        if name not in self.cache:
            self.cache[name] = Image.open(os.path.join(self.root, "sprites", name + ".png")).convert("RGBA")
        return self.cache[name]

    def icon(self, name, size, color, alpha=1.0):
        im = Image.open(os.path.join(self.root, "icons", name + ".png")).convert("RGBA")
        im = im.resize((int(size), int(size)), Image.LANCZOS)
        return tint(im, C01(color), alpha)

    def font(self, face, size):
        files = {"r": "BeVietnamPro-Regular.ttf", "m": "BeVietnamPro-Medium.ttf",
                 "sb": "BeVietnamPro-SemiBold.ttf", "b": "BeVietnamPro-Bold.ttf",
                 "lsb": "Lora-SemiBold.ttf", "lb": "Lora-Bold.ttf"}
        return ImageFont.truetype(os.path.join(self.fonts, files[face]), int(size))


class Comp:
    """A 1600x900 mock screen; layout units are 1920x1080 reference pixels scaled by s."""

    def __init__(self, kit, bg, size=(1600, 900)):
        self.kit = kit
        self.W, self.H = size
        self.s = self.W / 1920.0
        self.im = bg.convert("RGBA").resize(size, Image.LANCZOS)

    def put(self, img, x, y, alpha=1.0):
        if alpha < 1:
            a = np.asarray(img).copy()
            a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
            img = Image.fromarray(a, "RGBA")
        self.im.alpha_composite(img, (int(round(x)), int(round(y))))

    def sliced(self, name, x, y, w, h, alpha=1.0):
        b = self.kit.border[name]
        spr = self.kit.sprite(name)
        img = nine_slice(spr, b, (w, h), self.s) if b else spr.resize((int(w), int(h)), Image.LANCZOS)
        self.put(img, x, y, alpha)

    def simple(self, name, cx, cy, size, alpha=1.0):
        spr = self.kit.sprite(name)
        w, h = (size, size * spr.height / spr.width) if np.isscalar(size) else size
        img = spr.resize((int(round(w)), int(round(h))), Image.LANCZOS)
        self.put(img, cx - img.width / 2, cy - img.height / 2, alpha)

    def icon(self, name, cx, cy, size, color, alpha=1.0):
        ic = self.kit.icon(name, size, color, alpha)
        self.put(ic, cx - ic.width / 2, cy - ic.height / 2)

    def ring(self, cx, cy, r, w, color):
        k = 4
        n = int(2 * (r + w) + 4)
        yy, xx = np.mgrid[0:n * k, 0:n * k]
        d = np.abs(np.hypot((xx + 0.5) / k - n / 2, (yy + 0.5) / k - n / 2) - r) - w / 2
        a = np.clip(0.5 - d * k, 0, 1).astype(np.float32)
        a = np.asarray(Image.fromarray(a, "F").resize((n, n), Image.LANCZOS)).clip(0, 1)
        img = np.zeros((n, n, 4), np.uint8)
        img[..., :3] = color
        img[..., 3] = (a * 255).astype(np.uint8)
        self.put(Image.fromarray(img, "RGBA"), cx - n / 2, cy - n / 2)

    def text(self, xy, s, face, size, color, anchor="lm", shadow=False, alpha=255):
        f = self.kit.font(face, size)
        lay = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        if shadow:
            sh = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((xy[0], xy[1] + 2), s, font=f, fill=(0, 0, 0, 170), anchor=anchor)
            self.im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.5)))
        d.text(xy, s, font=f, fill=tuple(color) + (alpha,), anchor=anchor)
        self.im.alpha_composite(lay)

    def save(self, path):
        self.im.convert("RGB").save(path, quality=95)


def ref_frame(img_name, box, blur, erase=()):
    """Crop a reference frame to 16:9, optionally paint out the concept-art UI (circles (x,y,r) or
    rects (x0,y0,x1,y1) in sheet px) with a normalized-convolution fill, then blur."""
    im = Image.open(os.path.join(REF_DIR, img_name)).convert("RGB")
    if erase:
        from scipy import ndimage
        a = np.asarray(im).astype(np.float32)
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        hole = np.zeros(a.shape[:2], bool)
        for e in erase:
            if len(e) == 3:
                hole |= np.hypot(xx - e[0], yy - e[1]) <= e[2]
            else:
                hole |= (xx >= e[0]) & (xx <= e[2]) & (yy >= e[1]) & (yy <= e[3])
        valid = (~hole).astype(np.float32)
        num = np.stack([ndimage.gaussian_filter(a[..., k] * valid, 18) for k in range(3)], -1)
        den = ndimage.gaussian_filter(valid, 18)[..., None]
        fill = num / np.maximum(den, 1e-4)
        soft = ndimage.gaussian_filter(hole.astype(np.float32), 3)[..., None]
        a = a * (1 - soft) + fill * soft
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im = im.crop(box)
    im = im.resize((1600, 900), Image.LANCZOS)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return im


# ----------------------------------------------------------------------------- mockups
def mockup_hud(kit, path):
    bg = ref_frame("IMG_0773.jpeg", (10, 530, 746, 944), 10, erase=HUD_ERASE)
    c = Comp(kit, bg)
    s = c.s
    # objective card (top-left)
    ox, oy, ow, oh = 30, 30, 430 * s * 1.2, 112 * s * 1.2
    c.sliced("ui_objective", ox, oy, ow, oh)
    c.icon("target", ox + 58 * s, oy + oh / 2, 46 * s, GOLD_TXT)
    c.text((ox + 100 * s, oy + oh * 0.36), "Nhiệm vụ", "sb", 25 * s, GOLD_TXT)
    c.text((ox + 100 * s, oy + oh * 0.68), "Khảo sát khu trại.", "r", 24 * s, CREAM)
    # pause (top-right)
    pr = 112 * s
    c.simple("ui_button_round", c.W - 30 - pr / 2, 30 + pr / 2, pr)
    c.icon("pause", c.W - 30 - pr / 2, 30 + pr / 2, pr * 0.46, CREAM)
    # joystick (bottom-left)
    jb = 320 * s
    jx, jy = 40 + jb / 2, c.H - 40 - jb / 2
    c.simple("ui_joystick_base", jx, jy, jb)
    c.simple("ui_joystick_knob", jx + 18 * s, jy - 26 * s, 140 * s)
    # interact (bottom-right)
    hr = 150 * s
    hx, hy = c.W - 44 - hr / 2, c.H - 80 - hr / 2
    c.simple("ui_button_round", hx, hy, hr)
    c.icon("hand", hx, hy, hr * 0.50, CREAM)
    c.text((hx, hy + hr / 2 + 26 * s), "Tương tác", "m", 24 * s, CREAM, anchor="mm", shadow=True)
    # crosshair
    c.simple("ui_crosshair", c.W / 2, c.H / 2, 32 * s)
    c.save(path)


def mockup_inventory(kit, path):
    bg = ref_frame("IMG_0773.jpeg", (10, 530, 746, 944), 12, erase=HUD_ERASE)
    c = Comp(kit, bg)
    c.simple("ui_vignette", c.W / 2, c.H / 2, (c.W, c.H))
    s = c.s
    # main panel
    px, py, pw, ph = 150, 180, 860, 535
    c.sliced("ui_panel", px, py, pw, ph)
    # tabs
    tx, ty, tw, th = px + 32, py + 32, 300, 66
    c.sliced("ui_tab_active", tx, ty, tw, th)
    c.icon("bag", tx + 40, ty + th / 2, 34, GOLD_TXT)
    c.text((tx + 70, ty + th / 2), "Túi đồ", "sb", 25, CREAM)
    c.sliced("ui_tab", tx + tw + 16, ty, tw, th)
    c.icon("journal", tx + tw + 16 + 40, ty + th / 2, 34, MUTED)
    c.text((tx + tw + 16 + 70, ty + th / 2), "Nhật ký", "m", 25, MUTED)
    c.icon("close", px + pw - 52, ty + th / 2, 34, CREAM)
    c.text((px + pw - 112, ty + th / 2), "4 / 8", "m", 20, MUTED, anchor="rm")
    # slot grid 4x2
    gx, gy = px + 32, ty + th + 26
    cell, gap = 186, 12
    items = [("journal", "Nhật ký", CREAM), ("flashlight", "Đèn pin", CREAM), ("aster", "Đĩa đá", GOLD_TXT),
             ("valve", "Van tay", (214, 174, 104)), ("gear", "Bánh răng", (214, 174, 104)), None, None, None]
    for i, it in enumerate(items):
        x = gx + (i % 4) * (cell + gap)
        y = gy + (i // 4) * (cell + gap)
        sel = i == 2
        c.sliced("ui_slot_selected" if sel else "ui_slot", x, y, cell, cell)
        if it:
            name, label, col = it
            if sel:
                c.simple("ui_glow", x + cell / 2, y + cell / 2 - 14, cell * 0.8, alpha=0.55)
            c.icon(name, x + cell / 2, y + cell / 2 - 16, 82, col)
            c.text((x + cell / 2, y + cell - 30), label, "m", 19, CREAM, anchor="mm")
        else:
            c.text((x + cell / 2, y + cell / 2 - 4), "+", "r", 46, MUTED, anchor="mm", alpha=95)
    # detail card
    dx, dy, dw, dh = px + pw + 30, py, 420, ph
    c.sliced("ui_panel_plain", dx, dy, dw, dh)
    c.text((dx + 36, dy + 58), "Đĩa đá", "lsb", 32, GOLD_TXT)
    c.sliced("ui_card", dx + 30, dy + 92, dw - 60, 200)
    c.simple("ui_glow", dx + dw / 2, dy + 192, 210, alpha=0.65)
    c.icon("aster", dx + dw / 2, dy + 192, 136, GOLD_TXT)
    c.text((dx + 36, dy + 330), "Một đĩa đá cổ, khắc biểu tượng", "r", 21, CREAM)
    c.text((dx + 36, dy + 362), "hoa Aster ở mặt trước.", "r", 21, CREAM)
    c.simple("ui_divider", dx + dw / 2, dy + 400, (dw - 60, 26))
    bx, by, bw, bh = dx + 30, dy + dh - 30 - 76, dw - 60, 76
    c.sliced("ui_button_primary", bx, by, bw, bh)
    c.icon("camera", bx + bw / 2 - 74, by + bh / 2, 36, DARK_TXT)
    c.text((bx + bw / 2 - 44, by + bh / 2), "Quan sát", "sb", 27, DARK_TXT)
    # back chevron (screen-level)
    c.icon("back", 96, py + 64, 46, CREAM)
    c.save(path)


def mockup_dialogs(kit, path):
    bg = ref_frame("IMG_0783.jpeg", (40, 522, 723, 906), 8)
    c = Comp(kit, bg)
    s = c.s
    # ---- results card with crest (left)
    rx, ry, rw, rh = 60, 110, 520, 520
    c.sliced("ui_panel", rx, ry, rw, rh)
    piv_y = [e for e in kit.entries if e["file"].endswith("ui_ornament_top.png")][0]["pivot"][1]
    k = s * 1.15
    ow, oh = 256 * k, 96 * k
    # pivot (Unity: from the bottom) placed on the panel's gold line, 6 px below the edge at 1:1
    line_y = ry + 6 * s
    c.simple("ui_ornament_top", rx + rw / 2, line_y - (0.5 - piv_y) * oh, ow)
    c.text((rx + rw / 2, ry + 96), "Hoàn thành khảo sát", "lb", 36, GOLD_TXT, anchor="mm")
    c.simple("ui_divider", rx + rw / 2, ry + 146, (rw - 70, 26))
    stats = [("puzzle", "Câu đố", "4/4"), ("ar_card", "AR", "1/1"), ("journal", "Ghi chép", "2/3")]
    for i, (ic, lab, val) in enumerate(stats):
        cx = rx + rw / 2 + (i - 1) * 150
        c.icon(ic, cx, ry + 222, 50, GOLD_TXT)
        c.text((cx, ry + 280), lab, "r", 21, CREAM, anchor="mm")
        c.text((cx, ry + 318), val, "b", 30, CREAM, anchor="mm")
        if i:
            d = ImageDraw.Draw(c.im)
            d.line([(cx - 75, ry + 205), (cx - 75, ry + 330)], fill=(201, 161, 90, 90), width=1)
    pips = kit.sprite("ui_progress_pip")
    # tint pips (2 done, 1 pending) like Image.color would
    for k in range(3):
        col = C01(GOLD_TXT) if k < 2 else (0.62, 0.70, 0.68)
        t = tint(pips.resize((16, 16), Image.LANCZOS), col, 1.0 if k < 2 else 0.45)
        c.put(t, rx + rw / 2 - 26 + k * 26 - 8, ry + 362 - 8)
    c.simple("ui_divider", rx + rw / 2, ry + 394, (rw - 70, 26))
    bw, bh = (rw - 90) / 2, 70
    c.sliced("ui_button_primary", rx + 35, ry + rh - 40 - bh, bw, bh)
    c.text((rx + 35 + bw / 2 - 14, ry + rh - 40 - bh / 2), "Khám phá tiếp", "sb", 22, DARK_TXT, anchor="mm")
    c.icon("next", rx + 35 + bw - 30, ry + rh - 40 - bh / 2, 24, DARK_TXT)
    c.sliced("ui_button_secondary", rx + 55 + bw, ry + rh - 40 - bh, bw, bh)
    c.text((rx + 55 + bw * 1.5, ry + rh - 40 - bh / 2), "Về menu", "m", 22, CREAM, anchor="mm")

    # ---- settings with sliders (middle top)
    sx, sy, sw, sh = 630, 40, 470, 360
    c.sliced("ui_panel", sx, sy, sw, sh)
    c.icon("settings", sx + 48, sy + 50, 34, CREAM)
    c.text((sx + 78, sy + 50), "Cài đặt", "sb", 28, CREAM)
    c.simple("ui_divider", sx + sw / 2, sy + 92, (sw - 60, 24))
    rows = [("music", "Âm lượng nhạc", 0.70, "70"), ("sound", "Âm lượng hiệu ứng", 0.80, "80"),
            ("sensitivity", "Độ nhạy camera", 0.60, "60")]
    for i, (ic, lab, v, txt) in enumerate(rows):
        yy = sy + 130 + i * 76
        c.text((sx + 36, yy), lab, "r", 20, CREAM)
        c.icon(ic, sx + 52, yy + 36, 30, CREAM)
        tx0, tw0, th0 = sx + 86, sw - 170, 18
        c.sliced("ui_slider_track", tx0, yy + 36 - th0 / 2, tw0, th0)
        c.sliced("ui_slider_fill", tx0, yy + 36 - th0 / 2, tw0 * v, th0)
        c.simple("ui_slider_handle", tx0 + tw0 * v, yy + 36, 44)
        c.text((sx + sw - 40, yy + 36), txt, "r", 20, CREAM, anchor="rm")

    # ---- toasts (middle)
    tw_, th_ = 330, 66
    c.sliced("ui_toast", 630 + (470 - tw_) / 2, 430, tw_, th_)
    c.simple("ui_check_badge", 630 + (470 - tw_) / 2 + 44, 430 + th_ / 2, 40)
    c.text((630 + (470 - tw_) / 2 + 76, 430 + th_ / 2), "Cổng đã mở!", "sb", 26, CREAM)
    hx, hy, hw, hh = 630, 520, 470, 84
    c.sliced("ui_panel_plain", hx, hy, hw, hh)
    c.icon("hint", hx + 40, hy + hh / 2, 32, GOLD_TXT)
    c.text((hx + 66, hy + hh / 2), "Hướng gương đầu đến gương thứ hai.", "r", 16, CREAM)
    c.sliced("ui_button_ghost", hx + hw - 104, hy + 18, 86, hh - 36)
    c.text((hx + hw - 61, hy + hh / 2), "Gợi ý", "m", 18, GOLD_TXT, anchor="mm")
    # objective strip + check
    c.sliced("ui_toast", 630 + (470 - 250) / 2, 630, 250, 56)
    c.simple("ui_check_badge", 630 + (470 - 250) / 2 + 36, 658, 32)
    c.text((630 + (470 - 250) / 2 + 62, 658), "Đã lưu manh mối", "m", 19, CREAM)

    # ---- journal with paper page (right)
    jx, jy, jw, jh = 1120, 40, 450, 420
    c.sliced("ui_panel", jx, jy, jw, jh)
    tabs = [("journal", "Nhật ký"), ("target", "Mục tiêu"), ("leaf", "Hiện vật"), ("scroll", "Ghi chú")]
    for i, (ic, lab) in enumerate(tabs):
        yy = jy + 28 + i * 62
        if i == 1:
            c.sliced("ui_tab_active", jx + 18, yy, 140, 52)
        c.icon(ic, jx + 44, yy + 26, 26, GOLD_TXT if i == 1 else CREAM)
        c.text((jx + 64, yy + 26), lab, "m", 17, CREAM)
    c.sliced("ui_paper", jx + 170, jy + 20, jw - 190, jh - 40)
    c.text((jx + 190, jy + 62), "Mục tiêu:", "lb", 22, (59, 42, 26))
    c.text((jx + 190, jy + 92), "Mở cổng ngoài", "lb", 22, (59, 42, 26))
    for k, ic in enumerate(["leaf", "water", "sun"]):
        cx = jx + 205 + k * 62
        c.ring(cx + 8, jy + 150, 21, 2.0, (59, 42, 26))
        c.icon(ic, cx + 8, jy + 150, 30, (59, 42, 26))
        if k < 2:
            c.icon("arrow_right", cx + 39, jy + 150, 16, (59, 42, 26))
    for k, ln in enumerate(["Kiểm tra cổng đá gần trại.", "Tìm hiện vật có thể", "giúp mở cổng."]):
        c.text((jx + 190, jy + 214 + k * 30), ln, "r", 16, DARK_TXT)

    # ---- AR scan frame (right bottom)
    ax, ay, aw, ah = 1170, 490, 360, 330
    c.sliced("ui_scan_frame", ax, ay, aw, ah)
    c.sliced("ui_toast", ax + 40, ay + ah - 30, aw - 80, 54)
    c.text((ax + aw / 2, ay + ah - 3), "Hướng camera vào thẻ", "r", 19, CREAM, anchor="mm")
    c.simple("ui_button_round", 1100, 860 - 40, 64)
    c.icon("back", 1100, 860 - 40, 30, CREAM)
    c.save(path)


# ----------------------------------------------------------------------------- contact sheets
def contact_sprites(kit, entries, path):
    bgs = [(214, 190, 150), (32, 34, 36), (122, 170, 208)]
    rows = []
    font = kit.font("m", 16)
    small = kit.font("r", 13)
    for e in entries:
        spr = Image.open(os.path.join(kit.root, e["file"])).convert("RGBA")
        name = os.path.basename(e["file"])
        sc = 1.0 if max(spr.size) > 200 else 1.5
        disp = spr.resize((int(spr.width * sc), int(spr.height * sc)), Image.LANCZOS)
        if spr.width > 300:
            disp = spr.resize((int(spr.width * 0.6), int(spr.height * 0.6)), Image.LANCZOS)
        stretch = None
        if e["border"]:
            w, h = spr.size
            tw, th = int(w * 2.6), int(h * (1.0 if e["border"][1] + e["border"][3] >= h else 1.5))
            if w > 300:
                tw, th = int(w * 0.9), int(h * 0.6)
            stretch = nine_slice(spr, e["border"], (tw, th), 1.0)
        cell_h = max(disp.height, stretch.height if stretch else 0) + 54
        cell_w = 330 + (stretch.width if stretch else 0) + 40
        rows.append((name, e, disp, stretch, cell_w, cell_h))
    colw = max(r[4] for r in rows)
    H = sum(r[5] for r in rows)
    sheet = Image.new("RGBA", (colw * 3, H), (0, 0, 0, 255))
    y = 0
    for name, e, disp, stretch, cw, ch in rows:
        for k, bg in enumerate(bgs):
            tile = Image.new("RGBA", (colw, ch), bg + (255,))
            tile.alpha_composite(disp, (16, 36))
            if stretch:
                tile.alpha_composite(stretch, (330 + 10, 36))
            d = ImageDraw.Draw(tile)
            fg = (20, 20, 20, 255) if k != 1 else (230, 230, 230, 255)
            d.text((16, 8), name, font=font, fill=fg)
            info = "%dx%d  border(l,b,r,t)=%s" % (e["size"][0], e["size"][1], e["border"])
            d.text((330 + 10, 12), info + ("  (9-slice stretch test)" if stretch else ""), font=small, fill=fg)
            sheet.alpha_composite(tile, (k * colw, y))
        y += ch
    sheet.convert("RGB").save(path, quality=92)


def contact_icons(kit, entries, path):
    names = [os.path.basename(e["file"])[:-4] for e in entries]
    cols, cw, ch = 11, 168, 236
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cw, rows * ch), (11, 36, 41, 255))
    font = kit.font("r", 15)
    d = ImageDraw.Draw(sheet)
    for i, n in enumerate(names):
        x, y = (i % cols) * cw, (i // cols) * ch
        sheet.alpha_composite(kit.icon(n, 128, CREAM), (x + 20, y + 8))
        sheet.alpha_composite(kit.icon(n, 32, CREAM), (x + 18, y + 156))
        sheet.alpha_composite(kit.icon(n, 24, GOLD_TXT), (x + 62, y + 160))
        pad = Image.new("RGBA", (40, 40), (235, 221, 190, 255))
        pad.alpha_composite(kit.icon(n, 32, DARK_TXT), (4, 4))
        sheet.alpha_composite(pad, (x + 100, y + 152))
        d.text((x + 18, y + 204), n, font=font, fill=MUTED + (255,))
    sheet.convert("RGB").save(path, quality=92)


def build(out_root, entries):
    kit = Kit(out_root, entries)
    chk = os.path.join(out_root, "check")
    os.makedirs(chk, exist_ok=True)
    sprites = [e for e in entries if e["file"].startswith("sprites/")]
    icons = [e for e in entries if e["file"].startswith("icons/")]
    contact_sprites(kit, sprites, os.path.join(chk, "contact_sprites.png"))
    contact_icons(kit, icons, os.path.join(chk, "contact_icons.png"))
    mockup_hud(kit, os.path.join(chk, "mockup_hud.png"))
    mockup_inventory(kit, os.path.join(chk, "mockup_inventory.png"))
    mockup_dialogs(kit, os.path.join(chk, "mockup_dialogs.png"))
