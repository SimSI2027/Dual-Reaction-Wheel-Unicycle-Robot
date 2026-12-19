using System.Globalization;

namespace BalanceControl.Core.Recording;

/// <summary>
/// What an open firmware 2.x says about its own timing: its longest control step and how long its last soft start took. It says so over
/// USB only (docs/firmware-spec/02-protocol.md, F2 and F3), so it comes from a recording over USB. Nothing is asked of the robot for it.
/// </summary>
/// <param name="LongestStep">Since it was switched on; null: not reported.</param>
/// <param name="SoftStart">
/// From the start taken to full control, to about 0.05 s: the state frame that shows it follows the change by that much. Null: no start in it.
/// </param>
/// <param name="SoftStartCut">The last start ended before the soft start was over.</param>
public sealed record FirmwareTiming(TimeSpan? LongestStep, TimeSpan? SoftStart, bool SoftStartCut = false)
{
    private const double TickSeconds = 0.005;
    private const int StateDelayTicks = 10; // the state frame after a change of mode comes 50 ms later
    private const int ModeStarting = 1;
    private const int ModeRunning = 2;
    private const int EventStart = 1;

    /// <summary>From the lines of one recording. Other kinds of lines are passed over.</summary>
    public static FirmwareTiming From(IEnumerable<RecordedLine> lines)
    {
        double? longest = null;
        double? began = null;
        double? took = null;
        var cut = false;
        foreach (var line in lines)
        {
            if (line.Kind == "f3" && line.Number("event") == EventStart && line.Number("tick") is { } tick)
            {
                (began, took, cut) = (tick, null, false);
            }
            else if (line.Kind == "f2")
            {
                if (line.Number("tick_us_max") is { } step)
                {
                    longest = Math.Max(longest ?? 0, step);
                }

                if (began is { } at && line.Number("ticks") is { } now && now > at && line.Number("mode") is { } mode && mode != ModeStarting)
                {
                    if (mode == ModeRunning)
                    {
                        took = Math.Max(0, now - at - StateDelayTicks) * TickSeconds;
                    }
                    else
                    {
                        cut = true;
                    }

                    began = null;
                }
            }
        }

        return new FirmwareTiming(
            longest is { } us ? TimeSpan.FromMicroseconds(us) : null, took is { } seconds ? TimeSpan.FromSeconds(seconds) : null, cut);
    }

    public string StepText => LongestStep is { } step
        ? string.Create(CultureInfo.CurrentCulture, $"{step.TotalMilliseconds:0.00} ms since it was switched on")
        : "not reported";

    public string SoftStartText => SoftStart is { } took ? string.Create(CultureInfo.CurrentCulture, $"about {took.TotalSeconds:0.00} s")
        : SoftStartCut ? "not finished: the run ended first"
        : "not reported";
}
