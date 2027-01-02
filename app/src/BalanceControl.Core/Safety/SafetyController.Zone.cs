using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The map (the owner's order F32 and its change, 2027-01-01: "THE ROBOT MAPS ITS OWN SAFE ZONE; I do not teach it with the keyboard").
/// <list type="bullet">
/// <item><b>The zone.</b> As a pattern that uses it is switched on, the app works out what its blocks need of the landing (<see cref="TestPattern.Needs"/>),
/// inside the zone kept for this robot or, without one, inside the landing. It says "I need 2.8 by 1.3 metres" as the walk begins. Before every block the
/// whole path of the block is held against the zone as it is then: "what does not fit is not flown".</item>
/// <item><b>The safe zone run</b> (<see cref="PatternAction.Walk"/>). Each leg ends on a line of the zone, reached by the robot's own count of its place:
/// the app looks (where it stands, how it faces), turns by 90° if it faces wrongly, steps to the leg's line if it is more than 7 cm beside it, and drives
/// by distance along it. Only frames it had: turns by 90° (<c>10</c>) and drives by distance (<c>65</c>).</item>
/// <item><b>"Too close"</b> (<see cref="TooClose"/>: Enter or Backspace while it walks, the word "close", a touch the robot felt): it stops (a drive of one
/// quarter turn the other way: the newest order wins), that side comes in by 10 cm, for good, and the leg goes on to the line as it is now, which steps
/// it inwards. Twice on one leg means the robot stands askew, not that the wall is wrong: the pull of that leg is taken back, it comes home, and the owner
/// turns it straight. Space stays the stop for everything.</item>
/// <item><b>"Am I home and straight?"</b> (<see cref="PatternAction.AskHome"/>), said at home after every block: left and right arrows turn it by 5°, up
/// and down drive it one quarter turn of the wheel, Enter says "true": the three frames <c>79 78 6A</c> with zeros, "where you stand is home, and you face
/// as home does" (open firmware 3.9.1, set 11). Five seconds without a key and it goes on with nothing told: only his word shrinks the fence's doubt.</item>
/// <item><b>Sure.</b> A block whose question has its answers (so many flights that count) is left out from then on.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>So long after a move the robot has told its place and its direction anew (twice a second, in turn).</summary>
    internal static readonly TimeSpan WalkLooks = TimeSpan.FromSeconds(1.5);

    /// <summary>So long without a word of its place, and the leg is given up.</summary>
    internal static readonly TimeSpan WalkWaits = TimeSpan.FromSeconds(8);

    /// <summary>cm beside its line before it steps over to it, and how near counts as on it.</summary>
    internal const double WalkBeside = 7, WalkNear = 3.5;

    /// <summary>Turns and drives a leg may take.</summary>
    internal const int WalkMovesMost = 16;

    /// <summary>° off the leg's direction from which the walk turns the robot first: by 15° from 11 on, by 5° below (frames the app had). Simulated (F32, whole
    /// runs): a body that a stop had twisted by 10° walked its next leg 28 cm to the side, into the cardboard.</summary>
    internal const double WalkTrim = 7, WalkTrimWide = 11;

    /// <summary>The robot's answer to the three frames of its true place (note 31) is waited for so long, and they are told so often.</summary>
    internal static readonly TimeSpan WordAnswer = TimeSpan.FromSeconds(1.5);

    internal const int WordSendsMost = 3;

    /// <summary>With a knock standing the question waits so long for Enter: without his word the robot stays at home.</summary>
    internal static readonly TimeSpan KnockWaits = TimeSpan.FromSeconds(30);

    private ISafeZoneStore _zones = new SafeZoneMemory();
    private SafeZone _zone = SafeZone.Landing;
    private IReadOnlyList<string> _zoneLeftOut = [];
    private readonly Dictionary<string, int> _sure = [];

    private (int Leg, int Side, int Moves, long At, int Going)? _walk; // the leg, whether it steps to its line (1 left, -1 right), its moves, since when it is idle, the drive under way
    private bool _walkOver;
    private bool _walking;        // the block under way is the safe zone run
    private bool _walkAskew;      // it was touched twice on one leg
    private bool _close;          // "too close" was said and is owed
    private string _closeHow = string.Empty;
    private int _walkPresses;     // on this leg
    private int _walkPulls;       // in this walk
    private int _walkAgain;       // how often the walk began again after the owner turned it straight
    private SafeZone? _walkBefore; // the zone before this leg's first pull
    private ZoneSide? _zoneTell;  // a side that came in and is owed to the fence
    private long _walkTouches;
    private long _walkNotes;

    private (int Stage, long At, int Sends, long Truths)? _ask; // 0 the keys, 1 to 3 the part to tell next, 4 the robot's answer
    private bool _askOver;
    private bool _askSaid;        // Enter
    private bool _askAsked;
    private const int QuarterTurnNudges = 18; // 18 turns by 5 deg: a quarter turn
    private int _askNudge;        // a left or right key was seen: a turn by 5 deg is owed (18 of them: a quarter turn, for both keys at once)
    private int _askStep;         // an up or down key: one quarter turn of the wheel
    private bool _blockFenced;    // the robot's fence ended something in this block
    private int _blockRounds;     // the most rounds on end a ring of this block said
    private long _ringsTold;
    private long _fencesTold;
    private long _lostTold;
    private bool _knock;          // the robot said that it felt a knock, and no word of the owner has forgiven it

    /// <summary>The open firmware read in this connection has the map (3.9.1): set 11, the ring, the owner's word at home.</summary>
    private bool MapLocked => LabLocked && _firmware is { Version: >= UnicycleFirmware.FirstWithMap };

    /// <summary>Where the zones are kept; the app gives its file, a test nothing: then they last as long as the controller.</summary>
    public void UseZones(ISafeZoneStore? store)
    {
        lock (_gate)
        {
            _zones = store ?? new SafeZoneMemory();
        }
    }

    /// <summary>The safe zone as it is now.</summary>
    public SafeZone Zone
    {
        get
        {
            lock (_gate)
            {
                return _zone;
            }
        }
    }

    /// <summary>How many flights of a block's question have counted so far.</summary>
    public int SureOf(string question)
    {
        lock (_gate)
        {
            return _sure.GetValueOrDefault(question);
        }
    }

    /// <summary>
    /// "One large key, or the word 'close', means TOO CLOSE": taken only while the safe zone run is under way. It can only stop the robot and make its zone
    /// smaller, so it needs no arming and no confirmation.
    /// </summary>
    public bool TooClose(string how)
    {
        var taken = false;
        Run(_ =>
        {
            if (!_running || !_walking || _patternStep is null)
            {
                return;
            }

            (_close, _closeHow, taken) = (true, how, true);
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Too close", how);
        });
        return taken;
    }

    /// <summary>Enter at the question "Am I home and straight?": true. Taken only while the question is asked.</summary>
    public bool ConfirmHome(string how)
    {
        var taken = false;
        Run(_ =>
        {
            if (!_running || _ask is not { Stage: 0 } || _askOver)
            {
                return;
            }

            (_askSaid, taken) = (true, true);
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Home, and straight", $"the owner's word ({how})");
        });
        return taken;
    }

    /// <summary>The safe zone run is under way, or the question at home is asked: Enter has a meaning there.</summary>
    public bool TakesEnter
    {
        get
        {
            lock (_gate)
            {
                return _running && _patternStep is not null && (_walking || _ask is { Stage: 0 });
            }
        }
    }

    /// <summary>The zone kept for the robot that is connected is forgotten: the next flight maps it anew, from the landing.</summary>
    public void ForgetZone()
    {
        Run(_ =>
        {
            _zone = SafeZone.Landing;
            if (_link is { } link)
            {
                _zones.Keep(link.Bike, SafeZone.Landing);
            }

            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The safe zone is forgotten", "The next flight walks it anew, from the landing as it was told.");
        });
    }

    /// <summary>As a pattern is switched on: what its blocks need, inside what is kept for this robot.</summary>
    private void ZoneForLocked(TestPattern pattern)
    {
        if (!pattern.UsesZone)
        {
            return;
        }

        var kept = _link is { } link ? _zones.Read(link.Bike) : null;
        var within = (kept ?? SafeZone.Landing).Within(SafeZone.Landing);
        var (needs, leftOut) = pattern.Needs(within);
        _zone = needs with { Confirmed = kept is { Confirmed: true } };
        _zoneLeftOut = leftOut;
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The safe zone",
            string.Create(CultureInfo.InvariantCulture, $"The blocks need {_zone.Words} ({_zone.Sides}); {(kept is null ? "no zone is kept for this robot: the landing bounds it" : $"kept: {kept.Sides}{(kept.Confirmed ? ", confirmed" : string.Empty)}")}.{(leftOut.Count == 0 ? string.Empty : $" Left out, they do not fit: {string.Join("; ", leftOut)}.")}"));
    }

    /// <summary>What is said with the name of a block that begins: the walk says what it needs.</summary>
    private string ZoneWordsLocked(int step) =>
        _pattern is { UsesZone: true } pattern && pattern.BlockSteps(step).Any(s => s.Action == PatternAction.Walk)
            ? $" I need {_zone.Words}.{(_zoneLeftOut.Count == 0 ? string.Empty : string.Create(CultureInfo.InvariantCulture, $" {_zoneLeftOut.Count} {(_zoneLeftOut.Count == 1 ? "block does" : "blocks do")} not fit and {(_zoneLeftOut.Count == 1 ? "is" : "are")} left out."))} Enter means too close."
            : string.Empty;

    /// <summary>Why the block that begins at <paramref name="step"/> is not flown now; null if it is.</summary>
    private string? ZoneLeavesOutLocked(TestPattern pattern, int step)
    {
        if (!pattern.UsesZone)
        {
            return null;
        }

        var first = pattern.Steps[step];
        return first.OnlyUnconfirmed && _zone.Confirmed ? "the zone is confirmed"
            : first is { Sure: > 0, Question: { } question } && _sure.GetValueOrDefault(question) >= first.Sure ? "its answer is sure"
            : !PathBox.Of(pattern.BlockSteps(step), _zone).Fits(_zone) ? string.Create(CultureInfo.InvariantCulture, $"it does not fit into the safe zone ({_zone.Sides})")
            : null;
    }

    /// <summary>The battery is low and the pattern ends on that: said, and true from then on.</summary>
    private bool BatteryEndsLocked(TestPattern pattern, int next, TelemetrySnapshot snapshot)
    {
        if (pattern.EndsOnBattery <= 0 || pattern.Steps[next].Block is null || snapshot.BatteryState is not { Calm: { } calm } || calm >= pattern.EndsOnBattery)
        {
            return false;
        }

        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The battery is low: the day ends here",
            string.Create(CultureInfo.InvariantCulture, $"{calm:0.00} V calm, below {pattern.EndsOnBattery:0.0} V, at the beginning of \"{pattern.Steps[next].Block}\""));
        SayLocked("The battery is low. The day ends here.");
        return true;
    }

    /// <summary>A block was flown to its end: does it count for its question?</summary>
    private void BlockFlownLocked(TestPattern pattern, int last)
    {
        if (!pattern.UsesZone || pattern.Steps.Take(last + 1).LastOrDefault(s => s.Block is not null) is not { Question: { } question } first)
        {
            return;
        }

        var why = _blockFenced ? "the fence ended something in it"
            : _knock ? "a knock stands"
            : first.Rounds > 0 && _blockRounds < first.Rounds ? string.Create(CultureInfo.InvariantCulture, $"{_blockRounds} rounds on end, {first.Rounds} count")
            : null;
        if (why is null)
        {
            _sure[question] = _sure.GetValueOrDefault(question) + 1;
        }

        _journal.Add(EventCategory.State, EventSeverity.Info, $"Block flown: {first.Block}", string.Create(CultureInfo.InvariantCulture,
            $"{question} {(why is null ? "This flight counts" : $"This flight does not count: {why}")}: {_sure.GetValueOrDefault(question)} of {(first.Sure > 0 ? first.Sure.ToString(CultureInfo.InvariantCulture) : "as many as are flown")}{(first.Rounds > 0 ? string.Create(CultureInfo.InvariantCulture, $"; {_blockRounds} rounds on end") : string.Empty)}."));
    }

    /// <summary>With every step that begins.</summary>
    private void EnterZoneLocked(int step, long now)
    {
        var entered = _pattern!.Steps[step];
        var snapshot = _telemetry.Snapshot();
        if (entered.Block is not null)
        {
            _walking = _pattern.BlockSteps(step).Any(s => s.Action == PatternAction.Walk);
            (_blockFenced, _blockRounds) = (false, 0);
            (_ringsTold, _fencesTold) = (snapshot.Told.Ring.Count, snapshot.Told.Fences);
            if (_walking)
            {
                (_walkPulls, _walkAskew, _close) = (0, false, false);
                (_walkTouches, _walkNotes) = (snapshot.Told.Touches, snapshot.NoteCount);
            }
        }

        (_walk, _walkOver) = (null, false);
        (_ask, _askOver, _askSaid, _askAsked, _askNudge, _askStep) = (null, false, false, false, 0, 0);
        if (entered.Says is { } says)
        {
            SayLocked(says);
        }

        if (entered.Action == PatternAction.Walk)
        {
            _walk = (entered.Amount, 0, 0, now, 0);
            (_walkPresses, _walkBefore) = (0, null);
        }
        else if (entered.Action == PatternAction.AskHome)
        {
            _ask = (0, now, 0, snapshot.Told.Truth.Count);
        }
    }

    private void LeaveZoneLocked()
    {
        (_walk, _walkOver, _walking, _close, _zoneTell) = (null, false, false, false, null);
        (_ask, _askOver, _askSaid, _askAsked, _askNudge, _askStep) = (null, false, false, false, 0, 0);
    }

    /// <summary>What the robot said by itself that counts for the block under way: rounds of the ring, its fence, a knock.</summary>
    private void WatchZoneLocked(TelemetrySnapshot snapshot)
    {
        var told = snapshot.Told;
        if (told.Ring.Count > _ringsTold && told.Ring.Last is { } round)
        {
            _blockRounds = Math.Max(_blockRounds, Math.Abs(round.A));
            SayLocked(string.Create(CultureInfo.InvariantCulture, $"Round {Math.Abs(round.A)}."));
        }

        _ringsTold = told.Ring.Count;
        _blockFenced |= told.Fences > _fencesTold;
        _fencesTold = told.Fences;
        if (told.Lost.Count > _lostTold && told.Lost.Last is { } lost)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The robot: its gyro's zero is lost", lost.Words);
            if (lost.A == 1)
            {
                // The owner's order F32: "until a flown peak is known, a felt knock makes it come home and ask (c), not end the day."
                _knock = true;
                SayLocked("A knock. It comes home and asks.");
            }
        }

        _lostTold = told.Lost.Count;
    }

    /// <summary>Asked once per look in a step of the safe zone run.</summary>
    private void WalkLocked(PatternStep step, long now, TelemetrySnapshot snapshot)
    {
        if (_walkOver)
        {
            return;
        }

        if (step.Amount < 0)
        {
            WalkedLocked();
            _walkOver = true;
            return;
        }

        if (_walk is not { } walk)
        {
            _walkOver = true;
            return;
        }

        var leg = SafeZone.Legs[step.Amount];
        if (snapshot.Told.Touches > _walkTouches || (snapshot.NoteCount > _walkNotes && snapshot.Note is { What: FastNoteFrame.WallFelt or FastNoteFrame.RolledBack }))
        {
            (_close, _closeHow) = (true, "a touch the robot felt"); // "A touch does the same."
        }

        (_walkTouches, _walkNotes) = (snapshot.Told.Touches, snapshot.NoteCount);
        if (_close)
        {
            _close = false;
            if (CloseLocked(leg, walk, now))
            {
                return;
            }

            walk = _walk!.Value;
        }

        if (_turn is not null || _distance is not null || _order is not null)
        {
            _walk = walk with { At = now };
            return;
        }

        if (_zoneTell is { } side)
        {
            // The side that came in, told to the fence while it stands: the far side as it is, the two sides wider as all through the walk.
            _zoneTell = null;
            var which = UnicycleFrameCodec.DialAhead + (int)side;
            BeginOrderLocked(new PatternStep(PatternAction.Dial, Amount: which << 8) { Wider = side is ZoneSide.Left or ZoneSide.Right ? SafeZone.WalkWider : 0 }, now);
            _walk = walk with { At = now };
            return;
        }

        if (_time.GetElapsedTime(walk.At, now) < WalkLooks)
        {
            return;
        }

        if (snapshot.Home is not { Ahead: { } ahead, Left: { } left, Faces: { } faces })
        {
            if (_time.GetElapsedTime(walk.At, now) > WalkWaits)
            {
                _journal.Add(EventCategory.State, EventSeverity.Warning, "The safe zone run", $"The robot does not tell its place: the leg \"{leg.Says}\" is left.");
                _walkOver = true;
            }

            return;
        }

        var (tx, ty) = leg.End(_zone);
        var (x, y) = (ahead * 100, left * 100);
        var (sine, cosine) = Math.SinCos(leg.Faces * Math.PI / 180);
        var along = ((tx - x) * cosine) + ((ty - y) * sine);
        var beside = (-(tx - x) * sine) + ((ty - y) * cosine); // positive: its line lies to the left of the robot as it faces on this leg
        var steps = walk.Side;
        if (steps == 0 && Math.Abs(beside) > WalkBeside)
        {
            steps = Math.Sign(beside);
        }
        else if (steps != 0 && Math.Abs(beside) <= WalkNear)
        {
            steps = 0;
        }

        var quarters = steps != 0 ? Math.Max(1, (int)Math.Round(Math.Abs(beside) / QuarterCm)) : (int)Math.Round(along / QuarterCm);
        if (steps == 0 && quarters == 0)
        {
            _walkOver = true; // on its line, at its end, whatever it faces: the turn after it is the pattern's
            return;
        }

        if (walk.Moves >= WalkMovesMost)
        {
            _journal.Add(EventCategory.State, EventSeverity.Warning, "The safe zone run", string.Create(CultureInfo.InvariantCulture,
                $"The leg \"{leg.Says}\" did not come to its end in {WalkMovesMost} moves ({along:0} cm to go, {beside:0} cm beside): it is left."));
            _walkOver = true;
            return;
        }

        var off = Math.IEEERemainder(leg.Faces + (90 * steps) - faces, 360);
        if (Math.Abs(off) > WalkTrim)
        {
            var tenths = Math.Sign(off) * (Math.Abs(off) > 45 ? 900 : Math.Abs(off) >= WalkTrimWide ? 150 : 50);
            if (TurnGateLocked(tenths, now, snapshot) is null)
            {
                _patternTurnAsked = true;
                _turn = (tenths, TurnStage.Asked, now, snapshot.FastCount);
                _turnFrom = snapshot.Heading;
                _turnNote = null;
                _walk = walk with { Side = steps, Moves = walk.Moves + 1, At = now, Going = 0 };
                _journal.Add(EventCategory.State, EventSeverity.Info, "Turn by angle asked for", string.Create(CultureInfo.InvariantCulture, $"{tenths / 10.0:0}° (the safe zone run: it faces {faces:0}°)"));
            }

            return;
        }

        quarters = Math.Clamp(quarters, -UnicycleFrameCodec.MostQuarters, UnicycleFrameCodec.MostQuarters);
        BeginDistanceLocked(quarters, now);
        _walk = walk with { Side = steps, Moves = walk.Moves + 1, At = now, Going = quarters };
        _journal.Add(EventCategory.State, EventSeverity.Info, "The safe zone run", string.Create(CultureInfo.InvariantCulture,
            $"{leg.Says} It stands {x:0} cm ahead and {y:0} cm to the left, facing {faces:0}°: {quarters * QuarterCm:0} cm {(steps != 0 ? "over to its line" : "along it")}."));
    }

    private const double QuarterCm = UnicycleFrameCodec.MetresPerQuarter * 100;

    /// <summary>"Too close" on this leg. True: the walk was left for home (twice on one leg).</summary>
    private bool CloseLocked(WalkLeg leg, (int Leg, int Side, int Moves, long At, int Going) walk, long now)
    {
        _walkPresses++;
        _walkBefore ??= _zone;
        if (_walkPresses >= 2 && _pattern is { } pattern && _patternStep is { } at)
        {
            // Not the wall is wrong but the heading: what this leg pulled in is given back, and the owner turns it straight at home.
            _zone = _walkBefore;
            KeepZoneLocked();
            _walkAskew = true;
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The safe zone run: twice too close on one leg",
                $"{leg.Says} ({_closeHow}). The robot may stand askew: the zone is as before this leg ({_zone.Sides}); it comes home.");
            SayLocked("Twice on one leg. I may stand askew. I come home.");
            var home = at;
            while (home < pattern.Steps.Count - 1 && pattern.Steps[home].Action != PatternAction.Home && pattern.Steps[home + 1].Block is null)
            {
                home++;
            }

            var walking = _walking;
            EnterStepLocked(home, now); // "come home" ends a drive that is under way
            _walking = walking;
            return true;
        }

        var before = _zone;
        _zone = _zone.Pulled(leg.Side);
        _walkPulls++;
        KeepZoneLocked();
        _zoneTell = leg.Side;
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Too close: a side comes in",
            string.Create(CultureInfo.InvariantCulture, $"{leg.Says} ({_closeHow}): {SafeZone.Name(leg.Side)} from {before.Of(leg.Side)} to {_zone.Of(leg.Side)} cm, for good. The zone: {_zone.Sides}."));
        SayLocked(string.Create(CultureInfo.InvariantCulture, $"Too close. {char.ToUpperInvariant(SafeZone.Name(leg.Side)[0])}{SafeZone.Name(leg.Side)[1..]} comes in, to {_zone.Of(leg.Side)} centimetres."));
        if (_distance is not null && walk.Going != 0)
        {
            BeginDistanceLocked(-Math.Sign(walk.Going), now); // it stops: one quarter turn the other way, and the newest order wins
            _distanceAtOnce = true;
        }

        _walk = walk with { At = now, Going = 0, Moves = Math.Max(0, walk.Moves - 3) };
        return false;
    }

    private void KeepZoneLocked()
    {
        if (_link is { } link)
        {
            _zones.Keep(link.Bike, _zone);
        }
    }

    /// <summary>The walk is over and the robot is home: "If I press nothing, the zone is confirmed."</summary>
    private void WalkedLocked()
    {
        if (_walkAskew)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The safe zone run was left", "It was touched twice on one leg: the zone is not confirmed.");
            return;
        }

        _zone = _zone with { Confirmed = true };
        KeepZoneLocked();
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The safe zone is confirmed",
            string.Create(CultureInfo.InvariantCulture, $"{_zone.Words} ({_zone.Sides}); {_walkPulls} times a side came in. Kept for this robot."));
        SayLocked(_walkPulls == 0 ? $"The zone is confirmed: {_zone.Words}." : $"The zone is kept as it is now: {_zone.Words}.");
    }

    /// <summary>Asked once per look in the step "Am I home and straight?". The keys are read here and nowhere else in this step.</summary>
    private void AskLocked(PatternStep step, long now, TelemetrySnapshot snapshot)
    {
        if (_askOver || _inputLocked || _ask is not { } ask)
        {
            return;
        }

        if (ask.Stage == 5)
        {
            // What was said of his word is heard before the next block's name (one cue a look).
            if (_time.GetElapsedTime(ask.At, now) >= WordAnswer)
            {
                AskOverLocked(now);
            }

            return;
        }

        if (ask.Stage == 4)
        {
            if (snapshot.Told.Truth.Count > ask.Truths && snapshot.Told.Truth.Last is { } took)
            {
                // 3.9.1: a negative says that a bound cut the fix (20 cm and 15 degrees a fix): the robot is still off what he said and keeps its doubt.
                // Told again it takes the rest; three times in all.
                var cut = took.A < 0;
                _journal.Add(EventCategory.State, EventSeverity.Warning, cut ? "Home, and straight: the robot took a part of it" : "Home, and straight: the robot took it", took.Words);
                if (cut && ask.Sends < WordSendsMost)
                {
                    _ask = ask with { Stage = 1, At = now };
                    return;
                }

                _knock = _knock && cut;
                var (cm, deg) = ((int)Math.Round((cut ? -took.A - 1 : took.A) / 10.0), (int)Math.Round(Math.Abs(took.B) / 10.0));
                SayLocked(cut ? "Taken in part. Say it again at the next question." : string.Create(CultureInfo.InvariantCulture, $"Taken. Home moves {cm} centimetre{(cm == 1 ? string.Empty : "s")} and turns {deg} degree{(deg == 1 ? string.Empty : "s")}."));
                _ask = ask with { Stage = 5, At = now };
            }
            else if (_time.GetElapsedTime(ask.At, now) >= WordAnswer)
            {
                if (ask.Sends >= WordSendsMost)
                {
                    _journal.Add(EventCategory.State, EventSeverity.Warning, "Home, and straight", $"The robot did not say that it took it ({ask.Sends} times told): it goes on as it is.");
                    SayLocked("The robot did not take it. It goes on.");
                    _ask = ask with { Stage = 5, At = now };
                }
                else
                {
                    _ask = ask with { Stage = 1, At = now };
                }
            }

            return;
        }

        if (ask.Stage != 0)
        {
            return; // its three frames are on their way: EvaluateWordLocked
        }

        if (!_askAsked && _time.GetElapsedTime(ask.At, now) >= BetweenMoves)
        {
            _askAsked = true;
            _patternStepAt = now;
            SayLocked(_walkAskew ? "Turn me straight with the arrow keys, then Enter." : _knock ? "I felt a knock. Am I home and straight? Enter if I am." : "Am I home and straight?");
        }

        if (!_intent.IsNeutral)
        {
            _patternStepAt = now; // he is at it: the five seconds count from his last key
            if (_intent.Drive != 0 && _intent.Turn != 0)
            {
                // An up or down arrow together with a left or right one: a quarter turn to that side (a frame the app had). It is how he moves the robot
                // sideways: a quarter turn, steps, a quarter turn back. (Simulated, a ring left it a hand's width beside home, and steps ahead and back
                // could not mend that.)
                (_askNudge, _askStep) = (QuarterTurnNudges * _intent.Turn, 0);
            }
            else if (Math.Abs(_askNudge) == QuarterTurnNudges)
            {
                // one of the two keys is up already: it stays a quarter turn
            }
            else if (_intent.Drive != 0)
            {
                _askStep = Math.Sign(_intent.Drive);
            }
            else
            {
                _askNudge = _intent.Turn;
            }

            return;
        }

        if (_turn is not null || _distance is not null)
        {
            _patternStepAt = now;
            return;
        }

        if (_askSaid)
        {
            if (MapLocked)
            {
                _ask = ask with { Stage = 1, At = now, Sends = 0 };
            }
            else
            {
                SayLocked("Taken as it is.");
                _ask = ask with { Stage = 5, At = now };
            }

            return;
        }

        var tenths = _askNudge * UnicycleFrameCodec.AlignTurns[0];
        if (_askNudge != 0 && TurnGateLocked(tenths, now, snapshot) is null)
        {
            _askNudge = 0;
            _patternTurnAsked = true;
            _turn = (tenths, TurnStage.Asked, now, snapshot.FastCount);
            _turnFrom = snapshot.Heading;
            _turnNote = null;
            _patternStepAt = now;
            _journal.Add(EventCategory.State, EventSeverity.Info, "Turn by angle asked for", string.Create(CultureInfo.InvariantCulture, $"{tenths / 10.0:0.0}° (arrow key, at home)"));
        }
        else if (_askStep != 0 && DrivesByDistanceLocked)
        {
            BeginDistanceLocked(_askStep, now);
            _journal.Add(EventCategory.State, EventSeverity.Info, "Drive by distance", string.Create(CultureInfo.InvariantCulture, $"{_askStep * QuarterCm:0} cm (arrow key, at home)"));
            _askStep = 0;
            _patternStepAt = now;
        }
    }

    /// <summary>How long the question waits for a key: its own five seconds, longer while a knock stands or the robot is to be turned straight.</summary>
    private TimeSpan AskWaitsLocked(PatternStep step) => _knock || _walkAskew ? KnockWaits : step.For;

    private void AskOverLocked(long now)
    {
        _askOver = true;
        _alignKeyAt = now; // his finger may still be on an arrow: it drives nothing for two seconds
    }

    /// <summary>The question got no key. True: the run ends here (a knock stands, and only a still second with the motors off forgives it now).</summary>
    private bool AskSilentLocked(long now)
    {
        if (_ask is not { Stage: 0 } || _askOver)
        {
            return false;
        }

        AskOverLocked(now);
        if (_knock)
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "A knock stands", "No word at home: the run ends here. Lying still with the motors off forgives it; stood up again, the run goes on at its next block.");
            SayLocked("No key. A knock stands: I stop here. Stand me up again at the start.");
            return true;
        }

        _journal.Add(EventCategory.State, EventSeverity.Info, "Home: no key", "It goes on; nothing is told.");
        return false;
    }

    /// <summary>After the question: a walk that was left because the robot stood askew begins again, once the owner has said "home, and straight".</summary>
    private int? WalkAgainLocked(TestPattern pattern, int at)
    {
        if (!_walkAskew || pattern.Steps[at].Action != PatternAction.AskHome)
        {
            return null;
        }

        _walkAskew = false;
        var start = at;
        while (start > 0 && pattern.Steps[start].Block is null)
        {
            start--;
        }

        if (!_askSaid || ++_walkAgain > 2 || !pattern.BlockSteps(start).Any(s => s.Action == PatternAction.Walk))
        {
            return null;
        }

        _journal.Add(EventCategory.State, EventSeverity.Info, "The safe zone run begins again", "The owner turned the robot straight.");
        return start;
    }

    /// <summary>In a run, in place of a "released": the three frames of the owner's word, "where you stand is home, and you face as home does".</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateWordLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (_ask is not { Stage: >= 1 and <= 3 } ask)
        {
            return null;
        }

        if (!_running || !MapLocked || !desired.IsNeutral || _turn is not null || _distance is not null || _order is not null || _home is not null)
        {
            _ask = ask with { Stage = 0 };
            _askSaid = false;
            return null;
        }

        if (ask.Stage > 1 && _time.GetElapsedTime(ask.At, now) > TruthWhole)
        {
            _ask = ask with { Stage = 1, At = now }; // not whole within 0.9 s: the firmware has forgotten its parts, all three again
            return null;
        }

        var part = ask.Stage - 1;
        var send = PrepareLocked(link, DriveCommand.Truth(part, 0), part switch { 0 => "home, and straight: 0 cm ahead", 1 => "home, and straight: 0 cm to the left", _ => "home, and straight: facing as home does" }, now, snapshot);
        if (send is null)
        {
            return null;
        }

        _ask = part < 2 ? ask with { Stage = ask.Stage + 1, At = part == 0 ? now : ask.At } : ask with { Stage = 4, At = now, Sends = ask.Sends + 1, Truths = snapshot.Told.Truth.Count };
        return send;
    }
}
