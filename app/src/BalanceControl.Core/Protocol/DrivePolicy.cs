using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Protocol;

/// <summary>
/// Which speeds may be sent. By default only the device's verified speed (for the bike 6.00, the
/// frames listed in protocol/candidates.yaml). Unverified speeds, from the device's lowest
/// selectable speed up to a limit within its cap, need the owner's approval and are switched on in
/// Settings. Steering is always centred or the device's steering amount.
/// </summary>
public sealed record DrivePolicy
{
    public static DrivePolicy Default { get; } = new();

    /// <summary>False (default): only the verified speed is sent, whatever the speed setting says.</summary>
    public bool AllowUnverifiedSpeeds { get; init; }

    /// <summary>Highest selectable speed, hundredths; clamped to the device's range.</summary>
    public int SpeedLimit { get; init; } = 600;

    /// <summary>Requested speed, hundredths; snapped to an allowed value.</summary>
    public int Speed { get; init; } = 600;

    public int EffectiveLimit(DeviceCaps caps) => AllowUnverifiedSpeeds
        ? Snap(Math.Clamp(SpeedLimit, caps.MinSelectableSpeed, caps.MaxSpeed), caps)
        : caps.VerifiedSpeed;

    public int EffectiveSpeed(DeviceCaps caps) => AllowUnverifiedSpeeds
        ? Snap(Math.Clamp(Speed, caps.MinSelectableSpeed, EffectiveLimit(caps)), caps)
        : caps.VerifiedSpeed;

    public IReadOnlyList<int> AllowedSpeeds(DeviceCaps caps)
    {
        if (!AllowUnverifiedSpeeds)
        {
            return [caps.VerifiedSpeed];
        }

        var speeds = new List<int>();
        for (var s = caps.MinSelectableSpeed; s <= EffectiveLimit(caps); s += caps.SpeedStep)
        {
            speeds.Add(s);
        }

        return speeds;
    }

    /// <summary>The command for an intent under this policy. Always within the device's caps.</summary>
    public DriveCommand CommandFor(DriveIntent intent, DeviceCaps caps) =>
        DriveCommand.Create(intent.Drive * EffectiveSpeed(caps), intent.Turn * caps.SteeringAmount, caps);

    private static int Snap(int value, DeviceCaps caps)
    {
        var steps = (int)Math.Round(
            (value - caps.MinSelectableSpeed) / (double)caps.SpeedStep, MidpointRounding.AwayFromZero);
        return Math.Min(caps.MaxSpeed, caps.MinSelectableSpeed + (steps * caps.SpeedStep));
    }
}
