"""
check_audio.py - decode every generated OGG, measure it and write
audio_out/manifest.json; render spectrogram PNGs into audio_out/check/.

Usage: python3 check_audio.py [spectrogram file names ...]
"""
import json
import os
import sys

import numpy as np

from audiolib import OUT_DIR, CHECK_DIR, META_PATH, decode, a2db, rms, seam_metrics, SR

SPECTRO_DEFAULT = ["amb_forest_day.ogg", "mus_explore.ogg", "loop_stream.ogg", "gate_open.ogg"]


def spectrogram_png(name, x, sr):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    m = x.mean(axis=1) if x.ndim == 2 else x
    fig, axes = plt.subplots(2, 1, figsize=(12, 6.5), gridspec_kw={"height_ratios": [1, 2.6]})
    t = np.arange(len(m)) / sr
    step = max(1, len(m) // 6000)
    if x.ndim == 2:
        axes[0].plot(t[::step], x[::step, 0], lw=0.4, color="#2a6f97", label="L")
        axes[0].plot(t[::step], x[::step, 1], lw=0.4, color="#c9733a", alpha=0.7, label="R")
        axes[0].legend(loc="upper right", fontsize=7)
    else:
        axes[0].plot(t[::step], m[::step], lw=0.4, color="#2a6f97")
    axes[0].set_ylim(-1, 1)
    axes[0].axhline(10 ** (-1 / 20), color="red", lw=0.5, ls="--")
    axes[0].axhline(-10 ** (-1 / 20), color="red", lw=0.5, ls="--")
    axes[0].set_xlim(0, t[-1])
    axes[0].set_title(f"{name}  peak {a2db(np.max(np.abs(x))):.1f} dBFS  rms {a2db(rms(x)):.1f} dB  "
                      f"dc {np.mean(m):+.1e}", fontsize=9)
    nfft = 2048 if len(m) > sr * 3 else 1024
    axes[1].specgram(m + 1e-9, NFFT=nfft, Fs=sr, noverlap=nfft // 2, cmap="magma", vmin=-150, vmax=-40)
    axes[1].set_ylim(0, 16000)
    axes[1].set_ylabel("Hz")
    axes[1].set_xlabel("s")
    fig.tight_layout()
    out = os.path.join(CHECK_DIR, name.replace(".ogg", ".png"))
    fig.savefig(out, dpi=80)
    plt.close(fig)
    return out


def main(spectro):
    with open(META_PATH) as fh:
        meta = json.load(fh)
    manifest = []
    problems = []
    for name in sorted(meta):
        path = os.path.join(OUT_DIR, name)
        if not os.path.exists(path):
            continue
        sr, x = decode(path)
        info = meta[name]
        ch = 1 if x.ndim == 1 else x.shape[1]
        peak = a2db(np.max(np.abs(x)))
        entry = {
            "file": name,
            "duration": round(len(x) / sr, 3),
            "channels": ch,
            "loop": info["loop"],
            "peak_db": round(peak, 2),
            "rms_db": round(a2db(rms(x)), 2),
            "suggested_volume": info["suggested_volume"],
            "description": info["description"],
            "sample_rate": int(sr),
            "dc_offset": float(f"{float(np.mean(x)):.2e}"),
            "has_nan": bool(np.isnan(x).any()),
        }
        if len(x) != info["samples"]:
            entry["note_length_mismatch"] = int(len(x) - info["samples"])
        if info["loop"]:
            entry["seam"] = seam_metrics(x)
            if not entry["seam"]["ok"]:
                problems.append(f"{name}: seam {entry['seam']}")
        if peak > -1.0:
            problems.append(f"{name}: peak {peak:.2f} dBFS > -1")
        if abs(entry["dc_offset"]) > 1e-3 or entry["has_nan"]:
            problems.append(f"{name}: dc/nan")
        manifest.append(entry)
        if name in spectro:
            spectrogram_png(name, x, sr)
    with open(os.path.join(OUT_DIR, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
    for e in manifest:
        s = e.get("seam")
        seam = (f" seam d={s['rms_diff_db']:.2f}dB step={s['boundary_step']:.4f}/"
                f"{s['max_step_near_seam']:.4f} {'OK' if s['ok'] else 'FAIL'}") if s else ""
        print(f"{e['file']:28s} {e['duration']:7.2f}s ch{e['channels']} pk {e['peak_db']:6.1f} "
              f"rms {e['rms_db']:6.1f} dc {e['dc_offset']:+.1e}{seam}")
    print(f"{len(manifest)} files.", "PROBLEMS:" if problems else "No problems.")
    for p in problems:
        print("  ", p)


if __name__ == "__main__":
    main(set(sys.argv[1:]) or set(SPECTRO_DEFAULT))
