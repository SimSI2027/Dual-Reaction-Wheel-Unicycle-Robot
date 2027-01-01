using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The owner's additions to flight 13 (2027-01-01): "No run starts unless the robot has confirmed the fence. If it ever leaves the landing by its own count, or I
/// say it did, the day stops there until you know why." The fence itself is the firmware's (3.8.0). The app sends nothing new for these two rules: it waits, before
/// a block's first move, until the robot has answered each of the landing's four sides (note 35; asked up to five times), and it holds the robot's own place
/// (note 6, once a second) against what was confirmed. Either one failing ends the run and the flight.
/// </summary>
public sealed partial class SafetyController
{
    private readonly int?[] _landing = new int?[4]; // cm ahead, behind, to the left, to the right, as the robot confirmed them in this run
    private string? _fenceMissing;                  // the side the robot did not confirm

    /// <summary>The dial's number if the step tells a side of the landing; null for a rule and for "every rule as built".</summary>
    private static int? SideOfLanding(PatternStep step) =>
        step.Amount >> 8 is var which && which >= UnicycleFrameCodec.DialAhead && which < UnicycleFrameCodec.DialAhead + 4 ? which : null;

    private void ForgetLandingLocked()
    {
        Array.Clear(_landing);
        _fenceMissing = null;
    }

    private (string Title, string Why)? FenceFailedLocked(TelemetrySnapshot snapshot)
    {
        if (_fenceMissing is { } side)
        {
            return ("The robot did not confirm the fence", $"It was asked {LabSendsMost} times for {side} and did not say that it took it.");
        }

        if (_landing is not [{ } ahead, { } behind, { } left, { } right] || snapshot.Home is not { Ahead: { } x, Left: { } y })
        {
            return null;
        }

        var (cmAhead, cmLeft) = (x * 100, y * 100);
        return cmAhead > ahead || cmAhead < -behind || cmLeft > left || cmLeft < -right
            ? ("It left the landing", string.Create(CultureInfo.InvariantCulture,
                $"By its own count it is {cmAhead:0} cm ahead of its start and {cmLeft:0} cm to the left; the landing is {ahead} ahead, {behind} behind, {left} left, {right} right."))
            : null;
    }
}
