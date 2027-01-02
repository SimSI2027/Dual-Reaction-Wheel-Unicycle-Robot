using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Telemetry;

/// <summary>One reading under the warning's voltage that came and went under load: how low it went, for how long, and what the battery read calm.</summary>
public sealed record BatteryDip(double Lowest, TimeSpan Lasted, double? Calm);

/// <summary>What <see cref="BatteryWatch"/> knows of the battery.</summary>
/// <param name="Calm">The middle of the last 10 s' readings taken at low load; null until there were three.</param>
/// <param name="UnderLoad">The lowest reading of the last 10 s, whatever the load.</param>
/// <param name="Step">How many of <see cref="BatteryWatch.Steps"/> the calm voltage has fallen below on this battery.</param>
/// <param name="AlmostEmpty">The last of them: the robot's own stop is near.</param>
public sealed record BatteryState(double? Calm, double? UnderLoad, int Step, bool AlmostEmpty, long Dips, BatteryDip? LastDip);

/// <summary>
/// The battery, judged by its calm voltage (the owner's order F31, 2027-01-01). A motor that pulls hard takes up to 2.4 V off the reading for about 0.3 s:
/// in flight 13's last part it fell below 23.1 V 92 times while the battery itself stood above it, and each dip could sound the warning. So:
/// <list type="bullet">
/// <item>calm is the middle of the readings of the last 10 s in which the drive wheel hardly rolled and the reaction wheels hardly changed speed. Measured on
/// flights 11 to 13, such a reading is 0.01 to 0.02 V under the battery at rest, one under load up to 2.4 V;</item>
/// <item>a warning is due at each of <see cref="Steps"/> once: the first, then every 0.3 V further down. The last stands shortly before the robot's own stop;</item>
/// <item>readings below the robot's own stop for 2 s without a break count as the last step at once: that stop comes after 5 s, and the longest such dip flown was 0.34 s.</item>
/// </list>
/// It only reads. The robot's own stop and the check before a start go by the reading as it comes, as ever.
/// </summary>
public sealed class BatteryWatch
{
    /// <summary>Volts from one warning to the next.</summary>
    public const double Apart = 0.3;

    /// <summary>The drive wheel's counts a tick, and both reaction wheels' change from one status line to the next, below which the load is low.</summary>
    internal const int StillDrive = 5, StillWheels = 10;

    /// <summary>Less than this is no battery: the robot's switch is off and USB feeds its board.</summary>
    private const double NoBattery = 15.0;

    /// <summary>A battery that reads this much above the first step again is another one, or was charged. One that only rested gains 0.2 V.</summary>
    private const double Charged = 0.6;

    private static readonly TimeSpan Window = TimeSpan.FromSeconds(10);
    private static readonly TimeSpan LinesApart = TimeSpan.FromSeconds(1);
    private static readonly TimeSpan NoDip = TimeSpan.FromSeconds(2);

    private readonly TimeProvider _time;
    private readonly double _cutoff;
    private readonly Queue<(long At, double Volts)> _calmReadings = new();
    private readonly Queue<(long At, double Volts)> _readings = new();
    private (long At, int A, int B)? _last;
    private double? _calm;
    private long? _belowCutoff;
    private (long At, double Lowest)? _dip;
    private int _step;
    private long _dips;
    private BatteryDip? _lastDip;

    public BatteryWatch(BalanceRules rules, TimeProvider time)
    {
        _time = time;
        _cutoff = rules.CutoffBattery;
        var steps = new List<double>();
        for (var volts = rules.RunMinBattery; volts > _cutoff + 0.1; volts -= Apart)
        {
            steps.Add(Math.Round(volts, 2));
        }

        Steps = steps;
    }

    /// <summary>The calm voltages a warning is due at: 23.0, 22.7 and 22.4 V for the unicycle, whose own stop is at 22.2 V.</summary>
    public IReadOnlyList<double> Steps { get; }

    public BatteryState State => new(_calm, _readings.Count == 0 ? null : _readings.Min(r => r.Volts), _step, _step == Steps.Count, _dips, _lastDip);

    /// <summary>A new connection. What was warned of stays: a dropped link charges no battery.</summary>
    public void OnLinkReset()
    {
        _calmReadings.Clear();
        _readings.Clear();
        (_last, _calm, _belowCutoff, _dip) = (null, null, null, null);
    }

    /// <summary>One status line: its battery reading and its three wheels.</summary>
    public void OnLine(long now, double volts, int a, int b, int drive)
    {
        var lowLoad = _last is { } before && _time.GetElapsedTime(before.At, now) < LinesApart
            && Math.Abs(drive) < StillDrive && Math.Abs(a - before.A) + Math.Abs(b - before.B) < StillWheels;
        _last = (now, a, b);
        if (volts <= 0)
        {
            return; // just switched on: the first reading takes seconds
        }

        _readings.Enqueue((now, volts));
        if (lowLoad)
        {
            _calmReadings.Enqueue((now, volts));
        }

        DropOld(_readings, now);
        DropOld(_calmReadings, now);
        if (_calmReadings.Count >= 3)
        {
            var sorted = _calmReadings.Select(r => r.Volts).Order().ToArray();
            _calm = (sorted[(sorted.Length - 1) / 2] + sorted[sorted.Length / 2]) / 2; // while it drives hard for longer, the last calm voltage stands
        }

        WatchDips(now, volts);
        _belowCutoff = volts < _cutoff && volts > NoBattery ? _belowCutoff ?? now : null;
        if (_belowCutoff is { } since && _time.GetElapsedTime(since, now) >= NoDip)
        {
            _step = Steps.Count;
        }

        if (_calm is not > NoBattery)
        {
            return;
        }

        if (_calm >= Steps[0] + Charged)
        {
            _step = 0;
        }

        while (_step < Steps.Count && _calm < Steps[_step])
        {
            _step++;
        }
    }

    private void WatchDips(long now, double volts)
    {
        if (volts < Steps[0] && (_dip is not null || _calm >= Steps[0]))
        {
            _dip = (_dip?.At ?? now, Math.Min(_dip?.Lowest ?? volts, volts));
        }
        else if (volts >= Steps[0] && _dip is { } over)
        {
            _dips++;
            _lastDip = new(over.Lowest, _time.GetElapsedTime(over.At, now), _calm);
            _dip = null;
        }
    }

    private void DropOld(Queue<(long At, double Volts)> readings, long now)
    {
        while (readings.TryPeek(out var first) && _time.GetElapsedTime(first.At, now) > Window)
        {
            readings.Dequeue();
        }
    }
}
