using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// What a reworked firmware adds (docs/devices/unicycle/protocol.md, "Reworked firmware"). The robot's
/// fourth settings page says which firmware runs, and the app reads it while it turns the pages anyway:
/// nothing is sent to find out, and the program the robot came with is treated exactly as before.
/// <list type="bullet">
/// <item>the firmware's own zeros are used for every angle check, and its reason for the last refused start or
/// stop is shown; after each run the pages are turned once more, lying still, to read both;</item>
/// <item>a start that the firmware refuses (no reaction wheel moves after key 1) ends the run at once;</item>
/// <item>two new frames, to a reworked firmware only: "calibrate the balance zero", once, in a supervised run
/// while it balances with the stick released, and "factory zeros", while it lies still with the motors off.
/// Both change RAM only. Saving (key 9) stays forbidden;</item>
/// <item>every stop of the app stays as it is. The firmware's dead-man is said in the messages, not relied on.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>
    /// A start the firmware took shows on a wheel within this time. 1.2 s was too short: a start near the
    /// balance point showed its first reaction wheel count only after 0.75 s (USB) and the status lines over Bluetooth
    /// at most 2 by 1.2 s (2026-12-14, 19:24); the robot balanced and the app stopped it. With its motors off the
    /// wheels read exactly 0, even held and jolted to 8° (19:12). A refusal missed costs little: the robot falls
    /// when let go, and the lean stop ends the run. A balancing robot stopped by mistake falls too.
    /// </summary>
    internal static readonly TimeSpan RefusalAfter = TimeSpan.FromSeconds(2.5);

    /// <summary>Open firmware 2.4.0 waits up to 10 s for the moment to start; only after that has it refused.</summary>
    internal static readonly TimeSpan RefusalAfterWait = TimeSpan.FromSeconds(11);

    /// <summary>Status lines without a turning wheel that it takes to call a start refused.</summary>
    private const int RefusalLines = 6;

    /// <summary>The firmware calibrates only below this reaction wheel speed.</summary>
    private const int CalibrationCalmWheel = 40;

    /// <summary>
    /// The automatic calibration waits until the reaction wheels stopped drifting. After a start they settle for about 8 s, and
    /// the firmware refuses a calibration during which a wheel changed by more than 10 in 5 s: asked at 1.7 s it was
    /// refused (2026-12-14). So: not before this long into the run, and neither wheel's average of one second may differ
    /// by more than <see cref="AutoDrift"/> from its average three seconds earlier.
    /// </summary>
    internal static readonly TimeSpan AutoCalibrateFrom = TimeSpan.FromSeconds(8);

    private const double AutoDrift = 5;

    private static readonly TimeSpan DriftAverage = TimeSpan.FromSeconds(1);
    private static readonly TimeSpan DriftOver = TimeSpan.FromSeconds(3);

    /// <summary>Time a calibration needs to be read as finished, on top of the firmware's own averaging.</summary>
    private static readonly TimeSpan CalibrationMargin = TimeSpan.FromSeconds(0.6);

    private FirmwareInfo? _firmware;
    private RoundPurpose _round;
    private bool _startByFrame; // this run began with a start frame of ours
    private long _startLine;
    private bool _wheelMoved;
    private bool _startRefused; // the app saw the firmware refuse this run's start
    private string? _calibrateRequested;
    private long? _calibratingSince;
    private bool _calibrationRan;
    private BalanceZeros? _zerosBeforeRun;
    private bool _factoryZeroRequested;
    private string? _firmwareNote;
    private bool _autoCalibrationTried; // in this connection
    private bool _autoCalibrating; // the calibration under way, or last run, was the app's own
    private readonly List<(long At, int A, int B)> _drift = []; // the reaction wheels since the stick was released
    private long _driftLine;

    /// <summary>Why the pages are being turned.</summary>
    private enum RoundPurpose
    {
        /// <summary>After switching on: the calm settings.</summary>
        Settings,

        /// <summary>After a run on a reworked firmware: why it ended, and the zeros.</summary>
        AfterRun,

        /// <summary>After "factory zeros": read them back.</summary>
        AfterZero,

        /// <summary>Open firmware: set one value of the drive belt and read it back.</summary>
        Belt,

        /// <summary>Open firmware on trial: has it confirmed itself? Only page 5, then back.</summary>
        Trial,
    }

    /// <summary>
    /// Asks a reworked firmware to take its average lean of the next five seconds as the balance zero. Only in
    /// a supervised run, with the stick released and enough run time left. Refused with the reason otherwise.
    /// </summary>
    public ArmResult RequestCalibration(string source)
    {
        var result = new ArmResult(true, "Calibrating. Keep clear and touch nothing for 5 seconds.");
        var snapshot = _telemetry.Snapshot();
        Run(now =>
        {
            if (CalibrateGateLocked(now, snapshot) is { } why)
            {
                result = new ArmResult(false, why);
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Calibration refused", why);
                return;
            }

            _calibrateRequested = source;
            _autoCalibrating = false;
            _activeAt = now;
        });
        return result;
    }

    /// <summary>Asks a reworked firmware for the factory balance zeros again. Only disarmed, lying still.</summary>
    public ArmResult RequestFactoryZero(string source)
    {
        var result = new ArmResult(true, "Asking for the factory zeros. Leave it lying for about 5 seconds.");
        var snapshot = _telemetry.Snapshot();
        Run(_ =>
        {
            if (FactoryZeroGateLocked(snapshot) is { } why)
            {
                result = new ArmResult(false, why);
                return;
            }

            _factoryZeroRequested = true;
            _journal.Add(EventCategory.State, EventSeverity.Info, "Factory zeros requested", source);
        });
        return result;
    }

    /// <summary>Why "calibrate" would be refused right now; null when it would be sent.</summary>
    public string? WhyNoCalibration()
    {
        var snapshot = _telemetry.Snapshot();
        lock (_gate)
        {
            return CalibrateGateLocked(_time.GetTimestamp(), snapshot);
        }
    }

    /// <summary>Why "factory zeros" would be refused right now; null when it would be sent.</summary>
    public string? WhyNoFactoryZero()
    {
        var snapshot = _telemetry.Snapshot();
        lock (_gate)
        {
            return FactoryZeroGateLocked(snapshot);
        }
    }

    // ---- what the firmware reports ----------------------------------------------------------------

    /// <summary>Called for every page the settings step looks at.</summary>
    private void NoteFirmwareLocked(IBikeLink link, TuningSnapshot shown)
    {
        if (link.Profile.ReadFirmware(shown) is not { } info)
        {
            return;
        }

        var before = _firmware;
        if (info.IsOpen)
        {
            info = info with { AllFlags = before?.AllFlags, Belt = before?.Belt };
            info = _openFirmware ? info : info.WithoutCommands();
        }

        _firmware = info;
        _telemetry.Firmware = info;
        if (before is null)
        {
            _journal.Add(EventCategory.State, info.IsReworked ? EventSeverity.Warning : EventSeverity.Info, $"Firmware: {info.Name}",
                info.IsReworked
                    ? string.Create(CultureInfo.InvariantCulture, $"zeros {info.ZeroRoll:0.00} and {info.ZeroPitch:0.00}; reason {info.Reason}; flags {info.Flags}{(info.FlagTexts.Count > 0 ? $" ({string.Join(", ", info.FlagTexts)})" : string.Empty)}")
                    : "the program the robot came with: no version on its fourth page");
            if (info.IsOpen && !_openFirmware)
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Open firmware: its support is switched off",
                    "its extra commands are not used; Settings, Experimental switches them on");
            }
            else if (info is { IsReworked: true, DeadMan: null })
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "This firmware is newer than the app knows",
                    $"version {info.VersionText}: its extra commands are not used");
            }
        }

        if (!info.IsReworked)
        {
            return;
        }

        // A start asked for while the firmware still holds a fault is refused too, and the reason stays the fault's.
        var heldFault = _round == RoundPurpose.AfterRun && _startRefused && info.Reason != 0 && !info.ReasonIsRefusal;
        var refusal = info.ReasonIsRefusal || heldFault;

        // 1.x clears its reason at a start, 2.x keeps the last one (firmware/core/supervisor.c). The same reason as before a run that did
        // begin: nothing tells it from the old one, so nobody is blamed for it.
        var old = info.IsOpen && info.Reason != 0 && !_startRefused && info.Reason == _reasonBeforeRun && _outcome is not null;
        if (info.Reason != 0 && !old && (before is null || before.Reason != info.Reason || _round == RoundPurpose.AfterRun))
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, refusal ? "The firmware refused the start" : "The firmware stopped by itself",
                string.Create(CultureInfo.InvariantCulture, $"{info.ReasonText} (code {info.Reason})"));
        }

        if (_round == RoundPurpose.AfterRun || (before is null && _outcome is { By: StoppedBy.Link, Firmware: null }))
        {
            _outcome = _outcome?.With(info.Reason == 0 ? null
                : heldFault ? $"it still held its last fault ({info.ReasonText}) and must lie still for 2 seconds first"
                : info.ReasonIsRefusal ? info.ReasonText![UnicycleFirmware.Refused.Length..]
                : info.ReasonText, refusal, old);
        }

        if (_round == RoundPurpose.AfterRun)
        {
            _firmwareNote = info.Reason == 0 || old ? null
                : heldFault ? $"The robot refused the start: it still holds its last fault ({info.ReasonText}) and must lie still for 2 seconds first."
                : info.ReasonIsRefusal ? $"Not started: {info.ReasonText![UnicycleFirmware.Refused.Length..]}."
                : $"The robot stopped by itself: {info.ReasonText}.";
            if (_firmwareNote is not null)
            {
                RaiseAlertLocked(AlertLevel.Warning, refusal ? "The robot refused the start" : "The robot stopped by itself",
                    $"{_firmwareNote} Check it before the next start.");
            }
        }

        var zerosBefore = _round == RoundPurpose.AfterRun ? _zerosBeforeRun : before is null ? null : new BalanceZeros(before.ZeroRoll, before.ZeroPitch);
        var moved = zerosBefore is { } z && (!z.Roll.Equals(info.ZeroRoll) || !z.Pitch.Equals(info.ZeroPitch));
        if (moved)
        {
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Balance zero changed",
                string.Create(CultureInfo.InvariantCulture, $"{zerosBefore!.Roll:0.00} and {zerosBefore.Pitch:0.00} -> {info.ZeroRoll:0.00} and {info.ZeroPitch:0.00}; RAM only, gone at switch-off"));
        }

        if (_round == RoundPurpose.AfterRun && _calibrationRan)
        {
            _calibrationRan = false;
            var auto = _autoCalibrating;
            _autoCalibrating = false;
            if (info.CalibrationRefused)
            {
                // The firmware says so itself (flag 16).
                RaiseAlertLocked(AlertLevel.Warning, "Calibration not taken",
                    string.Create(CultureInfo.CurrentCulture, $"The robot refused or cancelled it: it was not calm enough, or the result was more than 2° from the factory zeros. Its zeros are {info.ZerosText}."));
            }
            else if (moved)
            {
                RaiseAlertLocked(AlertLevel.Info, auto ? "Balance zero calibrated by the app" : "Balance zero calibrated",
                    string.Create(CultureInfo.CurrentCulture, $"The robot now balances to {info.ZerosText}. This lasts until it is switched off{(auto ? "; after the next switch-on the app calibrates it again in the first supervised run" : string.Empty)}."));
            }
            else
            {
                RaiseAlertLocked(AlertLevel.Warning, "Calibration: zero unchanged",
                    string.Create(CultureInfo.CurrentCulture, $"The robot reports no refusal, and its zeros are still {info.ZerosText}. Either the result was the same, or the command did not arrive."));
            }
        }
    }

    /// <summary>After a run on a reworked firmware the pages are turned once more: why it ended, and its zeros.</summary>
    private void ReadAfterRunLocked()
    {
        if (_firmware is not { IsReworked: true } || _link is null || _gainsState is GainsState.Failed or GainsState.None)
        {
            return;
        }

        RestartRoundLocked(RoundPurpose.AfterRun);
    }

    private void RestartRoundLocked(RoundPurpose purpose)
    {
        _round = purpose;
        _gainsState = GainsState.Waiting;
        _gainsRestSince = null;
        _gainsAwait = null;
        _gainsSeenLine = null;
        _gainsTurns = purpose is RoundPurpose.Belt or RoundPurpose.Trial ? SettingsPages : 0; // only page 6 or 5, then back
        _gainsWritten = 0;
        _gainsKept.Clear();
        _flagsRead = purpose == RoundPurpose.Belt;
        _beltRead = purpose == RoundPurpose.Trial;
    }

    private void ResetFirmwareLocked()
    {
        _firmware = null;
        _telemetry.Firmware = null;
        _round = RoundPurpose.Settings;
        _startByFrame = false;
        _startRefused = false;
        _calibrateRequested = null;
        _calibratingSince = null;
        _calibrationRan = false;
        _zerosBeforeRun = null;
        _trialReadAt = null;
        _trialUnread = false;
        _factoryZeroRequested = false;
        _firmwareNote = null;
        _autoCalibrationTried = false;
        _autoCalibrating = false;
        _drift.Clear();
        _beltWanted = null;
        _turn = null;
        _turnNote = null;
        ResetFastDataLocked(connection: true);
        ResetGyroLocked();
    }

    /// <summary>
    /// The automatic calibration is still owed in this connection: a 1.x firmware whose zeros were not calibrated since it was
    /// switched on. The open firmware finds its balance point itself in every run, so it is never asked.
    /// </summary>
    private bool AutoCalibrationDueLocked() =>
        !_autoCalibrationTried && _firmware is { CanCalibrate: true, IsOpen: false, ZeroCalibrated: false };

    /// <summary>
    /// Once per connection, in a supervised run, the app asks a reworked firmware 1.x to measure its balance zero (owner,
    /// 2026-12-14). Only once the reaction wheels stopped drifting with the stick released, and only through the same gate
    /// as the button. Whatever calm result the firmware takes is kept: the balance point moves by half a degree from run to
    /// run, so a fixed target threw good results away (owner, 2026-12-16). The firmware itself refuses more than 2° from
    /// the factory zeros.
    /// </summary>
    private void ConsiderAutoCalibrationLocked(long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (!AutoCalibrationDueLocked() || _calibrateRequested is not null || _calibratingSince is not null || _calibrationRan)
        {
            return;
        }

        if (!desired.IsNeutral || snapshot.Wheel is not { } a || snapshot.WheelB is not { } b || snapshot.WheelPeak >= CalibrationCalmWheel)
        {
            _drift.Clear();
            return;
        }

        if (snapshot.FastCount != _driftLine)
        {
            _driftLine = snapshot.FastCount;
            _drift.Add((now, a, b));
            _drift.RemoveAll(d => _time.GetElapsedTime(d.At, now) > DriftOver + DriftAverage);
        }

        if (_time.GetElapsedTime(_runStartedAt, now) < AutoCalibrateFrom
            || WheelDriftLocked(now) is not { } drift || drift > AutoDrift || CalibrateGateLocked(now, snapshot) is not null)
        {
            return;
        }

        _autoCalibrationTried = true;
        _autoCalibrating = true;
        _calibrateRequested = "automatic";
        _journal.Add(EventCategory.State, EventSeverity.Warning, "Automatic calibration asked for",
            string.Create(CultureInfo.InvariantCulture, $"zeros {_firmware!.ZeroRoll:0.00} and {_firmware.ZeroPitch:0.00}; reaction wheels {a} and {b}, drifted {drift:0.0} in {DriftOver.TotalSeconds:0} s; once per connection, RAM only"));
    }

    /// <summary>
    /// How far the reaction wheels' average of the last second is from their average three seconds earlier, the larger of
    /// the two; null until that much was seen.
    /// </summary>
    private double? WheelDriftLocked(long now)
    {
        var late = _drift.Where(d => _time.GetElapsedTime(d.At, now) <= DriftAverage).ToList();
        var early = _drift.Where(d => _time.GetElapsedTime(d.At, now) >= DriftOver).ToList();
        return late.Count < 3 || early.Count < 3
            ? null
            : Math.Max(Math.Abs(late.Average(d => d.A) - early.Average(d => d.A)), Math.Abs(late.Average(d => d.B) - early.Average(d => d.B)));
    }

    // ---- a refused start ----------------------------------------------------------------------------

    private void WatchStartTakenLocked(BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (!_startByFrame || _firmware is not { StartChecks: true })
        {
            return;
        }

        // With its motors off the firmware's wheels read exactly 0; any count at all means it runs. (StillWheel,
        // 2, is for "lying still" and missed the calm start of 19:24.)
        _wheelMoved |= snapshot.WheelPeak > 0 || (snapshot.Gyro ?? 0) != 0;
        if (_wheelMoved)
        {
            ExpectScaleLocked(now);
            if (_firmware is { WaitsToStart: true })
            {
                // 2.4.0 waited for its moment: the run, its time limit and the pattern's first step count from the catch, not from the frame.
                _runStartedAt = now;
                if (_patternStep is not null)
                {
                    EnterStepLocked(_patternResumedAt ?? 0, now); // (flight 10: a run that goes on at a block begins there)
                }
            }

            _startByFrame = false; // it runs
            if (_letGoOwed)
            {
                _letGoOwed = false;
                _startedEvent = true; // the robot has it: now "let go" is true
            }

            return;
        }

        if (_time.GetElapsedTime(_runStartedAt, now) < (_firmware is { WaitsToStart: true } ? RefusalAfterWait : RefusalAfter) || snapshot.FastCount - _startLine < RefusalLines)
        {
            return;
        }

        _startByFrame = false;
        _startRefused = true;
        var ran = _time.GetElapsedTime(_runStartedAt, now);
        _runFault = "The robot refused the start.";
        DisarmLocked("start refused");
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Run ended: the robot refused the start",
            string.Create(CultureInfo.InvariantCulture, $"no wheel moved in {ran.TotalSeconds:0.0} s; stop, then disarm"));
        RaiseAlertLocked(AlertLevel.Warning, "The robot refused the start",
            $"Its firmware checks a start: upright within {(_firmware.WideStart ? "4° sideways and 5° front to back" : _firmware.IsOpen ? "2° sideways and 3° front to back" : "3°")} of its zeros, still, all wheels still, battery above 23 V, and 2 seconds of lying still after a fault. Its motors are off. Lay it down still and the app reads the reason.");
    }

    // ---- the two zero commands -----------------------------------------------------------------------

    /// <summary>Why "calibrate" may not be sent now, or null.</summary>
    private string? CalibrateGateLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_firmware is not { CanCalibrate: true })
        {
            return _firmware is { IsReworked: true }
                ? _firmware.IsOpen && !_openFirmware ? OpenSupportOff : "This firmware version is newer than the app knows."
                : "Only a reworked firmware can calibrate its zero; this robot runs its stock firmware.";
        }

        if (_link?.Profile.Balance is not { } rules || !_armed || !_running || !_supervised)
        {
            return "Only while it balances in a supervised run.";
        }

        if (_calibratingSince is not null || _calibrateRequested is not null)
        {
            return "A calibration is running.";
        }

        if (_turn is not null)
        {
            return "Wait until the turn has ended.";
        }

        if (_time.GetElapsedTime(_runStartedAt, now) < rules.SettleBeforeMove)
        {
            return "Wait until it has balanced for a moment.";
        }

        if (!_intent.IsNeutral || _inputLocked)
        {
            return "Release all direction keys first.";
        }

        if (!snapshot.IsLive || snapshot.WheelPeak is not { } peak || peak >= CalibrationCalmWheel)
        {
            return $"The reaction wheels must be calm first (below {CalibrationCalmWheel}).";
        }

        var needed = FirmwareCalibrationTimeLocked() + CalibrationMargin + _link.Profile.Rules.MinFrameGap;
        return RunRemainingLocked() < needed
            ? string.Create(CultureInfo.CurrentCulture, $"Too little run time left: calibrating takes {needed.TotalSeconds:0} seconds. Choose a longer run.")
            : null;
    }

    private string? FactoryZeroGateLocked(TelemetrySnapshot snapshot) =>
        _firmware is not { CanCalibrate: true } ? "Only a reworked firmware has this command."
        : _factoryZeroRequested ? "Already asked for."
        : _gainsState is not (GainsState.Done or GainsState.Custom) ? "Wait until the settings were read."
        : !GainsMaySendLocked(snapshot) ? "Disarm and lay it down with its wheels still first."
        : null;

    private TimeSpan FirmwareCalibrationTimeLocked() => _firmware?.CalibrationTime ?? Devices.Unicycle.UnicycleFirmware.CalibrationTime;

    /// <summary>In a run, with the stick released: the calibrate frame goes out once, in place of one "released".</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateCalibrationLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (_supervised)
        {
            ConsiderAutoCalibrationLocked(now, snapshot, desired);
        }

        if (_calibratingSince is { } since)
        {
            if (!desired.IsNeutral)
            {
                _calibratingSince = null;
                _journal.Add(EventCategory.State, EventSeverity.Warning, "Calibration cancelled", "a direction was pressed");
            }
            else if (_time.GetElapsedTime(since, now) >= FirmwareCalibrationTimeLocked() + CalibrationMargin)
            {
                _calibratingSince = null;
                _calibrationRan = true;
                _journal.Add(EventCategory.State, EventSeverity.Info, "Calibration time is over", "the result is read after the run, lying still");
            }
        }

        if (_calibrateRequested is not { } source)
        {
            return null;
        }

        if (!desired.IsNeutral || CalibrateGateWhileWaitingLocked(now, snapshot) is not null)
        {
            _calibrateRequested = null;
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Calibration dropped", "it was no longer allowed when its turn came");
            return null;
        }

        var send = PrepareLocked(link, DriveCommand.Calibrate, $"calibrate ({source})", now, snapshot);
        if (send is not null)
        {
            _calibrateRequested = null;
            _calibratingSince = now;
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Calibration started",
                string.Create(CultureInfo.InvariantCulture, $"zeros now {_firmware!.ZeroRoll:0.00} and {_firmware.ZeroPitch:0.00}; RAM only"));
        }

        return send;
    }

    /// <summary>The same gate again when the frame's turn comes, without the "already asked" answer.</summary>
    private string? CalibrateGateWhileWaitingLocked(long now, TelemetrySnapshot snapshot)
    {
        var asked = _calibrateRequested;
        _calibrateRequested = null;
        var why = CalibrateGateLocked(now, snapshot);
        _calibrateRequested = asked;
        return why;
    }

    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateFactoryZeroLocked(IBikeLink link, long now, TelemetrySnapshot snapshot)
    {
        if (!_factoryZeroRequested)
        {
            return null;
        }

        _factoryZeroRequested = false;
        if (FactoryZeroGateLocked(snapshot) is { } why)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Factory zeros not sent", why);
            return null;
        }

        var send = PrepareLocked(link, DriveCommand.FactoryZero, "factory zeros", now, snapshot);
        if (send is null)
        {
            _factoryZeroRequested = true; // the line is busy: the next tick
            return null;
        }

        RestartRoundLocked(RoundPurpose.AfterZero);
        return send;
    }

    /// <summary>What the operator reads about a calibration under way; null when none.</summary>
    private string? CalibrationNoteLocked(long now) =>
        _calibratingSince is { } since
            ? string.Create(CultureInfo.CurrentCulture, $"Calibrating the balance zero: touch nothing for {Math.Max(0, (FirmwareCalibrationTimeLocked() - _time.GetElapsedTime(since, now)).TotalSeconds):0} s more.")
            : _calibrateRequested is not null ? "Calibration is about to start."
            : _calibrationRan ? "Calibration is over. The result is read after the run, once it lies still."
            : null;
}
