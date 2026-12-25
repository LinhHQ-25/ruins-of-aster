"""Preview / verification helpers: 2x2 tiling sheets, lit normal maps, seam metrics."""
from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402

CHECK_DIR = os.path.join(T.OUT_DIR, "check")
LIGHT = np.array([-0.45, 0.55, 0.70], np.float32)
LIGHT /= np.linalg.norm(LIGHT)


def _font(size=14):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def lit(albedo, normal_rgb, amb=0.42, key=0.75):
    n = T.decode_normal(normal_rgb[..., :3])
    ndl = np.clip((n * LIGHT).sum(-1), 0, 1)
    return np.clip(albedo[..., :3] * (amb + key * ndl)[..., None], 0, 1)


def normal_shade(normal_rgb):
    n = T.decode_normal(normal_rgb[..., :3])
    ndl = np.clip((n * LIGHT).sum(-1), 0, 1)
    g = 0.25 + 0.75 * ndl
    return np.stack([g, g, g], -1)


def tile2(img):
    return np.concatenate([np.concatenate([img, img], 1)] * 2, 0)


def resize(img, w, h=None):
    h = h or w
    pil = Image.fromarray(T.to8(img))
    return np.asarray(pil.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255.0


def seam_ratio(img):
    """Mean abs diff across the wrap seam / mean abs diff between interior neighbours."""
    a = img[..., :3] if img.ndim == 3 else img
    if a.ndim == 2:
        a = a[..., None]
    # per-column / per-row mean neighbour differences; compare the wrap seam with the
    # 95th percentile of interior lines (<= ~1 means the seam is not an outlier)
    cx = np.abs(np.diff(a, axis=1)).mean(axis=(0, 2))
    cy = np.abs(np.diff(a, axis=0)).mean(axis=(1, 2))
    seam_x = np.abs(a[:, 0] - a[:, -1]).mean()
    seam_y = np.abs(a[0] - a[-1]).mean()
    return seam_x / (np.percentile(cx, 95) + 1e-9), seam_y / (np.percentile(cy, 95) + 1e-9)


def checker_bg(h, w, s=16):
    yy, xx = np.mgrid[0:h, 0:w]
    c = ((yy // s + xx // s) % 2).astype(np.float32)
    g = 0.55 + 0.2 * c
    return np.stack([g, g, g], -1)


def over_bg(rgba):
    if rgba.shape[-1] < 4:
        return rgba[..., :3]
    a = rgba[..., 3:4]
    return rgba[..., :3] * a + checker_bg(*rgba.shape[:2]) * (1 - a)


def sheet(rows, out_name, panel=384, title=None):
    """rows: list of (label, [panel images float HxWx3]). Writes check/<out_name>."""
    os.makedirs(CHECK_DIR, exist_ok=True)
    ncol = max(len(p) for _, p in rows)
    lab_h = 20
    W = ncol * panel + (ncol + 1) * 6
    H = len(rows) * (panel + lab_h + 6) + 6 + (26 if title else 0)
    canvas = Image.new("RGB", (W, H), (28, 34, 38))
    d = ImageDraw.Draw(canvas)
    f = _font(14)
    y = 6
    if title:
        d.text((8, 4), title, fill=(240, 230, 200), font=_font(18))
        y += 26
    for label, panels in rows:
        d.text((8, y), label, fill=(230, 220, 190), font=f)
        y += lab_h
        x = 6
        for p in panels:
            pp = p
            if pp.shape[0] != panel or pp.shape[1] != panel:
                ph = int(round(panel * pp.shape[0] / pp.shape[1]))
                pp = resize(pp, panel, min(ph, panel))
            canvas.paste(Image.fromarray(T.to8(pp[..., :3])), (x, y))
            x += panel + 6
        y += panel + 6
    path = os.path.join(CHECK_DIR, out_name)
    canvas.save(path)
    return path


def tiling_rows(names, panel=384, report=True):
    """Build sheet rows for tiling textures: [A 2x2, N-shade 2x2, A lit 2x2]."""
    rows = []
    for nm in names:
        a = T.load(f"T_{nm}_A.png") if os.path.exists(T.out_path(f"T_{nm}_A.png")) else None
        n = T.load(f"T_{nm}_N.png") if os.path.exists(T.out_path(f"T_{nm}_N.png")) else None
        panels = []
        info = []
        if a is not None:
            panels.append(resize(tile2(over_bg(a) if a.shape[-1] == 4 and nm.startswith(("Foam",)) else a[..., :3]), panel))
            sx, sy = seam_ratio(a)
            info.append(f"A seam {sx:.2f}/{sy:.2f}")
            if a.shape[-1] == 4:
                al = a[..., 3]
                panels.append(resize(tile2(np.stack([al] * 3, -1)), panel))
        if n is not None:
            panels.append(resize(tile2(normal_shade(n)), panel))
            sx, sy = seam_ratio(n)
            info.append(f"N seam {sx:.2f}/{sy:.2f}")
            if a is not None:
                panels.append(resize(tile2(lit(a, n)), panel))
        label = f"{nm}  " + "  ".join(info)
        if report:
            print(label)
        rows.append((label, panels))
    return rows


if __name__ == "__main__":
    names = sys.argv[2:]
    print(sheet(tiling_rows(names), sys.argv[1]))
