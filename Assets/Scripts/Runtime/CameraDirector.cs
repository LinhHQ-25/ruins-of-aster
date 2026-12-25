// Ruins of Aster — menu camera, short skippable cinematic shots after key events, and the ending shot.
using System;
using System.Collections.Generic;
using UnityEngine;

namespace Aster
{
    public struct Shot
    {
        public Vector3 pos, look;
        public float hold;         // seconds the shot stays after arriving
        public float travel;       // seconds to move from the previous pose
        public Action onArrive;
        public Shot(Vector3 pos, Vector3 look, float travel, float hold, Action onArrive = null)
        {
            this.pos = pos; this.look = look; this.travel = travel; this.hold = hold; this.onArrive = onArrive;
        }
    }

    public class CameraDirector : MonoBehaviour
    {
        public enum Mode { Player, Menu, Cinematic }
        public Mode Current { get; private set; }
        public bool Skippable { get; private set; }
        Camera cam;
        Transform home;
        Vector3 menuPos, menuLook;
        readonly Queue<Shot> queue = new Queue<Shot>();
        Shot active;
        bool hasActive, arrived;
        Vector3 fromPos;
        Quaternion fromRot;
        float t;
        Action onDone;
        float returnT = -1f;
        float push;
        Vector3 retFromPos;
        Quaternion retFromRot;

        public void Init(Camera camera, Transform playerHead, Vector3 menuPosition, Vector3 menuLookAt)
        {
            cam = camera;
            home = playerHead;
            menuPos = menuPosition;
            menuLook = menuLookAt;
        }

        public void EnterMenu()
        {
            Current = Mode.Menu;
            queue.Clear();
            hasActive = false;
            onDone = null;
            returnT = -1f;
            cam.transform.SetParent(null, true);
            cam.transform.position = menuPos;
            cam.transform.rotation = Quaternion.LookRotation(menuLook - menuPos);
        }

        public void EnterPlayer(bool smooth)
        {
            queue.Clear();
            hasActive = false;
            Current = Mode.Player;
            if (smooth)
            {
                retFromPos = cam.transform.position;
                retFromRot = cam.transform.rotation;
                returnT = 0f;
            }
            else returnT = -1f;
            cam.transform.SetParent(home, true);
            if (!smooth)
            {
                cam.transform.localPosition = Vector3.zero;
                cam.transform.localRotation = Quaternion.identity;
            }
        }

        public void PlayShots(IList<Shot> shots, Action done, bool skippable = true)
        {
            if (shots == null || shots.Count == 0) { if (done != null) done(); return; }
            if (Current == Mode.Cinematic && hasActive)
            {
                // already filming: the new shots follow the current ones and both endings run, in order, at the end
                foreach (var sh in shots) queue.Enqueue(sh);
                var first = onDone;
                onDone = () => { if (first != null) first(); if (done != null) done(); };
                Skippable = Skippable && skippable;
                return;
            }
            queue.Clear();
            foreach (var s in shots) queue.Enqueue(s);
            onDone = done;
            Skippable = skippable;
            Current = Mode.Cinematic;
            returnT = -1f;
            cam.transform.SetParent(null, true);
            NextShot();
        }

        void NextShot()
        {
            if (queue.Count == 0)
            {
                hasActive = false;
                var d = onDone;
                onDone = null;
                EnterPlayer(true);
                if (d != null) d();
                return;
            }
            active = queue.Dequeue();
            hasActive = true;
            arrived = false;
            fromPos = cam.transform.position;
            fromRot = cam.transform.rotation;
            t = 0f;
        }

        /// <summary>Jumps to the end of the sequence; every pending onArrive still runs so world state stays consistent.</summary>
        public void Skip()
        {
            if (Current != Mode.Cinematic || !Skippable) return;
            if (hasActive && !arrived && active.onArrive != null) active.onArrive();
            while (queue.Count > 0)
            {
                var s = queue.Dequeue();
                if (s.onArrive != null) s.onArrive();
            }
            hasActive = false;
            NextShot();
        }

        void LateUpdate()
        {
            if (cam == null) return;
            float dt = Time.unscaledDeltaTime;
            if (Current == Mode.Menu)
            {
                float k = Time.unscaledTime * 0.05f;
                Vector3 p = menuPos + new Vector3(Mathf.Sin(k) * 0.35f, Mathf.Sin(k * 1.7f) * 0.06f, Mathf.Cos(k * 0.8f) * 0.25f);
                cam.transform.position = p;
                cam.transform.rotation = Quaternion.Slerp(cam.transform.rotation, Quaternion.LookRotation(menuLook - p), dt * 2f);
            }
            else if (Current == Mode.Cinematic && hasActive)
            {
                t += dt;
                float k = active.travel <= 0f ? 1f : Mathf.Clamp01(t / active.travel);
                float e = k * k * k * (k * (6f * k - 15f) + 10f);          // smootherstep: no velocity jump at either end
                Vector3 p = Vector3.Lerp(fromPos, active.pos, e);
                // move the point of interest instead of slerping orientations: the camera sweeps on a gentle arc
                float d = Mathf.Max(1f, Vector3.Distance(active.pos, active.look));
                Vector3 fromLook = fromPos + fromRot * Vector3.forward * d;
                Vector3 look = Vector3.Lerp(fromLook, active.look, e);
                if (arrived)
                {
                    // slow push-in while holding, easing in so the shot never starts with a jolt
                    float hk = Mathf.Clamp01((t - active.travel) / 1.5f);
                    push += dt * 0.08f * hk * hk * (3f - 2f * hk);
                    p += (active.look - active.pos).normalized * push;
                }
                cam.transform.position = p;
                if ((look - p).sqrMagnitude > 1e-6f) cam.transform.rotation = Quaternion.LookRotation(look - p);
                if (k >= 1f && !arrived)
                {
                    arrived = true;
                    push = 0f;
                    if (active.onArrive != null) active.onArrive();
                }
                if (arrived && t >= active.travel + active.hold) NextShot();
            }
            else if (Current == Mode.Player && returnT >= 0f)
            {
                returnT += dt / 0.9f;
                float r = Mathf.Clamp01(returnT);
                float e = r * r * r * (r * (6f * r - 15f) + 10f);
                cam.transform.position = Vector3.Lerp(retFromPos, home.position, e);
                cam.transform.rotation = Quaternion.Slerp(retFromRot, home.rotation, e);
                if (returnT >= 1f)
                {
                    returnT = -1f;
                    cam.transform.localPosition = Vector3.zero;
                    cam.transform.localRotation = Quaternion.identity;
                }
            }
        }

        public bool Busy { get { return Current == Mode.Cinematic || returnT >= 0f; } }
    }
}
