using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Journal;

namespace BalanceControl.Core.Telemetry;

public enum HealthLevel
{
    /// <summary>No telemetry yet.</summary>
    Unknown,

    Ok,
    Info,
    Warning,
    Critical,
}

public enum HealthIssue
{
    /// <summary>Upright and the reaction wheel pinned near full speed: the bike cannot recover.</summary>
    WheelRunaway,

    /// <summary>After a runaway the firmware's wheel-speed integral stays at its clamp until power-off.</summary>
    WoundUp,

    /// <summary>Telemetry stopped for a second or more while Bluetooth stayed connected: the board rebooted.</summary>
    BoardRestarted,

    /// <summary>Gyro value while lying still is far from the usual ~10.</summary>
    GyroRestAbnormal,

    /// <summary>Battery reading dropped markedly while the reaction wheel worked hard.</summary>
    BatterySag,

    /// <summary>Battery below the firmware's low mark (3.7).</summary>
    BatteryLow,

    /// <summary>No telemetry from a device that keeps running without it.</summary>
    TelemetryStale,

    /// <summary>A balancing device went past its cut-off angle.</summary>
    Fell,
}

/// <summary>
/// One active problem, in plain words, with what to do about it. <see cref="Fix"/> is the one-line
/// answer (kept in the event log); <see cref="Why"/> says what is going on and <see cref="Steps"/>
/// what to do, as short numbered actions.
/// </summary>
public sealed record HealthFinding(HealthIssue Issue, HealthLevel Level, string Title, string Fix)
{
    public IReadOnlyList<string> Steps { get; init; } = [];

    /// <summary>One sentence on the cause, without repeating the steps.</summary>
    public string Why { get; init; } = string.Empty;

    /// <summary>
    /// The operator may acknowledge it ("Got it"), which moves it out of the way until it happens
    /// again. Never true for a finding that needs action right now.
    /// </summary>
    public bool CanAcknowledge { get; init; }

    public bool Acknowledged { get; init; }

    /// <summary>Critical, and yet without the warning sound: somebody else says it.</summary>
    public bool Silent { get; init; }

    /// <summary>The fix ends with a fresh start: offer the start guide.</summary>
    public bool OffersStartGuide { get; init; }
}

/// <summary>
/// <see cref="Findings"/> holds everything active, open findings first. <see cref="Level"/> and
/// <see cref="Headline"/> describe the open ones only.
/// </summary>
public sealed record BalanceHealthReport(HealthLevel Level, string Headline, IReadOnlyList<HealthFinding> Findings, int? GyroAtRest)
{
    public static BalanceHealthReport Unknown { get; } = new(HealthLevel.Unknown, "Waiting for telemetry", [], null);

    public static BalanceHealthReport NotMonitored { get; } = new(HealthLevel.Unknown, "No health checks for this robot", [], null);

    /// <summary>The most severe finding that has not been acknowledged.</summary>
    public HealthFinding? Top => Findings.FirstOrDefault(f => !f.Acknowledged);

    public IReadOnlyList<HealthFinding> Open => [.. Findings.Where(f => !f.Acknowledged)];

    public int AcknowledgedCount => Findings.Count(f => f.Acknowledged);
}

/// <summary>
/// Thresholds, from the firmware (docs/research/findings.md, "Balance controller from the firmware") and the
/// 2026-12-11 recordings.
/// </summary>
public sealed record BalanceHealthOptions
{
    /// <summary>The firmware drives the reaction wheel only for roll 60-120°.</summary>
    public double WindowMin { get; init; } = 60.0;

    public double WindowMax { get; init; } = 120.0;

    /// <summary>Full drive reads about 185-194; balancing stays within ±45.</summary>
    public int RunawayWheel { get; init; } = 150;

    public TimeSpan RunawayTime { get; init; } = TimeSpan.FromSeconds(0.5);

    /// <summary>Telemetry silence with the link up that means the board rebooted (boot takes ~3.5 s).</summary>
    public TimeSpan RestartGap { get; init; } = TimeSpan.FromSeconds(1.0);

    /// <summary>A link outage this long probably means the bike was switched off (which clears the wind-up).</summary>
    public TimeSpan PowerOffGap { get; init; } = TimeSpan.FromSeconds(5.0);

    public TimeSpan RestartShownFor { get; init; } = TimeSpan.FromSeconds(60);

    /// <summary>Gyro at rest read 9-10 in every session; outside this range it is unusual.</summary>
    public int GyroRestMin { get; init; } = -20;

    public int GyroRestMax { get; init; } = 40;

    /// <summary>Lying still: gyro spread within this window and range.</summary>
    public TimeSpan RestWindow { get; init; } = TimeSpan.FromSeconds(2);

    public int RestSpread { get; init; } = 30;

    /// <summary>Drop from the recent resting battery reading while the wheel works hard.</summary>
    public double SagVolts { get; init; } = 0.05;

    public int SagWheel { get; init; } = 120;

    public TimeSpan SagShownFor { get; init; } = TimeSpan.FromSeconds(30);

    public double LowBattery { get; init; } = BikeLimits.MinBattery;
}

/// <summary>
/// Watches telemetry for the known ways the bike fails to balance and says what to do.
/// Receive only: it reads decoded packets and never transmits.
/// </summary>
public sealed class BalanceHealthMonitor : IDisposable
{
    private readonly object _gate = new();
    private readonly TelemetryMonitor _telemetry;
    private readonly TimeProvider _time;
    private readonly EventJournal? _journal;
    private readonly BalanceHealthOptions? _fixedOptions;
    private readonly HashSet<HealthIssue> _acknowledged = [];
    private BalanceHealthOptions? _options;
    private IHealthRules? _rules;
    private IDeviceProfile _profile;
    private readonly Queue<(long At, int Gyro)> _rest = new();
    private readonly Queue<(long At, double Volts)> _restBattery = new();
    private readonly HashSet<HealthIssue> _announced = [];

    private long? _lastFast;
    private bool _linkCycled;
    private long? _runawaySince;
    private bool _runaway;
    private bool _woundUp;
    private long? _restartAt;
    private double _restartGap;
    private long? _sagAt;
    private double _sagVolts;
    private int? _gyroAtRest;
    private double? _battery;
    private int _lastWheel;
    private double? _lastRoll;

    public BalanceHealthMonitor(TelemetryMonitor telemetry, TimeProvider time, EventJournal? journal = null, BalanceHealthOptions? options = null)
    {
        _telemetry = telemetry;
        _time = time;
        _journal = journal;
        _fixedOptions = options;
        _profile = telemetry.Profile;
        _options = options ?? _profile.Health;
        _rules = options is null ? _profile.CreateHealthRules(time) : null;
        telemetry.PacketDecoded += OnPacket;
        telemetry.Cleared += OnCleared;
    }

    /// <summary>The thresholds in use: given explicitly, or declared by the connected device's profile.</summary>
    public BalanceHealthOptions? Options
    {
        get
        {
            lock (_gate)
            {
                return _options;
            }
        }
    }

    /// <summary>
    /// "Got it": moves a finding out of the way. Refused (false) for findings that need action now.
    /// It comes back as soon as the problem ends and happens again.
    /// </summary>
    public bool Acknowledge(HealthIssue issue)
    {
        HealthFinding? finding;
        lock (_gate)
        {
            finding = EvaluateLocked(_time.GetTimestamp()).Findings.FirstOrDefault(f => f.Issue == issue);
            if (finding is not { CanAcknowledge: true, Acknowledged: false })
            {
                return false;
            }

            _acknowledged.Add(issue);
        }

        _journal?.Add(EventCategory.Telemetry, EventSeverity.Info, "Balance health acknowledged: " + finding.Title);
        return true;
    }

    public void Dispose()
    {
        _telemetry.PacketDecoded -= OnPacket;
        _telemetry.Cleared -= OnCleared;
    }

    /// <summary>The current findings, most severe first.</summary>
    public BalanceHealthReport Evaluate()
    {
        BalanceHealthReport report;
        var snapshot = _telemetry.Snapshot();
        lock (_gate)
        {
            _rules?.OnFirmware(snapshot.Firmware);
            _rules?.OnBatteryState(snapshot.BatteryState);
            report = EvaluateLocked(_time.GetTimestamp());
        }

        Announce(report);
        return report;
    }

    private void OnCleared(object? sender, EventArgs e)
    {
        lock (_gate)
        {
            if (!ReferenceEquals(_profile, _telemetry.Profile))
            {
                _profile = _telemetry.Profile;
                _rules = _fixedOptions is null ? _profile.CreateHealthRules(_time) : null;
                _acknowledged.Clear();
                _announced.Clear();
                _lastFast = null; // nothing seen from this device yet
            }

            _rules?.OnLinkReset();
            _options = _fixedOptions ?? _profile.Health;
            _linkCycled = true; // a new connection: the gap that follows is not proof of a reboot
            _runawaySince = null;
            _runaway = false;
            _rest.Clear();
        }
    }

    private void OnPacket(object? sender, TelemetryPacket packet)
    {
        var now = _time.GetTimestamp();
        lock (_gate)
        {
            switch (packet)
            {
                case FastPacket fast when _rules is not null:
                    _lastFast = now;
                    _rules.OnFast(now, fast);
                    break;
                case SlowPacket { Value: { } reading } slow when _rules is not null && slow.Tag == _profile.BatteryTag:
                    _rules.OnBattery(reading);
                    break;
                case FastPacket fast when _options is not null:
                    OnFastLocked(now, fast, _options);
                    break;
                case SlowPacket { Value: { } volts } slow when _options is not null && slow.Tag == _profile.BatteryTag:
                    OnBatteryLocked(now, volts, _options);
                    break;
            }
        }
    }

    /// <summary>
    /// True when this packet is the first one of a freshly started control loop: silence first, then
    /// the attitude at the filter's start value with the actuator at exactly 0. A loop that is wound
    /// up never shows that, so it proves the restart even when the gap was short.
    /// </summary>
    private bool StartSeen(FastPacket fast, TimeSpan gap) =>
        _profile.Startup is { } start
        && gap >= start.BootSilence
        && fast.Wheel == 0
        && Math.Abs(fast.Roll - start.Centre) <= start.StartSignature;

    private void OnFastLocked(long now, FastPacket fast, BalanceHealthOptions o)
    {
        if (_lastFast is { } last)
        {
            var gap = _time.GetElapsedTime(last, now);
            if (!_linkCycled && gap >= o.RestartGap)
            {
                _restartAt = now;
                _restartGap = gap.TotalSeconds;
                _woundUp = false; // a reboot clears the firmware's integral
                _announced.Remove(HealthIssue.BoardRestarted);
            }
            else if (_linkCycled && (gap >= o.PowerOffGap || StartSeen(fast, gap)))
            {
                _woundUp = false; // switched off and on
                _sagAt = null; // a dip before the switch-off says nothing about this start
            }
        }

        _linkCycled = false;
        _lastFast = now;
        _lastWheel = fast.Wheel;
        _lastRoll = fast.Roll;

        var inWindow = fast.Roll >= o.WindowMin && fast.Roll <= o.WindowMax;
        if (inWindow && Math.Abs(fast.Wheel) >= o.RunawayWheel)
        {
            _runawaySince ??= now;
            if (_time.GetElapsedTime(_runawaySince.Value, now) >= o.RunawayTime)
            {
                _runaway = true;
                _woundUp = true;
            }
        }
        else
        {
            _runawaySince = null;
            _runaway = false;
        }

        // Lying still (outside the window, wheel stopped): learn the gyro's rest value.
        if (!inWindow && fast.Wheel == 0)
        {
            _rest.Enqueue((now, fast.Gyro));
            while (_rest.Count > 0 && _time.GetElapsedTime(_rest.Peek().At, now) > o.RestWindow)
            {
                _rest.Dequeue();
            }

            var span = _time.GetElapsedTime(_rest.Peek().At, now);
            if (span >= o.RestWindow - TimeSpan.FromMilliseconds(200))
            {
                var values = _rest.Select(r => r.Gyro).Order().ToArray();
                if (values[^1] - values[0] <= o.RestSpread)
                {
                    _gyroAtRest = values[values.Length / 2];
                }
            }
        }
        else
        {
            _rest.Clear();
        }
    }

    private void OnBatteryLocked(long now, double volts, BalanceHealthOptions o)
    {
        _battery = volts;
        var window = TimeSpan.FromSeconds(30);
        while (_restBattery.Count > 0 && _time.GetElapsedTime(_restBattery.Peek().At, now) > window)
        {
            _restBattery.Dequeue();
        }

        if (Math.Abs(_lastWheel) >= o.SagWheel)
        {
            if (_restBattery.Count > 0)
            {
                var rest = _restBattery.Max(r => r.Volts);
                if (rest - volts >= o.SagVolts)
                {
                    _sagAt = now;
                    _sagVolts = rest - volts;
                    _announced.Remove(HealthIssue.BatterySag);
                }
            }
        }
        else if (Math.Abs(_lastWheel) < 30)
        {
            _restBattery.Enqueue((now, volts));
        }
    }

    private BalanceHealthReport EvaluateLocked(long now)
    {
        if (_rules is { } rules)
        {
            return _lastFast is null ? BalanceHealthReport.Unknown : ReportLocked([.. rules.Evaluate(now)], rules.Headline, null);
        }

        if (_options is not { } o)
        {
            return BalanceHealthReport.NotMonitored;
        }

        if (_lastFast is null)
        {
            return BalanceHealthReport.Unknown;
        }

        var c = CultureInfo.CurrentCulture;
        var findings = new List<HealthFinding>();
        if (_runaway)
        {
            findings.Add(new(HealthIssue.WheelRunaway, HealthLevel.Critical,
                "Reaction wheel at full speed: the bike cannot balance",
                "Lay the bike on its side now and switch it off. Then start it upright and let go the moment the normal screen appears.")
            {
                Why = "The bike's speed controller winds up while the bike is held or leaning, and it does not reset by itself.",
                Steps = ["Lay the bike on its side now.", "Switch it off for a few seconds.", "Start again with the start guide and let go on the cue."],
                OffersStartGuide = true,
            });
        }
        else if (_woundUp)
        {
            findings.Add(new(HealthIssue.WoundUp, HealthLevel.Warning,
                "Restart before the next try",
                "After a full-speed run the bike's controller stays wound up until it is switched off. Switch off for a few seconds, then start it upright and let go the moment the normal screen appears.")
            {
                Why = "After a full-speed run the bike's controller stays wound up until it is switched off.",
                Steps = ["Switch the bike off for a few seconds.", "Start again with the start guide and let go on the cue."],
                OffersStartGuide = true,
            });
        }

        if (_restartAt is { } at && _time.GetElapsedTime(at, now) < o.RestartShownFor)
        {
            findings.Add(new(HealthIssue.BoardRestarted, HealthLevel.Warning,
                "The bike restarted by itself",
                string.Create(c, $"Telemetry stopped for {_restartGap:0.0} s while Bluetooth stayed connected: the board rebooted, most likely a battery dip while the reaction wheel ran hard. Balancing stops for about 4 s during a restart. Charge the battery if this repeats."))
            {
                Why = string.Create(c, $"Telemetry stopped for {_restartGap:0.0} s while Bluetooth stayed connected, most likely a battery dip while the reaction wheel ran hard."),
                Steps = ["Lay the bike down if it is still standing.", "Charge the battery if this happens again."],
                CanAcknowledge = true,
            });
        }

        if (_battery is { } volts && volts < o.LowBattery)
        {
            findings.Add(new(HealthIssue.BatteryLow, HealthLevel.Warning,
                string.Create(c, $"Battery low ({volts:0.00} V per cell)"),
                "Charge the battery. Below 3.7 the bike blinks its red LED and balances poorly.")
            {
                Why = "Below 3.7 the bike blinks its red LED and balances poorly.",
                Steps = ["Charge the battery before the next run."],
                CanAcknowledge = true,
            });
        }
        else if (_sagAt is { } sag && _time.GetElapsedTime(sag, now) < o.SagShownFor)
        {
            findings.Add(new(HealthIssue.BatterySag, HealthLevel.Warning,
                string.Create(c, $"Battery dips {_sagVolts:0.00} V per cell under load"),
                "The reaction wheel is drawing hard on the battery; a deep dip can restart the board. Charge the battery and avoid holding the bike upright with the wheel running.")
            {
                Why = "The reaction wheel is drawing hard on the battery; a deep dip can restart the board.",
                Steps = ["Do not hold the bike upright while the wheel runs.", "Charge the battery."],
                CanAcknowledge = true,
            });
        }

        if (_gyroAtRest is { } gyro && (gyro < o.GyroRestMin || gyro > o.GyroRestMax))
        {
            findings.Add(new(HealthIssue.GyroRestAbnormal, HealthLevel.Info,
                string.Create(c, $"Gyro reads {gyro} at rest (usually about 10)"),
                "This barely affects balance (the angle comes mostly from the accelerometer). If it stays off, check that the board is fixed firmly, then restart the bike lying still.")
            {
                Why = "This barely affects balance: the angle comes mostly from the accelerometer.",
                Steps = ["Check that the board is fixed firmly.", "Restart the bike while it lies still."],
                CanAcknowledge = true,
            });
        }

        return ReportLocked(
            findings,
            _lastRoll is { } roll && roll >= o.WindowMin && roll <= o.WindowMax ? "Balancing normally" : "No problems seen",
            _gyroAtRest);
    }

    private BalanceHealthReport ReportLocked(List<HealthFinding> findings, string quiet, int? gyroAtRest)
    {
        // An acknowledgement lasts for one episode: once the problem is gone it is forgotten, so the
        // next occurrence shows again.
        _acknowledged.IntersectWith(findings.Select(f => f.Issue));
        for (var i = 0; i < findings.Count; i++)
        {
            if (findings[i].CanAcknowledge && _acknowledged.Contains(findings[i].Issue))
            {
                findings[i] = findings[i] with { Acknowledged = true };
            }
        }

        var ordered = findings.OrderBy(f => f.Acknowledged).ThenByDescending(f => f.Level).ToList();
        var open = ordered.Where(f => !f.Acknowledged).ToList();
        var level = open.Count == 0 ? HealthLevel.Ok : open[0].Level;
        return new BalanceHealthReport(level, open.Count > 0 ? open[0].Title : quiet, ordered, gyroAtRest);
    }

    private void Announce(BalanceHealthReport report)
    {
        if (_journal is null)
        {
            return;
        }

        List<HealthFinding> fresh;
        lock (_gate)
        {
            fresh = report.Findings.Where(f => _announced.Add(f.Issue)).ToList();
            _announced.IntersectWith(report.Findings.Select(f => f.Issue).Concat([HealthIssue.BoardRestarted, HealthIssue.BatterySag]));
        }

        foreach (var f in fresh)
        {
            var severity = f.Level switch
            {
                HealthLevel.Critical => EventSeverity.Error,
                HealthLevel.Warning => EventSeverity.Warning,
                _ => EventSeverity.Info,
            };
            _journal.Add(EventCategory.Telemetry, severity, "Balance health: " + f.Title, f.Fix);
        }
    }
}
