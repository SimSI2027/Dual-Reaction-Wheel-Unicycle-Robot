using System.Globalization;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>
/// The known ways the unicycle gets into trouble, read from its status line: reaction wheels running
/// away, a zero the firmware may have rewritten, a low battery, a silent line and a fall.
/// </summary>
internal sealed class UnicycleHealth(BalanceRules rules, DeviceSafetyRules safety, TimeProvider time) : IHealthRules
{
    private static readonly TimeSpan StaleAfter = TimeSpan.FromSeconds(1.5);
    private static readonly TimeSpan TurningFor = TimeSpan.FromSeconds(2);
    private static readonly TimeSpan FallShownFor = TimeSpan.FromSeconds(30);

    /// <summary>Windows reports a lost link this long after the last line, so a gap is longer than the time without power.</summary>
    private static readonly TimeSpan LinkLossDelay = TimeSpan.FromSeconds(6);

    /// <summary>A runaway ends only well below the limit, so one that hovers around it is reported once.</summary>
    private const double RunawayOver = 0.75;

    private long? _lastFast;
    private bool _newLink;
    private double? _battery;
    private BatteryState? _state;
    private double? _lean;
    private int _a;
    private int _b;
    private bool _runaway;
    private bool _restartNeeded;
    private bool _wasUpright;
    private long? _turnedAt;
    private long? _fellAt;
    private FirmwareInfo? _firmware;

    public void OnFirmware(FirmwareInfo? firmware) => _firmware = firmware;

    public string Headline => _lean <= rules.StopLean && Turning(time.GetTimestamp()) ? "Balancing normally" : "No problems seen";

    public void OnLinkReset()
    {
        _newLink = true;
        _battery = null;
        _runaway = false;
        _turnedAt = null;
        _wasUpright = false;
    }

    public void OnFast(long now, FastPacket fast)
    {
        var switchedOn = _battery == 0; // it reads 0.00 V only in the first seconds after switching on
        if (_newLink && (switchedOn || (_lastFast is { } last && time.GetElapsedTime(last, now) >= rules.PowerOffGap + LinkLossDelay)))
        {
            _restartNeeded = false; // switched off and on: the zeros come from the memory again
            _fellAt = null;
        }

        _newLink = false;
        _lastFast = now;
        _a = fast.Wheel;
        _b = fast.WheelB ?? 0;
        _lean = rules.Lean(fast.Roll, fast.Pitch, _firmware is { IsReworked: true } f ? new BalanceZeros(f.ZeroRoll, f.ZeroPitch) : null);
        var peak = Math.Max(Math.Abs(_a), Math.Abs(_b));
        var room = _firmware?.WheelRoom ?? 0; // 2.9.2 on: its stops, and so these two, are 20 higher (the owner's decision of 2026-12-27)
        _runaway = peak >= (_runaway ? (rules.StopWheel + room) * RunawayOver : rules.StopWheel + room);
        _restartNeeded |= peak >= rules.RestartWheel + room;
        if (peak > rules.StillWheel || Math.Abs(fast.Gyro) > rules.StillWheel)
        {
            _turnedAt = now;
        }

        if (_lean <= rules.StopLean)
        {
            _wasUpright |= Turning(now); // only a robot that was balancing can fall; one laid down by hand did not
        }
        else if (_lean > rules.CutoffLean)
        {
            if (_wasUpright)
            {
                _fellAt = now;
            }

            _wasUpright = false;
        }
    }

    public void OnBattery(double volts) => _battery = volts;

    public void OnBatteryState(BatteryState? state) => _state = state;

    public IReadOnlyList<HealthFinding> Evaluate(long now)
    {
        var c = CultureInfo.CurrentCulture;
        var findings = new List<HealthFinding>();
        var silent = !_newLink && _lastFast is { } last ? time.GetElapsedTime(last, now) : TimeSpan.Zero;
        if (silent >= StaleAfter)
        {
            findings.Add(Finding(HealthIssue.TelemetryStale, HealthLevel.Critical, "No status from the unicycle",
                _firmware is { HoldsWithoutLink: true, DeadMan: { } off }
                    ? string.Create(c, $"Nothing has arrived for {silent.TotalSeconds:0} s. Without a command its firmware ends what it was doing, holds its place and balances on; its motors go off after {off.TotalSeconds:0} s, and then it falls.")
                    : _firmware?.DeadMan is { } after
                    ? string.Create(c, $"Nothing has arrived for {silent.TotalSeconds:0} s. Its firmware stops by itself after {after.TotalSeconds:0} s without a command, and then it falls.")
                    : string.Create(c, $"Nothing has arrived for {silent.TotalSeconds:0} s. It does not stop by itself when the link fails."),
                ["If it is running, switch it off.", "Let it fall; never catch it."]));
            return findings; // everything below is about a robot we no longer see
        }

        if (_runaway)
        {
            var together = Math.Sign(_a) == Math.Sign(_b);
            findings.Add(Finding(HealthIssue.WheelRunaway, HealthLevel.Critical, string.Create(c, $"Reaction wheels are running away ({_a} and {_b})"),
                together
                    ? "Both turn the same way: it keeps trying to turn towards a heading."
                    : "They turn against each other: it is being held, or its balance zero is not its real balance point.",
                ["Power switch first.", "Let it fall; never catch it.", "Wait until both reaction wheels stand still."]));
        }
        else if (_restartNeeded)
        {
            findings.Add(Finding(HealthIssue.WoundUp, HealthLevel.Warning, "Switch off before the next start",
                "After a fast run the robot may have moved its own balance zero. Only switching off brings it back.",
                ["Wait until both reaction wheels stand still.", "Switch it off for at least 5 seconds.", "Switch it on lying still and wait 15 seconds."]) with { OffersStartGuide = true });
        }

        if (_fellAt is { } fell && time.GetElapsedTime(fell, now) < FallShownFor)
        {
            findings.Add(Finding(HealthIssue.Fell, HealthLevel.Warning, "It fell over",
                string.Create(c, $"Beyond {rules.CutoffLean:0}° the firmware cuts the motors, but the reaction wheels keep turning for a while."),
                ["Keep your hands away until both reaction wheels stand still.", "Switch it off before you touch it."]) with { CanAcknowledge = true });
        }

        // By its calm voltage (F31): a dip of 0.3 s under load is no low battery. The voice says it, step by step; the warning sound comes with the last step only.
        if (_battery is > 0 && _state?.Calm is { } volts && (volts < safety.MinBattery || _state.AlmostEmpty))
        {
            var urgent = volts < rules.RunMinBattery || _state.AlmostEmpty;
            findings.Add(Finding(HealthIssue.BatteryLow, urgent ? HealthLevel.Critical : HealthLevel.Warning, string.Create(c, $"Battery low ({volts:0.0} V)"),
                string.Create(c, $"The app does not start it below {safety.MinBattery:0.0} V. The firmware cuts the motors below {rules.CutoffBattery:0.0} V, and then it falls."),
                [urgent ? "Stop it now, then charge the battery." : "Charge the battery before the next run."]) with { CanAcknowledge = !urgent, Silent = !_state.AlmostEmpty });
        }

        return findings;
    }

    /// <summary>A wheel turned lately. One that balances well reads 0 now and then.</summary>
    private bool Turning(long now) => _turnedAt is { } at && time.GetElapsedTime(at, now) < TurningFor;

    private static HealthFinding Finding(HealthIssue issue, HealthLevel level, string title, string why, IReadOnlyList<string> steps) =>
        new(issue, level, title, string.Join(' ', steps)) { Why = why, Steps = steps };
}
