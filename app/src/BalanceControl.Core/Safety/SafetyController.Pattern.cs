using System.Globalization;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// Plays a <see cref="TestPattern"/> in a run, step by step, with no key held (owner's approval, 2026-12-21). It only stands in for the
/// operator's direction keys and turn buttons. Everything else holds as in any run: the operator arms and starts it, the Drive page must keep
/// reporting its input (300 ms), and every stop of the operator, the app and the firmware ends it at once, because without a run nothing here is asked.
/// A direction key takes over: the pattern ends and the robot balances on under the operator's hands.
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>A turn has to be sent and over in this time; the firmware gives a quarter turn 46 s itself (CT-12).</summary>
    internal static readonly TimeSpan PatternTurnMost = TimeSpan.FromSeconds(75);

    private TestPattern? _pattern; // switched on; off again with the link
    private int _patternRunsMade;
    private int? _patternStep; // the step being played in this run
    private long _patternStepAt;
    private long _patternEnteredAt;
    private bool _patternDriveBegun;

    /// <summary>
    /// How long a drive of a flight pattern waits for calm reaction wheels (F7): each driving law is then judged from the same start, and a
    /// drive does not begin with the wheels that hold its heading already used up. After this it begins all the same.
    /// </summary>
    internal static readonly TimeSpan PatternDriveWaits = TimeSpan.FromSeconds(10);
    private bool _patternTurnAsked;
    private int _patternTurnTries;

    /// <summary>A turn of a flight pattern of 2.7.0 on that the robot did not begin is asked for this often: its frame may have been lost on the way.</summary>
    internal const int PatternTurnTriesMost = 3;

    private string? _patternNote;

    /// <summary>
    /// Flight 10 (the owner's order F25): "After a fall or a stop the run goes on at the NEXT block: the owner only stands the robot up." The pattern in blocks that
    /// was left, and the step its next block begins with; null once it was played to its end. Gone with the app.
    /// </summary>
    private (TestPattern Pattern, int Step)? _resume;

    /// <summary>
    /// Flight 10 (the owner, 2026-12-30): "A block that falls twice is left out of that run." How often a block of each name broke off in the run that is being flown; it begins
    /// anew with every run that starts from its first step.
    /// </summary>
    private readonly Dictionary<string, int> _blockBroke = [];

    /// <summary>So often, and the block is left out for the rest of the run.</summary>
    internal const int BlockBreaksMost = 2;

    /// <summary>
    /// Flight 12 (the owner's order F28): the rung of a ladder that is being flown; the highest rung of each ladder that was flown whole (kept until the app is closed: run C
    /// leans by it); the ladders whose end was said; and the blocks that broke off in this run (<see cref="TestPattern.FallsMost"/>).
    /// </summary>
    private (string Ladder, int Rung)? _rung;
    private readonly Dictionary<string, int> _ladderHeld = [];
    private readonly Dictionary<string, List<int>> _ladderRungs = []; // every rung that was flown whole
    private readonly Dictionary<string, int> _ladderBroke = [];       // the lowest rung that broke off
    private readonly HashSet<string> _ladderSaid = [];
    private string? _ladderNews; // what the ladder that was just left held: said with the next block's name, or with the run's end
    private int _runBroke;

    /// <summary>What a ladder of a limit run held: the degrees of its highest rung that was flown whole; null if none was.</summary>
    public int? LadderHeld(string ladder)
    {
        lock (_gate)
        {
            return _ladderHeld.TryGetValue(ladder, out var held) ? held : null;
        }
    }

    /// <summary>
    /// What a ladder held for sure: its highest rung flown whole below the first that broke off; 0 if none. The gate after part 4 (F28): the highest rung flown whole
    /// counted even after a lower one had broken, and a free ride that leant by it ended at the wheel-speed stop in half the simulated runs.
    /// </summary>
    public int LadderSure(string ladder)
    {
        lock (_gate)
        {
            return LadderSureLocked(ladder);
        }
    }

    private int LadderSureLocked(string ladder) =>
        _ladderRungs.TryGetValue(ladder, out var rungs) ? rungs.Where(r => !_ladderBroke.TryGetValue(ladder, out var broke) || r < broke).DefaultIfEmpty(0).Max() : 0;

    private void RungBrokeLocked((string Ladder, int Rung) rung) =>
        _ladderBroke[rung.Ladder] = Math.Min(rung.Rung, _ladderBroke.GetValueOrDefault(rung.Ladder, int.MaxValue));

    private void RungHeldLocked((string Ladder, int Rung) rung)
    {
        if (_rungUnsure)
        {
            _rungUnsure = false;
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Limit run: a rung does not count", string.Create(CultureInfo.InvariantCulture, $"{rung.Ladder}: {rung.Rung} degrees were flown whole, but the robot did not confirm the limit"));
            return;
        }

        _ladderHeld[rung.Ladder] = Math.Max(rung.Rung, _ladderHeld.GetValueOrDefault(rung.Ladder));
        if (!_ladderRungs.TryGetValue(rung.Ladder, out var whole))
        {
            _ladderRungs[rung.Ladder] = whole = [];
        }

        whole.Add(rung.Rung);
        _journal.Add(EventCategory.State, EventSeverity.Info, "Limit run: a rung held", string.Create(CultureInfo.InvariantCulture, $"{rung.Ladder}: {rung.Rung} degrees"));
    }

    private void LadderOverLocked(string ladder)
    {
        if (!_ladderSaid.Add(ladder))
        {
            return;
        }

        var held = _ladderHeld.TryGetValue(ladder, out var degrees) ? string.Create(CultureInfo.InvariantCulture, $"held {degrees} degrees") : "held no rung";
        _journal.Add(EventCategory.State, EventSeverity.Info, "Limit run: a ladder is over", $"{ladder}: {held}");
        _ladderNews = $"{_ladderNews}{char.ToUpperInvariant(ladder[0])}{ladder[1..]} {held}. ";
    }
    private int? _patternResumedAt; // the step this run began with, if it went on in the middle
    private int? _blockSaidAt; // the block's step whose name was said last in this run: the first step is entered again when the robot takes the start

    /// <summary>A run that goes on at a block stands this long first: the robot has just been let go (no push in the first 5 s, the ledger).</summary>
    internal static readonly TimeSpan ResumeStand = TimeSpan.FromSeconds(5);
    private readonly List<(string Sentence, DateOnly Day)> _patternApprovals = []; // typed by the owner; never saved: gone with the app, and with the day

    /// <summary>Whether a pattern may be switched on now: null, or why not.</summary>
    public string? WhyNoPattern()
    {
        lock (_gate)
        {
            return PatternGateLocked();
        }
    }

    /// <summary>
    /// The owner's approval of a pattern that is not approved for good (<see cref="TestPattern.Approval"/>), as typed: the pattern's
    /// sentence with today's date, letter by letter (upper or lower case, one full stop at the end allowed). It adds no command and opens
    /// no gate but the pattern's own switch, holds for this pattern only, and ends with the app or the day.
    /// </summary>
    public ArmResult ApprovePattern(TestPattern pattern, string? typed)
    {
        ArgumentNullException.ThrowIfNull(pattern);
        var result = new ArmResult(true, "This pattern needs no approval.");
        lock (_gate)
        {
            var today = DateOnly.FromDateTime(_time.GetLocalNow().DateTime);
            if (pattern.ApprovalFor(today) is not { } sentence)
            {
                return result;
            }

            var said = string.Join(' ', (typed ?? string.Empty).Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
            said = said.EndsWith('.') ? said[..^1] : said;
            if (!string.Equals(said, sentence, StringComparison.OrdinalIgnoreCase))
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Info, $"Approval of the pattern not taken: {pattern.Name}", "What was typed is not its sentence with today's date.");
                return new ArmResult(false, $"Not taken. Type exactly: {sentence}");
            }

            _patternApprovals.RemoveAll(a => a.Sentence == pattern.Approval);
            _patternApprovals.Add((pattern.Approval!, today)); // one sentence may cover several patterns: those of a flight day
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, $"Owner's typed approval: {pattern.Name}", $"\"{said}\". It holds until the day is over.");
            return new ArmResult(true, "Approved for today.");
        }
    }

    /// <summary>Every typed approval is gone: the app changes between the simulated robots and the real ones, and one never approves the other.</summary>
    public void ForgetPatternApprovals()
    {
        lock (_gate)
        {
            _patternApprovals.Clear();
        }
    }

    /// <summary>Whether this pattern may be switched on today as far as its approval goes.</summary>
    public bool IsPatternApproved(TestPattern pattern)
    {
        ArgumentNullException.ThrowIfNull(pattern);
        lock (_gate)
        {
            return ApprovedLocked(pattern);
        }
    }

    private bool ApprovedLocked(TestPattern pattern) =>
        pattern.Approval is null || _patternApprovals.Contains((pattern.Approval, DateOnly.FromDateTime(_time.GetLocalNow().DateTime)));

    /// <summary>
    /// The next runs play the pattern by themselves, as often as it says. Sets the run length it was approved for. Null switches it off, which
    /// is always allowed: in a run the robot then balances on.
    /// </summary>
    public ArmResult SetPattern(TestPattern? pattern)
    {
        var result = new ArmResult(true, pattern is null ? "The test pattern is off." : "The next run plays the test pattern.");
        Run(_ =>
        {
            if (pattern is null)
            {
                EndFlightLocked("the pattern was switched off");
                PatternOffLocked("switched off");
                return;
            }

            if (PatternGateLocked() is { } gate)
            {
                result = new ArmResult(false, gate);
                return;
            }

            EndFlightLocked("another pattern was chosen");
            if (SwitchPatternLocked(pattern) is { } why)
            {
                result = new ArmResult(false, why);
            }
        });
        return result;
    }

    /// <summary>Switches a pattern on for the next run; null, or why not.</summary>
    private string? SwitchPatternLocked(TestPattern pattern)
    {
        if (PatternGateLocked() is { } why)
        {
            return why;
        }

        if (!ApprovedLocked(pattern))
        {
            return $"It needs the owner's approval, typed today: {pattern.ApprovalFor(DateOnly.FromDateTime(_time.GetLocalNow().DateTime))}";
        }

        if (pattern.NeedsLaws && !LawsLocked)
        {
            return "Only open firmware 2.3.0 or later has these moves.";
        }

        if (pattern.NeedsHome && !HomesLocked)
        {
            return "Its last step is \"come home\": only open firmware 2.5.0 or later holds its home.";
        }

        if (pattern.NeedsDistance && !DrivesByDistanceLocked)
        {
            return "It drives by distance, or makes half and full turns: only for open firmware 2.7.0 or later.";
        }

        if (pattern.HasLab && !LabLocked)
        {
            return "It has the lab, an arc or the hold's set: only for open firmware 3.1.0 or later.";
        }

        if (pattern.FirstVersion > (_firmware?.Version ?? 0))
        {
            return string.Create(CultureInfo.InvariantCulture, $"It is made for open firmware {pattern.FirstVersion / 100}.{pattern.FirstVersion / 10 % 10}.{pattern.FirstVersion % 10} or later.");
        }

        if (pattern.Aligns && !TakesScaleLocked)
        {
            return "After its spins the gyro's scale is told: only open firmware 2.9.3 or later takes it.";
        }

        if (pattern.DropsLink && !HoldsLocked)
        {
            return "The app drops its own link in it: only open firmware 2.9.1 or later holds its place without one.";
        }

        if (_link?.Profile.Balance?.RunLimits.Contains(pattern.RunLimit) != true && !(pattern.HasBlocks && pattern.RunLimit == TestPattern.LongRunLimit && _link?.Profile.Balance is not null)
            && !(pattern is { HasBlocks: true, UsesZone: true, FirstVersion: >= Devices.Unicycle.UnicycleFirmware.FirstWithMap } && pattern.RunLimit == TestPattern.DayRunLimit && _link?.Profile.Balance is not null))
        {
            return "This robot has no run length for it.";
        }

        if (_pattern is not null && _pattern != pattern)
        {
            PatternOffLocked("another pattern comes on");
        }

        _pattern = pattern;
        _patternRunsMade = 0;
        _patternNote = null;
        _runLimit = pattern.RunLimit;
        ZoneForLocked(pattern); // 3.9.1: what its blocks need of the landing (SafetyController.Zone.cs)
        if (_flightFast is { } flight)
        {
            _fastCarried = flight; // a flight's own rate, tried before its first run: SafetyController.Line.cs
        }
        else if (pattern.NeedsLaws && _fastCarried != 50)
        {
            // F7 asked for 50 a second for every flight pattern. Flight 1 (2026-12-24): at 50 the robot's link is 95 % full, and a write lost its
            // answer within a minute or so (three runs and one test lying still); at 25 that is rarer, not gone (once in the drives, once lying armed).
            // What mends it is writing without response (BleLayout). A pattern asks for 50 only where the owner's own switch does; the black
            // box has the moments that matter at 200 a second anyway.
            if (_fastMost == 50)
            {
                _fastCarried = 50;
                _journal.Add(EventCategory.Safety, EventSeverity.Info, "Fast data: 50 a second are asked for", "for the patterns of a flight day, in this connection");
            }
            else
            {
                _journal.Add(EventCategory.Safety, EventSeverity.Info, "Fast data stays at 25 a second", "at 50 the robot's link is 95 % full and loses answers (flight 1)");
            }
        }

        _journal.Add(EventCategory.Safety, EventSeverity.Warning, $"Test pattern ON: {pattern.Name}",
            string.Create(CultureInfo.InvariantCulture, $"{pattern.Runs} runs of {pattern.Steps.Count} steps, run limit {pattern.RunLimit.TotalSeconds:0} s: {string.Join(", ", pattern.Steps.Select(s => s.Text))}"));
        return null;
    }

    private string? PatternGateLocked() =>
        _armed || _running ? "Disarm first."
        : _link is not { IsConnected: true } ? "Connect first."
        : !_openFirmware ? OpenSupportOff
        : _firmware is not { IsOpen: true, OpenCommands: true } ? "Only open firmware 2.x can turn by an angle."
        : !_supervised ? "Turn on supervised verification first."
        : null;

    private void PatternOffLocked(string why)
    {
        if (_pattern is not { } pattern)
        {
            return;
        }

        if (_patternStep is not null)
        {
            LeavePatternLocked($"The pattern ended: {why}.");
        }

        _pattern = null;
        _journal.Add(EventCategory.Safety, EventSeverity.Info, $"Test pattern off: {pattern.Name}", why);
    }

    /// <summary>With the start frame of a run. Not for a start with the robot's own button: that one was not asked for here.</summary>
    private void BeginPatternLocked(long now)
    {
        if (_pattern is { } pattern && !ApprovedLocked(pattern))
        {
            PatternOffLocked("its approval was for another day"); // the run goes on as any run: the robot balances under the operator's hands
            return;
        }

        if (_pattern is not null)
        {
            _patternNote = null;
            (_limitTold, _limitEndedAt, _rungUnsure) = (false, null, false); // a run begins with no limit told (the firmware ends a limit run with the motors off)
            _patternFlagsWanted = _pattern.NeedsLaws; // page 5 tells when a drive ended by itself
            _patternResumedAt = _resume is { } resume && ReferenceEquals(resume.Pattern, _pattern) ? resume.Step : null;
            _blockSaidAt = null;
            if (_patternResumedAt is null)
            {
                _blockBroke.Clear();
                _ladderSaid.Clear();
                (_runBroke, _rung, _ladderNews) = (0, null, null);
            }

            EnterStepLocked(_patternResumedAt ?? 0, now);
        }
    }

    /// <summary>This step, or where the next block begins that did not break off twice in this run; null if none is left.</summary>
    private int? NotLeftOutLocked(TestPattern pattern, int step)
    {
        int? at = step;
        while (at is { } s && pattern.Steps[s].Block is { } block
            && (_blockBroke.GetValueOrDefault(pattern.Steps[s].Ladder ?? block) >= BlockBreaksMost ? "it broke off twice in this run" : ZoneLeavesOutLocked(pattern, s)) is { } why)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Info, "Test pattern: a block is left out", $"{block} (step {s + 1}): {why}");
            at = pattern.NextBlock(s);
        }

        return at;
    }

    private void EnterStepLocked(int step, long now)
    {
        _patternStep = step;
        _patternStepAt = now;
        _patternEnteredAt = now;
        _patternDriveBegun = false;
        _patternTurnAsked = false;
        _patternTurnTries = 0;
        (_linkDropped, _dropFrom) = (false, null);
        _roam = null;
        _distance = null;
        _order = null;
        (_rest, _restOver) = (null, false);
        EnterAlignLocked(step, now);
        EnterZoneLocked(step, now);
        _patternNotes = _telemetry.Snapshot().NoteCount;
        _law = _pattern!.Steps[step] is { Action: PatternAction.Law, Amount: var laws } ? (laws, 0, now, 0) : null;
        if (_pattern.Steps[step].Action == PatternAction.Home)
        {
            BeginHomeLocked(now);
        }
        else if (_pattern.Steps[step] is { Action: PatternAction.Distance } drive)
        {
            BeginDistanceLocked(drive.QuartersIn(_zone), now); // (F32: a ring's step to the side goes by the zone's middle line)
        }
        else if (_pattern.Steps[step].Action is PatternAction.Lab or PatternAction.Kept or PatternAction.Radius or PatternAction.Roll or PatternAction.Arc or PatternAction.Rolled
            or PatternAction.Hold or PatternAction.Push or PatternAction.Limit or PatternAction.Pwm or PatternAction.Dial)
        {
            BeginOrderLocked(_pattern.Steps[step], now); // 3.1.0: SafetyController.Lab.cs
        }

        _journal.Add(EventCategory.State, EventSeverity.Info, $"Test pattern: step {step + 1} of {_pattern!.Steps.Count}", _pattern.Steps[step].Text);
        if (_pattern.Steps[step].Block is not null && _blockSaidAt != step)
        {
            // Flight 12: the rung before this block was flown whole unless the run goes on here after a break; a ladder that is left is said with what it held.
            var before = _rung;
            if (before is { } whole && _patternResumedAt != step)
            {
                RungHeldLocked(whole);
            }

            _rung = _pattern.Steps[step] is { Ladder: { } ladder, Rung: var degrees } ? (ladder, degrees) : null;
            _rungUnsure = false;
            if (before is { } left && left.Ladder != _rung?.Ladder)
            {
                LadderOverLocked(left.Ladder);
            }
        }

        if (_pattern.Steps[step].Block is { } block && _blockSaidAt != step)
        {
            _blockSaidAt = step;
            SayLocked($"{_ladderNews}{(_patternResumedAt == step ? "It goes on with: " : string.Empty)}{block}.{ZoneWordsLocked(step)}"); // each block is announced (the owner's order F25)
            _ladderNews = null;
        }
    }

    /// <summary>No more steps in this run; a turn of the pattern that is under way ends where the body is.</summary>
    private void LeavePatternLocked(string note)
    {
        if (_running && _patternTurnAsked && _turn is { } turn)
        {
            if (turn.Stage is TurnStage.Asked or TurnStage.Flags)
            {
                FinishTurnLocked("The turn was not sent.", TurnEnd.Ended);
            }
            else if (turn.Stage != TurnStage.Ending)
            {
                _turn = turn with { Stage = TurnStage.Ending, At = _time.GetTimestamp() };
            }
        }

        if (_pattern is { HasBlocks: true } blocks && _patternStep is { } left && !(_patternResumedAt == left && _letGoOwed)) // (a start that was not taken leaves it where it was)
        {
            // (flight 14, the owner's order F32: "After a fall it goes on where it was": the block that broke is begun again; twice broken it is left out)
            _resume = blocks.UsesZone && blocks.BlockStart(left) is { } again ? (blocks, again)
                : blocks.NextBlock(left) is { } next ? (blocks, next) : null; // played to its end: nothing to go on with
        }

        _patternStep = null;
        _patternTurnAsked = false;
        (_law, _roam, _patternFlagsWanted, _home, _distance, _order) = (null, null, false, null, null, null);
        (_alignFrom, _alignNudge, _alignSaid, _alignOver, _alignKeyAt) = (null, 0, false, false, null);
        (_rest, _restOver, _homeAgain) = (null, false, false);
        LeaveZoneLocked();
        _patternNote = note;
        _journal.Add(EventCategory.State, EventSeverity.Info, "Test pattern", note);
    }

    /// <summary>
    /// Asked once per look in a run that nothing has ended. Returns what the pattern asks for in place of the released keys; it may end the
    /// run, and then the caller sends the stop.
    /// </summary>
    private DriveIntent StepPatternLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_pattern is not { } pattern || _patternStep is not { } at)
        {
            return DriveIntent.None;
        }

        var step = pattern.Steps[at];
        if (step.Action is not (PatternAction.Align or PatternAction.AskHome))
        {
            ForgetAlignKeysLocked(now);
        }

        WatchZoneLocked(snapshot);
        if (step.Action == PatternAction.Align)
        {
            AlignLocked(step, now, snapshot); // the arrow keys are this step's own
        }
        else if (step.Action == PatternAction.AskHome)
        {
            AskLocked(step, now, snapshot); // ... and this one's (3.9.1: "Am I home and straight?")
        }
        else if (!_intent.IsNeutral)
        {
            LeavePatternLocked("A direction was pressed: you drive now. Space stops.");
            return DriveIntent.None;
        }

        if (_inputLocked)
        {
            return DriveIntent.None; // nothing moves until the keys were seen released; the step waits with it
        }

        if (DropsLinkNowLocked(pattern, step, now, snapshot))
        {
            return DriveIntent.None;
        }

        if (step.Action == PatternAction.Drive && _lastSent is not { IsNeutral: false, NeedsOpenFirmware: false })
        {
            _patternStepAt = now; // its time counts from its first frame, which may have to wait for its place on the line
        }

        if (_patternResumedAt == at && _letGoOwed)
        {
            _patternStepAt = now; // a run that goes on at a block: its stand begins once the robot has taken the start, not while his hands still hold it
        }

        if (step.Action == PatternAction.Walk)
        {
            WalkLocked(step, now, snapshot); // the safe zone run: it may go to another step ("twice too close": home)
            if (_patternStep != at)
            {
                return DriveIntent.None;
            }
        }

        var waited = _time.GetElapsedTime(_patternStepAt, now);
        var over = _restOver || step.Action switch
        {
            PatternAction.Turn => false,
            PatternAction.Law => _law is null, // sent and confirmed, or given up: SafetyController.Laws.cs
            PatternAction.Home => _home is null, // the robot said "home", or it was given up: SafetyController.Home.cs
            PatternAction.Distance => _distance is null, // its flag went out, or it was given up: SafetyController.Distance.cs
            PatternAction.Lab or PatternAction.Kept or PatternAction.Radius or PatternAction.Roll or PatternAction.Arc or PatternAction.Rolled
                or PatternAction.Hold or PatternAction.Push or PatternAction.Limit or PatternAction.Pwm or PatternAction.Dial => _order is null, // SafetyController.Lab.cs
            PatternAction.Roam => waited >= step.For && _roam is not { Stage: RoamStage.Leg or RoamStage.Turn },
            PatternAction.Drive => waited >= step.For || (waited > TimeSpan.Zero && DriveEndedLocked(snapshot)), // 2.3.0 ends a drive at a wall by itself
            PatternAction.Align => _alignOver || (waited >= step.For && _turn is null && _intent.IsNeutral),
            PatternAction.Walk => _walkOver,
            PatternAction.AskHome => _askOver || (_ask is { Stage: 0 } && !_askSaid && waited >= AskWaitsLocked(step) && _turn is null && _distance is null && _intent.IsNeutral),
            _ => waited >= (_patternResumedAt == at && step.For < ResumeStand ? ResumeStand : step.For),
        };
        if (!over && step.Action == PatternAction.Turn && _patternTurnAsked && _turn is null)
        {
            // A step counts only for a turn the robot made (bench day 7: a turn that the app's own gate held back was passed over, and
            // the pattern still counted as whole).
            switch (_turnEnd)
            {
                case TurnEnd.Made:
                    over = true;
                    break;

                case TurnEnd.NotSent:
                    // Nothing went to the robot: asked again once the gate is open, within the step's time.
                    _patternTurnAsked = false;
                    _journal.Add(EventCategory.State, EventSeverity.Info, "Test pattern: the turn waits", _turnNote);
                    break;

                case TurnEnd.NotTaken when pattern.NeedsDistance && ++_patternTurnTries < PatternTurnTriesMost:
                    _patternTurnAsked = false; // its frame was lost, or it did not stand yet
                    _journal.Add(EventCategory.State, EventSeverity.Warning, "Test pattern: the turn is asked for again", _turnNote);
                    break;

                default:
                    LeavePatternLocked($"Step {at + 1} ({step.Text}) was not made: {_turnNote} The run does not count.");
                    FinishRunLocked("test pattern stuck", AlertLevel.Warning, "A turn of the test pattern was not made.");
                    return DriveIntent.None;
            }
        }

        if (over && step.Action == PatternAction.Align && !_alignOver)
        {
            _journal.Add(EventCategory.State, EventSeverity.Info, "After the spins: no key", "It goes on; the gyro's scale stays as it is.");
            SayLocked("No key. It goes on.");
        }

        if (over && step.Action == PatternAction.AskHome && AskSilentLocked(now))
        {
            LeavePatternLocked($"Step {at + 1} ({step.Text}): a knock stands, and the owner did not say that it is home. The run ends here.");
            FinishRunLocked("a knock felt", AlertLevel.Warning, "The robot felt a knock and got no word at home.");
            return DriveIntent.None;
        }

        if (over && WalkAgainLocked(pattern, at) is { } walkAgain)
        {
            EnterStepLocked(walkAgain, now);
            return DriveIntent.None;
        }

        if (over)
        {
            if (at + 1 >= pattern.Steps.Count || pattern.Steps[at + 1].Block is not null)
            {
                BlockFlownLocked(pattern, at); // flight 14: does this flight of the block count for its question?
            }

            if (at + 1 < pattern.Steps.Count && !BatteryEndsLocked(pattern, at + 1, snapshot) && NotLeftOutLocked(pattern, at + 1) is { } next)
            {
                EnterStepLocked(next, now);
                return DriveIntent.None;
            }

            if (_rung is { } last)
            {
                RungHeldLocked(last); // the last rung of the last ladder
                LadderOverLocked(last.Ladder);
                _rung = null;
            }

            _patternRunsMade++;
            LeavePatternLocked(string.Create(CultureInfo.CurrentCulture, $"The whole pattern was played: run {_patternRunsMade} of {pattern.Runs}."));
            _resume = null; // also when its last blocks were left out: the next run begins with its first step
            FinishRunLocked("test pattern done", AlertLevel.Info, null);
            if (_patternRunsMade >= pattern.Runs)
            {
                PatternOffLocked("all its runs are made");
            }

            return DriveIntent.None;
        }

        switch (step.Action)
        {
            case PatternAction.Drive when pattern.NeedsLaws && !_patternDriveBegun && snapshot.WheelPeak is { } peak && peak >= CalibrationCalmWheel
                && _time.GetElapsedTime(_patternEnteredAt, now) < PatternDriveWaits:
                return DriveIntent.None; // the reaction wheels come down first; nothing is sent, the step's time has not begun

            case PatternAction.Drive:
                _patternDriveBegun = true;
                return new DriveIntent(step.Amount, step.Side);

            case PatternAction.Roam:
                return RoamLocked(now, snapshot);

            case PatternAction.Turn when waited > PatternTurnMost:
                LeavePatternLocked($"Step {at + 1} ({step.Text}) did not come to an end.");
                FinishRunLocked("test pattern stuck", AlertLevel.Warning, "A turn of the test pattern did not come to an end.");
                break;

            case PatternAction.Turn when !_patternTurnAsked && (!pattern.NeedsDistance || waited >= BetweenMoves) && TurnGateLocked(step.Amount, now, snapshot) is null:
                _patternTurnAsked = true;
                _turn = (step.Amount, TurnStage.Asked, now, snapshot.FastCount);
                _turnFrom = snapshot.Heading;
                _turnNote = null;
                _journal.Add(EventCategory.State, EventSeverity.Warning, "Turn by angle asked for",
                    string.Create(CultureInfo.InvariantCulture, $"{step.Amount / 10.0:0.0}° (test pattern)"));
                break;
        }

        return DriveIntent.None;
    }

    /// <summary>Called by every end of a run.</summary>
    private void EndPatternLocked()
    {
        if (_pattern is { } pattern && _patternStep is { } at)
        {
            LeavePatternLocked($"The run ended in step {at + 1} of {pattern.Steps.Count} ({pattern.Steps[at].Text}). It does not count.");
        }
    }

    private void ResetPatternLocked()
    {
        PatternOffLocked("the connection ended");
        _patternStep = null;
        _patternNote = null;
    }

    private string? PatternTextLocked() =>
        _pattern is not { } pattern ? _patternNote
        : _patternStep is { } at ? string.Create(CultureInfo.CurrentCulture, $"Run {_patternRunsMade + 1} of {pattern.Runs}, step {at + 1} of {pattern.Steps.Count}: {pattern.Steps[at].Text}. Space stops.")
        : _patternNote is { } note ? $"{note} {NextPatternRunLocked(pattern)}"
        : NextPatternRunLocked(pattern);

    private string NextPatternRunLocked(TestPattern pattern) => _running || _flight is not null ? string.Empty // in a flight its own text counts the runs
        : string.Create(CultureInfo.CurrentCulture, $"The next start plays run {_patternRunsMade + 1} of {pattern.Runs}.");
}
