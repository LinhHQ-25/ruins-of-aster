// Ruins of Aster — the drawing pad of the gate rings (chapter I, I-3): the player draws a carving with the mouse or a
// finger and GlyphNet (a small CNN run on the device by Sentis, see GlyphReader) reads which of the four symbols it is.
// The pad shows what the network saw (28×28) and how sure it is of each class, then turns the ring to the symbol.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace Aster
{
    public partial class ExpeditionUI
    {
        GameObject drawPad;
        DrawSurface drawSurface;
        Texture2D drawSeenTex;
        Text drawInfo, drawResult, drawBackend;
        readonly RectTransform[] drawFill = new RectTransform[GlyphNet.Classes];
        readonly Text[] drawPct = new Text[GlyphNet.Classes];
        Button drawApply;
        int drawDial = -1, drawSymbol = -1;
        static readonly string[] DrawIcons = { "leaf", "water", "sun", "mountain", "close" };
        const float DrawBarWidth = 330f;

        void BuildDrawPad()
        {
            RectTransform box;
            drawPad = MakeScreen("Draw Pad", new Vector2(1500, 880), out box);
            Heading(box, "Khắc hình lên vòng đá");
            CloseButton(box, Pop);
            drawInfo = UIKit.Label(box, "", 26, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Info");
            UIKit.Place(drawInfo.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -114), new Vector2(1320, 64));

            // ---- the stone to draw on
            var frame = UIKit.Img(box, "ui_slot", Color.white, "Frame");
            UIKit.Place(frame.rectTransform, new Vector2(0, 1), new Vector2(70, -180), new Vector2(600, 600));
            var surfRt = UIKit.Rect("Surface", frame.transform);
            UIKit.Stretch(surfRt, 18, 18, 18, 18);
            var raw = surfRt.gameObject.AddComponent<RawImage>();
            raw.raycastTarget = true;
            drawSurface = surfRt.gameObject.AddComponent<DrawSurface>();
            drawSurface.Init(raw);
            drawSurface.StrokeEnded = ReadDrawing;
            var hintTxt = UIKit.Label(frame.transform, "vẽ ở đây", 22, new Color(1, 1, 1, 0.18f), TextAnchor.LowerCenter, UIKit.Body, "Placeholder");
            UIKit.Stretch(hintTxt.rectTransform, 0, 26, 0, 0);
            drawSurface.Placeholder = hintTxt.gameObject;

            // ---- what the network says
            var side = UIKit.Rect("Reading", box);
            UIKit.Place(side, new Vector2(1, 1), new Vector2(-70, -180), new Vector2(720, 600));
            drawResult = UIKit.Label(side, "", 36, UIKit.GoldText, TextAnchor.UpperLeft, UIKit.Bold, "Result");
            UIKit.Place(drawResult.rectTransform, new Vector2(0, 1), new Vector2(0, 0), new Vector2(720, 96));
            for (int i = 0; i < GlyphNet.Classes; i++)
            {
                var row = UIKit.Rect("Class" + i, side);
                UIKit.Place(row, new Vector2(0, 1), new Vector2(0, -112 - i * 62), new Vector2(720, 52));
                var ic = UIKit.Img(row, DrawIcons[i], UIKit.Cream, "Icon");
                ic.preserveAspect = true;
                UIKit.Place(ic.rectTransform, new Vector2(0, 0.5f), new Vector2(0, 0), new Vector2(44, 44));
                var name = UIKit.Label(row, GlyphNet.ClassNames[i], 26, UIKit.Cream, TextAnchor.MiddleLeft, UIKit.Bold, "Name");
                UIKit.Place(name.rectTransform, new Vector2(0, 0.5f), new Vector2(58, 0), new Vector2(150, 50));
                var track = UIKit.Img(row, null, new Color(1, 1, 1, 0.08f), "Track");
                UIKit.Place(track.rectTransform, new Vector2(0, 0.5f), new Vector2(214, 0), new Vector2(DrawBarWidth, 22));
                var fill = UIKit.Img(track.transform, null, UIKit.Gold, "Fill");
                UIKit.Place(fill.rectTransform, new Vector2(0, 0.5f), Vector2.zero, new Vector2(0, 22));
                drawFill[i] = fill.rectTransform;
                drawPct[i] = UIKit.Label(row, "", 24, UIKit.Muted, TextAnchor.MiddleRight, UIKit.Body, "Pct");
                UIKit.Place(drawPct[i].rectTransform, new Vector2(1, 0.5f), new Vector2(0, 0), new Vector2(150, 50));
            }
            // bản 8: no technical read-out on screen (the 28×28 input and the model's name / timing are gone); the line
            // below only speaks when the reader is missing
            drawSeenTex = new Texture2D(28, 28, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            drawBackend = UIKit.Label(side, "", 22, UIKit.Muted, TextAnchor.LowerLeft, UIKit.Body, "Note");
            UIKit.Place(drawBackend.rectTransform, new Vector2(0, 0), new Vector2(0, 0), new Vector2(720, 112));

            // ---- buttons
            var bar = UIKit.Rect("Buttons", box);
            UIKit.Place(bar, new Vector2(0.5f, 0), new Vector2(0, 30), new Vector2(1360, 84));
            UIKit.HList(bar, 24);
            UIKit.Size(UIKit.Button(bar, "Xóa nét vẽ", Style.Secondary, ClearDrawing, "rotate_left"), 330, 84);
            UIKit.Size(UIKit.Button(bar, "Chọn từ danh sách", Style.Ghost, Pop, "find_fragment"), 380, 84);
            drawApply = UIKit.Button(bar, "Xoay vòng tới hình này", Style.Primary, ApplyDrawing, "check");
            UIKit.Size(drawApply, 520, 84);
            UIKit.CompactRow(bar, 260f);
        }

        /// <summary>Opened from a gate dial's symbol picker.</summary>
        public void OpenDrawPad(int dial)
        {
            if (drawPad == null) BuildDrawPad();
            drawDial = Mathf.Clamp(dial, 0, 2);
            drawInfo.text = Puzzle.DialNames[drawDial] + " · vẽ một hình khắc bằng chuột hoặc ngón tay: Lá, Nước, Nắng hoặc Đá.";
            ClearDrawing();
            Push(drawPad);
        }

        /// <summary>Automatic review only: opens the pad with ready-made strokes (centred on 0, about ±0.6) and reads them.</summary>
        public void DebugDrawPad(int dial, List<float[]> strokes)
        {
            OpenDrawPad(dial);
            drawSurface.DebugStrokes(strokes);
            ReadDrawing();
        }

        void ClearDrawing()
        {
            if (drawSurface != null) drawSurface.Clear();
            drawSymbol = -1;
            drawResult.text = "Chưa có nét vẽ.";
            for (int i = 0; i < GlyphNet.Classes; i++) { drawFill[i].sizeDelta = new Vector2(0, 22); drawPct[i].text = ""; }
            var px = drawSeenTex.GetPixels32();
            for (int i = 0; i < px.Length; i++) px[i] = new Color32(20, 16, 12, 255);
            drawSeenTex.SetPixels32(px);
            drawSeenTex.Apply(false);
            drawBackend.text = GlyphReader.Available ? "" : "Chưa đọc được nét vẽ trên máy này — hãy chọn từ danh sách.";
            drawApply.interactable = false;
        }

        void ReadDrawing()
        {
            var strokes = drawSurface.Strokes();
            if (strokes.Count == 0) return;
            if (drawSurface.Extent() < 0.12f)
            {
                drawResult.text = "Nét vẽ nhỏ quá — vẽ to hơn một chút.";
                drawSymbol = -1;
                drawApply.interactable = false;
                return;
            }
            var r = GlyphReader.Read(strokes);
            // what the network saw
            var px = new Color32[28 * 28];
            for (int row = 0; row < 28; row++)
                for (int c = 0; c < 28; c++)
                {
                    byte v = (byte)(20 + 215 * Mathf.Clamp01(r.image[row * 28 + c]));
                    px[(27 - row) * 28 + c] = new Color32(v, (byte)(v * 0.92f), (byte)(v * 0.8f), 255);   // texture rows go up
                }
            drawSeenTex.SetPixels32(px);
            drawSeenTex.Apply(false);
            int best = 0;
            for (int i = 0; i < GlyphNet.Classes; i++)
            {
                float p = Mathf.Clamp01(r.probs[i]);
                drawFill[i].sizeDelta = new Vector2(DrawBarWidth * p, 22);
                drawFill[i].GetComponent<Image>().color = i == r.symbol ? UIKit.GoldText : new Color(UIKit.Gold.r, UIKit.Gold.g, UIKit.Gold.b, 0.55f);
                drawPct[i].text = Mathf.RoundToInt(p * 100f) + "%";
                if (r.probs[i] > r.probs[best]) best = i;
            }
            drawSymbol = r.symbol;
            if (r.symbol >= 0)
                drawResult.text = "Nét vẽ giống: " + Puzzle.SymbolNames[r.symbol] + " (" + Mathf.RoundToInt(r.confidence * 100f) + "%)";
            else if (best == GlyphNet.Other)
                drawResult.text = "Không giống hình khắc nào trên vòng đá. Xóa và vẽ lại nhé.";
            else
                drawResult.text = "Chưa chắc lắm — có thể là " + Puzzle.SymbolNames[best] + " (" + Mathf.RoundToInt(r.probs[best] * 100f) + "%). Vẽ rõ hơn hoặc thêm nét.";
            drawApply.interactable = r.symbol >= 0;
            game.Sound.UI(r.symbol >= 0 ? "ui_select" : "ui_click");
        }

        void ApplyDrawing()
        {
            if (drawSymbol < 0 || drawDial < 0) return;
            int dial = drawDial, sym = drawSymbol;
            Pop();                              // the pad
            if (Top(symbols)) Pop();            // the picker it was opened from
            game.Sound.UI("ui_select");
            game.SetDial(dial, sym);
        }
    }

    /// <summary>A RawImage the player draws on. Keeps the strokes in 0..1 coordinates (y up) and paints them into a
    /// texture so the pad shows the carving as it is drawn.</summary>
    public class DrawSurface : MonoBehaviour, IPointerDownHandler, IInitializePotentialDragHandler, IDragHandler, IPointerUpHandler
    {
        const int Res = 256;
        const float PenPx = 5.5f;
        static readonly Color32 Stone = new Color32(42, 34, 27, 255), Chalk = new Color32(236, 222, 196, 255);

        public System.Action StrokeEnded;
        public GameObject Placeholder;
        RawImage raw;
        Texture2D tex;
        Color32[] px;
        readonly List<List<Vector2>> strokes = new List<List<Vector2>>();
        List<Vector2> current;

        public void Init(RawImage target)
        {
            raw = target;
            tex = new Texture2D(Res, Res, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            px = new Color32[Res * Res];
            raw.texture = tex;
            Clear();
        }

        public void Clear()
        {
            strokes.Clear();
            current = null;
            for (int i = 0; i < px.Length; i++) px[i] = Stone;
            tex.SetPixels32(px);
            tex.Apply(false);
            if (Placeholder != null) Placeholder.SetActive(true);
        }

        /// <summary>Automatic review only: paints strokes given around 0 (about ±0.6) as if drawn.</summary>
        public void DebugStrokes(List<float[]> list)
        {
            Clear();
            float x0 = 9f, y0 = 9f, x1 = -9f, y1 = -9f;
            foreach (var s in list)
                for (int i = 0; i + 1 < s.Length; i += 2) { x0 = Mathf.Min(x0, s[i]); x1 = Mathf.Max(x1, s[i]); y0 = Mathf.Min(y0, s[i + 1]); y1 = Mathf.Max(y1, s[i + 1]); }
            float span = Mathf.Max(0.01f, Mathf.Max(x1 - x0, y1 - y0)), k = 0.7f / span;
            Vector2 c = new Vector2((x0 + x1) * 0.5f, (y0 + y1) * 0.5f);
            foreach (var s in list)
            {
                var st = new List<Vector2>();
                for (int i = 0; i + 1 < s.Length; i += 2) st.Add(new Vector2(0.5f + (s[i] - c.x) * k, 0.5f + (s[i + 1] - c.y) * k));
                if (st.Count == 0) continue;
                strokes.Add(st);
                Stamp(st[0], st[0]);
                for (int i = 1; i < st.Count; i++) Stamp(st[i - 1], st[i]);
            }
            current = null;
            if (Placeholder != null) Placeholder.SetActive(false);
        }

        public List<float[]> Strokes()
        {
            var list = new List<float[]>();
            foreach (var s in strokes)
            {
                var a = new float[s.Count * 2];
                for (int i = 0; i < s.Count; i++) { a[2 * i] = s[i].x; a[2 * i + 1] = s[i].y; }
                list.Add(a);
            }
            return list;
        }

        /// <summary>Largest side of the drawing, as a fraction of the pad.</summary>
        public float Extent()
        {
            float x0 = 1, y0 = 1, x1 = 0, y1 = 0;
            bool any = false;
            foreach (var s in strokes)
                foreach (var p in s) { any = true; x0 = Mathf.Min(x0, p.x); x1 = Mathf.Max(x1, p.x); y0 = Mathf.Min(y0, p.y); y1 = Mathf.Max(y1, p.y); }
            return any ? Mathf.Max(x1 - x0, y1 - y0) : 0f;
        }

        bool ToUnit(PointerEventData e, out Vector2 u)
        {
            var rt = (RectTransform)transform;
            Vector2 local;
            u = Vector2.zero;
            if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(rt, e.position, e.pressEventCamera, out local)) return false;
            var r = rt.rect;
            u = new Vector2(Mathf.Clamp01((local.x - r.xMin) / r.width), Mathf.Clamp01((local.y - r.yMin) / r.height));
            return true;
        }

        public void OnPointerDown(PointerEventData e)
        {
            Vector2 u;
            if (!ToUnit(e, out u)) return;
            current = new List<Vector2> { u };
            strokes.Add(current);
            Stamp(u, u);
            if (Placeholder != null) Placeholder.SetActive(false);
        }

        /// <summary>Draw from the first pixel of movement (no drag threshold).</summary>
        public void OnInitializePotentialDrag(PointerEventData e) { e.useDragThreshold = false; }

        public void OnDrag(PointerEventData e)
        {
            Vector2 u;
            if (current == null || !ToUnit(e, out u)) return;
            var last = current[current.Count - 1];
            if ((u - last).sqrMagnitude < 0.003f * 0.003f) return;
            current.Add(u);
            Stamp(last, u);
        }

        public void OnPointerUp(PointerEventData e)
        {
            if (current == null) return;
            current = null;
            if (StrokeEnded != null) StrokeEnded();
        }

        void Stamp(Vector2 a, Vector2 b)
        {
            Vector2 pa = a * (Res - 1), pb = b * (Res - 1);
            int x0 = Mathf.Max(0, (int)(Mathf.Min(pa.x, pb.x) - PenPx - 1)), x1 = Mathf.Min(Res - 1, (int)(Mathf.Max(pa.x, pb.x) + PenPx + 1));
            int y0 = Mathf.Max(0, (int)(Mathf.Min(pa.y, pb.y) - PenPx - 1)), y1 = Mathf.Min(Res - 1, (int)(Mathf.Max(pa.y, pb.y) + PenPx + 1));
            Vector2 ab = pb - pa;
            float l2 = ab.sqrMagnitude;
            for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++)
                {
                    var p = new Vector2(x, y);
                    float t = l2 > 0 ? Mathf.Clamp01(Vector2.Dot(p - pa, ab) / l2) : 0f;
                    float d = Vector2.Distance(p, pa + ab * t);
                    float k = Mathf.Clamp01(PenPx + 0.5f - d);
                    if (k <= 0) continue;
                    int i = y * Res + x;
                    var c = px[i];
                    px[i] = new Color32((byte)Mathf.Max(c.r, Mathf.Lerp(Stone.r, Chalk.r, k)), (byte)Mathf.Max(c.g, Mathf.Lerp(Stone.g, Chalk.g, k)),
                                        (byte)Mathf.Max(c.b, Mathf.Lerp(Stone.b, Chalk.b, k)), 255);
                }
            tex.SetPixels32(px);
            tex.Apply(false);
        }
    }
}
