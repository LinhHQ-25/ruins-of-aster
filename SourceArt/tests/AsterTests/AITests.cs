// Ruins of Aster — tests of the chapter I AI features:
//  · GlyphNet: the game's C# drawing → image step and CNN forward pass must give the same numbers as the Python that
//    trained the network (vectors written by SourceArt/ai_src/train_glyphnet.py), and the shipped weights must load;
//  · the guiding firefly: every chapter I step has a place to lead to (except reading the disc in the bag), only known
//    interactables, nothing outside chapter I, and the auto-help delays per difficulty.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Aster.Core;

static partial class T
{
    static string FindUp(string rel)
    {
        foreach (var start in new[] { AppContext.BaseDirectory, Directory.GetCurrentDirectory() })
        {
            var d = new DirectoryInfo(start);
            while (d != null)
            {
                var p = Path.Combine(d.FullName, rel);
                if (File.Exists(p)) return p;
                d = d.Parent;
            }
        }
        return null;
    }

    static void GlyphNetTests()
    {
        string wpath = FindUp("Assets/Resources/AI/GlyphNetWeights.bytes") ?? FindUp("x/ruins/Assets/Resources/AI/GlyphNetWeights.bytes");
        string vpath = FindUp("SourceArt/ai_src/report/glyphnet_vectors.json") ?? FindUp("x/ruins/SourceArt/ai_src/report/glyphnet_vectors.json");
        Check(wpath != null, "GlyphNet weights found");
        Check(vpath != null, "GlyphNet test vectors found");
        if (wpath == null || vpath == null) return;
        var net = GlyphNet.Load(File.ReadAllBytes(wpath));
        using var doc = JsonDocument.Parse(File.ReadAllText(vpath));
        int n = 0;
        double worstImg = 0, worstProb = 0;
        foreach (var v in doc.RootElement.EnumerateArray())
        {
            int cls = v.GetProperty("cls").GetInt32();
            var strokes = new List<float[]>();
            foreach (var s in v.GetProperty("strokes").EnumerateArray())
            {
                var pts = new List<float>();
                foreach (var p in s.EnumerateArray()) { pts.Add((float)p[0].GetDouble()); pts.Add((float)p[1].GetDouble()); }
                strokes.Add(pts.ToArray());
            }
            var img = GlyphRaster.Rasterize(strokes);
            var want = v.GetProperty("image").EnumerateArray().Select(e => e.GetDouble()).ToArray();
            double di = 0;
            for (int i = 0; i < img.Length; i++) di = Math.Max(di, Math.Abs(img[i] - want[i]));
            worstImg = Math.Max(worstImg, di);
            var probs = net.Forward(img);
            var wantP = v.GetProperty("probs").EnumerateArray().Select(e => e.GetDouble()).ToArray();
            double dp = 0;
            for (int i = 0; i < probs.Length; i++) dp = Math.Max(dp, Math.Abs(probs[i] - wantP[i]));
            worstProb = Math.Max(worstProb, dp);
            Check(Math.Abs(probs.Sum() - 1.0) < 1e-4, "GlyphNet probabilities sum to 1");
            int arg = Array.IndexOf(wantP, wantP.Max());
            Check(Array.IndexOf(probs, probs.Max()) == arg, $"GlyphNet C# argmax matches Python (vector {n}, class {cls})");
            n++;
        }
        Check(n >= 10, "GlyphNet vectors: " + n);
        Check(worstImg < 2e-3, "GlyphRaster matches glyphraster.py (max diff " + worstImg + ")");
        Check(worstProb < 2e-3, "GlyphNet C# forward matches numpy (max diff " + worstProb + ")");
        Console.WriteLine($"GlyphNet: {n} vectors, image diff {worstImg:E2}, probability diff {worstProb:E2}");

        // decisions
        float c;
        Check(GlyphNet.Decide(new[] { 0.05f, 0.05f, 0.85f, 0.03f, 0.02f }, out c) == 2 && Math.Abs(c - 0.85f) < 1e-6, "Decide: confident sun");
        Check(GlyphNet.Decide(new[] { 0.4f, 0.3f, 0.1f, 0.1f, 0.1f }, out c) == -1, "Decide: unsure → -1");
        Check(GlyphNet.Decide(new[] { 0.02f, 0.02f, 0.02f, 0.02f, 0.92f }, out c) == -1, "Decide: 'khác' → -1");
        Check(GlyphRaster.Rasterize(new List<float[]>()).All(x => x == 0f), "empty drawing → blank image");
        Check(GlyphNet.ClassNames.Take(4).SequenceEqual(Puzzle.SymbolNames.Take(4)), "GlyphNet classes = gate symbols 0..3");
        bool threw = false;
        try { GlyphNet.Load(new byte[16]); } catch (FormatException) { threw = true; }
        Check(threw, "GlyphNet rejects a bad weights file");
    }

    static void FireflyTests()
    {
        // walk chapter I with the scripted solution states and look at every step
        foreach (Mode m in Enum.GetValues(typeof(Mode)))
        {
            var s = ExpeditionState.NewGame(m, m == Mode.Scholar ? 7 : 0, false);
            float after = FireflyPlan.AutoAfter(s);
            Check(m == Mode.Scholar ? after == 0f : after > 30f, "firefly auto delay for " + m + ": " + after);
        }
        var seen = new HashSet<Stage>();
        var st = ExpeditionState.NewGame(Mode.Archaeologist, 0, false);
        void Look(ExpeditionState s)
        {
            var stage = Guide.CurrentStage(s);
            seen.Add(stage);
            var t = FireflyPlan.Targets(s);
            if (stage == Stage.Clue) { Check(t == null && FireflyPlan.Refusal(s) != null, "firefly: nothing to walk to while reading the disc"); return; }
            Check(t != null && t.Length > 0, "firefly target at " + stage);
            if (t == null) return;
            foreach (var id in t)
            {
                Check(Rules.Known(id), "firefly target is an interactable: " + id + " (" + stage + ")");
                Check(Rules.Reachable(s, id), "firefly target reachable: " + id + " (" + stage + ")");
            }
            Check(FireflyPlan.Refusal(s) == null, "firefly offered at " + stage);
        }
        Look(st);
        st.journal = true; Look(st); st.flashlight = true; Look(st); st.rubKit = true; Look(st);
        st.rubbed[Lexicon.IndexOf("rub_board")] = true; Look(st);
        st.disc = true; Look(st); st.clue = true; Look(st);
        st.gateOpen = true; Look(st);
        st.shutterOpen = true; Look(st); st.lightSolved = true; Look(st);
        st.handle = true; Look(st); st.handleInstalled = true; Look(st);
        st.valveNotch = Puzzle.ValveTarget; Look(st);
        st.waterReachedWheel = true; st.basinFilled = true; Look(st);
        for (int i = 0; i < Puzzle.GearCount; i++) { st.gearsHave[i] = true; Look(st); }
        st.machineRunning = true; Look(st); st.dioramaRead = true; Look(st);
        foreach (var want in new[] { Stage.Camp, Stage.RubBoard, Stage.Disc, Stage.Clue, Stage.Gate, Stage.Light, Stage.Handle, Stage.Valve, Stage.Network, Stage.Gears, Stage.Diorama, Stage.MainValves })
            Check(seen.Contains(want), "firefly walk visited " + want);
        // bản 8: the firefly flies in chapter II and III too
        st.chapter = 2; st.flashlight = false; Look(st); st.flashlight = true; Look(st);
        st.drawerOpen = true; Look(st); st.focusLens = true; Look(st);
        st.lumenDone = true; Look(st); st.forestDone = true; Look(st); st.uvLens = true; Look(st);
        st.maiMarks |= 1 << Puzzle.FallMark; Look(st); st.fallStopped = true; Look(st);
        st.eyesDone = true; st.moonOnPool = true; st.armillary = (int[])Solutions.ArmillaryTarget(st).Clone(); st.ring = StateMigration.RingSolution(); st.poolDrained = true; Look(st);
        st.surveyCamp = true; Look(st); st.tabletDoorOpen = true; Look(st);
        foreach (var want in new[] { Stage.Torch, Stage.Drawer, Stage.Lumen, Stage.Forest, Stage.UvLens, Stage.UvLines, Stage.FallGate, Stage.Eyes, Stage.Cistern, Stage.Tablets, Stage.Rest })
            Check(seen.Contains(want), "firefly walk visited " + want);
    }
}
