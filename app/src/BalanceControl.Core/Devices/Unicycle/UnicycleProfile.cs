using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>The module's Bluetooth LE side. FFE2 configures the module itself and is never opened.</summary>
public static class UnicycleGatt
{
    public const string ModuleName = "JDY-31";

    public static readonly Guid Service = new("0000ffe0-0000-1000-8000-00805f9b34fb");

    /// <summary>Status notifications and command writes share this one characteristic.</summary>
    public static readonly Guid Data = new("0000ffe1-0000-1000-8000-00805f9b34fb");
}

/// <summary>
/// The dual-reaction-wheel unicycle: two bare reaction wheels keep it from falling sideways and turn it, a drive
/// wheel balances it front to back. Start and joystick work on the robot (2026-12-13), but every run needs
/// the owner next to it, so they stay supervised.
/// <para>
/// The app uses Bluetooth LE only. The classic Bluetooth fallback is <c>stm32bc uni drive COM6</c>:
/// the app opens no serial port at all, because a byte on the bike's USB port freezes the bike.
/// </para>
/// </summary>
public sealed class UnicycleProfile : IDeviceProfile
{
    public static UnicycleProfile Instance { get; } = new();

    private UnicycleProfile()
    {
    }

    public string Id => "flywheel-unicycle";

    public string DisplayName => "Dual-reaction-wheel unicycle";

    public string ShortName => "unicycle";

    public string Summary => "Two reaction wheels and one drive wheel. Bluetooth LE. Experimental.";

    public CommandSupport Commands => CommandSupport.Supervised;

    public string? CommandNote =>
        "Start and joystick work only in supervised verification, with you next to the robot. Switch it on again in each session.";

    public BalanceHealthOptions? Health => null;

    public StartupRules? Startup => null;

    public TransportKind Transport => TransportKind.BluetoothLe;

    public BleLayout? Ble { get; } = new(UnicycleGatt.Service, UnicycleGatt.Data, UnicycleGatt.Data, WithoutResponse: true);

    public DeviceCaps Caps => UnicycleFrameCodec.Caps;

    /// <summary>Zeros read off the robot's screen, limits from its own program (docs/devices/unicycle).</summary>
    public BalanceRules Balance { get; } = new()
    {
        ZeroRoll = 3.0,
        ZeroPitch = 1.0,
        RunMinBattery = 23.0, // above the firmware's own warning at 22.9
        // 100: from what the motors were measured to do (owner's decision 2026-12-20, F3-LOG CD-22; was 72, before that 60). Open firmware 2.0.1 stops
        // by itself at 90 for 1 s, 100 for 0.5 s and 110 at once; an older firmware keeps its own, lower stops. From the open firmware 2.9.2 on
        // (the owner's decision of 2026-12-27) the firmware's stops are 110, 120 and 130, and the app adds FirmwareInfo.WheelRoom to this: 120.
        StopWheel = 100,
        RunLimits = [TimeSpan.FromSeconds(3), TimeSpan.FromSeconds(10), TimeSpan.FromSeconds(30), TimeSpan.FromSeconds(60), TimeSpan.FromSeconds(120),
            TimeSpan.FromSeconds(420)], // 60 and 120 s: owner's approval, bench day 5; 420 s: the one test pattern of bench day 6 (owner's order, 2026-12-20)
        CutoffBattery = 22.2,
    };

    BalanceRules? IDeviceProfile.Balance => Balance;

    public DeviceSafetyRules Rules { get; } = new(
        MinBattery: 23.1, // the owner's order F8 (2026-12-24); was 23.5 (bench day 5), before that 24.0. For arming only: a run is not ended for the battery
        TelemetryMaxAge: TimeSpan.FromMilliseconds(600), // three lines; the longest gap seen was 0.24 s
        MinFrameGap: TimeSpan.FromMilliseconds(200),
        new AttitudeBands(UprightMin: -5, UprightMax: 11, HeldMin: -12, HeldMax: 18, Vertical: 3),
        BenchActuatorLimit: 2,
        BenchAttitudeDrift: 5);

    public TelemetryLabels Labels { get; } = new("Sideways lean", "Drive wheel", "Reaction wheel A", "V (6 cells)");

    public string TurnVerb => "Spin";

    public IReadOnlyList<ModeInfo> Modes { get; } =
    [
        new(DriveMode.Supervised, "Supervised verification", "Start, stop and tiny moves, with you next to it.", Posture.Unknown,
        [
            "I can reach the power switch without a hand passing a reaction wheel.",
            "It stands on a clear floor, doors closed, stairs blocked, and nobody else is in the room.",
            "Safety glasses are on; hair, sleeves and cables are away from the reaction wheels.",
            "If anything goes wrong I let go, step back and let it fall. I never catch it.",
            "I switch it off as soon as it is down. Only the switch is a sure stop.",
        ]),
    ];

    /// <summary>
    /// Key 2 first, because it switches the motors off; then the released stick, so that no direction
    /// stays latched for the next start.
    /// </summary>
    public IReadOnlyList<DriveCommand> StopSequence { get; } = [DriveCommand.Stop, DriveCommand.Neutral];

    public IReadOnlyList<string> TuningTags => UnicycleStatusDecoder.GainTags;

    /// <summary>What key 8 steps through on this robot. Key 8 only changes which page is shown.</summary>
    public static IReadOnlyList<TuningSnapshot> GainPages { get; } =
    [
        Page(700, 3, 33, 5, 25), // roll P, I, D; turn-rate P, I
        Page(40, 8, 3, 1550, 3), // turn-rate D; reaction wheel speed P, I; pitch P, I
        Page(50, 390, 100, 25, 30), // pitch D; drive speed P, I; heading P, I
        Page(300, 100, 0, 0, 0), // the two zeros, times 100
    ];

    /// <summary>
    /// The gains built into the open firmware (its docs/firmware/GAINS.md), by version, the newest last. Only to know them as harmless: the
    /// app never writes one, and a 2.x robot with other gains is accepted as well.
    /// </summary>
    public static IReadOnlyList<(int Version, IReadOnlyList<TuningSnapshot> Pages)> OpenGains { get; } =
    [
        (200, OpenGainPages([400, 500, 350, 300, 30], [602, 910, 375, 1500, 560])),
        (201, OpenGainPages([480, 600, 350, 300, 30], [360, 460, 175, 250, 560])),
        (202, OpenGainPages([480, 600, 350, 300, 30], [440, 500, 180, 200, 560])),
        (203, OpenGainPages([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25])),
    ];

    /// <summary>The three pages of gains built into that version; the newest known one's for a version that is not in the list.</summary>
    public static IReadOnlyList<TuningSnapshot> OpenPages(int version) =>
        OpenGains.FirstOrDefault(g => g.Version == version, OpenGains[^1]).Pages;

    private static IReadOnlyList<TuningSnapshot> OpenGainPages(int[] first, int[] second, int[]? third = null) =>
        [Page(first), Page(second), Page(third ?? [60, 20, 10, 45, 15])]; // the third page is the same up to 2.0.2

    private static bool IsOpenGain(TuningSnapshot page) => OpenGains.Any(g => g.Pages.Contains(page));

    public TuningSnapshot? RecordedTuning => GainPages[0];

    /// <summary>
    /// The values that ran best on the robot up to 2026-12-13, all together in one run of 30 s. The owner
    /// approved that the app sets them after each switch-on. A new value belongs here only after its own run
    /// (docs/devices/unicycle/tuning-plan.md).
    /// </summary>
    public static IReadOnlyList<ApprovedGains> CalmGains { get; } =
    [
        new(GainPages[0], Page(700, 3, 33, 5, 13), DriveCommand.Gains(1), "turn-rate I 13 (until the first spin)"),
        new(GainPages[1], Page(32, 9, 3, 1400, 3), DriveCommand.Gains(2), "turn-rate D 32, reaction wheel speed P 9, pitch P 1400"),
        new(GainPages[2], Page(40, 390, 64, 25, 30), DriveCommand.Gains(3), "pitch D 40, drive speed I 64"),
    ];

    public IReadOnlyList<ApprovedGains> GoodGains => CalmGains;

    public bool IsRecordedTuning(TuningSnapshot tuning) => GainPages.Contains(tuning) || IsGood(tuning) || IsOpenGain(tuning) || IsReport(tuning);

    /// <summary>
    /// Turning the page is not a change; anything else is. Factory values where the approved ones were
    /// is a change too: the robot restarted.
    /// </summary>
    public bool SameTuning(TuningSnapshot before, TuningSnapshot now) =>
        before == now || IsReport(before) || IsReport(now) || OpenGains.Any(g => g.Pages.Contains(before) && g.Pages.Contains(now)) || (GainPages.Contains(before) && GainPages.Contains(now)) || (IsGood(before) && IsGood(now));

    public string BatteryTag => UnicycleStatusDecoder.BatteryTag;

    /// <summary>By name only: the service FFE0 is on every cheap serial module.</summary>
    public bool Matches(DeviceAdvertisement advertisement) =>
        advertisement.Transport == TransportKind.BluetoothLe
        && advertisement.Name?.StartsWith(UnicycleGatt.ModuleName, StringComparison.OrdinalIgnoreCase) == true;

    public ITelemetryDecoder CreateDecoder() => new UnicycleStatusDecoder();

    /// <summary>One complete line; a connection uses <see cref="CreateDecoder"/>, which joins the pieces.</summary>
    public TelemetryPacket ParseTelemetry(ReadOnlySpan<byte> packet) =>
        new UnicycleStatusDecoder().Decode(packet).LastOrDefault() ?? new MalformedPacket(Convert.ToHexString(packet));

    /// <summary>Both angles count: lying on its back, only the second one shows it.</summary>
    public Posture Classify(double? attitude, double? second, BalanceZeros? zeros = null) => Balance.Lean(attitude, second, zeros) switch
    {
        null => Posture.Unknown,
        var lean when lean <= Balance.StopLean => Posture.Upright,
        var lean when lean <= Balance.CutoffLean => Posture.Tilted,
        _ => Posture.Side,
    };

    public IHealthRules? CreateHealthRules(TimeProvider time) => new UnicycleHealth(Balance, Rules, time);

    public bool MonitorsHealth => true;

    public string FormatFrame(DriveCommand command)
    {
        var frame = UnicycleFrameCodec.Find(command);
        return $"{frame.Name.Replace('_', ' ')} {string.Join(' ', frame.Bytes.Select(b => b.ToString("X2", System.Globalization.CultureInfo.InvariantCulture)))}";
    }

    public byte[] BuildFrame(DriveCommand command) => [.. UnicycleFrameCodec.Find(command).Bytes];

    public string? ForbiddenReason(ReadOnlySpan<byte> frame) => UnicycleFrameCodec.ForbiddenReason(frame);

    public string DescribeTag(string tag) => tag == BatteryTag ? "Battery" : $"Gain {tag}";

    public int BatteryPercent(double reading) => LipoEstimate.Percent(reading / 6);

    /// <summary>The fourth page: the stock program's zeros, or a reworked firmware's zeros, version, reason and flags.</summary>
    public FirmwareInfo? ReadFirmware(TuningSnapshot page) => UnicycleFirmware.Read(page, Balance);

    /// <summary>
    /// The calm values, or the fourth page of either firmware. A reworked firmware changes what its fourth page
    /// shows (a calibrated zero, the reason for its last stop): that is its report, not a changed setting.
    /// </summary>
    private bool IsGood(TuningSnapshot tuning) => CalmGains.Any(g => g.Good == tuning) || ReadFirmware(tuning) is not null;

    public int? ReadAllFlags(TuningSnapshot page) => UnicycleFirmware.ReadAllFlags(page);

    public IReadOnlyList<string> DescribeFlags(int flags) => UnicycleFirmware.DescribeFlags(flags);

    public BeltSettings? ReadBelt(TuningSnapshot page) => UnicycleFirmware.ReadBelt(page);

    public int? PageNumber(TuningSnapshot page)
    {
        // The three pages of gains. The fourth is a report, below; only the stock program's is in GainPages.
        for (var i = 0; i < CalmGains.Count; i++)
        {
            if (GainPages[i] == page || CalmGains[i].Good == page || OpenGains.Any(g => g.Pages[i] == page))
            {
                return i + 1;
            }
        }

        return ReadFirmware(page) is not null ? 4 : ReadAllFlags(page) is not null ? 5 : ReadBelt(page) is not null ? 6 : null;
    }

    /// <summary>
    /// Pages 5 and 6 of the open firmware. They hold none of the balance gains, so seeing one is never a changed gain;
    /// the page of gains that comes after it is compared with the one before it again.
    /// </summary>
    private static bool IsReport(TuningSnapshot page) =>
        UnicycleFirmware.ReadAllFlags(page) is not null || UnicycleFirmware.ReadBelt(page) is not null;

    internal static TuningSnapshot Page(params int[] values) => new(UnicycleStatusDecoder.GainTags.Zip(
        values, (tag, v) => new KeyValuePair<string, string>(tag, v.ToString(System.Globalization.CultureInfo.InvariantCulture))));
}
