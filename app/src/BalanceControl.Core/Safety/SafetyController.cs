using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The only code that transmits to a robot. The firmware has no timeout, so the PC owns safety
/// (docs/guides/safety.md, Phase 4). Enforced here, whatever the UI does:
/// <list type="bullet">
/// <item>only drive frames within the hard caps, built from an intent and the <see cref="DrivePolicy"/>;</item>
/// <item>nothing moves until the operator arms Bench or Floor mode, with every readiness check passing;</item>
/// <item>dead-man: the command is resent every 200 ms; no input for 300 ms, all keys released or focus
/// lost means stop; movement resumes only after every key was released;</item>
/// <item>e-stop sends stop at once and disarms;</item>
/// <item>BLE error, stale telemetry (&gt; 300 ms), battery below 3.7, a PID change, garbled telemetry or the
/// wrong posture: stop first, then disarm;</item>
/// <item>frames are at least 50 ms apart, one per write; a failed stop is retried three times, reported,
/// and then tried again every second for as long as the link is up;</item>
/// <item>any exception inside the safety check itself stops and disarms (fail-safe);</item>
/// <item>a monitor-only device is never written to, not even with a stop;</item>
/// <item>a lost link lands disarmed; after a reconnect only a stop is sent, and only if the last stop
/// was not confirmed or the robot looks active;</item>
/// <item>"stopped" is never claimed: a message says what was sent or acknowledged, and an acknowledged
/// stop counts for nothing while the readings show a robot that still balances;</item>
/// <item>every transmitted frame is journaled next to the telemetry at that moment.</item>
/// </list>
/// A device that is started and stopped by command (<see cref="BalanceRules"/>) takes the second path,
/// in SafetyController.Balance.cs, with the same stop, retry and reconnect logic.
/// </summary>
public sealed partial class SafetyController : IDisposable
{
    private readonly object _gate = new();
    private readonly object _awakeGate = new();
    private readonly ConnectionManager _connection;
    private readonly TelemetryMonitor _telemetry;
    private readonly EventJournal _journal;
    private readonly IKeepAwake _keepAwake;
    private readonly TimeProvider _time;
    private readonly ILogger _logger;
    private readonly ITimer _timer;
    private readonly List<TaskCompletionSource<bool>> _stopWaiters = [];

    private IBikeLink? _link;
    private bool _armed;
    private DriveMode _mode;
    private DrivePolicy _policy = DrivePolicy.Default;
    private DriveIntent _intent;
    private long _intentAt;
    private bool _inputLocked = true;
    private string? _pauseNote;
    private DriveCommand _current;
    private DriveCommand? _lastSent;
    private long _lastSendStart;
    private long? _lastTxEnd;
    private bool _inFlight;
    private bool _stopRequested;
    private string _stopReason = "stop";
    private int _stopFailures;
    private bool _stopConfirmed = true;
    private TuningSnapshot? _baseline;
    private string? _lockout;
    private double? _refRoll;
    private bool _wasLive;
    private SafetyAlert? _alert;
    private TxRecord? _lastTx;
    private DateTimeOffset? _lastAccepted;
    private long _txCount;
    private long _noteCount;
    private bool _keepAwakeOn;
    private object? _signature;
    private long _stopFailedAt;
    private DiscoveredBike? _owedTo;
    private bool _stopAcknowledged; // by the robot connected now, with nothing sent since that could move it
    private DiscoveredBike? _lost; // the robot whose link dropped, until a link is back
    private string? _stranded;
    private bool _focusLost;
    private bool _failSafe;
    private long _activeAt; // the last time the operator did something while armed
    private SafetyAlert? _lossAlert; // promises a reconnect; corrected when the app stops trying
    private string _lossText = string.Empty;
    private readonly IStopMarker? _marker;
    private readonly object _markerGate = new();
    private OwedStop? _earlier; // owed by a robot that is not connected: an earlier session's, or a stranded one
    private OwedStop? _marked; // what the marker says
    private DateTimeOffset _owedSince;
    private int _linkSession;
    private readonly List<(IBikeLink Link, long Began, string Text)> _unanswered = []; // writes the app stopped waiting for, until their answer or failure comes
    private IBikeLink? _deadLine; // the link to close and make again, once outside the lock
    private bool _remade; // the app closed the link itself, to make it again
    private bool _disposed;

    public SafetyController(
        ConnectionManager connection,
        TelemetryMonitor telemetry,
        EventJournal journal,
        IKeepAwake keepAwake,
        TimeProvider time,
        ILogger<SafetyController>? logger = null,
        BalancePointCheck? balancePoint = null,
        IStopMarker? marker = null,
        IGyroScaleStore? scales = null)
    {
        _scales = scales;
        _balancePoint = balancePoint;
        _countdown = new CountdownStart(time);
        _connection = connection;
        _telemetry = telemetry;
        _journal = journal;
        _keepAwake = keepAwake;
        _time = time;
        _logger = logger ?? NullLogger<SafetyController>.Instance;
        _marker = marker;
        _earlier = _marked = marker?.Read();
        if (_earlier is { } earlier)
        {
            _stopConfirmed = false;
            _journal.Add(EventCategory.Safety, EventSeverity.Error, $"{earlier.Name} never confirmed its stop",
                string.Create(CultureInfo.InvariantCulture, $"from an earlier session ({earlier.Since.ToLocalTime():yyyy-MM-dd HH:mm}); the app closed or crashed before the stop was confirmed"));
            RaiseAlertLocked(AlertLevel.Critical, "An earlier stop was not confirmed",
                $"The app ended before {earlier.Name} confirmed its stop. It may still be moving: switch it off. Dismiss this message once it is off. If you connect to it instead, the app sends a stop first.");
        }

        _connection.LinkUp += OnLinkUp;
        _connection.LinkDown += OnLinkDown;
        _connection.Changed += OnConnectionChanged;
        _connection.StopOwed = () =>
        {
            lock (_gate)
            {
                return !_stopConfirmed;
            }
        };
        _timer = time.CreateTimer(_ => Tick(), null, SafetyLimits.TickInterval, SafetyLimits.TickInterval);
    }

    /// <summary>Raised when the arm state, alert, lockout or confirmed-stop state changes.</summary>
    public event EventHandler? Changed;

    public DrivePolicy Policy
    {
        get
        {
            lock (_gate)
            {
                return _policy;
            }
        }

        set
        {
            lock (_gate)
            {
                _policy = value;
            }

            Notify();
        }
    }

    /// <summary>
    /// Changes every time the link comes up or goes down. What the operator confirmed for one link
    /// session (the arm checklist) does not carry over to the next: the robot may have been moved.
    /// </summary>
    public int LinkSession => Volatile.Read(ref _linkSession);

    public bool IsArmed
    {
        get
        {
            lock (_gate)
            {
                return _armed;
            }
        }
    }

    public SafetyStatus Status
    {
        get
        {
            lock (_gate)
            {
                return StatusLocked();
            }
        }
    }

    // ---- operator actions ---------------------------------------------------------------

    /// <summary>Every condition for arming in <paramref name="mode"/>, with plain explanations.</summary>
    public Readiness CheckReadiness(DriveMode mode)
    {
        var snapshot = _telemetry.Snapshot();
        lock (_gate)
        {
            return ReadinessLocked(mode, snapshot);
        }
    }

    /// <summary>Arms the controller. Movement is still held until every key has been released.</summary>
    public ArmResult Arm(DriveMode mode, bool confirmed)
    {
        var snapshot = _telemetry.Snapshot();
        ArmResult result;
        lock (_gate)
        {
            if (!confirmed)
            {
                return new ArmResult(false, "Confirm the checklist first.");
            }

            result = ArmLocked(mode, snapshot);
            if (result.Success)
            {
                FlightArmedByHandLocked(mode);
            }
        }

        RaiseRunEvents(); // what a flight says at its first arming
        Notify();
        return result;
    }

    private ArmResult ArmLocked(DriveMode mode, TelemetrySnapshot snapshot)
    {
        {
            if (_armed)
            {
                return new ArmResult(false, "Already armed.");
            }

            if (_gyro is not null)
            {
                return new ArmResult(false, "A calibration of the gyro is on. End it first, or bring it to its end.");
            }

            var readiness = ReadinessLocked(mode, snapshot);
            if (!readiness.CanArm)
            {
                var failure = readiness.FirstFailure!;
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, $"Arming refused: {failure.Title}", failure.Detail);
                return new ArmResult(false, failure.Detail);
            }

            _armed = true;
            _mode = mode;
            _intent = DriveIntent.None;
            _intentAt = 0;
            _inputLocked = true;
            _pauseNote = null;
            _stopRequested = false;
            _startRequested = null;
            _armedAt = _activeAt = _time.GetTimestamp();
            _seenLying = false;
            ResetFastDataLocked(connection: false);
            _outcome = null;
            _lastSent = null;
            _refRoll = snapshot.Roll;
            if (_alert is { Level: not AlertLevel.Critical })
            {
                _alert = null;
            }

            _journal.Add(EventCategory.State, EventSeverity.Info, $"Armed: {Describe(snapshot.Profile, mode)}",
                $"{snapshot.Profile.DisplayName}; {(snapshot.Profile.Balance is null ? $"speed {DriveCommand.FormatValue(_policy.EffectiveSpeed(snapshot.Profile.Caps))}" : $"run limit {RunLimitLocked(snapshot.Profile).TotalSeconds:0} s")}, {snapshot.Profile.Labels.Attitude.ToLowerInvariant()} {Fmt(snapshot.Roll)}, battery {snapshot.BatteryRaw}");
            return new ArmResult(true, $"Armed: {Describe(snapshot.Profile, mode)}.");
        }
    }

    /// <summary>How long after the end of a run <see cref="ArmAgain"/> may arm on the strength of the checklist confirmed before that run.</summary>
    public static readonly TimeSpan AgainWithin = TimeSpan.FromMinutes(3);

    private bool _runAgain; // the app's setting; it stays with the next link
    private (DriveMode Mode, int LinkSession, long EndedAt)? _again; // the last run that began under a confirmed checklist, in which link session

    /// <summary>
    /// The app's setting "Run again with Enter" (owner's order F6, 2026-12-23): off unless the owner turned it on. Refused while armed.
    /// </summary>
    public bool SetRunAgain(bool on)
    {
        var accepted = false;
        Run(_ =>
        {
            accepted = on == _runAgain || !_armed;
            if (accepted && on != _runAgain)
            {
                _runAgain = on;
                _journal.Add(EventCategory.Safety, EventSeverity.Info, on ? "Run again with Enter: ON" : "Run again with Enter: off");
            }
        });
        return accepted;
    }

    /// <summary>
    /// Arms again for one more run, without the dialog: a second run right after a fall needs no walk back to the PC (owner's order F6, 2026-12-23).
    /// It stands on the checklist that was confirmed, point by point, before the run that just ended, and so it is taken only: with the setting on;
    /// for a device that balances; in the same link session; within <see cref="AgainWithin"/> of that run's end, so that he has not left the robot;
    /// and with every readiness check of <see cref="Arm"/>. Nothing else changes: the start by itself still wants to see the robot lying first,
    /// and every stop holds. For a deliberate key press at the robot (Enter on the wireless keyboard): never called for a voice, a script or a timer.
    /// </summary>
    public ArmResult ArmAgain(string source)
    {
        DriveMode mode;
        lock (_gate)
        {
            if (AgainRefusedLocked() is { } why)
            {
                return new ArmResult(false, why);
            }

            mode = _again!.Value.Mode;
        }

        var result = Arm(mode, confirmed: true);
        if (result.Success)
        {
            lock (_gate)
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, $"Armed again ({source})",
                    "without the dialog: the checklist confirmed before the last run stands, the robot was not left");
            }
        }

        return result;
    }

    /// <summary>Why <see cref="ArmAgain"/> would be refused now, apart from the readiness checks; null: it may be tried.</summary>
    private string? AgainRefusedLocked() =>
        !_runAgain ? "Run again with Enter is off (Settings)."
        : _armed ? "Already armed."
        : _link?.Profile.Balance is null ? "Only for a robot that balances."
        : _again is not { } last || last.LinkSession != LinkSession ? "No run yet in this connection: arm with the checklist."
        : _time.GetElapsedTime(last.EndedAt) > AgainWithin ? "The last run ended more than three minutes ago: arm with the checklist."
        : null;

    /// <summary>The operator disarms: stop first, then disarm.</summary>
    public void Disarm(string reason = "by the operator")
    {
        Run(now =>
        {
            if (!_armed)
            {
                return;
            }

            DisarmLocked("disarm");
            _journal.Add(EventCategory.State, EventSeverity.Info, $"Stop and disarm ({reason})");
        });
    }

    /// <summary>E-stop: send stop immediately (also when disarmed) and disarm. It ends a flight that runs itself.</summary>
    public void EmergencyStop(string source) => EmergencyStop(source, space: false);

    /// <summary>E-stop: send stop immediately (also when disarmed) and disarm.</summary>
    /// <param name="space">
    /// It was the Space key. The owner's decision (F9, 2026-12-24): while the robot is armed or running, Space stops it and ends the flight, as
    /// ever; between two runs of a flight, with the robot not armed, Space sends its stop and the flight stays. Every other stop ends the flight.
    /// </param>
    public void EmergencyStop(string source, bool space)
    {
        Run(now =>
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, $"Emergency stop ({source})");
            if (!space || _armed || _running)
            {
                EndFlightLocked($"stopped ({source})");
            }
            else if (_flight is not null)
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Info, "The flight stays", "Space between two runs, the robot not armed: a stop is sent, nothing else (the owner's decision, F9)");
            }

            if (_gyro is { } gyro && _flight is null)
            {
                GyroOverLocked(gyro, now, gyro.GiveUp($"Stopped ({source})."));
            }

            if (_armed)
            {
                _stopSource = source;
                DisarmLocked("e-stop");
            }

            _inputLocked = true;
            if (_link is { IsConnected: true, Profile.Commands: CommandSupport.MonitorOnly } monitored)
            {
                RaiseAlertLocked(AlertLevel.Warning, "Nothing was sent",
                    $"{monitored.Profile.DisplayName} is monitor only, so the app cannot stop it. Use its power switch.");
            }
            else if (_link is { IsConnected: true })
            {
                RequestStopLocked("e-stop");
            }
            else if (_gap is { StopKept: true })
            {
                StopKeptAlertLocked();
            }
            else if (!_stopConfirmed)
            {
                RaiseAlertLocked(AlertLevel.Critical, "Not connected",
                    $"The stop could not be sent. If the {NameLocked()} is moving, switch it off.");
            }
        });
    }

    /// <summary>Called by every input source while it is being polled (keyboard, pad, gamepad).</summary>
    public void ReportInput(DriveIntent intent)
    {
        Run(now =>
        {
            if (!_armed)
            {
                return;
            }

            _intent = intent;
            _intentAt = now;
            if (!intent.IsNeutral)
            {
                _activeAt = now;
            }
        });
    }

    /// <summary>
    /// In a flight that runs itself, in place of <see cref="ReportInput"/> while the window is not in front or the Drive page was left: the
    /// app's own loop is alive and no key counts. It keeps the dead-man what it is for: a frozen app still ends the run within 300 ms.
    /// </summary>
    public void ReportAlive()
    {
        Run(now =>
        {
            if (_armed && _flight is not null)
            {
                _intent = DriveIntent.None;
                _intentAt = now;
            }
        });
    }

    /// <summary>All inputs released, or they no longer count (page left): stop, keep armed.</summary>
    public void ReleaseInput(string why)
    {
        Run(now =>
        {
            if (!_armed)
            {
                return;
            }

            ReleaseLocked(why);
        });
    }

    /// <summary>The app window lost focus: stop, and require every key to be released again.</summary>
    public void OnFocusLost()
    {
        Run(now =>
        {
            if (!_armed)
            {
                return;
            }

            if (_flight is not null && _intent.IsNeutral)
            {
                // The owner's order F8: losing the window's focus must not end a flight. Nothing is held in a flight, so nothing has to be let
                // go of; the window's own heartbeat (ReportAlive) keeps the dead-man, and the app takes Space from anywhere meanwhile.
                if (!_focusLost)
                {
                    _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Window lost focus: the flight goes on", "Space stops it from any window while the flight is on");
                }

                _focusLost = true;
                return;
            }

            if (_intent.IsNeutral && !_focusLost)
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Info, "Window lost focus: input locked");
            }

            ReleaseLocked("window lost focus");
            _focusLost = true;
        });
    }

    /// <summary>
    /// App closing, system suspend, unhandled exception or disconnect: disarm and send stop, then wait
    /// for the bike to acknowledge it. Returns true if the stop is confirmed.
    /// </summary>
    public async Task<bool> StopAndDisarmAsync(string reason, TimeSpan timeout)
    {
        TaskCompletionSource<bool>? waiter = null;
        var confirmed = true;
        Run(now =>
        {
            if (_armed)
            {
                DisarmLocked("closing");
                _journal.Add(EventCategory.State, EventSeverity.Info, $"Stop and disarm ({reason})");
            }

            _inputLocked = true;
            if (_link is not { IsConnected: true, Profile.Commands: not CommandSupport.MonitorOnly } link)
            {
                confirmed = _stopConfirmed;
                return;
            }

            if (link.Profile.Balance is not null && _stopConfirmed && !_stopRequested)
            {
                // The app never started it. It may have been started at its own button, and then a
                // stop would drop it: closing a connection that only watched sends nothing.
                confirmed = true;
                return;
            }

            RequestStopLocked("closing");
            waiter = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            _stopWaiters.Add(waiter);
        });

        if (waiter is null)
        {
            return confirmed;
        }

        try
        {
            return await waiter.Task.WaitAsync(timeout, _time).ConfigureAwait(false);
        }
        catch (TimeoutException)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Error, "Stop not confirmed in time", reason);
            return false;
        }
    }

    /// <summary>Stop, disarm, then close the connection (a stop always goes before a disconnect).</summary>
    public async Task<bool> DisconnectAsync(string reason = "by the operator")
    {
        var confirmed = await StopAndDisarmAsync("disconnect", TimeSpan.FromSeconds(2)).ConfigureAwait(false);
        if (!confirmed)
        {
            Run(_ => RaiseAlertLocked(AlertLevel.Critical, "Stop not confirmed",
                $"The {NameLocked()} did not acknowledge the stop before disconnecting. If it is moving, switch it off."));
        }

        await _connection.DisconnectAsync(reason).ConfigureAwait(false);
        return confirmed;
    }

    public void DismissAlert()
    {
        Run(_ =>
        {
            _alert = null;
            if (_stranded is { } name)
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Info, $"Acknowledged: {name} is switched off");
                _stranded = null;
                _earlier = null;
            }
            else if (_earlier is { } earlier)
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Info, $"Acknowledged: {earlier.Name} is switched off");
                _earlier = null;
                _stopConfirmed = true;
            }
        });
    }

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _timer.Dispose();
        _connection.LinkUp -= OnLinkUp;
        _connection.LinkDown -= OnLinkDown;
        _connection.Changed -= OnConnectionChanged;
        _connection.StopOwed = null;
        SetKeepAwake(false);
    }

    // ---- loop ---------------------------------------------------------------------------

    /// <summary>One evaluation; runs every 20 ms from the timer. Public for tests and diagnostics.</summary>
    internal void Tick()
    {
        try
        {
            Run(_ => { });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Safety tick failed");
        }
    }

    /// <summary>
    /// Applies <paramref name="change"/> and evaluates the state under the lock, then starts at most
    /// one write and raises <see cref="Changed"/> outside the lock.
    /// </summary>
    private void Run(Action<long> change)
    {
        (IBikeLink Link, DriveFrame Frame, string Reason)? send;
        IBikeLink? dead;
        string deadWhy;
        TimeSpan? deadPause;
        bool cutPause;
        lock (_gate)
        {
            var now = _time.GetTimestamp();
            try
            {
                var snapshot = _telemetry.Snapshot();
                change(now);
                send = EvaluateLocked(now, snapshot);
                _failSafe = false;
            }
            catch (Exception ex)
            {
                send = FailSafeLocked(now, ex);
            }

            (dead, _deadLine) = (_deadLine, null);
            (deadWhy, deadPause, _deadPause) = (_deadWhy, _deadPause, null);
            (cutPause, _cutPause) = (_cutPause, false);
        }

        SyncMarker(); // before the frame that makes a stop owed goes out
        if (dead is not null)
        {
            _connection.Remake(dead, deadWhy, deadPause);
        }
        else if (send is { } s)
        {
            _ = SendAsync(s.Link, s.Frame, s.Reason);
        }

        if (cutPause)
        {
            _connection.CutPause(); // a stop is kept: no waiting on purpose any more
        }

        RaiseRunEvents();
        Notify();
    }

    /// <summary>
    /// The safety check itself failed (a bug, a faulty profile). The firmware never stops by itself,
    /// so the only safe answer is: disarm, and send a stop if one is owed. Never leave the last
    /// command standing because the code that would stop it threw.
    /// </summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? FailSafeLocked(long now, Exception error)
    {
        var owed = _armed || !_stopConfirmed;
        if (!_failSafe || _armed)
        {
            _logger.LogError(error, "Safety check failed: stop and disarm");
            try
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Error, "Safety check failed: stop and disarm",
                    $"{error.GetType().Name}: {error.Message}");
            }
            catch (Exception)
            {
                // The journal is the least important thing right now.
            }

            RaiseAlertLocked(AlertLevel.Critical, "Internal error",
                "The app hit a problem in its safety check and disarmed. It sends a stop if one is owed. If the robot is moving, switch it off.");
        }

        _failSafe = true;
        _armed = false;
        if (_gap is { } gap)
        {
            StopInGapLocked(gap, "internal error");
        }

        EndRunLocked("internal error");
        _intent = DriveIntent.None;
        _inputLocked = true;
        _pauseNote = null;
        _current = DriveCommand.Stop;
        if (owed && !_stopRequested)
        {
            _stopRequested = true;
            _stopReason = "internal error";
            _stopIndex = 0;
        }

        try
        {
            if (_stopRequested && _link is { IsConnected: true, Profile.Commands: not CommandSupport.MonitorOnly } link && StopDueLocked(now))
            {
                return PrepareLocked(link, NextStopLocked(link.Profile), _stopReason, now, new TelemetrySnapshot());
            }
        }
        catch (Exception inner)
        {
            _logger.LogError(inner, "The fail-safe stop could not be built");
        }

        return null;
    }

    /// <summary>After three failed tries the stop is retried once per second, not every tick.</summary>
    private bool StopDueLocked(long now) =>
        _stopFailures < SafetyLimits.StopTries
        || _time.GetElapsedTime(_stopFailedAt, now) >= SafetyLimits.StopRetryInterval;

    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateLocked(long now, TelemetrySnapshot snapshot)
    {
        var link = _link;
        if (link is not { IsConnected: true })
        {
            if (_gap is { } gap && link is null)
            {
                WatchGapLocked(gap, now); // the robot holds its place: SafetyController.Gap.cs
                _current = DriveCommand.Stop;
                return null;
            }

            if (link is not null && HoldsThroughLocked)
            {
                RemakeLocked(link, "the link is no longer connected"); // it is down without having said so
                _current = DriveCommand.Stop;
                return null;
            }

            if (_armed)
            {
                // A link that says it is down without having raised its event: never stay armed on it.
                DisarmLocked("link lost");
                _journal.Add(EventCategory.Safety, EventSeverity.Error, "Disarmed: the link is no longer connected");
                RaiseAlertLocked(AlertLevel.Critical, "Connection lost while armed",
                    $"The {NameLocked()} keeps its last command. If it is moving, switch it off.");
            }

            _current = DriveCommand.Stop;
            return null;
        }

        WatchLineLocked(link, now);
        if (_deadLine is not null)
        {
            _current = DriveCommand.Stop;
            return null; // nothing more is handed to a dead line; what is owed goes out on the new one
        }

        if (_gainsState != GainsState.Working)
        {
            WatchBaselineLocked(snapshot); // while the app sets them itself, its own step checks every change
        }

        WatchLivenessLocked(snapshot);
        if (_gap is { BackAt: not null } back && _armed)
        {
            return EvaluateBackLocked(back, link, now, snapshot);
        }

        if (link.Profile.Commands == CommandSupport.MonitorOnly)
        {
            // Monitor only: there is no transmit path for this device, not even for a stop.
            _armed = false;
            _stopRequested = false;
            _current = DriveCommand.Stop;
            return null;
        }

        if (_armed && !_running && _intent.IsNeutral && _time.GetElapsedTime(_activeAt, now) >= SafetyLimits.IdleDisarm)
        {
            DisarmLocked("idle");
            _journal.Add(EventCategory.State, EventSeverity.Info, "Stop and disarm (no input for 5 minutes)");
            RaiseAlertLocked(AlertLevel.Info, "Disarmed", $"Nobody used the controls for {SafetyLimits.IdleDisarm.TotalMinutes:0} minutes. Arm again to go on.");
        }

        if (link.Profile.Balance is { } balance)
        {
            return EvaluateBalanceLocked(link, balance, now, snapshot);
        }

        if (_armed)
        {
            WatchdogLocked(snapshot);
        }

        if (!_armed)
        {
            _current = DriveCommand.Stop;
            return _stopRequested && StopDueLocked(now) ? PrepareLocked(link, DriveCommand.Stop, _stopReason, now, snapshot) : null;
        }

        var fresh = _intentAt != 0 && _time.GetElapsedTime(_intentAt, now) <= SafetyLimits.InputTimeout;
        var intent = fresh ? _intent : DriveIntent.None;
        string stopWhy = "released";
        if (!fresh && !_intent.IsNeutral)
        {
            // Dead-man: an input source stopped reporting while a direction was held.
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "No input for 300 ms: stop (dead-man)");
            _intent = DriveIntent.None;
            _inputLocked = true;
            stopWhy = "dead-man";
        }
        else if (fresh && intent.IsNeutral)
        {
            // Only a fresh report of all keys released unlocks movement.
            _inputLocked = false;
            _pauseNote = null;
            _focusLost = false;
        }

        var desired = _inputLocked ? DriveCommand.Stop : _policy.CommandFor(intent, link.Profile.Caps);
        if (!desired.IsStop)
        {
            var gate = MovementGateLocked(snapshot);
            if (gate is not null)
            {
                if (_pauseNote != gate)
                {
                    _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Movement paused", gate);
                }

                _pauseNote = gate;
                _inputLocked = true;
                desired = DriveCommand.Stop;
                stopWhy = "paused";
            }
        }

        _current = desired;
        var changed = _lastSent != desired;
        if (!changed && _time.GetElapsedTime(_lastSendStart, now) < SafetyLimits.ResendInterval)
        {
            return null;
        }

        var reason = changed ? (desired.IsStop ? stopWhy : "input") : "resend";
        return PrepareLocked(link, desired, reason, now, snapshot);
    }

    private bool LineBusyLocked(IBikeLink link, long now) =>
        _inFlight || (_running && _armed && SlowWriteLocked(link)) || (_lastTxEnd is { } end && _time.GetElapsedTime(end, now) < link.Profile.Rules.MinFrameGap);

    private (IBikeLink, DriveFrame, string)? PrepareLocked(
        IBikeLink link, DriveCommand command, string reason, long now, TelemetrySnapshot snapshot)
    {
        if (LineBusyLocked(link, now))
        {
            return null; // the next tick sends it: frames stay at least 50 ms apart
        }

        var frame = FrameEncoder.Encode(link.Profile, command, supervised: _armed && _supervised && _mode == DriveMode.Supervised, setup: command.AtRestOnly && GainsMaySendLocked(snapshot),
            reworked: _firmware is { CanCalibrate: true }, open: _openFirmware && _firmware is { OpenCommands: true },
            motorsOff: command.MotorsOffOnly && TakesScaleLocked && MotorsOffLocked(snapshot));
        _inFlight = true;
        _lastSendStart = now;
        _txCount++;
        if (command.Kind == CommandKind.ShowFlags)
        {
            _flagsAskedAt = now; // two of them within a second step an open firmware's fast data: see SafetyController.FastData.cs
        }

        if (command.IsAction)
        {
            OweStopLocked(link);
        }

        _lastTx = new TxRecord(frame.Text, frame.Hex, reason, _time.GetLocalNow(), null);
        _journal.Add(EventCategory.Transmit, EventSeverity.Info, $"TX {frame.Text}",
            string.Create(CultureInfo.InvariantCulture,
                $"{reason}; RX {Received(snapshot)} bat {snapshot.BatteryRaw} age {AgeMs(snapshot)} ms"));
        return (link, frame, reason);
    }

    /// <summary>Raised when a frame goes out and again when its result is known. For the recordings; a failing listener changes nothing.</summary>
    public event EventHandler<FrameNote>? FrameNoted;

    private void NoteFrame(FrameNote note)
    {
        try
        {
            FrameNoted?.Invoke(this, note);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "A frame listener failed"); // recording must never stand in the way of a stop
        }
    }

    private async Task SendAsync(IBikeLink link, DriveFrame frame, string reason)
    {
        var number = Interlocked.Increment(ref _noteCount);
        var began = _time.GetTimestamp();
        NoteFrame(new FrameNote(number, frame, reason));
        Exception? error = null;
        Task? write = null;
        try
        {
            // The write itself is not cancelled: Bluetooth would keep it in its line all the same, and so its task tells when that
            // line is free again (WatchUnanswered). Only the wait for it ends.
            write = link.WriteFrameAsync(frame, CancellationToken.None);
            await write.WaitAsync(SafetyLimits.WriteTimeout, _time, CancellationToken.None).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            error = ex is OperationCanceledException ? new TimeoutException(NoAnswer) : ex;

            // A write we stopped waiting for can still fail later; observe it so it never surfaces
            // as an unobserved task exception (which the app answers with an emergency stop).
            _ = write?.ContinueWith(
                static t => _ = t.Exception, CancellationToken.None, TaskContinuationOptions.OnlyOnFaulted, TaskScheduler.Default);
            if (error is TimeoutException && write is { IsCompleted: false })
            {
                WatchUnanswered(link, write, began, frame.Text);
            }
        }

        NoteFrame(new FrameNote(number, frame, reason)
        {
            Done = true, Took = _time.GetElapsedTime(began),
            Error = error is null ? null : error is TimeoutException ? NoAnswer : error.Message,
        });
        try
        {
            Completed(link, frame, reason, error);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Handling a write result failed");
            lock (_gate)
            {
                _inFlight = false;
                _lastTxEnd = _time.GetTimestamp();
            }

            Run(_ => throw new InvalidOperationException("write result handling failed", ex));
        }
    }

    /// <summary>
    /// The app stopped waiting for this write, but Bluetooth has not: it is still the one write under way, and every later one waits
    /// behind it. Remembered until its answer or its failure comes; <see cref="WatchLineLocked"/> closes the link if neither does.
    /// </summary>
    private void WatchUnanswered(IBikeLink link, Task write, long began, string text)
    {
        var entry = (link, began, text);
        lock (_gate)
        {
            _unanswered.Add(entry);
        }

        _ = write.ContinueWith(
            t =>
            {
                lock (_gate)
                {
                    if (_unanswered.Remove(entry) && t.IsCompletedSuccessfully && ReferenceEquals(link, _link))
                    {
                        _journal.Add(EventCategory.Transmit, EventSeverity.Warning, $"Answered late: {text}",
                            string.Create(CultureInfo.InvariantCulture, $"after {_time.GetElapsedTime(began).TotalMilliseconds:0} ms; the line is free again"));
                    }
                }
            },
            CancellationToken.None, TaskContinuationOptions.ExecuteSynchronously, TaskScheduler.Default);
    }

    /// <summary>
    /// A write on this link has had no answer for <see cref="SafetyLimits.LineDeadAfter"/>: the line is taken, and every stop would
    /// wait behind it. The link is closed and made again, with the stop owed as after any loss.
    /// </summary>
    private void WatchLineLocked(IBikeLink link, long now)
    {
        if (_deadLine is not null)
        {
            return;
        }

        foreach (var (owner, began, text) in _unanswered)
        {
            if (ReferenceEquals(owner, link) && _time.GetElapsedTime(began, now) >= SafetyLimits.LineDeadAfter)
            {
                RemakeLocked(link, "a frame got no answer for 1 s");
                _journal.Add(EventCategory.Safety, EventSeverity.Error, "No answer for 1 s: the link is closed and made again",
                    $"{text} was not answered. Bluetooth sends nothing more until it is, or until 30 s are over; a new connection has a free line{(_stopConfirmed ? string.Empty : ", and the stop goes out on it first")}");
                return;
            }
        }
    }

    /// <summary>What a write that was given up is called, in the journal and in the recordings.</summary>
    private static readonly string NoAnswer = string.Create(CultureInfo.InvariantCulture, $"no answer within {SafetyLimits.WriteTimeout.TotalMilliseconds:0} ms");

    private void Completed(IBikeLink link, DriveFrame frame, string reason, Exception? error)
    {
        List<TaskCompletionSource<bool>>? resolved = null;
        var result = false;
        lock (_gate)
        {
            if (!ReferenceEquals(link, _link))
            {
                // The link this write belonged to is gone (dropped, or replaced by a reconnect). Its
                // result says nothing about the link in use now, so it must not clear the in-flight
                // mark, confirm a stop or trip the new session.
                _journal.Add(EventCategory.Transmit, EventSeverity.Warning, $"Late result ignored: {frame.Text}",
                    error is null ? "acknowledged after the connection changed" : "failed after the connection changed");
                return;
            }

            _inFlight = false;
            _lastTxEnd = _time.GetTimestamp();
            _lastTx = _lastTx is { } tx && tx.Text == frame.Text ? tx with { Acknowledged = error is null } : _lastTx;
            if (error is null)
            {
                _writeErrors = 0;
                _lastSent = frame.Command;
                ScoreSentLocked(frame.Command);
                _lastAccepted = _time.GetLocalNow();
                if (StopCompleteLocked(link.Profile, frame))
                {
                    var wasUnconfirmed = !_stopConfirmed;
                    _stopConfirmed = true;
                    _stopAcknowledged = true;
                    _stopFailures = 0;
                    if (!_armed)
                    {
                        _stopRequested = false;
                        WatchStopLocked(link.Profile);
                        resolved = [.. _stopWaiters];
                        _stopWaiters.Clear();
                        result = true;
                    }

                    _owedTo = null;
                    if (wasUnconfirmed && _alert is { Level: AlertLevel.Critical } shown
                        && (reason is "reconnect" or "e-stop" or "closing" || shown.Title == "Stop not confirmed"))
                    {
                        RaiseAlertLocked(AlertLevel.Warning, "Stop confirmed",
                            $"The {NameLocked()} acknowledged a stop. Check that it has stopped before you continue.");
                    }
                }
            }
            else
            {
                _lastSent = null;
                var message = error is TimeoutException ? NoAnswer : error.Message;
                var goesOn = SlowWriteGoesOnLocked(error, frame);
                _journal.Add(EventCategory.Transmit, goesOn ? EventSeverity.Warning : EventSeverity.Error, $"TX {(goesOn && error is TimeoutException ? "slow" : "failed")}: {frame.Text}",
                    !goesOn ? message
                    : HoldsThroughLocked ? $"{message}; the run goes on, and the link is made again if this lasts"
                    : $"{message}; the run goes on, and ends if there is none within {SafetyLimits.LineDeadAfter.TotalSeconds:0} s");
                if (goesOn)
                {
                    // The next frame follows in its turn. A line that is really dead is seen by WatchLineLocked after a second: a lost link.
                    if (error is not TimeoutException && ++_writeErrors >= WriteErrorsMost)
                    {
                        RemakeLocked(link, $"{_writeErrors} frames in a row could not be sent");
                    }
                }
                else if (_armed)
                {
                    _runFault = $"A frame could not be sent ({message}).";
                    TripLocked("Bluetooth error", $"A frame could not be sent ({message}). Disarmed; the app is trying to send a stop.");
                }
                else if (frame.Command.AtRestOnly || frame.Command.Kind == CommandKind.ShowFlags)
                {
                    FailGainsLocked($"a frame could not be sent ({message})");
                }
                else if (!frame.Command.IsAction)
                {
                    _stopFailures++;
                    _stopFailedAt = _lastTxEnd.Value;
                    if (_stopFailures == SafetyLimits.StopTries)
                    {
                        // Tell the operator now, but keep trying once per second while the link is
                        // up: the firmware has no timeout, so giving up would leave the bike driving
                        // after a radio problem that lasted two seconds (audit 2026-12, H2).
                        _journal.Add(EventCategory.Safety, EventSeverity.Error, $"STOP NOT CONFIRMED: switch the {NameLocked()} off",
                            $"{_stopFailures} attempts failed; still trying every second");
                        RaiseAlertLocked(AlertLevel.Critical, "Stop not confirmed",
                            $"The {NameLocked()} did not acknowledge the stop. Switch the {NameLocked()} off now. The app keeps trying.");
                        resolved = [.. _stopWaiters];
                        _stopWaiters.Clear();
                        result = false;
                    }
                }
            }
        }

        if (resolved is not null)
        {
            foreach (var waiter in resolved)
            {
                waiter.TrySetResult(result);
            }
        }

        Notify();
    }

    private void TripLocked(string title, string message)
    {
        if (!_armed)
        {
            return;
        }

        DisarmLocked("safety");
        _journal.Add(EventCategory.Safety, EventSeverity.Error, $"Stop and disarm: {title}", message);
        RaiseAlertLocked(AlertLevel.Critical, title, message);
    }

    private void DisarmLocked(string stopReason)
    {
        _armed = false;
        _intent = DriveIntent.None;
        _inputLocked = true;
        _focusLost = false;
        _pauseNote = null;
        var ran = _running;
        _line = null; // a check that was cut short is made again with the next arming
        var gap = _gap;
        EndRunLocked(stopReason);
        if (!ran)
        {
            FlightDisarmedIdleLocked(stopReason);
        }

        if (gap is not null)
        {
            StopInGapLocked(gap, stopReason); // no link: kept, said aloud and sent first when it is back
        }

        RequestStopLocked(stopReason);
    }

    /// <summary>The robot moves or may move: only an acknowledged stop settles that.</summary>
    private void OweStopLocked(IBikeLink link)
    {
        if (_stopConfirmed)
        {
            _owedSince = _time.GetLocalNow();
        }

        _stopConfirmed = false;
        _stopAcknowledged = false;
        _owedTo = link.Bike;
    }

    private void RequestStopLocked(string reason)
    {
        var pending = _stopRequested;
        _stopRequested = true;
        _stopReason = reason;
        _stopIndex = 0;
        if (!pending || _stopFailures >= SafetyLimits.StopTries)
        {
            _stopFailures = 0; // pressing stop again and again must not put off "stop not confirmed"
        }
    }

    private void ReleaseLocked(string why)
    {
        if (!_intent.IsNeutral)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Info, $"Input released: stop ({why})");
        }

        _intent = DriveIntent.None;
        _intentAt = 0; // not a release report: movement stays locked until keys are seen released
        _inputLocked = true;
    }

    private void RaiseAlertLocked(AlertLevel level, string title, string message) =>
        _alert = new SafetyAlert(level, title, message, _time.GetLocalNow());
}
