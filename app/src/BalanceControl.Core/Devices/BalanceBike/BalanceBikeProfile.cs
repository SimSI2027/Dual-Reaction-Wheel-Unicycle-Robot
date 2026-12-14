using System.Text;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.BalanceBike;

/// <summary>
/// The STM32F103 self-balancing bicycle: reaction wheel for roll, N20 rear drive, MG995 steering.
/// Bluetooth LE (FFF0/FFF1/FFF2), name "@" + 10 hex digits, frames f:&lt;speed&gt;s:&lt;steering&gt;.
/// </summary>
public sealed class BalanceBikeProfile : IDeviceProfile
{
    public static BalanceBikeProfile Instance { get; } = new();

    private BalanceBikeProfile()
    {
    }

    public string Id => "stm32-balance-bike";

    public string DisplayName => "Self-balancing bicycle";

    public string ShortName => "bike";

    public string Summary => "Reaction wheel balance, rear drive and steering. Bluetooth LE.";

    public CommandSupport Commands => CommandSupport.Verified;

    public string? CommandNote => null;

    /// <summary>Thresholds from the firmware and the 2026-12-11 recordings (docs/research/findings.md).</summary>
    public BalanceHealthOptions Health { get; } = new();

    BalanceHealthOptions? IDeviceProfile.Health => Health;

    /// <summary>
    /// The firmware's angle filter starts at the 88.0 centre and its loop needs the bike free within
    /// about half a second. The first packet therefore reads close to 88 even when the bike is held
    /// crooked; three in a row tell them apart in every recording (2026-12-11 and 12) and arrive
    /// within 16 to 65 ms of the first (docs/devices/bike/startup-procedure.md).
    /// </summary>
    public StartupRules Startup { get; } = new(
        Centre: 88.0,
        Band: 2.5,
        StartSignature: 0.5,
        BootSilence: TimeSpan.FromSeconds(1.0),
        CueWindow: TimeSpan.FromSeconds(0.6),
        CalmActuator: 45,
        CuePackets: 3,
        CueShownFor: TimeSpan.FromSeconds(2.0),
        SettleTime: TimeSpan.FromSeconds(3.0),
        SwitchOffStep: "Switch the bike off. It can stay lying on its side.",
        HoldStep: "Stand it up and hold the frame lightly at the point where it feels weightless. Keep your hands away from the reaction wheel. Then switch it on.",
        WaitStep: "Keep it still. The bike is starting (about 4 seconds).",
        ReleaseStep: "Open your hands at once. Do not wait to see whether it is steady.");

    StartupRules? IDeviceProfile.Startup => Startup;

    public TransportKind Transport => TransportKind.BluetoothLe;

    public BleLayout Ble { get; } = new(BikeGatt.Service, BikeGatt.Telemetry, BikeGatt.Command);

    public DeviceCaps Caps { get; } = new(
        BikeLimits.MaxSpeed,
        BikeLimits.MaxSteering,
        BikeLimits.VerifiedSpeed,
        BikeLimits.MinSelectableSpeed,
        BikeLimits.SpeedStep,
        BikeLimits.SteeringAmount);

    public DeviceSafetyRules Rules { get; } = new(
        BikeLimits.MinBattery,
        BikeLimits.TelemetryMaxAge,
        BikeLimits.MinFrameGap,
        new AttitudeBands(BikeLimits.UprightMin, BikeLimits.UprightMax, BikeLimits.HeldMin, BikeLimits.HeldMax),
        BikeLimits.SideWheelLimit,
        BikeLimits.SideRollDrift);

    public TelemetryLabels Labels { get; } = new("Roll", "Gyro rate", "Reaction wheel", "V per cell");

    public IReadOnlyList<ModeInfo> Modes { get; } =
    [
        new(DriveMode.Bench, "Bench", "Bike lying on its side, wheels free.", Posture.Side,
        [
            "The bike lies on its side and both wheels turn freely.",
            "Hands, cables and hair are clear of the wheels and the reaction wheel.",
            "Your hand is on the power switch.",
        ]),
        new(DriveMode.Floor, "Floor", "Bike balancing on the floor.", Posture.Upright,
        [
            "The bike balances on the floor with clear space around it.",
            "Nobody is near the reaction wheel.",
            "You can reach the power switch at once.",
        ]),
    ];

    public IReadOnlyList<string> TuningTags => BikeTelemetryTags.Tuning;

    /// <summary>The values read on the bike on 2026-12-11 (docs/devices/bike/protocol.md).</summary>
    public TuningSnapshot RecordedTuning { get; } = new(
    [
        new("bpx", "375.0"), new("bix", "0.000"), new("bdx", "-2.20"),
        new("spx", "65.00"), new("six", "0.050"), new("sdx", "0.000"),
    ]);

    BleLayout? IDeviceProfile.Ble => Ble;

    TuningSnapshot? IDeviceProfile.RecordedTuning => RecordedTuning;

    public string BatteryTag => BikeTelemetryTags.Battery;

    public bool Matches(DeviceAdvertisement advertisement) =>
        advertisement.Transport == TransportKind.BluetoothLe
        && (BikeGatt.IsBikeName(advertisement.Name) || advertisement.ServiceUuids.Contains(BikeGatt.Service));

    public TelemetryPacket ParseTelemetry(ReadOnlySpan<byte> packet) => BikeTelemetryParser.Parse(packet);

    public string FormatFrame(DriveCommand command) => BikeFrameCodec.Format(command);

    public byte[] BuildFrame(DriveCommand command) => Encoding.ASCII.GetBytes(BikeFrameCodec.Format(command));

    public string? ForbiddenReason(ReadOnlySpan<byte> frame) => BikeFrameCodec.ForbiddenReason(frame);

    public string DescribeTag(string tag) => BikeTelemetryTags.DisplayName(tag);

    public int BatteryPercent(double reading) => LipoEstimate.Percent(reading);
}
