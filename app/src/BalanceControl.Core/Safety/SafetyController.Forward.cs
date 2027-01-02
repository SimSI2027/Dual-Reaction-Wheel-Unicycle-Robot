using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// Which way is forward, and a hit (the owner's order F27, 2026-12-30; open firmware 3.6.0 on).
/// <list type="bullet">
/// <item>The yardstick: the owner stands the robot up facing the same way at every start, and the robot's heading runs on between the runs. So the heading at a
/// start, less the heading at the first start of this connection, is how far the robot's "forward" has gone astray. The app says it and writes it down at every
/// start. It sends nothing for it and changes nothing by it.</item>
/// <item>A hit: in a pattern made for 3.6.0, once the robot says that it felt a wall, the app says so and ends the figure with its stop, as after a fall. The robot
/// no longer knows its place, so it does not come home or drive on from there; the run goes on at its next block once the owner has stood it up at the start.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    private double? _forwardFirst; // the heading at the first start of this connection, degrees, positive = left
    private bool _forwardOwed;
    private bool _hit;             // this run ended at a wall
    private long _hitNotes;

    /// <summary>Degrees, positive = left: where forward was at the latest start, seen from the first start of this connection. Null until a second start told it.</summary>
    public double? ForwardOff { get; private set; }

    private void BeginForwardLocked() => (_forwardOwed, _hit, _hitNotes) = (true, false, _telemetry.Snapshot().NoteCount);

    private void ForgetForwardLocked() => (_forwardFirst, _forwardOwed, ForwardOff) = (null, false, null);

    /// <summary>The robot stands this long after the hands let go before the yardstick is read and said: "let go" comes first, and every pattern stands longer.</summary>
    private static readonly TimeSpan ForwardAfter = TimeSpan.FromSeconds(1.5);

    /// <summary>Once in every run, once the robot has taken the start and stands by itself.</summary>
    private void WatchForwardLocked(long now, TelemetrySnapshot snapshot)
    {
        if (!_forwardOwed || _startByFrame || _letGoOwed || _time.GetElapsedTime(_runStartedAt, now) < ForwardAfter || snapshot.Heading is not { } heading)
        {
            return;
        }

        _forwardOwed = false;
        if (_forwardFirst is not { } first)
        {
            _forwardFirst = heading;
            _journal.Add(EventCategory.State, EventSeverity.Info, "Forward: the first start", "every later start is held against this one");
            return;
        }

        var off = Math.IEEERemainder(heading - first, 360.0);
        ForwardOff = off;
        var text = Math.Abs(off) < 0.5
            ? "Forward is where it was at the first start."
            : string.Create(CultureInfo.InvariantCulture, $"Forward is {Math.Abs(off):0} degrees to the {(off > 0 ? "right" : "left")} of the first start.");
        _journal.Add(EventCategory.State, Math.Abs(off) > 10 ? EventSeverity.Warning : EventSeverity.Info, "Forward at this start",
            string.Create(CultureInfo.InvariantCulture, $"{off:+0.0;-0.0;0.0}° (positive: it believes it faces further left than at the first start, so its forward lies to the right); {text}"));
        if (_cueEvent is null && _firmware is { Version: >= UnicycleFirmware.FirstWithRoom })
        {
            SayLocked(text); // aloud from 3.6.0 on; written down with every firmware
        }
    }

    private long _fenceNotes;

    /// <summary>
    /// The robot said that its fence ended what was under way (3.8.0, the owner's order F29: "before the edge the robot brakes, stands and comes home"). The app
    /// says so and sends nothing for it: the firmware takes no drive until it is home, what is left of the block is asked and left, and the block's own "come
    /// home" ends it.
    /// </summary>
    private void FenceSaidLocked(TelemetrySnapshot snapshot)
    {
        if (snapshot.NoteCount == _fenceNotes)
        {
            return;
        }

        _fenceNotes = snapshot.NoteCount;
        if (_patternStep is not null && snapshot.Note is { What: FastNoteFrame.Fence })
        {
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "The fence ended it", "The robot was about to leave its landing: it brakes, stands and comes home by itself.");
            SayLocked("The fence.");
        }
        else if (_patternStep is not null && snapshot.Note is { What: FastNoteFrame.Eight } lap)
        {
            // 3.9.0 (the owner's order F30): the endless eight says each lap: how many are flown, and the lean told for the next. The app counts aloud and sends nothing.
            var (laps, lean) = (Math.Abs(lap.A) / 100, Math.Abs(lap.A) % 100 / 2.0);
            _journal.Add(EventCategory.State, EventSeverity.Info, "A lap of the eight",
                string.Create(CultureInfo.InvariantCulture, $"lap {laps}, the lean told {lean:0.0}°{(lap.A < 0 ? "; it takes no more lean, or ends here" : string.Empty)}"));
            SayLocked(string.Create(CultureInfo.InvariantCulture, $"Lap {laps}."));
        }
    }

    /// <summary>The robot said "a wall" in a pattern made for 3.6.0.</summary>
    private bool HitLocked(TelemetrySnapshot snapshot)
    {
        if (_patternStep is null || _pattern is not { FirstVersion: >= UnicycleFirmware.FirstWithRoom } || _firmware is not { Version: >= UnicycleFirmware.FirstWithRoom })
        {
            return false;
        }

        if (_walking)
        {
            return false; // the safe zone run: a touch there is "too close", the side comes in and it walks on (SafetyController.Zone.cs)
        }

        if (snapshot.NoteCount <= _hitNotes)
        {
            return false;
        }

        _hitNotes = snapshot.NoteCount;
        return _hit = snapshot.Note is { What: FastNoteFrame.WallFelt or FastNoteFrame.RolledBack };
    }
}
