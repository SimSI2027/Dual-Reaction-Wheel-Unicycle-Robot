using System.Globalization;
using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Telemetry;

/// <summary>
/// How well a run balanced, from its telemetry. <see cref="Opposed"/> is how fast the reaction wheels turn
/// against each other (they hold a lean: the zero is not the real balance point), <see cref="Common"/>
/// how fast they turn together (they hold a heading), <see cref="DriveSpread"/> how much the drive
/// wheel hunts, <see cref="DriveStart"/> and <see cref="DriveMean"/> whether it travels: the drive wheel's
/// average in the first seconds and after them. All would be near 0 in a perfect run.
/// </summary>
public sealed record BalanceReport(
    double Seconds, double Roll, double Pitch, double Opposed, double Common, double DriveStart, double DriveMean, double DriveSpread, int Peak)
{
    /// <summary>The first seconds are the release, not the balance.</summary>
    public const double Settle = 2.0;

    public const double MinSeconds = 2.0;

    /// <summary>Null when the settled part is too short to say anything.</summary>
    public static BalanceReport? From(IReadOnlyList<TelemetrySample> run, BalanceRules rules, BalanceZeros? zeros = null)
    {
        var upright = run.Where(s => rules.Lean(s.Roll, s.Pitch, zeros) <= rules.StopLean && s.WheelB is not null).ToList();
        if (upright.Count == 0)
        {
            return null;
        }

        var settled = upright.Where(s => s.Time >= upright[0].Time + Settle).ToList();
        if (settled.Count < 5 || settled[^1].Time - settled[0].Time < MinSeconds)
        {
            return null;
        }

        var drive = settled.Average(s => s.Gyro);
        return new BalanceReport(
            settled[^1].Time - settled[0].Time,
            settled.Average(s => s.Roll),
            settled.Average(s => s.Pitch!.Value),
            settled.Average(s => (s.Wheel - s.WheelB!.Value) / 2.0),
            settled.Average(s => (s.Wheel + s.WheelB!.Value) / 2.0),
            upright.Where(s => s.Time < upright[0].Time + Settle).Average(s => s.Gyro),
            drive,
            Math.Sqrt(settled.Average(s => Math.Pow(s.Gyro - drive, 2))),
            upright.Max(s => Math.Max(Math.Abs(s.Wheel), Math.Abs(s.WheelB!.Value))));
    }

    public override string ToString() => string.Create(CultureInfo.InvariantCulture,
        $"{Seconds:0.0} s: sideways {Roll:0.0}, front to back {Pitch:0.0}; reaction wheels {Opposed:0} against each other, {Common:0} together, peak {Peak}; drive wheel {DriveStart:+0.0;-0.0;0.0} at the start, then {DriveMean:+0.0;-0.0;0.0}, varies by {DriveSpread:0.0}");
}
