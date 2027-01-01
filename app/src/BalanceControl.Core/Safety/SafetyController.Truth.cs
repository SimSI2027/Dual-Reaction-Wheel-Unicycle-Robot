using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>One reading of where the robot truly is, from outside it (the camera tool, <c>camera/</c>): the wheel's place from the start in
/// centimetres, the heading in degrees to the left of "ahead", how far to trust it (0 to 100), and when it arrived (the app's own clock).</summary>
public readonly record struct TruthReading(double AheadCm, double LeftCm, double HeadingDeg, int Quality, long At);

/// <summary>Where such readings come from. Null: none yet, or none any more.</summary>
public interface ITruthSource
{
    TruthReading? Latest { get; }
}

/// <summary>
/// The true place and heading (the owner's order F28, 2026-12-30: "One new frame that tells the robot its true place and heading: RAM only, bounded,
/// blended in smoothly"; open firmware 3.7.0, firmware-spec PR-34). The three frames <c>79 78 6A hi lo</c> (centimetres ahead, centimetres to the left,
/// tenths of a degree) tell the firmware where it is; it moves its own "home" by a hundredth of the difference a tick, at most 60 cm and 30° a fix.
/// <list type="bullet">
/// <item>Only from a reading of the camera tool that is fresh (0.3 s) and good (60 of 100), within 1,000 cm and 180.0°.</item>
/// <item>Only behind the experimental setting, after a version 3.7.0 or later was read in the same connection, in a supervised run, with the stick
/// released for a second, no turn, drive by distance, way home or order of a pattern under way, and the drive wheel standing by the fast data: a
/// reading is a tenth of a second old when it is told, and a robot that rolls is elsewhere by then.</item>
/// <item>At most one fix every three seconds; its three frames go out in the slots a released stick would have had, and a fix that is not whole
/// within 0.9 s is dropped (the firmware forgets its parts after a second). Every stop goes first, as for any frame.</item>
/// </list>
/// Without a source nothing of this is sent.
/// </summary>
public sealed partial class SafetyController
{
    internal static readonly TimeSpan TruthFresh = TimeSpan.FromMilliseconds(300);
    internal static readonly TimeSpan TruthEvery = TimeSpan.FromSeconds(3);
    internal static readonly TimeSpan TruthStands = TimeSpan.FromSeconds(1);
    internal static readonly TimeSpan TruthWhole = TimeSpan.FromMilliseconds(900);
    internal const int TruthQuality = 60;

    /// <summary>Counts a tick of the drive wheel: slower, it stands.</summary>
    internal const double TruthStill = 3;

    private ITruthSource? _truthSource;
    private (TruthReading Reading, int Next, long Began)? _truth; // the fix being told, and its next part
    private long? _truthTold;
    private long? _releasedSince;
    private int _truthFixes;

    /// <summary>How many fixes were told whole since the app began.</summary>
    public int TruthFixes
    {
        get
        {
            lock (_gate)
            {
                return _truthFixes;
            }
        }
    }

    /// <summary>The camera tool's readings, or null for none. Set once, as the app begins.</summary>
    public void UseTruth(ITruthSource? source)
    {
        lock (_gate)
        {
            _truthSource = source;
            _truth = null;
        }
    }

    private (IBikeLink, DriveFrame, string)? EvaluateTruthLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (!desired.IsNeutral)
        {
            _releasedSince = null;
            _truth = null;
            return null;
        }

        _releasedSince ??= now;
        if (_truthSource is not { } source || !LabLocked || !LeanLocked370 || _firmware is { Version: >= UnicycleFirmware.FirstWithFence } || _mode != DriveMode.Supervised
            || _turn is not null || _order is not null || _home is not null || _distance is not null)
        {
            _truth = null;
            return null;
        }

        if (_truth is not { } fix)
        {
            if (_time.GetElapsedTime(_releasedSince.Value, now) < TruthStands
                || (_truthTold is { } told && _time.GetElapsedTime(told, now) < TruthEvery)
                || snapshot.LastFrame is not { } frame || Math.Abs(frame.Drive) > TruthStill
                || source.Latest is not { } reading || reading.Quality < TruthQuality || _time.GetElapsedTime(reading.At, now) > TruthFresh
                || Math.Abs(reading.AheadCm) > UnicycleFrameCodec.TruthFar || Math.Abs(reading.LeftCm) > UnicycleFrameCodec.TruthFar
                || !double.IsFinite(reading.HeadingDeg))
            {
                return null;
            }

            _truth = fix = (reading, 0, now);
        }
        else if (_time.GetElapsedTime(fix.Began, now) > TruthWhole)
        {
            _truth = null;
            _truthTold = now; // not at once again: the link was busy
            _journal.Add(EventCategory.State, EventSeverity.Info, "The true place", "A fix was not told whole within 0.9 s: dropped.");
            return null;
        }

        var value = fix.Next switch
        {
            0 => (int)Math.Round(fix.Reading.AheadCm),
            1 => (int)Math.Round(fix.Reading.LeftCm),
            _ => (int)Math.Round(10 * Math.IEEERemainder(fix.Reading.HeadingDeg, 360)),
        };
        var send = PrepareLocked(link, DriveCommand.Truth(fix.Next, value), fix.Next switch { 0 => "the true place: ahead", 1 => "the true place: to the left", _ => "the true heading" }, now, snapshot);
        if (send is null)
        {
            return null;
        }

        if (fix.Next < 2)
        {
            _truth = fix with { Next = fix.Next + 1 };
        }
        else
        {
            _truth = null;
            _truthTold = now;
            _truthFixes++;
            _journal.Add(EventCategory.State, EventSeverity.Info, "The true place",
                string.Create(CultureInfo.InvariantCulture,
                    $"told from the camera: {fix.Reading.AheadCm:0} cm ahead, {fix.Reading.LeftCm:0} cm to the left, facing {Math.IEEERemainder(fix.Reading.HeadingDeg, 360):0.0}° (quality {fix.Reading.Quality})"));
        }

        return send;
    }
}

/// <summary>The line the camera tool sends for each picture (<c>camera/truth.py</c>): <c>DRWT1 seq ms ahead_cm left_cm heading_tenths quality</c>.</summary>
public static class TruthLine
{
    /// <summary>The reading in a line, stamped with <paramref name="at"/>; null for anything else.</summary>
    public static TruthReading? Parse(string line, long at)
    {
        var parts = (line ?? string.Empty).Split(' ', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var plain = NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint;
        if (parts.Length != 7 || parts[0] != "DRWT1"
            || !double.TryParse(parts[3], plain, CultureInfo.InvariantCulture, out var ahead)
            || !double.TryParse(parts[4], plain, CultureInfo.InvariantCulture, out var left)
            || !int.TryParse(parts[5], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var tenths)
            || !int.TryParse(parts[6], NumberStyles.None, CultureInfo.InvariantCulture, out var quality)
            || quality > 100 || Math.Abs(tenths) > 3600)
        {
            return null;
        }

        return new TruthReading(ahead, left, tenths / 10.0, quality, at);
    }
}
