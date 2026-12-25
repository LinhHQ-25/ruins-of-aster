// Ruins of Aster — reads a drawing with GlyphNet: Sentis when the package is installed, the C# forward pass otherwise.
using System.Collections.Generic;
using System.Diagnostics;
using Aster.AI;
using Aster.Core;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace Aster
{
    public struct GlyphReading
    {
        public float[] image;          // the 28×28 picture the network saw
        public float[] probs;          // per class (GlyphNet.ClassNames)
        public int symbol;             // 0 Lá · 1 Nước · 2 Nắng · 3 Đá, or -1 (none / not sure)
        public float confidence;
        public string backend;
        public float milliseconds;
    }

    public static class GlyphReader
    {
        static GlyphNet cpu;
        static bool cpuFailed;

        public static bool Available
        {
            get { return NeuralBackend.GlyphNet != null || Cpu() != null; }
        }

        static GlyphNet Cpu()
        {
            if (cpu != null || cpuFailed) return cpu;
            var ta = Resources.Load<TextAsset>("AI/GlyphNetWeights");
            try { cpu = ta != null ? GlyphNet.Load(ta.bytes) : null; }
            catch (System.Exception e) { Debug.LogWarning("ASTER: GlyphNetWeights.bytes: " + e.Message); }
            if (cpu == null) cpuFailed = true;
            return cpu;
        }

        /// <summary>Strokes as flat {x0,y0,x1,y1…} arrays, y up (any unit).</summary>
        public static GlyphReading Read(IList<float[]> strokes)
        {
            var r = new GlyphReading { symbol = -1 };
            var sw = Stopwatch.StartNew();
            r.image = GlyphRaster.Rasterize(strokes);
            if (NeuralBackend.GlyphNet != null)
            {
                try
                {
                    var p = NeuralBackend.GlyphNet(r.image);
                    if (p != null && p.Length == GlyphNet.Classes) { r.probs = p; r.backend = NeuralBackend.GlyphNetName ?? "Sentis"; }
                }
                catch (System.Exception e)
                {
                    Debug.LogWarning("ASTER: Sentis could not run GlyphNet (" + e.Message + "); using the C# fallback.");
                    NeuralBackend.GlyphNet = null;
                }
            }
            if (r.probs == null && Cpu() != null)
            {
                r.probs = cpu.Forward(r.image);
                r.backend = "C# (dự phòng)";
            }
            sw.Stop();
            r.milliseconds = (float)sw.Elapsed.TotalMilliseconds;
            if (r.probs == null) { r.probs = new float[GlyphNet.Classes]; r.backend = "không có mô hình"; return r; }
            r.symbol = GlyphNet.Decide(r.probs, out r.confidence);
            return r;
        }
    }
}
