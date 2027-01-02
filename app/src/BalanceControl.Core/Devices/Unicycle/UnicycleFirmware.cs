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

    /// <summary>The private reworked firmware.</summary>
    public const int ReworkedMajor = 1;

    /// <summary>The open firmware: 2.x, and from 3.0.0 on (F19, 2026-12-28) 3.x, which has every frame of 2.9.4. The app knows the features of these major versions only.</summary>
    public const int OpenMajor = 2;

    /// <summary>The last major version of the open firmware that the app knows.</summary>
    public const int OpenMajorLast = 3;

    /// <summary>A version of the open firmware that the app knows: 2.0.0 to 3.9.9. The robot's own program shows no version at all.</summary>
    public static bool IsOpenVersion(int version) => version / 100 is >= OpenMajor and <= OpenMajorLast;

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

    // From here on only on page 5 of the open firmware 2.x: its page 4 carries the flags up to 16.
    public const int FlagTurning = 32;
    public const int FlagCalibrating = 64;

    /// <summary>The last command or settings frame was refused; the next one taken clears it.</summary>
    public const int FlagRefused = 128;

    public const int FlagHardwareFault = 256;
    public const int FlagInternalClock = 512;
    public const int FlagTrial = 1024;
    public const int FlagWentBack = 2048;

    /// <summary>2.3.0 on: a drive ended by itself, at a wall or with its reaction wheels used up; cleared when the stick is released.</summary>
    public const int FlagBumped = 4096;

    /// <summary>2.5.0 on: it is coming home; from 2.7.0 on also: it drives by distance.</summary>
    public const int FlagHoming = 16384;

    /// <summary>
    /// 2.9.1 on (SF-6): the link was lost in this run; it ended what it was doing, holds its place and balances on. Up until 5 s after the first
    /// frame of the next connection, and gone with the end of the run: it proves that the run the app left is still on.
    /// </summary>
    public const int FlagLinkHeld = 32768;

    /// <summary>The start was refused because the firmware is on trial.</summary>
    public const int ReasonNotConfirmed = 28;

    /// <summary>Every refusal's sentence begins with this.</summary>
    public const string Refused = "start refused: ";

    /// <summary>The marks of pages 5 and 6.</summary>
    private const int FlagsPage = 5;
    private const int BeltPage = 6;

    private const int PageFourFlags = FlagSaved | FlagDefaults | FlagCalibrated | FlagWatchdog | FlagCalibrationRefused;

    /// <summary>A calibrated zero stays within this of the factory zeros (the firmware's own rule).</summary>
    public const double ZeroRange = 2.0;

    /// <summary>Without a command for this long, a reworked firmware switches its motors off.</summary>
    public static readonly TimeSpan DeadMan = TimeSpan.FromSeconds(3);

    /// <summary>The same from the open firmware 2.2.0 on (F6): as short as the app's own rhythm of frames allows.</summary>
    public static readonly TimeSpan ShortDeadMan = TimeSpan.FromSeconds(1);

    /// <summary>The first open firmware with <see cref="ShortDeadMan"/>, and with the wide start (firmware-spec SF-13, F6).</summary>
    public const int FirstWithShortDeadMan = 220;

    /// <summary>
    /// 2.9.1 on (SF-6, the owner's approval of 2026-12-26): a lost link no longer drops the robot. After <see cref="ShortDeadMan"/> without a frame
    /// it ends its order and holds its place; only after this long do its motors go off.
    /// </summary>
    public static readonly TimeSpan HoldsFor = TimeSpan.FromSeconds(63);

    /// <summary>The first open firmware that holds its place without a link.</summary>
    public const int FirstThatHolds = 291;

    /// <summary>How long this version goes on without a command until it switches its motors off.</summary>
    public static TimeSpan DeadManOf(int version) => !IsOpenVersion(version) || version < FirstWithShortDeadMan ? DeadMan
        : version >= FirstThatHolds ? HoldsFor : ShortDeadMan;

    /// <summary>The calibration averages this long.</summary>
    public static readonly TimeSpan CalibrationTime = TimeSpan.FromSeconds(5);

    /// <summary>The open firmware waits for calm first: up to 10 s more.</summary>
    public static readonly TimeSpan OpenCalibrationTime = TimeSpan.FromSeconds(15);

    private static readonly IReadOnlyList<FirmwareLimit> ReworkedLimits = [new(72, "for 0.5 s"), new(85, "at once")];
    private static readonly IReadOnlyList<FirmwareLimit> OpenLimits = [new(90, "for 1 s"), new(100, "for 0.5 s"), new(110, "at once")];
    private static readonly IReadOnlyList<FirmwareLimit> Open200Limits = [new(60, "for 1 s"), new(72, "for 0.5 s"), new(85, "at once")];
    private static readonly IReadOnlyList<FirmwareLimit> Open292Limits = [new(110, "for 1 s"), new(120, "for 0.5 s"), new(130, "at once")];

    /// <summary>
    /// The first open firmware whose reaction wheel stops are 20 higher (firmware-spec SF-3; the owner's decision of 2026-12-27, session F16),
    /// and with which the app's own limits are <see cref="MoreRoom"/> higher too.
    /// </summary>
    public const int FirstWithMoreRoom = 292;

    /// <summary>What <see cref="FirstWithMoreRoom"/> adds to the app's reaction wheel limits.</summary>
    public const int MoreRoom = 20;

    /// <summary>The first open firmware with the reaction wheel limits of F3 (decision CD-22).</summary>
    private const int FirstWithHigherLimits = 201;

    /// <summary>The first open firmware that sends its fast data over Bluetooth when asked (firmware-spec PR-19).</summary>
    public const int FirstWithFastData = 204;

    /// <summary>The first open firmware whose fast data tells what the control law learned: a law frame in every other state frame's place.</summary>
    public const int FirstWithLawFrame = 211;

    /// <summary>
    /// The first open firmware with the black box, the choice of laws, curves and the feel for a wall (F7; firmware-spec PR-22 and PR-23). It
    /// decides for itself how far its reaction wheels may go in a turn or a curve, so the app leaves those to it.
    /// </summary>
    public const int FirstWithLaws = 230;

    /// <summary>The first open firmware that waits for the moment to start, keeps its wheels in every turn and gives its black box slot by slot (F8).</summary>
    public const int FirstThatWaits = 240;

    /// <summary>The first open firmware that holds its home and comes back to it (F9; firmware-spec PR-24).</summary>
    public const int FirstThatComesHome = 250;

    /// <summary>The first open firmware that drives by distance (F11; firmware-spec PR-25).</summary>
    public const int FirstThatDrivesByDistance = 270;

    /// <summary>The first open firmware that takes the gyro's scale (F17; firmware-spec PR-26).</summary>
    public const int FirstWithGyroScale = 293;

    /// <summary>
    /// Open firmware 3.0.0 (the owner's order F19, 2026-12-28): it learns its belt's slack and its drive's friction by itself and is told neither; it holds
    /// its place more firmly in a turn, dashes at 0.33 m/s, and its drive wheel's stops are at 38 counts a tick for 0.5 s and 55 for 0.05 s. No new frame.
    /// </summary>
    public const int FirstThatLearns = 300;

    /// <summary>
    /// Open firmware 3.1.0 (the owner's order F20, 2026-12-28): the lab (command 67), sets of the standing wheel's hold, arcs (a turn asked for while
    /// a drive by distance rolls), the sprint at 0.5 m/s, and notes above 15.
    /// </summary>
    public const int FirstWithLab = 310;

    /// <summary>
    /// Open firmware 3.1.1 (the owner's order F21, 2026-12-28): seven sets of the hold, the hum and the simple laws among them; the lab tells each set as
    /// it begins; an arc of 45 cm is taken with none before it. Flight 8 is flown with nothing older.
    /// </summary>
    public const int FirstWithSimpleLaws = 311;

    /// <summary>
    /// Open firmware 3.1.2 (the owner's order F22, 2026-12-28): it tells after each drive how hard rolling pulled it to one side (note 24), and it finds
    /// a balance point up to 4.5° from the stored one sideways by itself, at the start as well (a weight on one side). Flight 9 is flown with nothing older.
    /// </summary>
    public const int FirstThatFindsItsBalance = 312;

    /// <summary>
    /// Open firmware 3.2.0 (the owner's order F23, 2026-12-28): the algorithm, a law computed from the robot's model, as the hold's sets 2 and 3 beside the
    /// old law's 0 and 1; the lab's program 3 compares them in pairs and program 1 tunes the winner's numbers. Flight 9 is flown with nothing older.
    /// </summary>
    public const int FirstWithAlgorithm = 320;

    /// <summary>
    /// Open firmware 3.3.0 (the owner's order F24, 2026-12-29): the hold's set 4, the algorithm that takes every order at once, the newest one first; the
    /// lab's program 3 compares sets 2 and 4 with set 1, and its program 2 asked for in a drive by distance is one small push. Its black box has records of 24 bytes.
    /// </summary>
    public const int FirstThatAnswers = 330;

    /// <summary>
    /// Open firmware 3.4.0 (the owner's order F25, 2026-12-29): the hold's set 5, which brakes every drive hard and is on after switch-on; sets 0 to 4 are 3.3.0's.
    /// The robot's own tilt stop is 20° front to back while it brakes. Flight 10's long runs in blocks are flown with nothing older. No frame is new.
    /// </summary>
    public const int FirstThatRides = 340;

    /// <summary>
    /// Open firmware 3.5.0 (the owner's order F26, 2026-12-30): the hold's set 6, set 5 with its arcs steered by a plan and a law; set 5 is still on after switch-on, and
    /// sets 0 to 5 are 3.4.0's. Flight 10 is flown with nothing older: its run B flies sets 5 and 6 in pairs. No frame is new.
    /// </summary>
    public const int FirstWithArcLaw = 350;

    /// <summary>
    /// Open firmware 3.6.0 (the owner's order F27, 2026-12-30): the hold's set 7, on after switch-on. It plans its speed by the room its wheel needs to catch the
    /// body (the drive's command may go to 7,000 only for a catch), keeps its direction through a warming gyro and through the hands, lets an arc wait for the law's
    /// speed and makes up one that the next order cut. Sets 0 to 6 are 3.5.0's. Flight 11 is flown with nothing older. No frame is new: <c>67 01 07</c> chooses the set.
    /// </summary>
    public const int FirstWithRoom = 360;

    /// <summary>
    /// Open firmware 3.7.0 (the owner's order F28, 2026-12-30: "lean, lean, and more leaning"): the hold's set 8, on after switch-on, which plans by its lean (10.5°
    /// front to back, 12° into an arc) and whose guard judges the body against the plan. Sets 2, 3, 4 and 6, the lab's programs 1, 3 and 4 and command 68 are gone
    /// for room; sets 1, 5 and 7 are 3.6.0's. Three frames are new (firmware-spec PR-33 to PR-35): <c>69</c> the limit run, <c>6A</c> the true place and heading,
    /// <c>6B</c> the drive's PWM at 10 or 20 kHz. The fast data has its leans in steps of 0.02°, to ±40.94°. Flight 12 is flown with nothing older.
    /// </summary>
    public const int FirstWithLean = 370;

    /// <summary>The sets of the hold a firmware from <see cref="FirstWithLean"/> on has: the old law without and with the hum, the one that rides, the one that keeps room, the lean.</summary>
    public static IReadOnlyList<int> SetsOfLean { get; } = [0, 1, 5, 7, 8];

    /// <summary>The set to ask a firmware of this version for in place of <paramref name="set"/>: from 3.7.0 on a set that is gone is its nearest that stays (6: 7; 4: 5; 2 and 3: 1).</summary>
    public static int SetFor(int version, int set) =>
        version >= FirstWithMap ? (SetsOfMap.Contains(set) ? set : set is >= 4 and <= 7 ? 8 : 1)
        : version >= FirstWithSilk ? (SetsOfSilk.Contains(set) ? set : set is >= 4 and <= 7 ? 8 : set == 11 ? 10 : 1)
        : version >= FirstWithFence ? (SetsOfFence.Contains(set) ? set : set is >= 4 and <= 7 ? 8 : set == 10 ? 9 : 1)
        : version < FirstWithLean || SetsOfLean.Contains(set) ? set : set switch { 6 => 7, 4 => 5, _ => 1 };

    /// <summary>
    /// Open firmware 3.8.0 (the owner's order F29, 2026-12-31: "A FENCE, FIRST, IN THE FIRMWARE"): the landing is told once (<c>6C 0C</c> to <c>6C 0F</c>) and the
    /// robot keeps itself inside it; the hold's set 9, on after switch-on, leans by the speed that is left and steers under the fall; rules are dials
    /// (<c>6C DD VV</c>, firmware-spec PR-36). Sets 5 and 7 and command 6A are gone for room; set 8 is 3.7.0's. Flight 13 is flown with nothing older.
    /// </summary>
    public const int FirstWithFence = 380;

    /// <summary>The sets of the hold a firmware from <see cref="FirstWithFence"/> on has: the old law without and with the hum, 3.7.0's lean, the fence's ride. One that is gone is 8 (4 to 7) or 1.</summary>
    public static IReadOnlyList<int> SetsOfFence { get; } = [0, 1, 8, 9];

    /// <summary>
    /// Open firmware 3.9.0 (the owner's order F30, 2027-01-01: "SILK AND LONG RUNS"): the hold's set 10, on after switch-on, doubts its heading by what causes the
    /// doubt, stays where it stands calmly within 6 cm, ends steep circles on target and flies the endless eight (three full circles asked in turn while a drive
    /// rolls: frames the app had). No frame is new but the set's own (<c>67 01 0A</c>); set 9 is 3.8.0's. Flight 14 is flown with nothing older.
    /// </summary>
    public const int FirstWithSilk = 390;

    /// <summary>The sets of the hold a firmware from <see cref="FirstWithSilk"/> on has: the old law without and with the hum, 3.7.0's lean, the fence's ride, silk.</summary>
    public static IReadOnlyList<int> SetsOfSilk { get; } = [0, 1, 8, 9, 10];

    /// <summary>
    /// Open firmware 3.9.1 (the owner's order F32, 2027-01-01: "THE MAP AND THE RING"): the hold's set 11, on after switch-on. It takes command 6A again (the true
    /// place and heading, now the owner's word at home: "this is home, and straight"), judges a drive by distance no further than its own end, comes home after a
    /// knock it felt, and flies the ring: three full circles asked the same way while a drive rolls are rounds on one circle, with a change of direction through its
    /// middle when the reaction wheels ask for it. No frame is new but the set's own (<c>67 01 0B</c>) and three radii (<c>67 02 28</c>, <c>23</c>, <c>19</c>); set 10
    /// is 3.9.0's. Flight 14 is flown with nothing older.
    /// </summary>
    public const int FirstWithMap = 391;

    /// <summary>The sets of the hold a firmware from <see cref="FirstWithMap"/> on has.</summary>
    public static IReadOnlyList<int> SetsOfMap { get; } = [0, 1, 8, 9, 10, 11];

    private static readonly IReadOnlyList<FirmwareLimit> ReworkedDriveLimits = [new(25, "for 0.5 s"), new(40, "at once")];

    /// <summary>
    /// The firmware behind this page, or null when it is not the fourth page. <paramref name="factory"/> are
    /// the zeros the robot came with.
    /// </summary>
    public static FirmwareInfo? Read(TuningSnapshot page, BalanceRules factory)
    {
        Span<int> v = stackalloc int[5];
        if (!TryNumbers(page, v))
        {
            return null;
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
        if (v[2] < FirstVersion || v[2] > 999 || v[3] is < 0 or > 99 || v[4] < 0 || (v[4] & ~PageFourFlags) != 0
            || Math.Abs(roll - factory.ZeroRoll) > ZeroRange + 0.005 || Math.Abs(pitch - factory.ZeroPitch) > ZeroRange + 0.005)
        {
            return null;
        }

        var open = IsOpenVersion(v[2]);
        var known = open || v[2] / 100 == ReworkedMajor;
        return new FirmwareInfo
        {
            Version = v[2],
            Reason = v[3],
            ReasonText = v[3] == 0 ? null : DescribeReason(v[3], open, open ? v[2] : 0),
            ReasonIsRefusal = v[3] is >= 20 and <= 29,
            Flags = v[4],
            FlagTexts = DescribeFlags(v[4]),
            ZeroRoll = roll,
            ZeroPitch = pitch,
            ZeroCalibrated = (v[4] & FlagCalibrated) != 0,
            CalibrationRefused = (v[4] & FlagCalibrationRefused) != 0,
            DeadMan = known ? DeadManOf(v[2]) : null,
            StartChecks = known,
            WideStart = open && v[2] >= FirstWithShortDeadMan,
            CanCalibrate = known,
            OpenCommands = open,
            FastData = open && v[2] >= FirstWithFastData,
            Laws = open && v[2] >= FirstWithLaws,
            WaitsToStart = open && v[2] >= FirstThatWaits,
            ComesHome = open && v[2] >= FirstThatComesHome,
            DrivesByDistance = open && v[2] >= FirstThatDrivesByDistance,
            HoldsWithoutLink = open && v[2] >= FirstThatHolds,
            TakesGyroScale = open && v[2] >= FirstWithGyroScale,
            HasLab = open && v[2] >= FirstWithLab,
            FindsBalance = open && v[2] >= FirstThatFindsItsBalance,
            CalibrationTime = open ? OpenCalibrationTime : CalibrationTime,
            WheelLimits = open ? (v[2] >= FirstWithMoreRoom ? Open292Limits : v[2] >= FirstWithHigherLimits ? OpenLimits : Open200Limits) : known ? ReworkedLimits : [],
            WheelRoom = open && v[2] >= FirstWithMoreRoom ? MoreRoom : 0,
            DriveLimits = known ? ReworkedDriveLimits : [],
        };
    }

    /// <summary>
    /// Page 5 of the open firmware: <c>5 flags 0 0 0</c>, or null for any other page. No page of gains has 0 in its last
    /// three numbers, and the stock program's fourth page begins with 300.
    /// </summary>
    public static int? ReadAllFlags(TuningSnapshot page)
    {
        Span<int> v = stackalloc int[5];
        return TryNumbers(page, v) && v[0] == FlagsPage && v[1] is >= 0 and <= 0xFFFF && v[2] == 0 && v[3] == 0 && v[4] == 0 ? v[1] : null;
    }

    /// <summary>
    /// Page 6 of the open firmware: <c>slack change 0 0 6</c>, or null for any other page. The values must lie within the
    /// firmware's bounds: a settings frame goes out only while this page is shown, so nothing else may look like it.
    /// </summary>
    public static BeltSettings? ReadBelt(TuningSnapshot page)
    {
        Span<int> v = stackalloc int[5];
        return TryNumbers(page, v) && v[2] == 0 && v[3] == 0 && v[4] == BeltPage
            && BeltSettings.Allowed(BeltValue.Slack, v[0]) && BeltSettings.Allowed(BeltValue.MaxChange, v[1])
            ? new BeltSettings(v[0], v[1])
            : null;
    }

    /// <summary>Page 6 as the robot shows it with these values.</summary>
    internal static TuningSnapshot BeltPageOf(BeltSettings belt) => UnicycleProfile.Page(belt.Slack, belt.MaxChange, 0, 0, BeltPage);

    private static bool TryNumbers(TuningSnapshot page, Span<int> numbers)
    {
        if (page.Items.Count != numbers.Length)
        {
            return false;
        }

        for (var i = 0; i < numbers.Length; i++)
        {
            if (!int.TryParse(page.Items[i].Value, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out numbers[i]))
            {
                return false;
            }
        }

        return true;
    }

    /// <summary>Why the firmware refused a start or stopped by itself, in the owner's words.</summary>
    /// <param name="open">The open firmware 2.x: its start window is another one than that of 1.x.</param>
    /// <param name="version">The firmware's version as one number (2.4.0 is 240), if known: 2.2.0 stops 1 s after the last frame, 2.4.0 waits with a start.</param>
    public static string DescribeReason(int reason, bool open = false, int version = 0) => reason switch
    {
        20 when open && version >= FirstThatWaits => "start not taken: for 10 seconds it was never where it could be caught (within 5° of its zeros, by where it was heading)",
        21 when open && version >= FirstThatWaits => "start not taken: for 10 seconds it moved too fast to be caught (40° a second or more)",
        22 when open && version >= FirstThatWaits => "start not taken: for 10 seconds a wheel was turning",
        7 when open && version >= FirstThatHolds => "no command arrived for 63 seconds: it held its place that long without a link (its dead-man)",
        7 when open && version >= FirstWithShortDeadMan => "no command arrived for 1 second (its dead-man)",
        20 when open => "start refused: it was more than 2° from its zeros sideways, or more than 3° front to back",
        21 when open => "start refused: it was still moving (1.5° or more in the last half second, or faster than 7° a second)",
        11 when open => "it was held at the start: its body did not answer its wheels, or a reaction wheel reached 60 in the first 2 seconds",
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
        11 => "it was held at the start: its body did not answer its wheels",
        20 => "start refused: it was not within 3° of its zeros",
        21 => "start refused: it was still moving (more than 1.5° in half a second)",
        22 => "start refused: a wheel was turning",
        23 => "start refused: the battery was below 23.0 V",
        24 => "start refused: its angles had not settled since it was switched on",
        25 => "start refused: it was busy saving its settings",
        26 => "start refused: no live link to an app",
        27 => "start refused: a hardware fault (its angle sensor or its crystal)",
        ReasonNotConfirmed => "start refused: the firmware is on trial, it has not confirmed itself yet",
        _ => string.Create(CultureInfo.InvariantCulture, $"a reason this app does not know (code {reason})"),
    };

    public static IReadOnlyList<string> DescribeFlags(int flags)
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

        foreach (var (flag, text) in OpenFlags)
        {
            if ((flags & flag) != 0)
            {
                texts.Add(text);
            }
        }

        return texts;
    }

    private static readonly (int Flag, string Text)[] OpenFlags =
    [
        (FlagTurning, "a turn is under way"),
        (FlagCalibrating, "a calibration is under way"),
        (FlagRefused, "last command refused"),
        (FlagHardwareFault, "hardware fault: its angle sensor or its memory does not answer"),
        (FlagInternalClock, "running on its spare clock: the crystal failed"),
        (FlagTrial, "new firmware on trial, not confirmed yet"),
        (FlagWentBack, "it went back to its previous firmware"),
        (FlagBumped, "a drive ended by itself: a wall, or the reaction wheels were used up"),
        (FlagHoming, "it is coming home, or drives by distance"),
        (FlagLinkHeld, "the link was lost: it ended its order and holds its place"),
    ];
}
