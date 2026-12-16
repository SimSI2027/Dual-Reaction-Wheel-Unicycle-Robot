using System.Globalization;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>
/// The fourth settings page tells which firmware the robot runs (docs/devices/unicycle/protocol.md,
/// "Reworked firmware"). The program the robot came with shows <c>300 100 0 0 0</c>: the two zeros
/// times 100 and three unused numbers. A reworked firmware puts its version, the reason for its
/// last refusal or stop, and its flags into those three:
/// <c>G&lt;roll zero&gt; H&lt;pitch zero&gt; I&lt;version&gt; J&lt;reason&gt; K&lt;flags&gt;</c>.
/// The app only reads this page while it turns the pages anyway; it sends nothing to find out.
/// </summary>
public static class UnicycleFirmware
{
    /// <summary>The first version that reports itself. Anything below is not a version.</summary>
    public const int FirstVersion = 100;

    /// <summary>The app knows the features of this major version only.</summary>
    public const int KnownMajor = 1;

    /// <summary>Settings came from the firmware's own saved block.</summary>
    public const int FlagSaved = 1;

    /// <summary>The saved block was unreadable or invalid: the built-in settings are in use.</summary>
    public const int FlagDefaults = 2;

    /// <summary>The zeros in RAM differ from the stored ones: calibrated, not saved.</summary>
    public const int FlagCalibrated = 4;

    /// <summary>The last reset was the watchdog.</summary>
    public const int FlagWatchdog = 8;

    /// <summary>
    /// The last calibration was refused or cancelled: not calm enough, more than 2° from the factory zeros, or
    /// ended by a stop, a direction or a fault. The next calibration that is taken clears it.
    /// </summary>
    public const int FlagCalibrationRefused = 16;

    private const int AllFlags = FlagSaved | FlagDefaults | FlagCalibrated | FlagWatchdog | FlagCalibrationRefused;

    /// <summary>A calibrated zero stays within this of the factory zeros (the firmware's own rule).</summary>
    public const double ZeroRange = 2.0;

    /// <summary>Without a command for this long, a reworked firmware switches its motors off.</summary>
    public static readonly TimeSpan DeadMan = TimeSpan.FromSeconds(3);

    /// <summary>The calibration averages this long.</summary>
    public static readonly TimeSpan CalibrationTime = TimeSpan.FromSeconds(5);

    private static readonly IReadOnlyList<FirmwareLimit> ReworkedLimits = [new(72, "for 0.5 s"), new(85, "at once")];
    private static readonly IReadOnlyList<FirmwareLimit> ReworkedDriveLimits = [new(25, "for 0.5 s"), new(40, "at once")];

    /// <summary>
    /// The firmware behind this page, or null when it is not the fourth page. <paramref name="factory"/> are
    /// the zeros the robot came with.
    /// </summary>
    public static FirmwareInfo? Read(TuningSnapshot page, BalanceRules factory)
    {
        if (page.Items.Count != 5)
        {
            return null;
        }

        Span<int> v = stackalloc int[5];
        for (var i = 0; i < v.Length; i++)
        {
            if (!int.TryParse(page.Items[i].Value, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out v[i]))
            {
                return null;
            }
        }

        var (roll, pitch) = (v[0] / 100.0, v[1] / 100.0);
        if (v[2] == 0 && v[3] == 0 && v[4] == 0)
        {
            // The stock program: only with the zeros it came with. Other numbers here are some other page.
            return roll.Equals(factory.ZeroRoll) && pitch.Equals(factory.ZeroPitch)
                ? new FirmwareInfo { ZeroRoll = roll, ZeroPitch = pitch }
                : null;
        }

        // Pages 1 to 3 never look like this. Page 1 and 2: the third number stays below 100 (33 and 3, half to
        // 1.5 times). Page 3 can show 100 there (drive I), but its first number is 25 to 75, so its "zero"
        // would be more than 2° from the factory one.
        if (v[2] < FirstVersion || v[2] > 999 || v[3] is < 0 or > 99 || v[4] < 0 || (v[4] & ~AllFlags) != 0
            || Math.Abs(roll - factory.ZeroRoll) > ZeroRange + 0.005 || Math.Abs(pitch - factory.ZeroPitch) > ZeroRange + 0.005)
        {
            return null;
        }

        var known = v[2] / 100 == KnownMajor;
        return new FirmwareInfo
        {
            Version = v[2],
            Reason = v[3],
            ReasonText = v[3] == 0 ? null : DescribeReason(v[3]),
            ReasonIsRefusal = v[3] is >= 20 and <= 29,
            Flags = v[4],
            FlagTexts = DescribeFlags(v[4]),
            ZeroRoll = roll,
            ZeroPitch = pitch,
            ZeroCalibrated = (v[4] & FlagCalibrated) != 0,
            CalibrationRefused = (v[4] & FlagCalibrationRefused) != 0,
            DeadMan = known ? DeadMan : null,
            StartChecks = known,
            CanCalibrate = known,
            WheelLimits = known ? ReworkedLimits : [],
            DriveLimits = known ? ReworkedDriveLimits : [],
        };
    }

    /// <summary>Why the firmware refused a start or stopped by itself, in the owner's words.</summary>
    public static string DescribeReason(int reason) => reason switch
    {
        0 => "nothing to report",
        1 => "it leaned more than 15° from its zeros",
        2 => "the battery was below 22.2 V for 5 seconds",
        3 => "a reaction wheel ran too fast",
        4 => "a reaction wheel was at full power for too long",
        5 => "the drive wheel ran too fast",
        6 => "the drive motor was at full power for too long",
        7 => "no command arrived for 3 seconds (its dead-man)",
        8 => "its angle sensor stopped, jumped or gave no number",
        9 => "its watchdog restarted it",
        10 => "its control loop ran late",
        20 => "start refused: it was not within 3° of its zeros",
        21 => "start refused: it was still moving (more than 1.5° in half a second)",
        22 => "start refused: a wheel was turning",
        23 => "start refused: the battery was below 23.0 V",
        24 => "start refused: its angles had not settled since it was switched on",
        25 => "start refused: it was busy saving its settings",
        _ => string.Create(CultureInfo.InvariantCulture, $"a reason this app does not know (code {reason})"),
    };

    private static List<string> DescribeFlags(int flags)
    {
        var texts = new List<string>();
        if ((flags & FlagSaved) != 0)
        {
            texts.Add("settings from its own saved block");
        }

        if ((flags & FlagDefaults) != 0)
        {
            texts.Add("no saved settings (none saved yet, or unreadable): built-in settings in use");
        }

        if ((flags & FlagCalibrated) != 0)
        {
            texts.Add("balance zero calibrated, not saved");
        }

        if ((flags & FlagWatchdog) != 0)
        {
            texts.Add("last reset was its watchdog");
        }

        if ((flags & FlagCalibrationRefused) != 0)
        {
            texts.Add("last calibration refused or cancelled");
        }

        return texts;
    }
}
