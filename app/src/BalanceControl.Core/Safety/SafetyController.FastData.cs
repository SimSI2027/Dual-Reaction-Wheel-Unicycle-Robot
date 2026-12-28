using System.Globalization;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The open firmware's fast data (docs/firmware-spec/02-protocol.md, PR-19; firmware 2.0.4 on): runs are made without the USB
/// cable, so what the cable carried comes over Bluetooth, between the status lines, 25 times a second, or 50 when the app is set to ask for that.
/// <list type="bullet">
/// <item><b>No new frame.</b> The robot steps its fast data off, 50, 25, off when command 60 (show page 5, which the app sends
/// for turns anyway) arrives twice within a second. The app sends such a pair only here, and never a single 60 less than
/// <see cref="FlagsApart"/> after another: a 60 by itself changes nothing.</item>
/// <item><b>Only while armed</b>, behind the experimental switches for the open firmware and for this, and only to a firmware that
/// showed version 2.0.4 or later in this connection. The robot ends it by itself: with the next page (key 8, which the app sends
/// after every run), or 3 s after the last frame it got.</item>
/// <item><b>Armed and not started</b> the app is silent otherwise; with the fast data on it sends the released joystick every
/// <see cref="FastKeep"/>, which it may send at any time, so that the robot goes on sending until the start.</item>
/// <item><b>It steps down by itself, one step.</b> If frames go missing or arrive damaged, or a status line is garbled at 50 a second, twice
/// within <see cref="FastTwice"/>, the app asks for 25. One gap alone is waited out: a radio that is silent for a third of a second
/// overruns the robot's Bluetooth module once and is well again (flight 4). Below 25 there is no step: what arrives is kept (the owner, 2026-12-27).</item>
/// </list>
/// Nothing here changes what the stop rules read: they use the status line, as before.
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>The firmware takes two commands 60 less than a second apart as "the next rate"; the app keeps single ones this far apart.</summary>
    internal static readonly TimeSpan FlagsApart = TimeSpan.FromSeconds(1.5);

    /// <summary>The second of a pair must be out this long after the first, or the pair is given up.</summary>
    private static readonly TimeSpan FastPair = TimeSpan.FromSeconds(0.7);

    /// <summary>Armed and not started: a released joystick this often keeps the robot's 3 s from running out.</summary>
    internal static readonly TimeSpan FastKeep = TimeSpan.FromSeconds(1);

    /// <summary>How long the frames are watched before they are judged.</summary>
    private static readonly TimeSpan FastJudged = TimeSpan.FromSeconds(4);

    /// <summary>A second bad stretch at 50 a second within this time is a link that does not carry it; one alone is a gap.</summary>
    internal static readonly TimeSpan FastTwice = TimeSpan.FromSeconds(60);

    /// <summary>Pairs the app sends for one arming; then it leaves the fast data as it is.</summary>
    internal const int FastPairsMost = 5;

    /// <summary>
    /// What the app asks for unless told otherwise (F6). 50 a second fill the robot's link of 9600 baud to 95 %, and the one write on
    /// record that got no answer came on such a link (bench day 8, run 3). At 25 it is half full.
    /// </summary>
    public const int FastDefault = 25;

    private bool _fastData;
    private int _fastMost = FastDefault; // the app's setting: 25 or 50
    private int _fastCarried = FastDefault; // the most this connection is asked for: the setting, less after it was seen not to carry it
    private long? _flagsAskedAt;
    private long? _fastFirstAt; // the first of a pair went out
    private long? _fastPairAt; // a pair is complete: its answer is awaited
    private long? _fastSeenAt; // frames at the wanted rate since then
    private long _fastGarbled; // garbled status lines when that began
    private long? _fastGapAt; // the last stretch that lost too much
    private int _fastPairs;
    private bool _fastGivenUp;
    private bool _fastSteppingDown; // 25 are wanted because 50 were too many, and do not arrive yet
    private long? _fastUnseenAt; // frames came and then stayed away since then

    /// <summary>Asks an open firmware for its fast data while armed, or not. Refused while armed.</summary>
    public bool SetFastData(bool on)
    {
        var accepted = false;
        Run(_ =>
        {
            accepted = on == _fastData || !_armed;
            if (accepted && on != _fastData)
            {
                _fastData = on;
                _journal.Add(EventCategory.Safety, EventSeverity.Info, on ? "Fast data over Bluetooth: ON" : "Fast data over Bluetooth: off");
            }
        });
        return accepted;
    }

    /// <summary>The most frames a second the app asks for: 25 or 50. Refused while armed, and for any other number.</summary>
    public bool SetFastDataMost(int rate)
    {
        var accepted = false;
        Run(_ =>
        {
            accepted = rate is 25 or 50 && (rate == _fastMost || !_armed);
            if (accepted && rate != _fastMost)
            {
                _fastMost = _fastCarried = rate;
                _journal.Add(EventCategory.Safety, EventSeverity.Info, string.Create(CultureInfo.InvariantCulture, $"Fast data: {rate} a second are asked for"),
                    rate == 50 ? "the robot's link is then 95 % full" : "the robot's link is then half full");
            }
        });
        return accepted;
    }

    /// <summary>Frames a second the app asks this robot for now: 0, 25 or 50.</summary>
    private int FastWantedLocked() =>
        _fastData && _openFirmware && _firmware is { OpenCommands: true, FastData: true } ? (_gyro is null ? _fastCarried : 25) : 0; // a calibration needs no more than 25

    /// <summary>A command 60 went out so lately that another would be taken as a pair.</summary>
    private bool FlagsAskedLatelyLocked(long now) => _flagsAskedAt is { } at && _time.GetElapsedTime(at, now) < FlagsApart;

    /// <summary>The app's own frame for the fast data is on its way: a start that finds the line busy follows it, and is not refused.</summary>
    private bool FastFrameUnderWayLocked(long now) =>
        _lastTx is { Reason: var why } && why.StartsWith("fast data", StringComparison.Ordinal) && _time.GetElapsedTime(_lastSendStart, now) < FastKeep;

    private void ResetFastDataLocked(bool connection)
    {
        (_flagsAskedAt, _fastFirstAt, _fastPairAt, _fastSeenAt, _fastPairs, _fastGivenUp) = (connection ? null : _flagsAskedAt, null, null, null, 0, false);
        (_fastSteppingDown, _fastUnseenAt, _fastGapAt) = (false, null, null);
        if (connection)
        {
            _fastCarried = _flightFast ?? _fastMost; // what a flight has seen of this link holds for its next connection too
        }
    }

    /// <summary>
    /// Armed, with nothing else to send: the next frame for the fast data, or null. <paramref name="idle"/>: not started, where the
    /// app is silent otherwise.
    /// </summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateFastDataLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, bool idle)
    {
        if (!_fastData || !_openFirmware || _firmware is not { OpenCommands: true, FastData: true } || (!snapshot.IsLive && _lateSince is null))
        {
            return null;
        }

        var seen = snapshot.FastData?.PerSecond ?? 0;
        WatchFastDataLocked(now, snapshot, seen);
        var wanted = FastWantedLocked();

        // The second of a pair, in time or not at all.
        if (_fastFirstAt is { } first)
        {
            if (_time.GetElapsedTime(first, now) > FastPair)
            {
                _fastFirstAt = null;
                _fastPairs++;
                _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, "Fast data: the second command came too late", "the pair is asked for again");
                return null;
            }

            var second = PrepareLocked(link, DriveCommand.ShowFlags, "fast data: the next rate (second of the pair)", now, snapshot);
            if (second is not null)
            {
                (_fastFirstAt, _fastPairAt) = (null, now);
                _fastPairs++;
            }

            return second;
        }

        var answered = _fastPairAt is not { } pair || _time.GetElapsedTime(pair, now) >= FlagsApart;
        _fastSteppingDown &= seen != wanted;
        var stayedAway = _fastUnseenAt is not { } gone || _time.GetElapsedTime(gone, now) >= FastKeep; // a stall of a moment is not a rate to be asked for again
        if (seen != wanted && answered && stayedAway && !_fastGivenUp)
        {
            if (_fastPairs >= FastPairsMost)
            {
                _fastGivenUp = true;
                _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, "Fast data: given up for this arming",
                    string.Create(CultureInfo.InvariantCulture, $"{seen} a second arrive, {wanted} were asked for with {_fastPairs} pairs"));
                return null;
            }

            if (!FlagsAskedLatelyLocked(now))
            {
                var ask = PrepareLocked(link, DriveCommand.ShowFlags, string.Create(CultureInfo.InvariantCulture, $"fast data: {seen} a second arrive, {wanted} wanted (first of the pair)"), now, snapshot);
                if (ask is not null)
                {
                    _fastFirstAt = now;
                }

                return ask;
            }
        }

        // Not started: nothing else is sent, and the robot ends its fast data 3 s after the last frame it got.
        // While a flight's line is checked it goes out as often as in a run: the link is judged with what a run asks of it.
        return idle && seen != 0 && _time.GetElapsedTime(_lastSendStart, now) >= (_line is null ? FastKeep : SafetyLimits.ResendInterval)
            ? PrepareLocked(link, DriveCommand.Neutral, _line is null ? "fast data: keep it coming" : "fast data: line check", now, snapshot)
            : null;
    }

    /// <summary>Steps the wanted rate down when this link does not carry it.</summary>
    private void WatchFastDataLocked(long now, TelemetrySnapshot snapshot, int seen)
    {
        if (seen == 0 && _fastSeenAt is not null)
        {
            _fastUnseenAt = now;
            if (_fastCarried == 50)
            {
                FastDownLocked("the frames stopped for 0.6 s");
                return;
            }
        }
        else if (seen != 0)
        {
            _fastUnseenAt = null;
        }

        if (seen == 0 || seen != FastWantedLocked())
        {
            _fastSeenAt = null;
            return;
        }

        if (_fastSeenAt is not { } since)
        {
            (_fastSeenAt, _fastGarbled) = (now, snapshot.MalformedCount);
            _journal.Add(EventCategory.Telemetry, EventSeverity.Info, "Fast data arrives", string.Create(CultureInfo.InvariantCulture, $"{seen} frames a second"));
            return;
        }

        var flood = seen == 50 && _telemetry.RecentMalformed(TimeSpan.FromSeconds(1)) >= SafetyLimits.MalformedTripCount;
        if (_time.GetElapsedTime(since, now) < FastJudged && !flood)
        {
            return;
        }

        var (arrived, lost, damaged) = _telemetry.RecentFastData(FastJudged);
        var garbled = snapshot.MalformedCount - _fastGarbled;
        if (!flood && (seen == 50 ? garbled <= 1 && (lost + damaged) * 25 <= arrived : garbled <= 2 && (lost + damaged) * 5 <= arrived))
        {
            (_fastSeenAt, _fastGarbled) = (now, snapshot.MalformedCount); // the next stretch is judged by itself
            return; // 50 a second: at most 4 in 100 missing. 25: 1 in 5 is worth a word, no more
        }

        var what = string.Create(CultureInfo.InvariantCulture, $"in {FastJudged.TotalSeconds:0} s {arrived} frames arrived, {lost} went missing, {damaged} were damaged, {garbled} status lines were garbled");
        var again = _fastGapAt is { } gap && _time.GetElapsedTime(gap, now) < FastTwice;
        if (seen == 50 && (flood || again))
        {
            FastDownLocked(what);
            return;
        }

        (_fastSeenAt, _fastGarbled) = (now, snapshot.MalformedCount);
        if (!again)
        {
            _fastGapAt = now;
            _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, seen == 50 ? "Fast data: a gap at 50 a second, it goes on" : "Fast data: gaps at 25 a second, it goes on", what);
        }
    }

    /// <summary>From 50 a second to 25, for the rest of this connection, and of a flight. Nothing else changes: a run goes on.</summary>
    private void FastDownLocked(string why)
    {
        _fastCarried = 25;
        _flightFast = _flightFast is null ? null : 25;
        (_fastSeenAt, _fastPairs, _fastGivenUp, _fastSteppingDown, _fastGapAt) = (null, 0, false, true, null);
        _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, "Fast data: down to 25 a second", why);
        RaiseAlertLocked(AlertLevel.Info, "Fast data", "The Bluetooth link lost frames at 50 a second. The app now asks for 25 a second.");
    }
}
