using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The gyro's scale and its calibration at a wall (open firmware 2.9.3 on; the owner's order F17, 2026-12-27; docs/firmware/APP-CHANGES.md, row 21).
/// <list type="bullet">
/// <item><b>The scale</b>, <c>79 78 66 LL RR</c>: only with the motors off and the robot not armed; by itself once after each connection, the value the
/// last calibration of this robot found, and at the end of a calibration. Never without a calibration. The robot says at the beginning of its next run
/// what it flies with (note 13), and that is held against what it was told.</item>
/// <item><b>The calibration sends nothing else</b>: motors off, not armed, the fast data on as in the test of the link. The app says what to do and
/// listens; <see cref="GyroCalibration"/> has the sums and no way to send.</item>
/// <item><b>Flight 6's day begins and ends with one.</b> The checklist is confirmed first, as for every flight; then the calibration, and the app arms
/// for the first run once the robot lies again. A calibration that is refused does not end the day: the runs fly without a new value.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>What is waited for is said again after this long without a step.</summary>
    internal static readonly TimeSpan GyroSaysAgain = TimeSpan.FromSeconds(20);

    /// <summary>A calibration in which nothing comes forward for this long is given up.</summary>
    internal static readonly TimeSpan GyroMost = TimeSpan.FromMinutes(4);

    /// <summary>The fast data must arrive within this time, and may stay away no longer.</summary>
    internal static readonly TimeSpan GyroNoData = TimeSpan.FromSeconds(20);

    /// <summary>The robot says what scale it flies with within this time after its wheels began to turn.</summary>
    internal static readonly TimeSpan ScaleTold = TimeSpan.FromSeconds(4);

    private enum FlightGyro
    {
        /// <summary>Not part of this flight, or done.</summary>
        None,

        /// <summary>Before the first run.</summary>
        First,

        /// <summary>After the last run.</summary>
        Last,
    }

    private readonly IGyroScaleStore? _scales;
    private GyroCalibration? _gyro;
    private long _gyroAt; // it last came forward, or was last said
    private long _gyroStep;
    private long _gyroHeard; // the last frame of fast data
    private int? _gyroTick;
    private string? _gyroNote; // how the last one ended
    private GyroResult? _gyroResult;
    private GyroScale? _scaleTold; // in this connection
    private bool _scaleOwed; // to be told as soon as it may be
    private bool _scaleLooked; // this connection's kept value was looked up
    private GyroScale? _scaleNew; // from a calibration, not told yet
    private long? _scaleWatch; // since when the run's own word is waited for
    private bool _calibratesFlight;
    private FlightGyro _flightGyro;
    private GyroResult? _flightFirstGyro;

    private bool TakesScaleLocked => _openFirmware && _firmware is { OpenCommands: true, TakesGyroScale: true };

    /// <summary>Why a calibration of the gyro would not begin right now; null when it would.</summary>
    public string? WhyNoGyroCalibration()
    {
        var snapshot = _telemetry.Snapshot();
        lock (_gate)
        {
            return _gyro is not null ? "A calibration of the gyro is on." : _flight is not null ? "The flight calibrates by itself." : GyroGateLocked(snapshot);
        }
    }

    /// <summary>
    /// The button: begins the calibration of the gyro. It arms nothing, starts nothing and moves nothing: the robot is turned by hand.
    /// </summary>
    public ArmResult CalibrateGyro(string source)
    {
        var result = new ArmResult(true, "Hold it upright, one side flat against a wall. The app says the rest.");
        var snapshot = _telemetry.Snapshot();
        Run(now =>
        {
            if ((_gyro is not null ? "A calibration of the gyro is on." : _flight is not null ? "The flight calibrates by itself." : GyroGateLocked(snapshot)) is { } why)
            {
                result = new ArmResult(false, why);
                return;
            }

            BeginGyroLocked(now, source);
        });
        return result;
    }

    /// <summary>Ends a calibration without a result. In a flight the runs go on without one.</summary>
    public void EndGyroCalibration(string source)
    {
        Run(now =>
        {
            if (_gyro is { } gyro)
            {
                GyroOverLocked(gyro, now, gyro.GiveUp($"Ended ({source})."));
            }
        });
    }

    private string? GyroGateLocked(TelemetrySnapshot snapshot) =>
        _link is not { IsConnected: true } || !snapshot.IsLive ? "Connect to the robot first."
        : _armed || _running ? "Disarm first: a calibration needs the motors off."
        : _firmware is not { IsOpen: true } ? "Only the open firmware takes the gyro's scale, from 2.9.3 on."
        : !_openFirmware ? OpenSupportOff
        : _firmware is not { OpenCommands: true, TakesGyroScale: true } ? string.Create(CultureInfo.InvariantCulture, $"The robot has firmware {_firmware.VersionText}; the gyro's scale needs 2.9.3.")
        : !_fastData ? "It reads the robot's fast data: switch that on (Settings, Experimental)."
        : _firmware.OnTrial == true ? "The firmware is on trial. Leave the robot lying still until it has confirmed itself."
        : GyroWaitsLocked(snapshot);

    /// <summary>What passes by itself: a stop on its way, the settings, the black box.</summary>
    private string? GyroWaitsLocked(TelemetrySnapshot snapshot) =>
        _stopRequested || !_stopConfirmed ? "Wait until the robot has confirmed its stop."
        : _gainsState is not (GainsState.Done or GainsState.Custom) ? "Leave the robot lying still until its settings were read."
        : _box is BoxStage.Wanted or BoxStage.Asked or BoxStage.Arriving ? "Leave the robot lying still until its black box is here."
        : !MotorsOffLocked(snapshot) ? "Its wheels still turn."
        : null;

    /// <summary>Not armed, no run, nothing owed, and by its readings no wheel turns.</summary>
    private bool MotorsOffLocked(TelemetrySnapshot snapshot) =>
        !_armed && !_running && !_balancing && !_stopRequested && _stopConfirmed && snapshot.IsLive
        && snapshot.Profile.Balance is { } rules && snapshot.WheelPeak <= rules.StartedWheel;

    private void BeginGyroLocked(long now, string source, string before = "")
    {
        // What it was told in this connection is what its direction is counted with while it is measured.
        _gyro = new GyroCalibration(_scaleTold ?? default, _firmware!.ZeroRoll, _firmware.ZeroPitch);
        (_gyroAt, _gyroStep, _gyroHeard, _gyroTick, _gyroNote) = (now, now, now, null, null);
        ResetFastDataLocked(connection: false);
        _journal.Add(EventCategory.State, EventSeverity.Warning, "Calibration of the gyro begun", $"{source}; motors off, not armed; measured with {(_scaleTold is { } told ? told.Text : "no scale told")}");
        SayLocked($"{before}The gyro's calibration. {GyroCalibration.AtTheWall}");
    }

    /// <summary>A new link, or none: what was told is not known to hold, and a calibration under way has lost its count.</summary>
    private void ResetGyroLocked()
    {
        if (_gyro is not null)
        {
            _gyro = null;
            _gyroNote = "The calibration of the gyro broke off: the link was lost.";
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Calibration of the gyro broke off", "the link was lost");
            SayLocked(_flight is not null ? "The link dropped. The calibration begins again. Lay it down." : "The link dropped. The calibration is off.");
        }

        (_scaleTold, _scaleOwed, _scaleLooked, _scaleNew, _scaleWatch) = (null, false, false, null, null);
    }

    /// <summary>The firmware restarted with the link held (its trial is over): its memory is empty again.</summary>
    private void ScaleForgottenLocked() => (_scaleTold, _scaleLooked) = (null, false);

    /// <summary>Not armed, with nothing else to send: the scale if it is owed, else what a calibration needs.</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateGyroLocked(IBikeLink link, long now, TelemetrySnapshot snapshot)
    {
        if (!TakesScaleLocked)
        {
            return null;
        }

        if (!_scaleLooked && _gainsState is GainsState.Done or GainsState.Custom && _firmware is not { OnTrial: true })
        {
            _scaleLooked = true;
            _scaleNew = _scales?.Read(link.Bike);
            _scaleOwed = _scaleNew is not null;
        }

        if (_scaleOwed && _scaleNew is { } scale && MotorsOffLocked(snapshot))
        {
            var send = PrepareLocked(link, DriveCommand.Scale(scale), "the gyro's scale from its last calibration", now, snapshot);
            if (send is not null)
            {
                (_scaleTold, _scaleNew, _scaleOwed) = (scale, null, false);
                _journal.Add(EventCategory.State, EventSeverity.Info, "The robot was told its gyro's scale", $"{scale.Text}; RAM only, gone at switch-off");
            }

            return send;
        }

        if (_gyro is not { } gyro)
        {
            return null;
        }

        if (snapshot.LastFrame is { Tick: { } tick } frame && tick != _gyroTick)
        {
            (_gyroTick, _gyroHeard) = (tick, now);
            if (gyro.Take(frame) is { } say)
            {
                (_gyroAt, _gyroStep) = (now, now);
                if (gyro.Over)
                {
                    GyroOverLocked(gyro, now, say);
                    return null;
                }

                _journal.Add(EventCategory.State, EventSeverity.Info, "Calibration of the gyro", say);
                SayLocked(say);
            }
        }

        if (_time.GetElapsedTime(_gyroHeard, now) >= GyroNoData)
        {
            GyroOverLocked(gyro, now, gyro.GiveUp("The robot's fast data does not arrive."));
            return null;
        }

        if (_time.GetElapsedTime(_gyroStep, now) >= GyroMost)
        {
            GyroOverLocked(gyro, now, gyro.GiveUp("Nothing came forward for four minutes."));
            return null;
        }

        if (_time.GetElapsedTime(_gyroAt, now) >= GyroSaysAgain && !gyro.Turning)
        {
            _gyroAt = now;
            SayLocked(gyro.Again);
        }

        return EvaluateFastDataLocked(link, now, snapshot, idle: true);
    }

    private void GyroOverLocked(GyroCalibration gyro, long now, string say)
    {
        _gyro = null;
        _gyroNote = say;
        _gyroResult = gyro.Result ?? _gyroResult;
        if (gyro.Result is { } result)
        {
            _journal.Add(EventCategory.State, EventSeverity.Warning, "The gyro is calibrated", $"{result.Scale.Text}; {result.Detail}");
            if (_link is { } link)
            {
                _scales?.Keep(link.Bike, result.Scale);
            }

            (_scaleNew, _scaleOwed, _scaleLooked) = (result.Scale, true, true);
        }
        else
        {
            _journal.Add(EventCategory.State, EventSeverity.Warning, "The gyro is not calibrated", say);
        }

        switch (_flight is null ? FlightGyro.None : _flightGyro)
        {
            case FlightGyro.First:
                (_flightGyro, _flightFirstGyro) = (FlightGyro.None, gyro.Result);
                say = gyro.Result is not null ? $"{say} Lay it down." : $"{say} The runs go on without it. Lay it down.";
                break;

            case FlightGyro.Last:
                _flightGyro = FlightGyro.None;
                say = $"{say} {ComparedLocked(gyro.Result)} The flight is flown.";
                EndFlightLocked("its list is flown");
                _flightNote = $"{_flightNote} {_gyroNote}";
                break;
        }

        _gyroNote = say;
        SayLocked(say);
    }

    /// <summary>The day's two calibrations side by side, for the ear and the log.</summary>
    private string ComparedLocked(GyroResult? last)
    {
        if (_flightFirstGyro is not { } first || last is null)
        {
            return "There is only one calibration of this day.";
        }

        var apart = last.Scale.Apart(first.Scale);
        var agree = apart <= GyroCalibration.Agrees;
        _journal.Add(EventCategory.State, agree ? EventSeverity.Info : EventSeverity.Warning, agree ? "The day's two calibrations agree" : "The day's two calibrations do not agree",
            string.Create(CultureInfo.InvariantCulture, $"before the runs {first.Scale.Text}, after them {last.Scale.Text}: {apart:0.00} per cent apart, {GyroCalibration.Agrees:0.0} allowed"));
        return string.Create(CultureInfo.InvariantCulture, $"Before the runs it was {GyroScale.Percent(first.Scale.Left):0.0} and {GyroScale.Percent(first.Scale.Right):0.0} per cent. {(agree ? "They agree." : $"They are {apart:0.0} per cent apart. That is too much.")}");
    }

    /// <summary>
    /// The flight's own calibrations: true while one is due or on, and then no run is armed. The first begins once the checklist was confirmed, the
    /// last once the black box of the last run is here.
    /// </summary>
    private bool FlightCalibratesLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_flightGyro == FlightGyro.None)
        {
            return false;
        }

        if (_gyro is not null)
        {
            _flightWhy = "the calibration of the gyro";
            return true;
        }

        _flightWhy = FlightWaitsForLocked(snapshot, out var say);
        if (_flightWhy is not null)
        {
            FlightSaysWhyLocked(now, say);
            return true;
        }

        if (GyroGateLocked(snapshot) is { } why)
        {
            if (GyroWaitsLocked(snapshot) is not null)
            {
                _flightWhy = why;
                return true; // it passes
            }

            _journal.Add(EventCategory.State, EventSeverity.Warning, "The flight goes on without a calibration", why);
            var last = _flightGyro == FlightGyro.Last;
            _flightGyro = FlightGyro.None;
            if (last)
            {
                EndFlightLocked("its list is flown");
                SayLocked("The flight is flown.");
            }

            return last;
        }

        _flightWaitsSince = null;
        BeginGyroLocked(now, _flightGyro == FlightGyro.First ? "before the flight's first run" : "after the flight's last run");
        return true;
    }

    /// <summary>In a run: what the robot says it flies with, held against what it was told.</summary>
    private void WatchScaleLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_scaleWatch is not { } since)
        {
            return;
        }

        if (snapshot.Told.Scale is { Last: { } note } && snapshot.Told.Scale.Count > _scaleNotes)
        {
            _scaleWatch = null;
            var flown = new GyroScale(note.A, note.B);
            if (flown != _scaleTold)
            {
                ScaleMissingLocked($"It says that it flies with {flown.Text}, and it was told {_scaleTold?.Text ?? "nothing"}.");
            }
        }
        else if (snapshot.FastData is not { PerSecond: > 0 })
        {
            _scaleWatch = now; // it cannot say so without its fast data
        }
        else if (_time.GetElapsedTime(since, now) >= ScaleTold)
        {
            _scaleWatch = null;
            ScaleMissingLocked("It did not say what scale of its gyro it flies with, so it flies without the calibration.");
        }
    }

    private long _scaleNotes;

    private void ScaleMissingLocked(string what)
    {
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The run flies without its calibration", what);
        RaiseAlertLocked(AlertLevel.Warning, "The run flies without its calibration", $"{what} The run goes on; its turns are counted with the gyro as it is.");
    }

    /// <summary>With the first turn of its wheels. A calibration was made, or none: only then is there a word to wait for.</summary>
    private void ExpectScaleLocked(long now)
    {
        if (_scaleTold is not null || (FlightDayLocked && _gyroResult is not null && TakesScaleLocked))
        {
            _scaleWatch = now;
        }
    }

    private string? GyroTextLocked() => _gyro?.Text ?? _gyroNote;

    private string? GyroScaleTextLocked() =>
        !TakesScaleLocked ? null
        : _scaleTold is { } told ? $"The robot was told its gyro's scale: {told.Text} (left, right)."
        : _scaleOwed ? "The robot is told its gyro's scale once its motors are off."
        : "Its gyro was not calibrated yet: the robot is told no scale.";
}
