using UnityEngine;
using UnityEngine.InputSystem;

namespace Vigilante8.Gameplay
{
    [RequireComponent(typeof(VehicleDrive))]
    public sealed class PlayerVehicleInput : MonoBehaviour
    {
        private VehicleDrive vehicle;
        private void Awake() => vehicle = GetComponent<VehicleDrive>();

        private void Update()
        {
            if (!vehicle.IsAlive || Time.timeScale <= 0f) return;
            float gas = 0f, steer = 0f, brake = 0f;
            bool fire = false;
            var rack = vehicle.Armament;
            Keyboard keyboard = Keyboard.current;
            if (rack != null)
            {
                var pad = Gamepad.current;
                var mouse = Mouse.current;
                if (keyboard?.qKey.wasPressedThisFrame == true || pad?.dpad.left.wasPressedThisFrame == true ||
                    mouse?.scroll.ReadValue().y > 0f) rack.Cycle(-1);
                else if (keyboard?.eKey.wasPressedThisFrame == true || pad?.dpad.right.wasPressedThisFrame == true ||
                    mouse?.scroll.ReadValue().y < 0f) rack.Cycle(1);
                if (keyboard?.leftCtrlKey.isPressed == true || mouse?.leftButton.isPressed == true ||
                    pad?.leftShoulder.isPressed == true) rack.FireSelected();
            }
            if (keyboard != null)
            {
                if (keyboard.wKey.isPressed || keyboard.upArrowKey.isPressed) gas += 1f;
                if (keyboard.sKey.isPressed || keyboard.downArrowKey.isPressed) gas -= 1f;
                if (keyboard.aKey.isPressed || keyboard.leftArrowKey.isPressed) steer -= 1f;
                if (keyboard.dKey.isPressed || keyboard.rightArrowKey.isPressed) steer += 1f;
                brake = keyboard.leftShiftKey.isPressed ? 1f : 0f;
                fire = keyboard.spaceKey.isPressed;
#if UNITY_EDITOR
                // Legacy launch diagnostics cannot bypass the live pickup inventory.
                if (rack == null && keyboard.eKey.wasPressedThisFrame)
                    GetComponent<OriginalBastionRocketLauncher>()?.TryLaunch();
                if (rack == null && keyboard.qKey.wasPressedThisFrame)
                    GetComponent<OriginalMissileSourceLauncher>()?.TryLaunch();
                if (rack == null && keyboard.rKey.wasPressedThisFrame)
                    GetComponent<OriginalMineSourceLauncher>()?.TryDeploy();
                if (rack == null && keyboard.tKey.wasPressedThisFrame)
                    GetComponent<OriginalMineSourceLauncher>()?.TryDeployVariant(
                        OriginalSpecialMineSourceBehavior.SourceVariant.Bearhug);
                if (rack == null && keyboard.gKey.wasPressedThisFrame)
                    GetComponent<OriginalMineSourceLauncher>()?.TryDeployVariant(
                        OriginalSpecialMineSourceBehavior.SourceVariant.Hovermine);
                if (rack == null && keyboard.vKey.wasPressedThisFrame)
                    GetComponent<OriginalMineSourceLauncher>()?.TryDeployVariant(
                        OriginalSpecialMineSourceBehavior.SourceVariant.CactusPatch);
                if (rack == null && keyboard.yKey.wasPressedThisFrame)
                    GetComponent<OriginalRoadRunnerSourceLauncher>()?.TryLaunch();
                if (rack == null && keyboard.hKey.wasPressedThisFrame)
                    GetComponent<OriginalMissileSourceLauncher>()?.TryLaunchHalo();
#endif
            }

            Gamepad gamepad = Gamepad.current;
            if (gamepad != null)
            {
                float stick = gamepad.leftStick.ReadValue().x;
                if (Mathf.Abs(stick) > 0.15f) steer = stick;
                float triggers = gamepad.rightTrigger.ReadValue() -
                                 gamepad.leftTrigger.ReadValue();
                if (Mathf.Abs(triggers) > 0.1f) gas = triggers;
                brake = Mathf.Max(brake, gamepad.buttonSouth.isPressed ? 1f : 0f);
                fire |= gamepad.rightShoulder.isPressed;
#if UNITY_EDITOR
                if (rack == null && gamepad.leftShoulder.wasPressedThisFrame)
                    GetComponent<OriginalBastionRocketLauncher>()?.TryLaunch();
                if (rack == null && gamepad.dpad.up.wasPressedThisFrame)
                    GetComponent<OriginalMissileSourceLauncher>()?.TryLaunch();
                if (rack == null && gamepad.dpad.down.wasPressedThisFrame)
                    GetComponent<OriginalMineSourceLauncher>()?.TryDeploy();
                if (rack == null && gamepad.buttonWest.wasPressedThisFrame)
                    GetComponent<OriginalRoadRunnerSourceLauncher>()?.TryLaunch();
                if (rack == null && gamepad.dpad.right.wasPressedThisFrame)
                    GetComponent<OriginalMissileSourceLauncher>()?.TryLaunchHalo();
#endif
            }
            vehicle.SetControls(gas, steer, brake, fire);
        }
    }
}
