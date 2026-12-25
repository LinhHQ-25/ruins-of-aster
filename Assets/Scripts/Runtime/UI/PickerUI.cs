// Ruins of Aster — small pickers opened by world mechanisms: a gate dial's symbol, the source valve's notch (a dial of
// eight Aster digits with a needle), the gear for a socket and the three digit wheels of the keeper's drawer.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;
using UnityEngine.UI;

namespace Aster
{
    public partial class ExpeditionUI
    {
        GameObject symbols, valve, gears, drawer;

        void BuildPickers()
        {
            BuildSymbols();
            BuildValve();
            BuildGears();
            BuildDrawer();
        }

        // ================================================================== gate dial symbols
        RectTransform symbolRow;
        Text symbolTitle, symbolInfo;
        static readonly string[] SymbolIcons = { "leaf", "water", "sun", "mountain" };

        void BuildSymbols()
        {
            RectTransform box;
            symbols = MakeScreen("Symbol Picker", new Vector2(1240, 770), out box);
            symbolTitle = Heading(box, "Vòng đá");
            CloseButton(box, Pop);
            symbolInfo = UIKit.Label(box, "", 27, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Info");
            UIKit.Place(symbolInfo.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -118), new Vector2(1100, 60));
            symbolRow = UIKit.Rect("Choices", box);
            UIKit.Place(symbolRow, new Vector2(0.5f, 0), new Vector2(0, 150), new Vector2(1120, 390));
            UIKit.HList(symbolRow, 26);
            // (AI) draw the carving instead of picking a card: GlyphNet reads it on the device
            var draw = UIKit.Button(box, "Tự vẽ hình khắc", Style.Secondary, () => OpenDrawPad(symbolDial), "rubbing", "Draw");
            UIKit.Place((RectTransform)draw.transform, new Vector2(0.5f, 0), new Vector2(0, 40), new Vector2(640, 84));
        }

        int symbolDial;

        /// <summary>The four carved symbols of a gate dial; the current one is marked.</summary>
        public void OpenSymbolPicker(int dial, int current)
        {
            var s = S;
            symbolDial = Mathf.Clamp(dial, 0, 2);
            symbolTitle.text = Puzzle.DialNames[Mathf.Clamp(dial, 0, 2)];
            symbolInfo.text = current == ExpeditionState.AncientMark
                ? "Mặt đá đang mang một dấu cổ. Chọn hình khắc để xoay vòng đá tới:"
                : "Đang hiện: " + Puzzle.SymbolNames[current] + ". Chọn hình khắc khác hoặc đóng lại.";
            int rb = Lexicon.IndexOf("rub_board");
            bool knowsGlyphs = rb >= 0 && s.rubbed[rb];
            UIKit.Clear(symbolRow);
            // the four symbols come in a different order each journey (and per dial), so the answer is read from the
            // carvings, not remembered as "second card"
            if (s.pickerOrder == 0) s.pickerOrder = Random.Range(1, int.MaxValue);
            var order = new List<int> { 0, 1, 2, 3 };
            var rng = new System.Random(s.pickerOrder ^ (dial * 7919 + 13));
            for (int k = order.Count - 1; k > 0; k--) { int j = rng.Next(k + 1); int tmp = order[k]; order[k] = order[j]; order[j] = tmp; }
            for (int oi = 0; oi < 4; oi++)
            {
                int i = order[oi];
                int sym = i;
                bool sel = i == current;
                var slot = UIKit.Img(symbolRow, sel ? "ui_slot_selected" : "ui_slot", Color.white, "Symbol" + i);
                slot.raycastTarget = true;
                UIKit.Size(slot, 252, 370);
                var b = slot.gameObject.AddComponent<Button>();
                b.targetGraphic = slot;
                b.onClick.AddListener(() => { game.Sound.UI("ui_select"); Pop(); game.SetDial(dial, sym); });
                var ic = UIKit.Img(slot.transform, SymbolIcons[i], sel ? UIKit.GoldText : UIKit.Cream, "Icon");
                ic.preserveAspect = true;
                UIKit.Place(ic.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -36), new Vector2(160, 160));
                var t = UIKit.Label(slot.transform, Puzzle.SymbolNames[i], 32, sel ? UIKit.GoldText : UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Bold, "Name");
                UIKit.Place(t.rectTransform, new Vector2(0.5f, 0), new Vector2(0, knowsGlyphs ? 100 : 54), new Vector2(240, 50));
                if (knowsGlyphs)
                {
                    // the Aster word for the symbol, as the rubbing board in the camp taught it
                    var g = GlyphUI.Cell(slot.transform, Lexicon.GlyphFor(s, Solutions.SymbolWord(i)), new Color(0.95f, 0.89f, 0.78f, 0.8f), 58f, "Glyph");
                    g.rectTransform.anchorMin = g.rectTransform.anchorMax = new Vector2(0.5f, 0f);
                    g.rectTransform.anchoredPosition = new Vector2(0f, 52f);
                }
                if (sel)
                {
                    var badge = UIKit.Img(slot.transform, "ui_check_badge", Color.white, "Selected");
                    UIKit.Place(badge.rectTransform, new Vector2(1, 1), new Vector2(-10, -10), new Vector2(48, 48));
                }
            }
            Push(symbols);
            FadeIn.Play(symbolRow, 0.18f, 8f);
        }

        // ================================================================== source valve
        RectTransform valveDial, valveNeedle;
        readonly List<Image> valveNotches = new List<Image>();
        Text valveInfo;
        float valveAngle, valveTarget;
        int valvePending = -1;
        float valveT;

        static float NotchAngle(int n) { return 180f - n * 180f / 7f; }

        void BuildValve()
        {
            RectTransform box;
            valve = MakeScreen("Valve Picker", new Vector2(1080, 760), out box);
            Heading(box, "Van bể nguồn");
            CloseButton(box, Pop);
            valveInfo = UIKit.Label(box, "", 26, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Info");
            UIKit.Place(valveInfo.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -116), new Vector2(940, 60));
            valveDial = UIKit.Rect("Dial", box);
            UIKit.Place(valveDial, new Vector2(0.5f, 0), new Vector2(0, 80), new Vector2(760, 440));
            var hub = UIKit.Img(valveDial, "ui_button_round", Color.white, "Hub");
            UIKit.Place(hub.rectTransform, new Vector2(0.5f, 0), new Vector2(0, 20), new Vector2(96, 96));
            hub.rectTransform.pivot = new Vector2(0.5f, 0.5f);
            hub.rectTransform.anchoredPosition = new Vector2(0f, 68f);
            var needle = UIKit.Img(valveDial, null, UIKit.GoldText, "Needle");
            valveNeedle = needle.rectTransform;
            valveNeedle.anchorMin = valveNeedle.anchorMax = new Vector2(0.5f, 0f);
            valveNeedle.pivot = new Vector2(0f, 0.5f);
            valveNeedle.anchoredPosition = new Vector2(0f, 68f);
            valveNeedle.sizeDelta = new Vector2(250f, 10f);
            for (int n = 0; n < 8; n++)
            {
                int notch = n;
                float a = NotchAngle(n) * Mathf.Deg2Rad;
                var nb = UIKit.Button(valveDial, "", Style.Round, () => ChooseValve(notch), null, "Notch" + n);
                var rt = (RectTransform)nb.transform;
                rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0f);
                rt.pivot = new Vector2(0.5f, 0.5f);
                rt.sizeDelta = new Vector2(96f, 96f);
                rt.anchoredPosition = new Vector2(Mathf.Cos(a) * 320f, 68f + Mathf.Sin(a) * 320f);
                var g = GlyphUI.Cell(rt, GlyphUI.Digit(n), UIKit.Cream, 58f, "Digit");
                g.rectTransform.anchorMin = g.rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
                g.rectTransform.anchoredPosition = new Vector2(0f, 4f);
                var num = UIKit.Label(rt, n.ToString(), 18, UIKit.Muted, TextAnchor.LowerCenter, UIKit.Bold, "N");
                UIKit.Stretch(num.rectTransform, 0, -26, 0, 0);
                valveNotches.Add(nb.GetComponent<Image>());
            }
            valveNeedle.SetAsLastSibling();
            hub.transform.SetAsLastSibling();
        }

        public void OpenValvePicker(int current)
        {
            valvePending = -1;
            valveInfo.text = "Tay van có tám vạch khắc số Aster. Chọn vạch để mở van tới đó.";
            valveAngle = valveTarget = NotchAngle(Mathf.Clamp(current, 0, 7));
            valveNeedle.localEulerAngles = new Vector3(0f, 0f, valveAngle);
            for (int n = 0; n < valveNotches.Count; n++) valveNotches[n].sprite = UIKit.S(n == current ? "ui_button_primary" : "ui_button_round");
            Push(valve);
        }

        void ChooseValve(int notch)
        {
            if (valvePending >= 0) return;
            valvePending = notch;
            valveT = 0f;
            valveTarget = NotchAngle(notch);
            for (int n = 0; n < valveNotches.Count; n++) valveNotches[n].sprite = UIKit.S(n == notch ? "ui_button_primary" : "ui_button_round");
            game.Sound.Play("valve_turn", 0.45f, 1.25f);
        }

        // ================================================================== gears
        // Sockets 0 (wheel axle) and 3 (output shaft) open a plain chooser. Sockets 1 and 2 are the back and front layers of
        // the compound stud on the banjo: they share one place on the board (the front gear hides the back one), so the
        // stud opens one chooser with both layers, where the player picks a layer, then a gear — or takes a gear off.
        RectTransform gearRow, gearBox, gearLayers;
        Text gearText, gearTitle;
        int gearStudLayer = Puzzle.StudBack;

        void BuildGears()
        {
            gears = MakeScreen("Gear Chooser", new Vector2(1500, 680), out gearBox);
            gearTitle = Heading(gearBox, "Lắp bánh răng");
            CloseButton(gearBox, Pop);
            gearText = UIKit.Label(gearBox, "", 27, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Info");
            UIKit.Place(gearText.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -118), new Vector2(1300, 70));
            gearLayers = UIKit.Rect("Layers", gearBox);
            UIKit.Place(gearLayers, new Vector2(0.5f, 1), new Vector2(0, -186), new Vector2(1300, 170));
            UIKit.HList(gearLayers, 30).childForceExpandWidth = true;
            gearRow = UIKit.Rect("Choices", gearBox);
            UIKit.Place(gearRow, new Vector2(0.5f, 0), new Vector2(0, 56), new Vector2(1400, 400));
            UIKit.HList(gearRow, 22);
        }

        public void OpenGearChooser(int socket)
        {
            var s = S;
            socket = Mathf.Clamp(socket, 0, Puzzle.SocketCount - 1);
            if (Puzzle.OnStud(socket))
            {
                // start on the layer the player most likely wants: with a gear in the bag, an empty layer (back first);
                // otherwise a layer that has a gear to take off (front first, it is the one in reach)
                bool loose = Rules.HasLooseGear(s);
                if (loose && s.sockets[Puzzle.StudBack] < 0) gearStudLayer = Puzzle.StudBack;
                else if (loose && s.sockets[Puzzle.StudFront] < 0) gearStudLayer = Puzzle.StudFront;
                else gearStudLayer = s.sockets[Puzzle.StudFront] >= 0 ? Puzzle.StudFront : Puzzle.StudBack;
            }
            FillGearChooser(socket);
            Push(gears);
            FadeIn.Play(gearRow, 0.18f, 8f);
        }

        void FillGearChooser(int socket)
        {
            var s = S;
            bool stud = Puzzle.OnStud(socket);
            gearBox.sizeDelta = new Vector2(1500, stud ? 860 : 680);
            gearLayers.gameObject.SetActive(stud);
            UIKit.Clear(gearLayers);
            UIKit.Clear(gearRow);
            int target = stud ? gearStudLayer : socket;
            if (stud)
            {
                gearTitle.text = "Trục kép";
                gearText.text = "Hai bánh gắn liền trên một trục: lớp sau ăn khớp bánh trục guồng, lớp trước ăn khớp bánh trục ra. Chọn lớp:";
                foreach (int layer in new[] { Puzzle.StudBack, Puzzle.StudFront })
                    LayerCard(s, socket, layer, layer == target);
            }
            else
            {
                gearTitle.text = Puzzle.SocketNames[socket];
                gearText.text = "Ổ " + Puzzle.SocketRoles[socket] + ". Chọn bánh răng muốn lắp:";
            }
            int mounted = s.sockets[target];
            if (stud && mounted >= 0)
            {
                // the chosen layer already has a gear: offer to take it off (the front gear is lifted aside for the back one)
                int teeth = Puzzle.GearTeeth[mounted];
                var col = UIKit.Rect("Mounted", gearRow);
                UIKit.Size(col, 1100, 380);
                UIKit.VList(col, 18, new RectOffset(0, 0, 40, 0), false);
                var info = UIKit.Label(col, Puzzle.SocketNames[target] + " đang có bánh " + Lexicon.OctalText(teeth) + " (" + teeth + " răng)." +
                    (s.machineRunning ? "" : "\nTháo ra để thay bằng bánh khác."), 28, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Info");
                UIKit.Size(info, 1100, 110);
                var b = UIKit.Button(col, "Tháo bánh " + teeth + " răng", Style.Primary, () => { Pop(); game.RemoveGear(target); }, "back", "Remove");
                UIKit.Size(b, 460, 76);
                return;
            }
            int shown = 0;
            for (int g = 0; g < Puzzle.GearCount; g++)
            {
                if (!s.gearsHave[g] || s.SocketOf(g) >= 0) continue;
                int gear = g;
                int teeth = Puzzle.GearTeeth[g];
                var slot = UIKit.Img(gearRow, "ui_slot", Color.white, "Gear" + g);
                slot.raycastTarget = true;
                UIKit.Size(slot, 214, 380);
                var b = slot.gameObject.AddComponent<Button>();
                b.targetGraphic = slot;
                b.onClick.AddListener(() => { Pop(); game.InstallGear(target, gear); });
                var ic = UIKit.ItemImg(slot.transform, teeth <= 12 ? "Gear2" : teeth <= 16 ? "Gear1" : "Gear0", Color.white, "Icon");
                UIKit.Place(ic.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -24), new Vector2(180, 180));
                ic.rectTransform.localScale = Vector3.one * Mathf.Lerp(0.62f, 1f, (teeth - 12f) / 20f);
                // the number carved on the gear, in Aster digits
                var digits = UIKit.Rect("Digits", slot.transform);
                UIKit.Place(digits, new Vector2(0.5f, 0), new Vector2(0, 110), new Vector2(200, 64));
                UIKit.HList(digits, 4);
                foreach (int d in Lexicon.Octal(teeth)) UIKit.Size(GlyphUI.Cell(digits, GlyphUI.Digit(d), UIKit.GoldText, 56f), 56, 56);
                var t = UIKit.Label(slot.transform, Lexicon.OctalText(teeth) + "\n" + teeth + " răng", 24, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Bold, "Label");
                UIKit.Place(t.rectTransform, new Vector2(0.5f, 0), new Vector2(0, 18), new Vector2(200, 80));
                shown++;
            }
            if (shown == 0)
            {
                var none = UIKit.Label(gearRow, "Không còn bánh răng nào trong túi. Tháo một bánh đang lắp hoặc tìm thêm quanh khu đền.", 27, UIKit.Muted, TextAnchor.MiddleCenter, UIKit.Body, "None");
                UIKit.Size(none, 1100, 200);
            }
        }

        /// <summary>One layer of the compound stud: name, role, the gear on it (or "trống"); clicking selects the layer.</summary>
        void LayerCard(ExpeditionState s, int socket, int layer, bool selected)
        {
            int g = s.sockets[layer];
            var card = UIKit.Img(gearLayers, selected ? "ui_slot_selected" : "ui_slot", Color.white, "Layer" + layer);
            card.raycastTarget = true;
            UIKit.Size(card, 620, 170);
            var b = card.gameObject.AddComponent<Button>();
            b.targetGraphic = card;
            b.onClick.AddListener(() =>
            {
                if (gearStudLayer == layer) return;
                game.Sound.UI("ui_select");
                gearStudLayer = layer;
                FillGearChooser(socket);
                FadeIn.Play(gearRow, 0.14f, 6f);
                SelectFirst(gears);
            });
            var name = UIKit.Label(card.transform, layer == Puzzle.StudBack ? "Lớp sau · tầng 1" : "Lớp trước · tầng 2", 30,
                selected ? UIKit.GoldText : UIKit.Cream, TextAnchor.UpperLeft, UIKit.Bold, "Name");
            UIKit.Place(name.rectTransform, new Vector2(0, 1), new Vector2(28, -18), new Vector2(380, 44));
            var role = UIKit.Label(card.transform, layer == Puzzle.StudBack ? "ăn khớp với bánh trên trục guồng" : "ăn khớp với bánh trên trục ra", 22,
                UIKit.Muted, TextAnchor.UpperLeft, UIKit.Body, "Role");
            UIKit.Place(role.rectTransform, new Vector2(0, 1), new Vector2(28, -64), new Vector2(400, 34));
            var state = UIKit.Label(card.transform, g >= 0 ? Puzzle.GearTeeth[g] + " răng" : "trống", 30, g >= 0 ? UIKit.Cream : UIKit.Muted,
                TextAnchor.LowerLeft, UIKit.Bold, "State");
            UIKit.Place(state.rectTransform, new Vector2(0, 0), new Vector2(28, 16), new Vector2(300, 44));
            if (g >= 0)
            {
                var digits = UIKit.Rect("Digits", card.transform);
                UIKit.Place(digits, new Vector2(1, 0.5f), new Vector2(-30, 0), new Vector2(150, 64));
                UIKit.HList(digits, 4).childAlignment = TextAnchor.MiddleRight;
                foreach (int d in Lexicon.Octal(Puzzle.GearTeeth[g])) UIKit.Size(GlyphUI.Cell(digits, GlyphUI.Digit(d), UIKit.GoldText, 56f), 56, 56);
            }
            if (selected)
            {
                var badge = UIKit.Img(card.transform, "ui_check_badge", Color.white, "Selected");
                UIKit.Place(badge.rectTransform, new Vector2(1, 1), new Vector2(-10, -10), new Vector2(44, 44));
            }
        }

        // ================================================================== drawer (three octal wheels)
        readonly int[] drawerVals = new int[3];
        readonly RawImage[] drawerGlyphs = new RawImage[3];
        readonly Text[] drawerNums = new Text[3];
        readonly float[] drawerAnim = { 1f, 1f, 1f };
        readonly int[] drawerDir = new int[3];

        void BuildDrawer()
        {
            RectTransform box;
            drawer = MakeScreen("Drawer Picker", new Vector2(980, 860), out box);
            Heading(box, "Khóa ngăn kéo");
            CloseButton(box, Pop);
            var info = UIKit.Label(box, "Ba bánh xe khắc số Aster. Xoay từng bánh rồi kéo thử ngăn kéo.", 26, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Info");
            UIKit.Place(info.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -116), new Vector2(860, 50));
            // (round 5) the clue sits where the lock is used: testers never connected the journal line to this panel
            var clue = UIKit.Label(box, "Nhật ký của Lê Hạnh: Đinh Vũ đặt mã là \"số răng của bánh cha\" — bánh răng lớn nhất của xưởng. " +
                                        "Viết số răng ấy bằng số Aster (đếm theo 8, mỗi bánh xe một chữ số, đủ ba chữ số).",
                                   22, UIKit.GoldText, TextAnchor.MiddleCenter, UIKit.Body, "Clue");
            UIKit.Place(clue.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -186), new Vector2(880, 84));
            var row = UIKit.Rect("Wheels", box);
            UIKit.Place(row, new Vector2(0.5f, 0), new Vector2(0, 170), new Vector2(720, 400));
            UIKit.HList(row, 40).childForceExpandWidth = true;
            for (int i = 0; i < 3; i++)
            {
                int w = i;
                var col = UIKit.Rect("Wheel" + i, row);
                UIKit.Size(col, 200, 400);
                var up = UIKit.Button(col, "", Style.Round, () => TurnWheel(w, 1), "arrow_right", "Up");
                UIKit.Place((RectTransform)up.transform, new Vector2(0.5f, 1), Vector2.zero, new Vector2(84, 84));
                up.transform.Find("Icon").localEulerAngles = new Vector3(0, 0, 90);
                var win = UIKit.Img(col, "ui_slot", Color.white, "Window");
                UIKit.Place(win.rectTransform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(180, 190));
                win.gameObject.AddComponent<RectMask2D>();
                drawerGlyphs[i] = GlyphUI.Cell(win.transform, GlyphUI.Digit(0), UIKit.GoldText, 120f, "Digit");
                drawerGlyphs[i].rectTransform.anchorMin = drawerGlyphs[i].rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
                drawerNums[i] = UIKit.Label(win.transform, "0", 20, UIKit.Muted, TextAnchor.LowerCenter, UIKit.Bold, "N");
                UIKit.Stretch(drawerNums[i].rectTransform, 0, 8, 0, 0);
                var down = UIKit.Button(col, "", Style.Round, () => TurnWheel(w, -1), "arrow_right", "Down");
                UIKit.Place((RectTransform)down.transform, new Vector2(0.5f, 0), Vector2.zero, new Vector2(84, 84));
                down.transform.Find("Icon").localEulerAngles = new Vector3(0, 0, -90);
            }
            var go = UIKit.Button(box, "Kéo thử ngăn kéo", Style.Primary, () => { Pop(); game.SetDrawer(drawerVals[0], drawerVals[1], drawerVals[2]); }, "unlock");
            UIKit.Place((RectTransform)go.transform, new Vector2(0.5f, 0), new Vector2(0, 50), new Vector2(460, 86));
            UIKit.Compact(go, 240f);
        }

        public void OpenDrawerPicker(int[] current)
        {
            for (int i = 0; i < 3; i++)
            {
                drawerVals[i] = current != null && i < current.Length ? ((current[i] % 8) + 8) % 8 : 0;
                drawerAnim[i] = 1f;
                ShowWheel(i);
            }
            Push(drawer);
        }

        void TurnWheel(int w, int dir)
        {
            drawerVals[w] = ((drawerVals[w] + dir) % 8 + 8) % 8;
            drawerDir[w] = dir;
            drawerAnim[w] = 0f;
            ShowWheel(w);
            game.Sound.Play("stone_click", 0.45f, 1.4f + drawerVals[w] * 0.03f);
        }

        void ShowWheel(int w)
        {
            GlyphUI.Set(drawerGlyphs[w], GlyphUI.Digit(drawerVals[w]));
            drawerNums[w].text = drawerVals[w].ToString();
        }

        // ================================================================== per-frame picker animation
        void PickerUpdate(float dt)
        {
            // valve needle: eases to the chosen notch, then the picker closes and the world valve turns
            if (valve != null && valve.activeSelf)
            {
                valveAngle = Mathf.Lerp(valveAngle, valveTarget, 1f - Mathf.Exp(-dt * 12f));
                valveNeedle.localEulerAngles = new Vector3(0f, 0f, valveAngle);
                if (valvePending >= 0)
                {
                    valveT += dt;
                    if (valveT >= 0.42f)
                    {
                        int n = valvePending;
                        valvePending = -1;
                        if (Top(valve)) Pop();
                        game.SetValve(n);
                    }
                }
            }
            // drawer wheels: the new digit rolls in from the turning direction
            if (drawer != null && drawer.activeSelf)
                for (int i = 0; i < 3; i++)
                {
                    if (drawerAnim[i] >= 1f) continue;
                    drawerAnim[i] = Mathf.Min(1f, drawerAnim[i] + dt / 0.2f);
                    float e = UIKit.Ease(drawerAnim[i]);
                    drawerGlyphs[i].rectTransform.anchoredPosition = new Vector2(0f, -drawerDir[i] * 90f * (1f - e));
                    var c = drawerGlyphs[i].color;
                    c.a = e;
                    drawerGlyphs[i].color = c;
                }
        }
    }
}
