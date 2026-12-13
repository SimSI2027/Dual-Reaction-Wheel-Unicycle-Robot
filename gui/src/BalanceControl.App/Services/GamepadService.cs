using BalanceControl.Core.Protocol;
using Windows.Gaming.Input;

namespace BalanceControl.App.Services;

public readonly record struct GamepadReading(bool Connected, DriveIntent Intent, bool StopPressed, bool StartPressed = false);

/// <summary>
/// Optional Xbox controller (Windows.Gaming.Input). Left stick or D-pad drive (thresholded, the
/// bike only has fixed speed and steering), B is stop, A is start on robots that have one.
/// </summary>
public sealed class GamepadService
{
    private const double Threshold = 0.6;
    private bool _available = true;

    public GamepadReading Poll()
    {
        if (!_available)
        {
            return default;
        }

        try
        {
            var pads = Gamepad.Gamepads;
            if (pads.Count == 0)
            {
                return default;
            }

            var r = pads[0].GetCurrentReading();
            var forward = r.LeftThumbstickY > Threshold || r.Buttons.HasFlag(GamepadButtons.DPadUp);
            var back = r.LeftThumbstickY < -Threshold || r.Buttons.HasFlag(GamepadButtons.DPadDown);
            var left = r.LeftThumbstickX < -Threshold || r.Buttons.HasFlag(GamepadButtons.DPadLeft);
            var right = r.LeftThumbstickX > Threshold || r.Buttons.HasFlag(GamepadButtons.DPadRight);
            return new GamepadReading(true, DriveIntent.From(forward, back, left, right), r.Buttons.HasFlag(GamepadButtons.B), r.Buttons.HasFlag(GamepadButtons.A));
        }
        catch (Exception)
        {
            // No game input support on this PC: keyboard and pad still work.
            _available = false;
            return default;
        }
    }
}
