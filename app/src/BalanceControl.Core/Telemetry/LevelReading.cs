namespace BalanceControl.Core.Telemetry;

/// <summary>
/// How far the robot is held from the point where it balances: the owner's measured balance point, or the zeros its firmware uses
/// as long as none was measured. For the hands before a start. It narrows no start window and widens none; only a counted start waits for it.
/// </summary>
/// <remarks>
/// Why: in the simulation half a degree off sideways at the start costs more reaction wheel speed than letting go half a second late
/// (docs/firmware/history/BENCH-DAY-2-REVIEW-F1.md).
/// </remarks>
/// <param name="Roll">Degrees sideways, with the sign of the reading.</param>
/// <param name="Pitch">Degrees front to back, with the sign of the reading.</param>
/// <param name="Measured">Against the measured balance point; false: against the zeros.</param>
public sealed record LevelReading(double Roll, double Pitch, bool Measured)
{
    /// <summary>Level sideways up to this.</summary>
    public const double RollLimit = 0.5;

    /// <summary>Level front to back up to this: the drive wheel catches more there than the reaction wheels do sideways.</summary>
    public const double PitchLimit = 1.0;

    /// <summary>The end of the bars.</summary>
    public const double FullScale = 2.0;

    // Written so that a reading that is not a number is never level. The margin is for the sum of decimal readings only.
    public bool RollLevel => Math.Abs(Roll) <= RollLimit + 1e-9;

    public bool PitchLevel => Math.Abs(Pitch) <= PitchLimit + 1e-9;

    public bool IsLevel => RollLevel && PitchLevel;

    /// <summary>Null without live angles, or for a robot without balance zeros.</summary>
    public static LevelReading? From(TelemetrySnapshot now, BalancePointReport? point)
    {
        if (now is not { IsLive: true, Roll: { } roll, Pitch: { } pitch, ZerosInUse: { } zero })
        {
            return null;
        }

        var measured = point is { AllowsStart: true, Points.Count: > 0 };
        var (atRoll, atPitch) = measured ? (point!.Points.Average(p => p.Roll), point.Points.Average(p => p.Pitch)) : (zero.Roll, zero.Pitch);
        return new LevelReading(Devices.BalanceRules.AngleChange(roll, atRoll), Devices.BalanceRules.AngleChange(pitch, atPitch), measured);
    }
}
