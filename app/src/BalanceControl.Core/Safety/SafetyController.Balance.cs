using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging;

namespace BalanceControl.Core.Safety;

/// <summary>How a run ended: how long it lasted, and which safety rule ended it (null: planned).</summary>
public sealed class RunEndedEventArgs(TimeSpan ran, string? fault) : EventArgs
{
    public TimeSpan Ran { get; } = ran;

    public string? Fault { get; } = fault;

    /// <summary>Set when a limit of the bench day setting ended it.</summary>
    public BenchDayStop? BenchDay { get; init; }

    /// <summary>The run came to its planned end: its time was over, or the test pattern was played. Everything else stopped it early.</summary>
    public bool Planned { get; init; }
}

/// <summary>
/// What may begin a countdown: a key or a click, made by hand at the PC. There is no value for a voice, a script or a timer, on purpose.
/// </summary>
public enum CountdownPress
{
    EnterKey,
    StartButton,
}

/// <summary>Something to say to the hands at the robot during a countdown start.</summary>
public sealed class CountdownCueEventArgs(string text) : EventArgs
{
    public string Text { get; } = text;
}

/// <summary>
/// The second path of the safety controller, for a device that is started and stopped by command
/// (docs/devices/unicycle/safety.md). In addition to everything the first path enforces:
/// <list type="bullet">
/// <item>start and movement need supervised verification, switched on again in every link session;</item>
/// <item>while armed but not running nothing is sent at all;</item>
/// <item>a start needs both angles near the zeros and held still (1.5 s; by itself 1 s), still wheels, a measured
/// balance point, a charged battery and live telemetry;</item>
/// <item>with <see cref="SetAutoStart"/> on, the start goes out by itself at that moment, once per
/// arming, and only after the robot was seen lying down since then: somebody stood it up. Not later
/// than <see cref="BalanceRules.AutoStartWindow"/> after arming;</item>
/// <item>with <see cref="SetCountdown"/> on as well, that start waits for a key or a click (<see cref="BeginCountdown"/>) and for a
/// count of three, two, one through which the same gates stay open and the robot is held level. Any stop, a lost focus or disarming ends it;</item>
/// <item>a robot started with its own button while armed counts as a run as well, with the same limits;</item>
/// <item>right after a start, and every 200 ms for as long as no direction is held, the released stick is
/// sent, so that no old joystick value can move it. A direction is sent three times 200 ms apart, then
/// once a second (every 400 ms to a firmware that reports a version), so that its release finds the line free. Letting go of a
/// direction sends the released stick, and it balances on the spot. The run ends, stop
/// first and then disarmed, at its time limit, without input for 300 ms,
/// on focus loss, a lean, a fast reaction wheel, stale telemetry, a low battery or any of the other faults;</item>
/// <item>with <see cref="SetBenchDay"/> on, a run also ends at the stricter limits of <see cref="BenchDay"/>;</item>
/// <item>a robot whose readings show it balancing when the link drops, or just after the reconnect, gets a stop as
/// soon as there is a link, also if the app never started it;</item>
/// <item>a stop is key 2, then the released stick; it is confirmed when both were acknowledged. The
/// telemetry is watched afterwards, because an acknowledged write does not prove a stopped robot.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    private static readonly TimeSpan StopWatchFor = TimeSpan.FromSeconds(3);

    /// <summary>After a reconnect the readings are checked this long for a robot that balances, or until it lies.</summary>
    private static readonly TimeSpan LookAfterReconnect = TimeSpan.FromSeconds(10);

    /// <summary>A balancing robot's reaction wheels pass through zero; only wheels still for this long are at rest.</summary>
    private static readonly TimeSpan RestFor = TimeSpan.FromSeconds(1);

    /// <summary>
    /// For a held direction. The robot holds its last command, and frames stay 200 ms apart: repeating
    /// without a pause makes the release wait for its turn. Two quick repeats cover a lost frame.
    /// </summary>
    private static readonly TimeSpan SteadyResend = TimeSpan.FromSeconds(1);

    /// <summary>
    /// The same for a firmware that reports a version. The open firmware lets a direction go 0.6 s after its last frame, so
    /// once a second would make a held key stutter. 400 ms still leaves every second slot free for the release.
    /// </summary>
    private static readonly TimeSpan SteadyResendVersioned = TimeSpan.FromMilliseconds(400);
    private const int QuickRepeats = 2;

    private readonly BalancePointCheck? _balancePoint;
    private bool _supervised;
    private string? _startRequested;
    private bool _autoStart;
    private readonly CountdownStart _countdown;
    private bool _countdownOn; // the app's setting; it stays with the next link
    private bool _benchDay; // the app's setting; it stays with the next link
    private BenchDayStop? _benchDayStop; // its limit that ended the run
    private bool _countAsked; // a key or a click began a countdown, and it has not ended
    private CountdownCueEventArgs? _cueEvent;
    private (double Roll, double Pitch, long Since)? _restAngles;
    private bool _settled;
    private long? _turnSince;
    private (int A, int B)? _turnBase; // the reaction wheels when this turn began
    private bool _turnLeft; // the direction _turnBase belongs to
    private bool _turnReleased; // the app ended a turn; waiting for the keys to be released
    private bool _seenLying;
    private long _armedAt;
    private (long Line, double Roll, double Pitch)? _lastAngles;
    private bool _running;
    private long _runStartedAt;
    private TimeSpan? _runLimit;
    private int _stopIndex;
    private long? _nearSince;
    private long? _autoNearSince; // the same for the start by itself, which is wider
    private long? _wideNearSince; // the same for a firmware with the wide start (F6)
    private int? _startTone; // how near the wide window is, for the tone; null: nothing to say
    private bool _letGoOwed; // a wide start went out: "let go" is said once the robot is seen to have taken it
    private string? _startGate;
    private bool _restartNeeded;
    private int _batterySaid;  // how many of the battery's warnings were said on this battery
    private long _dipsWritten;
    private long? _linkDownAt;
    private bool _firstReading;
    private int _repeats;
    private long? _stopWatch;
    private string? _runFault;
    private bool _balancing; // its readings look like it, whoever started it
    private long? _stillSince;
    private long? _backSince; // the link is back after a loss; null once it was looked at
    private bool _startedEvent;
    private RunEndedEventArgs? _endedEvent;
    private RunOutcome? _outcome; // of the last run, until the next arming
    private int _reasonBeforeRun; // the firmware keeps its last reason through later runs (02-protocol.md)
    private string _stopSource = string.Empty; // what the operator pressed or said

    /// <summary>A start frame is on its way: the moment to let go.</summary>
    public event EventHandler? RunStarted;

    /// <summary>What to say next during a countdown start; only for a voice, it decides nothing.</summary>
    public event EventHandler<CountdownCueEventArgs>? CountdownCue;

    /// <summary>
    /// Asked at the press that begins a countdown: why not yet, or null. The app's sound check. It can only refuse; it is called outside
    /// the lock.
    /// </summary>
    public Func<string?>? CountdownBlocked { get; set; }

    /// <summary>The run ended and the stop is on its way.</summary>
    public event EventHandler<RunEndedEventArgs>? RunEnded;

    /// <summary>
    /// Switches supervised verification on or off. On only after the operator confirmed it; it goes
    /// off again with the link. Switching it off while armed stops and disarms.
    /// </summary>
    public ArmResult SetSupervised(bool on, bool confirmed = false)
    {
        var result = new ArmResult(true, on ? "Supervised verification is on." : "Supervised verification is off.");
        Run(_ =>
        {
            if (on == _supervised)
            {
                return;
            }

            if (!on)
            {
                if (_armed && _mode == DriveMode.Supervised)
                {
                    DisarmLocked("supervised verification off");
                }

                _supervised = false;
                _autoStart = false;
                CancelCountLocked();
                PatternOffLocked("supervised verification off");
                _journal.Add(EventCategory.Safety, EventSeverity.Info, "Supervised verification off");
                return;
            }

            if (_link is not { IsConnected: true, Profile.Commands: CommandSupport.Supervised } link)
            {
                result = new ArmResult(false, "Connect to a robot that needs it first.");
                return;
            }

            if (!confirmed)
            {
                result = new ArmResult(false, "Confirm it first.");
                return;
            }

            _supervised = true;
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Supervised verification ON for this session", link.Profile.CommandNote);
        });
        return result;
    }

    /// <summary>One of the profile's run limits; any other value is refused.</summary>
    public bool SetRunLimit(TimeSpan limit)
    {
        var accepted = false;
        Run(_ =>
        {
            if (!_running && _link?.Profile.Balance?.RunLimits.Contains(limit) == true)
            {
                _runLimit = limit;
                accepted = true;
                if (_pattern is { } pattern && pattern.RunLimit != limit)
                {
                    PatternOffLocked("another run length was chosen");
                }
            }
        });
        return accepted;
    }

    /// <summary>The operator presses Start. It is sent at once or refused with the reason; never later.</summary>
    public void RequestStart(string source)
    {
        Run(_ =>
        {
            if (!_armed || _running || _link?.Profile.Balance is null)
            {
                return;
            }

            _activeAt = _time.GetTimestamp();
            if (CountdownLocked)
            {
                // Never past the count.
                _pauseNote = "The countdown is on: press Enter or click Start countdown.";
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Start refused", $"{_pauseNote} ({source})");
                return;
            }

            _startRequested = source;
        });
    }

    /// <summary>
    /// The operator lets the app start the robot by itself as soon as it is held still at its balance
    /// point. Off again with the link. Every gate of a normal start applies.
    /// </summary>
    public bool SetAutoStart(bool on)
    {
        var accepted = false;
        Run(_ =>
        {
            if (_link?.Profile.Balance is null || (on && !_supervised))
            {
                return;
            }

            accepted = true;
            if (_autoStart != on)
            {
                _autoStart = on;
                CancelCountLocked();
                _journal.Add(EventCategory.Safety, on ? EventSeverity.Warning : EventSeverity.Info,
                    on ? "Start by itself ON for this session" : "Start by itself off");
            }
        });
        return accepted;
    }

    /// <summary>
    /// The start by itself waits for <see cref="BeginCountdown"/>, says which way to lean, and counts three, two, one, go. It only
    /// ever makes that start later: the same gates must stay open through the whole count. Without the start by itself it does nothing.
    /// Refused while armed.
    /// </summary>
    public bool SetCountdown(bool on)
    {
        var accepted = false;
        Run(_ =>
        {
            accepted = on == _countdownOn || !_armed;
            if (accepted && on != _countdownOn)
            {
                _countdownOn = on;
                _journal.Add(EventCategory.Safety, EventSeverity.Info, on ? "Countdown start: ON" : "Countdown start: off");
            }
        });
        return accepted;
    }

    /// <summary>
    /// The stricter limits of a bench day (<see cref="BenchDay"/>), on top of every other rule: they only ever end a run sooner.
    /// Refused while armed.
    /// </summary>
    public bool SetBenchDay(bool on)
    {
        var accepted = false;
        Run(_ =>
        {
            accepted = on == _benchDay || !_armed;
            if (accepted && on != _benchDay)
            {
                _benchDay = on;
                _journal.Add(EventCategory.Safety, EventSeverity.Info, on ? "Bench day: ON" : "Bench day: off", on ? BenchDay.Text : null);
            }
        });
        return accepted;
    }

    /// <summary>
    /// The operator begins the countdown, with a key or a click. From here on the voice leads; the start goes out at "go". The count
    /// restarts by itself when the robot leaves the start window, but a countdown that ended needs another press.
    /// </summary>
    public ArmResult BeginCountdown(CountdownPress press)
    {
        var result = new ArmResult(true, "The countdown is on.");
        var blocked = CountdownBlocked?.Invoke();
        Run(now =>
        {
            var why = !_armed || _link?.Profile.Balance is null ? "Arm it first."
                : _running ? "It runs already."
                : !CountdownLocked ? "The countdown start is off."
                : _countAsked ? "The countdown is on already."
                : !Enum.IsDefined(press) ? "A countdown begins with a key or a click."
                : _intentAt == 0 || _time.GetElapsedTime(_intentAt, now) > SafetyLimits.InputTimeout ? "Click the Drive page first: no input arrives."
                : _time.GetElapsedTime(_armedAt, now) > _link.Profile.Balance.AutoStartWindow ? Expired
                : blocked;
            if (why is not null)
            {
                result = new ArmResult(false, why);
                _pauseNote = _armed && why == blocked ? why : _pauseNote; // said where it was pressed
                return;
            }

            _countAsked = true;
            _countdown.Reset();
            _pauseNote = null;
            _activeAt = now;
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Countdown begun", press == CountdownPress.EnterKey ? "Enter key" : "Start button");
            CueLocked(_seenLying ? "Countdown. Lift it slowly." : "Countdown. Lay it down first, then lift it slowly.");
        });
        return result;
    }

    // ---- evaluation -------------------------------------------------------------------------

    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateBalanceLocked(
        IBikeLink link, BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        WatchRestLocked(rules, now, snapshot);
        WatchActiveLocked(link, rules, now, snapshot);
        if (_armed)
        {
            WatchBalanceLocked(rules, now, snapshot);
            if (_deadLine is not null)
            {
                _current = DriveCommand.Stop;
                return null; // no sign of the robot: the link is made again, and the run goes on without it meanwhile
            }
        }

        if (!_armed)
        {
            _current = DriveCommand.Stop;
            WatchFoundLocked(rules, now, snapshot);
            _startGate = null;
            CancelCountLocked();
            if (_stopRequested)
            {
                return StopDueLocked(now) ? PrepareLocked(link, NextStopLocked(link.Profile), _stopReason, now, snapshot) : null;
            }

            WatchSettlingLocked(now, snapshot);
            var idle = EvaluateFactoryZeroLocked(link, now, snapshot) ?? EvaluateGainsLocked(link, now, snapshot) ?? EvaluateBoxLocked(link, now, snapshot)
                ?? EvaluateGyroLocked(link, now, snapshot);
            if (idle is not null || !FlightArmsLocked(now, snapshot))
            {
                return idle;
            }
        }

        var fresh = _intentAt != 0 && _time.GetElapsedTime(_intentAt, now) <= SafetyLimits.InputTimeout;
        if (fresh && _intent.IsNeutral)
        {
            _inputLocked = false;
            _focusLost = false;
            if (_turnReleased)
            {
                _turnReleased = false;
                _pauseNote = null;
            }
        }

        return _running
            ? EvaluateRunLocked(link, rules, now, snapshot, fresh)
            : EvaluateIdleLocked(link, rules, now, snapshot, fresh);
    }

    /// <summary>Armed, not started: silent until Start is pressed.</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateIdleLocked(
        IBikeLink link, BalanceRules rules, long now, TelemetrySnapshot snapshot, bool fresh)
    {
        _current = DriveCommand.Stop;
        _startTone = null;
        WatchToldLocked(snapshot);
        if (snapshot.WheelPeak > rules.StartedWheel && snapshot.Lean <= rules.StopLean)
        {
            // Its own button started it: no start frame, but the run limit and every stop rule apply.
            _startRequested = null;
            BeginRunLocked(link, now, "Run started with the robot's own button");
            _startByFrame = false;
            return EvaluateRunLocked(link, rules, now, snapshot, fresh);
        }

        if (LineCheckedLocked(now, snapshot))
        {
            _seenLying |= snapshot.IsLive && snapshot.Lean >= rules.LyingLean;
            _startRequested = null;
            _startGate = "The link is tested for a minute. Leave the robot lying.";
            return EvaluateFastDataLocked(link, now, snapshot, idle: true);
        }

        _startGate = StartGateLocked(rules, now, snapshot, fresh);
        if (_autoStart)
        {
            _seenLying |= snapshot.IsLive && snapshot.Lean >= rules.LyingLean;
            _startGate ??= AutoStartGateLocked(rules, now);
            if (!_countdownOn)
            {
                if (_startGate is null)
                {
                    _startRequested ??= "held still, by itself";
                }
            }
            else if (CountLocked(link, rules, now, snapshot))
            {
                _startRequested = "counted down";
            }
        }

        if (_startRequested is not { } source)
        {
            return EvaluateFastDataLocked(link, now, snapshot, idle: true);
        }

        _startRequested = null;
        if (_startGate is { } why)
        {
            _pauseNote = why;
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Start refused", why);
            return null;
        }

        var send = PrepareLocked(link, DriveCommand.Start, $"start ({source})", now, snapshot);
        if (send is null)
        {
            if (FastFrameUnderWayLocked(now))
            {
                _startRequested = source; // the app's own frame for the fast data is on its way: the start follows it, through the same gate
                return null;
            }

            _pauseNote = "The last frame is still on its way. Press Start again.";
            return null;
        }

        BeginRunLocked(link, now, "Run started");
        _startByFrame = true; // a reworked firmware may refuse it: see WatchStartTakenLocked
        if (WideStartLocked)
        {
            // F6: "let go" must be true. The firmware may still refuse (it moves too much), and then nothing holds the robot. So the cue waits
            // until a wheel is seen to turn: one or two status lines, and in his hands the robot gives way meanwhile.
            _startedEvent = false;
            _letGoOwed = true;
        }
        _startLine = snapshot.FastCount;
        _wheelMoved = false;
        BeginPatternLocked(now);
        return send;
    }

    private const string Expired = "The start by itself has expired. Disarm, lay it down and arm again.";

    /// <summary>The setting is on and has something to delay.</summary>
    private bool CountdownLocked => _countdownOn && _autoStart;

    /// <summary>
    /// True at "go", only in a countdown that a key or a click began. Asked at every look, also with the gate shut: then it says which
    /// way to lean.
    /// </summary>
    private bool CountLocked(IBikeLink link, BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (!_countAsked)
        {
            return false;
        }

        if (_intentAt == 0)
        {
            CancelCountLocked("The window lost the focus. The countdown is off.");
            return false;
        }

        if (_time.GetElapsedTime(_armedAt, now) > rules.AutoStartWindow)
        {
            CancelCountLocked("Time is up. Lay it down and arm again.");
            return false;
        }

        if (!_seenLying || snapshot is not { IsLive: true, Roll: { } roll, Pitch: { } pitch, ZerosInUse: { } zero }
            || LevelReading.From(snapshot, _balancePoint?.Evaluate()) is not { } level)
        {
            _countdown.Reset();
            return false;
        }

        // A line that is busy counts as a closed gate, so that "go" is never said without its start.
        var (say, go) = _countdown.Step(_startGate is null && !LineBusyLocked(link, now), BalanceRules.AngleChange(roll, zero.Roll), BalanceRules.AngleChange(pitch, zero.Pitch), level);
        if (say is not null)
        {
            CueLocked(say);
        }

        return go;
    }

    /// <summary>In a run: a dip under load is written down, a calm voltage that fell by a step is said, once for each step (<see cref="BatteryWatch"/>).</summary>
    private void WatchBatteryLocked(BalanceRules rules, TelemetrySnapshot snapshot)
    {
        if (snapshot.BatteryState is not { } battery)
        {
            return;
        }

        if (battery.Dips > _dipsWritten && battery.LastDip is { } dip)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Info, "Battery: a dip under load", string.Create(CultureInfo.InvariantCulture,
                $"{dip.Lowest:0.00} V for {dip.Lasted.TotalSeconds:0.0} s; calm it reads {dip.Calm:0.00} V"));
        }

        _dipsWritten = battery.Dips;
        _batterySaid = Math.Min(_batterySaid, battery.Step); // another battery, or a charged one
        if (battery.Step == _batterySaid)
        {
            return;
        }

        var first = _batterySaid == 0;
        _batterySaid = battery.Step;
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, battery.AlmostEmpty ? "Battery almost empty" : "Battery low", string.Create(CultureInfo.InvariantCulture,
            $"{battery.Calm:0.00} V calm, {battery.UnderLoad:0.00} V under load: the run goes on; the robot stops itself at {rules.CutoffBattery:0.0} V for 5 s"));
        SayLocked(battery.AlmostEmpty ? "Battery almost empty. End the run: the robot switches off soon."
            : first ? "Battery low." : string.Create(CultureInfo.InvariantCulture, $"Battery low, {battery.Calm:0.0} volts."));
    }

    /// <summary>Spoken by the app's voice, as a countdown's cue is; logged as what it is.</summary>
    private void SayLocked(string say)
    {
        _cueEvent = new CountdownCueEventArgs(say);
        _journal.Add(EventCategory.State, EventSeverity.Info, "Said", say);
    }

    private void CueLocked(string say)
    {
        _cueEvent = new CountdownCueEventArgs(say);
        _journal.Add(EventCategory.State, EventSeverity.Info, "Countdown", say);
    }

    /// <summary>Ends a countdown that is on. The next one needs its own key or click.</summary>
    private void CancelCountLocked(string say = "The countdown is off.")
    {
        _countdown.Reset();
        if (_countAsked)
        {
            _countAsked = false;
            CueLocked(say);
        }
    }

    /// <summary>What the start by itself needs on top of <see cref="StartGateLocked"/>, or null.</summary>
    private string? AutoStartGateLocked(BalanceRules rules, long now) =>
        !_seenLying ? "Lay it down first, then stand it up. It starts by itself."
        : _flight is null && _time.GetElapsedTime(_armedAt, now) > rules.AutoStartWindow ? Expired // a flight waits for him as long as it is armed
        : null;

    private void BeginRunLocked(IBikeLink link, long now, string title)
    {
        _pauseNote = null;
        _countAsked = false;
        _countdown.Reset();
        _startTone = null;
        _letGoOwed = false;
        _running = true;
        _runStartedAt = now;
        ForgetHomeLocked();
        ForgetLandingLocked();
        ForgetToldLocked();
        (_scaleNotes, _scaleWatch) = (_toldBefore.Scale.Count, null);
        _lateSince = null;
        _repeats = 0;
        _runFault = null;
        _benchDayStop = null;
        _stopWatch = null;
        _startGate = null;
        _startedEvent = true;
        _calibrateRequested = null;
        _calibratingSince = null;
        _calibrationRan = false;
        _drift.Clear();
        _turn = null;
        _turnNote = null;
        _firmwareNote = null;
        _startRefused = false;
        _dipsWritten = _telemetry.Snapshot().BatteryState?.Dips ?? 0;
        _pullSaid = null;
        BeginForwardLocked();
        _reasonBeforeRun = _firmware?.Reason ?? 0;
        _zerosBeforeRun = _firmware is { IsReworked: true } f ? new BalanceZeros(f.ZeroRoll, f.ZeroPitch) : null;
        OweStopLocked(link); // also without a start frame of ours: it runs until it is stopped
        _journal.Add(EventCategory.State, EventSeverity.Warning, title,
            string.Create(CultureInfo.InvariantCulture, $"stops by itself after {RunLimitLocked(link.Profile).TotalSeconds:0} s{(_benchDay ? "; bench day limits on" : string.Empty)}"));
    }

    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateRunLocked(
        IBikeLink link, BalanceRules rules, long now, TelemetrySnapshot snapshot, bool fresh)
    {
        WatchToldLocked(snapshot);
        WatchScoreLocked(snapshot);
        WatchStartTakenLocked(rules, now, snapshot);
        WatchScaleLocked(now, snapshot);
        if (!_armed)
        {
            // refused: the stop sequence below
        }
        else if (!fresh)
        {
            var lost = _focusLost || _intentAt == 0;
            FinishRunLocked(lost ? "input lost" : "dead-man", AlertLevel.Warning,
                lost ? "The window lost focus, or the Drive page was left." : "No input for 300 ms (dead-man).");
        }
        else if (RunRemainingLocked() <= TimeSpan.Zero && !(_startByFrame && _firmware is { WaitsToStart: true })) // 2.4.0 still waits for its moment: the run's time counts from the catch
        {
            FinishRunLocked("time limit", AlertLevel.Info, null);
        }

        // Only in a run that nothing above has ended: the test pattern stands in for released keys, never for a held one.
        // What a lost link left of an order comes before the pattern's next step.
        var played = _armed && !FinishRestLocked(now, snapshot) ? StepPatternLocked(now, snapshot) : DriveIntent.None;
        if (_deadLine is not null)
        {
            _current = DriveCommand.Stop;
            return null; // the pattern drops the app's own link now (flight 5's run "The link")
        }


        if (!_armed)
        {
            return StopDueLocked(now) ? PrepareLocked(link, NextStopLocked(link.Profile), _stopReason, now, snapshot) : null;
        }

        var settled = _time.GetElapsedTime(_runStartedAt, now) >= rules.SettleBeforeMove;
        var asked = AligningLocked ? DriveIntent.None : _intent.IsNeutral ? played : _intent; // after ten spins the arrow keys turn it by steps, and nothing drives
        var desired = _inputLocked || asked.IsNeutral || !settled
            ? DriveCommand.Neutral
            : _policy.CommandFor(asked, link.Profile.Caps);
        if (desired.Steering == 0)
        {
            _turnSince = null;
            _turnBase = null;
        }
        else if (CurveLocked(desired))
        {
            _turnSince = null; // open firmware 2.3.0 drives it as a curve and looks after its reaction wheels itself
            _turnBase = null;
        }
        else if (TurnGainLocked(desired, snapshot) >= rules.TurnReleaseWheel
            || _time.GetElapsedTime(_turnSince ??= now, now) >= rules.TurnMaxHold)
        {
            var gain = TurnGainLocked(desired, snapshot);
            _turnSince = null;
            _turnBase = null;
            desired = DriveCommand.Neutral;
            _inputLocked = true; // until every direction is released
            _turnReleased = true;
            _pauseNote = "Turn released: turns are kept short, they speed up the reaction wheels. Let go of the keys.";
            _journal.Add(EventCategory.Safety, EventSeverity.Info, "Turn released by the app",
                string.Create(CultureInfo.InvariantCulture,
                    $"reaction wheels {snapshot.Wheel} and {snapshot.WheelB}, {gain?.ToString(CultureInfo.InvariantCulture) ?? "?"} gained in the turn; a turn ends when a reaction wheel gained {rules.TurnReleaseWheel} or after {rules.TurnMaxHold.TotalMilliseconds:0} ms"));
        }

        _current = desired;
        if (EvaluateTurnLocked(link, now, snapshot, desired) is { } turn)
        {
            return turn;
        }

        if (EvaluateCalibrationLocked(link, now, snapshot, desired) is { } calibrate)
        {
            return calibrate;
        }

        if (desired.IsNeutral && _turn is null && EvaluateLawLocked(link, now, snapshot) is { } law)
        {
            return law;
        }

        // Open firmware 2.5.0: "come home", in place of a "released" as well; a direction ends it.
        if (_turn is null && EvaluateHomeLocked(link, now, snapshot, desired) is { } home)
        {
            return home;
        }

        // Open firmware 2.7.0: a drive by distance, a step of a flight pattern only.
        if (_turn is null && EvaluateDistanceLocked(link, now, snapshot, desired) is { } distance)
        {
            return distance;
        }

        // Open firmware 3.1.0: the lab, the hold's set, an arc and its radius, steps of a flight pattern only.
        if (_turn is null && EvaluateOrderLocked(link, now, snapshot, desired) is { } lab)
        {
            return lab;
        }

        // Open firmware 3.9.1: the owner's word at home, "this is home, and straight": the same three frames with zeros (SafetyController.Zone.cs).
        if (EvaluateWordLocked(link, now, snapshot, desired) is { } word)
        {
            return word;
        }

        // Open firmware 3.7.0: the true place and heading from the camera tool, in the slots of a released stick, while the robot stands.
        if (EvaluateTruthLocked(link, now, snapshot, desired) is { } truth)
        {
            return truth;
        }

        // In place of a "released", as a turn's page 5 is; never while a direction is asked for. While a turn is under way only to step down:
        // a full turn takes a minute, and a link that is too full must not wait for its end.
        if (desired.IsNeutral && (_turn is null || (_fastSteppingDown && _turn is { Stage: TurnStage.Turning })) && EvaluateFastDataLocked(link, now, snapshot, idle: false) is { } fast)
        {
            return fast;
        }

        var changed = _lastSent != desired;
        var pause = desired.IsNeutral || _repeats < QuickRepeats ? SafetyLimits.ResendInterval
            : _firmware is { IsReworked: true } ? SteadyResendVersioned : SteadyResend;
        if (!changed && _time.GetElapsedTime(_lastSendStart, now) < pause)
        {
            return null;
        }

        var send = PrepareLocked(link, desired, changed ? (desired.IsNeutral ? "balance" : "input") : "resend", now, snapshot);
        if (send is not null)
        {
            _repeats = changed ? 0 : _repeats + 1;
        }

        return send;
    }

    /// <summary>
    /// How much faster a reaction wheel turns in this turn's direction than when the turn began, the larger of the two;
    /// null without a turn or a reading. A left turn drives both negative, a right turn both positive; towards the
    /// back left the robot turns right. Measured from the start of the turn, not from zero: the reaction wheels may stand
    /// near 30 against each other before it (2026-12-14), and a turn released at once is no turn.
    /// </summary>
    internal static int? TurnGain(DriveCommand command, TelemetrySnapshot snapshot, (int A, int B)? since)
    {
        if (command.Steering == 0 || WheelsOf(snapshot) is not { } now)
        {
            return null;
        }

        var (a0, b0) = since ?? (0, 0);
        return TurnsLeft(command) ? Math.Max(a0 - now.A, b0 - now.B) : Math.Max(now.A - a0, now.B - b0);
    }

    private int? TurnGainLocked(DriveCommand command, TelemetrySnapshot snapshot)
    {
        var left = TurnsLeft(command);
        if (_turnBase is null || _turnLeft != left)
        {
            _turnBase = WheelsOf(snapshot); // a turn that changes direction is measured afresh
            _turnLeft = left;
        }

        return TurnGain(command, snapshot, _turnBase);
    }

    private static bool TurnsLeft(DriveCommand command) => command.Steering > 0 == command.Speed >= 0;

    private static (int A, int B)? WheelsOf(TelemetrySnapshot snapshot) =>
        snapshot.Wheel is { } a && snapshot.WheelB is { } b ? (a, b) : null;

    /// <summary>Why a start may not be sent now, or null.</summary>
    private string? StartGateLocked(BalanceRules rules, long now, TelemetrySnapshot snapshot, bool fresh)
    {
        if (!_supervised)
        {
            return "Supervised verification is off.";
        }

        if (_lockout is not null)
        {
            return _lockout;
        }

        if (_firmware is { OnTrial: true })
        {
            return "The firmware is on trial: it takes no start until it has confirmed itself.";
        }

        if (!fresh)
        {
            return "Click the Drive page first: no input arrives.";
        }

        if (_inputLocked || !_intent.IsNeutral)
        {
            return "Release all direction keys first.";
        }

        if (!snapshot.IsLive)
        {
            return "The robot's status line is late.";
        }

        if (_balancePoint?.Evaluate().AllowsStart != true)
        {
            return "Measure the balance point first.";
        }

        if (snapshot.WheelPeak is not { } peak || peak > rules.StillWheel || Math.Abs(snapshot.Gyro ?? 0) > rules.StillWheel)
        {
            return "A wheel is still turning. Wait until all three stand still.";
        }

        // Not for a firmware with the wide start: the rule is there because the stock program may rewrite its zero when a wheel ran at 100,
        // and the open firmware never does (F6: it only sent him to the switch after every fall).
        if (_restartNeeded && !WideStartLocked)
        {
            return "It ran fast before. Switch it off for 5 seconds first.";
        }

        if (WideStartLocked)
        {
            return WideGateLocked(rules, now, snapshot);
        }

        var (tolerance, hold, near) = _autoStart
            ? (rules.AutoStartTolerance, rules.AutoStartHold, _autoNearSince)
            : (rules.StartTolerance, rules.StartHold, _nearSince);
        if (snapshot.Lean is not { } lean || lean > tolerance)
        {
            return string.Create(CultureInfo.CurrentCulture,
                $"Hold it within {tolerance:0}° of both zeros (now {snapshot.Lean ?? 0:0.0}° off).");
        }

        return near is not { } since || _time.GetElapsedTime(since, now) < hold
            ? string.Create(CultureInfo.CurrentCulture, $"Hold it still there for {hold.TotalSeconds:0.0} seconds.")
            : null;
    }

    /// <summary>The firmware takes the start in his hands and catches the robot: open firmware 2.2.0 on, with the app's support for it on.</summary>
    private bool WideStartLocked => _firmware is { WideStart: true };

    /// <summary>
    /// The last gate of a wide start, asked once every other one is open: roughly upright, for two status lines. Whether it is still enough the
    /// firmware judges itself (SF-13), from angles 0.2 s newer than the app's. Also says how near it is, for the tone.
    /// </summary>
    private string? WideGateLocked(BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (snapshot is not { Roll: { } roll, Pitch: { } pitch, ZerosInUse: { } zero })
        {
            return "No angles yet.";
        }

        var side = Math.Abs(BalanceRules.AngleChange(roll, zero.Roll) - _balanceSide); // 3.1.2: where it balanced last
        var front = Math.Abs(BalanceRules.AngleChange(pitch, zero.Pitch));
        if (_autoStart && !_countdownOn && AutoStartGateLocked(rules, now) is null)
        {
            _startTone = StartTone.Step(side, front, rules);
        }

        if (_firmware is { WaitsToStart: true })
        {
            // The owner's order F8: he lifts it and lets go, nothing else. The start goes out as soon as the robot is seen raised; the firmware
            // waits by itself (up to 10 s) and takes the first moment in which it can be caught, by where it is heading. No holding still.
            return side > rules.RaisedLean || front > rules.RaisedLean
                ? string.Create(CultureInfo.CurrentCulture, $"Stand it up (now {side:0.0}° sideways and {front:0.0}° front to back).")
                : null;
        }

        if (side > rules.WideStartRoll || front > rules.WideStartPitch)
        {
            return string.Create(CultureInfo.CurrentCulture,
                $"Hold it roughly upright: within {rules.WideStartRoll:0.#}° sideways and {rules.WideStartPitch:0.#}° front to back (now {side:0.0}° and {front:0.0}°).");
        }

        return _wideNearSince is not { } since || _time.GetElapsedTime(since, now) < rules.WideStartHold ? "Hold it there for a moment." : null;
    }

    private void WatchBalanceLocked(BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (!snapshot.IsLive)
        {
            if (!GoesOnWithoutLineLocked(rules, now, snapshot))
            {
                if (HoldsThroughLocked && _link is { } link)
                {
                    RemakeLocked(link, "no sign of the robot for 1 s"); // a lost link, and that ends no run of this firmware
                    return;
                }

                TripRunLocked("Telemetry stopped", $"No telemetry for {AgeMs(snapshot)} ms.");
            }

            return;
        }

        _lateSince = null;

        // The owner's order F8 (2026-12-24): the app does not end a run for the battery. Flight 1 lost a run to one reading of 22.78 V under load.
        // The robot's own stop (22.2 V for 5 s) protects the cells and stays. The app says "battery low" and flies the rest of it: since F31 by the battery's calm voltage, once, and again every 0.3 V further down.
        // Armed and not started it still disarms below the voltage the firmware takes a start from: that start would be refused.
        if (_running)
        {
            WatchBatteryLocked(rules, snapshot);
        }
        else if (snapshot.Battery is not { } battery || battery < rules.RunMinBattery)
        {
            TripRunLocked("Battery low", string.Create(CultureInfo.InvariantCulture,
                $"The battery reads {snapshot.BatteryRaw ?? "nothing"} V, below {rules.RunMinBattery:0.0}. Charge it."));
            return;
        }

        // With such a firmware a garbled line is a lost line and no more: the good ones between them are read, and none for a second is a lost link.
        if (!StopsAloneLocked && _telemetry.RecentMalformed(TimeSpan.FromSeconds(1)) >= SafetyLimits.MalformedTripCount)
        {
            TripRunLocked("Telemetry garbled", "Several unreadable lines arrived.");
            return;
        }

        if (!_running)
        {
            return;
        }

        if (_benchDay && BenchDay.Check(_time.GetElapsedTime(_runStartedAt, now), snapshot) is { } day)
        {
            // Asked before the two rules below, so that a wheel that jumps past both limits from one line to the next is told aloud as
            // well. It only adds a reason to end the run now: without one the rules that always hold are asked as ever.
            _benchDayStop = day;
            TripRunLocked(day.Title, day.Why);
            return;
        }

        WatchForwardLocked(now, snapshot);
        var turning = _current.Steering != 0 || TurningLocked();
        FenceSaidLocked(snapshot);
        if (FenceFailedLocked(snapshot) is { } fence)
        {
            EndFlightLocked(fence.Title.ToLowerInvariant());
            SayLocked($"{fence.Title}. The day stops here.");
            TripRunLocked(fence.Title, fence.Why);
        }
        else if (HitLocked(snapshot))
        {
            // The owner's order F27: "After a hit it says so, stops the figure and does not drive on as if it knew its place."
            TripRunLocked("It hit something", "The robot felt a wall: it no longer knows its place, so the figure ends here.");
        }
        else if (snapshot.WheelPeak > rules.WheelLimit(turning, WheelRoomLocked))
        {
            TripRunLocked("Reaction wheel too fast", $"The reaction wheels read {snapshot.Wheel} and {snapshot.WheelB}; the app stops above {rules.WheelLimitText(turning, WheelRoomLocked)}.");
        }
        else if (snapshot is { Roll: { } roll, Pitch: { } pitch, ZerosInUse: { } zero } && LeanLocked(rules, roll, pitch, zero, now) is var lean && lean > StopLeanLocked(rules))
        {
            TripRunLocked("Leaning too far", string.Create(CultureInfo.InvariantCulture,
                $"It is {lean:0.0}° away from {(_firmware is { FindsBalance: true } ? "where it balances" : "its zeros")}; the limit is {StopLeanLocked(rules):0}°."));
        }
    }

    /// <summary>Runs whether armed or not: near the zeros, spun up, and does it really stop.</summary>
    private void WatchRestLocked(BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (!snapshot.IsLive)
        {
            _nearSince = null;
            _autoNearSince = null;
            _wideNearSince = null;
            _lastAngles = null;
            return;
        }

        if (_lastAngles?.Line != snapshot.FastCount && snapshot is { Roll: { } roll, Pitch: { } pitch })
        {
            if (_lastAngles is { } last && Math.Max(Math.Abs(BalanceRules.AngleChange(roll, last.Roll)), Math.Abs(BalanceRules.AngleChange(pitch, last.Pitch))) > rules.StartStep)
            {
                _nearSince = null; // tipping through the zeros is not holding it still
                _autoNearSince = null;
            }

            _lastAngles = (snapshot.FastCount, roll, pitch);
        }

        if (_firstReading)
        {
            _firstReading = false;
            if (snapshot.Battery == 0)
            {
                _restartNeeded = false; // it reads 0.00 V only in the first seconds after switching on
            }
        }

        _restartNeeded |= snapshot.WheelPeak >= rules.RestartWheel + (_firmware?.WheelRoom ?? 0);
        _nearSince = snapshot.Lean <= rules.StartTolerance ? _nearSince ?? now : null;
        _autoNearSince = snapshot.Lean <= rules.AutoStartTolerance ? _autoNearSince ?? now : null;
        _wideNearSince = snapshot is { Roll: { } r, Pitch: { } p, ZerosInUse: { } zero }
            && Math.Abs(BalanceRules.AngleChange(r, zero.Roll)) <= rules.WideStartRoll && Math.Abs(BalanceRules.AngleChange(p, zero.Pitch)) <= rules.WideStartPitch
            ? _wideNearSince ?? now : null;

        if (_stopWatch is not { } stoppedAt)
        {
            return;
        }

        var since = _time.GetElapsedTime(stoppedAt, now);
        if ((_stillSince is { } still && _time.GetElapsedTime(still, now) >= RestFor) || snapshot.Lean > rules.CutoffLean)
        {
            _stopWatch = null;
            _journal.Add(EventCategory.Safety, EventSeverity.Info, "Telemetry after the stop: not balancing any more",
                string.Create(CultureInfo.InvariantCulture, $"{since.TotalSeconds:0.0} s after it; reaction wheels {snapshot.Wheel} and {snapshot.WheelB}, {snapshot.Lean:0.0}° from the zeros"));
        }
        else if (since >= StopWatchFor && _stillSince is null && snapshot.Lean <= rules.StopLean)
        {
            _stopWatch = null;
            _journal.Add(EventCategory.Safety, EventSeverity.Error, "Still upright with turning reaction wheels after the stop",
                $"reaction wheels {snapshot.Wheel} and {snapshot.WheelB}");
            RaiseAlertLocked(AlertLevel.Critical, "It may still be running",
                $"The stop was acknowledged, but the {NameLocked()} is upright and its reaction wheels turn. Switch it off.");
        }
    }

    /// <summary>
    /// Is it balancing, whoever started it? It stays so through a reading with slow reaction wheels, until it is past the
    /// angle where the firmware cuts the motors or all wheels stood still. Found so after a reconnect: stop first.
    /// </summary>
    private void WatchActiveLocked(IBikeLink link, BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (!snapshot.IsLive || snapshot.Lean is not { } lean)
        {
            return;
        }

        var still = snapshot.WheelPeak <= rules.StillWheel && Math.Abs(snapshot.Gyro ?? 0) <= rules.StillWheel;
        _stillSince = still ? _stillSince ?? now : null;
        if (lean > rules.CutoffLean || (_stillSince is { } since && _time.GetElapsedTime(since, now) >= RestFor))
        {
            _balancing = false;
        }
        else if (snapshot.WheelPeak > rules.StartedWheel)
        {
            _balancing = true;
        }

        if (_backSince is not { } back)
        {
            return;
        }

        if (_balancing && _stopConfirmed && !_stopRequested)
        {
            _backSince = null;
            OweStopLocked(link);
            RequestStopLocked("reconnect");
            _journal.Add(EventCategory.Safety, EventSeverity.Error, $"The {NameLocked()} is balancing after the reconnect: sending stop",
                $"reaction wheels {snapshot.Wheel} and {snapshot.WheelB}; not started by the app");
            RaiseAlertLocked(AlertLevel.Critical, "Found balancing after the reconnect",
                $"The {NameLocked()} was balancing when the link came back. The app sends a stop, and then it falls. Keep clear, and switch it off once it is down.");
        }
        else if (_armed || lean >= rules.LyingLean || _time.GetElapsedTime(back, now) >= LookAfterReconnect)
        {
            _backSince = null;
        }
    }

    private void TripRunLocked(string title, string message)
    {
        _runFault = message;
        TripLocked(title, _running ? $"{message} Stop sent, disarmed. Let it fall; switch it off." : $"{message} Disarmed.");
    }

    /// <summary>A planned end (the time limit) or the dead-man: stop, then disarm.</summary>
    private void FinishRunLocked(string reason, AlertLevel level, string? fault)
    {
        var ran = _time.GetElapsedTime(_runStartedAt);
        _runFault = fault;
        DisarmLocked(reason);
        _journal.Add(EventCategory.State, level == AlertLevel.Info ? EventSeverity.Info : EventSeverity.Warning, $"Run ended: {reason}",
            string.Create(CultureInfo.InvariantCulture, $"after {ran.TotalSeconds:0.0} s; stop, then disarm"));
        RaiseAlertLocked(level, "Run ended",
            string.Create(CultureInfo.CurrentCulture, $"{(fault is null ? string.Empty : fault + " ")}Stop sent after {ran.TotalSeconds:0.0} s. Wait until both reaction wheels stand still before you touch it."));
    }

    /// <summary>Called by every disarm: closes the run, if there is one.</summary>
    private void EndRunLocked(string reason, string? fault = null)
    {
        _startRequested = null;
        _startGate = null;
        CancelCountLocked();
        if (!_running)
        {
            return;
        }

        EndScoreLocked(reason is "time limit" or "test pattern done");
        _running = false;
        _letGoOwed = false;
        (_rest, _restOver, _homeAgain) = (null, false, false);
        var never = _startByFrame && _firmware is { StartChecks: true }; // our start frame went out and no wheel ever moved: the robot did not start
        _again = reason is "internal error" or "link lost" or "closing" ? null : (_mode, LinkSession, _time.GetTimestamp());
        EndPatternLocked();
        fault ??= _runFault;
        _endedEvent = new RunEndedEventArgs(_time.GetElapsedTime(_runStartedAt), fault) { BenchDay = _benchDayStop, Planned = reason is "time limit" or "test pattern done" };
        _outcome = OutcomeLocked(reason, fault);
        _runFault = null;
        _startByFrame = false;
        _calibrateRequested = null;
        if (_turn is not null)
        {
            _turn = null;
            _turnNote = "The run ended before the turn did.";
        }

        if (_calibratingSince is { } since)
        {
            // Ended before the firmware's five seconds were over: the stop cancels it there too. (An open firmware may take
            // longer, but it can be done after five.)
            _calibratingSince = null;
            _calibrationRan = _time.GetElapsedTime(since) >= Devices.Unicycle.UnicycleFirmware.CalibrationTime;
        }

        ReadAfterRunLocked();
        WantBoxLocked();
        FlightRunEndedLocked(reason, never);
    }

    private RunOutcome OutcomeLocked(string reason, string? fault)
    {
        var (by, why) = reason switch
        {
            "e-stop" => (StoppedBy.Owner, $"Stop: {_stopSource}."),
            "disarm" => (StoppedBy.Owner, "Disarmed by hand."),
            "closing" => (StoppedBy.Owner, "The connection or the app was closed."),
            "supervised verification off" => (StoppedBy.Owner, "Supervised verification was switched off."),
            "time limit" => (StoppedBy.App, string.Create(CultureInfo.CurrentCulture, $"The run time was over: {RunLimitLocked(_link?.Profile ?? _telemetry.Profile).TotalSeconds:0} s.")),
            "test pattern done" => (StoppedBy.App, "The test pattern was played to its end."),
            "link lost" => (StoppedBy.Link, _gapWhy ?? "The app could not stop it then. It sends the stop as soon as the link is back."),
            "start refused" => (StoppedBy.Refused, "No motor ran."),
            "internal error" => (StoppedBy.App, "A problem in the app's own safety check."),
            _ => (StoppedBy.App, fault ?? "A safety rule of the app."),
        };
        return new RunOutcome(by, why, _time.GetElapsedTime(_runStartedAt));
    }

    // ---- stop sequence ------------------------------------------------------------------------

    private DriveCommand NextStopLocked(IDeviceProfile profile) =>
        profile.StopSequence[Math.Min(_stopIndex, profile.StopSequence.Count - 1)];

    /// <summary>True when this acknowledged frame completes a stop.</summary>
    private bool StopCompleteLocked(IDeviceProfile profile, DriveFrame frame)
    {
        if (profile.StopSequence.Count == 1)
        {
            return frame.IsStop;
        }

        if (_armed || !_stopRequested || frame.Command != NextStopLocked(profile))
        {
            return false;
        }

        _stopFailures = 0;
        return ++_stopIndex >= profile.StopSequence.Count;
    }

    /// <summary>A confirmed stop after a run: check in the telemetry that the robot really stopped.</summary>
    private void WatchStopLocked(IDeviceProfile profile)
    {
        if (profile.Balance is not null && _stopReason != "closing")
        {
            _stopWatch = _time.GetTimestamp();
        }
    }

    /// <summary>
    /// For some time after switching on, the robot reports angles that are several degrees off and creep to the
    /// right value (seen 2026-12-13: 17 degrees off at first, 2 after 9 s). A start on those would be a tilted start,
    /// so arming waits until both angles stood still, once per connection, with the robot lying down.
    /// </summary>
    private void WatchSettlingLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_settled || snapshot.Profile.Balance is not { } rules)
        {
            return;
        }

        if (!snapshot.IsLive || snapshot.Roll is not { } roll || snapshot.Pitch is not { } pitch || !(snapshot.Lean >= rules.LyingLean))
        {
            _restAngles = null;
            return;
        }

        if (_restAngles is not { } rest
            || Math.Abs(BalanceRules.AngleChange(roll, rest.Roll)) > rules.SettledChange
            || Math.Abs(BalanceRules.AngleChange(pitch, rest.Pitch)) > rules.SettledChange)
        {
            _restAngles = (roll, pitch, now);
            return;
        }

        _settled = _time.GetElapsedTime(rest.Since, now) >= rules.SettledFor;
    }

    private void ResetBalanceLocked(long now)
    {
        _running = false;
        _startRequested = null;
        _startGate = null;
        _supervised = false;
        _autoStart = false;
        CancelCountLocked();
        _seenLying = false;
        _lastAngles = null;
        ForgetSideLocked();
        ForgetForwardLocked();
        FlightLinkChangedLocked();
        ResetPatternLocked();
        ResetLawsLocked();
        _runLimit = null;
        _nearSince = null;
        _autoNearSince = null;
        _stopWatch = null;
        _stopIndex = 0;
        _balancing = false;
        _stillSince = null;
        _backSince = null;
        _firstReading = true;
        _restAngles = null;
        _settled = false;
        ResetGainsLocked();
        if (_linkDownAt is not { } down || _link?.Profile.Balance is not { } rules || _time.GetElapsedTime(down, now) >= rules.PowerOffGap)
        {
            _restartNeeded = false;
        }
    }

    // ---- readiness and helpers ------------------------------------------------------------------

    private IEnumerable<ReadinessCheck> BalanceChecksLocked(DriveMode mode, BalanceRules rules, TelemetrySnapshot snapshot)
    {
        yield return new("Supervised verification", _supervised && mode == DriveMode.Supervised,
            mode != DriveMode.Supervised ? $"{snapshot.Profile.DisplayName} has no {mode} mode."
            : _supervised ? "On for this session." : "Switch it on first, on the Drive page.");
        var still = snapshot.WheelPeak <= rules.StillWheel && Math.Abs(snapshot.Gyro ?? 0) <= rules.StillWheel;
        yield return new("Wheels still", still, still ? "All three stand still." : "A wheel is turning. Wait until all three stand still.");
        yield return new("Angles settled", _settled,
            _settled ? "They stood still while it was lying." : "After switching on, the angles creep for 10 to 20 seconds. Leave it lying still.");
        var fast = _restartNeeded && !WideStartLocked;
        yield return new("No fast run before", !fast,
            fast ? "It ran fast and may have moved its own zero. Switch it off for 5 seconds." : "Its zeros are as read at switch-on.");
        if (_gainsState != GainsState.None)
        {
            yield return new("Balance settings", _gainsState is GainsState.Done or GainsState.Custom, GainsNoteLocked()!);
        }

        var point = _balancePoint?.Evaluate();
        yield return new("Balance point measured", point?.AllowsStart == true, point?.Summary ?? "Not measured.");
    }

    private TimeSpan RunLimitLocked(IDeviceProfile profile) => _runLimit ?? profile.Balance?.RunLimits[0] ?? TimeSpan.Zero;

    private TimeSpan RunRemainingLocked()
    {
        var left = RunLimitLocked(_link?.Profile ?? _telemetry.Profile) - _time.GetElapsedTime(_runStartedAt);
        return left > TimeSpan.Zero ? left : TimeSpan.Zero;
    }

    /// <summary>
    /// How long until the run in progress comes to its planned end: its time limit, or the end of the test pattern's last step where that
    /// comes first. Null outside a run. For the end beep; it only tells, and nothing here decides when a run ends.
    /// </summary>
    public TimeSpan? PlannedEndIn
    {
        get
        {
            lock (_gate)
            {
                if (!_running)
                {
                    return null;
                }

                var left = RunRemainingLocked();
                if (_gap is null && _pattern is { } pattern && _patternStep is { } at && at == pattern.Steps.Count - 1 && pattern.Steps[at] is { Action: not PatternAction.Turn } last)
                {
                    var step = last.For - _time.GetElapsedTime(_patternStepAt);
                    left = step < left ? step : left;
                }

                return left > TimeSpan.Zero ? left : TimeSpan.Zero;
            }
        }
    }

    private void RaiseRunEvents()
    {
        bool started;
        RunEndedEventArgs? ended;
        CountdownCueEventArgs? cue;
        lock (_gate)
        {
            (started, _startedEvent) = (_startedEvent, false);
            (ended, _endedEvent) = (_endedEvent, null);
            (cue, _cueEvent) = (_cueEvent, null);
        }

        try
        {
            if (cue is not null)
            {
                CountdownCue?.Invoke(this, cue);
            }

            if (started)
            {
                RunStarted?.Invoke(this, EventArgs.Empty);
            }

            if (ended is not null)
            {
                RunEnded?.Invoke(this, ended);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "A listener of the run failed");
        }
    }
}
