"""Bronze and iron tiling textures (512, tile 0.5 m) with mask maps (R metal, G smooth, B height)."""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texlib as T  # noqa: E402


def metal_base(n, seed):
    u, v = T.grid(n)
    wu, wv = T.warp(u, v, 0.04, 3, 3, seed=seed)
    broad = T.fbm(wu, wv, 2, 2, 4, gain=0.5, seed=seed + 1)
    f1, f2, cid = T.worley(wu, wv, 9, 9, seed=seed + 2, jitter=1.0, size=(n, n))
    depth = np.random.default_rng(seed + 9).uniform(0.0, 1.0, 81).astype(np.float32) ** 2
    dents = 1.0 - depth[cid] * (1 - T.smoothstep(0, n / 9 * 0.8, f1))  # soft hammered dimples
    dents = T.blur(dents, 2.5)
    brush = T.brush_field(n, seed + 3, flow_period=2, length=14, noise_blur=1.0,
                          angle_bias=0.2, angle_range=0.6)
    fine = T.fbm(u, v, 64, 64, 2, seed=seed + 4)
    scr = T.random_scratches(n, 200, seed + 5, len_px=(15, 90), width=(0.5, 1.2),
                             main_angle=0.25, spread=0.9, val=(0.3, 1.0))
    scr2 = T.random_scratches(n, 60, seed + 6, len_px=(10, 50), width=(0.5, 1.0), val=(0.3, 0.8))
    scratches = np.maximum(scr, scr2)
    return dict(u=u, v=v, wu=wu, wv=wv, broad=broad, dents=dents, brush=brush, fine=fine,
                scratches=scratches)


def make_bronze(n=512, seed=301):
    f = metal_base(n, seed)
    u, v = f["u"], f["v"]
    h0 = 0.55 + 0.12 * f["broad"] + 0.10 * (f["dents"] - 0.5) + 0.01 * f["fine"]
    h = h0 - 0.06 * f["scratches"]
    cav = T.clamp01(T.cavity(h0, 10) * 10 + 0.5)
    # patina blotches favouring cavities
    pn = T.fbm(f["wu"], f["wv"], 3, 3, 4, gain=0.5, seed=seed + 10)
    pmask = 0.85 * pn + 0.7 * (cav - 0.5) - 0.12 * f["broad"]
    patina = T.smoothstep(0.14, 0.28, pmask)
    speck = T.smoothstep(0.62, 0.8, T.fbm(u, v, 24, 24, 2, seed=seed + 11)) * T.smoothstep(0.08, 0.3, pmask)
    patina = np.maximum(patina, speck * 0.45)
    patina = T.blur(patina, 0.8)
    # clean metal colour: painterly brushed streaks between base and highlight
    t = 0.52 + 0.5 * f["broad"] + 0.18 * f["brush"] + 0.18 * (f["dents"] - 0.5) + 0.03 * f["fine"]
    t = T.soft_posterize(T.clamp01(t), 5, 0.35) * 0.5 + T.clamp01(t) * 0.5
    metal = T.ramp(t, [(0.0, "#7A5528"), (0.25, "#9C7238"), (0.55, "#B88B46"), (0.8, "#CDA055"),
                       (1.0, "#DDB466")])
    metal = T.mix(metal, "#E6C27A", f["scratches"] * 0.4)
    # oxidised darker bronze ring between metal and patina, darker in cavities
    ring = T.smoothstep(-0.02, 0.08, pmask) * (1 - patina)
    metal = T.mix(metal, "#86642F", ring * 0.4)
    metal = T.mix(metal, "#6E4E26", T.clamp01((cav - 0.55) * 3) * 0.35)
    pt = 0.5 + 0.5 * T.fbm(u, v, 12, 12, 3, seed=seed + 12)
    pat_col = T.ramp(pt, [(0.0, "#3D6355"), (0.5, "#4F7A68"), (1.0, "#6A9682")])
    pat_col = T.mix(pat_col, "#86AE98", T.smoothstep(0.6, 0.9, T.fbm(u, v, 30, 30, 2, seed=seed + 13)) * 0.4)
    col = T.mix(metal, pat_col, patina)
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    h = h + 0.035 * patina * (0.6 + 0.4 * pt)
    h = T.norm01(h, 0.2, 99.8)
    nrm = T.height_to_normal(h, 4.0, pre_blur=0.5)
    metallic = T.lerp(0.85, 0.2, patina)
    smooth = T.lerp(0.55, 0.25, patina) + 0.06 * f["brush"] - 0.08 * f["scratches"] * (1 - patina)
    m = np.stack([metallic, T.clamp01(smooth), h], -1)
    T.save("T_Bronze_A.png", col)
    T.save_normal("T_Bronze_N.png", nrm)
    T.save("T_Bronze_M.png", m)


def make_iron(n=512, seed=401):
    f = metal_base(n, seed)
    u, v = f["u"], f["v"]
    h0 = 0.55 + 0.12 * f["broad"] + 0.14 * (f["dents"] - 0.5) + 0.02 * f["fine"]
    # forge scale: small rough pitting
    pit = T.smoothstep(0.35, 0.6, T.fbm(u, v, 40, 40, 2, seed=seed + 7))
    h0 = h0 - 0.03 * pit
    h = h0 - 0.06 * f["scratches"]
    cav = T.clamp01(T.cavity(h0, 10) * 10 + 0.5)
    rn = T.fbm(f["wu"], f["wv"], 4, 4, 5, gain=0.6, seed=seed + 10)
    rmask = 0.8 * rn + 0.8 * (cav - 0.5)
    rust = T.smoothstep(0.22, 0.42, rmask)
    rust = np.maximum(rust, 0.6 * T.smoothstep(0.5, 0.7, T.fbm(u, v, 20, 20, 2, seed=seed + 11)) *
                      T.smoothstep(0.1, 0.3, rmask))
    rust = T.blur(rust, 0.8)
    t = 0.5 + 0.35 * f["broad"] + 0.18 * f["brush"] + 0.12 * (f["dents"] - 0.5) + 0.05 * f["fine"]
    iron = T.ramp(t, [(0.0, "#26272A"), (0.35, "#333437"), (0.6, "#3E3E40"), (0.85, "#4A4846"),
                      (1.0, "#56534F")])
    # faint blue-grey / brown temper tints
    tint = T.fbm(u, v, 3, 3, 2, seed=seed + 12)
    iron = T.mix(iron, iron * np.array([0.94, 0.98, 1.08], np.float32), T.clamp01(tint)[..., None])
    iron = T.mix(iron, iron * np.array([1.08, 1.0, 0.92], np.float32), T.clamp01(-tint)[..., None])
    iron = T.mix(iron, "#6A6866", f["scratches"] * 0.5)
    iron = T.mix(iron, "#2A2624", pit * 0.3)
    rt = 0.5 + 0.5 * T.fbm(u, v, 14, 14, 3, seed=seed + 13)
    rust_col = T.ramp(rt, [(0.0, "#4E2C1E"), (0.4, "#6E3E26"), (0.75, "#8A5030"), (1.0, "#A0623A")])
    col = T.mix(iron, rust_col, rust)
    col = T.kuwahara(col.astype(np.float32), 2, q=3)
    h = T.norm01(h + 0.02 * rust * rt, 0.2, 99.8)
    nrm = T.height_to_normal(h, 4.0, pre_blur=0.5)
    metallic = T.lerp(0.75, 0.1, rust)
    smooth = T.lerp(0.40, 0.15, rust) + 0.05 * f["brush"] - 0.1 * pit
    m = np.stack([metallic, T.clamp01(smooth), h], -1)
    T.save("T_Iron_A.png", col)
    T.save_normal("T_Iron_N.png", nrm)
    T.save("T_Iron_M.png", m)


def main():
    make_bronze()
    make_iron()


if __name__ == "__main__":
    main()
