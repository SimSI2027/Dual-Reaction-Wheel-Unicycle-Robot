using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Telemetry;

/// <summary>How close a wheel is to the speed at which a run is stopped.</summary>
public enum WheelBand
{
    Calm,

    /// <summary>Close to the stop limit in force.</summary>
    Warning,

    /// <summary>At or above the stop limit.</summary>
    Limit,
}

/// <summary>
/// The dial of one wheel: where the warning starts, where a run is stopped and by whom, and where the
/// firmware itself stops when it says so. Speeds are the numbers of the status line, without sign.
/// </summary>
public sealed record WheelScale
{
    public required int FullScale { get; init; }

    /// <summary>Null: nothing stops this wheel, so it has no bands.</summary>
    public int? Warning { get; init; }

    public int? Stop { get; init; }

    /// <summary>"the app" or "the firmware".</summary>
    public string StopBy { get; init; } = "the app";

    /// <summary>The app ends the run at <see cref="Stop"/> itself, not only above it.</summary>
    public bool AtStop { get; init; }

    /// <summary>The firmware's own limits, lowest first; empty when it has none or did not say.</summary>
    public IReadOnlyList<FirmwareLimit> Firmware { get; init; } = [];

    public WheelBand Classify(int? speed) =>
        speed is not { } s || Stop is not { } stop ? WheelBand.Calm
        : Math.Abs(s) >= stop ? WheelBand.Limit
        : Math.Abs(s) >= (Warning ?? stop) ? WheelBand.Warning
        : WheelBand.Calm;

    /// <summary>
    /// The reaction wheels: the app stops a run at one speed while standing and at a higher one while a turn is held.
    /// The warning starts at the profile's warning speed, or at three quarters of the limit in force when that is lower.
    /// A firmware that stops by itself below the app's limit (while a turn is held: 85 against 100) is the one
    /// that ends the run there, so its limit is the one in force.
    /// </summary>
    /// <param name="benchDay">The limit of the bench day setting in force (<see cref="BenchDay.WheelLimit"/>); null while it is off. It only lowers.</param>
    public static WheelScale Flywheels(BalanceRules rules, FirmwareInfo? firmware, bool turning, int? benchDay = null)
    {
        var stop = Math.Min(rules.WheelLimit(turning, firmware?.WheelRoom ?? 0), benchDay ?? int.MaxValue);
        var limits = firmware?.WheelLimits ?? [];
        var byFirmware = limits.Count > 0 && limits[^1].Speed < stop;
        if (byFirmware)
        {
            stop = limits[^1].Speed;
        }

        return new WheelScale
        {
            FullScale = rules.WheelFullScale,
            Warning = Math.Min(rules.WarnWheel, stop * 3 / 4),
            Stop = stop,
            StopBy = byFirmware ? "the firmware" : "the app",
            AtStop = !byFirmware && benchDay == BenchDay.WheelAtOnce,
            Firmware = limits,
        };
    }

    /// <summary>The drive wheel: the app has no limit on it; a firmware that has is shown.</summary>
    public static WheelScale DriveWheel(BalanceRules rules, FirmwareInfo? firmware)
    {
        var limits = firmware?.DriveLimits ?? [];
        return limits.Count == 0
            ? new WheelScale { FullScale = rules.DriveFullScale }
            : new WheelScale { FullScale = rules.DriveFullScale, Warning = limits[0].Speed, Stop = limits[^1].Speed, StopBy = "the firmware", Firmware = limits };
    }

    /// <summary>"the app stops above 60", "the firmware stops at 85": each as it compares.</summary>
    public string StopText => Stop is null ? "no limit" : string.Create(CultureInfo.CurrentCulture, $"{StopBy} stops {(StopBy == "the app" && !AtStop ? "above" : "at")} {Stop}");

    /// <summary>"Warning from 45, the app stops above 60. Firmware: 72 for 0.5 s, 85 at once." The firmware's own limits are always named when it has any.</summary>
    public string Legend
    {
        get
        {
            var c = CultureInfo.CurrentCulture;
            var own = Stop is null ? "No limit" : string.Create(c, $"Warning from {Warning}, {StopText}");
            return Firmware.Count == 0
                ? own + "."
                : string.Create(c, $"{own}. Firmware: {string.Join(", ", Firmware.Select(f => string.Create(c, $"{f.Speed} {f.For}")))}.");
        }
    }
}

/// <summary>One wheel as the display shows it.</summary>
public sealed record WheelReading(string Name, int? Speed, int? Peak, WheelBand Band, WheelScale Scale)
{
    public string SpeedText => Speed?.ToString(CultureInfo.CurrentCulture) ?? "—";

    /// <summary>"peak 42", with its sign; empty before the first reading.</summary>
    public string PeakText => Peak is { } p ? string.Create(CultureInfo.CurrentCulture, $"peak {p}") : string.Empty;

    public string BandText => Band switch
    {
        WheelBand.Limit => $"at the limit, {Scale.StopText}",
        WheelBand.Warning => "close to the limit",
        _ => Speed is null ? "no reading" : Speed == 0 ? "still" : "calm",
    };

    /// <summary>Which way a positive and a negative reading turn this wheel, in words, as the real wheel turns and the drawing shows it.</summary>
    public string Positive { get; init; } = "clockwise";

    public string Negative { get; init; } = "anticlockwise";

    /// <summary>The sign in words.</summary>
    public string DirectionText => Speed switch
    {
        null or 0 => string.Empty,
        > 0 => Positive,
        _ => Negative,
    };

    /// <summary>For a screen reader: "Reaction wheel A: 47, anticlockwise seen from its motor, close to the limit, peak 52".</summary>
    public string Spoken => Speed is null
        ? $"{Name}: no reading"
        : string.Join(", ", new[] { $"{Name}: {SpeedText}", DirectionText, BandText, PeakText }.Where(t => t.Length > 0));
}

/// <summary>All wheels at one moment.</summary>
public sealed record WheelsFrame(WheelReading A, WheelReading B, WheelReading Drive, bool Live, bool Turning)
{
    public IEnumerable<WheelReading> All => [A, B, Drive];

    public WheelBand Worst => All.Max(w => w.Band);

    /// <summary>"Warning from 45, the app stops above 60 (now, standing). ..."</summary>
    public string Legend => $"Reaction wheels, {(Turning ? "while turning" : "standing")}: {A.Scale.Legend} Drive wheel: {Drive.Scale.Legend}";

    public string Spoken => Live ? string.Join(". ", All.Select(w => w.Spoken)) + "." : "No live readings.";
}

/// <summary>
/// Turns status lines into what the wheel display shows: the band of each wheel, the peak since the last
/// reset, and one sentence for screen readers that changes rarely. Receive only.
/// </summary>
public sealed class WheelMonitor(TimeProvider time)
{
    /// <summary>
    /// A positive reading turns a reaction wheel anticlockwise for one who looks at it along its axle from its motor's side: wheel A from
    /// the front, wheel B from behind (model/README.md: a positive turn about the axle that points outwards and up). It rolls the drive wheel forward.
    /// </summary>
    public const string FromMotor = "anticlockwise seen from its motor";
    public const string FromMotorBack = "clockwise seen from its motor";

    /// <summary>The sentence for screen readers changes at most this often, except when a wheel reaches its limit.</summary>
    public static readonly TimeSpan AnnounceEvery = TimeSpan.FromSeconds(3);

    private IDeviceProfile? _profile;
    private int? _peakA;
    private int? _peakB;
    private int? _peakDrive;
    private long _line = -1;
    private long? _announcedAt;
    private WheelBand _announcedBand;
    private string _announced = string.Empty;

    /// <summary>What a screen reader is told; see <see cref="AnnounceEvery"/>.</summary>
    public string Announcement { get; private set; } = string.Empty;

    /// <summary>The peaks start again: by the button, at a new connection and when a run starts.</summary>
    public void ResetPeaks()
    {
        _peakA = _peakB = _peakDrive = null;
        _line = -1;
    }

    /// <summary>Null for a device without reaction wheels.</summary>
    /// <param name="benchDay">The limit of the bench day setting in force; null while it is off.</param>
    public WheelsFrame? Update(TelemetrySnapshot s, bool turning, int? benchDay = null)
    {
        if (s.Profile.Balance is not { } rules)
        {
            _profile = null;
            Announcement = string.Empty;
            return null;
        }

        if (!ReferenceEquals(_profile, s.Profile) || s.FastCount < _line)
        {
            _profile = s.Profile;
            ResetPeaks();
            _announcedAt = null;
            _announced = string.Empty;
            _announcedBand = WheelBand.Calm;
        }

        var live = s.IsLive;
        if (live && s.FastCount != _line)
        {
            _line = s.FastCount;
            _peakA = Larger(_peakA, s.Wheel);
            _peakB = Larger(_peakB, s.WheelB);
            _peakDrive = Larger(_peakDrive, s.Gyro);
        }

        var flywheels = WheelScale.Flywheels(rules, s.Firmware, turning, benchDay);
        var drive = WheelScale.DriveWheel(rules, s.Firmware);
        var frame = new WheelsFrame(
            Read(s.Profile.Labels.Actuator, live ? s.Wheel : null, _peakA, flywheels) with { Positive = FromMotor, Negative = FromMotorBack },
            Read(OtherName(s.Profile.Labels.Actuator), live ? s.WheelB : null, _peakB, flywheels) with { Positive = FromMotor, Negative = FromMotorBack },
            Read(s.Profile.Labels.Rate, live ? s.Gyro : null, _peakDrive, drive) with { Positive = "forward", Negative = "back" },
            live,
            turning);
        Announce(frame);
        return frame;
    }

    private static WheelReading Read(string name, int? speed, int? peak, WheelScale scale) => new(name, speed, peak, scale.Classify(speed), scale);

    /// <summary>"Reaction wheel A" names the first of a pair; the second is B.</summary>
    private static string OtherName(string first) => first.EndsWith(" A", StringComparison.Ordinal) ? first[..^1] + "B" : first + " 2";

    /// <summary>The reading further from zero, with its sign.</summary>
    private static int? Larger(int? peak, int? value) =>
        value is not { } v ? peak : peak is { } p && Math.Abs(p) >= Math.Abs(v) ? p : v;

    private void Announce(WheelsFrame frame)
    {
        var worst = frame.Worst;
        var raised = frame.All.Where(w => w.Band == worst && worst != WheelBand.Calm).ToList();
        var text = !frame.Live ? string.Empty
            : raised.Count == 0 ? "All wheels calm."
            : string.Join(" ", raised.Select(w => string.Create(CultureInfo.CurrentCulture, $"{w.Name} {w.BandText}: {w.SpeedText}.")));
        var same = worst == _announcedBand && (text.Length == 0) == (_announced.Length == 0);
        if (same)
        {
            return; // the numbers move all the time: only a change of band is news
        }

        var now = time.GetTimestamp();
        var urgent = worst == WheelBand.Limit && _announcedBand != WheelBand.Limit;
        if (!urgent && _announcedAt is { } at && time.GetElapsedTime(at, now) < AnnounceEvery)
        {
            return; // said again once the pause is over, if it still holds
        }

        _announcedAt = now;
        _announcedBand = worst;
        _announced = text;
        Announcement = text;
    }
}

/// <summary>
/// The angle of one drawn wheel. Status lines arrive about five times a second; the drawing turns at the
/// screen's rate, so the speed is eased towards the last reading and the angle is its integral.
/// </summary>
public sealed class WheelSpin
{
    /// <summary>Degrees a second in the drawing for a reading of 1: a wheel at 60 turns twice a second.</summary>
    public const double DegreesPerUnit = 12;

    /// <summary>Faster than this the spokes would seem to stand or run backwards at 60 pictures a second.</summary>
    public const double MaxRate = 1440;

    /// <summary>The speed follows a new reading with this time constant, in seconds.</summary>
    public const double Ease = 0.15;

    /// <summary>A longer pause between two pictures counts as this much: no jump after a stall.</summary>
    public const double LongestStep = 0.1;

    private const double Settled = 0.02;

    /// <summary>Degrees, 0 to 360, clockwise for positive readings.</summary>
    public double Angle { get; private set; }

    /// <summary>The eased speed, in the units of the status line.</summary>
    public double Shown { get; private set; }

    /// <summary>The last reading; null or 0 lets the wheel run out.</summary>
    public double Target { get; set; }

    /// <summary>False once it stands and has nothing to follow: the drawing can stop its clock.</summary>
    public bool Moving => Math.Abs(Shown) > Settled || Math.Abs(Target) > Settled;

    public void Advance(double seconds)
    {
        seconds = Math.Clamp(seconds, 0, LongestStep);
        Shown += (Target - Shown) * (1 - Math.Exp(-seconds / Ease));
        if (Math.Abs(Target - Shown) < Settled)
        {
            Shown = Target;
        }

        var turned = Math.Clamp(Shown * DegreesPerUnit, -MaxRate, MaxRate) * seconds;
        Angle = ((Angle + turned) % 360 + 360) % 360;
    }

    /// <summary>Stands at once, at the angle it has: for reduced motion.</summary>
    public void Halt()
    {
        Shown = 0;
        Target = 0;
    }
}
