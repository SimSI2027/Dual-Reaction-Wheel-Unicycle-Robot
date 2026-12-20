using System.Globalization;

namespace BalanceControl.App.Services;

/// <summary>
/// The time of a run as it is shown: how far it is, and when the app stops it. It only tells; the limit itself is
/// kept by the safety controller.
/// </summary>
/// <param name="Percent">How much of the run is over, 0 to 100; 0 when nothing runs.</param>
/// <param name="Clock">"0:12 of 0:30", or the length of the next run.</param>
/// <param name="Stop">"Stops by itself at 0:30."</param>
public sealed record RunTime(double Percent, string Clock, string Stop)
{
    public static RunTime Of(bool running, TimeSpan? remaining, TimeSpan limit)
    {
        if (limit <= TimeSpan.Zero)
        {
            return new RunTime(0, string.Empty, string.Empty);
        }

        var stop = $"Stops by itself at {Minutes(limit)}.";
        if (!running || remaining is not { } left)
        {
            return new RunTime(0, $"{Minutes(TimeSpan.Zero)} of {Minutes(limit)}", stop);
        }

        var over = limit - left;
        over = over < TimeSpan.Zero ? TimeSpan.Zero : over > limit ? limit : over;
        return new RunTime(over / limit * 100, $"{Minutes(over)} of {Minutes(limit)}", stop);
    }

    /// <summary>Whole seconds that are over: the clock shows 0:30 only when the thirty seconds are over.</summary>
    private static string Minutes(TimeSpan t) =>
        string.Create(CultureInfo.InvariantCulture, $"{(int)t.TotalMinutes}:{t.Seconds:00}");
}
