"""Ruins of Aster — trains GlyphNet, the small CNN that reads a symbol drawn on a gate ring (chapter I, I-3).

    python3 train_glyphnet.py [--out ../../Assets/Resources/AI] [--per-class 7000] [--epochs 14]

Pipeline (numpy only, no deep-learning framework needed):
  1. synthetic drawings (glyphstrokes.py) → 28×28 images (glyphraster.py, the same steps as the game);
  2. CNN: conv3×3(8)·ReLU·maxpool2 → conv3×3(16)·ReLU·maxpool2 → dense 784→64·ReLU → dense 64→5 · softmax;
     trained with Adam, label smoothing and dropout;
  3. exports GlyphNet.onnx (run in Unity by Sentis) and GlyphNetWeights.bytes (the same weights, read by the game's C# fallback
     when the Sentis package is missing), checks ONNX Runtime against numpy, writes test vectors for the C# test, and a
     report (accuracy, confusion matrix, sample sheet) in ai_src/report.
"""
import argparse
import json
import os
import struct
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from glyphraster import rasterize, RADIUS  # noqa: E402
from glyphstrokes import GEN, CLASSES      # noqa: E402

K = len(CLASSES)


# ============================================================================================ data
def _make(args):
    cls, seed, n, hard = args
    rng = np.random.default_rng(seed)
    X = np.empty((n, 28, 28), np.float32)
    S = []
    for i in range(n):
        st = GEN[cls](rng)
        if hard:                                  # sloppier than anything in training: stronger tremor, rougher ends
            st = [s + rng.normal(0, 0.012, s.shape) for s in st]
        X[i] = rasterize(st, radius=rng.uniform(0.9, 1.6) if not hard else rng.uniform(0.8, 1.8))
        if i < 3:
            S.append([s.tolist() for s in st])
    return cls, X, S


def dataset(per_class, seed, hard=False, procs=2):
    jobs = []
    chunk = 500
    for c in range(K):
        for k in range(0, per_class, chunk):
            jobs.append((c, seed * 100003 + c * 1009 + k, min(chunk, per_class - k), hard))
    with Pool(procs) as p:
        res = p.map(_make, jobs)
    X = np.concatenate([r[1] for r in res])
    y = np.concatenate([np.full(len(r[1]), r[0], np.int64) for r in res])
    strokes = {}
    for r in res:
        strokes.setdefault(r[0], []).extend(r[2])
    return X[:, None], y, strokes


# ============================================================================================ model
def he(rng, shape, fan_in):
    return (rng.normal(0, np.sqrt(2.0 / fan_in), shape)).astype(np.float32)


def init(rng):
    return {
        "W1": he(rng, (8, 1, 3, 3), 9), "b1": np.zeros(8, np.float32),
        "W2": he(rng, (16, 8, 3, 3), 72), "b2": np.zeros(16, np.float32),
        "W3": he(rng, (64, 784), 784), "b3": np.zeros(64, np.float32),
        "W4": he(rng, (K, 64), 64) * 0.5, "b4": np.zeros(K, np.float32),
    }


def conv_fwd(x, W, b):
    N, C, H, Wd = x.shape
    F = W.shape[0]
    xp = np.pad(x, ((0, 0), (0, 0), (1, 1), (1, 1)))
    cols = np.stack([xp[:, :, i:i + H, j:j + Wd] for i in range(3) for j in range(3)], axis=2)   # N,C,9,H,W
    cols = cols.transpose(0, 3, 4, 1, 2).reshape(N * H * Wd, C * 9)                              # (c, i, j) order
    out = cols @ W.reshape(F, C * 9).T + b
    return out.reshape(N, H, Wd, F).transpose(0, 3, 1, 2), cols


def conv_bwd(dout, cols, x_shape, W):
    N, C, H, Wd = x_shape
    F = W.shape[0]
    d = dout.transpose(0, 2, 3, 1).reshape(N * H * Wd, F)
    dW = (d.T @ cols).reshape(W.shape)
    db = d.sum(0)
    dcols = (d @ W.reshape(F, C * 9)).reshape(N, H, Wd, C, 9).transpose(0, 3, 4, 1, 2)            # N,C,9,H,W
    dxp = np.zeros((N, C, H + 2, Wd + 2), np.float32)
    k = 0
    for i in range(3):
        for j in range(3):
            dxp[:, :, i:i + H, j:j + Wd] += dcols[:, :, k]
            k += 1
    return dxp[:, :, 1:-1, 1:-1], dW, db


def pool_fwd(x):
    N, C, H, W = x.shape
    r = x.reshape(N, C, H // 2, 2, W // 2, 2)
    m = r.max(axis=(3, 5))
    return m, r


def pool_bwd(dm, r, m):
    mask = (r == m[:, :, :, None, :, None])
    return (mask * dm[:, :, :, None, :, None]).reshape(r.shape[0], r.shape[1], r.shape[2] * 2, r.shape[4] * 2)


def forward(P, x, train=False, rng=None, drop=0.0):
    c = {}
    z1, c["cols1"] = conv_fwd(x, P["W1"], P["b1"])
    a1 = np.maximum(z1, 0)
    p1, c["r1"] = pool_fwd(a1)
    z2, c["cols2"] = conv_fwd(p1, P["W2"], P["b2"])
    a2 = np.maximum(z2, 0)
    p2, c["r2"] = pool_fwd(a2)
    f = p2.reshape(len(x), -1)                               # (C, H, W) order = ONNX Flatten
    z3 = f @ P["W3"].T + P["b3"]
    a3 = np.maximum(z3, 0)
    if train and drop > 0:
        mask = (rng.random(a3.shape) >= drop).astype(np.float32) / (1 - drop)
        a3 = a3 * mask
        c["mask"] = mask
    z4 = a3 @ P["W4"].T + P["b4"]
    c.update(dict(x=x, z1=z1, p1=p1, z2=z2, p2=p2, f=f, z3=z3, a3=a3))
    return z4, c


def softmax(z):
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def backward(P, c, dz4):
    G = {}
    G["W4"] = dz4.T @ c["a3"]; G["b4"] = dz4.sum(0)
    da3 = dz4 @ P["W4"]
    if "mask" in c:
        da3 = da3 * c["mask"]
    dz3 = da3 * (c["z3"] > 0)
    G["W3"] = dz3.T @ c["f"]; G["b3"] = dz3.sum(0)
    df = (dz3 @ P["W3"]).reshape(c["p2"].shape)
    a2 = np.maximum(c["z2"], 0)
    m2 = c["p2"]
    da2 = pool_bwd(df, c["r2"], m2)
    dz2 = da2 * (c["z2"] > 0)
    dp1, G["W2"], G["b2"] = conv_bwd(dz2, c["cols2"], c["p1"].shape, P["W2"])
    da1 = pool_bwd(dp1, c["r1"], c["p1"])
    dz1 = da1 * (c["z1"] > 0)
    _, G["W1"], G["b1"] = conv_bwd(dz1, c["cols1"], c["x"].shape, P["W1"])
    return G


def predict(P, X, bs=512):
    out = []
    for k in range(0, len(X), bs):
        z, _ = forward(P, X[k:k + bs])
        out.append(softmax(z))
    return np.concatenate(out)


# ============================================================================================ export
def export_onnx(P, path):
    import onnx
    from onnx import helper, TensorProto, numpy_helper
    init_ = [numpy_helper.from_array(P[k].astype(np.float32), k) for k in ("W1", "b1", "W2", "b2", "W3", "b3", "W4", "b4")]
    nodes = [
        helper.make_node("Conv", ["input", "W1", "b1"], ["c1"], kernel_shape=[3, 3], pads=[1, 1, 1, 1]),
        helper.make_node("Relu", ["c1"], ["r1"]),
        helper.make_node("MaxPool", ["r1"], ["m1"], kernel_shape=[2, 2], strides=[2, 2]),
        helper.make_node("Conv", ["m1", "W2", "b2"], ["c2"], kernel_shape=[3, 3], pads=[1, 1, 1, 1]),
        helper.make_node("Relu", ["c2"], ["r2"]),
        helper.make_node("MaxPool", ["r2"], ["m2"], kernel_shape=[2, 2], strides=[2, 2]),
        helper.make_node("Flatten", ["m2"], ["fl"], axis=1),
        helper.make_node("Gemm", ["fl", "W3", "b3"], ["g3"], transB=1),
        helper.make_node("Relu", ["g3"], ["r3"]),
        helper.make_node("Gemm", ["r3", "W4", "b4"], ["logits"], transB=1),
        helper.make_node("Softmax", ["logits"], ["probs"], axis=1),
    ]
    g = helper.make_graph(nodes, "GlyphNet",
                          [helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, 1, 28, 28])],
                          [helper.make_tensor_value_info("probs", TensorProto.FLOAT, [1, K])], init_)
    m = helper.make_model(g, producer_name="RuinsOfAster train_glyphnet.py", opset_imports=[helper.make_opsetid("", 13)])
    m.ir_version = 8
    m.doc_string = "Gate symbol classifier: 0 La, 1 Nuoc, 2 Nang, 3 Da, 4 Khac. Input 1x1x28x28 in [0,1] (see glyphraster.py)."
    onnx.checker.check_model(m)
    onnx.save(m, path)


def export_bytes(P, path):
    """'GNET' · version 1 · class count · then each tensor: rank, dims, float32 data (little-endian, C order)."""
    with open(path, "wb") as f:
        f.write(b"GNET")
        f.write(struct.pack("<ii", 1, K))
        for k in ("W1", "b1", "W2", "b2", "W3", "b3", "W4", "b4"):
            a = np.ascontiguousarray(P[k], dtype="<f4")
            f.write(struct.pack("<i", a.ndim))
            f.write(struct.pack("<" + "i" * a.ndim, *a.shape))
            f.write(a.tobytes())


# ============================================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "../../Assets/Resources/AI"))
    ap.add_argument("--per-class", type=int, default=7000)
    ap.add_argument("--epochs", type=int, default=14)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rep = os.path.join(HERE, "report")
    os.makedirs(rep, exist_ok=True)

    t0 = time.time()
    Xtr, ytr, _ = dataset(a.per_class, a.seed)
    Xva, yva, _ = dataset(a.per_class // 7, a.seed + 1)
    Xhd, yhd, hard_strokes = dataset(a.per_class // 7, a.seed + 2, hard=True)
    print("data", Xtr.shape, Xva.shape, Xhd.shape, "%.0fs" % (time.time() - t0), flush=True)

    rng = np.random.default_rng(a.seed)
    P = init(rng)
    M = {k: np.zeros_like(v) for k, v in P.items()}
    V = {k: np.zeros_like(v) for k, v in P.items()}
    b1, b2, eps = 0.9, 0.999, 1e-8
    step = 0
    bs = 128
    smooth = 0.05
    hist = []
    for ep in range(a.epochs):
        lr = 2e-3 * (0.5 ** (ep // 5))
        idx = rng.permutation(len(Xtr))
        tl, tc, t1 = 0.0, 0, time.time()
        for k in range(0, len(idx), bs):
            bi = idx[k:k + bs]
            xb = Xtr[bi]
            # small random shifts: the rasterizer centres drawings, but a stroke tail can move the box
            if rng.random() < 0.5:
                xb = np.roll(xb, rng.integers(-1, 2), axis=3)
            yb = ytr[bi]
            z, c = forward(P, xb, train=True, rng=rng, drop=0.25)
            p = softmax(z)
            tgt = np.full_like(p, smooth / K)
            tgt[np.arange(len(yb)), yb] += 1 - smooth
            tl += float(-(tgt * np.log(p + 1e-9)).sum())
            tc += int((p.argmax(1) == yb).sum())
            G = backward(P, c, (p - tgt) / len(yb))
            step += 1
            for n in P:
                g = G[n] + (1e-4 * P[n] if n.startswith("W") else 0)
                M[n] = b1 * M[n] + (1 - b1) * g
                V[n] = b2 * V[n] + (1 - b2) * g * g
                mh = M[n] / (1 - b1 ** step)
                vh = V[n] / (1 - b2 ** step)
                P[n] = (P[n] - lr * mh / (np.sqrt(vh) + eps)).astype(np.float32)
        pv = predict(P, Xva)
        va = float((pv.argmax(1) == yva).mean())
        hist.append(dict(epoch=ep + 1, train_loss=tl / len(idx), train_acc=tc / len(idx), val_acc=va))
        print("epoch %2d  loss %.4f  train %.4f  val %.4f  (%.0fs)" % (ep + 1, tl / len(idx), tc / len(idx), va, time.time() - t1), flush=True)

    pv = predict(P, Xva)
    ph = predict(P, Xhd)
    conf = np.zeros((K, K), int)
    for t, q in zip(yva, pv.argmax(1)):
        conf[t, q] += 1
    confh = np.zeros((K, K), int)
    for t, q in zip(yhd, ph.argmax(1)):
        confh[t, q] += 1
    # what the game does: accept only a confident gate symbol, otherwise ask to draw again
    thr = 0.6
    acc_sym = pv.argmax(1)
    accepted = (pv.max(1) >= thr) & (acc_sym != 4)
    sym = yva != 4
    wrong_accept = float((accepted & (acc_sym != yva)).sum() / len(yva))
    reject_rate = float((sym & ~accepted).sum() / sym.sum())

    export_onnx(P, os.path.join(a.out, "GlyphNet.onnx"))
    export_bytes(P, os.path.join(a.out, "GlyphNetWeights.bytes"))
    np.savez(os.path.join(rep, "glyphnet_weights.npz"), **P)

    # ONNX Runtime must agree with numpy
    import onnxruntime as ort
    sess = ort.InferenceSession(os.path.join(a.out, "GlyphNet.onnx"))
    diff = 0.0
    for i in range(0, 200):
        o = sess.run(None, {"input": Xva[i:i + 1]})[0]
        diff = max(diff, float(np.abs(o - pv[i:i + 1]).max()))
    print("onnxruntime vs numpy max diff", diff)

    # vectors for the C# test: strokes → expected image checksum and probabilities
    vec = []
    for c in range(K):
        for st in hard_strokes[c][:3]:
            im = rasterize([np.array(s) for s in st], radius=RADIUS)
            pr = predict(P, im[None, None])[0]
            vec.append(dict(cls=c, strokes=st, image_sum=float(im.sum()), image=[round(float(v), 6) for v in im.ravel()],
                            probs=[float(v) for v in pr]))
    with open(os.path.join(rep, "glyphnet_vectors.json"), "w") as f:
        json.dump(vec, f)

    report = dict(classes=CLASSES, per_class_train=a.per_class, params=int(sum(v.size for v in P.values())), epochs=hist,
                  val_accuracy=float((pv.argmax(1) == yva).mean()), hard_accuracy=float((ph.argmax(1) == yhd).mean()),
                  confusion_val=conf.tolist(), confusion_hard=confh.tolist(), game_threshold=thr,
                  game_wrong_symbol_rate=wrong_accept, game_redraw_rate=reject_rate, onnx_vs_numpy=diff,
                  seconds=time.time() - t0)
    with open(os.path.join(rep, "glyphnet_report.json"), "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "epochs"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
