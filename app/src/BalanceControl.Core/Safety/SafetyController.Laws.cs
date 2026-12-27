using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// What the open firmware 2.3.0 added (owner's order F7, 2026-12-23, with his approval of three things for the app). All of it needs what
/// every command of the open firmware needs: its support switched on, and a version read in this connection, here 2.3.0 or later.
/// <list type="bullet">
/// <item><b>The black box</b>: one command that only reads. After each run, once the robot lies still with its motors off and its pages were
/// read, the app asks for what the firmware recorded of that run at 200 a second. The frames go into the recording as they come. Asked at
/// most <see cref="BoxAsksMost"/> times a run; a new run ends a fetch in the robot, and what was not fetched by then is gone.</item>
/// <item><b>The choice of a law</b>: which of its turning and driving laws the firmware uses, in its RAM. Only a test pattern asks for it,
/// in a supervised run, in place of a "released", while the robot stands between moves. The firmware refuses it during a move, and tells
/// what it uses now in its fast data.</item>
/// <item><b>Roam</b>: a step of a test pattern made of the commands the app has anyway: the stick forward until the firmware reports that
/// the drive ended by itself (a wall felt, or the time of a leg is over), released, a turn by 90° left, and again. Legs are long and short
/// in turn: the floor is long ahead and back and short to the sides.</item>
/// </list>
/// Nothing here changes a stop: Space, the dead-man, the lean and wheel limits and the run's time limit hold as in any run.
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>The first frame of a black box must arrive this long after it was asked for.</summary>
    internal static readonly TimeSpan BoxAnswer = TimeSpan.FromSeconds(3);

    /// <summary>A fetch under way that sends nothing for this long has broken off.</summary>
    internal static readonly TimeSpan BoxQuiet = TimeSpan.FromSeconds(3);

    /// <summary>How often a black box is asked for after one run.</summary>
    internal const int BoxAsksMost = 2;

    /// <summary>The firmware tells within this time which laws it uses (in its fast data); then it is asked again.</summary>
    internal static readonly TimeSpan LawAnswer = TimeSpan.FromSeconds(1.2);

    /// <summary>How often one choice of laws is sent.</summary>
    internal const int LawSendsMost = 3;

    /// <summary>A leg of roam along the floor, and one across it.</summary>
    internal static readonly TimeSpan RoamLong = TimeSpan.FromSeconds(5); // 8 went 1.8 m, and back into the wall behind the start (flight 2)

    internal static readonly TimeSpan RoamShort = TimeSpan.FromSeconds(2.5);

    /// <summary>After a leg the stick is released for this long before the turn: the firmware rolls back from a wall and stands.</summary>
    internal static readonly TimeSpan RoamSettle = TimeSpan.FromSeconds(2.5);

    /// <summary>After the turn, before the next leg.</summary>
    internal static readonly TimeSpan RoamRest = TimeSpan.FromSeconds(1.5);

    /// <summary>Turns of roam that the robot did not make, one after the other, before the pattern gives up.</summary>
    internal const int RoamTriesMost = 3;

    /// <summary>
    /// With a turning law that pays a turn from where the reaction wheels are (2.3.0, laws 1 to 3), a turn may be asked for with the wheels
    /// this fast: a drive leaves them wound for the turn that follows. The firmware winds up by itself what is missing.
    /// </summary>
    internal const int TurnCalmWheelLaws = 80; // 2.9.2 on: 100, with the firmware's stops 20 higher (FirmwareInfo.WheelRoom)

    private enum BoxStage
    {
        None,
        Wanted,
        Asked,
        Arriving,
        Stored,
    }

    private enum RoamStage
    {
        Leg,
        Settle,
        Turn,
        Rest,
    }

    private BoxStage _box;
    private long _boxAt;
    private int _boxAsks;
    private long _boxFrames; // of the connection, when it was asked for or last looked at
    private long _boxFetches;
    private long _boxFirstFrames; // when this fetch was asked for
    private string? _boxNote;
    private (int Wanted, int Sends, long At, long Notes)? _law;
    private int _lawInUse; // as far as this connection knows: the turning law times 16 plus the driving law
    private bool _patternFlagsWanted;
    private long _patternNotes;
    private (RoamStage Stage, long At, int Legs, int Tries)? _roam;

    private bool LawsLocked => _openFirmware && _firmware is { OpenCommands: true, Laws: true };

    /// <summary>The reaction wheel speed below which a turn by angle may be asked for.</summary>
    private int TurnCalmWheelLocked => LawsLocked && ((_lawInUse >> 4) != 0 || _firmware is { WaitsToStart: true }) ? TurnCalmWheelLaws + (_firmware?.WheelRoom ?? 0) : CalibrationCalmWheel; // 2.4.0: every law keeps its wheels

    /// <summary>
    /// A direction with a turn in it that the firmware itself drives as a curve (2.3.0, driving laws 1 to 3): it decides how far its
    /// reaction wheels go, and the app's rule that releases a held turn after 0.6 s does not apply.
    /// </summary>
    private bool CurveLocked(DriveCommand desired) => LawsLocked && (_lawInUse & 15) != 0 && desired is { Speed: not 0, Steering: not 0 };

    private void ResetLawsLocked()
    {
        // 2.4.0 keeps its black box until the next run begins, and gives it slot by slot: a fetch that the link broke goes on in the next connection.
        var goesOn = _boxPlan is not null && _box is BoxStage.Wanted or BoxStage.Asked or BoxStage.Arriving;
        (_box, _boxAsks, _boxNote, _law, _lawInUse, _patternFlagsWanted, _roam) = (goesOn ? BoxStage.Wanted : BoxStage.None, goesOn ? _boxAsks : 0, null, null, 0, false, null);
        _boxPlan = goesOn ? _boxPlan : null;
    }

    // ---- the black box ---------------------------------------------------------------------------

    /// <summary>With every end of a run.</summary>
    private void WantBoxLocked()
    {
        (_box, _boxAsks, _boxNote) = (LawsLocked ? BoxStage.Wanted : BoxStage.None, 0, null);
        _boxPlan = null;
        if (LawsLocked && _firmware is { WaitsToStart: true })
        {
            // Slot by slot, what matters first. After a pattern played to its end the last three seconds are the robot standing before a stop
            // that was asked for: slot 0 comes last (flight 3 has a figure for them; 13 s of the fetch). After any other end it is fetched first.
            _boxPlan = _endedEvent is { Planned: true } ? [2, 3, 4, 5, 1, 0] : [0, 1, 2, 3, 4, 5];
            (_boxHave, _boxSlotAsks) = (0, 0);
            _telemetry.ForgetBox();
        }
    }

    /// <summary>How often the slots of one black box are asked for in all, and one slot in a row.</summary>
    internal const int SlotAsksMost = 14;

    internal const int SlotAsksInARow = 3;

    private int[]? _boxPlan;   // 2.4.0: the slots still wanted, in this order
    private int _boxHave;      // one bit per slot that came whole
    private int _boxSlotAsks;  // for the slot now wanted
    private long _boxEnds;

    /// <summary>The slot to ask for next; null: every wanted slot is here.</summary>
    private int? NextSlotLocked() => _boxPlan?.Cast<int?>().FirstOrDefault(s => (_boxHave & (1 << s!.Value)) == 0);

    /// <summary>Open firmware 2.4.0: the black box slot by slot. A slot that did not come whole is asked for again; then "I hold it".</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateSlotsLocked(IBikeLink link, long now, TelemetrySnapshot snapshot)
    {
        var (frames, ends) = (snapshot.Box?.Frames ?? 0, snapshot.Box?.Ends ?? 0);
        _boxHave |= snapshot.Box?.Whole ?? 0;
        switch (_box)
        {
            case BoxStage.Wanted:
                if (_gainsState is not (GainsState.Done or GainsState.Custom) || !GainsMaySendLocked(snapshot))
                {
                    return null; // first why the run ended; and only to a robot that lies still
                }

                if (NextSlotLocked() is not { } slot)
                {
                    var held = PrepareLocked(link, DriveCommand.BoxFetched, "black box: all of it is here", now, snapshot);
                    if (held is not null)
                    {
                        _box = BoxStage.Stored;
                        _boxNote = string.Create(CultureInfo.CurrentCulture, $"Black box stored with the recording: {_boxPlan!.Length} slots, whole.");
                        _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "Black box stored with the recording",
                            string.Create(CultureInfo.InvariantCulture, $"slots {string.Join(", ", _boxPlan)}, each whole; asked {_boxAsks} times"));
                    }

                    return held;
                }

                if (_boxAsks >= SlotAsksMost || _boxSlotAsks >= SlotAsksInARow)
                {
                    _box = BoxStage.None;
                    _boxNote = string.Create(CultureInfo.CurrentCulture, $"The black box did not come whole: slot {slot} is missing. What came is in the recording.");
                    _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, "Black box: not whole", _boxNote);
                    return null;
                }

                var send = PrepareLocked(link, DriveCommand.FetchSlot(slot), "black box: fetch a slot", now, snapshot);
                if (send is not null)
                {
                    (_box, _boxAt, _boxFrames, _boxEnds) = (BoxStage.Asked, now, frames, ends);
                    _boxAsked = slot;
                    _boxAsks++;
                    _boxSlotAsks++;
                }

                return send;

            case BoxStage.Asked when frames > _boxFrames:
                (_box, _boxAt, _boxFrames) = (BoxStage.Arriving, now, frames);
                return null;

            case BoxStage.Arriving when ends > _boxEnds:
                if ((_boxHave & (1 << _boxAsked)) != 0)
                {
                    _boxSlotAsks = 0; // it came whole: the next one
                }

                _box = BoxStage.Wanted; // the next slot, or this one again
                return null;

            case BoxStage.Arriving when frames != _boxFrames:
                (_boxAt, _boxFrames) = (now, frames);
                return null;

            case BoxStage.Asked or BoxStage.Arriving when _time.GetElapsedTime(_boxAt, now) > BoxQuiet:
                _box = BoxStage.Wanted;
                _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "Black box: a slot is asked for again", "it broke off on the way");
                return null;

            default:
                return null;
        }
    }

    private int _boxAsked;

    /// <summary>How often the released stick goes out while a black box arrives: the robot ends a fetch after 3.0 s without a frame, and the link is full then, so no oftener than needed.</summary>
    internal static readonly TimeSpan BoxKeep = TimeSpan.FromSeconds(2);

    /// <summary>Disarmed, with nothing else to send.</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateBoxLocked(IBikeLink link, long now, TelemetrySnapshot snapshot)
    {
        if (_box is BoxStage.None or BoxStage.Stored)
        {
            return null;
        }

        if (!LawsLocked)
        {
            if (_boxPlan is null || _firmware is not null)
            {
                _box = BoxStage.None; // not for this firmware. (A fetch that goes on after a lost link waits until the firmware is read again.)
            }

            return null;
        }

        // The robot ends a fetch 3 s after the last frame it got (as it ends its fast data), and disarmed the app sends nothing else: every box of
        // flight 1 broke off after 3 s (2026-12-24). The released stick, which may be sent at any time, keeps the link for as long as a fetch runs.
        if (_box is BoxStage.Asked or BoxStage.Arriving && _time.GetElapsedTime(_lastSendStart, now) >= BoxKeep
            && PrepareLocked(link, DriveCommand.Neutral, "black box: keep the link", now, snapshot) is { } keep)
        {
            return keep;
        }

        if (_boxPlan is not null)
        {
            return EvaluateSlotsLocked(link, now, snapshot);
        }

        var (frames, fetches) = (snapshot.Box?.Frames ?? 0, snapshot.Box?.Fetches ?? 0);
        switch (_box)
        {
            case BoxStage.Wanted:
                if (_gainsState is not (GainsState.Done or GainsState.Custom) || !GainsMaySendLocked(snapshot))
                {
                    return null; // first why the run ended; and only to a robot that lies still
                }

                var send = PrepareLocked(link, DriveCommand.FetchBox, "black box: fetch it", now, snapshot);
                if (send is not null)
                {
                    (_box, _boxAt, _boxFrames, _boxFetches, _boxFirstFrames) = (BoxStage.Asked, now, frames, fetches, frames);
                    _boxAsks++;
                }

                return send;

            case BoxStage.Asked when frames > _boxFrames:
                (_box, _boxAt, _boxFrames) = (BoxStage.Arriving, now, frames);
                _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "The black box arrives", "what the robot recorded of the run, 200 times a second");
                return null;

            case BoxStage.Asked when _time.GetElapsedTime(_boxAt, now) > BoxAnswer:
                BoxBrokeOffLocked("The robot did not send its black box.");
                return null;

            case BoxStage.Arriving when fetches > _boxFetches:
                _box = BoxStage.Stored;
                _boxNote = string.Create(CultureInfo.CurrentCulture, $"Black box stored with the recording: {snapshot.Box?.Records ?? 0} records ({(snapshot.Box?.Records ?? 0) / 200.0:0} s at 200 a second).");
                _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "Black box stored with the recording",
                    string.Create(CultureInfo.InvariantCulture, $"{snapshot.Box?.Records ?? 0} records in {frames - _boxFirstFrames} frames"));
                return null;

            case BoxStage.Arriving when frames != _boxFrames:
                (_boxAt, _boxFrames) = (now, frames);
                return null;

            case BoxStage.Arriving when _time.GetElapsedTime(_boxAt, now) > BoxQuiet:
                BoxBrokeOffLocked("The black box broke off on the way.");
                return null;

            default:
                return null;
        }
    }

    private void BoxBrokeOffLocked(string what)
    {
        if (_boxAsks < BoxAsksMost)
        {
            _box = BoxStage.Wanted;
            _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "Black box: asked for again", what);
            return;
        }

        _box = BoxStage.None;
        _boxNote = $"{what} What it had already sent is in the recording.";
        _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, "Black box: not whole", _boxNote);
    }

    private string? BoxNoteLocked(TelemetrySnapshot snapshot) => _armed ? null : _box switch
    {
        BoxStage.Wanted => "The black box of this run is fetched once the robot lies still.",
        BoxStage.Asked => "Asking for the black box.",
        BoxStage.Asked or BoxStage.Arriving when _boxPlan is { } plan => string.Create(CultureInfo.CurrentCulture, $"Fetching the black box: slot {plan.Count(s => (_boxHave & (1 << s)) != 0) + 1} of {plan.Length}."),
        BoxStage.Arriving => string.Create(CultureInfo.CurrentCulture, $"Fetching the black box: {(snapshot.Box?.Frames ?? 0) - _boxFirstFrames} frames so far (about a minute in all). A new start ends it."),
        _ => _boxNote,
    };

    // ---- the choice of laws ------------------------------------------------------------------------

    /// <summary>
    /// The names the plans use for the laws of 2.5.0 (docs/firmware/CONTROL.md). Flight 2 chose: the soft turn is the standard (law 0) and the
    /// brisk one is kept beside it (law 1; 2 and 3 are the same); the rolling one is gone. (2.4.0 had: kept; kept, rolling; kept, soft; kept, soft,
    /// rolling. 2.3.0: wound up, at once, rolling, kept; walk, stride, the two runs.)
    /// </summary>
    public static IReadOnlyList<string> TurnLaws { get; } = ["soft", "brisk", "brisk", "brisk"];

    public static IReadOnlyList<string> DriveLaws { get; } = ["walk", "dash", "run on its line", "run at its speed"];

    /// <summary>"turns at once, drives stride".</summary>
    public static string LawText(int laws) => (laws >> 4) < TurnLaws.Count && (laws & 15) < DriveLaws.Count
        ? $"turns {TurnLaws[laws >> 4]}, drives {DriveLaws[laws & 15]}" : "?";

    /// <summary>In a run, in place of a "released": the choice of laws a pattern asked for, and page 5 for a pattern that reads its flags.</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateLawLocked(IBikeLink link, long now, TelemetrySnapshot snapshot)
    {
        if (!LawsLocked || _patternStep is null)
        {
            (_law, _patternFlagsWanted) = (null, false);
            return null;
        }

        if (_patternFlagsWanted)
        {
            if (snapshot.Tuning is { } shown && link.Profile.ReadAllFlags(shown) is not null)
            {
                _patternFlagsWanted = false;
            }
            else
            {
                // A second command 60 within a second would step the fast data: the page waits its turn.
                return FlagsAskedLatelyLocked(now) ? null : PrepareLocked(link, DriveCommand.ShowFlags, "pattern: show its flags", now, snapshot);
            }
        }

        if (_law is not { } law)
        {
            return null;
        }

        if (law.Sends > 0)
        {
            var told = snapshot.NoteCount > law.Notes && snapshot.Note is { What: FastNoteFrame.LawsChosen } note && ((note.TurnLaw << 4) | note.DriveLaw) == law.Wanted;
            if (told)
            {
                (_law, _lawInUse) = (null, law.Wanted);
                _journal.Add(EventCategory.State, EventSeverity.Info, "Laws chosen", $"{LawText(law.Wanted)}; the robot confirms it");
                return null;
            }

            if (_time.GetElapsedTime(law.At, now) < LawAnswer)
            {
                return null;
            }

            if (law.Sends >= LawSendsMost)
            {
                (_law, _lawInUse) = (null, law.Wanted);
                _journal.Add(EventCategory.State, EventSeverity.Warning, "Laws chosen: not confirmed",
                    $"{LawText(law.Wanted)} was sent {law.Sends} times; the robot confirms it in its fast data only. Its black box says which laws it used.");
                return null;
            }
        }

        var send = PrepareLocked(link, DriveCommand.Law(law.Wanted >> 4, law.Wanted & 15), $"choose the laws: {LawText(law.Wanted)}", now, snapshot);
        if (send is not null)
        {
            _law = law with { Sends = law.Sends + 1, At = now, Notes = snapshot.NoteCount };
        }

        return send;
    }

    /// <summary>The firmware reports that the drive ended by itself: a wall, or its reaction wheels used up (2.3.0).</summary>
    private bool DriveEndedLocked(TelemetrySnapshot snapshot) =>
        LawsLocked
        && ((snapshot.Tuning is { } shown && snapshot.Profile.ReadAllFlags(shown) is { } flags && (flags & UnicycleFirmware.FlagBumped) != 0)
            || (snapshot.NoteCount > _patternNotes && snapshot.Note is { What: FastNoteFrame.WallFelt or FastNoteFrame.RolledBack or FastNoteFrame.WheelsSpent }));

    // ---- roam ----------------------------------------------------------------------------------------

    /// <summary>One look at a step of roam: what the stick does now. It may end the run, as a turn of the pattern that is not made does.</summary>
    private DriveIntent RoamLocked(long now, TelemetrySnapshot snapshot)
    {
        var roam = _roam ?? (RoamStage.Leg, now, 0, 0);
        switch (roam.Stage)
        {
            case RoamStage.Leg:
                if (_lastSent is not { IsNeutral: false, NeedsOpenFirmware: false })
                {
                    roam = roam with { At = now }; // a leg's time counts from its first frame
                    _patternNotes = snapshot.NoteCount;
                }

                var ended = DriveEndedLocked(snapshot);
                if (!ended && _time.GetElapsedTime(roam.At, now) < (roam.Legs % 2 == 0 ? RoamLong : RoamShort))
                {
                    _roam = roam;
                    return new DriveIntent(1, 0);
                }

                _roam = (RoamStage.Settle, now, roam.Legs + 1, roam.Tries);
                _journal.Add(EventCategory.State, EventSeverity.Info, string.Create(CultureInfo.InvariantCulture, $"Roam: leg {roam.Legs + 1} ended"),
                    ended ? "the robot ended it by itself: a wall felt, or its reaction wheels used up" : "its time was over");
                return DriveIntent.None;

            case RoamStage.Settle:
                if (_time.GetElapsedTime(roam.At, now) >= RoamSettle && !DriveEndedLocked(snapshot)
                    && RunRemainingLocked() >= TurnTime(900) + RoamShort && TurnGateLocked(900, now, snapshot) is null)
                {
                    _patternTurnAsked = true;
                    _turn = (900, TurnStage.Asked, now, snapshot.FastCount);
                    _turnNote = null;
                    _roam = roam with { Stage = RoamStage.Turn, At = now };
                    _journal.Add(EventCategory.State, EventSeverity.Warning, "Turn by angle asked for", "90.0° (roam)");
                }

                _patternNotes = snapshot.NoteCount; // what was told about the leg before is read
                return DriveIntent.None;

            case RoamStage.Turn when _turn is null:
                _patternTurnAsked = false;
                if (_turnEnd == TurnEnd.Made)
                {
                    _roam = (RoamStage.Rest, now, roam.Legs, 0);
                }
                else if (_turnEnd != TurnEnd.NotSent && roam.Tries + 1 >= RoamTriesMost)
                {
                    LeavePatternLocked($"Roam: {RoamTriesMost} turns in a row were not made: {_turnNote} The run does not count.");
                    FinishRunLocked("test pattern stuck", AlertLevel.Warning, "A turn of roam was not made.");
                }
                else
                {
                    _roam = (RoamStage.Settle, now, roam.Legs, roam.Tries + (_turnEnd == TurnEnd.NotSent ? 0 : 1));
                }

                return DriveIntent.None;

            case RoamStage.Rest when _time.GetElapsedTime(roam.At, now) >= RoamRest:
                _roam = (RoamStage.Leg, now, roam.Legs, 0);
                return DriveIntent.None;

            default:
                _roam = roam;
                return DriveIntent.None;
        }
    }
}
