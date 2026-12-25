"""Ruins of Aster — one figure for the project report: what GlyphNet learns from, how training went, and how it errs.
    python3 make_report_figure.py   →   report/glyphnet_report.png
"""
import json
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from glyphraster import rasterize          # noqa: E402
from glyphstrokes import GEN, CLASSES      # noqa: E402

rep = json.load(open(os.path.join(HERE, "report", "glyphnet_report.json"), encoding="utf-8"))
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
fig = plt.figure(figsize=(14, 9.2), dpi=130)
gs = fig.add_gridspec(2, 3, height_ratios=[1.05, 1], hspace=0.38, wspace=0.28)

# 1. samples
ax = fig.add_subplot(gs[0, :2])
rng = np.random.default_rng(3)
rows = []
for c, g in enumerate(GEN):
    rows.append(np.hstack([np.pad(rasterize(g(rng), radius=rng.uniform(0.9, 1.6)), 1, constant_values=0.35) for _ in range(12)]))
ax.imshow(np.vstack(rows), cmap="gray", interpolation="nearest")
ax.set_yticks([15 + 30 * i for i in range(len(CLASSES))])
ax.set_yticklabels(CLASSES)
ax.set_xticks([])
ax.set_title("Dữ liệu huấn luyện: nét vẽ tay tổng hợp → ảnh 28×28 (%d ảnh/lớp)" % rep["per_class_train"])

# 2. architecture / numbers
ax = fig.add_subplot(gs[0, 2])
ax.axis("off")
txt = ("GlyphNet — mạng nơ-ron tích chập\n\n"
       "ảnh 1×28×28\n"
       "→ Conv 3×3, 8 kênh · ReLU · MaxPool 2\n"
       "→ Conv 3×3, 16 kênh · ReLU · MaxPool 2\n"
       "→ Dense 784→64 · ReLU (dropout 0,25)\n"
       "→ Dense 64→5 · Softmax\n\n"
       "%s tham số · %.0f KB\n"
       "Adam, nhãn mềm 0,05, %d epoch\n\n"
       "Độ chính xác (tập kiểm tra): %.2f %%\n"
       "Tập khó (nét run hơn): %.2f %%\n"
       "Trong game (ngưỡng %.0f %%):\n"
       "  nhận sai hình: %.2f %% · phải vẽ lại: %.2f %%\n\n"
       "Chạy trên máy bằng Unity Sentis (ONNX);\n"
       "ONNX Runtime khớp numpy: sai số %.1e") % (
           f"{rep['params']:,}".replace(",", "."), rep["params"] * 4 / 1024, len(rep["epochs"]),
           rep["val_accuracy"] * 100, rep["hard_accuracy"] * 100, rep["game_threshold"] * 100,
           rep["game_wrong_symbol_rate"] * 100, rep["game_redraw_rate"] * 100, rep["onnx_vs_numpy"])
ax.text(0.0, 1.0, txt, va="top", ha="left", family="DejaVu Sans", fontsize=10.5, linespacing=1.35)

# 3. learning curve
ax = fig.add_subplot(gs[1, 0])
ep = [e["epoch"] for e in rep["epochs"]]
ax.plot(ep, [e["train_acc"] * 100 for e in rep["epochs"]], marker="o", label="huấn luyện")
ax.plot(ep, [e["val_acc"] * 100 for e in rep["epochs"]], marker="s", label="kiểm tra")
ax.set_xlabel("epoch")
ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
ax.set_ylabel("độ chính xác (%)")
ax.set_ylim(85, 100.5)
ax.grid(alpha=0.3)
ax.legend(loc="lower right")
ax.set_title("Quá trình huấn luyện")


def conf(ax, m, title):
    m = np.array(m)
    norm = m / m.sum(1, keepdims=True)
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(m)):
        for j in range(len(m)):
            ax.text(j, i, str(m[i, j]), ha="center", va="center", fontsize=9, color="white" if norm[i, j] > 0.5 else "black")
    ax.set_xticks(range(len(CLASSES)))
    ax.set_xticklabels(CLASSES)
    ax.set_yticks(range(len(CLASSES)))
    ax.set_yticklabels(CLASSES)
    ax.set_xlabel("mạng dự đoán")
    ax.set_ylabel("nhãn đúng")
    ax.set_title(title)


conf(fig.add_subplot(gs[1, 1]), rep["confusion_val"], "Ma trận nhầm lẫn · tập kiểm tra")
conf(fig.add_subplot(gs[1, 2]), rep["confusion_hard"], "Ma trận nhầm lẫn · tập khó")
fig.suptitle("Bí mật khu di tích — nhận dạng hình khắc vẽ tay ở Cổng ba vòng đá (chương I)", fontsize=14, y=0.985)
out = os.path.join(HERE, "report", "glyphnet_report.png")
fig.savefig(out, bbox_inches="tight")
print(out)
