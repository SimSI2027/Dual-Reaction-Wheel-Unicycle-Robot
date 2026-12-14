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
    private long _txCount;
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
    private bool _disposed;

    public SafetyController(
        ConnectionManager connection,
        TelemetryMonitor telemetry,
        EventJournal journal,
        IKeepAwake keepAwake,
        TimeProvider time,
        ILogger<SafetyController>? logger = null,
        BalancePointCheck? balancePoint = null,
        IStopMarker? marker = null)
    {
        _balancePoint = balancePoint;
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
            if (_armed)
            {
                return new ArmResult(false, "Already armed.");
            }

            if (!confirmed)
            {
                return new ArmResult(false, "Confirm the checklist first.");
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
            _lastSent = null;
            _refRoll = snapshot.Roll;
            if (_alert is { Level: not AlertLevel.Critical })
            {
                _alert = null;
            }

            _journal.Add(EventCategory.State, EventSeverity.Info, $"Armed: {Describe(snapshot.Profile, mode)}",
                $"{snapshot.Profile.DisplayName}; {(snapshot.Profile.Balance is null ? $"speed {DriveCommand.FormatValue(_policy.EffectiveSpeed(snapshot.Profile.Caps))}" : $"run limit {RunLimitLocked(snapshot.Profile).TotalSeconds:0} s")}, {snapshot.Profile.Labels.Attitude.ToLowerInvariant()} {Fmt(snapshot.Roll)}, battery {snapshot.BatteryRaw}");
            result = new ArmResult(true, $"Armed: {Describe(snapshot.Profile, mode)}.");
        }

        Notify();
        return result;
    }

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

    /// <summary>E-stop: send stop immediately (also when disarmed) and disarm.</summary>
    public void EmergencyStop(string source)
    {
        Run(now =>
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, $"Emergency stop ({source})");
            if (_armed)
            {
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
        }

        SyncMarker(); // before the frame that makes a stop owed goes out
        if (send is { } s)
        {
            _ = SendAsync(s.Link, s.Frame, s.Reason);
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
        EndRunLocked();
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

        if (_gainsState != GainsState.Working)
        {
            WatchBaselineLocked(snapshot); // while the app sets them itself, its own step checks every change
        }

        WatchLivenessLocked(snapshot);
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

    private (IBikeLink, DriveFrame, string)? PrepareLocked(
        IBikeLink link, DriveCommand command, string reason, long now, TelemetrySnapshot snapshot)
    {
        if (_inFlight || (_lastTxEnd is { } end && _time.GetElapsedTime(end, now) < link.Profile.Rules.MinFrameGap))
        {
            return null; // the next tick sends it: frames stay at least 50 ms apart
        }

        var frame = FrameEncoder.Encode(link.Profile, command, supervised: _armed && _supervised && _mode == DriveMode.Supervised, setup: command.IsSetup && GainsMaySendLocked(snapshot));
        _inFlight = true;
        _lastSendStart = now;
        _txCount++;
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

    private async Task SendAsync(IBikeLink link, DriveFrame frame, string reason)
    {
        Exception? error = null;
        Task? write = null;
        try
        {
            using var timeout = new CancellationTokenSource(SafetyLimits.WriteTimeout, _time);
            write = link.WriteFrameAsync(frame, timeout.Token);
            await write.WaitAsync(SafetyLimits.WriteTimeout, _time, CancellationToken.None).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            error = ex;

            // A write we stopped waiting for can still fail later; observe it so it never surfaces
            // as an unobserved task exception (which the app answers with an emergency stop).
            _ = write?.ContinueWith(
                static t => _ = t.Exception, CancellationToken.None, TaskContinuationOptions.OnlyOnFaulted, TaskScheduler.Default);
        }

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
                _lastSent = frame.Command;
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
                var message = error is TimeoutException ? "no answer within 500 ms" : error.Message;
                _journal.Add(EventCategory.Transmit, EventSeverity.Error, $"TX failed: {frame.Text}", message);
                if (_armed)
                {
                    TripLocked("Bluetooth error", $"A frame could not be sent ({message}). Disarmed; the app is trying to send a stop.");
                }
                else if (frame.Command.IsSetup)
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
        EndRunLocked();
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

    // ---- connection events ----------------------------------------------------------------

    private void OnLinkUp(object? sender, IBikeLink link)
    {
        Interlocked.Increment(ref _linkSession);
        Run(now =>
        {
            _link = link;
            _armed = false;
            _baseline = null;
            _lockout = null;
            _lastSent = null;
            _lastTxEnd = null;
            _inFlight = false;
            _wasLive = false;
            _stopFailures = 0;
            _stopRequested = false;
            _stopAcknowledged = false;
            var back = _lost?.Address == link.Bike.Address;
            _lost = null;
            ResetBalanceLocked(now);
            _lossAlert = null;
            if (!_stopConfirmed && _owedTo is null && _earlier is { } earlier)
            {
                if (!link.Bike.IsSimulated && link.Bike.Name == earlier.Name && link.Profile.Id == earlier.ProfileId
                    && link.Profile.Commands != CommandSupport.MonitorOnly)
                {
                    _earlier = null;
                    OweStopLocked(link);
                    _owedSince = earlier.Since;
                    RequestStopLocked("reconnect");
                    _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Connected: sending stop",
                        "The app ended earlier before this robot confirmed its stop.");
                }
                else
                {
                    // Another robot: a stop acknowledged by it would prove nothing about the first one.
                    _stranded = earlier.Name;
                    _stopConfirmed = true;
                    RaiseAlertLocked(AlertLevel.Critical, "An earlier stop was not confirmed",
                        $"{earlier.Name} did not confirm its last stop and is not the robot connected now. If it is moving, switch it off. Dismiss this message once it is off.");
                }
            }
            else if (!_stopConfirmed && _owedTo is { } owed && owed.Address != link.Bike.Address)
            {
                // The stop is owed to another device. A stop acknowledged by this one would prove
                // nothing about the one that may still be driving, so say so and keep it visible.
                _stranded = owed.Name;
                _earlier = owed.IsSimulated ? _earlier : new OwedStop(owed.Name, owed.Profile.Id, _owedSince);
                _stopConfirmed = true; // nothing was ever sent to the device connected now
                _owedTo = null;
                _journal.Add(EventCategory.Safety, EventSeverity.Error, $"{owed.Name} never confirmed its stop",
                    $"Connected to {link.Bike.Name} instead. Arming is blocked until this is acknowledged.");
                RaiseAlertLocked(AlertLevel.Critical, "An earlier stop was not confirmed",
                    $"{owed.Name} did not confirm its last stop and is no longer connected. If it is moving, switch it off. Dismiss this message once it is off.");
            }
            else if (!_stopConfirmed && link.Profile.Commands != CommandSupport.MonitorOnly)
            {
                RequestStopLocked("reconnect");
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Reconnected: sending stop",
                    "The last stop was not confirmed before the link dropped.");
            }
            else
            {
                _backSince = back ? now : null; // after the reset above

                if (_alert is { Title: "Connection lost" })
                {
                    _alert = null;
                }
            }
        });
    }

    private void OnLinkDown(object? sender, string reason)
    {
        List<TaskCompletionSource<bool>> waiters;
        Interlocked.Increment(ref _linkSession);
        lock (_gate)
        {
            var name = NameLocked();
            var link = _link;
            var active = link is { Profile.Commands: not CommandSupport.MonitorOnly } && _balancing;
            _lost = link?.Bike;
            _link = null;
            _linkDownAt = _time.GetTimestamp();
            _gainsState = GainsState.None;
            _supervised = false;
            _stopWatch = null;
            EndRunLocked("The Bluetooth link was lost.");
            if (_armed)
            {
                DisarmLocked("link lost");
                _journal.Add(EventCategory.Safety, EventSeverity.Error, "Disarmed: connection lost while armed", reason);
            }

            _stopRequested = false;
            _lossAlert = null;
            var retry = _connection.AutoReconnect ? " The app is reconnecting to send a stop." : string.Empty;
            if (active && _stopConfirmed)
            {
                // Started at its own button, or an acknowledged stop did not work.
                OweStopLocked(link!);
                _journal.Add(EventCategory.Safety, EventSeverity.Error, $"The {name} was still balancing when the link dropped", "a stop is owed");
                RaiseAlertLocked(AlertLevel.Critical, "Connection lost while balancing",
                    $"The {name} was still balancing in its last readings. Switch it off now.{retry}");
            }
            else if (!_stopConfirmed)
            {
                RaiseAlertLocked(AlertLevel.Critical, "Connection lost while moving",
                    $"The {name} keeps its last command. Switch it off now.{retry}");
            }
            else
            {
                // Say only what is known. Nobody can see from here what it does now.
                RaiseAlertLocked(AlertLevel.Warning, "Connection lost",
                    $"The {name} {(_stopAcknowledged ? "acknowledged its last stop" : "was not moved by the app: it had sent it no drive command")}. If it is moving, switch it off.");
            }

            if (_connection.AutoReconnect)
            {
                _lossAlert = _alert;
                _lossText = _alert!.Message.Replace(retry, string.Empty, StringComparison.Ordinal);
            }

            waiters = [.. _stopWaiters];
            _stopWaiters.Clear();
        }

        foreach (var waiter in waiters)
        {
            waiter.TrySetResult(false);
        }

        RaiseRunEvents();
        Notify();
    }

    /// <summary>The app gave up, or was told to stop trying: the message may not promise a reconnect any more.</summary>
    private void OnConnectionChanged(object? sender, EventArgs e)
    {
        if (_connection.Phase is not (ConnectionPhase.Lost or ConnectionPhase.Idle))
        {
            return;
        }

        lock (_gate)
        {
            if (_lossAlert is not { } loss || !ReferenceEquals(_alert, loss) || _link is not null)
            {
                return;
            }

            _lossAlert = null;
            _alert = loss with { Message = $"{_lossText} The app is no longer trying to reconnect." };
        }

        Notify();
    }

    // ---- an owed stop outlives this process ------------------------------------------------

    /// <summary>Keeps the marker in step with the state. Outside the lock: it reaches the disk.</summary>
    private void SyncMarker()
    {
        if (_marker is null)
        {
            return;
        }

        lock (_markerGate)
        {
            OwedStop? owed;
            lock (_gate)
            {
                owed = !_stopConfirmed && _owedTo is { IsSimulated: false } bike
                    ? new OwedStop(bike.Name, bike.Profile.Id, _owedSince)
                    : _earlier;
            }

            if (owed == _marked)
            {
                return;
            }

            _marked = owed;
            try
            {
                _marker.Set(owed);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "The owed stop could not be recorded");
            }
        }
    }

    // ---- helpers --------------------------------------------------------------------------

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
        StartGate = _startGate,
        AutoStart = _autoStart,
        Gains = _gainsState,
        GainsNote = GainsNoteLocked(),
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
            signature = (_armed, _mode, _alert, _lockout, (_stopConfirmed, _stopAcknowledged, _balancing), _current, _inputLocked, _pauseNote, _baseline, _link, _policy, _stranded, _focusLost, (_supervised, _running, _runLimit, _startGate, _gainsState));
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
        : $"lean {Fmt(s.Roll)} pitch {Fmt(s.Pitch)} flywheels {s.Wheel} {s.WheelB} drive {s.Gyro}";

    private static string AgeMs(TelemetrySnapshot snapshot) =>
        snapshot.Age == TimeSpan.MaxValue ? "∞" : ((int)snapshot.Age.TotalMilliseconds).ToString(CultureInfo.InvariantCulture);
}
