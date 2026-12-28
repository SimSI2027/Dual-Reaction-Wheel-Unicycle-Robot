using System.Globalization;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The flight day's 50 readings a second, and what lost data may do to a run (the owner's order for flight 4, 2026-12-26): "if frames go missing
/// or the link stalls, the app drops to 25 by itself and the run goes on; losing data must never end a run".
/// <list type="bullet">
/// <item><b>The line check.</b> After a flight's first arming, the robot lying: 60 s of data at 50 a second, with the released stick as often as in a
/// run, so that the link carries what a run needs. Clean: the flight flies at 50. Not clean, or cut short because the robot was picked up: at 25.</item>
/// <item><b>Down to 25 stays down</b> for the rest of the flight, also over a new connection.</item>
/// <item><b>Lost data is not a lost link.</b> With a firmware that stops by itself 1.0 s after the last frame it got (2.2.0 on), the app waits as long:
/// a late or garbled status line, a write that takes long, and a silence shorter than that do not end a run. While the status line is late the
/// wheel speeds and the lean are read from the fast data, with the same limits. **A silence of 1.0 s is a lost link, and stops the robot as ever.**</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>How long the robot lies and sends at 50 a second before the first run.</summary>
    internal static readonly TimeSpan LineChecked = TimeSpan.FromSeconds(60);

    /// <summary>The 50 a second must have begun this long after the arming.</summary>
    internal static readonly TimeSpan LineCheckBegins = TimeSpan.FromSeconds(20);

    /// <summary>The longest silence of a clean minute.</summary>
    internal static readonly TimeSpan LineSilence = TimeSpan.FromSeconds(0.5);

    private int? _flightFast; // frames a second a flight asks for: 50 until the link was seen not to carry it, then 25; null: no flight asked
    private (long At, long? Since, FastDataStatus? From, long Garbled, TimeSpan Silence)? _line; // the check, while it lasts
    private string? _lineNote;
    private long? _lateSince; // the status line is late in a run that goes on

    /// <summary>
    /// A firmware that switches its motors off by itself as soon as the app calls the link lost, or, from 2.9.1 on, ends its order then and holds its
    /// place: only then may the app wait that long.
    /// </summary>
    private bool StopsAloneLocked => _firmware is { DeadMan: { } own } && (own <= SafetyLimits.LinkLost || _firmware.HoldsWithoutLink);

    private void BeginLineCheckLocked(long now)
    {
        _lineNote = null;
        _line = null;
        if (_flightFast == 50 && _fastData && _firmware is { FastData: true })
        {
            _line = (now, null, null, 0, TimeSpan.Zero);
            _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "Line check: 60 s at 50 a second, the robot lying", "clean: the flight flies at 50; otherwise at 25");
        }
    }

    /// <summary>Armed, not started: looks at the minute. True while it lasts, and no start goes out then.</summary>
    private bool LineCheckedLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_line is not { } line)
        {
            return false;
        }

        if (_flightFast != 50)
        {
            return LineOverLocked(false, "the link did not carry it"); // stepped down on the way: SafetyController.FastData.cs
        }

        if (snapshot.Profile.Balance is { } rules && snapshot.IsLive && !(snapshot.Lean >= rules.LyingLean))
        {
            if (!_seenLying)
            {
                _line = line with { At = now }; // armed with the robot still in his hands: the minute begins once it lies
                return true;
            }

            return LineOverLocked(false, "the robot was picked up before the minute was over");
        }

        var seen = snapshot.FastData;
        if (line.Since is not { } since || line.From is not { } from)
        {
            if (seen is { PerSecond: 50 })
            {
                _line = line with { Since = now, From = seen, Garbled = snapshot.MalformedCount };
            }
            else if (_time.GetElapsedTime(line.At, now) >= LineCheckBegins)
            {
                return LineOverLocked(false, "50 a second never came");
            }

            return true;
        }

        var silence = snapshot.HeardAge > line.Silence ? snapshot.HeardAge : line.Silence;
        _line = line with { Silence = silence };
        if (_time.GetElapsedTime(since, now) < LineChecked)
        {
            return true;
        }

        var (frames, lost, damaged, garbled) = ((seen?.Frames ?? 0) - from.Frames, (seen?.Lost ?? 0) - from.Lost, (seen?.Damaged ?? 0) - from.Damaged, snapshot.MalformedCount - line.Garbled);
        var clean = frames > 0 && (lost + damaged) * 50 <= frames && garbled <= 2 && silence < LineSilence;
        return LineOverLocked(clean, string.Create(CultureInfo.InvariantCulture,
            $"in {LineChecked.TotalSeconds:0} s {frames} frames arrived, {lost} went missing, {damaged} were damaged, {garbled} status lines were garbled, the longest silence was {silence.TotalMilliseconds:0} ms"));
    }

    private bool LineOverLocked(bool clean, string why)
    {
        _line = null;
        if (!clean)
        {
            _flightFast = 25;
            _fastCarried = Math.Min(_fastCarried, 25);
        }

        _lineNote = clean ? "The line is clean: 50 readings a second." : "25 readings a second.";
        _journal.Add(EventCategory.Telemetry, clean ? EventSeverity.Info : EventSeverity.Warning, clean ? "Line check: clean, the flight flies at 50 a second" : "Line check: the flight flies at 25 a second", why);
        if (_flight is { } list)
        {
            SayLocked($"{_lineNote} {list[_flightAt].Name}. Stand it up and let go.");
        }

        return false;
    }

    /// <summary>
    /// Armed or in a run, the status line later than its time: true when it goes on (not started yet, no start goes out until the line is back). Then the wheel speeds and the lean are read from the fast data as long
    /// as it comes, and the fast data steps down to make room.
    /// </summary>
    private bool GoesOnWithoutLineLocked(Devices.BalanceRules rules, long now, TelemetrySnapshot snapshot)
    {
        if (!StopsAloneLocked || snapshot.HeardAge >= SafetyLimits.LinkLost)
        {
            _lateSince = null;
            return false;
        }

        if (_lateSince is null)
        {
            _lateSince = now;
            _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, $"The status line is late: {(_running ? "the run goes on" : "the app waits for it")}",
                string.Create(CultureInfo.InvariantCulture, $"no line for {AgeMs(snapshot)} ms, the last sign of the robot {snapshot.HeardAge.TotalMilliseconds:0} ms ago; a silence of {SafetyLimits.LinkLost.TotalSeconds:0.0} s is a lost link"));
        }

        if (_fastCarried == 50)
        {
            FastDownLocked("the status line stayed away");
        }

        if (_running && snapshot.LastFrame is { } frame)
        {
            var turning = _current.Steering != 0 || TurningLocked();
            var (a, b) = (Math.Abs(frame.FlyA), Math.Abs(frame.FlyB));
            if (Math.Max(a, b) > rules.WheelLimit(turning, _firmware?.WheelRoom ?? 0))
            {
                TripRunLocked("Reaction wheel too fast", string.Create(CultureInfo.InvariantCulture, $"The reaction wheels read {frame.FlyA:0} and {frame.FlyB:0} in the fast data; the app stops above {rules.WheelLimitText(turning, _firmware?.WheelRoom ?? 0)}."));
            }
            else if (snapshot.ZerosInUse is { } zero
                && Math.Max(Math.Abs(Devices.BalanceRules.AngleChange(frame.Roll, zero.Roll)), Math.Abs(Devices.BalanceRules.AngleChange(frame.Pitch, zero.Pitch))) is var lean && lean > StopLeanLocked(rules))
            {
                TripRunLocked("Leaning too far", string.Create(CultureInfo.InvariantCulture, $"It is {lean:0.0}° away from its zeros in the fast data; the limit is {StopLeanLocked(rules):0}°."));
            }
        }

        return true;
    }

    /// <summary>
    /// A write that a run goes on without is still under way: nothing is put behind it but a stop, so that the line does not fill up with old frames.
    /// </summary>
    private bool SlowWriteLocked(IBikeLink link) => _unanswered.Any(u => ReferenceEquals(u.Link, link));

    /// <summary>A write that Bluetooth has not finished in time: in a run with such a firmware no reason to stop. After 1.0 s the line is dead, and that is a lost link.</summary>
    private bool SlowWriteGoesOnLocked(Exception error, DriveFrame frame)
    {
        if ((error is not TimeoutException && !HoldsThroughLocked) || !_running || !_armed || !StopsAloneLocked || frame.Command.Kind == CommandKind.Start)
        {
            return false;
        }

        if (_fastCarried == 50 && error is TimeoutException)
        {
            FastDownLocked("a frame to the robot took longer than 0.3 s");
        }

        return true;
    }
}
