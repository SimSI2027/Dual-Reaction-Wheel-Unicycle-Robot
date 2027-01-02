using System.Globalization;
using System.Text.RegularExpressions;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Conductor;

/// <summary>Something happened in a script: the recordings keep it next to the telemetry.</summary>
public sealed record TestMark(string Script, string Step, string What, string Text);

/// <summary>Something was said by the app ("said") or understood by it ("heard").</summary>
public sealed record VoiceEvent(string Direction, string Text, double? Confidence, bool Taken)
{
    /// <summary>What the app did with a word it heard ("next step"); null when there is nothing to say about it. Shown, not recorded.</summary>
    public string? Effect { get; init; }
}

/// <summary>What became of a step.</summary>
public enum StepOutcome
{
    Open,
    Done,
    Skipped,
}

/// <summary>A script that was led to its end: what was done and what was left out.</summary>
public sealed record TestResult(TestScript Script, IReadOnlyList<StepOutcome> Outcomes)
{
    public int Done => Outcomes.Count(o => o == StepOutcome.Done);

    public IReadOnlyList<TestStep> Skipped => [.. Script.Steps.Where((_, i) => Outcomes[i] == StepOutcome.Skipped)];
}

/// <summary>What the conductor shows.</summary>
public sealed record ConductorView
{
    public TestScript? Script { get; init; }

    public int Index { get; init; }

    /// <summary>What became of each step so far, in the script's order.</summary>
    public IReadOnlyList<StepOutcome> Outcomes { get; init; } = [];

    /// <summary>The script that has just come to its end; null while one runs, and when it was ended before.</summary>
    public TestResult? Finished { get; init; }

    /// <summary>What to do now, large.</summary>
    public string Text { get; init; } = string.Empty;

    /// <summary>The fine print of the step.</summary>
    public string? More { get; init; }

    /// <summary>What was heard last, or why a step is not done yet.</summary>
    public string? Note { get; init; }

    /// <summary>The checklist is being read (arming dialog).</summary>
    public bool Confirming { get; init; }

    /// <summary>The last cue of a countdown start, large, until the run it began is over; null without one.</summary>
    public string? Countdown { get; init; }

    /// <summary>The microphone is asked for. It is open if there is one.</summary>
    public bool Listening { get; init; }

    public bool Active => Script is not null || Confirming;

    public TestStep? Step => Script is { } s && Index < s.Steps.Count ? s.Steps[Index] : null;

    /// <summary>"Step 3 of 12".</summary>
    public string Progress => Script is { } s ? string.Create(CultureInfo.CurrentCulture, $"Step {Math.Min(Index + 1, s.Steps.Count)} of {s.Steps.Count}") : string.Empty;
}

/// <summary>
/// Leads through a hands-on test by voice: one short instruction at a time, because the operator holds the robot and cannot
/// look at the screen.
/// <para>
/// <b>It cannot arm the robot or start a motor.</b> It knows the safety controller only through two things it is given: its
/// state, to read, and its emergency stop. So a spoken "stop" is one more stop, and everything else it hears only moves through the
/// script, confirms a point of the checklist or reads a value aloud. Arming stays a key press in the arm dialog.
/// </para>
/// </summary>
public sealed partial class TestConductor : IDisposable
{
    /// <summary>A word counts from this confidence on, unless the operator chose another limit.</summary>
    public const double DefaultThreshold = 0.7;

    public const double MinThreshold = 0.5;
    public const double MaxThreshold = 0.95;

    /// <summary>"Stop" counts earlier: a stop too many costs a fall onto the mat, a missed one may cost more.</summary>
    public const double StopThreshold = 0.5;

    /// <summary>Below this nothing is said about it: noise.</summary>
    private const double Noise = 0.35;

    private static readonly TimeSpan Poll = TimeSpan.FromMilliseconds(250);
    private static readonly TimeSpan AskAgain = TimeSpan.FromSeconds(6);

    /// <summary>A cue of the countdown is heard to its end before a script goes on talking.</summary>
    private static readonly TimeSpan CueTime = TimeSpan.FromSeconds(1.5);

    /// <summary>The same for the sentence that says why a bench day run was ended.</summary>
    private static readonly TimeSpan StoppedTime = TimeSpan.FromSeconds(7);

    private readonly object _gate = new();
    private readonly IVoice _voice;
    private readonly Func<SafetyStatus> _status;
    private readonly Func<TelemetrySnapshot> _telemetry;
    private readonly Action<string> _emergencyStop;
    private readonly Func<string?> _recordPoint;
    private readonly EventJournal _journal;
    private readonly TimeProvider _time;
    private readonly ITimer _timer;
    private readonly List<Action> _after = [];
    private double _threshold = DefaultThreshold;
    private ConductorView _view = new();
    private Checklist? _checklist;
    private long? _askedAt;
    private bool _listening;
    private bool _counting; // a countdown is on: only its cues are said, and only "stop" is taken
    private long? _cueAt;
    private long? _runStoppedAt; // when RunStopped spoke
    private bool _benchDay; // armed or running with the bench day setting on: "stop" is listened for

    private sealed record Checklist(IReadOnlyList<string> Items, Action<int, bool> Tick, Func<string?> Blocked)
    {
        public int At { get; init; }
    }

    /// <param name="status">Reads the state of the safety controller.</param>
    /// <param name="telemetry">Reads the robot's values.</param>
    /// <param name="emergencyStop">The emergency stop, with its source. The only thing the conductor can make happen on a robot.</param>
    /// <param name="recordPoint">Takes one measurement of the balance point; null when taken, otherwise why not.</param>
    public TestConductor(
        IVoice voice,
        Func<SafetyStatus> status,
        Func<TelemetrySnapshot> telemetry,
        Action<string> emergencyStop,
        Func<string?> recordPoint,
        EventJournal journal,
        TimeProvider time)
    {
        _voice = voice;
        _status = status;
        _telemetry = telemetry;
        _emergencyStop = emergencyStop;
        _recordPoint = recordPoint;
        _journal = journal;
        _time = time;
        _voice.Heard += OnHeard;
        _voice.Loudness += OnLoudness;
        _timer = time.CreateTimer(_ => Watch(), null, Poll, Poll);
    }

    /// <summary>The view changed. May come from any thread.</summary>
    public event EventHandler? Changed;

    public event EventHandler<TestMark>? Marked;

    public event EventHandler<VoiceEvent>? VoiceUsed;

    public ConductorView View
    {
        get
        {
            lock (_gate)
            {
                return _view;
            }
        }
    }

    /// <summary>The confidence a word needs (0.5 to 0.95); "stop" never needs more than <see cref="StopThreshold"/>.</summary>
    public double Threshold
    {
        get
        {
            lock (_gate)
            {
                return _threshold;
            }
        }

        set
        {
            lock (_gate)
            {
                _threshold = double.IsFinite(value) ? Math.Clamp(value, MinThreshold, MaxThreshold) : DefaultThreshold;
            }
        }
    }

    // ---- scripts -------------------------------------------------------------------------------------

    public void Begin(TestScript script)
    {
        Run(() =>
        {
            EndScriptLocked("another script was chosen");
            _view = _view with { Script = script, Outcomes = new StepOutcome[script.Steps.Count] };
            MarkLocked("begin", script.Title);
            ShowStepLocked();
        });
    }

    /// <summary>Ends the script where it is.</summary>
    public void End(string why) => Run(() =>
    {
        EndScriptLocked(why);
        _voice.Quiet();
    });

    /// <summary>A button, or a word that was understood.</summary>
    public void Do(VoiceCommand command, string source) => Run(() => DoLocked(command, source));

    // ---- the countdown start -----------------------------------------------------------------------

    /// <summary>
    /// Says and shows one cue of a countdown start. The safety controller counts; this is only its voice. The microphone is open from
    /// the first cue until the run is over, for one word: "stop". Nothing heard here can begin, resume or shorten a countdown.
    /// </summary>
    public void Cue(string text) => Run(() =>
    {
        var status = _status();
        _counting = status.CountdownAsked;
        _cueAt = _time.GetTimestamp();
        _view = _view with { Countdown = _counting || status.IsRunning ? text : null };
        ListenAsNeeded();
        SayLocked(text, cue: true);
    });

    /// <summary>The countdown or its run is over: the large text goes, and the microphone closes unless a test needs it.</summary>
    private void WatchCountdownLocked()
    {
        var status = _status();
        _counting = status.CountdownAsked;
        if (!_counting && !status.IsRunning)
        {
            _view = _view with { Countdown = null };
            ListenAsNeeded();
        }
        else if (!_counting && !CueSoundsLocked())
        {
            _view = _view with { Countdown = "Hands off." };
        }
    }

    private bool CueSoundsLocked() => (_cueAt is { } at && _time.GetElapsedTime(at) < CueTime)
        || (_runStoppedAt is { } stopped && _time.GetElapsedTime(stopped) < StoppedTime);

    // ---- the bench day setting ----------------------------------------------------------------------

    /// <summary>The safety controller ended a run at a limit of the bench day: says why. Nobody may be at the screen.</summary>
    public void RunStopped(string say) => Run(() =>
    {
        _runStoppedAt = _time.GetTimestamp();
        NoteLocked(say);
        SayLocked(say, cue: true);
    });

    private static bool BenchDayNeedsEar(SafetyStatus status) => status is { BenchDayOn: true, IsArmed: true };

    // ---- the checklist of the arm dialog -----------------------------------------------------------

    /// <summary>
    /// Reads the points of the arming checklist one by one; each "ready" or "done" confirms the one just read (the owner's standing
    /// approval of 2026-12-14: item by item, at the robot, never a blanket yes). Arming itself is not done here.
    /// </summary>
    /// <param name="tick">Sets the tick of a point.</param>
    /// <param name="blocked">Why the robot cannot be armed although every point is confirmed; null when it can.</param>
    public void ReadChecklist(IReadOnlyList<string> items, Action<int, bool> tick, Func<string?> blocked) => Run(() =>
    {
        _checklist = new Checklist(items, tick, blocked);
        ReadItemLocked(first: true);
    });

    public void CloseChecklist() => Run(() =>
    {
        if (_checklist is null)
        {
            return;
        }

        _checklist = null;
        _view = _view with { Confirming = false };
        if (_view.Script is not null)
        {
            ShowStepLocked(speak: false);
        }
    });

    public void Dispose()
    {
        _timer.Dispose();
        _voice.Heard -= OnHeard;
        _voice.Loudness -= OnLoudness;
        _voice.Listen(false);
        _voice.Quiet();
    }

    // ---- what was heard -----------------------------------------------------------------------------

    /// <summary>
    /// The word "close" was heard, sure enough (as a "stop" must be). Whoever listens decides what it means; the conductor only passes it on, as it passes
    /// a "stop" on: it still has no way to arm or to start.
    /// </summary>
    public event EventHandler<string>? CloseHeard;

    private void OnHeard(object? sender, VoiceHeard heard)
    {
        var word = heard.Command.ToString().ToLowerInvariant();
        if (heard.Command == VoiceCommand.Close)
        {
            var sure = heard.Confidence >= StopThreshold && !heard.DuringSpeech;
            if (sure)
            {
                CloseHeard?.Invoke(this, string.Create(CultureInfo.InvariantCulture, $"the word \"close\", confidence {heard.Confidence:0.00}"));
            }

            Run(() => VoiceLocked("heard", word, heard.Confidence, sure, sure ? "passed on as \"too close\"" : null));
            return;
        }

        if (heard.Command == VoiceCommand.Stop)
        {
            // First of all, outside every lock, whatever is going on, also while the app itself speaks.
            var stop = heard.Confidence >= StopThreshold;
            if (stop)
            {
                _emergencyStop(string.Create(CultureInfo.InvariantCulture, $"voice, confidence {heard.Confidence:0.00}"));
            }

            Run(() =>
            {
                VoiceLocked("heard", word, heard.Confidence, stop);
                NoteLocked(stop ? _status().StopKept ? "Heard: stop. There is no link: the stop is kept." : "Heard: stop. The stop was sent." : "That sounded like stop. Say it again, or press Space.");
                if (stop)
                {
                    SayLocked(_status() switch
                    {
                        { IsConnected: true } => "Motors off. Switch it off once it is down.",
                        { StopKept: true } => "To stop it now, use the power switch.", // "Stop is kept." was said by the safety controller
                        _ => "Not connected. Use the power switch.",
                    });
                }
            });
            return;
        }

        Run(() =>
        {
            if (_sound.Asking && heard.Command is VoiceCommand.Ready or VoiceCommand.Done)
            {
                // Said at the robot, between two words: it was heard there.
                var sure = heard.Confidence >= _threshold && !heard.DuringSpeech && _soundSaid > 0;
                VoiceLocked("heard", word, heard.Confidence, sure, sure ? "the sound check is answered" : null);
                if (sure)
                {
                    EndSoundLocked(true, string.Create(CultureInfo.InvariantCulture, $"voice, confidence {heard.Confidence:0.00}"));
                }

                return;
            }

            var taken = heard.Confidence >= _threshold && !heard.DuringSpeech && _view.Active && !_counting;
            if (taken)
            {
                var at = _after.Count; // the word is reported before what it does, as it was heard
                _after.Add(() => { });
                var effect = DoLocked(heard.Command, string.Create(CultureInfo.InvariantCulture, $"voice, confidence {heard.Confidence:0.00}"));
                var used = new VoiceEvent("heard", word, heard.Confidence, true) { Effect = effect };
                _after[at] = () => VoiceUsed?.Invoke(this, used);
                return;
            }

            VoiceLocked("heard", word, heard.Confidence, taken: false, heard.DuringSpeech && _view.Active ? "not used, the app was speaking" : null);
            if (heard.DuringSpeech)
            {
                return;
            }

            if (_view.Active && !_counting && heard.Confidence >= Noise)
            {
                NoteLocked(string.Create(CultureInfo.CurrentCulture, $"Perhaps \"{word}\" ({heard.Confidence:P0} sure). Not sure enough."));
                var now = _time.GetTimestamp();
                if (_askedAt is not { } at || _time.GetElapsedTime(at, now) > AskAgain)
                {
                    _askedAt = now;
                    SayLocked("Say that again, please.");
                }
            }
        });
    }

    /// <returns>What was done, in words for the screen.</returns>
    private string DoLocked(VoiceCommand command, string source)
    {
        switch (command)
        {
            case VoiceCommand.Stop:
                _after.Add(() => _emergencyStop(source));
                return "the stop was sent";
            case VoiceCommand.Angle:
                SayLocked(AngleText(_telemetry()));
                return ReadAloud;
            case VoiceCommand.Wheels:
                SayLocked(WheelsText(_telemetry()));
                return ReadAloud;
            case VoiceCommand.Status:
                SayLocked(StatusText(_status(), _telemetry(), _view));
                return ReadAloud;
        }

        if (_checklist is not null)
        {
            return ChecklistLocked(command, source);
        }

        return _view.Step is { } step ? StepLocked(command, step) : "nothing to do";
    }

    private const string ReadAloud = "read aloud";

    // ---- steps --------------------------------------------------------------------------------------

    private string StepLocked(VoiceCommand command, TestStep step)
    {
        switch (command)
        {
            case VoiceCommand.Ready or VoiceCommand.Done:
                if (Missing(step.Check) is { } missing)
                {
                    MarkLocked("note", missing);
                    NoteLocked(missing);
                    SayLocked(missing);
                    return "not yet";
                }

                MoveLocked("done", 1);
                return _view.Step is null ? "that was the last step" : "next step";
            case VoiceCommand.Skip:
                MoveLocked("skip", 1);
                return "step left out";
            case VoiceCommand.Back when _view.Index == 0:
                ShowStepLocked();
                return "this is the first step";
            case VoiceCommand.Back:
                MoveLocked("back", -1);
                return "one step back";
            default:
                MarkLocked("repeat", step.Say);
                ShowStepLocked();
                return "said again";
        }
    }

    private void MoveLocked(string what, int by)
    {
        MarkLocked(what, _view.Step!.Say);
        var outcomes = _view.Outcomes.ToArray();
        outcomes[by > 0 ? _view.Index : _view.Index + by] = what switch { "done" => StepOutcome.Done, "skip" => StepOutcome.Skipped, _ => StepOutcome.Open };
        _view = _view with { Index = _view.Index + by, Outcomes = outcomes };
        if (_view.Step is null)
        {
            var script = _view.Script!;
            EndScriptLocked("finished");
            _view = _view with { Text = "Finished", More = script.Title, Finished = new TestResult(script, outcomes) };
            SayLocked("That was all. Thank you.");
            return;
        }

        ShowStepLocked();
    }

    private void ShowStepLocked(bool speak = true)
    {
        var step = _view.Step!;
        var text = step.Check == StepCheck.Running && _status() is { Countdown: true, IsRunning: false } ? PressForCountdown : step.Say;
        _view = _view with { Text = text, More = step.Show, Note = null };
        ListenAsNeeded();
        if (speak)
        {
            SayLocked(text);
        }
    }

    /// <summary>Instead of "let go at the tone": the countdown waits for this key.</summary>
    internal const string PressForCountdown = "At the computer: press Enter. Go to the robot, listen for Go.";

    private void EndScriptLocked(string why)
    {
        if (_view.Script is not null)
        {
            MarkLocked("end", why);
        }

        _view = new ConductorView { Countdown = _view.Countdown, Listening = _view.Listening };
        _checklist = null;
        ListenAsNeeded();
    }

    /// <summary>Steps that go on by themselves: the app sees that it happened.</summary>
    private void Watch()
    {
        lock (_gate)
        {
            if (!_sound.Asking && _view.Countdown is null && _benchDay == BenchDayNeedsEar(_status()) && (_checklist is not null || _view.Step is not { Auto: true }))
            {
                return;
            }
        }

        Run(() =>
        {
            WatchSoundLocked();
            ListenAsNeeded();
            if (_view.Countdown is not null)
            {
                WatchCountdownLocked();
            }

            if (_checklist is null && !_counting && !CueSoundsLocked() && _view.Step is { Auto: true } step && Missing(step.Check) is null)
            {
                MoveLocked("done", 1);
            }
        });
    }

    /// <summary>Why the step is not done yet, in words that can be spoken; null when it is.</summary>
    private string? Missing(StepCheck check)
    {
        var status = _status();
        var now = _telemetry();
        return check switch
        {
            StepCheck.None => null,
            StepCheck.Disconnected => status.IsConnected ? "It is still connected." : null,
            StepCheck.RunOver => status.IsRunning ? "It is still running." : null,
            StepCheck.Disarmed => status.IsArmed ? "It is still armed. Disarm first." : null,
            _ when !status.IsConnected => "The robot is not connected.",
            _ when !now.IsLive => "No live readings from the robot.",
            StepCheck.Lying => now.Posture == Posture.Side ? null : "It does not look as if it is lying down.",
            StepCheck.Upright => now.Posture == Posture.Upright ? null : $"Not near upright yet. {AngleText(now)}",
            StepCheck.SettingsRead => status.Gains is GainsState.Done or GainsState.Custom or GainsState.None ? null : "The app is still reading its settings. Leave it lying.",
            StepCheck.RecordPoint => _recordPoint() is { } why ? why : null,
            StepCheck.Supervised => status is { SupervisedOn: true } ? null : "Supervised verification is off.",
            StepCheck.Armed => status.IsArmed ? null : "It is not armed. That needs the key at the computer.",
            StepCheck.Running => status.IsRunning ? null : "It does not run.",
            _ => null,
        };
    }

    // ---- checklist ----------------------------------------------------------------------------------

    private string ChecklistLocked(VoiceCommand command, string source)
    {
        var list = _checklist!;
        switch (command)
        {
            case VoiceCommand.Ready or VoiceCommand.Done when list.At < list.Items.Count:
                var item = list.Items[list.At];
                _journal.Add(EventCategory.Safety, EventSeverity.Info, "Checklist point confirmed at the robot",
                    string.Create(CultureInfo.InvariantCulture, $"{list.At + 1} of {list.Items.Count}: {item} ({source})"));
                MarkLocked("confirm", item);
                var at = list.At;
                _after.Add(() => list.Tick(at, true));
                _checklist = list with { At = at + 1 };
                ReadItemLocked();
                return $"point {at + 1} confirmed";
            case VoiceCommand.Back when list.At > 0:
                var previous = list.At - 1;
                _after.Add(() => list.Tick(previous, false));
                _checklist = list with { At = previous };
                ReadItemLocked();
                return $"point {previous + 1} taken back";
            case VoiceCommand.Skip:
                NoteLocked("A point of the checklist cannot be skipped.");
                SayLocked("This list has no skipping.");
                return "not possible here";
            default:
                ReadItemLocked();
                return "said again";
        }
    }

    private void ReadItemLocked(bool first = false)
    {
        var list = _checklist!;
        ListenAsNeeded();
        if (list.At < list.Items.Count)
        {
            var item = list.Items[list.At];
            _view = _view with
            {
                Confirming = true, Text = item, Note = null,
                More = string.Create(CultureInfo.CurrentCulture, $"Point {list.At + 1} of {list.Items.Count}. Say ready to confirm it."),
            };
            SayLocked(first ? $"Say ready after each point. {item}" : item);
            return;
        }

        var blocked = list.Blocked();
        _view = _view with
        {
            Confirming = true, Note = null,
            Text = blocked is null ? "All confirmed. Press Enter to arm." : "All confirmed, but not ready yet.",
            More = blocked ?? "Arming needs the key. Nothing you say can arm the robot.",
        };
        SayLocked(blocked is null ? "All confirmed. Press Enter to arm." : $"All confirmed, but: {blocked}");
    }

    // ---- spoken values -------------------------------------------------------------------------------

    internal static string AngleText(TelemetrySnapshot now)
    {
        if (!now.IsLive || now.Roll is not { } roll)
        {
            return "No live readings.";
        }

        return now.Pitch is { } pitch
            ? $"Sideways {Spoken(roll)}, front to back {Spoken(pitch)}."
            : $"Roll {Spoken(roll)}.";
    }

    internal static string WheelsText(TelemetrySnapshot now) =>
        !now.IsLive || now.Wheel is not { } a ? "No live readings."
        : now.WheelB is { } b ? $"Wheel A {Whole(a)}, wheel B {Whole(b)}, drive {Whole(now.Gyro ?? 0)}."
        : $"Reaction wheel {Whole(a)}.";

    internal static string StatusText(SafetyStatus status, TelemetrySnapshot now, ConductorView view)
    {
        var parts = new List<string>
        {
            !status.IsConnected ? "Not connected" : !now.IsLive ? "Connected, but no live readings" : "Connected",
            status.IsRunning ? "running" : status.IsArmed ? "armed" : "disarmed",
        };
        if (now.IsLive && now.Battery is { } volts)
        {
            parts.Add(string.Create(CultureInfo.InvariantCulture, $"battery {volts:0.0} volts"));
        }

        if (status.RunRemaining is { } left)
        {
            parts.Add(string.Create(CultureInfo.InvariantCulture, $"{left.TotalSeconds:0} seconds left"));
        }

        return string.Join(", ", parts) + "." + (view.Progress.Length > 0 ? $" {view.Progress}." : string.Empty);
    }

    private static string Spoken(double value) =>
        (value < -0.05 ? "minus " : string.Empty) + Math.Abs(value).ToString("0.0", CultureInfo.InvariantCulture);

    private static string Whole(int value) => (value < 0 ? "minus " : string.Empty) + Math.Abs((long)value).ToString(CultureInfo.InvariantCulture);

    // ---- plumbing -------------------------------------------------------------------------------------

    /// <summary>The app never says the word itself, or its own microphone could hear it.</summary>
    internal static string Speakable(string text) => StopWord().Replace(text, m => m.Value.ToLowerInvariant() switch
    {
        "stop" => "halt",
        "stopped" => "halted",
        "stopping" => "halting",
        _ => "halts",
    });

    [GeneratedRegex(@"\bstop(s|ped|ping)?\b", RegexOptions.IgnoreCase)]
    private static partial Regex StopWord();

    private void SayLocked(string text, bool cue = false)
    {
        if (_counting && !cue)
        {
            return; // nothing talks into the count
        }

        var spoken = Speakable(text);
        VoiceLocked("said", spoken, null, taken: false);
        _after.Add(() => _voice.Say(spoken));
    }

    private void NoteLocked(string note) => _view = _view with { Note = note };

    private void VoiceLocked(string direction, string text, double? confidence, bool taken, string? effect = null)
    {
        var used = new VoiceEvent(direction, text, confidence, taken) { Effect = effect };
        _after.Add(() => VoiceUsed?.Invoke(this, used));
    }

    private void MarkLocked(string what, string text)
    {
        var mark = new TestMark(_view.Script?.Id ?? "checklist", _checklist is null ? _view.Step?.Id ?? string.Empty : "arm", what, text);
        _after.Add(() => Marked?.Invoke(this, mark));
    }

    private void ListenAsNeeded()
    {
        _benchDay = BenchDayNeedsEar(_status());
        var on = _view.Active || _checklist is not null || _view.Countdown is not null || _sound.Asking || _benchDay;
        if (on != _listening)
        {
            _listening = on;
            _view = _view with { Listening = on };
            _after.Add(() => _voice.Listen(on));
        }
    }

    /// <summary>Changes the state under the lock, then speaks, reports and ticks outside it.</summary>
    private void Run(Action change)
    {
        List<Action> after;
        bool changed;
        lock (_gate)
        {
            var before = _view;
            change();
            after = [.. _after];
            _after.Clear();
            changed = before != _view || _soundChanged;
            _soundChanged = false;
        }

        foreach (var action in after)
        {
            action();
        }

        if (changed)
        {
            Changed?.Invoke(this, EventArgs.Empty);
        }
    }
}
