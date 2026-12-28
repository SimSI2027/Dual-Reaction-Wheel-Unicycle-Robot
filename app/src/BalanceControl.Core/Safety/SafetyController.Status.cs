using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging;

namespace BalanceControl.Core.Safety;

/// <summary>What the app is told: the status, its change event, and keeping the PC awake.</summary>
public sealed partial class SafetyController
{
    private SafetyStatus StatusLocked() => new()
    {
        IsConnected = _link is { IsConnected: true },
        IsArmed = _armed,
        Mode = _armed ? _mode : null,
        Current = _current,
        Intent = _armed ? _intent : DriveIntent.None,
        StopConfirmed = _stopConfirmed,
        StopAcknowledged = _stopAcknowledged,
        LooksActive = _balancing,
        InputLocked = _inputLocked,
        FocusLost = _armed && _focusLost,
        Stranded = _stranded,
        PauseNote = _pauseNote,
        Baseline = _baseline,
        Lockout = _lockout,
        Alert = _alert,
        LastTx = _lastTx,
        TxCount = _txCount,
        SupervisedOn = _supervised,
        IsRunning = _running,
        RunLimit = RunLimitLocked(_link?.Profile ?? _telemetry.Profile),
        RunRemaining = _running ? RunRemainingLocked() : null,
        RunElapsed = _running ? _time.GetElapsedTime(_runStartedAt) : null,
        LastRun = _outcome,
        StartGate = _startGate,
        AutoStart = _autoStart,
        WideStart = WideStartLocked,
        StartTone = _armed && !_running ? _startTone : null,
        RunAgainOn = _runAgain,
        CanArmAgain = AgainRefusedLocked() is null,
        CountdownOn = _countdownOn,
        BenchDayOn = _benchDay,
        LeanStop = _link?.Profile.Balance is { } balance ? StopLeanLocked(balance) : null,
        LabKept = _labKept,
        CountdownAsked = _countAsked,
        CountingDown = _countdown.IsCounting,
        Gains = _gainsState,
        GainsNote = GainsNoteLocked(),
        Firmware = _firmware,
        FirmwareNote = _firmwareNote,
        TrialUnread = _trialUnread,
        CalibrationNote = CalibrationNoteLocked(_time.GetTimestamp()),
        Calibrating = _calibratingSince is not null || _calibrateRequested is not null,
        Turning = _turn is not null,
        TurnNote = _turnNote,
        PatternOn = _pattern is not null,
        PatternName = _pattern?.Name,
        PatternPlaying = _patternStep is not null,
        PatternText = PatternTextLocked(),
        HoldsWithoutLink = _gap is { BackAt: null },
        StopKept = _gap is { StopKept: true },
        FlightOn = _flight is not null,
        FlightText = FlightTextLocked(),
        FlightDay = FlightDayLocked,
        HomeText = HomeTextLocked(_telemetry.Snapshot()),
        ToldText = _toldText,
        ComingHome = _home is not null,
        CanComeHome = HomeGateLocked() is null,
        BlackBoxNote = BoxNoteLocked(_telemetry.Snapshot()),
        GyroCalibrating = _gyro is not null,
        GyroText = GyroTextLocked(),
        GyroScaleText = GyroScaleTextLocked(),
        Laws = LawsLocked ? LawText(_lawInUse) : null,
        OpenFirmwareSupport = _openFirmware,
        LastAccepted = _lastAccepted,
        Policy = _policy,
        Profile = _link?.Profile ?? _telemetry.Profile,
    };

    private void Notify()
    {
        bool armed;
        object signature;
        lock (_gate)
        {
            armed = _armed;
            signature = (_armed, _mode, _alert, _lockout, (_stopConfirmed, _stopAcknowledged, _balancing), _current, _inputLocked, _pauseNote, _baseline, _link, _policy, _stranded, _focusLost, (_supervised, _running, _runLimit, _startGate, _gainsState, _countdownOn, _countAsked, _benchDay), (_firmware, _firmwareNote, _calibratingSince, _calibrationRan, _round, _trialUnread, _outcome), (_turn?.Stage, _turnNote, _openFirmware, _pattern, _patternStep, _patternRunsMade, _patternNote), (_box, _boxNote, _lawInUse, _roam?.Stage, _roam?.Legs, _toldText, _line?.Since, _gap?.StopKept, _gap?.BackAt is null));
            if (Equals(signature, _signature))
            {
                signature = null!;
            }
            else
            {
                _signature = signature;
            }
        }

        SyncMarker();
        SetKeepAwake(armed);
        if (signature is not null)
        {
            try
            {
                Changed?.Invoke(this, EventArgs.Empty);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "A listener of the safety state failed");
            }
        }
    }

    private void SetKeepAwake(bool on)
    {
        lock (_awakeGate)
        {
            if (_keepAwakeOn == on)
            {
                return;
            }

            _keepAwakeOn = on;
            try
            {
                _keepAwake.Set(on);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Keep-awake change failed");
            }
        }
    }

    private static string Describe(IDeviceProfile profile, DriveMode mode) =>
        profile.Modes.FirstOrDefault(m => m.Mode == mode) is { } info ? $"{info.Title} mode ({info.Summary.TrimEnd('.').ToLowerInvariant()})" : mode.ToString();

    private static string Fmt(double? value) =>
        value?.ToString("0.0", CultureInfo.InvariantCulture) ?? "unknown";

    /// <summary>"bike", "unicycle": the device in use, for messages.</summary>
    private string NameLocked() =>
        (_link?.Profile ?? (_earlier is { } earlier ? DeviceProfiles.Find(earlier.ProfileId) : null) ?? _telemetry.Profile).ShortName;

    private static string Received(TelemetrySnapshot s) => s.Profile.Balance is null
        ? $"roll {Fmt(s.Roll)} gyro {s.Gyro} wheel {s.Wheel}"
        : $"lean {Fmt(s.Roll)} pitch {Fmt(s.Pitch)} reaction wheels {s.Wheel} {s.WheelB} drive {s.Gyro}";

    private static string AgeMs(TelemetrySnapshot snapshot) =>
        snapshot.Age == TimeSpan.MaxValue ? "∞" : ((int)snapshot.Age.TotalMilliseconds).ToString(CultureInfo.InvariantCulture);
}
