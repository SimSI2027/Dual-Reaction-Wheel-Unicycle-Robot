using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The lab, the hold's set, and arcs (the owner's approval F20, 2026-12-28; open firmware 3.1.0, firmware-spec PR-27): "flight patterns in which the
/// robot switches between settings by itself in mid-run and gives itself small pushes, to gain data. One new frame for it, RAM only, bounded
/// values, in lab patterns only."
/// <list type="bullet">
/// <item>Only a step of a flight pattern asks for any of it, in a supervised run, in place of a "released". Every stop holds; a direction key ends it.</item>
/// <item>The lab's flag (page 5) is up from its frame until the robot is through; the step is over when the flag is out again.</item>
/// <item>An arc is a turn by angle asked for while a drive by distance rolls: the app sends it only while that drive's flag is up, and with no look
/// at the reaction wheels: the firmware ends an arc whose wheels are spent by itself.</item>
/// <item>The set a lab kept is held here until the app is closed, and told again at the beginning of the runs after it: the robot forgets it when it is switched off.</item>
/// <item>3.2.0 (the owner's approval F23, 2026-12-28; firmware-spec PR-28): "the robot may change its own numbers in flight, RAM only, each within 30 % of
/// the computed value, in lab runs, and keeps what won until power-off. One new frame may send such numbers, bounded, in lab patterns only." What a
/// tuning kept (note 28) is held here as the set is, and told again after it by the frames <c>79 78 68 NN VV</c>: NN 0 to 3, VV 70 to 130, nothing else.</item>
/// <item>While such a pattern plays the app's stop for the lean is at 14°, not 8°: in a curve the robot leans up to 12°. Its own stop at 15° stays.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>The lab's sets take about 4 minutes, and the firmware ends them after 300 s by itself.</summary>
    internal static readonly TimeSpan LabMost = TimeSpan.FromSeconds(360);

    /// <summary>So long after a frame of the lab its flag is waited for before the frame is sent again.</summary>
    internal static readonly TimeSpan LabAnswer = TimeSpan.FromSeconds(1);

    /// <summary>The set of the hold and the radius are told once; so long after it the next step is taken.</summary>
    internal static readonly TimeSpan LabTold = TimeSpan.FromSeconds(0.4);

    internal const int LabSendsMost = 5;

    /// <summary>Degrees from the zeros at which the app ends a run while a curve, a circle or a lab run plays (the owner's approval F20; 8° otherwise).</summary>
    public const double LeanStopInArcs = 14.0;

    /// <summary>
    /// Degrees from where it balances at which the app ends a limit run sideways (the owner's approval F28, 2026-12-30: "the robot's lean stop at 30 degrees
    /// front to back and 25 sideways, the app's stop behind it"). Front to back it is <see cref="FrontToBackMore"/> further out: 34°. The fast data reaches
    /// ±40.94° from 3.7.0 on. Only while a pattern with a limit run plays, with 3.7.0 or later read in the same connection.
    /// </summary>
    public const double LeanStopInLimitRun = 27.0;

    private bool LeanLocked370 => _firmware is { Version: >= UnicycleFirmware.FirstWithLean };

    /// <summary>
    /// What the app's stop for the reaction wheels is further out by in a limit run with 3.8.0 (the owner's approval F29, 2026-12-31: "LIMIT RUNS only ...: the
    /// reaction wheels' stop at 150 at once and 135 for half a second, the app's behind it"): above 155 there, above 120 everywhere else.
    /// </summary>
    internal const int WheelRoomInLimitRun = 35;

    private int WheelRoomLocked => (_firmware?.WheelRoom ?? 0)
        + (_patternStep is not null && _pattern is { LimitRun: true } && LimitWideLocked && _firmware is { Version: >= UnicycleFirmware.FirstWithFence } ? WheelRoomInLimitRun : 0);

    /// <summary>
    /// The gate after part 4 (F28). The wide stops of a limit run hold only while a limit is told: from a frame 69 with a limit to its end (69 00 00), to "come
    /// home", to a gap in the link or to the run's end, and <see cref="LimitFades"/> longer, as the firmware lets its own wide stops go. Until the gate they held for the
    /// whole of a pattern that has a limit anywhere.
    /// </summary>
    private bool _limitTold;
    private long? _limitEndedAt;
    private long _orderNotes; // how many words of the kind the step waits for the robot had said when its frame went out
    private int _orderValue;  // ... and the value that frame told
    private bool _rungUnsure; // a limit of the rung under way was not confirmed: flown whole, it does not count as held

    internal static readonly TimeSpan LimitFades = TimeSpan.FromSeconds(3);

    /// <summary>A limit or a PWM rate that the robot does not confirm (note 30 or 32) is asked for so often.</summary>
    internal const int LimitSendsMost = 3;

    private bool LimitWideLocked => _limitTold || (_limitEndedAt is { } at && _time.GetElapsedTime(at) < LimitFades);

    private void LimitOverLocked(long now)
    {
        if (_limitTold)
        {
            (_limitTold, _limitEndedAt) = (false, now);
        }
    }

    /// <summary>Whether the wide stops of a limit run are in force now (for the tests).</summary>
    public bool LimitWide
    {
        get
        {
            lock (_gate)
            {
                return LimitWideLocked;
            }
        }
    }

    private (PatternStep Step, int Sends, long At, long Since, bool Seen, long Line)? _order;
    private int? _labKept; // the set the last lab kept; gone with the app, not with the link
    private readonly int?[] _labTuned = new int?[UnicycleFrameCodec.AlgorithmNumbers]; // per cent of the computed value a tuning kept for each number; null: none told

    private bool LabLocked => _openFirmware && _firmware is { OpenCommands: true, HasLab: true };

    /// <summary>The set of the standing wheel's hold that a lab kept in this session of the app; null: none did.</summary>
    public int? LabKept
    {
        get
        {
            lock (_gate)
            {
                return _labKept;
            }
        }
    }

    /// <summary>What a tuning kept for each of the algorithm's four numbers in this session of the app, per cent of the computed value; null: nothing was told.</summary>
    public IReadOnlyList<int?> LabTuned
    {
        get
        {
            lock (_gate)
            {
                return [.. _labTuned];
            }
        }
    }

    private void BeginOrderLocked(PatternStep step, long now) => _order = (step, 0, now, now, false, 0);

    /// <summary>
    /// The number to tell after the set and after <paramref name="told"/> numbers: only to a firmware that has the algorithm, only what the robot
    /// itself said a tuning kept, and only within the bound. Null: none is left.
    /// </summary>
    private (int Which, int PerCent)? NumberToTellLocked(int told)
    {
        if (_firmware is not { Version: >= UnicycleFirmware.FirstWithAlgorithm })
        {
            return null;
        }

        for (var which = 0; which < _labTuned.Length; which++)
        {
            if (_labTuned[which] is { } perCent && told-- == 0)
            {
                return (which, perCent);
            }
        }

        return null;
    }

    /// <summary>
    /// The app's stop for the lean: 14° while a pattern with a curve, a circle or the lab plays on a firmware that has them, and in every pattern made for the
    /// algorithm that always answers (3.3.0): on flight 9 the 8° switched it off in a hard stop that it had already caught, 8.7° at the most and back at
    /// 5.4° ("less rules to stop us from tilting more", the owner, 2026-12-29). The device's 8° otherwise. The robot's own 15° stay.
    /// </summary>
    private double StopLeanLocked(BalanceRules rules) =>
        _patternStep is not null && _pattern is { LimitRun: true } && LimitWideLocked && LabLocked && LeanLocked370 ? LeanStopInLimitRun
        : _patternStep is not null && _pattern is { } pattern && (pattern.Leans || pattern.FirstVersion >= UnicycleFirmware.FirstThatAnswers) && LabLocked ? Math.Max(rules.StopLean, LeanStopInArcs) : rules.StopLean;

    /// <summary>In a run, in place of a "released": the frame of the step, and the wait for its end.</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateOrderLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (_order is not { } order)
        {
            return null;
        }

        if (!_running || !LabLocked || !desired.IsNeutral)
        {
            _order = null; // a direction takes over: the firmware ends its lab and gives the robot to the stick at once
            return null;
        }

        var step = order.Step;
        if (step.Action == PatternAction.Kept && _labKept is null)
        {
            _order = null; // no lab has kept a set: the robot has its own
            return null;
        }

        int? flags = snapshot.Tuning is { } shown && link.Profile.ReadAllFlags(shown) is { } read ? read : null;
        if (flags is not { } seen)
        {
            // Page 5 shows whether it is under way. A second command 60 within a second would step the fast data: the page waits its turn.
            return FlagsAskedLatelyLocked(now) ? null : PrepareLocked(link, DriveCommand.ShowFlags, "the lab: show its flags", now, snapshot);
        }

        var under = (seen & UnicycleFirmware.FlagHoming) != 0;
        var turning = (seen & UnicycleFirmware.FlagTurning) != 0;
        var since = _time.GetElapsedTime(order.Since, now);
        var sent = _time.GetElapsedTime(order.At, now);
        var fresh = snapshot.FastCount > order.Line + 1; // the line under way when a frame went out still has the old flags
        if (step.Action == PatternAction.Rolled)
        {
            if ((since >= LabTold && !under) || since > (step.For > DistanceMost ? step.For : DistanceMost)) // (3.8.0: an arc in rounds takes minutes, and its step says how long)
            {
                _order = null;
            }

            return null;
        }

        var again = false;
        if (order.Sends > 0)
        {
            if (under && !order.Seen && fresh)
            {
                _order = order = order with { Seen = true };
            }

            switch (step.Action)
            {
                case PatternAction.Kept:
                    if (sent < LabTold)
                    {
                        return null;
                    }

                    if (NumberToTellLocked(order.Sends - 1) is not { } number)
                    {
                        _order = null;
                        return null;
                    }

                    var tells = PrepareLocked(link, DriveCommand.Number(number.Which, number.PerCent),
                        string.Create(CultureInfo.InvariantCulture, $"the algorithm's number {number.Which} at {number.PerCent} per cent, as the lab kept it"), now, snapshot);
                    if (tells is not null)
                    {
                        _order = order with { Sends = order.Sends + 1, At = now, Line = snapshot.FastCount };
                    }

                    return tells;

                case PatternAction.Limit or PatternAction.Pwm when snapshot.FastData is { PerSecond: > 0 } && (step.Action == PatternAction.Pwm || step.Amount >> 8 != 3):
                    // The gate: the robot says that it took the frame (note 30 with the same two numbers, note 32 with the rate). Not said, it is asked again:
                    // the same limit twice is the same limit. A tip (69 03) is never asked twice: the second would tip it again.
                    var word = step.Action == PatternAction.Pwm ? snapshot.Told.Pwm : snapshot.Told.Limit;
                    if (word.Count > _orderNotes && word.Last is { } said && (step.Action == PatternAction.Pwm ? said.A == _orderValue : said.A == step.Amount >> 8 && said.B == _orderValue))
                    {
                        _order = null;
                        return null;
                    }

                    if (sent < LabAnswer)
                    {
                        return null;
                    }

                    if (order.Sends >= LimitSendsMost)
                    {
                        _rungUnsure |= step.Action == PatternAction.Limit && _rung is not null;
                        OrderLeftLocked($"The robot did not confirm it ({order.Sends} times asked: {step.Text}): the pattern goes on{(step.Action == PatternAction.Limit && _rung is not null ? "; this rung does not count as held" : string.Empty)}.");
                        return null;
                    }

                    again = true;
                    break;

                case PatternAction.Dial when SideOfLanding(step) is { } side:
                    // The owner's addition to flight 13: "No run starts unless the robot has confirmed the fence." A side it did not confirm is asked again.
                    if (snapshot.Told.Dial is { Last: { } took } dial && dial.Count > _orderNotes && took.A == side && took.B == DialValueLocked(step))
                    {
                        _landing[side - UnicycleFrameCodec.DialAhead] = took.B * 5;
                        _order = null;
                        return null;
                    }

                    if (sent < LabAnswer)
                    {
                        return null;
                    }

                    if (order.Sends >= LabSendsMost)
                    {
                        _order = null;
                        _fenceMissing = step.Text; // SafetyController.Fence.cs ends the run and the flight
                        return null;
                    }

                    again = true;
                    break;

                case PatternAction.Radius or PatternAction.Hold or PatternAction.Limit or PatternAction.Pwm or PatternAction.Dial:
                    if (sent >= LabTold)
                    {
                        _order = null;
                    }

                    return null;

                case PatternAction.Push:
                    if (sent >= step.For)
                    {
                        _order = null; // one push, asked for once: whether it came is in the robot's own note
                    }

                    return null;

                case PatternAction.Arc:
                    if (step.More ? sent >= BetweenMoves : (sent >= LabTold && fresh && !turning) || sent > PatternTurnMost)
                    {
                        _order = null;
                    }

                    return null;

                case PatternAction.Lab when order.Seen && !under && fresh:
                    _order = null;
                    _journal.Add(EventCategory.State, EventSeverity.Info, "The lab is over", string.Create(CultureInfo.InvariantCulture, $"after {since.TotalSeconds:0} s"));
                    return null;

                case PatternAction.Lab when since > LabMost:
                    OrderLeftLocked(string.Create(CultureInfo.CurrentCulture, $"The lab took longer than {LabMost.TotalSeconds:0} s: the pattern goes on."));
                    return null;

                case PatternAction.Roll when order.Seen && sent >= step.For:
                    _order = null;
                    return null;
            }

            if (!again && (order.Seen || sent < LabAnswer))
            {
                return null;
            }

            if (order.Sends >= LabSendsMost)
            {
                OrderLeftLocked($"The robot did not take it ({order.Sends} times asked: {step.Text}): the pattern goes on.");
                return null;
            }
        }

        if (order.Sends == 0 && since < BetweenMoves && step.Action != PatternAction.Push)
        {
            return null;
        }

        if (step.Action == PatternAction.Push && !under)
        {
            _order = null; // it stands already: standing, the same frame would begin the whole program
            return null;
        }

        if (step.Action is PatternAction.Limit or PatternAction.Pwm && !LeanLocked370)
        {
            OrderLeftLocked($"Only firmware 3.7.0 or later has it: {step.Text} is not asked for.");
            return null;
        }

        if (step.Action == PatternAction.Dial && _firmware is not { Version: >= UnicycleFirmware.FirstWithFence })
        {
            OrderLeftLocked($"Only firmware 3.8.0 or later has it: {step.Text} is not asked for.");
            return null;
        }

        if (step.Action == PatternAction.Arc && !under)
        {
            OrderLeftLocked($"No drive is under way: {step.Text} is not asked for.");
            return null;
        }

        var kHz = step.Amount == 0 ? _restPwm : step.Amount;
        if (step is { Action: PatternAction.Pwm, Amount: 0 } && order.Sends == 0 && snapshot.Told.Pwm.Last is { } has && has.A == kHz)
        {
            _order = null; // the robot said in this connection that it has it
            return null;
        }

        var limit = step.Amount & 0xFF;
        if (step is { Action: PatternAction.Limit, OfLadder: { } ladder })
        {
            // Flight 12, run C (the owner: "leaning at 80 % of what B held"): nothing held, or less than the frame can say, and no limit is told. The gate: what a
            // ladder held counts only below its first rung that broke (a higher rung flown whole after it was luck), the lower of two ladders where the step names
            // two, and front to back at most TestPattern.RideLeanMost.
            var (least, most) = step.Amount >> 8 == 1 ? (UnicycleFrameCodec.LimitPitchLeast, Math.Min(UnicycleFrameCodec.LimitPitchMost, TestPattern.RideLeanMost))
                : (UnicycleFrameCodec.LimitRollLeast, UnicycleFrameCodec.LimitRollMost);
            var sure = step.AlsoLadder is { } also ? Math.Min(LadderSureLocked(ladder), LadderSureLocked(also)) : LadderSureLocked(ladder);
            limit = Math.Min(most, sure * TestPattern.ShareOfHeld / 100);
            if (limit < least)
            {
                OrderLeftLocked(string.Create(CultureInfo.InvariantCulture, $"{ladder}{(step.AlsoLadder is { } other ? $" and {other}" : string.Empty)} held {sure} degrees for sure: no limit is told, the plan is the firmware's own."));
                return null;
            }
        }

        var command = step.Action switch
        {
            PatternAction.Lab => DriveCommand.LabProgram(step.Amount),
            PatternAction.Kept => DriveCommand.HoldSet(SetLocked(_labKept is { } kept && kept < HoldSetsLocked ? kept : 1)),
            PatternAction.Hold => DriveCommand.HoldSet(SetLocked(step.Amount < HoldSetsLocked ? step.Amount : 1)),
            PatternAction.Limit => DriveCommand.Limit(step.Amount >> 8, limit),
            PatternAction.Pwm => DriveCommand.Pwm(kHz),
            PatternAction.Dial => DriveCommand.Dial(step.Amount >> 8, DialValueLocked(step)),
            PatternAction.Push => DriveCommand.LabProgram(2),
            PatternAction.Radius => DriveCommand.ArcRadius(step.Amount),
            PatternAction.Roll => DriveCommand.Distance(step.Amount),
            _ => DriveCommand.TurnBy(step.Amount),
        };
        var send = PrepareLocked(link, command, step.Text, now, snapshot);
        if (send is not null)
        {
            _order = order with { Sends = order.Sends + 1, At = now, Line = snapshot.FastCount };
            if (step.Action == PatternAction.Limit)
            {
                (_orderNotes, _orderValue) = (snapshot.Told.Limit.Count, step.Amount >> 8 == 0 ? 0 : limit);
                if (step.Amount >> 8 == 0)
                {
                    LimitOverLocked(now);
                }
                else
                {
                    (_limitTold, _limitEndedAt) = (true, null);
                }
            }
            else if (step.Action == PatternAction.Pwm)
            {
                (_orderNotes, _orderValue) = (snapshot.Told.Pwm.Count, kHz);
            }
            else if (step.Action == PatternAction.Dial)
            {
                _orderNotes = snapshot.Told.Dial.Count;
            }
        }

        return send;
    }

    private int _restPwm = 20;

    /// <summary>The drive's PWM of every block that does not compare the two, in kHz.</summary>
    public int RestPwm => _restPwm;

    /// <summary>
    /// The owner, 2026-12-31, for flight 12: "if 20 kHz makes the robot stand rougher than 10, fly the rest at 10". Nothing is sent here: the next block of the
    /// pattern tells it, standing, as its own step (frame 6B).
    /// </summary>
    public void ChooseRestPwm(int kHz)
    {
        if (kHz is not (10 or 20))
        {
            throw new ArgumentOutOfRangeException(nameof(kHz));
        }

        Run(_ =>
        {
            _restPwm = kHz;
            _journal.Add(EventCategory.Safety, EventSeverity.Info, string.Create(CultureInfo.InvariantCulture, $"The rest of the flight at {kHz} kHz"), "from the next block on");
        });
    }

    private void OrderLeftLocked(string why)
    {
        _order = null;
        _journal.Add(EventCategory.State, EventSeverity.Warning, "The lab", why);
    }

    /// <summary>3.1.1 (the owner's order F21): a set begins in the lab, and the app says its number, so that he can say which one looked best.</summary>
    private void LabSetLocked(FastNoteFrame note)
    {
        if (note.B > 0 && _order is { Step.Action: PatternAction.Lab })
        {
            SayLocked(string.Create(CultureInfo.InvariantCulture, $"Set {note.A}."));
        }
    }

    /// <summary>
    /// The robot said that one of the algorithm's numbers changed (note 28: the lab's tuning kept a value, or a frame 68 was taken): held for the runs
    /// to come. Anything outside the four numbers and the bound is not kept, so that it can never be sent.
    /// </summary>
    private void LabTunedLocked(FastNoteFrame note)
    {
        if (note.A < 0 || note.A >= _labTuned.Length || note.B < UnicycleFrameCodec.NumberLeast || note.B > UnicycleFrameCodec.NumberMost)
        {
            return;
        }

        _labTuned[note.A] = note.B;
    }

    /// <summary>The sets of the standing wheel's hold the firmware read in this connection has: seven from 3.5.0 on (6: arcs under the law), six in 3.4.0 (5: it rides), five from 3.3.0 on (4: the algorithm that always answers), four in 3.2.0 (0 and 1 the old law, 2 and 3 the algorithm), seven before.</summary>
    private int HoldSetsLocked => _firmware is not { Version: >= UnicycleFirmware.FirstWithAlgorithm and var version } ? 7
        : version >= UnicycleFirmware.FirstWithMap ? UnicycleFrameCodec.HoldSets : version >= UnicycleFirmware.FirstWithSilk ? 11 : version >= UnicycleFirmware.FirstWithLean ? 10 : version >= UnicycleFirmware.FirstWithRoom ? 8 : version >= UnicycleFirmware.FirstWithArcLaw ? 7 : version >= UnicycleFirmware.FirstThatRides ? 6 : version >= UnicycleFirmware.FirstThatAnswers ? 5 : 4;

    /// <summary>What a dial's step tells: its own value, or for a side of the landing told with 0 (3.9.1) the safe zone's, in steps of 5 cm, as wide as the step says.</summary>
    private int DialValueLocked(PatternStep step) =>
        SideOfLanding(step) is { } side && (step.Amount & 0xFF) == 0 ? (_zone.Of((ZoneSide)(side - UnicycleFrameCodec.DialAhead)) + step.Wider) / 5 : step.Amount & 0xFF;

    /// <summary>3.7.0 has the sets 0, 1, 5, 7 and 8: a pattern made for an older firmware that asks for one of the others gets its nearest that stays.</summary>
    private int SetLocked(int set) => _firmware is { Version: var version } ? UnicycleFirmware.SetFor(version, set) : set;

    /// <summary>The robot said which set its lab keeps: held for the runs to come, and said aloud.</summary>
    private void LabKeptLocked(FastNoteFrame note)
    {
        if (note.A < 0 || note.A >= HoldSetsLocked)
        {
            SayLocked("The lab ended before it could choose.");
            return;
        }

        _labKept = note.A;
        SayLocked(string.Create(CultureInfo.InvariantCulture, $"The lab keeps set {note.A}."));
    }
}
