// Ruins of Aster — host of the AR scenes. On an Android phone with ARCore the scene is placed on a real surface found by
// the camera (nothing else is needed: no printed card, no marker). Everywhere else — PC, Mac, the Unity editor, or a phone
// where the player chooses it — the same scene opens on the "bàn khảo cổ ảo", the virtual archaeologist's desk in the
// survey tent, with an orbit camera, a draggable lantern and mouse / touch controls. Both modes run the same ArScene code.
using System.Collections;
using System.Collections.Generic;
using Unity.XR.CoreUtils;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.XR;
using UnityEngine.UI;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace Aster
{
    public enum ArMode { Phone, Desk }

    public class ArHost : MonoBehaviour
    {
        public const int Layer = 8;
        Expedition game;
        public Expedition Game { get { return game; } }
        public bool IsOpen { get; private set; }
        public ArMode Mode { get; private set; }
        public Camera Cam { get; private set; }
        public Transform Stage { get; private set; }
        public float StageScale { get; private set; } = 1f;
        public bool Placed { get; private set; }
        float planeSeen;                                   // seconds a surface has been under the screen centre
        const float AutoPlaceSeconds = 1.2f;
        float searching;                                   // seconds spent looking for a surface
        const float GiveUpSeconds = 6f;                    // bản 8: then the scene simply appears in front of the phone
        public int SceneId { get; private set; }
        ArScene scene;

        /// <summary>True on an Android build (ARCore is checked when a scene opens; if it is missing the desk is used).</summary>
        public static bool PhonePossible { get { return Application.platform == RuntimePlatform.Android && !Application.isEditor; } }
        public static bool PreferDesk { get { return PlayerPrefs.GetInt("aster_desk", 0) == 1; } set { PlayerPrefs.SetInt("aster_desk", value ? 1 : 0); } }

        // phone
        GameObject arRig;
        ARRaycastManager raycaster;
        ARPlaneManager planes;
        Transform reticle;
        readonly List<ARRaycastHit> hits = new List<ARRaycastHit>();
        Coroutine starting;
        Light arKey;
        // desk
        GameObject deskRig;
        float yaw, pitch, dist = 1.6f, yawT, pitchT, distT = 1.6f;
        Vector3 pivot, pivotT;
        Light deskLamp;
        // pointer
        Vector2 pDown, pLast;
        bool pressed, dragging;
        float pressTime;
        public Vector2 PointerDelta { get; private set; }
        public bool PointerHeld { get { return pressed; } }
        public Vector2 PointerPos { get; private set; }

        // overlay
        Canvas canvas;
        Text title, status, sub;
        RectTransform buttonRow, sliderRow;
        Slider slider;
        System.Action<float> sliderChanged;
        Image ring, crosshair;
        CanvasGroup group;
        readonly Dictionary<string, Button> buttons = new Dictionary<string, Button>();

        /// <summary>The live host (Atmosphere asks it whether a phone AR scene is showing).</summary>
        public static ArHost Current { get; private set; }
        /// <summary>A phone AR scene is on screen over the camera image (not the desk).</summary>
        public bool PhoneLive { get { return IsOpen && Mode == ArMode.Phone && arRig != null; } }
        /// <summary>Brightness of the real room from ARCore's light estimate (0..1, about 0.5 indoors by day).</summary>
        public float LightEstimate { get; private set; } = 0.55f;

        public void Init(Expedition g)
        {
            game = g;
            Current = this;
            BuildOverlay();
        }

        // ================================================================== open / close
        public void Open(int sceneId, int variant) { Open(sceneId, variant, false); }

        /// <summary>forceDesk: this one scene on the virtual desk (the player switched from the phone view).</summary>
        void Open(int sceneId, int variant, bool forceDesk)
        {
            if (IsOpen) return;
            scene = ArScene.Create(sceneId, variant);
            if (scene == null) return;
            scene.Prepare(Game);
            SceneId = sceneId;
            IsOpen = true;
            Placed = false;
            planeSeen = 0f;
            searching = 0f;
            game.UI.CloseAll();
            game.UI.SetHUDVisible(false);
            game.Player.ControlsEnabled = false;
            game.Player.ClearFocus();
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
            ClearButtons();
            ShowSlider(null, 0f, null);
            group.alpha = 1f;
            canvas.gameObject.SetActive(true);
            title.text = scene.Title;
            bool phone = PhonePossible && !PreferDesk && !forceDesk && scene.PhoneOk;
            if (phone) { Mode = ArMode.Phone; starting = StartCoroutine(StartPhone()); }
            else StartDesk();
        }

        public void Close()
        {
            if (!IsOpen) return;
            if (starting != null) { StopCoroutine(starting); starting = null; }
            if (scene != null) { scene.Dispose(); scene = null; }
            if (arRig != null) Destroy(arRig);
            if (deskRig != null) Destroy(deskRig);
            arRig = deskRig = null;
            raycaster = null;
            planes = null;
            Cam = null;
            if (Stage != null) Destroy(Stage.gameObject);
            Stage = null;
            IsOpen = false;
            canvas.gameObject.SetActive(false);
            game.SetWorldCameraEnabled(true);
            // only a scene that was really placed counts as used (leaving the plane search does not)
            game.ArFinished(SceneId, Mode == ArMode.Phone, Placed);
        }

        public void SwitchToDesk()
        {
            if (!IsOpen || Mode == ArMode.Desk) return;
            int id = SceneId, v = scene != null ? scene.Variant : 0;
            Close();
            Open(id, v, true);
        }

        // ================================================================== phone (ARCore)
        IEnumerator StartPhone()
        {
            SetStatus("Đang chuẩn bị camera AR…");
#if UNITY_ANDROID
            if (!UnityEngine.Android.Permission.HasUserAuthorizedPermission(UnityEngine.Android.Permission.Camera))
            {
                bool answered = false;
                var cb = new UnityEngine.Android.PermissionCallbacks();
                cb.PermissionGranted += _ => answered = true;
                cb.PermissionDenied += _ => answered = true;
                UnityEngine.Android.Permission.RequestUserPermission(UnityEngine.Android.Permission.Camera, cb);
                float waited = 0f;
                while (!answered && waited < 60f) { waited += Time.unscaledDeltaTime; yield return null; }
                if (!UnityEngine.Android.Permission.HasUserAuthorizedPermission(UnityEngine.Android.Permission.Camera))
                {
                    FallbackToDesk("Chưa có quyền camera nên chưa dùng được AR — mở bàn khảo cổ ảo.");
                    yield break;
                }
            }
#endif
            yield return ARSession.CheckAvailability();
            if (ARSession.state == ARSessionState.NeedsInstall) yield return ARSession.Install();
            if (ARSession.state == ARSessionState.Unsupported || ARSession.state == ARSessionState.NeedsInstall || ARSession.state == ARSessionState.None)
            {
                FallbackToDesk("Máy chưa sẵn sàng ARCore — mở bàn khảo cổ ảo.");
                yield break;
            }
            arRig = new GameObject("AR Session Rig");
            arRig.SetActive(false);
            arRig.transform.position = new Vector3(0f, 600f, 0f);
            arRig.AddComponent<ARSession>();
            var originGo = new GameObject("XR Origin");
            originGo.transform.SetParent(arRig.transform, false);
            var origin = originGo.AddComponent<XROrigin>();
            var offset = new GameObject("Camera Offset");
            offset.transform.SetParent(originGo.transform, false);
            origin.CameraFloorOffsetObject = offset;
            var camGo = new GameObject("AR Camera");
            camGo.transform.SetParent(offset.transform, false);
            Cam = camGo.AddComponent<Camera>();
            Cam.clearFlags = CameraClearFlags.SolidColor;
            Cam.backgroundColor = Color.black;
            Cam.nearClipPlane = 0.03f;
            Cam.farClipPlane = 60f;
            Cam.cullingMask = 1 << Layer;
            Cam.depth = 5;
            var cm = camGo.AddComponent<ARCameraManager>();
            cm.requestedLightEstimation = LightEstimation.AmbientIntensity;
            // (bản 9b) the real room's brightness lights the scene (Atmosphere uses it instead of the game world's night,
            // fog and underground darkness, which do not belong over the camera image)
            cm.frameReceived += a =>
            {
                if (a.lightEstimation.averageBrightness.HasValue)
                    LightEstimate = Mathf.Lerp(LightEstimate, Mathf.Clamp01(a.lightEstimation.averageBrightness.Value), 0.08f);
            };
            camGo.AddComponent<ARCameraBackground>();
            var pose = camGo.AddComponent<TrackedPoseDriver>();
            // ARCore reports the phone as a HandheldARInputDevice (devicePosition / deviceRotation), not as an XRHMD
            var posAction = new InputAction("Position", InputActionType.Value, "<XRHMD>/centerEyePosition", expectedControlType: "Vector3");
            posAction.AddBinding("<HandheldARInputDevice>/devicePosition");
            var rotAction = new InputAction("Rotation", InputActionType.Value, "<XRHMD>/centerEyeRotation", expectedControlType: "Quaternion");
            rotAction.AddBinding("<HandheldARInputDevice>/deviceRotation");
            pose.positionInput = new InputActionProperty(posAction);
            pose.rotationInput = new InputActionProperty(rotAction);
            origin.Camera = Cam;
            planes = originGo.AddComponent<ARPlaneManager>();
            planes.requestedDetectionMode = PlaneDetectionMode.Horizontal;
            raycaster = originGo.AddComponent<ARRaycastManager>();
            var keyGo = new GameObject("AR Key Light");
            keyGo.transform.SetParent(arRig.transform, false);
            keyGo.transform.rotation = Quaternion.Euler(52f, -30f, 0f);
            arKey = keyGo.AddComponent<Light>();
            arKey.type = LightType.Directional;
            arKey.intensity = 1.05f;
            arKey.color = new Color(1f, 0.95f, 0.88f);
            arKey.cullingMask = 1 << Layer;
            arKey.shadows = LightShadows.Soft;
            var stageGo = new GameObject("AR Stage");
            stageGo.transform.SetParent(arRig.transform, false);
            stageGo.SetActive(false);
            Stage = stageGo.transform;
            reticle = MakeReticle(arRig.transform);
            game.SetWorldCameraEnabled(false);
            arRig.SetActive(true);
            starting = null;
            if (scene.SkyMode)
            {
                // the sky needs no surface: it surrounds the phone from the first frame
                // round the phone itself (the rig sits 600 m above the world, so world zero would be far below it)
                PlaceStage(Cam.transform.position, Quaternion.identity, true);
                yield break;
            }
            SetStatus(scene.PlaceHint);
            // bản 8: never stuck on the camera view — the scene can be put in front of the phone at once (and is, after a
            // few seconds without a surface: dim rooms, plain floors and glossy tables often give ARCore no plane)
            AddButton("Đặt trước mặt", "find_fragment", PlaceInFront);
            AddButton("Dùng bàn khảo cổ", "desk", SwitchToDesk);
            AddButton("Thoát", "close", Close);
        }

        Transform MakeReticle(Transform parent)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Destroy(go.GetComponent<Collider>());
            go.name = "Placement Reticle";
            go.layer = Layer;
            go.transform.SetParent(parent, false);
            go.transform.localScale = Vector3.one * 0.3f;
            var mat = Resources.Load<Material>("FX/Reticle");
            if (mat != null) go.GetComponent<Renderer>().sharedMaterial = mat;
            go.SetActive(false);
            return go.transform;
        }

        void FallbackToDesk(string message)
        {
            starting = null;
            game.UI.Toast(message, 6f);
            StartDesk();
        }

        void PlaceStage(Vector3 pos, Quaternion rot, bool sky)
        {
            Stage.position = pos;
            // the scene faces the phone: its "south" (the reader's side) turns toward the camera
            Vector3 toCam = Cam != null ? Cam.transform.position - pos : Vector3.back;
            toCam.y = 0f;
            Stage.rotation = sky ? Quaternion.identity : Quaternion.LookRotation(toCam.sqrMagnitude > 1e-4f ? -toCam.normalized : Vector3.forward, Vector3.up);
            StageScale = scene.PhoneScale;
            Stage.localScale = Vector3.one * StageScale;
            Stage.gameObject.SetActive(true);
            if (reticle != null) reticle.gameObject.SetActive(false);
            Placed = true;
            ClearButtons();
            BeginScene();
        }

        /// <summary>Puts the scene about half a metre in front of the phone, a little below eye level, facing it (no surface
        /// needed). Also brings a placed scene back in front if it was lost from view.</summary>
        void PlaceInFront()
        {
            if (Cam == null || Stage == null) return;
            Vector3 f = Cam.transform.forward;
            f.y = 0f;
            if (f.sqrMagnitude < 1e-4f) f = Cam.transform.up;
            f.y = 0f;
            f = f.sqrMagnitude < 1e-4f ? Vector3.forward : f.normalized;
            Vector3 pos = Cam.transform.position + f * 0.6f + Vector3.down * 0.28f;
            if (Placed)
            {
                Stage.position = pos;
                Stage.rotation = Quaternion.LookRotation(-f, Vector3.up);
                return;
            }
            PlaceStage(pos, Quaternion.identity, false);
        }

        // ================================================================== desk (PC / editor stand-in)
        void StartDesk()
        {
            Mode = ArMode.Desk;
            deskRig = new GameObject("Desk Rig");
            var camGo = new GameObject("Desk Camera");
            camGo.transform.SetParent(deskRig.transform, false);
            Cam = camGo.AddComponent<Camera>();
            Cam.clearFlags = CameraClearFlags.Skybox;
            Cam.nearClipPlane = 0.03f;
            Cam.farClipPlane = 200f;
            Cam.fieldOfView = 50f;
            Cam.depth = 5;
            var stageGo = new GameObject("Desk Stage");
            stageGo.transform.SetParent(deskRig.transform, false);
            Stage = stageGo.transform;
            string anchor = scene.DeskAnchor;
            Vector3 at = game.Rig.Pos(anchor, game.Rig.FromBlender(200f, 0f, -39.2f));
            Vector3 cam = game.Rig.Pos("P_DeskCam", at + new Vector3(0f, 1.2f, -1.6f));
            Stage.position = at;
            Vector3 fwd = at - cam;
            fwd.y = 0f;
            Stage.rotation = Quaternion.LookRotation(fwd.sqrMagnitude > 1e-4f ? fwd.normalized : Vector3.forward, Vector3.up);
            StageScale = scene.DeskScale;
            Stage.localScale = Vector3.one * StageScale;
            pivot = pivotT = at + Vector3.up * scene.DeskPivotHeight * StageScale;
            Vector3 d = cam - pivot;
            dist = distT = Mathf.Clamp(scene.DeskDistance, 0.5f, 6f);
            yaw = yawT = Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
            pitch = pitchT = scene.DeskPitch;
            // a warm lamp over the desk (the tent is closed; the sun and the moon do not reach in)
            var lampGo = new GameObject("Desk Lamp");
            lampGo.transform.SetParent(deskRig.transform, false);
            lampGo.transform.position = game.Rig.Pos("P_DeskLantern", at + Vector3.up * 0.4f) + Vector3.up * 0.35f;
            deskLamp = lampGo.AddComponent<Light>();
            deskLamp.type = LightType.Point;
            deskLamp.range = 6f;
            deskLamp.intensity = 1.3f;
            deskLamp.color = new Color(1f, 0.78f, 0.5f);
            deskLamp.shadows = LightShadows.Soft;
            var fill = new GameObject("Desk Fill").AddComponent<Light>();
            fill.transform.SetParent(deskRig.transform, false);
            fill.transform.rotation = Quaternion.Euler(40f, yaw + 160f, 0f);
            fill.type = LightType.Directional;
            fill.intensity = 0.35f;
            fill.color = new Color(0.8f, 0.85f, 1f);
            fill.cullingMask = 1 << Layer;
            game.SetWorldCameraEnabled(false);
            if (scene.SkyMode) { Cam.clearFlags = CameraClearFlags.SolidColor; Cam.backgroundColor = Color.black; Cam.cullingMask = 1 << Layer; }
            Placed = true;
            ApplyDeskCamera(true);
            ClearButtons();
            BeginScene();
        }

        public Light DeskLamp { get { return deskLamp; } }

        /// <summary>Desk view: swing the camera round (smoothly) so it looks at the stage from the side `dir` points to.</summary>
        public void OrbitToward(Vector3 dir, float pitchDeg)
        {
            if (Mode != ArMode.Desk) return;
            dir.y = 0f;
            if (dir.sqrMagnitude < 1e-6f) return;
            dir.Normalize();
            float target = Mathf.Atan2(-dir.x, -dir.z) * Mathf.Rad2Deg;
            yawT = yaw + Mathf.DeltaAngle(yaw, target);
            pitchT = Mathf.Clamp(pitchDeg, 5f, 80f);
        }

        /// <summary>Desk view: glide the orbit centre to a point of the stage and come in to `distance` (round 5: the
        /// sand table's hidden basin was a speck in a wide shot of the tent).</summary>
        public void FocusOn(Vector3 worldPoint, float distance)
        {
            if (Mode != ArMode.Desk || scene == null) return;
            pivotT = worldPoint;
            distT = Mathf.Clamp(distance, scene.DeskMinDistance, scene.DeskMaxDistance);
        }

        void ApplyDeskCamera(bool instant)
        {
            float k = instant ? 1f : 1f - Mathf.Exp(-Time.unscaledDeltaTime * 10f);
            yaw = Mathf.LerpAngle(yaw, yawT, k);
            pitch = Mathf.Lerp(pitch, pitchT, k);
            dist = Mathf.Lerp(dist, distT, k);
            pivot = Vector3.Lerp(pivot, pivotT, instant ? 1f : 1f - Mathf.Exp(-Time.unscaledDeltaTime * 4f));
            if (scene != null && scene.SkyMode)
            {
                Cam.transform.position = Stage.position;
                Cam.transform.rotation = Quaternion.Euler(-pitch, yaw, 0f);
                return;
            }
            Quaternion q = Quaternion.Euler(pitch, yaw, 0f);
            Cam.transform.position = pivot + q * (Vector3.back * dist);
            Cam.transform.rotation = Quaternion.LookRotation(pivot - Cam.transform.position, Vector3.up);
        }

        void BeginScene()
        {
            scene.Begin(this, Stage);
            SetStatus(scene.StartHint(Mode));
            if (Mode == ArMode.Phone && !scene.SkyMode) AddButton("Đưa ra trước mặt", "find_fragment", PlaceInFront);
            AddButton("Thoát", "close", Close);
        }

        // ================================================================== frame
        void Update()
        {
            if (!IsOpen) return;
            // leaving always works, also while the camera starts or the planes are searched (Android Back = Escape)
            var kbEsc = Keyboard.current;
            var padB = Gamepad.current;
            if ((kbEsc != null && kbEsc.escapeKey.wasPressedThisFrame) || (padB != null && padB.buttonEast.wasPressedThisFrame)) { Close(); return; }
            ReadPointer();
            if (Mode == ArMode.Phone && arRig != null && !Placed && raycaster != null && Cam != null)
            {
                Vector2 c = new Vector2(Screen.width * 0.5f, Screen.height * 0.5f);
                bool hit = raycaster.Raycast(c, hits, TrackableType.PlaneWithinPolygon);
                if (reticle != null)
                {
                    reticle.gameObject.SetActive(hit);
                    if (hit)
                    {
                        reticle.position = hits[0].pose.position + Vector3.up * 0.003f;
                        reticle.rotation = Quaternion.LookRotation(Vector3.down, Vector3.forward);
                    }
                }
                // the scene appears by itself once the camera has held a surface steadily for a moment (a tap places it at once)
                planeSeen = hit ? planeSeen + Time.unscaledDeltaTime : 0f;
                searching += Time.unscaledDeltaTime;
                float left = GiveUpSeconds - searching;
                SetStatus(hit ? "Đã thấy mặt phẳng — giữ yên máy, " + scene.PlacedName + " sẽ hiện ra ở đây (hoặc chạm để đặt ngay)."
                              : scene.PlaceHint + (left > 0f ? "\nChưa thấy mặt phẳng: sau " + Mathf.CeilToInt(left) + " giây " + scene.PlacedName + " sẽ hiện ngay trước mặt." : ""));
                if (hit && (TapThisFrame || planeSeen >= AutoPlaceSeconds)) { planeSeen = 0f; PlaceStage(hits[0].pose.position, hits[0].pose.rotation, false); }
                else if (!hit && (searching >= GiveUpSeconds || TapThisFrame)) PlaceInFront();
                return;
            }
            if (!Placed || scene == null) return;
            bool consumed = false;
            if (TapThisFrame) consumed = scene.OnTap(PointerRay());
            if (dragging) consumed |= scene.OnDrag(PointerDelta, PointerRay());
            if (Mode == ArMode.Desk)
            {
                if (dragging && !consumed && !scene.LockOrbit)
                {
                    yawT += PointerDelta.x * 0.25f;
                    pitchT = Mathf.Clamp(pitchT - PointerDelta.y * 0.2f, scene.SkyMode ? -5f : 5f, scene.SkyMode ? 85f : 80f);
                }
                var mouse = Mouse.current;
                if (mouse != null)
                {
                    float sc = mouse.scroll.ReadValue().y;
                    if (Mathf.Abs(sc) > 0.01f && !scene.SkyMode) distT = Mathf.Clamp(distT * (sc > 0 ? 0.9f : 1.1f), scene.DeskMinDistance, scene.DeskMaxDistance);
                }
                var kb = Keyboard.current;
                if (kb != null && !scene.SkyMode)
                {
                    // (round 5) keys as well as the mouse: A/D or arrows orbit, W/S tilt, Q/E or -/= zoom
                    float dt = Time.unscaledDeltaTime;
                    if (!scene.LockOrbit)
                    {
                        if (kb.aKey.isPressed || kb.leftArrowKey.isPressed) yawT -= 70f * dt;
                        if (kb.dKey.isPressed || kb.rightArrowKey.isPressed) yawT += 70f * dt;
                        if (kb.wKey.isPressed || kb.upArrowKey.isPressed) pitchT = Mathf.Min(80f, pitchT + 45f * dt);
                        if (kb.sKey.isPressed || kb.downArrowKey.isPressed) pitchT = Mathf.Max(5f, pitchT - 45f * dt);
                    }
                    if (kb.eKey.isPressed || kb.equalsKey.isPressed || kb.numpadPlusKey.isPressed) distT = Mathf.Max(scene.DeskMinDistance, distT * (1f - 1.2f * dt));
                    if (kb.qKey.isPressed || kb.minusKey.isPressed || kb.numpadMinusKey.isPressed) distT = Mathf.Min(scene.DeskMaxDistance, distT * (1f + 1.2f * dt));
                }
                if (kb != null && scene.SkyMode)
                {
                    float dt = Time.unscaledDeltaTime;
                    if (kb.aKey.isPressed || kb.leftArrowKey.isPressed) yawT -= 60f * dt;
                    if (kb.dKey.isPressed || kb.rightArrowKey.isPressed) yawT += 60f * dt;
                    if (kb.wKey.isPressed || kb.upArrowKey.isPressed) pitchT = Mathf.Min(85f, pitchT + 40f * dt);
                    if (kb.sKey.isPressed || kb.downArrowKey.isPressed) pitchT = Mathf.Max(-5f, pitchT - 40f * dt);
                }
                var pad = Gamepad.current;
                if (pad != null)
                {
                    Vector2 rs = pad.rightStick.ReadValue();
                    if (rs.sqrMagnitude > 0.04f) { yawT += rs.x * 90f * Time.unscaledDeltaTime; pitchT = Mathf.Clamp(pitchT - rs.y * 60f * Time.unscaledDeltaTime, scene.SkyMode ? -5f : 5f, 85f); }
                }
                ApplyDeskCamera(false);
            }
            scene.Tick(Time.unscaledDeltaTime);
        }

        void ReadPointer()
        {
            PointerDelta = Vector2.zero;
            bool down = false;
            Vector2 pos = PointerPos;
            var ts = Touchscreen.current;
            if (ts != null && ts.primaryTouch.press.isPressed) { down = true; pos = ts.primaryTouch.position.ReadValue(); }
            else if (Mouse.current != null && Mouse.current.leftButton.isPressed) { down = true; pos = Mouse.current.position.ReadValue(); }
            else if (Mouse.current != null) pos = Mouse.current.position.ReadValue();
            TapThisFrame = false;
            bool overUi = OverUi(pos);
            if (down && !pressed && !overUi)
            {
                pressed = true;
                dragging = false;
                pDown = pLast = pos;
                pressTime = Time.unscaledTime;
            }
            else if (down && pressed)
            {
                PointerDelta = pos - pLast;
                pLast = pos;
                if ((pos - pDown).magnitude > 12f * Mathf.Max(1f, Screen.dpi / 160f)) dragging = true;
            }
            else if (!down && pressed)
            {
                pressed = false;
                if (!dragging && Time.unscaledTime - pressTime < 0.6f) TapThisFrame = true;
                dragging = false;
            }
            PointerPos = pos;
        }

        public bool TapThisFrame { get; private set; }

        readonly List<UnityEngine.EventSystems.RaycastResult> uiHits = new List<UnityEngine.EventSystems.RaycastResult>();

        /// <summary>True when the pointer is on a button, the slider or a card of the overlay (not on the scene).</summary>
        bool OverUi(Vector2 screen)
        {
            var es = UnityEngine.EventSystems.EventSystem.current;
            if (es == null) return screen.y < Screen.height * 0.17f || screen.y > Screen.height * 0.86f;
            var ped = new UnityEngine.EventSystems.PointerEventData(es) { position = screen };
            uiHits.Clear();
            es.RaycastAll(ped, uiHits);
            return uiHits.Count > 0;
        }

        /// <summary>Ray through the point where the current press started.</summary>
        public Ray PressRay()
        {
            if (Cam == null) return new Ray(Vector3.zero, Vector3.forward);
            return Cam.ScreenPointToRay(pDown);
        }

        public Ray PointerRay()
        {
            if (Cam == null) return new Ray(Vector3.zero, Vector3.forward);
            return Cam.ScreenPointToRay(PointerPos);
        }

        /// <summary>Ray through the screen centre (the viewfinder in the sky scene, look-to-read on phones).</summary>
        public Ray CentreRay()
        {
            if (Cam == null) return new Ray(Vector3.zero, Vector3.forward);
            return Cam.ViewportPointToRay(new Vector3(0.5f, 0.5f, 0f));
        }

        // ================================================================== overlay
        void BuildOverlay()
        {
            var go = new GameObject("AR Overlay");
            go.transform.SetParent(transform, false);
            go.layer = 5;
            canvas = go.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 30;
            var scaler = go.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080);
            scaler.matchWidthOrHeight = 0.6f;
            go.AddComponent<GraphicRaycaster>();
            group = go.AddComponent<CanvasGroup>();
            var root = (RectTransform)go.transform;
            var top = UIKit.Img(root, "ui_toast", Color.white, "Status");
            UIKit.Place(top.rectTransform, new Vector2(0.5f, 1), new Vector2(0, -26), new Vector2(1260, 132));
            title = UIKit.Label(top.transform, "", 30, UIKit.GoldText, TextAnchor.UpperCenter, UIKit.Title, "Title");
            UIKit.Stretch(title.rectTransform, 30, 0, 30, 12);
            status = UIKit.Label(top.transform, "", 25, UIKit.Cream, TextAnchor.LowerCenter, UIKit.Body, "Status");
            UIKit.Stretch(status.rectTransform, 30, 14, 30, 0);
            status.resizeTextForBestFit = true;
            status.resizeTextMaxSize = 25;
            status.resizeTextMinSize = 17;
            sub = UIKit.Label(root, "", 24, UIKit.Cream, TextAnchor.MiddleCenter, UIKit.Body, "Sub");
            UIKit.Place(sub.rectTransform, new Vector2(0.5f, 0), new Vector2(0, 200), new Vector2(1500, 60));
            crosshair = UIKit.Img(root, "ui_scan_frame", new Color(1, 1, 1, 0.45f), "Viewfinder");
            UIKit.Place(crosshair.rectTransform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(150, 150));
            ring = UIKit.Img(root, "ui_progress_ring", UIKit.GoldText, "Hold");
            ring.type = Image.Type.Filled;
            ring.fillMethod = Image.FillMethod.Radial360;
            ring.fillAmount = 0f;
            UIKit.Place(ring.rectTransform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(120, 120));
            buttonRow = UIKit.Rect("Buttons", root);
            UIKit.Place(buttonRow, new Vector2(0.5f, 0), new Vector2(0, 40), new Vector2(1700, 110));
            UIKit.HList(buttonRow, 18);
            sliderRow = UIKit.Rect("Slider", root);
            UIKit.Place(sliderRow, new Vector2(1, 0.5f), new Vector2(-40, 0), new Vector2(560, 90));
            slider = UIKit.Slider(sliderRow, "Xuyên đất", 0f, v => { if (sliderChanged != null) sliderChanged(v); });
            UIKit.Stretch((RectTransform)slider.transform.parent);
            sliderRow.gameObject.SetActive(false);
            go.SetActive(false);
        }

        /// <summary>Hides the AR overlay for a moment (the showcase photo is taken without buttons on it).</summary>
        public void SetOverlayVisible(bool on) { if (group != null) group.alpha = on ? 1f : 0f; }

        public void SetStatus(string text) { if (status != null) status.text = text ?? ""; }
        public void SetSub(string text) { if (sub != null) sub.text = text ?? ""; }
        public void SetHold(float k) { if (ring != null) { ring.fillAmount = Mathf.Clamp01(k); ring.enabled = k > 0.001f; } }
        public void ShowViewfinder(bool on) { if (crosshair != null) crosshair.enabled = on; }

        public Button AddButton(string label, string icon, UnityEngine.Events.UnityAction act)
        {
            Button b;
            if (buttons.TryGetValue(label, out b) && b != null) return b;
            b = UIKit.Button(buttonRow, label, label == "Thoát" ? Style.Ghost : Style.Secondary, act, icon, label);
            UIKit.Size(b, label.Length > 14 ? 380 : 300, 96);
            buttons[label] = b;
            if (label != "Thoát") b.transform.SetSiblingIndex(0);
            return b;
        }

        public void SetButton(string label, bool interactable, string newLabel = null)
        {
            Button b;
            if (!buttons.TryGetValue(label, out b) || b == null) return;
            b.interactable = interactable;
            if (newLabel != null) UIKit.SetLabel(b, newLabel);
        }

        public void RemoveButton(string label)
        {
            Button b;
            if (buttons.TryGetValue(label, out b) && b != null) Destroy(b.gameObject);
            buttons.Remove(label);
        }

        void ClearButtons()
        {
            foreach (var b in buttons.Values) if (b != null) Destroy(b.gameObject);
            buttons.Clear();
            SetHold(0f);
            ShowViewfinder(false);
            SetSub(null);
        }

        public void ShowSlider(string label, float value, System.Action<float> changed)
        {
            sliderChanged = null;
            sliderRow.gameObject.SetActive(label != null);
            if (label == null) return;
            var t = sliderRow.GetComponentInChildren<Text>();
            if (t != null) t.text = label;
            slider.value = value;
            sliderChanged = changed;
        }
    }
}
