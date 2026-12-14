using BalanceControl.Core.Protocol;
using Windows.Gaming.Input;

namespace BalanceControl.App.Services;

public readonly record struct GamepadReading(bool Connected, DriveIntent Intent, bool StopPressed, bool StartPressed = false);

/// <summary>
/// Optional Xbox controller (Windows.Gaming.Input). Left stick or D-pad drive, B is stop, A is start on
/// robots that have one. The robots know fixed speeds only, so the stick is a switch in eight directions:
/// a dead zone in the middle, on beyond 0.6 and off again below 0.4 (<see cref="StickShaper"/>).
/// </summary>
public sealed class GamepadService
{
    private readonly StickShaper _stick = new();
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
            var stick = _stick.Update(r.LeftThumbstickX, r.LeftThumbstickY);
            var pad = DriveIntent.From(
                r.Buttons.HasFlag(GamepadButtons.DPadUp), r.Buttons.HasFlag(GamepadButtons.DPadDown),
                r.Buttons.HasFlag(GamepadButtons.DPadLeft), r.Buttons.HasFlag(GamepadButtons.DPadRight));
            return new GamepadReading(true, stick.Combine(pad), r.Buttons.HasFlag(GamepadButtons.B), r.Buttons.HasFlag(GamepadButtons.A));
        }
        catch (Exception)
        {
            // No game input support on this PC: keyboard and pad still work.
            _available = false;
            return default;
        }
    }
}
