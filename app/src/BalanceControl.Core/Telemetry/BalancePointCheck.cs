using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;

namespace BalanceControl.Core.Telemetry;

public enum BalancePointVerdict
{
    /// <summary>Fewer than three measurements.</summary>
    NotMeasured,

    /// <summary>Within 1° of the stored zeros.</summary>
    Good,

    /// <summary>1° to 2° off: a start may work with the reaction wheels turning steadily. The owner decides.</summary>
    Marginal,

    /// <summary>More than 2° off, or the measurements disagree by more than 1°: no start.</summary>
    NoStart,
}

/// <summary>One measurement: the angles while the robot was held at the point where it feels weightless.</summary>
public sealed record BalancePoint(double Roll, double Pitch);

/// <summary>The measurements so far and what they mean.</summary>
public sealed record BalancePointReport(
    BalancePointVerdict Verdict, IReadOnlyList<BalancePoint> Points, double? OffRoll, double? OffPitch, double Spread, string Summary)
{
    public bool AllowsStart => Verdict is BalancePointVerdict.Good or BalancePointVerdict.Marginal;
}

/// <summary>
/// Compares the robot's true balance point with the zeros its firmware balances to
/// (docs/devices/unicycle/first-contact.md, step C). About 3 to 5° of difference makes the reaction wheels
/// run to full speed, so a start is allowed only after three measurements that agree.
/// Receive only: it reads the telemetry history.
/// </summary>
public sealed class BalancePointCheck
{
    public const int Needed = 3;

    private const double GoodWithin = 1.0;
    private const double NoStartBeyond = 2.0;
    private const double MaxSpread = 1.0;

    // A hand wobbles by a degree or two, so one second says little (the first round on the real robot
    // differed by 1.8°). Ten seconds average that out; a slow drift does not, so it is refused.
    private const double MaxWobble = 5.0;
    private const double MaxDrift = 1.0;
    private const int MinSamples = 30;
    public static readonly TimeSpan Window = TimeSpan.FromSeconds(10);
    private static readonly TimeSpan MinSpan = TimeSpan.FromSeconds(9);

    private readonly object _gate = new();
    private readonly TelemetryMonitor _telemetry;
    private readonly EventJournal? _journal;
    private readonly List<BalancePoint> _points = [];
    private IDeviceProfile? _device;
    private double _lastEnd = double.NegativeInfinity;

    public BalancePointCheck(TelemetryMonitor telemetry, EventJournal? journal = null)
    {
        _telemetry = telemetry;
        _journal = journal;
    }

    /// <summary>A hold was recorded, or all were cleared by the operator.</summary>
    public event EventHandler? Changed;

    /// <summary>Replaces the holds with earlier ones of the same robot (or none). Judged by the same limits.</summary>
    public void Restore(IDeviceProfile device, IReadOnlyList<BalancePoint> points)
    {
        lock (_gate)
        {
            _points.Clear();
            _points.AddRange(points.Where(p => double.IsFinite(p.Roll) && double.IsFinite(p.Pitch)).Take(Needed));
            _device = device;
            _lastEnd = double.NegativeInfinity;
        }

        if (points.Count > 0)
        {
            _journal?.Add(EventCategory.State, EventSeverity.Info, "Balance point restored", $"{points.Count} hold(s) measured earlier");
        }
    }

    /// <summary>Records the average angles of the last ten seconds. Returns why not, or null when recorded.</summary>
    public string? Record()
    {
        var snapshot = _telemetry.Snapshot();
        if (snapshot.Profile.Balance is not { } rules)
        {
            return "This robot has no balance zeros to compare with.";
        }

        if (!snapshot.IsLive)
        {
            return "No live telemetry.";
        }

        if (snapshot.WheelPeak > rules.StillWheel)
        {
            return "The reaction wheels must stand still.";
        }

        var samples = _telemetry.History(Window).Where(s => s.Pitch is not null).ToList();
        if (samples.Count == 0 || rules.Lean(samples[^1].Roll, samples[^1].Pitch, InUse()) > rules.CutoffLean)
        {
            return "Hold it upright first.";
        }

        if (samples.Count < MinSamples || samples[^1].Time - samples[0].Time < MinSpan.TotalSeconds
            || samples.Any(s => rules.Lean(s.Roll, s.Pitch, InUse()) > rules.CutoffLean))
        {
            return "Hold it upright for 10 seconds, then record.";
        }

        if (Wobble(samples.Select(s => s.Roll)) > MaxWobble || Wobble(samples.Select(s => s.Pitch!.Value)) > MaxWobble)
        {
            return "It moved too much. Hold it there for 10 seconds, then record.";
        }

        if (Drift(samples, s => s.Roll) > MaxDrift || Drift(samples, s => s.Pitch!.Value) > MaxDrift)
        {
            return "The angle is still creeping. Hold it a little longer, then record.";
        }

        lock (_gate)
        {
            if (_points.Count is > 0 and < Needed && ReferenceEquals(_device, snapshot.Profile) && samples[0].Time < _lastEnd)
            {
                return "That is still the same hold. Lean it away, find the point again and hold it for 10 seconds.";
            }
        }

        var point = new BalancePoint(samples.Average(s => s.Roll), samples.Average(s => s.Pitch!.Value));
        lock (_gate)
        {
            if (!ReferenceEquals(_device, snapshot.Profile) || _points.Count >= Needed)
            {
                _points.Clear(); // another robot, or a fresh round
            }

            _device = snapshot.Profile;
            _points.Add(point);
            _lastEnd = samples[^1].Time;
        }

        _journal?.Add(EventCategory.State, EventSeverity.Info, "Balance point measured",
            string.Create(CultureInfo.InvariantCulture, $"{point.Roll:0.0}, {point.Pitch:0.0}; {Evaluate().Summary}"));
        Changed?.Invoke(this, EventArgs.Empty);
        return null;
    }

    /// <summary>
    /// How much of the ten seconds it has been held upright without moving too much: 0 to 1, for a bar that fills. Only a picture:
    /// <see cref="Record"/> decides, and it may still find that the angle creeps.
    /// </summary>
    public double Held()
    {
        var snapshot = _telemetry.Snapshot();
        if (snapshot.Profile.Balance is not { } rules || !snapshot.IsLive || snapshot.WheelPeak > rules.StillWheel)
        {
            return 0;
        }

        double from;
        lock (_gate)
        {
            from = _points.Count is > 0 and < Needed && ReferenceEquals(_device, snapshot.Profile) ? _lastEnd : double.NegativeInfinity;
        }

        var samples = _telemetry.History(Window).Where(s => s.Pitch is not null).ToList();
        double lowRoll = double.MaxValue, highRoll = double.MinValue, lowPitch = double.MaxValue, highPitch = double.MinValue;
        var kept = 0;
        for (var i = samples.Count - 1; i >= 0; i--, kept++)
        {
            var (roll, pitch) = (samples[i].Roll, samples[i].Pitch!.Value);
            (lowRoll, highRoll) = (Math.Min(lowRoll, roll), Math.Max(highRoll, roll));
            (lowPitch, highPitch) = (Math.Min(lowPitch, pitch), Math.Max(highPitch, pitch));
            if (samples[i].Time < from || rules.Lean(roll, pitch, InUse()) > rules.CutoffLean || highRoll - lowRoll > MaxWobble || highPitch - lowPitch > MaxWobble)
            {
                break;
            }
        }

        if (kept == 0)
        {
            return 0;
        }

        var span = samples[^1].Time - samples[samples.Count - kept].Time;
        var enough = kept == samples.Count && kept >= MinSamples && span >= MinSpan.TotalSeconds;
        return enough ? 1 : Math.Min(0.95, span / Window.TotalSeconds);
    }

    public void Clear()
    {
        lock (_gate)
        {
            _points.Clear();
        }

        Changed?.Invoke(this, EventArgs.Empty);
    }

    public BalancePointReport Evaluate()
    {
        var profile = _telemetry.Profile;
        List<BalancePoint> points;
        lock (_gate)
        {
            points = ReferenceEquals(_device, profile) ? [.. _points] : [];
        }

        if (profile.Balance is not { } rules || points.Count == 0)
        {
            return new(BalancePointVerdict.NotMeasured, points, null, null, 0, $"Not measured yet (0 of {Needed}).");
        }

        // Against the zeros in use: a reworked firmware reports its own, which may have been calibrated.
        var zeros = InUse() ?? new BalanceZeros(rules.ZeroRoll, rules.ZeroPitch);
        var offRoll = points.Average(p => p.Roll) - zeros.Roll;
        var offPitch = points.Average(p => p.Pitch) - zeros.Pitch;
        var spread = Math.Max(Wobble(points.Select(p => p.Roll)), Wobble(points.Select(p => p.Pitch)));
        var off = Math.Max(Math.Abs(offRoll), Math.Abs(offPitch));
        var offText = string.Create(CultureInfo.CurrentCulture, $"{off:0.0}° from the stored zeros");
        var (verdict, summary) = points.Count < Needed
            ? (BalancePointVerdict.NotMeasured, $"{points.Count} of {Needed} measured, so far {offText}.")
            : spread > MaxSpread
                ? (BalancePointVerdict.NoStart, string.Create(CultureInfo.CurrentCulture, $"No start: the measurements differ by {spread:0.0}°. Measure again."))
                : off > NoStartBeyond
                    ? (BalancePointVerdict.NoStart, $"No start: {offText}. The reaction wheels would run to full speed.")
                    : off > GoodWithin
                        ? (BalancePointVerdict.Marginal, $"Your decision: {offText}. It may balance with the reaction wheels turning steadily.")
                        : (BalancePointVerdict.Good, $"Good: {offText}.");
        return new(verdict, points, offRoll, offPitch, spread, summary);
    }

    /// <summary>The zeros a reworked firmware reported for itself; null: the profile's.</summary>
    private BalanceZeros? InUse() => _telemetry.Firmware is { IsReworked: true } f ? new BalanceZeros(f.ZeroRoll, f.ZeroPitch) : null;

    /// <summary>How far the average of the second half is from that of the first.</summary>
    private static double Drift(List<TelemetrySample> samples, Func<TelemetrySample, double> angle)
    {
        var half = samples.Count / 2;
        return Math.Abs(samples.Skip(half).Average(angle) - samples.Take(half).Average(angle));
    }

    private static double Wobble(IEnumerable<double> values)
    {
        var list = values.ToList();
        return list.Max() - list.Min();
    }
}
