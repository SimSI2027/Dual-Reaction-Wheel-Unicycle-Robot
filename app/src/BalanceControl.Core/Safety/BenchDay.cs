using System.Globalization;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>Why the bench day setting ended a run.</summary>
/// <param name="Title">For the alert.</param>
/// <param name="Why">A sentence with the number and its limit.</param>
/// <param name="Say">The same for the voice: short, and without the word "stop".</param>
public sealed record BenchDayStop(string Title, string Why, string Say);

/// <summary>
/// The stricter limits of a bench day, for an operator who is alone with the robot and has nobody at Space (owner's decision, 2026-12-19).
/// They come on top of every other rule and replace none, so they can end a run sooner and never later. Standing only: they do not rise
/// while a turn is held. Constants on purpose.
/// </summary>
public static class BenchDay
{
    /// <summary>A reaction wheel at this speed ends the run at any time. 100 since 2026-12-20 (F3-LOG, CD-22; was 60): the wheel limits come from what the motors were measured to do.</summary>
    public const int WheelAtOnce = 100;

    /// <summary>Later than <see cref="StartTime"/> after GO, a reaction wheel above this ends it.</summary>
    public const int Wheel = 90;

    /// <summary>A normal start may take a wheel further for this long (review F1). 3 s since the CoS decision of bench day 5 (2026-12-20): a lean at the start plus heading drift took one wheel past 40 at 2.1 to 2.7 s while the robot stood.</summary>
    public static readonly TimeSpan StartTime = TimeSpan.FromSeconds(3);

    /// <summary>Degrees from the balance zeros, in the worse direction, as for <see cref="Devices.BalanceRules.StopLean"/>.</summary>
    public const double Lean = 5.0;

    /// <summary>The limits in one sentence, for every place that shows them.</summary>
    public static string Text { get; } = string.Create(CultureInfo.InvariantCulture,
        $"The app stops a run at a reaction wheel above {Wheel} later than {StartTime.TotalSeconds:0} s after GO, at any reaction wheel at {WheelAtOnce}, and at a lean over {Lean:0}\u00B0.");

    /// <summary>The reaction wheel limit in force; null without a run: the one that holds for most of it.</summary>
    public static int WheelLimit(TimeSpan? ran) => ran <= StartTime ? WheelAtOnce : Wheel;

    /// <summary>Why this reading ends a run that has lasted <paramref name="ran"/>; null when it does not.</summary>
    public static BenchDayStop? Check(TimeSpan ran, TelemetrySnapshot snapshot)
    {
        // A reading belongs to the moment it arrived: one from the first three seconds is judged as one, also if it is looked at later.
        var at = ran - snapshot.Age;
        if (snapshot.WheelPeak >= WheelAtOnce)
        {
            return new("Bench day: reaction wheel at the limit",
                string.Create(CultureInfo.InvariantCulture, $"Bench day: the reaction wheels read {snapshot.Wheel} and {snapshot.WheelB}; the limit is {WheelAtOnce} at any time."),
                $"Bench day limit. A wheel reached {WheelAtOnce}. The app ended the run. Keep clear.");
        }

        if (snapshot.WheelPeak > Wheel && at > StartTime)
        {
            return new("Bench day: reaction wheel too fast",
                string.Create(CultureInfo.InvariantCulture, $"Bench day: the reaction wheels read {snapshot.Wheel} and {snapshot.WheelB}, {at.TotalSeconds:0.0} s after GO; the limit is {Wheel} from {StartTime.TotalSeconds:0} s on."),
                $"Bench day limit. A wheel above {Wheel}. The app ended the run. Keep clear.");
        }

        return snapshot.Lean > Lean
            ? new("Bench day: leaning too far",
                string.Create(CultureInfo.InvariantCulture, $"Bench day: it is {snapshot.Lean:0.0}\u00B0 away from its zeros; the limit is {Lean:0}\u00B0."),
                $"Bench day limit. Leaning more than {Lean:0} degrees. The app ended the run. Keep clear.")
            : null;
    }
}
