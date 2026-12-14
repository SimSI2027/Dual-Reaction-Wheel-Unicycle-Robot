using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>What must be true before arming and before each movement, and what ends a session.</summary>
public sealed partial class SafetyController
{
    // ---- watchdog -----------------------------------------------------------------------

    private void WatchBaselineLocked(TelemetrySnapshot snapshot)
    {
        if (snapshot.Tuning is not { Items.Count: > 0 } pid)
        {
            return;
        }

        if (_baseline is null)
        {
            _baseline = pid;
            _journal.Add(EventCategory.State, EventSeverity.Info, "PID values recorded", pid.ToString());
            if (snapshot.Profile.RecordedTuning is { } recorded && !snapshot.Profile.IsRecordedTuning(pid))
            {
                var differences = string.Join(", ", recorded.Differences(pid));
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "PID values differ from the recorded values", differences);
                RaiseAlertLocked(AlertLevel.Warning, "PID values differ",
                    $"The device reports PID values that differ from those recorded earlier ({differences}).");
            }

            return;
        }

        if (_lockout is null && !snapshot.Profile.SameTuning(_baseline, pid))
        {
            var changes = string.Join(", ", _baseline.Differences(pid));
            _lockout = $"PID values changed: {changes}";
            _journal.Add(EventCategory.Safety, EventSeverity.Error, "PID values changed: driving blocked", changes);
            if (_armed)
            {
                DisarmLocked("safety");
            }

            RaiseAlertLocked(AlertLevel.Critical, "PID values changed",
                $"The {NameLocked()}'s settings changed ({changes}). Driving is blocked. Switch it off; after a power cycle, check whether the change persisted.");
        }
    }

    private void WatchLivenessLocked(TelemetrySnapshot snapshot)
    {
        var live = snapshot.IsLive;
        if (_wasLive && !live)
        {
            _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, "Telemetry stopped", $"{AgeMs(snapshot)} ms since the last packet");
        }
        else if (!_wasLive && live && snapshot.FastCount > 1)
        {
            _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "Telemetry live");
        }

        _wasLive = live;
    }

    private void WatchdogLocked(TelemetrySnapshot snapshot)
    {
        if (!snapshot.IsLive)
        {
            TripLocked("Telemetry stopped", $"No telemetry for {AgeMs(snapshot)} ms. Stop sent, disarmed.");
            return;
        }

        var rules = snapshot.Profile.Rules;
        if (snapshot.Battery is not { } battery || battery < rules.MinBattery)
        {
            TripLocked("Battery low", string.Create(CultureInfo.InvariantCulture,
                $"The battery reads {snapshot.BatteryRaw ?? "nothing"}, below {rules.MinBattery:0.0}. Charge it."));
            return;
        }

        if (_telemetry.RecentMalformed(TimeSpan.FromSeconds(1)) >= SafetyLimits.MalformedTripCount)
        {
            TripLocked("Telemetry garbled", "Several unreadable packets arrived. Stop sent, disarmed.");
            return;
        }

        var posture = snapshot.Posture;
        if (_mode == DriveMode.Bench)
        {
            if (posture != Posture.Side)
            {
                TripLocked("Bike not on its side", $"Bench mode needs the bike lying on its side (roll now {Fmt(snapshot.Roll)}°).");
            }
            else if (snapshot.Wheel is { } wheel && Math.Abs(wheel) > rules.BenchActuatorLimit)
            {
                TripLocked("Reaction wheel moving", $"The reaction-wheel value is {wheel} while the bike lies on its side.");
            }
            else if (_refRoll is { } reference && snapshot.Roll is { } roll && Math.Abs(roll - reference) > rules.BenchAttitudeDrift)
            {
                TripLocked("Bike moved", $"Roll moved from {Fmt(reference)}° to {Fmt(roll)}° on its side.");
            }
        }
        else if (posture is Posture.Side or Posture.Unknown)
        {
            TripLocked("Fell over", $"Roll is {Fmt(snapshot.Roll)}°. Stop sent, disarmed.");
        }
    }

    /// <summary>Why movement may not be sent right now, or null. Stops are never gated.</summary>
    private string? MovementGateLocked(TelemetrySnapshot snapshot)
    {
        if (_lockout is not null)
        {
            return _lockout;
        }

        if (_mode == DriveMode.Floor && snapshot.Posture != Posture.Upright)
        {
            return $"The bike is leaning (roll {Fmt(snapshot.Roll)}°). Release the keys and let it settle.";
        }

        return null;
    }

    // ---- readiness ------------------------------------------------------------------------

    private Readiness ReadinessLocked(DriveMode mode, TelemetrySnapshot snapshot)
    {
        var connected = _link is { IsConnected: true };
        var name = snapshot.Profile.ShortName;
        var checks = new List<ReadinessCheck>();
        if (snapshot.Profile.Commands == CommandSupport.MonitorOnly)
        {
            checks.Add(new("Commands verified", false,
                snapshot.Profile.CommandNote ?? $"{snapshot.Profile.DisplayName} is monitor only."));
        }

        if (_stranded is { } stranded)
        {
            checks.Add(new("Earlier robot stopped", false,
                $"{stranded} never confirmed its stop. Switch it off, then dismiss the warning."));
        }

        checks.AddRange(
        [
            new("Connected", connected, connected ? $"Connected to {_link!.Bike.Name}." : $"Connect to the {name} first."),
            new("Telemetry live", connected && snapshot.IsLive,
                snapshot.IsLive
                    ? string.Create(CultureInfo.InvariantCulture, $"{snapshot.RateHz:0} packets per second.")
                    : $"No live telemetry from the {name}."),
            new("PID values recorded", _baseline is not null,
                _baseline is null ? "Waiting for the PID values (about 1 s)." : $"Recorded: {_baseline}."),
            new("PID values unchanged", _lockout is null, _lockout ?? "No change since connecting."),
            BatteryCheck(snapshot),
            .. snapshot.Profile.Balance is { } balance ? BalanceChecksLocked(mode, balance, snapshot) : [PostureCheck(mode, snapshot)],
            new("Last stop confirmed", _stopConfirmed,
                !_stopConfirmed ? $"A stop was not confirmed. Press Stop, or switch the {name} off."
                : _txCount == 0 ? "Nothing sent yet."
                : $"The {name} acknowledged the last stop."),
        ]);
        return new Readiness(mode, checks);
    }

    private static ReadinessCheck BatteryCheck(TelemetrySnapshot snapshot) => snapshot.Battery switch
    {
        null => new("Battery", false, "Waiting for the battery reading."),
        { } volts when volts < snapshot.Profile.Rules.MinBattery => new("Battery", false,
            string.Create(CultureInfo.InvariantCulture, $"{snapshot.BatteryRaw} {snapshot.Profile.Labels.BatteryUnit}, below {snapshot.Profile.Rules.MinBattery:0.0}. Charge the battery.")),
        _ => new("Battery", true, $"{snapshot.BatteryRaw} {snapshot.Profile.Labels.BatteryUnit}."),
    };

    private static ReadinessCheck PostureCheck(DriveMode mode, TelemetrySnapshot snapshot)
    {
        var profile = snapshot.Profile;
        var angle = $"{profile.Labels.Attitude.ToLowerInvariant()} {Fmt(snapshot.Roll)}°";
        var info = profile.Modes.FirstOrDefault(m => m.Mode == mode);
        if (info is null)
        {
            return new("Mode supported", false, $"{profile.DisplayName} has no {mode} mode.");
        }

        var bands = profile.Rules.Bands;
        var ok = snapshot.Posture == info.RequiredPosture;
        return info.RequiredPosture switch
        {
            Posture.Side => new("Lying on its side", ok,
                ok ? $"Lying on its side ({angle})." : $"Lay it on its side ({angle} now)."),
            Posture.Upright => new("Standing upright", ok,
                ok ? $"Upright ({angle})." : string.Create(CultureInfo.InvariantCulture,
                    $"Stand it up: {profile.Labels.Attitude.ToLowerInvariant()} must be {bands.UprightMin:0}-{bands.UprightMax:0}° ({angle} now).")),
            _ => new("Position", ok, ok ? "In position." : "Not in position."),
        };
    }
}
