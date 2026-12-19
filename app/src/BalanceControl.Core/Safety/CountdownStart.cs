using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// Leads the hands into a start: says which way to lean until the app's own start gate is open, then counts three, two,
/// one, go. It has no window of its own. The gate decides when the count begins, and a gate that closes ends the
/// count, so nothing starts that would not start without it. On top of the gate it wants the robot level (<see cref="LevelReading"/>):
/// not level, it names the direction and does not count. It sends nothing: the safety controller asks it.
/// </summary>
/// <remarks>
/// Why: with "Let go now" said as the motors came on, the first standing run of 2026-12-16 was probably still held and its reaction
/// wheels ran away within 0.7 s; the next two, counted in, stood 30 s.
/// </remarks>
public sealed class CountdownStart(TimeProvider time)
{
    /// <summary>From one number to the next, and from "one" to "go".</summary>
    public static readonly TimeSpan Beat = TimeSpan.FromMilliseconds(800);

    /// <summary>Further off than this nobody is looking for the balance point yet: silence.</summary>
    public const double NearLean = 6.0;

    private static readonly TimeSpan HintEvery = TimeSpan.FromSeconds(4);
    private static readonly TimeSpan FirstHintAfter = TimeSpan.FromSeconds(2);
    private static readonly string[] Numbers = ["Three.", "Two.", "One."];

    private long? _nearSince;
    private long? _hintAt;
    private long? _countSince;
    private int _said;

    /// <summary>The count is running.</summary>
    public bool IsCounting => _countSince is not null;

    public void Reset()
    {
        _nearSince = null;
        _hintAt = null;
        _countSince = null;
        _said = 0;
    }

    /// <summary>One look at the readings.</summary>
    /// <param name="open">The app's start gate is open at this moment.</param>
    /// <param name="roll">Degrees from the sideways zero; plus leans to the left.</param>
    /// <param name="pitch">Degrees from the front-to-back zero; plus leans forward.</param>
    /// <param name="level">The same against the measured balance point: where the hands are led to.</param>
    /// <returns>What to say now, if anything, and whether this is the moment to start.</returns>
    public (string? Say, bool Go) Step(bool open, double roll, double pitch, LevelReading level)
    {
        var now = time.GetTimestamp();
        if (open && level.IsLevel)
        {
            _nearSince ??= now;
            _countSince ??= now;
            var beat = (int)(time.GetElapsedTime(_countSince.Value, now) / Beat);
            if (beat >= Numbers.Length)
            {
                Reset();
                return ("Go!", true);
            }

            if (beat < _said)
            {
                return (null, false);
            }

            _said = beat + 1;
            return (Numbers[beat], false);
        }

        if (_countSince is not null)
        {
            _countSince = null;
            _said = 0;
            _hintAt = now;
            return ("Wait.", false);
        }

        // Written so that a reading that is not a number counts as far off.
        if (!(Math.Abs(roll) <= NearLean && Math.Abs(pitch) <= NearLean))
        {
            Reset();
            return (null, false);
        }

        if (_nearSince is null)
        {
            _nearSince = now;
            _hintAt = now - (long)((HintEvery - FirstHintAfter).TotalSeconds * time.TimestampFrequency);
            return ("Good. Find the point slowly.", false);
        }

        if (_hintAt is { } last && time.GetElapsedTime(last, now) < HintEvery)
        {
            return (null, false);
        }

        _hintAt = now;
        return (Hint(level), false);
    }

    /// <summary>One direction at a time, the one that is further outside its own limit.</summary>
    internal static string Hint(LevelReading level) =>
        level.IsLevel ? "Hold it still there."
        : Math.Abs(level.Pitch) / LevelReading.PitchLimit >= Math.Abs(level.Roll) / LevelReading.RollLimit
            ? (level.Pitch > 0 ? "A little further back." : "A little further forward.")
        : level.Roll > 0 ? "A little to the right." : "A little to the left.";
}
