using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices;

/// <summary>How a device is reached. The bike uses Bluetooth LE; others may use SPP or USB.</summary>
public enum TransportKind
{
    BluetoothLe,
    BluetoothSpp,
    UsbSerial,
}

/// <summary>What a scan saw, used by each profile's detection rule.</summary>
public sealed record DeviceAdvertisement(TransportKind Transport, string? Name, IReadOnlyList<Guid> ServiceUuids);

/// <summary>GATT layout for Bluetooth LE devices: telemetry notifications and the one command characteristic.</summary>
/// <param name="WithoutResponse">
/// Frames go out as writes without response where the characteristic can (owner's approval, flight 1, 2026-12-24): the unicycle's module
/// at times stops answering a write while its data flows on, and Bluetooth then holds every later write back, a stop included.
/// </param>
public sealed record BleLayout(Guid Service, Guid Telemetry, Guid Command, bool WithoutResponse = false);

/// <summary>Drive limits in hundredths (600 = 6.00). Hard caps: no setting can exceed them.</summary>
public sealed record DeviceCaps(
    int MaxSpeed,
    int MaxSteering,
    int VerifiedSpeed,
    int MinSelectableSpeed,
    int SpeedStep,
    int SteeringAmount);

/// <summary>
/// Attitude bands (degrees) that classify the posture. <paramref name="Vertical"/> is the reading of a
/// device that stands straight, used to draw the lean.
/// </summary>
public sealed record AttitudeBands(double UprightMin, double UprightMax, double HeldMin, double HeldMax, double Vertical = 90.0)
{
    public Posture Classify(double? angle) => angle switch
    {
        null => Posture.Unknown,
        var a when a >= UprightMin && a <= UprightMax => Posture.Upright,
        var a when a >= HeldMin && a <= HeldMax => Posture.Tilted,
        _ => Posture.Side,
    };
}

/// <summary>Device-specific safety rules applied by the SafetyController.</summary>
public sealed record DeviceSafetyRules(
    double MinBattery,
    TimeSpan TelemetryMaxAge,
    TimeSpan MinFrameGap,
    AttitudeBands Bands,
    int BenchActuatorLimit,
    double BenchAttitudeDrift);

/// <summary>Names the UI uses for this device's telemetry.</summary>
public sealed record TelemetryLabels(string Attitude, string Rate, string Actuator, string BatteryUnit);

/// <summary>Whether the app may send commands to a device type.</summary>
public enum CommandSupport
{
    /// <summary>The command frames were verified on the hardware; the safety controller may send them.</summary>
    Verified,

    /// <summary>Telemetry only. Nothing is ever transmitted to this device, not even a stop.</summary>
    MonitorOnly,

    /// <summary>
    /// Stop and the released stick may always be sent. Start and movement are not verified on the
    /// hardware yet: they need supervised verification, switched on by the operator in each session.
    /// </summary>
    Supervised,
}

/// <summary>
/// A device that balances only between a start and a stop command, on fast reaction wheels. Angles in
/// degrees, wheels in the device's own counts.
/// </summary>
public sealed record BalanceRules
{
    /// <summary>The firmware's balance zeros: where it tries to stand.</summary>
    public required double ZeroRoll { get; init; }

    public required double ZeroPitch { get; init; }

    /// <summary>Start only while both angles are this close to the zeros, for <see cref="StartHold"/>.</summary>
    public double StartTolerance { get; init; } = 1.0;

    public TimeSpan StartHold { get; init; } = TimeSpan.FromSeconds(1.5);

    /// <summary>
    /// A larger change from one status line to the next (200 ms) means it is tipping, not held still:
    /// the hold counts again. A start at 13 degrees per second fell at once (2026-12-13).
    /// </summary>
    public double StartStep { get; init; } = 0.6;

    /// <summary>
    /// The start by itself is wider than the one by key: hands cannot hold it within 1 degree for 1.5 s (1 of 5
    /// starts by hand; this would have caught all 5, and all 5 balanced). Owner approval 2026-12-13.
    /// </summary>
    public double AutoStartTolerance { get; init; } = 2.0;

    public TimeSpan AutoStartHold { get; init; } = TimeSpan.FromSeconds(1.0);

    /// <summary>The start by itself waits this long after arming. Later, nobody may be holding it.</summary>
    public TimeSpan AutoStartWindow { get; init; } = TimeSpan.FromMinutes(2);

    /// <summary>
    /// The wide start (owner's order F6, 2026-12-23), for a firmware that takes the start in his hands and catches the robot when he lets go
    /// (<see cref="FirmwareInfo.WideStart"/>; the open firmware lets 4 degrees sideways and 5 front to back start, SF-13). The app stays half a
    /// degree inside that: it sees the angles up to 0.2 s later than the firmware does. It applies to the start by key and to the start by itself.
    /// </summary>
    public double WideStartRoll { get; init; } = 3.5;

    public double WideStartPitch { get; init; } = 4.5;

    /// <summary>
    /// Open firmware 2.4.0 on: seen within this of both zeros, the robot counts as raised and the start is sent; the firmware itself waits for
    /// the moment (it takes a start heading for less than 5 degrees, from at most 8 off). Below the app's own stop at 8 degrees of lean.
    /// </summary>
    public double RaisedLean { get; init; } = 6.5;

    /// <summary>Two status lines in a row inside the window; they come 200 ms apart. Whether it moves too much the firmware judges itself.</summary>
    public TimeSpan WideStartHold { get; init; } = TimeSpan.FromSeconds(0.15);

    /// <summary>The app stops a run that leans further than this.</summary>
    public double StopLean { get; init; } = 8.0;

    /// <summary>The firmware itself cuts the motors beyond this.</summary>
    public double CutoffLean { get; init; } = 15.0;

    /// <summary>Further than this it certainly lies down.</summary>
    public double LyingLean { get; init; } = 45.0;

    /// <summary>The app stops a run when a reaction wheel gets faster than this.</summary>
    public int StopWheel { get; init; } = 60;

    /// <summary>The same limit while a turn is held: turning is done with the reaction wheels.</summary>
    public int TurnStopWheel { get; init; } = 100;

    /// <summary>
    /// The limit in force: the one place the safety controller, the wheel display and every sentence take it from.
    /// <paramref name="room"/>: what the firmware in the robot adds to it (<see cref="FirmwareInfo.WheelRoom"/>: 20 from the open firmware 2.9.2 on,
    /// whose own stops are 20 higher by the owner's decision of 2026-12-27).
    /// </summary>
    public int WheelLimit(bool turning, int room = 0) => (turning ? TurnStopWheel : StopWheel) + room;

    /// <summary>"60", or "100 while turning": faster than this ends the run at once.</summary>
    public string WheelLimitText(bool turning, int room = 0) =>
        string.Create(System.Globalization.CultureInfo.CurrentCulture, $"{WheelLimit(turning, room)}{(turning ? " while turning" : string.Empty)}");

    /// <summary>The wheel display warns from this speed, or from three quarters of the limit in force when that is lower.</summary>
    public int WarnWheel { get; init; } = 60;

    /// <summary>The end of the reaction wheel dials.</summary>
    public int WheelFullScale { get; init; } = 120;

    /// <summary>The end of the drive wheel's dial. The app has no limit of its own on it.</summary>
    public int DriveFullScale { get; init; } = 50;

    /// <summary>
    /// The app lets go of a turn once a reaction wheel has gained this much in the turn's own direction since the turn
    /// began (until 0.6.0: once it read this, which cut turns at once when the reaction wheels already stood near 30,
    /// 2026-12-14). Turning against the floor speeds both up by about 60 a second for as long as the key is held,
    /// and they gain some 25 more before the release works (2026-12-13: a spin held 1.8 s ended at 112). The
    /// reaction wheel limit while turning stays absolute.
    /// </summary>
    public int TurnReleaseWheel { get; init; } = 30;

    /// <summary>
    /// No turn is held longer than this, whatever the readings say: a status line can come 0.4 s late, and
    /// by then the reaction wheels are 20 faster (2026-12-13: let go at 38 instead of 30, the run ended at 61).
    /// </summary>
    public TimeSpan TurnMaxHold { get; init; } = TimeSpan.FromSeconds(0.6);

    /// <summary>From this speed the firmware may have rewritten its zero: switch off before the next start.</summary>
    public int RestartWheel { get; init; } = 100;

    /// <summary>A wheel this slow counts as still.</summary>
    public int StillWheel { get; init; } = 2;

    /// <summary>Upright with a reaction wheel faster than this while armed: its own button started it.</summary>
    public int StartedWheel { get; init; } = 6;

    /// <summary>The battery sags under load, so a run may go lower than arming allows, but not below this.</summary>
    public required double RunMinBattery { get; init; }

    /// <summary>The firmware switches the motors off below this, after about 5 s.</summary>
    public required double CutoffBattery { get; init; }

    /// <summary>A run stops by itself after one of these. The first is the default in each session.</summary>
    public IReadOnlyList<TimeSpan> RunLimits { get; init; } = [TimeSpan.FromSeconds(3), TimeSpan.FromSeconds(10), TimeSpan.FromSeconds(30)];

    /// <summary>Directions are ignored this long after a start.</summary>
    public TimeSpan SettleBeforeMove { get; init; } = TimeSpan.FromSeconds(1.5);

    /// <summary>How long it must lie still after switching on, for its angles to settle.</summary>
    public TimeSpan BootSettle { get; init; } = TimeSpan.FromSeconds(15);

    /// <summary>Lying down, both angles must stay within <see cref="SettledChange"/> degrees this long before it can be armed.</summary>
    public TimeSpan SettledFor { get; init; } = TimeSpan.FromSeconds(3);

    /// <summary>The status line shows tenths of a degree, so this is two steps.</summary>
    public double SettledChange { get; init; } = 0.25;

    /// <summary>A gap in the link this long is taken as switched off and on.</summary>
    public TimeSpan PowerOffGap { get; init; } = TimeSpan.FromSeconds(5);

    /// <summary>
    /// Degrees from the zeros in the worse direction; null until both angles are known. <paramref name="zeros"/>
    /// are the zeros the firmware reported for itself, when it did.
    /// </summary>
    public double? Lean(double? roll, double? pitch, BalanceZeros? zeros = null) => roll is { } r && pitch is { } p
        ? Math.Max(Math.Abs(AngleChange(r, zeros?.Roll ?? ZeroRoll)), Math.Abs(AngleChange(p, zeros?.Pitch ?? ZeroPitch)))
        : null;

    /// <summary>Signed difference in degrees; an angle wraps at 180.</summary>
    public static double AngleChange(double now, double from)
    {
        var d = (now - from + 180.0) % 360.0;
        return (d < 0 ? d + 360.0 : d) - 180.0;
    }
}

/// <summary>The two balance zeros in degrees, as the connected robot reported them.</summary>
public sealed record BalanceZeros(double Roll, double Pitch);

/// <summary>One page of balance settings: as it is after switching on, and as the owner approved it.</summary>
public sealed record ApprovedGains(TuningSnapshot Factory, TuningSnapshot Good, DriveCommand Command, string Summary);

/// <summary>Turns received bytes into packets. One per connection: it may hold part of a line.</summary>
public interface ITelemetryDecoder
{
    IReadOnlyList<TelemetryPacket> Decode(ReadOnlySpan<byte> data);

    /// <summary>What the app has read of the firmware in this connection, or still holds of it after a gap in the link: for a decoder whose frames depend on the version.</summary>
    void Knows(FirmwareInfo? firmware)
    {
    }
}

/// <summary>For devices that send one whole packet in each notification.</summary>
internal sealed class SinglePacketDecoder(IDeviceProfile profile) : ITelemetryDecoder
{
    public IReadOnlyList<TelemetryPacket> Decode(ReadOnlySpan<byte> data) => [profile.ParseTelemetry(data)];
}

/// <summary>
/// The guided start for devices that must be released at the right moment (docs/devices/bike/startup-procedure.md).
/// The control loop start shows as the first telemetry packet after <see cref="BootSilence"/>; the cue
/// is given once <see cref="CuePackets"/> packets in a row show the attitude within
/// <see cref="Band"/> of <see cref="Centre"/> and the actuator still calm. If the app connected too late to see the silence, a first packet within
/// <see cref="StartSignature"/> of the centre with the actuator at exactly 0 counts as the start too
/// (the firmware's filter starts at the centre; a loop that has run for a moment never shows that).
/// </summary>
public sealed record StartupRules(
    double Centre,
    double Band,
    double StartSignature,
    TimeSpan BootSilence,
    TimeSpan CueWindow,
    int CalmActuator,
    int CuePackets,
    TimeSpan CueShownFor,
    TimeSpan SettleTime,
    string SwitchOffStep,
    string HoldStep,
    string WaitStep,
    string ReleaseStep);

/// <summary>One way of placing the device while armed, with the operator's checklist.</summary>
public sealed record ModeInfo(DriveMode Mode, string Title, string Summary, Posture RequiredPosture, IReadOnlyList<string> Checklist);

/// <summary>
/// Everything that differs between device types: transport and detection, frame builder and its
/// validator, caps, safety rules and telemetry parser. The bike is the first profile; a second
/// device (e.g. a unicycle over SPP) adds a profile and a transport, without touching the
/// SafetyController or the pages.
/// </summary>
public interface IDeviceProfile
{
    string Id { get; }

    /// <summary>"Self-balancing bicycle".</summary>
    string DisplayName { get; }

    /// <summary>The word used in sentences: "bike".</summary>
    string ShortName { get; }

    /// <summary>One line for the robot picker: what it is and how it is reached.</summary>
    string Summary { get; }

    /// <summary>Whether commands may be sent at all. Monitor-only devices have no transmit path.</summary>
    CommandSupport Commands { get; }

    /// <summary>Shown wherever driving would be offered for a monitor-only device; null when verified.</summary>
    string? CommandNote { get; }

    /// <summary>Balance health thresholds, or null when the device has no health rules.</summary>
    BalanceHealthOptions? Health { get; }

    /// <summary>The guided start with its release cue, or null when the device needs none.</summary>
    StartupRules? Startup { get; }

    TransportKind Transport { get; }

    /// <summary>The GATT layout, for Bluetooth LE profiles; null otherwise.</summary>
    BleLayout? Ble { get; }

    DeviceCaps Caps { get; }

    DeviceSafetyRules Rules { get; }

    TelemetryLabels Labels { get; }

    IReadOnlyList<ModeInfo> Modes { get; }

    /// <summary>Read-only settings the device reports (PID gains); any change trips the watchdog.</summary>
    IReadOnlyList<string> TuningTags { get; }

    /// <summary>Known-good values of <see cref="TuningTags"/>, if recorded.</summary>
    TuningSnapshot? RecordedTuning { get; }

    /// <summary>The slow tag that carries the battery reading.</summary>
    string BatteryTag { get; }

    /// <summary>Detection rule: is this advertisement one of these devices?</summary>
    bool Matches(DeviceAdvertisement advertisement);

    TelemetryPacket ParseTelemetry(ReadOnlySpan<byte> packet);

    /// <summary>Display text of the frame for a command, e.g. "f:6.00s:0.00".</summary>
    string FormatFrame(DriveCommand command);

    /// <summary>The bytes for a command. Core re-checks them with <see cref="ForbiddenReason"/>.</summary>
    byte[] BuildFrame(DriveCommand command);

    /// <summary>Why these bytes must never be sent, or null for an allowed frame within the caps.</summary>
    string? ForbiddenReason(ReadOnlySpan<byte> frame);

    string DescribeTag(string tag);

    /// <summary>Rough state of charge for display.</summary>
    int BatteryPercent(double reading);

    // ---- only for devices that differ from the first one; the defaults describe the bike ----

    /// <summary>Rules for a device that is started and stopped by command; null for all others.</summary>
    BalanceRules? Balance => null;

    /// <summary>The frames that together make a stop, in the order they are sent.</summary>
    IReadOnlyList<DriveCommand> StopSequence => SingleStop;

    /// <summary>A new decoder for one connection.</summary>
    ITelemetryDecoder CreateDecoder() => new SinglePacketDecoder(this);

    Posture Classify(double? attitude, double? second, BalanceZeros? zeros = null) => Rules.Bands.Classify(attitude);

    /// <summary>
    /// What the firmware says about itself on this page of settings, or null when the page does not say. Read
    /// only; nothing is sent to find out.
    /// </summary>
    FirmwareInfo? ReadFirmware(TuningSnapshot page) => null;

    /// <summary>All flags of an open firmware, when this is the page that shows them.</summary>
    int? ReadAllFlags(TuningSnapshot page) => null;

    /// <summary>The flags of <see cref="ReadAllFlags"/> in words.</summary>
    IReadOnlyList<string> DescribeFlags(int flags) => [];

    /// <summary>The drive belt settings of an open firmware, when this is the page that shows them.</summary>
    BeltSettings? ReadBelt(TuningSnapshot page) => null;

    /// <summary>Which page of settings this is, counted from 1; null when its values do not tell.</summary>
    int? PageNumber(TuningSnapshot page) => null;

    /// <summary>False when the reported settings changed in a way nothing harmless explains.</summary>
    bool SameTuning(TuningSnapshot before, TuningSnapshot now) => before == now;

    bool IsRecordedTuning(TuningSnapshot tuning) => RecordedTuning is null || tuning == RecordedTuning;

    /// <summary>Settings the app puts in by itself after each switch-on; empty for a device that keeps its own.</summary>
    IReadOnlyList<ApprovedGains> GoodGains => [];

    /// <summary>Health rules of its own, instead of the thresholds in <see cref="Health"/>.</summary>
    IHealthRules? CreateHealthRules(TimeProvider time) => null;

    bool MonitorsHealth => Health is not null;

    bool HasStartGuide => Startup is not null || Balance is not null;

    /// <summary>"Steer" or "Spin": what left and right do on their own.</summary>
    string TurnVerb => "Steer";

    private static readonly IReadOnlyList<DriveCommand> SingleStop = [DriveCommand.Stop];
}
