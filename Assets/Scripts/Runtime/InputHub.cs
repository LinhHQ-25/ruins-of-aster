// Ruins of Aster — one place that reads keyboard/mouse, gamepad and the on-screen touch controls (Input System only).
using UnityEngine;
using UnityEngine.InputSystem;

namespace Aster
{
    public static class InputHub
    {
        // continuous
        public static Vector2 Move;          // -1..1
        public static Vector2 Look;          // degrees this frame (already scaled by sensitivity)
        public static bool Sprint;
        public static bool Crank;            // held: wind the dynamo of the flashlight
        // one-frame presses
        public static bool Interact, Inventory, Journal, Map, Dictionary, Hint, Pause, Flashlight, Lens, Back, Skip;

        // touch controls write here every frame
        public static Vector2 TouchMove;
        public static Vector2 TouchLookPixels;
        static bool touchInteract, touchFlash, touchLens;
        public static bool TouchCrank;       // held by the on-screen crank button
        public static bool TouchActive;      // touch UI shown (mobile, or a touch happened)

        public static float Sensitivity = 1f;
        public static bool InvertY;
        public static bool LastWasGamepad;

        public static void PressTouchInteract() { touchInteract = true; }
        public static void PressTouchFlashlight() { touchFlash = true; }
        public static void PressTouchLens() { touchLens = true; }

        /// <summary>Call once per frame (from Expedition.Update) before anyone reads the values.</summary>
        public static void Poll(bool gameplay)
        {
            Move = Vector2.zero;
            Look = Vector2.zero;
            Sprint = Crank = false;
            Interact = Inventory = Journal = Map = Dictionary = Hint = Pause = Flashlight = Lens = Back = Skip = false;

            var kb = Keyboard.current;
            var mouse = Mouse.current;
            var pad = Gamepad.current;
            float dt = Time.unscaledDeltaTime;

            if (kb != null)
            {
                Vector2 m = Vector2.zero;
                if (kb.wKey.isPressed || kb.upArrowKey.isPressed) m.y += 1;
                if (kb.sKey.isPressed || kb.downArrowKey.isPressed) m.y -= 1;
                if (kb.dKey.isPressed || kb.rightArrowKey.isPressed) m.x += 1;
                if (kb.aKey.isPressed || kb.leftArrowKey.isPressed) m.x -= 1;
                Move += m;
                Sprint |= kb.leftShiftKey.isPressed || kb.rightShiftKey.isPressed;
                Crank |= kb.rKey.isPressed;
                Interact |= kb.eKey.wasPressedThisFrame;
                Inventory |= kb.tabKey.wasPressedThisFrame || kb.iKey.wasPressedThisFrame;
                Journal |= kb.jKey.wasPressedThisFrame;
                Map |= kb.mKey.wasPressedThisFrame;
                Dictionary |= kb.kKey.wasPressedThisFrame;
                Hint |= kb.hKey.wasPressedThisFrame;
                Flashlight |= kb.lKey.wasPressedThisFrame || kb.fKey.wasPressedThisFrame;
                Lens |= kb.qKey.wasPressedThisFrame;
                Pause |= kb.escapeKey.wasPressedThisFrame || kb.pKey.wasPressedThisFrame;
                Back |= kb.escapeKey.wasPressedThisFrame || kb.backspaceKey.wasPressedThisFrame;
                Skip |= kb.spaceKey.wasPressedThisFrame || kb.escapeKey.wasPressedThisFrame || kb.enterKey.wasPressedThisFrame;
                if (kb.anyKey.wasPressedThisFrame) LastWasGamepad = false;
            }
            if (mouse != null)
            {
                if (Cursor.lockState == CursorLockMode.Locked)
                    Look += mouse.delta.ReadValue() * 0.085f;
                Skip |= mouse.leftButton.wasPressedThisFrame;
                if (Cursor.lockState == CursorLockMode.Locked)
                {
                    Interact |= mouse.leftButton.wasPressedThisFrame;
                    Lens |= mouse.middleButton.wasPressedThisFrame;
                    Crank |= mouse.rightButton.isPressed;
                }
            }
            if (pad != null)
            {
                Vector2 ls = pad.leftStick.ReadValue();
                Vector2 rs = pad.rightStick.ReadValue();
                if (ls.sqrMagnitude > 0.02f || rs.sqrMagnitude > 0.02f || pad.buttonSouth.wasPressedThisFrame) LastWasGamepad = true;
                Move += Deadzone(ls);
                Vector2 r = Deadzone(rs);
                Look += new Vector2(r.x * Mathf.Abs(r.x), r.y * Mathf.Abs(r.y)) * 150f * dt;
                Sprint |= pad.leftStickButton.isPressed || pad.leftTrigger.ReadValue() > 0.5f;
                Crank |= pad.leftShoulder.isPressed;
                Interact |= pad.buttonSouth.wasPressedThisFrame;
                Inventory |= pad.buttonNorth.wasPressedThisFrame;
                Journal |= pad.selectButton.wasPressedThisFrame;
                Map |= pad.dpad.down.wasPressedThisFrame;
                Dictionary |= pad.dpad.left.wasPressedThisFrame;
                Hint |= pad.buttonWest.wasPressedThisFrame;
                Flashlight |= pad.rightShoulder.wasPressedThisFrame;
                Lens |= pad.dpad.up.wasPressedThisFrame || pad.rightTrigger.wasPressedThisFrame;
                Pause |= pad.startButton.wasPressedThisFrame;
                Back |= pad.buttonEast.wasPressedThisFrame;
                Skip |= pad.buttonSouth.wasPressedThisFrame || pad.startButton.wasPressedThisFrame;
            }
            // touch (on-screen controls)
            Move += TouchMove;
            Look += TouchLookPixels * 0.16f * (160f / Mathf.Max(120f, Screen.dpi > 0 ? Screen.dpi : 160f));
            TouchLookPixels = Vector2.zero;
            Interact |= touchInteract;
            Flashlight |= touchFlash;
            Lens |= touchLens;
            Crank |= TouchCrank;
            touchInteract = touchFlash = touchLens = false;
            if (Touchscreen.current != null && Touchscreen.current.primaryTouch.press.wasPressedThisFrame)
            {
                TouchActive = true;
                Skip = true;
            }

            if (Move.sqrMagnitude > 1f) Move.Normalize();
            Look *= Sensitivity;
            if (InvertY) Look.y = -Look.y;
            if (!gameplay)
            {
                Move = Vector2.zero;
                Look = Vector2.zero;
                Crank = false;
            }
        }

        static Vector2 Deadzone(Vector2 v)
        {
            float m = v.magnitude;
            if (m < 0.15f) return Vector2.zero;
            return v / m * Mathf.InverseLerp(0.15f, 1f, Mathf.Min(1f, m));
        }
    }
}
