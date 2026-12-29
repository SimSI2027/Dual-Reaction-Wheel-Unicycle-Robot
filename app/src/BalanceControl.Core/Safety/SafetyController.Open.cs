using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The project's open firmware 2.x (owner's work order 2026-12-16). Everything here needs two things: the operator
/// switched its support on (Settings, Experimental; off by default), and the robot showed a 2.x version on its
/// fourth page in this connection. A robot with any other firmware never gets one of these frames.
/// <list type="bullet">
/// <item><b>pages 5 and 6</b>: all flags, and the two values of the drive belt; read lying still, after the four pages;</item>
/// <item><b>the drive belt</b>: one value at a time, within the firmware's own bounds, RAM only. Only disarmed, lying
/// still, and only while page 6 is shown: the frame changes the page that is shown. Read back; if it was not
/// taken nothing more is sent. Saving (command 30) is not among the app's frames;</item>
/// <item><b>turns by angle</b>: six fixed ones, only in a supervised run with the stick released, and only if they fit in
/// what is left of the run. Any direction, a stop or the end of the run ends the turn. Every limit of a run applies.</item>
/// </list>
/// The firmware updater (command 50) writes flash: the app has no frame for it.
/// </summary>
public sealed partial class SafetyController
{
    private const string PatternTurns = "The test pattern turns it by itself.";
    private const string OpenSupportOff = "The support for open firmware 2.x is switched off (Settings, Experimental).";

    /// <summary>The flags page must show within this time after it was asked for, and the turn begin after its frame.</summary>
    private static readonly TimeSpan TurnAnswer = TimeSpan.FromSeconds(2);

    /// <summary>An older refusal may still show for a moment; the flag clears when the turn is taken.</summary>
    private static readonly TimeSpan TurnRefusal = TimeSpan.FromSeconds(1);

    /// <summary>
    /// A firmware on trial confirms itself after 30 s and then restarts once. Asked again only after that, so that the question does not
    /// meet the restart; while it stays on trial, again after as long.
    /// </summary>
    internal static readonly TimeSpan TrialReadAgain = TimeSpan.FromSeconds(45);

    private bool _openFirmware;
    private long? _trialReadAt; // when it last said that it is on trial
    private bool _trialUnread; // it did not answer when asked again: no more questions in this connection
    private (BeltValue Which, int Value)? _beltWanted;
    private (int Tenths, TurnStage Stage, long At, long Line)? _turn;
    private string? _turnNote;

    private enum TurnStage
    {
        /// <summary>Asked for; page 5 comes first, because it alone tells whether the turn was taken.</summary>
        Asked,

        /// <summary>Page 5 is on its way.</summary>
        Flags,

        /// <summary>The turn was sent.</summary>
        Sent,

        /// <summary>The robot reports that it turns.</summary>
        Turning,

        /// <summary>The operator ends it.</summary>
        Ending,
    }

    /// <summary>
    /// Uses the commands of the open firmware 2.x, or not. When it changes, the robot's pages are read again. Refused while
    /// armed.
    /// </summary>
    public bool SetOpenFirmware(bool on)
    {
        var accepted = false;
        Run(_ =>
        {
            accepted = on == _openFirmware || !_armed;
            if (!accepted || on == _openFirmware)
            {
                return;
            }

            _openFirmware = on;
            _beltWanted = null;
            _journal.Add(EventCategory.Safety, on ? EventSeverity.Warning : EventSeverity.Info, on ? "Open firmware 2.x: support ON" : "Open firmware 2.x: support off");
            if (_firmware is not { IsOpen: true } open)
            {
                return;
            }

            _firmware = open.WithoutCommands();
            _telemetry.Firmware = _firmware;
            if (_link is not null && _gainsState is GainsState.Done or GainsState.Custom)
            {
                RestartRoundLocked(RoundPurpose.Settings);
            }
        });
        return accepted;
    }

    // ---- pages 5 and 6 ---------------------------------------------------------------------------

    /// <summary>Why a value of the drive belt would not be set right now; null when it would be.</summary>
    public string? WhyNoBelt()
    {
        var snapshot = _telemetry.Snapshot();
        lock (_gate)
        {
            return BeltGateLocked(snapshot);
        }
    }

    /// <summary>Sets one value of the drive belt, in RAM, and reads it back.</summary>
    public ArmResult RequestBelt(BeltValue which, int value, string source)
    {
        var result = new ArmResult(true, "Setting it. Leave the robot lying for a moment.");
        var snapshot = _telemetry.Snapshot();
        Run(_ =>
        {
            var why = BeltGateLocked(snapshot);
            if (why is null && !BeltSettings.Allowed(which, value))
            {
                var (min, max) = BeltSettings.Bounds(which);
                why = string.Create(CultureInfo.CurrentCulture, $"Only {min} to {max} is allowed.");
            }

            if (why is null && _firmware!.Belt?[which] == value)
            {
                why = "The robot uses this value already.";
            }

            if (why is not null)
            {
                result = new ArmResult(false, why);
                return;
            }

            _beltWanted = (which, value);
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Drive belt value asked for",
                string.Create(CultureInfo.InvariantCulture, $"{which} {_firmware!.Belt?[which]} -> {value}; {source}; RAM only"));
            RestartRoundLocked(RoundPurpose.Belt);
        });
        return result;
    }

    private string? BeltGateLocked(TelemetrySnapshot snapshot) =>
        _firmware is not { IsOpen: true } ? "Only open firmware 2.x has these settings."
        : !_openFirmware ? OpenSupportOff
        : _gainsState is not (GainsState.Done or GainsState.Custom) ? "Wait until the settings were read."
        : _firmware is not { OpenCommands: true } ? "This firmware version is newer than the app knows."
        : !GainsMaySendLocked(snapshot) ? "Disarm and lay it down with its wheels still first."
        : null;

    /// <summary>After the four pages: the next frame of the round for an open firmware, or null when it is finished.</summary>
    private (DriveCommand Command, string Why, TuningSnapshot? Want, RoundStep Step)? NextExtraLocked(IDeviceProfile profile, TuningSnapshot shown)
    {
        if (_openFirmware && _firmware is { OpenCommands: true })
        {
            if (!_flagsRead)
            {
                return (DriveCommand.ShowFlags, "settings: all flags", null, RoundStep.Flags);
            }

            if (!_beltRead)
            {
                return (DriveCommand.ShowBelt, "settings: drive belt", null, RoundStep.Belt);
            }

            if (_beltWanted is { } wanted && profile.ReadBelt(shown) is { } belt)
            {
                if (belt[wanted.Which] != wanted.Value)
                {
                    var after = belt.With(wanted.Which, wanted.Value);
                    return (DriveCommand.SetBelt(wanted.Which, wanted.Value), $"drive belt: {wanted.Which}",
                        UnicycleFirmware.BeltPageOf(after), RoundStep.SetBelt);
                }

                _beltWanted = null;
            }
        }

        return profile.ReadAllFlags(shown) is not null || profile.ReadBelt(shown) is not null
            ? (DriveCommand.NextPage, "settings: back to page 1", null, RoundStep.Page)
            : null;
    }

    private void NoteExtraLocked(IDeviceProfile profile, RoundStep step, TuningSnapshot before, TuningSnapshot shown)
    {
        if (step == RoundStep.Flags)
        {
            _flagsRead = true;
            NoteFlagsLocked(profile, profile.ReadAllFlags(shown));
            return;
        }

        _beltRead = true;
        if (profile.ReadBelt(shown) is not { } belt || _firmware is not { } info)
        {
            return;
        }

        _firmware = info with { Belt = belt };
        _telemetry.Firmware = _firmware;
        if (step == RoundStep.SetBelt)
        {
            _beltWanted = null;
            _journal.Add(EventCategory.State, EventSeverity.Info, "Drive belt value read back", $"{before} -> {shown}; RAM only, gone at switch-off");
            RaiseAlertLocked(AlertLevel.Info, "Drive belt value set",
                string.Create(CultureInfo.CurrentCulture, $"The robot now uses a slack of {belt.Slack / 10.0:0.0} counts and a largest change of {belt.MaxChange}. This lasts until it is switched off."));
        }
    }

    private void NoteFlagsLocked(IDeviceProfile profile, int? flags)
    {
        if (flags is not { } all || _firmware is not { } info)
        {
            return;
        }

        var before = info.AllFlags;
        _firmware = info with { AllFlags = all, FlagTexts = profile.DescribeFlags(all) };
        _telemetry.Firmware = _firmware;
        _trialReadAt = _firmware.OnTrial == true ? _time.GetTimestamp() : null;
        if (before == all)
        {
            return;
        }

        _journal.Add(EventCategory.State, EventSeverity.Info, "Firmware flags", string.Create(CultureInfo.InvariantCulture, $"{all}: {string.Join(", ", _firmware.FlagTexts)}"));
        if (info.OnTrial == true && _firmware.OnTrial == false)
        {
            _journal.Add(EventCategory.State, EventSeverity.Info, "The firmware has confirmed itself", $"{_firmware.Name}: the trial is over");
            ScaleForgottenLocked(); // it restarted once, with the link held
        }

        var raised = all & ~(before ?? 0);
        const int hardware = UnicycleFirmware.FlagHardwareFault | UnicycleFirmware.FlagInternalClock;
        if ((raised & hardware) != 0)
        {
            RaiseAlertLocked(AlertLevel.Warning, "The robot reports a hardware fault",
                $"It says: {string.Join("; ", profile.DescribeFlags(raised & hardware))}. Switch it off and look for the cause before the next start.");
        }
        else if ((raised & UnicycleFirmware.FlagWentBack) != 0)
        {
            RaiseAlertLocked(AlertLevel.Warning, "The robot went back to its previous firmware",
                $"The last update did not confirm itself. It now runs {_firmware.VersionText}.");
        }
    }

    /// <summary>On trial, lying still and disarmed, long enough after the last answer: ask page 5 again, and nothing else.</summary>
    private void ConsiderTrialReadLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_openFirmware && _gainsState == GainsState.Done && _firmware is { OpenCommands: true, OnTrial: true }
            && _trialReadAt is { } read && _time.GetElapsedTime(read, now) >= TrialReadAgain && GainsMaySendLocked(snapshot))
        {
            RestartRoundLocked(RoundPurpose.Trial);
        }
    }

    // ---- turns by angle -----------------------------------------------------------------------------

    /// <summary>
    /// Run time a turn needs. In simulation 360° take about a minute (the open firmware's docs); the margin is for the
    /// answer and for settling.
    /// </summary>
    public static TimeSpan TurnTime(int tenths) => TimeSpan.FromSeconds(3 + (Math.Abs(tenths) / 10.0 * 60 / 360));

    /// <summary>The turns by angle there are, in 0.1° (positive = left).</summary>
    public static IReadOnlyList<int> TurnAngles { get; } = [.. UnicycleFrameCodec.Turns];

    /// <summary>Why this turn would be refused right now; null when it would be sent.</summary>
    public string? WhyNoTurn(int tenths)
    {
        var snapshot = _telemetry.Snapshot();
        lock (_gate)
        {
            return _turn is not null ? "A turn is under way." : _patternStep is not null ? PatternTurns : TurnGateLocked(tenths, _time.GetTimestamp(), snapshot);
        }
    }

    /// <summary>Asks an open firmware to turn by an angle (0.1°, positive = left) on the spot.</summary>
    public ArmResult RequestTurn(int tenths, string source)
    {
        var result = new ArmResult(true, "Turning.");
        var snapshot = _telemetry.Snapshot();
        Run(now =>
        {
            if ((_turn is not null ? "A turn is under way." : _patternStep is not null ? PatternTurns : TurnGateLocked(tenths, now, snapshot)) is { } why)
            {
                result = new ArmResult(false, why);
                return;
            }

            _turn = (tenths, TurnStage.Asked, now, snapshot.FastCount);
            (_turnFrom, _rest) = (snapshot.Heading, null);
            _turnNote = null;
            _activeAt = now;
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Turn by angle asked for",
                string.Create(CultureInfo.InvariantCulture, $"{tenths / 10.0:0.0}° ({source})"));
        });
        return result;
    }

    /// <summary>Ends a turn by angle where the body is now. The robot keeps balancing.</summary>
    public void EndTurn(string source)
    {
        Run(now =>
        {
            if (_turn is not { } turn || turn.Stage == TurnStage.Ending)
            {
                return;
            }

            _journal.Add(EventCategory.State, EventSeverity.Info, "Turn ended by the operator", source);
            if (turn.Stage is TurnStage.Asked or TurnStage.Flags)
            {
                FinishTurnLocked("The turn was not sent.", TurnEnd.Ended);
                return;
            }

            _turn = turn with { Stage = TurnStage.Ending, At = now };
        });
    }

    /// <summary>The robot may be turning: the reaction wheels' limit for turns applies.</summary>
    private bool TurningLocked() => _turn is { Stage: TurnStage.Sent or TurnStage.Turning or TurnStage.Ending };

    private string? TurnGateLocked(int tenths, long now, TelemetrySnapshot snapshot)
    {
        if (_gap is not null)
        {
            return "The link is lost. Wait until it is back.";
        }

        if (_firmware is not { IsOpen: true })
        {
            return "Only open firmware 2.x can turn by an angle.";
        }

        if (!_openFirmware)
        {
            return OpenSupportOff;
        }

        if (_firmware is not { OpenCommands: true })
        {
            return "This firmware version is newer than the app knows.";
        }

        // Half and full turns are a flight pattern's alone (the owner's order F11).
        if (!UnicycleFrameCodec.Turns.Contains(tenths) && !(_patternStep is not null && UnicycleFrameCodec.PatternTurns.Contains(tenths))
            && !(AligningLocked && UnicycleFrameCodec.AlignTurns.Contains(tenths)))
        {
            return "The app does not offer this angle.";
        }

        if (_link?.Profile.Balance is not { } rules || !_armed || !_running || !_supervised)
        {
            return "Only while it balances in a supervised run.";
        }

        if (_calibratingSince is not null || _calibrateRequested is not null)
        {
            return "Wait until the calibration is over.";
        }

        if (_time.GetElapsedTime(_runStartedAt, now) < rules.SettleBeforeMove)
        {
            return "Wait until it has balanced for a moment.";
        }

        if (!_intent.IsNeutral || _inputLocked)
        {
            return "Release all direction keys first.";
        }

        if (!snapshot.IsLive || snapshot.WheelPeak is not { } peak || (peak >= TurnCalmWheelLocked && _firmware is not { Version: >= UnicycleFirmware.FirstThatAnswers }))
        {
            return $"The reaction wheels must be calm first (below {TurnCalmWheelLocked}).";
        }

        var needed = TurnTime(tenths);
        return RunRemainingLocked() < needed
            ? string.Create(CultureInfo.CurrentCulture, $"Too little run time left: this turn takes about {needed.TotalSeconds:0} seconds.")
            : null;
    }

    /// <summary>How the last turn by angle ended; the test pattern counts a step only for a turn the robot made.</summary>
    private enum TurnEnd
    {
        /// <summary>The robot turned and reported the end of it.</summary>
        Made,

        /// <summary>No turn frame went out: the app's own gate was shut, or the robot did not show its flags.</summary>
        NotSent,

        /// <summary>The frame went out and the robot refused it or did not begin.</summary>
        NotTaken,

        /// <summary>Ended on the way, by the operator or by a direction.</summary>
        Ended,
    }

    private TurnEnd _turnEnd;

    private void FinishTurnLocked(string note, TurnEnd end, bool warn = false)
    {
        _turn = null;
        _turnEnd = end;
        _turnNote = note;
        _journal.Add(EventCategory.State, warn ? EventSeverity.Warning : EventSeverity.Info, "Turn by angle", note);
        if (warn)
        {
            RaiseAlertLocked(AlertLevel.Warning, "Turn by angle", note);
        }
    }

    /// <summary>
    /// In a run: page 5 first, then the turn, in place of one "released" each; then its flags tell whether the robot took it
    /// and when it is done. Nothing is sent twice.
    /// </summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateTurnLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (_turn is not { } turn)
        {
            return null;
        }

        if (!desired.IsNeutral)
        {
            FinishTurnLocked("A direction was pressed: the turn ended there.", TurnEnd.Ended);
            return null;
        }

        var flags = snapshot.Tuning is { } shown ? link.Profile.ReadAllFlags(shown) : null;
        var waited = _time.GetElapsedTime(turn.At, now);
        switch (turn.Stage)
        {
            case TurnStage.Asked when flags is null:
                // A second command 60 within a second would step the fast data (SafetyController.FastData.cs): the page is on its way.
                return FlagsAskedLatelyLocked(now) ? null : SendTurnLocked(link, DriveCommand.ShowFlags, "turn: show its flags", TurnStage.Flags, now, snapshot);

            case TurnStage.Asked or TurnStage.Flags when flags is not null:
                if (TurnGateLocked(turn.Tenths, now, snapshot) is { } why)
                {
                    FinishTurnLocked($"Not sent: {why}", TurnEnd.NotSent, warn: !_patternTurnAsked); // the test pattern asks again by itself
                    return null;
                }

                return SendTurnLocked(link, DriveCommand.TurnBy(turn.Tenths), "turn by angle", TurnStage.Sent, now, snapshot);

            case TurnStage.Flags when waited > TurnAnswer:
                FinishTurnLocked("Not sent: the robot did not show its flags.", TurnEnd.NotSent, warn: true);
                return null;

            case TurnStage.Sent:
                // The line under way when the frame went out still has the old flags.
                var answer = snapshot.FastCount > turn.Line + 1 ? flags ?? 0 : 0;
                if ((answer & UnicycleFirmware.FlagTurning) != 0)
                {
                    _turn = turn with { Stage = TurnStage.Turning, At = now };
                }
                else if ((answer & UnicycleFirmware.FlagRefused) != 0 && waited > TurnRefusal)
                {
                    FinishTurnLocked("The robot refused the turn.", TurnEnd.NotTaken, warn: true);
                }
                else if (waited > TurnAnswer)
                {
                    FinishTurnLocked("The robot did not begin the turn.", TurnEnd.NotTaken, warn: true);
                }

                return null;

            case TurnStage.Turning when flags is { } seen && (seen & UnicycleFirmware.FlagTurning) == 0:
                FinishTurnLocked(string.Create(CultureInfo.CurrentCulture, $"The turn is over after {waited.TotalSeconds:0.0} s."), TurnEnd.Made);
                return null;

            case TurnStage.Ending:
                var send = PrepareLocked(link, DriveCommand.EndTurn, "end the turn", now, snapshot);
                if (send is not null)
                {
                    FinishTurnLocked("Ended where it was.", TurnEnd.Ended);
                }

                return send;

            default:
                return null;
        }
    }

    private (IBikeLink Link, DriveFrame Frame, string Reason)? SendTurnLocked(
        IBikeLink link, DriveCommand command, string reason, TurnStage next, long now, TelemetrySnapshot snapshot)
    {
        var send = PrepareLocked(link, command, reason, now, snapshot);
        if (send is not null && _turn is { } turn)
        {
            _turn = turn with { Stage = next, At = now, Line = snapshot.FastCount };
        }

        return send;
    }
}
