// Ruins of Aster — GlyphNet: reads a symbol the player draws on a gate ring (chapter I, I-3) (pure C#).
//
// The network itself is trained offline (SourceArt/ai_src/train_glyphnet.py) on synthetic hand drawings and shipped twice:
// Resources/AI/GlyphNet.onnx, run by Unity Sentis when the package is installed, and Resources/AI/GlyphNetWeights.bytes,
// the same weights for the plain C# forward pass below (used when Sentis is missing, and by the tests).
// GlyphRaster turns strokes into the 28×28 image both expect — step for step the same as ai_src/glyphraster.py.
using System;
using System.Collections.Generic;

namespace Aster.Core
{
    public static class GlyphRaster
    {
        public const int Size = 28;
        const double Box = 20.0, Step = 1.0;
        public const double Radius = 1.2;

        /// <summary>Strokes as flat arrays {x0, y0, x1, y1, …}, y up, any unit → 28×28 values in [0,1], row-major
        /// (row 0 at the top).</summary>
        public static float[] Rasterize(IList<float[]> strokes, double radius = Radius)
        {
            var img = new float[Size * Size];
            if (strokes == null) return img;
            double minX = double.MaxValue, minY = double.MaxValue, maxX = double.MinValue, maxY = double.MinValue;
            int count = 0;
            foreach (var s in strokes)
            {
                if (s == null) continue;
                for (int k = 0; k + 1 < s.Length; k += 2)
                {
                    double x = s[k], y = s[k + 1];
                    if (x < minX) minX = x; if (x > maxX) maxX = x;
                    if (y < minY) minY = y; if (y > maxY) maxY = y;
                    count++;
                }
            }
            if (count == 0) return img;
            double size = Math.Max(maxX - minX, maxY - minY);
            if (size < 1e-9) size = 1.0;
            double cx = (minX + maxX) / 2.0, cy = (minY + maxY) / 2.0;

            var ax = new List<double>(); var ay = new List<double>(); var bx = new List<double>(); var by = new List<double>();
            var px = new List<double>(); var py = new List<double>();
            foreach (var s in strokes)
            {
                if (s == null || s.Length < 2) continue;
                px.Clear(); py.Clear();
                for (int k = 0; k + 1 < s.Length; k += 2)
                {
                    px.Add(Size / 2.0 + (s[k] - cx) / size * Box);
                    py.Add(Size / 2.0 - (s[k + 1] - cy) / size * Box);
                }
                List<double> rx, ry;
                Resample(px, py, out rx, out ry);
                if (rx.Count == 1) { ax.Add(rx[0]); ay.Add(ry[0]); bx.Add(rx[0]); by.Add(ry[0]); }
                else for (int k = 1; k < rx.Count; k++) { ax.Add(rx[k - 1]); ay.Add(ry[k - 1]); bx.Add(rx[k]); by.Add(ry[k]); }
            }
            int m = ax.Count;
            for (int r = 0; r < Size; r++)
                for (int c = 0; c < Size; c++)
                {
                    double x = c + 0.5, y = r + 0.5, best = double.MaxValue;
                    for (int i = 0; i < m; i++)
                    {
                        double abx = bx[i] - ax[i], aby = by[i] - ay[i];
                        double l2 = abx * abx + aby * aby;
                        double t = l2 > 0 ? ((x - ax[i]) * abx + (y - ay[i]) * aby) / l2 : 0.0;
                        if (t < 0) t = 0; else if (t > 1) t = 1;
                        double dx = x - (ax[i] + t * abx), dy = y - (ay[i] + t * aby);
                        double d2 = dx * dx + dy * dy;
                        if (d2 < best) best = d2;
                    }
                    double v = radius + 0.5 - Math.Sqrt(best);
                    img[r * Size + c] = (float)(v < 0 ? 0 : v > 1 ? 1 : v);
                }
            return img;
        }

        /// <summary>A point every Step along the polyline (first point kept, last point appended).</summary>
        static void Resample(List<double> x, List<double> y, out List<double> ox, out List<double> oy)
        {
            ox = new List<double> { x[0] };
            oy = new List<double> { y[0] };
            if (x.Count == 1) return;
            double acc = 0.0;
            for (int k = 1; k < x.Count; k++)
            {
                double ax = x[k - 1], ay = y[k - 1], bx = x[k], by = y[k];
                double seg = Math.Sqrt((bx - ax) * (bx - ax) + (by - ay) * (by - ay));
                if (seg <= 0.0) continue;
                double t0 = 0.0;
                while (acc + (seg - t0) >= Step)
                {
                    t0 += Step - acc;
                    double u = t0 / seg;
                    ox.Add(ax + (bx - ax) * u);
                    oy.Add(ay + (by - ay) * u);
                    acc = 0.0;
                }
                acc += seg - t0;
            }
            double lx = x[x.Count - 1], ly = y[y.Count - 1];
            double ddx = ox[ox.Count - 1] - lx, ddy = oy[oy.Count - 1] - ly;
            if (Math.Sqrt(ddx * ddx + ddy * ddy) > 1e-9) { ox.Add(lx); oy.Add(ly); }
        }
    }

    /// <summary>The CNN: conv3×3(8)·ReLU·maxpool2 → conv3×3(16)·ReLU·maxpool2 → dense 784→64·ReLU → dense 64→5 · softmax.</summary>
    public sealed class GlyphNet
    {
        public const int Classes = 5, Other = 4;
        /// <summary>Same order as Puzzle.SymbolNames for the four gate symbols; 4 = none of them.</summary>
        public static readonly string[] ClassNames = { "Lá", "Nước", "Nắng", "Đá", "Khác" };
        /// <summary>A symbol is accepted only above this probability (otherwise the player is asked to draw again).</summary>
        public const float Accept = 0.6f;

        float[] w1, b1, w2, b2, w3, b3, w4, b4;

        /// <summary>Reads GlyphNetWeights.bytes ('GNET', version 1, class count, then each tensor: rank, dims, float32 LE).</summary>
        public static GlyphNet Load(byte[] data)
        {
            if (data == null || data.Length < 12 || data[0] != 'G' || data[1] != 'N' || data[2] != 'E' || data[3] != 'T')
                throw new FormatException("not a GlyphNet weights file");
            int p = 4;
            int version = I32(data, ref p), classes = I32(data, ref p);
            if (version != 1 || classes != Classes) throw new FormatException("GlyphNet weights: version " + version + ", " + classes + " classes");
            var n = new GlyphNet();
            n.w1 = Tensor(data, ref p, 8 * 1 * 9); n.b1 = Tensor(data, ref p, 8);
            n.w2 = Tensor(data, ref p, 16 * 8 * 9); n.b2 = Tensor(data, ref p, 16);
            n.w3 = Tensor(data, ref p, 64 * 784); n.b3 = Tensor(data, ref p, 64);
            n.w4 = Tensor(data, ref p, Classes * 64); n.b4 = Tensor(data, ref p, Classes);
            return n;
        }

        static int I32(byte[] d, ref int p)
        {
            int v = d[p] | (d[p + 1] << 8) | (d[p + 2] << 16) | (d[p + 3] << 24);
            p += 4;
            return v;
        }

        static float[] Tensor(byte[] d, ref int p, int expect)
        {
            int rank = I32(d, ref p), count = 1;
            for (int i = 0; i < rank; i++) count *= I32(d, ref p);
            if (count != expect) throw new FormatException("GlyphNet weights: tensor of " + count + ", expected " + expect);
            var a = new float[count];
            if (BitConverter.IsLittleEndian) Buffer.BlockCopy(d, p, a, 0, count * 4);
            else for (int i = 0; i < count; i++) { var b = new[] { d[p + 4 * i + 3], d[p + 4 * i + 2], d[p + 4 * i + 1], d[p + 4 * i] }; a[i] = BitConverter.ToSingle(b, 0); }
            p += count * 4;
            return a;
        }

        /// <summary>28×28 image → probabilities of the 5 classes.</summary>
        public float[] Forward(float[] img)
        {
            var a1 = Conv(img, 1, 28, w1, b1, 8);      // 8×28×28
            var p1 = Pool(a1, 8, 28);                   // 8×14×14
            var a2 = Conv(p1, 8, 14, w2, b2, 16);       // 16×14×14
            var p2 = Pool(a2, 16, 14);                  // 16×7×7 = 784, (C, H, W) order
            var h = Dense(p2, w3, b3, 64, true);
            var z = Dense(h, w4, b4, Classes, false);
            return Softmax(z);
        }

        static float[] Conv(float[] x, int cin, int n, float[] w, float[] b, int cout)
        {
            var y = new float[cout * n * n];
            for (int f = 0; f < cout; f++)
                for (int r = 0; r < n; r++)
                    for (int c = 0; c < n; c++)
                    {
                        float s = b[f];
                        for (int ch = 0; ch < cin; ch++)
                            for (int i = 0; i < 3; i++)
                            {
                                int rr = r + i - 1;
                                if (rr < 0 || rr >= n) continue;
                                for (int j = 0; j < 3; j++)
                                {
                                    int cc = c + j - 1;
                                    if (cc < 0 || cc >= n) continue;
                                    s += w[((f * cin + ch) * 3 + i) * 3 + j] * x[(ch * n + rr) * n + cc];
                                }
                            }
                        y[(f * n + r) * n + c] = s > 0 ? s : 0;   // ReLU
                    }
            return y;
        }

        static float[] Pool(float[] x, int ch, int n)
        {
            int h = n / 2;
            var y = new float[ch * h * h];
            for (int k = 0; k < ch; k++)
                for (int r = 0; r < h; r++)
                    for (int c = 0; c < h; c++)
                    {
                        int o = (k * n + 2 * r) * n + 2 * c;
                        y[(k * h + r) * h + c] = Math.Max(Math.Max(x[o], x[o + 1]), Math.Max(x[o + n], x[o + n + 1]));
                    }
            return y;
        }

        static float[] Dense(float[] x, float[] w, float[] b, int outs, bool relu)
        {
            var y = new float[outs];
            int ins = x.Length;
            for (int o = 0; o < outs; o++)
            {
                float s = b[o];
                int row = o * ins;
                for (int i = 0; i < ins; i++) s += w[row + i] * x[i];
                y[o] = relu && s < 0 ? 0 : s;
            }
            return y;
        }

        public static float[] Softmax(float[] z)
        {
            float m = float.MinValue;
            foreach (var v in z) if (v > m) m = v;
            var e = new float[z.Length];
            float sum = 0;
            for (int i = 0; i < z.Length; i++) { e[i] = (float)Math.Exp(z[i] - m); sum += e[i]; }
            for (int i = 0; i < z.Length; i++) e[i] /= sum;
            return e;
        }

        /// <summary>The gate symbol read from the probabilities (0 Lá · 1 Nước · 2 Nắng · 3 Đá), or -1 when the drawing is none
        /// of them or the network is not sure enough.</summary>
        public static int Decide(float[] probs, out float confidence)
        {
            int best = 0;
            for (int i = 1; i < probs.Length; i++) if (probs[i] > probs[best]) best = i;
            confidence = probs[best];
            if (best == Other || confidence < Accept) return -1;
            return best;
        }
    }
}
