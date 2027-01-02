using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// Drive by distance (the owner's order F11, 2026-12-25; open firmware 2.7.0, firmware-spec PR-25): "forward 83 cm", and the robot drives along its
/// course and stops there by itself. Only a step of a flight pattern asks for it.
/// <list type="bullet">
/// <item>One frame, <see cref="DriveCommand.Distance"/>, in place of a "released", while the robot stands between two moves. Every stop holds; a direction key ends it.</item>
/// <item>Its flag (page 5) is up from the command until the robot stands at its end; it also says so with a note. The step is over when the flag is
/// out again: at its end, at a wall, or where something held it. The way that was driven is the robot's to tell, not the app's to judge.</item>
/// <item>A frame the robot did not take is sent again a few times; after that the app says so and goes on with the pattern.</item>
/// </list>
/// Also here: what an open firmware from 2.7.0 on tells by itself (a drive over, a touch from the side, what its filter learnt), in words.
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>The robot has stood this long before the next move is asked for, as in the model the runs were foretold with.</summary>
    internal static readonly TimeSpan BetweenMoves = TimeSpan.FromSeconds(0.2);

    /// <summary>So long after the frame its flag is waited for before the frame is sent again.</summary>
    internal static readonly TimeSpan DistanceAnswer = TimeSpan.FromSeconds(1);

    /// <summary>The firmware ends a drive after 30 s, and goes on up to four times after its reaction wheels were spent.</summary>
    internal static readonly TimeSpan DistanceMost = TimeSpan.FromSeconds(75);

    internal const int DistanceSendsMost = 5;

    private (int Quarters, int Sends, long At, long Since, long Drives, bool Seen)? _distance;
    private RobotNotes _toldBefore = TelemetryMonitor.NothingTold;
    private string? _toldText;

    private bool DrivesByDistanceLocked => _openFirmware && _firmware is { OpenCommands: true, DrivesByDistance: true };

    private bool _distanceAtOnce; // F32: the drive that stops the safe zone run ("too close") does not wait between two moves: the newest order wins in the firmware

    private void BeginDistanceLocked(int quarters, long now)
    {
        _distanceAtOnce = false;
        var snapshot = _telemetry.Snapshot();
        _distance = (quarters, 0, now, now, snapshot.Told.Drives, false);
        _driveFrom = snapshot.Home is { Ahead: { } ahead, Left: { } left, Course: { } course } ? (ahead, left, course) : null;
    }

    /// <summary>In a run, in place of a "released": the frame, and the wait for the end of the drive.</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateDistanceLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (_distance is not { } drive)
        {
            return null;
        }

        if (!_running || !DrivesByDistanceLocked || !desired.IsNeutral)
        {
            _distance = null; // a direction takes over: the firmware gives the robot to the stick at once
            return null;
        }

        int? flags = snapshot.Tuning is { } shown && link.Profile.ReadAllFlags(shown) is { } read ? read : null;
        var under = flags is { } f && (f & UnicycleFirmware.FlagHoming) != 0;
        var told = snapshot.Told.Drives > drive.Drives;
        if (drive.Sends > 0)
        {
            if (under && !drive.Seen)
            {
                _distance = drive = drive with { Seen = true };
            }

            if (flags is not null && !under && (drive.Seen || told))
            {
                _distance = null;
                return null;
            }

            if (_time.GetElapsedTime(drive.Since, now) > DistanceMost)
            {
                DistanceLeftLocked(string.Create(CultureInfo.CurrentCulture, $"The drive took longer than {DistanceMost.TotalSeconds:0} s: the pattern goes on."));
                return null;
            }

            if (drive.Seen || told || _time.GetElapsedTime(drive.At, now) < DistanceAnswer)
            {
                return null;
            }

            if (drive.Sends >= DistanceSendsMost)
            {
                DistanceLeftLocked($"The robot did not take the drive ({drive.Sends} times asked): the pattern goes on.");
                return null;
            }
        }

        if (flags is null)
        {
            // Page 5 shows whether it is under way. A second command 60 within a second would step the fast data: the page waits its turn.
            return FlagsAskedLatelyLocked(now) ? null : PrepareLocked(link, DriveCommand.ShowFlags, "drive by distance: show its flags", now, snapshot);
        }

        if (drive.Sends == 0 && !_distanceAtOnce && _time.GetElapsedTime(drive.Since, now) < BetweenMoves)
        {
            return null;
        }

        var send = PrepareLocked(link, DriveCommand.Distance(drive.Quarters), "drive by distance", now, snapshot);
        if (send is not null)
        {
            _distance = drive with { Sends = drive.Sends + 1, At = now };
            _distanceAtOnce = false;
        }

        return send;
    }

    private void DistanceLeftLocked(string why)
    {
        _distance = null;
        _journal.Add(EventCategory.State, EventSeverity.Warning, "Drive by distance", why);
    }

    /// <summary>What the robot told by itself since the last look, into the journal and onto the screen. No rule of the app acts on it.</summary>
    private void WatchToldLocked(TelemetrySnapshot snapshot)
    {
        var told = snapshot.Told;
        if (ReferenceEquals(told, _toldBefore))
        {
            return;
        }

        foreach (var (note, news) in new[]
        {
            (told.Learnt, told.Learnings > _toldBefore.Learnings),
            (told.Touch, told.Touches > _toldBefore.Touches),
            (told.Drive, told.Drives > _toldBefore.Drives),
            (told.LinkBack.Last, told.LinkBack.Count > _toldBefore.LinkBack.Count),
            (told.Scale.Last, told.Scale.Count > _toldBefore.Scale.Count),
            (told.LabSet.Last, told.LabSet.Count > _toldBefore.LabSet.Count),
            (told.LabBest.Last, told.LabBest.Count > _toldBefore.LabBest.Count),
            (told.Radius.Last, told.Radius.Count > _toldBefore.Radius.Count),
            (told.Pull.Last, told.Pull.Count > _toldBefore.Pull.Count),
        })
        {
            if (news && note is not null)
            {
                _toldText = note.What == Telemetry.FastNoteFrame.Learnt && _toldText is not null ? _toldText : note.Words; // the last move says more on the screen
                _journal.Add(EventCategory.Telemetry, EventSeverity.Info, $"The robot: {note.Text}", note.Words);
                if (note.What == Telemetry.FastNoteFrame.LabBest)
                {
                    LabKeptLocked(note);
                }
                else if (note.What == Telemetry.FastNoteFrame.HoldSet)
                {
                    LabSetLocked(note);
                }
                else if (note.What == Telemetry.FastNoteFrame.Pull)
                {
                    PullToldLocked(note);
                }
            }
        }

        if (told.Tuned.Count > _toldBefore.Tuned.Count && told.Tuned.Last is { } tuned)
        {
            LabTunedLocked(tuned);
        }

        _toldBefore = told;
    }

    private void ForgetToldLocked()
    {
        (_distance, _toldText) = (null, null);
        (_balanceSeen, _pullText) = (null, null);
        _toldBefore = _telemetry.Snapshot().Told;
    }
}
