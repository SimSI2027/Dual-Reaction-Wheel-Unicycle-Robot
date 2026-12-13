using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Simulator;

/// <summary>
/// A second device type that exists only in demo mode. It shows that a new robot plugs in through
/// <see cref="IDeviceProfile"/> alone: its own names, telemetry labels and posture bands, no drive
/// modes, no health rules, and no transmit path (monitor only). It is not a model of any real
/// robot and is not in <see cref="DeviceProfiles.All"/>.
/// </summary>
public sealed class SimulatedMonitorProfile : IDeviceProfile
{
    public const string DeviceName = "SIM-ROBOT-2";

    public static SimulatedMonitorProfile Instance { get; } = new();

    private SimulatedMonitorProfile()
    {
    }

    public string Id => "simulated-monitor-only";

    public string DisplayName => "Second robot (simulated)";

    public string ShortName => "robot";

    public string Summary => "A stand-in for the next robot type. Telemetry only.";

    public CommandSupport Commands => CommandSupport.MonitorOnly;

    public string? CommandNote => "Monitor only: commands not yet verified.";

    public BalanceHealthOptions? Health => null;

    public StartupRules? Startup => null;

    public TransportKind Transport => TransportKind.BluetoothLe;

    public BleLayout? Ble => null;

    /// <summary>All zero: nothing may be sent, whatever the settings say.</summary>
    public DeviceCaps Caps { get; } = new(MaxSpeed: 0, MaxSteering: 0, VerifiedSpeed: 0, MinSelectableSpeed: 0, SpeedStep: 25, SteeringAmount: 0);

    public DeviceSafetyRules Rules { get; } = new(
        MinBattery: 3.7,
        TelemetryMaxAge: TimeSpan.FromMilliseconds(300),
        MinFrameGap: TimeSpan.FromMilliseconds(50),
        new AttitudeBands(UprightMin: 80, UprightMax: 96, HeldMin: 55, HeldMax: 125),
        BenchActuatorLimit: 10,
        BenchAttitudeDrift: 20);

    public TelemetryLabels Labels { get; } = new("Pitch", "Pitch rate", "Drive wheel", "V per cell");

    public IReadOnlyList<ModeInfo> Modes { get; } = [];

    public IReadOnlyList<string> TuningTags { get; } = [];

    public TuningSnapshot? RecordedTuning => null;

    public string BatteryTag => BikeTelemetryTags.Battery;

    public bool Matches(DeviceAdvertisement advertisement) =>
        advertisement.Name?.StartsWith("SIM-ROBOT", StringComparison.Ordinal) == true;

    public TelemetryPacket ParseTelemetry(ReadOnlySpan<byte> packet) => BikeTelemetryParser.Parse(packet);

    public string FormatFrame(DriveCommand command) => "(monitor only)";

    public byte[] BuildFrame(DriveCommand command) =>
        throw new InvalidOperationException("Monitor only: this device has no command frames.");

    public string? ForbiddenReason(ReadOnlySpan<byte> frame) => "monitor only: nothing may be sent";

    public string DescribeTag(string tag) => tag == BatteryTag ? "Battery" : tag;

    public int BatteryPercent(double reading) => LipoEstimate.Percent(reading);
}
