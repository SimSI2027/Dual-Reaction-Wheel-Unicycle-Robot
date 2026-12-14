using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;

namespace BalanceControl.Core.Telemetry;

public enum StartupStep
{
    /// <summary>The guide is not running.</summary>
    Idle,

    /// <summary>Step 1: switch the device off.</summary>
    SwitchOff,

    /// <summary>Step 2: hold it upright and switch it on.</summary>
    HoldAndSwitchOn,

    /// <summary>Step 3: the link is up, the control loop has not started yet. Keep still.</summary>
    Starting,

    /// <summary>Step 4: the control loop started with the device upright. Let go now.</summary>
    Release,

    /// <summary>Command-started device, step 1: lying still, switched on.</summary>
    LieStill,

    /// <summary>Command-started device, step 2: its angles settle.</summary>
    Settle,

    /// <summary>Command-started device, step 3: held near the balance point.</summary>
    HoldNear,

    /// <summary>Command-started device, step 4: start it, then let go.</summary>
    ReadyToStart,

    /// <summary>It balanced through the settle time.</summary>
    Balancing,

    /// <summary>The actuator ran to full speed after the cue (released too late, or held).</summary>
    Runaway,

    /// <summary>The control loop started but the device was not upright in time.</summary>
    NotUpright,

    /// <summary>Telemetry was already running when the link came up: the start was not seen.</summary>
    Missed,

    /// <summary>It fell over after the cue.</summary>
    Fell,

    /// <summary>The device did not come back (reconnecting gave up, or it never started).</summary>
    TimedOut,
}

/// <summary>What the start guide shows right now.</summary>
public sealed record StartupStatus(StartupStep Step, string Title, string Instruction)
{
    private static readonly string[] PowerOnLabels = ["Switch off", "Hold upright, switch on", "Keep still", "Release"];

    public static StartupStatus Idle { get; } = new(StartupStep.Idle, "Start guide", string.Empty);

    /// <summary>Short names of the four steps.</summary>
    public IReadOnlyList<string> Labels { get; init; } = PowerOnLabels;

    /// <summary>1 to 4 for the guided steps, 0 otherwise.</summary>
    public int Number => Step switch
    {
        StartupStep.SwitchOff or StartupStep.LieStill => 1,
        StartupStep.HoldAndSwitchOn or StartupStep.Settle => 2,
        StartupStep.Starting or StartupStep.HoldNear => 3,
        StartupStep.Release or StartupStep.ReadyToStart => 4,
        _ => 0,
    };

    public bool IsActive => Step != StartupStep.Idle;

    /// <summary>True for the short time the "release now" cue is shown.</summary>
    public bool IsCue { get; init; }

    public bool IsOutcome => Step is StartupStep.Balancing or StartupStep.Runaway or StartupStep.NotUpright
        or StartupStep.Missed or StartupStep.Fell or StartupStep.TimedOut;

    public bool Succeeded => Step == StartupStep.Balancing;
}

/// <summary>
/// The guided start with the "release now" cue (docs/devices/bike/startup-procedure.md). It watches telemetry for
/// the control loop starting: the first packet after the boot silence. Once a few packets in a row show
/// the attitude inside the profile's balance band and the actuator calm, it raises <see cref="ReleaseCue"/>.
/// Receive only: it reads decoded packets and the connection state and never transmits.
/// </summary>
public sealed class StartupCoach : IDisposable
{
    /// <summary>How long the guide waits in step 3 for the first packet before giving up.</summary>
    public static readonly TimeSpan StartTimeout = TimeSpan.FromSeconds(15);

    /// <summary>Pause between reconnect attempts while the guide waits for the device to come back.</summary>
    public static readonly TimeSpan FastRetry = TimeSpan.FromMilliseconds(500);

    /// <summary>A good result is shown this long, then the guide closes by itself.</summary>
    public static readonly TimeSpan SuccessShownFor = TimeSpan.FromSeconds(8);

    private readonly object _gate = new();
    private readonly TelemetryMonitor _telemetry;
    private readonly ConnectionManager _connection;
    private readonly TimeProvider _time;
    private readonly EventJournal? _journal;

    private StartupStep _step;
    private StartupRules? _rules;
    private IDeviceProfile _profile;
    private long _stepAt;
    private long? _lastFast;
    private long? _clearedAt;
    private long? _linkAt;
    private long? _loopStartAt;
    private long? _cueAt;
    private long? _runawaySince;
    private TimeSpan _startSilence;
    private int _goodPackets;
    private bool _seenTilted;
    private string _outcome = string.Empty;
    private BalanceStartGuide? _guide;

    public StartupCoach(TelemetryMonitor telemetry, ConnectionManager connection, TimeProvider time, EventJournal? journal = null)
    {
        _telemetry = telemetry;
        _connection = connection;
        _time = time;
        _journal = journal;
        _profile = telemetry.Profile;
        telemetry.PacketDecoded += OnPacket;
        telemetry.Cleared += OnCleared;
    }

    /// <summary>
    /// Raised the moment the cue is due, on the thread that delivered the packet, so a sound can
    /// start without waiting for the next screen refresh.
    /// </summary>
    public event EventHandler? ReleaseCue;

    /// <summary>True when the connected device's profile declares a guided start.</summary>
    public bool IsAvailable => _telemetry.Profile.HasStartGuide;

    /// <summary>The rules in use while the guide runs.</summary>
    public StartupRules? Rules
    {
        get
        {
            lock (_gate)
            {
                return _rules;
            }
        }
    }

    public void Dispose()
    {
        _telemetry.PacketDecoded -= OnPacket;
        _telemetry.Cleared -= OnCleared;
    }

    /// <summary>Starts the guide. Returns false with the reason when it cannot run.</summary>
    public bool Begin(out string? refusal)
    {
        var profile = _telemetry.Profile;
        if (profile.Balance is { } balance)
        {
            return BeginBalance(profile, balance, out refusal);
        }

        if (profile.Startup is not { } rules)
        {
            refusal = $"{profile.DisplayName} has no start guide.";
            return false;
        }

        // Already switched off (still reconnecting) is fine: that is step 1 done.
        if (!_connection.IsConnected && _connection.Phase != ConnectionPhase.Reconnecting)
        {
            refusal = $"Connect to the {profile.ShortName} first, so the app can see it start.";
            return false;
        }

        var live = _telemetry.Snapshot().IsLive;
        lock (_gate)
        {
            _profile = profile;
            _rules = rules;
            _loopStartAt = null;
            _cueAt = null;
            _runawaySince = null;
            EnterLocked(live ? StartupStep.SwitchOff : StartupStep.HoldAndSwitchOn, _time.GetTimestamp());
        }

        _journal?.Add(EventCategory.State, EventSeverity.Info, "Start guide: started");
        refusal = null;
        return true;
    }

    private bool BeginBalance(IDeviceProfile profile, BalanceRules balance, out string? refusal)
    {
        if (!_connection.IsConnected)
        {
            refusal = $"Connect to the {profile.ShortName} first.";
            return false;
        }

        lock (_gate)
        {
            _profile = profile;
            _rules = null;
            EnterLocked(StartupStep.Idle, _time.GetTimestamp());
            _guide = new BalanceStartGuide(balance, profile.ShortName, _time, () => _telemetry.Firmware is { IsReworked: true } f ? new BalanceZeros(f.ZeroRoll, f.ZeroPitch) : null);
            var since = _linkAt ?? _time.GetTimestamp();
            foreach (var sample in _telemetry.History(TimeSpan.FromMinutes(1)))
            {
                // What arrived before the guide opened counts: it may have been lying there for a while.
                _guide.OnFast(since + (long)(sample.Time * _time.TimestampFrequency),
                    new FastPacket(sample.Roll, sample.Gyro, sample.Wheel) { Pitch = sample.Pitch, WheelB = sample.WheelB });
            }
        }

        _journal?.Add(EventCategory.State, EventSeverity.Info, "Start guide: started");
        refusal = null;
        return true;
    }

    /// <summary>The safety controller sent a start (wired in the app). For a running guide this is the cue.</summary>
    public void NoteStarted()
    {
        bool cue;
        lock (_gate)
        {
            cue = _guide?.OnStarted() ?? true; // the tone helps without the guide as well
        }

        if (cue)
        {
            ReleaseCue?.Invoke(this, EventArgs.Empty);
        }
    }

    /// <summary>The run ended; <paramref name="fault"/> is null when nothing went wrong.</summary>
    public void NoteStopped(TimeSpan ran, string? fault)
    {
        lock (_gate)
        {
            _guide?.OnStopped(ran, fault);
        }
    }

    /// <summary>Closes the guide (also dismisses a result).</summary>
    public void Cancel()
    {
        bool wasGuiding;
        lock (_gate)
        {
            wasGuiding = _step is StartupStep.SwitchOff or StartupStep.HoldAndSwitchOn or StartupStep.Starting
                || _guide is { Step: not (StartupStep.Balancing or StartupStep.Fell) };
            _guide = null;
            EnterLocked(StartupStep.Idle, _time.GetTimestamp());
        }

        if (wasGuiding)
        {
            _journal?.Add(EventCategory.State, EventSeverity.Info, "Start guide: cancelled");
        }
    }

    /// <summary>The current step. Also moves the guide on when time alone decides (polled by the UI).</summary>
    public StartupStatus Evaluate()
    {
        var connected = _connection.IsConnected;
        var phase = _connection.Phase;
        string? note = null;
        StartupStatus status;
        lock (_gate)
        {
            if (_guide is { } guide)
            {
                return guide.Evaluate();
            }

            var now = _time.GetTimestamp();
            if (_rules is { } rules)
            {
                note = AdvanceLocked(now, rules, connected, phase);
            }

            status = StatusLocked(now);
        }

        if (note is not null)
        {
            _journal?.Add(EventCategory.State, status.Succeeded ? EventSeverity.Info : EventSeverity.Warning, note);
        }

        return status;
    }

    private string? AdvanceLocked(long now, StartupRules rules, bool connected, ConnectionPhase phase)
    {
        var inStep = _time.GetElapsedTime(_stepAt, now);
        switch (_step)
        {
            case StartupStep.SwitchOff:
                var silentFor = _time.GetElapsedTime(_lastFast ?? _stepAt, now);
                if (!connected || silentFor >= rules.BootSilence)
                {
                    EnterLocked(StartupStep.HoldAndSwitchOn, now);
                }

                break;

            case StartupStep.HoldAndSwitchOn:
                if (!connected && phase is ConnectionPhase.Lost or ConnectionPhase.Idle or ConnectionPhase.Failed)
                {
                    return FinishLocked(StartupStep.TimedOut, now,
                        $"The app stopped waiting for the {_profile.ShortName}. Connect again, then start the guide once more.");
                }

                if (connected && _clearedAt is { } up && up >= _stepAt)
                {
                    EnterLocked(StartupStep.Starting, now); // a fresh link: the board is booting
                }

                break;

            case StartupStep.Starting:
                if (_loopStartAt is { } started)
                {
                    if (_time.GetElapsedTime(started, now) > rules.CueWindow)
                    {
                        return FinishLocked(StartupStep.NotUpright, now,
                            $"The {_profile.ShortName} started, but it was not upright. Lay it down, switch it off and try again.");
                    }
                }
                else if (!connected)
                {
                    EnterLocked(StartupStep.HoldAndSwitchOn, now);
                }
                else if (inStep > StartTimeout)
                {
                    return FinishLocked(StartupStep.TimedOut, now,
                        $"The {_profile.ShortName} did not start. Switch it off and on, then start the guide once more.");
                }

                break;

            case StartupStep.Release:
                var sinceCue = _time.GetElapsedTime(_cueAt ?? _stepAt, now);
                if (_time.GetElapsedTime(_lastFast ?? _stepAt, now) >= rules.BootSilence)
                {
                    return FinishLocked(StartupStep.TimedOut, now,
                        "Telemetry stopped right after the start. Check the battery, then try again.");
                }

                if (sinceCue >= rules.SettleTime)
                {
                    return FinishLocked(StartupStep.Balancing, now,
                        $"The {_profile.ShortName} is balancing. Lay it on its side before you switch it off.");
                }

                break;

            case StartupStep.Balancing:
                if (inStep >= SuccessShownFor)
                {
                    EnterLocked(StartupStep.Idle, now);
                }

                break;
        }

        return null;
    }

    private void OnCleared(object? sender, EventArgs e)
    {
        lock (_gate)
        {
            _clearedAt = _time.GetTimestamp();
            _linkAt = _clearedAt;
            _lastFast = null;
            if (_guide is not null && !ReferenceEquals(_profile, _telemetry.Profile))
            {
                _guide = null; // another robot
            }

            _guide?.OnLinkReset();
        }
    }

    private void OnPacket(object? sender, TelemetryPacket packet)
    {
        if (packet is not FastPacket fast)
        {
            return;
        }

        var cue = false;
        string? note = null;
        var good = false;
        lock (_gate)
        {
            var now = _time.GetTimestamp();
            var quietSince = _lastFast ?? _clearedAt;
            var quiet = quietSince is { } since ? _time.GetElapsedTime(since, now) : TimeSpan.Zero;
            _lastFast = now;
            if (_guide is { } guide)
            {
                guide.OnFast(now, fast);
                return;
            }

            if (_rules is not { } rules)
            {
                return;
            }

            switch (_step)
            {
                case StartupStep.SwitchOff when quiet >= rules.BootSilence:
                case StartupStep.HoldAndSwitchOn or StartupStep.Starting when _loopStartAt is null:
                    var signature = Math.Abs(fast.Roll - rules.Centre) <= rules.StartSignature && fast.Wheel == 0;
                    if (quiet < rules.BootSilence && !signature)
                    {
                        // Telemetry without the boot silence or the start signature: the loop was
                        // already running when the app connected, so the moment to let go has passed
                        // unseen. No cue.
                        note = FinishLocked(StartupStep.Missed, now,
                            $"The {_profile.ShortName} had already started when the app connected. Lay it down, switch it off and try again.");
                        break;
                    }

                    _loopStartAt = now;
                    _startSilence = quiet;
                    _goodPackets = 0;
                    _seenTilted = false;
                    EnterLocked(StartupStep.Starting, now);
                    cue = TryCueLocked(now, rules, fast, out note);
                    break;

                case StartupStep.Starting:
                    cue = TryCueLocked(now, rules, fast, out note);
                    break;

                case StartupStep.Release:
                    note = WatchReleaseLocked(now, fast);
                    break;
            }

            good = _step == StartupStep.Balancing;
        }

        if (cue)
        {
            ReleaseCue?.Invoke(this, EventArgs.Empty);
        }

        if (note is not null)
        {
            _journal?.Add(EventCategory.State, cue || good ? EventSeverity.Info : EventSeverity.Warning, note);
        }
    }

    private bool TryCueLocked(long now, StartupRules rules, FastPacket fast, out string? note)
    {
        note = null;
        var upright = Math.Abs(fast.Roll - rules.Centre) <= rules.Band;
        var calm = Math.Abs(fast.Wheel) <= rules.CalmActuator;
        _seenTilted |= !upright;
        if (!upright || !calm)
        {
            _goodPackets = 0;
            if (!calm && _seenTilted)
            {
                // The actuator is working because the device is tilted, not because of a late release.
                note = FinishLocked(StartupStep.NotUpright, now,
                    $"The {_profile.ShortName} was not upright when it started. Lay it down, switch it off and try again.");
            }
            else if (!calm)
            {
                note = FinishLocked(StartupStep.Runaway, now,
                    $"Too late: the {_profile.Labels.Actuator.ToLowerInvariant()} was already running. Lay the {_profile.ShortName} down, switch it off and try again.");
            }

            return false;
        }

        if (++_goodPackets < rules.CuePackets)
        {
            return false;
        }

        _cueAt = now;
        _runawaySince = null;
        EnterLocked(StartupStep.Release, now);
        note = string.Create(CultureInfo.InvariantCulture,
            $"Start guide: release cue ({_profile.Labels.Attitude.ToLowerInvariant()} {fast.Roll:0.0}, {_profile.Labels.Actuator.ToLowerInvariant()} {fast.Wheel}, after {_startSilence.TotalSeconds:0.0} s of silence)");
        return true;
    }

    private string? WatchReleaseLocked(long now, FastPacket fast)
    {
        // A lean just after the cue is not a verdict: the bike can still catch itself (it did from 85.0
        // on 2026-12-12). What follows decides: balancing, a fall or a runaway.
        var health = _profile.Health;
        if (health is null)
        {
            return null;
        }

        if (fast.Roll < health.WindowMin || fast.Roll > health.WindowMax)
        {
            return FinishLocked(StartupStep.Fell, now,
                $"The {_profile.ShortName} fell over. Switch it off and try again, holding it closer to the balance point.");
        }

        if (Math.Abs(fast.Wheel) >= health.RunawayWheel)
        {
            _runawaySince ??= now;
            if (_time.GetElapsedTime(_runawaySince.Value, now) >= health.RunawayTime)
            {
                return FinishLocked(StartupStep.Runaway, now,
                    $"The {_profile.Labels.Actuator.ToLowerInvariant()} ran to full speed. Lay the {_profile.ShortName} down, switch it off, and let go sooner next time.");
            }
        }
        else
        {
            _runawaySince = null;
        }

        return null;
    }

    private void EnterLocked(StartupStep step, long now)
    {
        _step = step;
        _stepAt = now;

        // While waiting for the device to be switched on again, reconnect attempts follow each other
        // quickly, so the link is up before the control loop starts, and do not give up: the operator
        // takes as long as they need.
        var waiting = step is StartupStep.SwitchOff or StartupStep.HoldAndSwitchOn or StartupStep.Starting;
        _connection.RetryInterval = waiting ? FastRetry : ConnectionManager.ReconnectInterval;
        _connection.KeepReconnecting = waiting;
    }

    private string FinishLocked(StartupStep step, long now, string outcome)
    {
        EnterLocked(step, now);
        _outcome = outcome;
        return $"Start guide: {Name(step)}";
    }

    private StartupStatus StatusLocked(long now)
    {
        if (_step == StartupStep.Idle || _rules is not { } rules)
        {
            return StartupStatus.Idle;
        }

        var name = _profile.ShortName;
        return _step switch
        {
            StartupStep.SwitchOff => new(_step, $"Switch the {name} off", rules.SwitchOffStep),
            StartupStep.HoldAndSwitchOn => new(_step, "Hold it upright, then switch on", rules.HoldStep),
            StartupStep.Starting => new(_step, "Keep still", rules.WaitStep),
            StartupStep.Release when _time.GetElapsedTime(_cueAt ?? _stepAt, now) < rules.CueShownFor =>
                new(_step, "Release now", rules.ReleaseStep) { IsCue = true },
            StartupStep.Release => new(_step, "Hands off", "Checking that it balances."),
            StartupStep.Balancing => new(_step, "Balancing", _outcome),
            StartupStep.Runaway => new(_step, "Released too late", _outcome),
            StartupStep.NotUpright => new(_step, "Not upright", _outcome),
            StartupStep.Missed => new(_step, "Start not seen", _outcome),
            StartupStep.Fell => new(_step, "It fell over", _outcome),
            _ => new(_step, "No start seen", _outcome),
        };
    }

    private static string Name(StartupStep step) => step switch
    {
        StartupStep.Balancing => "balancing",
        StartupStep.Runaway => "runaway after the cue",
        StartupStep.NotUpright => "not upright at the start",
        StartupStep.Missed => "start not seen (connected late)",
        StartupStep.Fell => "fell over after the cue",
        _ => "gave up waiting",
    };
}
