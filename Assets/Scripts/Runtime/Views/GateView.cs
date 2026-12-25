// Ruins of Aster — the outer gate (I-3): three symbol drums, the release lever, the bolt and the double doors.
using System.Collections.Generic;
using Aster.Core;
using UnityEngine;

namespace Aster
{
    public class GateView : View
    {
        public override void Sync(ExpeditionState s, bool instant)
        {
            for (int i = 0; i < 3; i++) Step("A_DialDrum" + i, FaceFor(s.dials[i]), instant);
            Open("A_GateBolt", s.gateOpen, instant);
            Open("A_GateDoorL", s.gateOpen, instant);
            Open("A_GateDoorR", s.gateOpen, instant);
            Open("I_GateLever_Arm", s.gateOpen, instant);
        }

        /// <summary>The drum is modelled with the ancient mark (value 4) facing out; symbol v sits on face v + 1.</summary>
        public static int FaceFor(int dialValue) { return (dialValue + 1) % 5; }

        public void TurnDial(int i, int value)
        {
            Step("A_DialDrum" + i, FaceFor(value), false);
            sound.PlayAt("stone_rotate", P("A_DialDrum" + i), 0.9f, Random.Range(0.95f, 1.05f));
            Later(0.7f, () => sound.PlayAt("stone_click", P("A_DialDrum" + i), 0.6f, Random.Range(0.95f, 1.05f)));
        }

        /// <summary>Lever pulled with the wrong combination: the arm drops and springs back; the drums that are right click
        /// home, the others shudder (the number of clicks is the feedback, never which ones).</summary>
        public void WrongPull(int matches, bool lockedOut)
        {
            Throw("I_GateLever_Arm", "I_GateLever", 0.6f);
            Later(0.25f, () =>
            {
                for (int i = 0; i < 3; i++)
                {
                    var m = M("A_DialDrum" + i);
                    if (m != null) m.Jiggle(4f, 0.4f, 14f);
                }
                for (int k = 0; k < matches; k++) { int kk = k; Later(0.12f * kk, () => sound.PlayAt("stone_click", P("I_Dial1"), 0.8f, 1.1f + 0.05f * kk)); }
                sound.PlayAt("fail_soft", P("I_Dial1"), 0.8f);
                if (lockedOut) Later(0.5f, () => sound.PlayAt("pins_lock", P("I_Dial1"), 1f, 0.8f));
            });
        }

        public void Jammed()
        {
            for (int i = 0; i < 3; i++) { var m = M("A_DialDrum" + i); if (m != null) m.Jiggle(1.5f, 0.3f, 22f); }
            sound.PlayAt("pins_lock", P("I_Dial1"), 0.6f, 0.9f);
        }

        /// <summary>Correct combination: lever, pins, bolt, then doors. Returns the cinematic shots.</summary>
        public List<Shot> OpenSequence()
        {
            var shots = new List<Shot>();
            Vector3 doors = (P("A_GateDoorL") + P("A_GateDoorR")) * 0.5f;
            Throw("I_GateLever_Arm", "I_GateLever");
            shots.Add(new Shot(B(2.2f, -25.6f, 1.9f), doors + Vector3.up * 1.6f, 1.4f, 0.8f, () =>
            {
                sound.PlayAt("pins_lock", P("I_Dial1"), 0.9f);
                Open("A_GateBolt", true, false, 1.2f);
                sound.PlayAt("bolt_release", P("A_GateBolt"), 0.95f);
            }));
            shots.Add(new Shot(B(0.6f, -23.4f, 1.8f), B(0f, -14f, 1.9f), 1.0f, 3.8f, () =>
            {
                Open("A_GateDoorL", true, false, 3.8f);
                Open("A_GateDoorR", true, false, 4.0f);
                sound.PlayAt("gate_open", doors, 1f);
                sound.Stinger("stinger_discovery", 0.75f);
            }));
            return shots;
        }
    }
}
