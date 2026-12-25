"""Mai's journal map (UI/Map/MapSurface.png, UI/Map/MapCistern.png): ink and watercolour on old paper, painted over the
top-down Blender passes of render_map.py (build/map/*_relief.png, *_cat.png).

The surface sheet covers Blender x -90..50, y -50..48 and the cistern sheet x -20..15, y -12..23 (Core/Guide.cs map grid),
north up. Washes follow the object categories (stone, ground, vegetation, water, wood), the relief pass gives the hand
shading, a Sobel of the relief gives the ink line, then paper mottling, stains, two fold creases, labels, a compass and a
scale bar. Output: ui_out/map/.
"""
from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402

W = '/home/claude/work'
SRC = W + '/build/map'
OUT = W + '/ui_out/map'
FONT = W + '/ui_out/fonts/Lora-SemiBold.ttf'
FONT_B = W + '/ui_out/fonts/BeVietnamPro-Medium.ttf'

INK = np.array([0.23, 0.16, 0.09], np.float32)
PAL = {'stone': (1, 0, 0), 'ground': (0, 1, 0), 'veg': (0, 0, 1), 'water': (1, 1, 0), 'wood': (1, 0, 1), 'void': (0, 0, 0)}
WASH = {'stone': T.hexc('B7A486'), 'ground': T.hexc('D8C596'), 'veg': T.hexc('8F9C6B'), 'water': T.hexc('8AA6A8'), 'wood': T.hexc('A57E57'),
        'void': T.hexc('6B5E4B')}


def load(name):
    return np.asarray(Image.open(os.path.join(SRC, name)).convert('RGB')).astype(np.float32) / 255.0


def classify(cat):
    keys = list(PAL.keys())
    cols = np.array([PAL[k] for k in keys], np.float32)
    d = ((cat[:, :, None, :] - cols[None, None, :, :]) ** 2).sum(-1)
    idx = d.argmin(-1)
    return {k: (idx == i).astype(np.float32) for i, k in enumerate(keys)}


def blur(x, s):
    return T.blur(x, s, wrap=False)


def sobel(x):
    gx = np.zeros_like(x)
    gy = np.zeros_like(x)
    gx[:, 1:-1] = x[:, 2:] - x[:, :-2]
    gy[1:-1, :] = x[2:, :] - x[:-2, :]
    return np.sqrt(gx * gx + gy * gy)


def paper(h, w, seed):
    u, v = T.grid(h, w)
    px = max(2, int(round(6 * w / max(w, h)))), max(2, int(round(6 * h / max(w, h))))
    mott = T.fbm(u, v, px[0], px[1], octaves=5, seed=seed)
    fine = T.fbm(u, v, px[0] * 16, px[1] * 16, octaves=2, seed=seed + 1)
    base = T.hexc('E9D9B4')
    col = base[None, None, :] * (1.0 + 0.055 * mott[..., None] + 0.025 * fine[..., None])
    # foxing: small brown spots
    f1, _, _ = T.worley(u, v, px[0] * 7, px[1] * 7, seed=seed + 2)
    spots = np.clip(1.0 - f1 * 9.0, 0, 1) * np.clip(T.fbm(u, v, px[0] * 2, px[1] * 2, octaves=2, seed=seed + 3) * 3.0, 0, 1)
    col = col * (1.0 - 0.22 * spots[..., None] * np.array([0.6, 0.9, 1.2], np.float32))
    # burnt, darker edges
    ex = np.minimum(u, 1 - u) * w / max(w, h)
    ey = np.minimum(v, 1 - v) * h / max(w, h)
    edge = np.clip(1.0 - np.minimum(ex, ey) / 0.07, 0, 1) ** 2
    col = col * (1.0 - 0.32 * edge[..., None] * np.array([0.8, 1.0, 1.25], np.float32))
    # a ring stain from a mug
    rng = np.random.default_rng(seed)
    cx, cy, r = rng.uniform(0.62, 0.85), rng.uniform(0.12, 0.3), rng.uniform(0.05, 0.08)
    d = np.sqrt(((u - cx) * w / max(w, h)) ** 2 + ((v - cy) * h / max(w, h)) ** 2)
    ring = np.exp(-((d - r) / 0.004) ** 2) * 0.5 + np.clip(1 - d / r, 0, 1) * 0.06
    col = col * (1.0 - ring[..., None] * np.array([0.25, 0.4, 0.6], np.float32))
    return np.clip(col, 0, 1), (u, v)


def creases(col, h, w):
    out = col.copy()
    for axis, pos in ((1, 0.5), (0, 0.5)):
        n = w if axis == 1 else h
        x = np.arange(n, dtype=np.float32)
        c = pos * n
        light = np.exp(-((x - c - 1.5) / 1.2) ** 2) * 0.10
        dark = np.exp(-((x - c + 1.5) / 2.0) ** 2) * 0.12
        prof = (1.0 + light - dark)
        if axis == 1:
            out *= prof[None, :, None]
        else:
            out *= prof[:, None, None]
    return np.clip(out, 0, 1)


def paint(kind, x0, x1, y0, y1, ppm, labels, seed):
    rel = load(kind + '_relief.png').mean(-1)
    cat = load(kind + '_cat.png')
    h, w = rel.shape
    masks = classify(cat)
    col, (u, v) = paper(h, w, seed)
    # ---- watercolour washes: soft-edged masks with pigment pooling at the rims
    wash = np.zeros_like(col)
    total = np.zeros((h, w), np.float32)
    for k, m in masks.items():
        if k == 'void' and kind == 'surface':
            continue
        mb = blur(m, 1.6)
        rim = np.clip(mb - blur(m, 6.0), 0, 1) * 1.6
        gran = 1.0 + 0.08 * T.fbm(u, v, 40, 40 * h // w if w >= h else 40, octaves=2, seed=seed + 11 + len(k))
        c = WASH[k][None, None, :] * gran[..., None] * (1.0 - 0.18 * rim[..., None])
        wash += c * mb[..., None]
        total += mb
    total = np.clip(total, 0, 1)
    strength = 0.62
    col = col * (1.0 - strength * total[..., None]) + col * wash * strength * 1.25
    # ---- hand shading from the relief pass
    rn = rel / max(1e-3, float(np.percentile(rel[total > 0.5], 70) if (total > 0.5).any() else rel.mean()))
    shade = np.clip(0.55 + 0.45 * rn, 0.45, 1.12)
    col = col * (1.0 + (shade[..., None] - 1.0) * 0.75 * total[..., None])
    # ---- ink: edges of the relief, weaker in the tree canopy (it reads as stipple there), strong on water and stone outlines
    e = sobel(blur(rel, 0.7))
    e = np.clip((e - 0.09) * 3.2, 0, 1)
    e *= 1.0 - 0.6 * masks['veg'] - 0.45 * masks['stone']
    bound = np.clip(sobel(blur(masks['water'], 0.8)) * 3.0 + sobel(blur(masks['stone'], 0.8)) * 0.8, 0, 1)
    ink = np.clip(e * 0.7 + bound * 0.8, 0, 1)
    # water: fine horizontal hatching
    yy = np.arange(h, dtype=np.float32)[:, None]
    xx = np.arange(w, dtype=np.float32)[None, :]
    hatch = (np.sin((yy + xx * 0.08) * 2.0 * np.pi / 7.0) > 0.86).astype(np.float32) * blur(masks['water'], 1.2) * 0.45
    if kind == 'cistern':
        void = masks['void']
        cross = ((np.sin((yy + xx) * 2.0 * np.pi / 9.0) > 0.8) | (np.sin((yy - xx) * 2.0 * np.pi / 9.0) > 0.8)).astype(np.float32)
        hatch += cross * blur(void, 1.0) * 0.35
    ink = np.clip(ink + hatch, 0, 1)
    col = col * (1.0 - ink[..., None]) + INK[None, None, :] * ink[..., None]
    col = creases(col, h, w)
    # slight sepia unification
    lum = T.luminance(col)
    sep = np.stack([lum * 1.06, lum * 0.97, lum * 0.82], -1)
    col = np.clip(col * 0.8 + sep * 0.2, 0, 1)

    img = Image.fromarray((col * 255 + 0.5).astype(np.uint8), 'RGB')
    d = ImageDraw.Draw(img)
    big = ImageFont.truetype(FONT, 26 if kind == 'surface' else 30)
    small = ImageFont.truetype(FONT, 20 if kind == 'surface' else 24)
    ink8 = tuple(int(c * 255) for c in INK)
    halo = (233, 219, 186)
    for (text, x, y, size) in labels:
        f = big if size else small
        px, py = (x - x0) * ppm, (y1 - y) * ppm
        tw = d.textlength(text, font=f)
        tx, ty = px - tw / 2, py - f.size / 2
        for ox in (-2, -1, 0, 1, 2):
            for oy in (-2, -1, 0, 1, 2):
                if ox or oy:
                    d.text((tx + ox, ty + oy), text, font=f, fill=halo)
        d.text((tx, ty), text, font=f, fill=ink8)
    # compass rose (top right) and scale bar (bottom left)
    cx, cy, R = w - 70, 78, 40
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=ink8, width=2)
    d.polygon([(cx, cy - R - 8), (cx - 9, cy), (cx, cy - 6), (cx + 9, cy)], fill=ink8)
    d.polygon([(cx, cy + R + 6), (cx - 7, cy), (cx, cy + 5), (cx + 7, cy)], outline=ink8)
    d.line([(cx - R - 6, cy), (cx + R + 6, cy)], fill=ink8, width=1)
    fb = ImageFont.truetype(FONT, 22)
    d.text((cx - 7, cy - R - 36), 'B', font=fb, fill=ink8)
    metres = 10 if kind == 'surface' else 5
    bx, by, L = 40, h - 46, metres * ppm
    d.line([(bx, by), (bx + L, by)], fill=ink8, width=3)
    for t in (0, 0.5, 1):
        d.line([(bx + L * t, by - 7), (bx + L * t, by + 7)], fill=ink8, width=2)
    fs = ImageFont.truetype(FONT_B, 18)
    d.text((bx + L + 10, by - 12), str(metres) + ' m', font=fs, fill=ink8)
    # a soft blur of half a pixel so the ink sits in the paper
    img = img.filter(ImageFilter.GaussianBlur(0.45))
    os.makedirs(OUT, exist_ok=True)
    name = 'MapSurface.png' if kind == 'surface' else 'MapCistern.png'
    img.save(os.path.join(OUT, name), optimize=True)
    return os.path.join(OUT, name)


SURFACE_LABELS = [
    ('Trại khảo sát', 0.0, -31.0, 1), ('Cổng nam', 0.0, -21.5, 0), ('Hồ thiêng', 0.5, -11.0, 1), ('Đền ánh sáng', -15.0, 3.5, 1),
    ('Vườn tây', -14.0, 13.0, 0), ('Điện thờ', 0.0, 22.5, 1), ('Xưởng cơ khí', 13.2, 14.6, 0), ('Thềm thủy công', 25.5, 3.0, 1),
    ('Đài thiên văn', 30.9, 35.5, 0), ('Thác', 33.5, 21.5, 0), ('Rừng cổ thụ', -42.0, 12.0, 1), ('Miếu trên cây', -55.9, 34.5, 0),
]
CISTERN_LABELS = [
    ('Buồng dưới hồ', 0.0, 3.8, 1), ('Buồng tây', -11.0, 3.0, 1), ('Buồng tây bắc', -11.0, 16.0, 1), ('Trại cuối', -2.4, 16.0, 1),
    ('Phòng bia', 3.9, 16.0, 1), ('Buồng sập', 10.5, 17.6, 0), ('Đường đá nhớ sáng', -11.2, -9.6, 0),
]


def main():
    print(paint('surface', -90.0, 50.0, -50.0, 48.0, 10.0, SURFACE_LABELS, 9101))
    print(paint('cistern', -20.0, 15.0, -12.0, 23.0, 24.0, CISTERN_LABELS, 9102))


if __name__ == '__main__':
    main()
