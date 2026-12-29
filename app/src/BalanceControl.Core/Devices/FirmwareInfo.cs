using System.Globalization;

namespace BalanceControl.Core.Devices;

/// <summary>A speed at which a robot's own firmware switches its motors off, and for how long it must last.</summary>
public sealed record FirmwareLimit(int Speed, string For);

/// <summary>The two numbers of the drive belt that the open firmware 2.x lets one change.</summary>
public enum BeltValue
{
    /// <summary>Slack of the belt, in tenths of a count of the drive encoder.</summary>
    Slack = 1,

    /// <summary>Largest change of the drive command, in PWM per control step.</summary>
    MaxChange = 2,
}

/// <summary>How the open firmware treats the slack of the drive belt (its page 6). RAM only, gone at power-off.</summary>
public sealed record BeltSettings(int Slack, int MaxChange)
{
    /// <summary>The values built into firmware 2.0.0 to 2.9.4. (3.0.0 begins at a slack of 10 and learns it by itself: nothing is told it.)</summary>
    public static BeltSettings BuiltIn { get; } = new(85, 380);

    /// <summary>What a version has built in: from 3.0.0 on a slack of 1.0 count, for the belt with its tension wheel.</summary>
    public static BeltSettings BuiltInOf(int version) => version >= Unicycle.UnicycleFirmware.FirstThatLearns ? BuiltIn with { Slack = 10 } : BuiltIn;

    /// <summary>What the firmware takes; anything else it refuses, and the app never sends it.</summary>
    public static (int Min, int Max) Bounds(BeltValue which) => which switch
    {
        BeltValue.Slack => (0, 200),
        BeltValue.MaxChange => (250, 1000),
        _ => throw new ArgumentOutOfRangeException(nameof(which)),
    };

    public static bool Allowed(BeltValue which, int value) =>
        which is BeltValue.Slack or BeltValue.MaxChange && Bounds(which) is var (min, max) && value >= min && value <= max;

    public int this[BeltValue which] => which == BeltValue.Slack ? Slack : MaxChange;

    public BeltSettings With(BeltValue which, int value) =>
        which == BeltValue.Slack ? this with { Slack = value } : this with { MaxChange = value };
}

/// <summary>
/// What a robot's firmware says about itself, read from its status text and never asked for: nothing
/// is sent to find out. A robot that reports no version runs the program it came with
/// (<see cref="IsReworked"/> false), and everything then works as it did before versions existed.
/// </summary>
public sealed record FirmwareInfo
{
    /// <summary>Major * 100 + minor * 10 + patch; 0 for the program the robot came with.</summary>
    public int Version { get; init; }

    public bool IsReworked => Version > 0;

    /// <summary>"1.0.0".</summary>
    public string VersionText => string.Create(CultureInfo.InvariantCulture, $"{Version / 100}.{Version / 10 % 10}.{Version % 10}");

    /// <summary>The project's open firmware, version 2.x or 3.x. It brings its own gains and finds its balance point itself.</summary>
    public bool IsOpen => Unicycle.UnicycleFirmware.IsOpenVersion(Version);

    /// <summary>"Stock firmware", "Reworked firmware 1.0.0" or "Open firmware 2.0.0".</summary>
    public string Name => IsOpen ? $"Open firmware {VersionText}" : IsReworked ? $"Reworked firmware {VersionText}" : "Stock firmware";

    /// <summary>Why the firmware last refused a start or stopped by itself; 0 for no such event since it was switched on.</summary>
    public int Reason { get; init; }

    /// <summary>The same in words; null when <see cref="Reason"/> is 0.</summary>
    public string? ReasonText { get; init; }

    /// <summary>The last event was a refused start, not a stop during a run.</summary>
    public bool ReasonIsRefusal { get; init; }

    public int Flags { get; init; }

    /// <summary>All flags, also those from 32 up, from page 5 of an open firmware; null until it was read.</summary>
    public int? AllFlags { get; init; }

    /// <summary>
    /// An open firmware that has not confirmed itself yet refuses every start. False: it has, or it never was on trial. Null: the robot
    /// did not say (another firmware, or page 5 was not read).
    /// </summary>
    public bool? OnTrial => !IsOpen ? null
        : AllFlags is { } all ? (all & Unicycle.UnicycleFirmware.FlagTrial) != 0
        : Reason == Unicycle.UnicycleFirmware.ReasonNotConfirmed ? true
        : null;

    /// <summary>The drive belt settings in use, from page 6 of an open firmware; null until they were read.</summary>
    public BeltSettings? Belt { get; init; }

    /// <summary>The app knows this version and may send it the commands of the open firmware 2.x.</summary>
    public bool OpenCommands { get; init; }

    /// <summary>
    /// An open firmware from 2.0.4 on: asked with two commands 60 within a second, it sends its fast data between the status lines
    /// (heading, wheel speeds and motor commands 50 or 25 times a second), which is what the USB cable carried.
    /// </summary>
    public bool FastData { get; init; }

    /// <summary>Open firmware 2.3.0 on: it has a black box to fetch, laws to choose from, curves, and it feels a wall (F7).</summary>
    public bool Laws { get; init; }

    /// <summary>
    /// Open firmware 2.4.0 on (the owner's order F8, 2026-12-24): asked to start, it waits by itself, for up to 10 s, and takes the first moment
    /// in which the robot can be caught, judged by where it is heading; every turning law keeps its wheels and looks after them; its black box
    /// is fetched slot by slot and kept until the app has said that it holds it.
    /// </summary>
    public bool WaitsToStart { get; init; }

    /// <summary>
    /// Open firmware 2.5.0 on (the owner's order F9, 2026-12-24): it holds where and which way its hands let go ("home"), counts every turn
    /// from that direction, tells its place twice a second, and comes home when asked.
    /// </summary>
    public bool ComesHome { get; init; }

    /// <summary>Open firmware 2.7.0 on (the owner's order F11, 2026-12-25): it drives by distance and stops by itself.</summary>
    public bool DrivesByDistance { get; init; }

    /// <summary>
    /// Open firmware 2.9.1 on (the owner's approval of 2026-12-26): after 1.0 s without a frame it ends its order, holds its place and balances on;
    /// only after <see cref="DeadMan"/> (63 s) do its motors go off. Until 2.9.0 it switched them off after 1.0 s and fell.
    /// </summary>
    public bool HoldsWithoutLink { get; init; }

    /// <summary>
    /// Open firmware 2.9.3 on (the owner's order F17, 2026-12-27): it takes the gyro's scale that a calibration at a wall found (command 66), keeps it
    /// until it is switched off, and says at the beginning of each run what scale it flies with.
    /// </summary>
    public bool TakesGyroScale { get; init; }

    /// <summary>Open firmware 3.1.0 on (the owner's order F20, 2026-12-28): it has the lab, the hold's sets and arcs (command 67).</summary>
    public bool HasLab { get; init; }

    /// <summary>It finds its balance point sideways by itself, up to 4.5° from the stored zero (open firmware 3.1.2 on).</summary>
    public bool FindsBalance { get; init; }

    /// <summary>The longest a calibration takes, with the firmware's own waiting for calm.</summary>
    public TimeSpan CalibrationTime { get; init; } = TimeSpan.FromSeconds(5);

    /// <summary>The same firmware without anything the app would do differently for it: its version, zeros and reports stay.</summary>
    public FirmwareInfo WithoutCommands() => this with
    {
        DeadMan = null, StartChecks = false, WideStart = false, CanCalibrate = false, OpenCommands = false, FastData = false, Laws = false, WaitsToStart = false, ComesHome = false, DrivesByDistance = false, HoldsWithoutLink = false, TakesGyroScale = false, HasLab = false, WheelLimits = [], DriveLimits = [],
    };

    /// <summary>Each flag that is set, in words.</summary>
    public IReadOnlyList<string> FlagTexts { get; init; } = [];

    /// <summary>The balance zeros the firmware uses now, in degrees.</summary>
    public required double ZeroRoll { get; init; }

    public required double ZeroPitch { get; init; }

    /// <summary>The zeros were calibrated in this power cycle and are not saved.</summary>
    public bool ZeroCalibrated { get; init; }

    /// <summary>The firmware refused or cancelled its last calibration; cleared by the next one it takes.</summary>
    public bool CalibrationRefused { get; init; }

    /// <summary>The firmware switches its motors off after this long without a command; null: never.</summary>
    public TimeSpan? DeadMan { get; init; }

    /// <summary>The firmware refuses a start unless the robot is upright and still.</summary>
    public bool StartChecks { get; init; }

    /// <summary>
    /// The firmware takes a start within 4 degrees sideways and 5 front to back, with the robot still in his hands: gentle there, it catches the
    /// robot when he lets go and stops nothing because of hands (open firmware 2.2.0 on, F6). The app's window is <see cref="BalanceRules.WideStartRoll"/>.
    /// </summary>
    public bool WideStart { get; init; }

    /// <summary>The firmware understands the two zero commands (calibrate, factory zeros).</summary>
    public bool CanCalibrate { get; init; }

    /// <summary>Reaction wheel speeds at which the firmware itself stops, lowest first; empty: it has none.</summary>
    public IReadOnlyList<FirmwareLimit> WheelLimits { get; init; } = [];

    /// <summary>
    /// What this firmware adds to the app's own reaction wheel limits: 20 from the open firmware 2.9.2 on, whose stops are 110 for 1 s, 120 for
    /// 0.5 s and 130 at once (the owner's decision of 2026-12-27: each 20 higher). The app then stops above 120, and a flight pattern asks for a
    /// turn with the wheels up to 100. 0: the limits as they were.
    /// </summary>
    public int WheelRoom { get; init; }

    /// <summary>The same for the drive wheel.</summary>
    public IReadOnlyList<FirmwareLimit> DriveLimits { get; init; } = [];

    /// <summary>"3.21° sideways, 0.94° front to back".</summary>
    public string ZerosText => string.Create(CultureInfo.CurrentCulture, $"{ZeroRoll:0.00}° sideways, {ZeroPitch:0.00}° front to back");

    /// <summary>
    /// The same firmware in the same state. <see cref="FlagTexts"/> and the limits follow from the
    /// numbers, so they are left out: lists compare by reference.
    /// </summary>
    public bool Equals(FirmwareInfo? other) =>
        other is not null && Version == other.Version && Reason == other.Reason && Flags == other.Flags
        && AllFlags == other.AllFlags && Belt == other.Belt && OpenCommands == other.OpenCommands
        && ZeroRoll.Equals(other.ZeroRoll) && ZeroPitch.Equals(other.ZeroPitch);

    public override int GetHashCode() => HashCode.Combine(Version, Reason, Flags, ZeroRoll, ZeroPitch, AllFlags, Belt);
}
