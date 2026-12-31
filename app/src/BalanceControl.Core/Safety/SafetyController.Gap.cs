using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// A lost link in a run of an open firmware from 2.9.1 on (the owner's approval of 2026-12-26: "a lost link no longer drops the robot";
/// firmware-spec SF-6, docs/firmware/APP-CHANGES.md row 18). After 1.0 s without a frame the robot ends its order, holds its place and balances
/// on; after 63 s its motors go off. So the app no longer ends the run either:
/// <list type="bullet">
/// <item><b>It says so once</b>, keeps the run, the pattern and its step, and tries to connect again without a pause.</item>
/// <item><b>A stop pressed in the gap is kept</b>, said aloud, and is the first frame of the new connection, before anything is read. The run
/// and the flight end as after any stop. While there is no link the power switch is the stop.</item>
/// <item><b>Back</b>, it makes sure that the run it left is still on: the robot's flag "the link was lost" is up until 5 s after the first frame
/// and is gone with the run, and no firmware before 2.9.1 has it. (The version's own page can only be read from a robot that lies.) Then it
/// goes on from the step it was in; what is left of a turn or a drive is worked out from the robot's own heading and place.</item>
/// <item><b>At 60 s</b> it says that the motors go off in three seconds; after 63 s the run is over as after any lost link.</item>
/// </list>
/// No new frame. With any other firmware a lost link is what it always was, and so is a link lost with nothing running.
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>So long without a link the voice says what comes next: the robot's board has no buzzer.</summary>
    internal static readonly TimeSpan GapWarning = TimeSpan.FromSeconds(60);

    /// <summary>The new link must show the robot's data within this time, and its flags; a link that does not is made again.</summary>
    internal static readonly TimeSpan GapAnswer = TimeSpan.FromSeconds(3);

    /// <summary>A gap shorter than this may have passed without the robot noticing: its flag then says nothing.</summary>
    internal static readonly TimeSpan GapUnnoticed = TimeSpan.FromSeconds(1.5);

    /// <summary>How long what is left of a turn or a drive may take to be known: the fast data has to run again first.</summary>
    internal static readonly TimeSpan RestKnown = TimeSpan.FromSeconds(12);

    /// <summary>Less than this of a turn is not asked for again.</summary>
    internal const double TurnLeftLeast = 5;

    /// <summary>Writes that failed one after the other, not for the time they took, until the link is made again.</summary>
    internal const int WriteErrorsMost = 3;

    private const string LinkLostTitle = "Link lost: it holds its place";

    /// <summary>A run without a link, from the loss until the run goes on or is over.</summary>
    private sealed class LinkGap(IBikeLink link, long first, long since)
    {
        public IBikeLink Link { get; } = link;

        /// <summary>When the link was lost: a stand's time stood still since then.</summary>
        public long First { get; } = first;

        /// <summary>The last frame that went out: from it the robot counts its 63 s.</summary>
        public long Since { get; } = since;

        public bool WarningSaid { get; set; }

        /// <summary>A stop was pressed: nothing goes on any more, and key 2 is the first frame of the next link.</summary>
        public bool StopKept { get; set; }

        /// <summary>There is a link again since then, and the app looks whether the run is still on.</summary>
        public long? BackAt { get; set; }
    }

    /// <summary>What is left of a turn or a drive that the link was lost in. It is worked out once the robot stands and tells where.</summary>
    private sealed class OrderRest(PatternAction what)
    {
        public PatternAction What { get; } = what;

        /// <summary>A turn: the asked angle in degrees, and the heading it began at.</summary>
        public double Asked { get; init; }

        public double? HeadingAt { get; init; }

        /// <summary>A drive by distance: the place it began at and its course, by the robot's count.</summary>
        public (double Ahead, double Left, double Course)? From { get; init; }

        public long Since { get; set; }

        /// <summary>What to ask for next; null while it is not known yet. Zero: nothing is left.</summary>
        public int? Piece { get; set; }

        public bool PieceAsked { get; set; }

        /// <summary>A turn: what was left before the last piece, and how many pieces in a row brought it no nearer.</summary>
        public double? LeftBefore { get; set; }

        public int Misses { get; set; }

        public double? Seen { get; set; }

        public long SeenAt { get; set; }
    }

    /// <summary>
    /// Points of the arming checklist that hold only for the robot and the flight at hand: what a lost link means with a firmware that holds its place.
    /// </summary>
    public IReadOnlyList<string> ExtraChecklist
    {
        get
        {
            lock (_gate)
            {
                if (_firmware is not { HoldsWithoutLink: true })
                {
                    return [];
                }

                IEnumerable<TestPattern> ahead = _flight is { } list ? list.Skip(_flightAt) : _pattern is { } pattern ? [pattern] : [];
                var dropped = ahead.Where(p => p.DropsLink).Select(p => p.Steps.Where(s => s.LinkAway > TimeSpan.Zero).ToList()).FirstOrDefault();
                return dropped is null ? [LostLinkPoint] : [LostLinkPoint, DroppedLinkPoint(dropped)];
            }
        }
    }

    /// <summary>Said once in the checklist and once on the flight day's page.</summary>
    public const string LostLinkPoint = "If the link is lost it stays up: Space works again when the link is back, the power switch always.";

    /// <summary>What the run "The link" does, for the checklist: the app takes its own link away, and with it the Space key.</summary>
    internal static string DroppedLinkPoint(IReadOnlyList<PatternStep> steps) => string.Create(CultureInfo.CurrentCulture,
        $"In the run \"the link\" the app drops its own link {steps.Count} times, for {steps.Min(s => s.LinkAway.TotalSeconds):0} to {steps.Max(s => s.LinkAway.TotalSeconds):0} s: then only the power switch stops it at once, and I am next to it.");

    private bool HoldsLocked => _openFirmware && _firmware is { OpenCommands: true, HoldsWithoutLink: true };

    /// <summary>In a drive the link is dropped once so much of the way is made, or, where the robot has not told its place, this long after it began.</summary>
    internal const double DropInDriveAt = 0.4;

    internal static readonly TimeSpan DropInDriveAfter = TimeSpan.FromSeconds(3);

    /// <summary>On the way home it is dropped this long after the robot was seen on its way.</summary>
    internal static readonly TimeSpan DropOnWayHomeAfter = TimeSpan.FromSeconds(1.5);

    private bool _linkDropped; // this step's drop is made
    private long? _dropFrom; // the robot was seen on its way since then

    /// <summary>
    /// Flight 5's run "The link" (docs/firmware/history/FLIGHT-5.md): the app closes its own Bluetooth link, once in a step that says so, and stays away for the
    /// step's time. Only in a pattern of a flight day whose sentence was typed today, only while the run is on and the robot has said that it is a
    /// firmware which holds its place. What follows is what follows any lost link; a stop pressed meanwhile is kept and ends the waiting at once.
    /// </summary>
    private bool DropsLinkNowLocked(TestPattern pattern, PatternStep step, long now, TelemetrySnapshot snapshot)
    {
        if (step.LinkAway <= TimeSpan.Zero || _linkDropped || _inFlight || _link is not { IsConnected: true } link
            || pattern.Approval is null || !ApprovedLocked(pattern) || !HoldsLocked || !HoldsThroughLocked)
        {
            return false;
        }

        var under = snapshot.Tuning is { } shown && snapshot.Profile.ReadAllFlags(shown) is { } flags && (flags & UnicycleFirmware.FlagHoming) != 0;
        _dropFrom = under ? _dropFrom ?? now : null;
        var on = _dropFrom is { } since ? _time.GetElapsedTime(since, now) : TimeSpan.Zero;
        var due = step.Action switch
        {
            PatternAction.Stand => true,
            PatternAction.Turn => _turn is { Stage: TurnStage.Sent or TurnStage.Turning }, // its frame went out
            PatternAction.Distance => on >= DropInDriveAfter || (under && _driveFrom is { } from && snapshot.Home is { Ahead: { } ahead, Left: { } left }
                && Math.Sqrt(Math.Pow(ahead - from.Ahead, 2) + Math.Pow(left - from.Left, 2)) >= DropInDriveAt * Math.Abs(step.Amount) * UnicycleFrameCodec.MetresPerQuarter),
            PatternAction.Home => on >= DropOnWayHomeAfter,
            _ => false,
        };
        if (!due)
        {
            return false;
        }

        _linkDropped = true;
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The app drops its own link",
            string.Create(CultureInfo.InvariantCulture, $"on purpose, for {step.LinkAway.TotalSeconds:0} s, in the step \"{step.Text}\" of {pattern.Name}; the owner's sentence of the day approves it"));
        RemakeLocked(link, "dropped on purpose by the run", step.LinkAway);
        return true;
    }

    private LinkGap? _gap;
    private OrderRest? _rest;
    private bool _restOver; // the pattern's step that the link was lost in has been made to its end
    private bool _homeAgain;
    private double? _turnFrom; // the heading when the turn under way was asked for
    private (double Ahead, double Left, double Course)? _driveFrom;
    private string? _gapWhy; // how a run ended that had lost its link
    private string _deadWhy = string.Empty;
    private TimeSpan? _deadPause; // the app stays away this long on purpose: the run "The link"
    private bool _cutPause;
    private int _writeErrors;
    private long? _foundAt; // connected to a robot that an earlier session left running

    /// <summary>The run goes on without a link: the robot said so with its version, in this connection.</summary>
    private bool HoldsThroughLocked => _armed && _running && _firmware is { HoldsWithoutLink: true };

    /// <summary>Closes the link and makes it again, once outside the lock.</summary>
    private void RemakeLocked(IBikeLink link, string why, TimeSpan? pause = null)
    {
        if (_deadLine is null)
        {
            (_deadLine, _deadWhy, _deadPause, _remade) = (link, why, pause, true);
        }
    }

    // ---- lost ---------------------------------------------------------------------------------------

    private void EnterGapLocked(IBikeLink link, string reason, long now)
    {
        var first = _gap is { } before ? before.First : now; // lost again before the run went on: it is one gap
        var told = _gap is not null;
        (_lost, _link, _linkDownAt, _stopWatch, _lossAlert) = (link.Bike, null, now, null, null);
        _remade = false;
        _unanswered.RemoveAll(u => ReferenceEquals(u.Link, link));
        _gap = new LinkGap(link, first, _lastSendStart);
        _connection.HurryUntil = _lastSendStart + Ticks(UnicycleFirmware.HoldsFor);
        KeepOrderLocked();
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Link lost: the run goes on without it",
            $"{reason}; the robot ends its order after 1 s, holds its place and balances on; its motors go off {UnicycleFirmware.HoldsFor.TotalSeconds:0} s after the last frame");
        RaiseAlertLocked(AlertLevel.Warning, LinkLostTitle,
            $"The robot ends what it was doing, stands where that leaves it and balances on by itself for up to {UnicycleFirmware.HoldsFor.TotalSeconds:0} s. The app is connecting again. Space works again when the link is back; the power switch always works.");
        if (!told)
        {
            SayLocked(_startByFrame ? "Link lost." : "Link lost. It holds its place."); // a start still waits for its moment: then it may stand in his hands
        }
    }

    private long Ticks(TimeSpan span) => (long)(span.TotalSeconds * _time.TimestampFrequency);

    /// <summary>What the robot was doing, so that what is left of it can be asked for again.</summary>
    private void KeepOrderLocked()
    {
        if (_calibratingSince is not null || _calibrateRequested is not null)
        {
            (_calibratingSince, _calibrateRequested) = (null, null);
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Calibration cancelled", "the link was lost");
        }

        if (_rest is { } rest)
        {
            // Lost again: it is still measured from where the order began.
            (rest.Piece, rest.PieceAsked, rest.Seen, rest.LeftBefore, rest.Misses) = (null, false, null, null, 0);
        }
        else if (_roam is null && _turn is { Stage: not TurnStage.Ending } turn)
        {
            _rest = new OrderRest(PatternAction.Turn) { Asked = turn.Tenths / 10.0, HeadingAt = _turnFrom };
        }
        else if (_distance is { } drive)
        {
            _rest = new OrderRest(PatternAction.Distance) { Asked = drive.Quarters, From = _driveFrom };
        }
        else if (_home is not null)
        {
            _homeAgain = true;
        }

        if (_turn is not null)
        {
            (_turn, _turnNote) = (null, "The link was lost in the turn.");
        }

        (_distance, _home) = (null, null);
    }

    /// <summary>Every look while there is no link.</summary>
    private void WatchGapLocked(LinkGap gap, long now)
    {
        var alone = _time.GetElapsedTime(gap.Since, now);
        if (alone >= GapWarning && !gap.WarningSaid)
        {
            gap.WarningSaid = true;
            SayLocked("No link for a minute: the motors go off in three seconds.");
        }

        if (alone >= UnicycleFirmware.HoldsFor)
        {
            GapOverLocked(gap, $"No link for {UnicycleFirmware.HoldsFor.TotalSeconds:0} seconds: its motors went off by themselves.", "no link for 63 s");
        }
    }

    /// <summary>The run is over without a link: from here on it is a lost link as ever, and the stop is still owed.</summary>
    private void GapOverLocked(LinkGap gap, string why, string reason)
    {
        _gap = null;
        if (gap.StopKept)
        {
            return; // the run ended with that stop, which is sent when there is a link
        }

        _gapWhy = why;
        LinkGoneLocked(gap.Link, reason);
        _gapWhy = null;
    }

    /// <summary>
    /// The operator's stop, or the app's own, while a gap is open. Without a link it is kept: said aloud, and sent before anything else once there
    /// is one. A pause the app made on purpose ends at once.
    /// </summary>
    private void StopInGapLocked(LinkGap gap, string reason)
    {
        if (gap.BackAt is not null || reason == "closing")
        {
            _gap = null; // there is a link: the stop goes out now. Closing: nobody comes back for it, and the caller says so
            _connection.HurryUntil = null;
            return;
        }

        if (gap.StopKept)
        {
            return;
        }

        gap.StopKept = true;
        (_supervised, _autoStart, _cutPause) = (false, false, true);
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The stop is kept", "there is no link; it is the first frame of the next connection");
        StopKeptAlertLocked();
        SayLocked("Stop is kept.");
    }

    private void StopKeptAlertLocked() => RaiseAlertLocked(AlertLevel.Critical, "The stop is kept",
        "There is no link, so the robot still holds its place and balances. The stop goes out first, as soon as the link is back, and then it falls. To stop it now, use the power switch.");

    // ---- back ---------------------------------------------------------------------------------------

    /// <summary>The same robot answers again and no stop was kept: a look at whether the run is still on comes first.</summary>
    private void BackLocked(LinkGap gap, IBikeLink link, long now)
    {
        gap.BackAt = now;
        (_link, _lost, _lastSent, _lastTxEnd, _inFlight, _wasLive) = (link, null, null, null, false, false);
        (_stopFailures, _stopRequested, _stopIndex, _remade, _writeErrors) = (0, false, 0, false, 0);
        var carried = _fastCarried;
        ResetFastDataLocked(connection: false); // a command 60 of just before the loss still counts: two within a second step the rate
        _fastCarried = carried;
        _telemetry.Firmware = _firmware;
        LimitOverLocked(now); // 3.7.0: the robot ended its limit run when it began to hold its place
        (_scaleLooked, _scaleWatch, _scaleNotes) = (false, null, 0); // told again once it is disarmed: once after each connection
        (_toldBefore, _patternNotes, _startLine, _driftLine) = (TelemetryMonitor.NothingTold, 0, 0, 0);
        _drift.Clear();
        (_lastAngles, _lateSince, _lossAlert) = (null, null, null);
        _journal.Add(EventCategory.Safety, EventSeverity.Info, "The link is there again: is the run still on?",
            string.Create(CultureInfo.InvariantCulture, $"{_time.GetElapsedTime(gap.First, now).TotalSeconds:0.0} s after it was lost"));
    }

    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateBackLocked(LinkGap gap, IBikeLink link, long now, TelemetrySnapshot snapshot)
    {
        _current = DriveCommand.Neutral;
        var waited = _time.GetElapsedTime(gap.BackAt!.Value, now);
        int? flags = null;
        if (snapshot is { IsLive: true, Lean: { } lean } && link.Profile.Balance is { } rules)
        {
            flags = snapshot.Tuning is { } shown ? link.Profile.ReadAllFlags(shown) : null;
            if (lean > rules.CutoffLean)
            {
                FoundDownLocked(now, "it lies, or leans too far to be balancing");
                return null;
            }

            if (flags is { } up && (up & UnicycleFirmware.FlagLinkHeld) != 0)
            {
                GoOnLocked(gap, now, "it says that it held its place without a link");
                return null;
            }

            if (_time.GetElapsedTime(gap.Since, gap.BackAt.Value) < GapUnnoticed)
            {
                GoOnLocked(gap, now, "it was too short for the robot to notice");
                return null;
            }

            if (flags is not null && snapshot.FastCount > 1)
            {
                FoundDownLocked(now, "it does not say that it held its place without a link: the run the app left is over");
                return null;
            }

            if (waited >= GapAnswer)
            {
                if (snapshot.WheelPeak > 0)
                {
                    GoOnLocked(gap, now, "it did not show its flags, but its reaction wheels turn and it is upright");
                }
                else
                {
                    FoundDownLocked(now, "it did not show its flags, and no wheel turns");
                }

                return null;
            }
        }
        else if (waited >= GapAnswer)
        {
            RemakeLocked(link, "no sign of the robot on the new link");
            return null;
        }

        if (flags is null && !FlagsAskedLatelyLocked(now))
        {
            return PrepareLocked(link, DriveCommand.ShowFlags, "the link is back: show its flags", now, snapshot);
        }

        return _time.GetElapsedTime(_lastSendStart, now) >= SafetyLimits.ResendInterval
            ? PrepareLocked(link, DriveCommand.Neutral, "the link is back: keep it", now, snapshot)
            : null;
    }

    /// <summary>The robot is not in the run the app left: it fell, was switched off, or never started. A lost link as ever, and there is a link: stop first.</summary>
    private void FoundDownLocked(long now, string why)
    {
        _gap = null;
        _connection.HurryUntil = null;
        _gapWhy = "It was no longer running when the link came back.";
        _runFault = _gapWhy;
        DisarmLocked("link lost");
        _gapWhy = null;
        _baseline = null;
        ResetBalanceLocked(now);
        RequestStopLocked("reconnect");
        _journal.Add(EventCategory.Safety, EventSeverity.Error, "Run ended: the robot no longer runs", why);
        RaiseAlertLocked(AlertLevel.Critical, "It was no longer running",
            $"When the link came back, the {NameLocked()} was no longer in its run. The app sends a stop and then reads why it ended. Keep clear until both reaction wheels stand still.");
    }

    /// <summary>The run goes on, from the step it was in.</summary>
    private void GoOnLocked(LinkGap gap, long now, string how)
    {
        _gap = null;
        _connection.HurryUntil = null;
        var gone = now - gap.First;
        if (_patternStep is { } at && _pattern is { } pattern)
        {
            _patternStepAt += gone; // a stand goes on with the gap added to its time
            _patternEnteredAt += gone;
            if (_roam is { } roam)
            {
                _roam = roam with { Stage = RoamStage.Settle, At = now }; // its leg or its turn is over where it stands
                _patternTurnAsked = false;
            }
            else if (pattern.Steps[at].Action == PatternAction.Drive && _patternDriveBegun)
            {
                _restOver = true; // a direction that was held is not sent again
            }

            if (_law is { } law)
            {
                _law = (law.Wanted, 0, now, 0);
            }
        }

        if (_homeAgain)
        {
            _homeAgain = false;
            BeginHomeLocked(now);
        }

        if (_rest is { } rest)
        {
            rest.Since = now;
        }

        // A key that was held in the gap moves nothing until it was let go of once.
        (_inputLocked, _repeats, _turnSince, _turnBase) = (true, 0, null, null);
        if (_alert is { Title: LinkLostTitle })
        {
            _alert = null;
        }

        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The link is back: the run goes on",
            string.Create(CultureInfo.InvariantCulture, $"{_time.GetElapsedTime(gap.First, now).TotalSeconds:0.0} s without it; {how}"));
        SayLocked("Link is back.");
    }

    // ---- what is left of a turn or a drive -------------------------------------------------------------

    /// <summary>
    /// In a run, before the pattern is asked: true while an order the link was lost in is brought to its end. Nothing new is sent for it: what is
    /// left of a turn is made of the angles the app has (90, 45 and 15°), what is left of a drive is whole quarter turns of its wheel.
    /// </summary>
    private bool FinishRestLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_rest is not { } rest)
        {
            return false;
        }

        if (!_intent.IsNeutral && !_inputLocked)
        {
            _rest = null; // he drives: it is his
            return false;
        }

        if (_turn is not null || _distance is not null)
        {
            return true; // a piece is under way
        }

        if (rest.PieceAsked)
        {
            rest.PieceAsked = false;
            if (rest.What == PatternAction.Distance)
            {
                return RestOverLocked("the rest of the drive is driven", EventSeverity.Info);
            }

            if (_turnEnd == TurnEnd.Ended)
            {
                return RestOverLocked($"the rest of the turn was ended: {_turnNote}", EventSeverity.Warning);
            }

            // However the piece ended, the heading says what is left: a turn by 15 degrees can be over between two status lines.
            (rest.Piece, rest.Seen, rest.Since) = (null, null, now);
        }

        if (rest.Piece is null && !RestKnownLocked(rest, now, snapshot))
        {
            var noData = FastWantedLocked() == 0 || (rest.What == PatternAction.Turn ? rest.HeadingAt is null : rest.From is null);
            return noData || _time.GetElapsedTime(rest.Since, now) >= RestKnown
                ? RestOverLocked("how far the robot had come is not known (its fast data tells it): the step is over", EventSeverity.Warning)
                : true;
        }

        if (rest.Piece is not { } piece || piece == 0)
        {
            return RestOverLocked("nothing worth asking for is left of it", EventSeverity.Info);
        }

        if (rest.Misses >= PatternTurnTriesMost)
        {
            return RestOverLocked("the robot did not make the rest of the turn", EventSeverity.Warning);
        }

        if (rest.What == PatternAction.Distance)
        {
            _distance = (piece, 0, now, now, snapshot.Told.Drives, false);
            rest.PieceAsked = true;
        }
        else if (TurnGateLocked(piece, now, snapshot) is null)
        {
            _turn = (piece, TurnStage.Asked, now, snapshot.FastCount);
            _turnNote = null;
            rest.PieceAsked = true;
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Turn by angle asked for",
                string.Create(CultureInfo.InvariantCulture, $"{piece / 10.0:0.0}° (what the lost link left of a turn)"));
        }
        else if (_time.GetElapsedTime(rest.Since, now) >= PatternTurnMost)
        {
            return RestOverLocked("the rest of the turn found no moment", EventSeverity.Warning);
        }

        return true;
    }

    private bool RestOverLocked(string why, EventSeverity severity)
    {
        _rest = null;
        _restOver = _patternStep is not null;
        _journal.Add(EventCategory.State, severity, "The order the link was lost in is over", why);
        return false;
    }

    /// <summary>The robot stands and has told where: what is left of the order, in pieces the app may ask for.</summary>
    private bool RestKnownLocked(OrderRest rest, long now, TelemetrySnapshot snapshot)
    {
        var flags = snapshot.Tuning is { } shown ? snapshot.Profile.ReadAllFlags(shown) : null;
        var turn = rest.What == PatternAction.Turn;
        var place = snapshot.Home is { Ahead: { } x, Left: { } y } ? (x, y) : ((double Ahead, double Left)?)null;
        var seen = turn ? snapshot.Heading : place is { } p ? p.Ahead + (1000 * p.Left) : null;
        if (seen is not { } value || flags is not { } up || (up & (UnicycleFirmware.FlagTurning | UnicycleFirmware.FlagHoming)) != 0)
        {
            rest.Seen = null;
            return false;
        }

        if (rest.Seen is not { } before || Math.Abs(value - before) > (turn ? 1.0 : 0.001))
        {
            (rest.Seen, rest.SeenAt) = (value, now);
            return false;
        }

        // The place is told once a second: unchanged for longer than that, it is where the robot stands.
        if (_time.GetElapsedTime(rest.SeenAt, now) < TimeSpan.FromSeconds(turn ? 0.6 : 1.2))
        {
            return false;
        }

        if (turn)
        {
            if (rest.HeadingAt is not { } from)
            {
                return false;
            }

            var made = value - from;
            var left = Math.Abs(rest.Asked - made);
            rest.Misses = rest.LeftBefore is { } was && was - left < TurnLeftLeast ? rest.Misses + 1 : 0;
            rest.LeftBefore = left;
            rest.Piece = TurnPiece(rest.Asked, made);
            _journal.Add(EventCategory.State, EventSeverity.Info, "The turn the link was lost in",
                string.Create(CultureInfo.InvariantCulture, $"{made:0.0}° of {rest.Asked:0}° are turned; {(rest.Piece == 0 ? "nothing more is asked for" : $"asked for next: {rest.Piece / 10}°")}"));
            return true;
        }

        if (rest.From is not { } began || place is not { } stands)
        {
            return false;
        }

        var along = began.Course * Math.PI / 180;
        var way = ((stands.Ahead - began.Ahead) * Math.Cos(along)) + ((stands.Left - began.Left) * Math.Sin(along));
        var quarters = QuartersLeft((int)rest.Asked, way);
        rest.Piece = quarters;
        _journal.Add(EventCategory.State, EventSeverity.Info, "The drive the link was lost in",
            string.Create(CultureInfo.InvariantCulture, $"{way * 100:0} cm of {rest.Asked * UnicycleFrameCodec.MetresPerQuarter * 100:0} cm were driven; asked again: {quarters} quarter turns of its wheel"));
        return true;
    }

    /// <summary>
    /// What to ask for next of what is left of a turn, in 0.1° (positive = left): the largest of the app's own angles that fits, 90, 45 or 15°. The app
    /// has no frame for any other angle, so what is left is rounded to 15°; under 5° nothing is asked for, nor is a turn that went too far turned back.
    /// </summary>
    internal static int TurnPiece(double asked, double made)
    {
        var way = Math.Sign(asked);
        var left = (asked - made) * way;
        var units = left < TurnLeftLeast ? 0 : (int)Math.Round(Math.Min(left, Math.Abs(asked)) / 15, MidpointRounding.AwayFromZero);
        return way * (units >= 6 ? 900 : units >= 3 ? 450 : units >= 1 ? 150 : 0);
    }

    /// <summary>What is left of a drive by distance, in whole quarter turns of the wheel; 0: less than one, or it went too far.</summary>
    internal static int QuartersLeft(int asked, double metres)
    {
        var way = Math.Sign(asked);
        var left = (int)Math.Floor((Math.Abs(asked) - (metres * way / UnicycleFrameCodec.MetresPerQuarter)) + 0.05);
        return way * Math.Clamp(left, 0, Math.Abs(asked));
    }

    // ---- a robot that an earlier session left running ----------------------------------------------------

    /// <summary>
    /// The app was closed or crashed in a run, and the robot held its place by itself. Connected to it again, the app says so and offers the stop; it
    /// sends nothing by itself while the robot balances, and arms nothing. Once the robot lies or stands still, the owed stop goes out as ever.
    /// </summary>
    private void WatchFoundLocked(BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (_foundAt is not { } since)
        {
            return;
        }

        if (_stopRequested)
        {
            _foundAt = null;
            return;
        }

        if (!snapshot.IsLive)
        {
            return;
        }

        if (snapshot.Lean > rules.CutoffLean || (_stillSince is { } still && _time.GetElapsedTime(still, now) >= RestFor)
            || _time.GetElapsedTime(since, now) >= UnicycleFirmware.HoldsFor + LookAfterReconnect)
        {
            _foundAt = null;
            RequestStopLocked("reconnect");
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Connected: sending stop", "The app ended in a run; the robot no longer balances.");
            return;
        }

        if (_balancing && _alert is not { Title: FoundRunning })
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Error, "Found running: the app had ended in its run", "nothing is sent; a stop is offered");
            RaiseAlertLocked(AlertLevel.Critical, FoundRunning,
                $"The app ended while the {NameLocked()} was running, and it has held its place by itself since. Nothing is armed and nothing is sent. Space, Esc or STOP stops it now, and then it falls. Without a command its motors go off {UnicycleFirmware.HoldsFor.TotalSeconds:0} s after the last one.");
            SayLocked("It is still running. Press Space to end it.");
        }
    }

    private const string FoundRunning = "It is still running";
}
