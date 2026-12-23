using System.Globalization;

namespace BalanceControl.Core.Telemetry;

/// <summary>
/// The three things a robot on one wheel controls at once. Sideways nothing can roll, so two reaction wheels push
/// against their own spin; front to back the drive wheel rolls under the body; turning is the same two reaction
/// wheels, together.
/// </summary>
public enum Axis
{
    /// <summary>Sideways: reaction wheel A minus reaction wheel B.</summary>
    Roll,

    /// <summary>Front to back: the drive wheel.</summary>
    Pitch,

    /// <summary>Turning: reaction wheel A plus reaction wheel B.</summary>
    Yaw,
}

/// <summary>
/// One axis now. <see cref="Lean"/>: degrees away from the balance point (none for turning: the status line carries
/// no heading). <see cref="Speed"/>: what the motors of this axis are doing, in the status line's units (A − B, the
/// drive wheel, A + B). <see cref="Push"/>: how fast that changes, a second: a wheel pushes the body only while it
/// speeds up or slows down, so this is the nearest thing to the motor's force that the status line gives.
/// </summary>
public sealed record AxisReading(Axis Axis, double? Lean, double? Speed, double? Push)
{
    /// <summary>The plain name, as the documentation says it.</summary>
    public string Name => Axis switch
    {
        Axis.Roll => "Sideways",
        Axis.Pitch => "Front to back",
        _ => "Turning",
    };

    /// <summary>The name those who know the subject look for.</summary>
    public string Technical => Axis switch
    {
        Axis.Roll => "roll",
        Axis.Pitch => "pitch",
        _ => "yaw",
    };

    /// <summary>Which motors act on this axis, and how their readings combine.</summary>
    public string Motors => Axis switch
    {
        Axis.Roll => "Reaction wheels, A − B",
        Axis.Pitch => "Drive wheel",
        _ => "Reaction wheels, A + B",
    };

    public string LeanText => Lean is { } v ? Signed(v, "0.0") + "°" : "—";

    public string SpeedText => Speed is { } v ? Signed(v, "0") : "—";

    public string PushText => Push is { } v ? Signed(v, "0") : "—";

    /// <summary>For a screen reader, on request: never said with every number.</summary>
    public string Spoken
    {
        get
        {
            if (Speed is not { } speed)
            {
                return $"{Name}: no live readings.";
            }

            var c = CultureInfo.CurrentCulture;
            var lean = Lean is { } l ? string.Create(c, $" lean {l:0.0} degrees,") : string.Empty;
            return string.Create(c, $"{Name}:{lean} {Words(Motors)} {speed:0}, push {Push ?? 0:0} a second.");
        }
    }

    /// <summary>A true minus sign, and a plus so that the direction is always said.</summary>
    private static string Signed(double value, string format)
    {
        var text = Math.Abs(value).ToString(format, CultureInfo.CurrentCulture);
        var zero = 0.0.ToString(format, CultureInfo.CurrentCulture);
        return text == zero ? text : (value < 0 ? "−" : "+") + text;
    }

    private static string Words(string motors) =>
        motors.Replace(" − ", " minus ", StringComparison.Ordinal).Replace(" + ", " plus ", StringComparison.Ordinal).ToLower(CultureInfo.CurrentCulture);
}

/// <summary>All three axes at one moment.</summary>
public sealed record AxesFrame(AxisReading Roll, AxisReading Pitch, AxisReading Yaw, bool Live)
{
    public IEnumerable<AxisReading> All => [Roll, Pitch, Yaw];

    public string Spoken => Live ? string.Join(" ", All.Select(a => a.Spoken)) : "No live readings.";
}

/// <summary>
/// Turns status lines into the three axes: the leans from the balance point in use, the wheel readings combined as
/// the robot uses them, and the push as the eased change between two lines. It only reads; it cannot send.
/// </summary>
public sealed class AxesMonitor(TimeProvider time)
{
    /// <summary>The push follows the change between two lines with this time constant, in seconds.</summary>
    public const double PushEase = 0.4;

    /// <summary>A push this large fills a bar or an arrow: about what one reaction wheel does in a brisk start.</summary>
    public const double FullPush = 200;

    /// <summary>Two lines closer than this give no usable change (one burst of the link).</summary>
    public static readonly TimeSpan ShortestStep = TimeSpan.FromMilliseconds(20);

    /// <summary>After a pause this long the push starts again from nothing.</summary>
    public static readonly TimeSpan LongestStep = TimeSpan.FromSeconds(1);

    private readonly double[] _last = new double[3];
    private readonly double[] _push = new double[3];
    private long _line = -1;
    private long? _at;
    private object? _profile;

    /// <summary>Null for a device without two reaction wheels and a drive wheel.</summary>
    public AxesFrame? Update(TelemetrySnapshot s)
    {
        if (s.Profile.Balance is not { } rules)
        {
            Forget();
            _profile = null;
            return null;
        }

        if (!ReferenceEquals(_profile, s.Profile) || s.FastCount < _line)
        {
            _profile = s.Profile;
            Forget();
        }

        if (!s.IsLive || s.Wheel is not { } a || s.WheelB is not { } b || s.Gyro is not { } drive)
        {
            Forget();
            return new AxesFrame(new(Axis.Roll, null, null, null), new(Axis.Pitch, null, null, null), new(Axis.Yaw, null, null, null), Live: false);
        }

        double[] now = [a - b, drive, a + b];
        if (s.FastCount != _line)
        {
            var stamp = time.GetTimestamp();
            if (_at is { } before && time.GetElapsedTime(before, stamp) is var step && step <= LongestStep)
            {
                if (step >= ShortestStep)
                {
                    var blend = 1 - Math.Exp(-step.TotalSeconds / PushEase);
                    for (var i = 0; i < 3; i++)
                    {
                        _push[i] += (((now[i] - _last[i]) / step.TotalSeconds) - _push[i]) * blend;
                    }

                    Keep(now, stamp, s.FastCount);
                }
            }
            else
            {
                Array.Clear(_push);
                Keep(now, stamp, s.FastCount);
            }
        }

        var zeros = s.ZerosInUse ?? new Devices.BalanceZeros(rules.ZeroRoll, rules.ZeroPitch);
        double? roll = s.Roll is { } r ? Devices.BalanceRules.AngleChange(r, zeros.Roll) : null;
        double? pitch = s.Pitch is { } p ? Devices.BalanceRules.AngleChange(p, zeros.Pitch) : null;
        return new AxesFrame(
            new(Axis.Roll, roll, now[0], _push[0]),
            new(Axis.Pitch, pitch, now[1], _push[1]),
            new(Axis.Yaw, null, now[2], _push[2]),
            Live: true);
    }

    private void Keep(double[] now, long stamp, long line)
    {
        now.CopyTo(_last, 0);
        _at = stamp;
        _line = line;
    }

    private void Forget()
    {
        Array.Clear(_push);
        _at = null;
        _line = -1;
    }
}

/// <summary>
/// How a lean is drawn. A robot that balances leans by a degree or two, which no picture shows; so small leans are
/// drawn larger, and the picture says so. A robot lying down is drawn as it lies.
/// </summary>
public static class LeanDrawing
{
    /// <summary>Leans up to <see cref="Knee"/> degrees are drawn this many times larger.</summary>
    public const double Gain = 4;

    /// <summary>Up to here the gain applies; from here to Gain × Knee the drawing stays at Gain × Knee.</summary>
    public const double Knee = 10;

    /// <summary>The picture never tips the robot through the floor.</summary>
    public const double Most = 90;

    /// <summary>Degrees in the drawing for a lean in degrees: never smaller than the lean, never falling as it grows.</summary>
    public static double Shown(double lean)
    {
        var size = Math.Abs(lean);
        var shown = size <= Knee ? size * Gain : Math.Max(Gain * Knee, size);
        return Math.CopySign(Math.Min(shown, Most), lean);
    }
}

/// <summary>
/// The robot's shape for its picture, in millimetres, body frame: x forward, y to its left, z up, the origin where
/// the drive wheel touches the floor. The same numbers as <c>model/dimensions.json</c>, from which the
/// renders are built (a test compares the two). The drive wheel's size is measured (bench day 2, 66 mm
/// across); that the reaction wheels lean like a roof is what the owner saw on bench day 6; the angle is from
/// the robot's documents; <b>the rest is by the pictures</b> (S27: photographs and the outline drawing were looked at for shape and
/// proportion, nothing was traced or copied), so about right and not measured. The robot is drawn without the shrouds of its reaction wheels.
/// </summary>
public static class RobotShape
{
    public const double DriveWheelRadius = 33;

    /// <summary>The tyre is round in section, like a small bicycle tyre: this wide, on a rim of this radius.</summary>
    public const double DriveWheelWidth = 17;
    public const double DriveRimRadius = 23;

    /// <summary>The body is two upright plates side by side, the drive wheel between them: each this far to the front and to the back.</summary>
    public const double PlateHalfLength = 77;

    /// <summary>The middle of each plate from the middle of the robot.</summary>
    public const double PlateHalfGap = 14;
    public const double PlateThickness = 3;

    /// <summary>The plates' lower and upper edge above the floor.</summary>
    public const double PlateBottom = 23;
    public const double PlateTop = 179;

    /// <summary>The upper front corner is cut off at 45 degrees.</summary>
    public const double PlateCornerCut = 34;

    /// <summary>Both lower corners are cut off: this far along the lower edge, and this far up.</summary>
    public const double PlateFootCutLength = 36;
    public const double PlateFootCutHeight = 26;

    /// <summary>The step at the upper rear, where the control board sits: it is at the back (the owner, 2026-12-22).</summary>
    public const double PlateNotchLength = 60;
    public const double PlateNotchDepth = 42;
    public const double ReactionWheelRadius = 47.5;
    public const double ReactionWheelWidth = 6;
    public const double ReactionWheelHeight = 89;

    /// <summary>A's hub is this far in front of the middle, B's this far behind it (bench day 6).</summary>
    public const double ReactionWheelOffset = 31;

    /// <summary>Each reaction wheel leans this far from vertical, like a roof: tops together, bottoms apart.</summary>
    public const double ReactionWheelTilt = 30;

    /// <summary>Where the picture takes the robot's weight to be: above the wheel's contact point.</summary>
    public const double WeightHeight = 100;
}