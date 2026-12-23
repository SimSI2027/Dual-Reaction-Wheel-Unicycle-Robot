using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Telemetry;

/// <summary>
/// The start by ear (owner's order F6, 2026-12-23): he bends over the robot and cannot see the screen, so a tone tells him how near it is to
/// the start window. The nearer, the higher and the faster; inside the window the start goes out, and "let go" follows once the robot has it.
/// This only says how near it is. It decides nothing and sends nothing.
/// </summary>
public static class StartTone
{
    /// <summary>The step that means "inside the window".</summary>
    public const int Inside = 7;

    /// <summary>Further off than this many windows there is no tone: it lies, or it is carried.</summary>
    public const double Far = 4.0;

    /// <summary>
    /// 0 (far) to <see cref="Inside"/>, from how far both angles are from the zeros, each against its own half of the window; null beyond
    /// <see cref="Far"/>.
    /// </summary>
    public static int? Step(double sideways, double frontToBack, BalanceRules rules)
    {
        var off = Math.Max(Math.Abs(sideways) / rules.WideStartRoll, Math.Abs(frontToBack) / rules.WideStartPitch); // 1: the window's edge
        return off > Far ? null
            : off <= 1.0 ? Inside
            : Math.Clamp((int)Math.Floor((Far - off) / (Far - 1.0) * Inside), 0, Inside - 1);
    }

    /// <summary>The note of a step, in hertz: a major scale from G4 up to G5.</summary>
    public static double Hertz(int step) => Notes[Math.Clamp(step, 0, Inside)];

    /// <summary>The time from one beep of a step to the next.</summary>
    public static TimeSpan Every(int step) => TimeSpan.FromMilliseconds(600 - 50 * Math.Clamp(step, 0, Inside));

    private static readonly double[] Notes = [392.0, 440.0, 493.9, 523.3, 587.3, 659.3, 740.0, 784.0];
}
