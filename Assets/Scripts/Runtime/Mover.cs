// Ruins of Aster — animates one named part of World.fbx about/along the axis exported from Blender.
using UnityEngine;

namespace Aster
{
    public enum MoverKind { Hinge, Slide, Step, Spin }

    /// <summary>
    /// Hinge / Slide: Open(bool) / SetLevel(k) ease between closed (0) and k × the authored amount.
    /// Step: SetStep(k) turns to k × step angle (always continuing forward so a dial never spins back).
    /// Spin: continuous rotation at Speed degrees per second, or Turn(degrees, seconds) for one handwheel motion.
    /// Jiggle(): a short damped shake on top of the pose (a mechanism that refuses, a stone that grinds).
    /// </summary>
    public class Mover : MonoBehaviour
    {
        public MoverKind Kind { get; private set; }
        public float Amount { get; private set; }       // Unity degrees (hinge/step/spin) or metres (slide)
        public float Value { get; private set; }        // current angle / distance
        public float Target { get { return target; } }
        public bool Busy { get { return Mathf.Abs(Value - target) > 0.001f || turnLeft > 0f; } }
        public float Speed;                             // deg/s for continuous Spin
        public float Duration = 1.2f;                   // seconds for a full open/close or one step
        public bool Linear;                             // constant speed instead of the heavy ease (driven parts)
        public Vector3 AxisLocal { get { return axisLocal; } }

        Vector3 axisLocal = Vector3.up;
        Quaternion baseRot;
        Vector3 basePos;
        float target, from, t0, turnLeft, turnDeg, turnDur, turnTime, turnDone;
        float jigAmp, jigT, jigDur, jigFreq;
        int step;
        bool ready;

        public void Setup(MoverKind kind, Vector3 worldAxis, float amount)
        {
            Kind = kind;
            Amount = amount;
            Transform p = transform.parent;
            Vector3 a = p != null ? p.InverseTransformDirection(worldAxis) : worldAxis;
            axisLocal = a.sqrMagnitude > 1e-8f ? a.normalized : Vector3.up;
            if (!ready)
            {
                baseRot = transform.localRotation;
                basePos = transform.localPosition;
                ready = true;
            }
            if (kind == MoverKind.Step) Duration = 0.75f;
            if (kind == MoverKind.Slide) Duration = 1.6f;
        }

        public void Open(bool open, bool instant = false)
        {
            GoTo(open ? Amount : 0f, instant);
        }

        /// <summary>Eases to k × Amount (k may be fractional: a valve opened to notch 3 of 7, a weir board at notch 2).</summary>
        public void SetLevel(float k, bool instant = false)
        {
            GoTo(Amount * k, instant);
        }

        public bool IsOpen { get { return Mathf.Abs(target) > 0.0001f; } }

        public void SetStep(int k, bool instant = false)
        {
            if (Kind != MoverKind.Step) { SetLevel(k, instant); return; }
            if (instant)
            {
                step = k;
                GoTo(k * Amount, true);
                return;
            }
            int period = Mathf.Max(1, Mathf.RoundToInt(360f / Mathf.Max(1f, Mathf.Abs(Amount))));
            int delta = ((k - step) % period + period) % period;
            step += delta;
            GoTo(step * Amount, false);
        }

        public void GoTo(float value, bool instant)
        {
            from = Value;
            target = value;
            t0 = Time.time;
            if (instant)
            {
                Value = target;
                from = target;
                Apply();
            }
        }

        /// <summary>One-off rotation (handwheels): turns by 'degrees' over 'seconds', easing in and out like a hand putting
        /// weight on the wheel (a turn already running is finished first).</summary>
        public void Turn(float degrees, float seconds)
        {
            if (turnLeft > 0f) Value = Mathf.Repeat(Value + turnDeg * (1f - turnDone), 360f);
            turnDeg = degrees;
            turnDur = Mathf.Max(0.05f, seconds);
            turnTime = 0f;
            turnDone = 0f;
            turnLeft = Mathf.Abs(degrees);
        }

        /// <summary>Damped shake around the current pose: amplitude in degrees (or metres for slides).</summary>
        public void Jiggle(float amplitude, float seconds = 0.45f, float frequency = 18f)
        {
            jigAmp = amplitude;
            jigDur = Mathf.Max(0.05f, seconds);
            jigFreq = frequency;
            jigT = 0f;
        }

        void Update()
        {
            if (!ready) return;
            bool changed = false;
            float dt = Time.deltaTime;
            if (Kind == MoverKind.Spin)
            {
                if (Mathf.Abs(Speed) > 0.001f)
                {
                    Value = Mathf.Repeat(Value + Speed * dt, 360f);
                    changed = true;
                }
                if (turnLeft > 0f)
                {
                    turnTime += dt;
                    float k = Mathf.Clamp01(turnTime / turnDur);
                    float e = k * k * k * (k * (k * 6f - 15f) + 10f);          // smootherstep: no jolt at start or end
                    Value = Mathf.Repeat(Value + turnDeg * (e - turnDone), 360f);
                    turnDone = e;
                    turnLeft = k >= 1f ? 0f : Mathf.Abs(turnDeg) * (1f - e);
                    changed = true;
                }
            }
            else if (Mathf.Abs(Value - target) > 1e-5f)
            {
                float span = Mathf.Max(0.0001f, Mathf.Abs(Amount));
                float dur = Duration * Mathf.Clamp(Mathf.Abs(target - from) / span, 0.35f, 3f);
                float k = Mathf.Clamp01((Time.time - t0) / Mathf.Max(0.05f, dur));
                // ease in-out with a soft settle (heavy stone / bronze feel); driven parts move at constant speed
                float e = Linear ? k : k < 0.5f ? 4f * k * k * k : 1f - Mathf.Pow(-2f * k + 2f, 3f) / 2f;
                Value = Mathf.LerpUnclamped(from, target, e);
                if (k >= 1f) Value = target;
                changed = true;
            }
            if (jigDur > 0f)
            {
                jigT += dt;
                if (jigT >= jigDur) jigDur = 0f;
                changed = true;
            }
            if (changed) Apply();
        }

        void Apply()
        {
            float v = Value;
            if (jigDur > 0f)
            {
                float k = jigT / jigDur;
                v += jigAmp * Mathf.Sin(jigT * jigFreq * 6.2832f) * (1f - k) * (1f - k);
            }
            if (Kind == MoverKind.Slide)
                transform.localPosition = basePos + axisLocal * v;
            else
                transform.localRotation = Quaternion.AngleAxis(v, axisLocal) * baseRot;
        }
    }
}
