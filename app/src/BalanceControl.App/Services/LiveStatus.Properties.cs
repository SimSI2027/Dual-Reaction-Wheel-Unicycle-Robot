using System.Collections.ObjectModel;
using BalanceControl.App.Controls;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;

namespace BalanceControl.App.Services;

/// <summary>The values the pages bind to.</summary>
public sealed partial class LiveStatus
{
    public ObservableCollection<TuningRow> Tuning { get; } = [];

    public ObservableCollection<DiscoveredBike> Discovered { get; } = [];

    /// <summary>Open balance health findings, most severe first.</summary>
    public ObservableCollection<HealthCard> HealthCards { get; } = [];

    // ---- connection ----
    [ObservableProperty] public partial ConnectionPhase Phase { get; set; }

    [ObservableProperty] public partial string ConnectionTitle { get; set; } = "Not connected";

    [ObservableProperty] public partial string? ConnectionDetail { get; set; }

    [ObservableProperty] public partial Tone ConnectionTone { get; set; }

    [ObservableProperty] public partial bool IsConnected { get; set; }

    [ObservableProperty] public partial bool IsBusy { get; set; }

    [ObservableProperty] public partial bool IsDemo { get; set; }

    [ObservableProperty] public partial string? DeviceName { get; set; }

    [ObservableProperty] public partial string? DeviceType { get; set; }

    [ObservableProperty] public partial string? MaskedAddress { get; set; }

    [ObservableProperty] public partial string SignalText { get; set; } = "Unknown";

    [ObservableProperty] public partial string? SignalDetail { get; set; }

    [ObservableProperty] public partial int SignalBars { get; set; }

    // ---- profile ----
    [ObservableProperty] public partial IDeviceProfile Profile { get; set; } = DeviceProfiles.Default;

    /// <summary>False for a monitor-only robot: nothing can be sent, so nothing can be armed.</summary>
    [ObservableProperty] public partial bool CanCommand { get; set; } = true;

    [ObservableProperty] public partial string? CommandNote { get; set; }

    /// <summary>The step that sets the approved balance settings, in words; null without one.</summary>
    [ObservableProperty] public partial string? GainsNote { get; set; }

    [ObservableProperty] public partial Tone GainsTone { get; set; }

    /// <summary>Started and stopped by command (see BalanceRules): shows the run panel and the second axis.</summary>
    [ObservableProperty] public partial bool HasStart { get; set; }

    /// <summary>The speed can be chosen.</summary>
    [ObservableProperty] public partial bool HasSpeed { get; set; } = true;

    [ObservableProperty] public partial string TurnLeftText { get; set; } = "Steer left";

    [ObservableProperty] public partial string TurnRightText { get; set; } = "Steer right";

    [ObservableProperty] public partial string DriveSubtitle { get; set; } = string.Empty;

    [ObservableProperty] public partial string GuideSummary { get; set; } = string.Empty;

    /// <summary>The balance zeros in words, for the read-outs.</summary>
    [ObservableProperty] public partial string ZerosText { get; set; } = string.Empty;

    /// <summary>The profile reports balance settings (the bike's PID gains).</summary>
    [ObservableProperty] public partial bool HasTuning { get; set; } = true;

    /// <summary>"bike", "robot": the profile's short name, for sentences.</summary>
    [ObservableProperty] public partial string Noun { get; set; } = "robot";

    [ObservableProperty] public partial string BandsTip { get; set; } = string.Empty;

    // ---- telemetry ----
    [ObservableProperty] public partial bool IsLive { get; set; }

    [ObservableProperty] public partial Tone TelemetryTone { get; set; }

    [ObservableProperty] public partial string RateText { get; set; } = "No data";

    [ObservableProperty] public partial double? Roll { get; set; }

    [ObservableProperty] public partial string RollText { get; set; } = "—";

    [ObservableProperty] public partial string PostureText { get; set; } = "Unknown";

    [ObservableProperty] public partial Posture Posture { get; set; }

    [ObservableProperty] public partial string GyroText { get; set; } = "—";

    [ObservableProperty] public partial string WheelText { get; set; } = "—";

    [ObservableProperty] public partial string PitchText { get; set; } = "—";

    /// <summary>The open firmware's fast data arrives: there is a heading to show.</summary>
    [ObservableProperty] public partial bool HasFastData { get; set; }

    /// <summary>"Heading +123.4°": which way the robot points since it was switched on, positive = turned left.</summary>
    [ObservableProperty] public partial string HeadingText { get; set; } = "—";

    /// <summary>"Fast data: 50 a second, none lost".</summary>
    [ObservableProperty] public partial string FastDataText { get; set; } = string.Empty;

    [ObservableProperty] public partial string WheelBText { get; set; } = "—";

    /// <summary>Both reaction wheels, or the one actuator.</summary>
    [ObservableProperty] public partial string WheelsText { get; set; } = "—";

    [ObservableProperty] public partial string LeanText { get; set; } = "—";

    /// <summary>Held against the balance point; null while lying, without readings, or for a robot without one.</summary>
    [ObservableProperty] public partial LevelReading? Level { get; set; }

    [ObservableProperty] public partial bool HasLevel { get; set; }

    [ObservableProperty] public partial bool IsLevel { get; set; }

    /// <summary>What it is compared with.</summary>
    [ObservableProperty] public partial string LevelText { get; set; } = string.Empty;

    [ObservableProperty] public partial string LevelRollText { get; set; } = "—";

    [ObservableProperty] public partial string LevelPitchText { get; set; } = "—";

    /// <summary>The calm voltage where the app judges one, else the last reading.</summary>
    [ObservableProperty] public partial string BatteryText { get; set; } = "—";

    /// <summary>"22.31 V under load", the lowest of the last 10 s; null where no calm voltage is judged.</summary>
    [ObservableProperty] public partial string? BatteryLoadText { get; set; }

    [ObservableProperty] public partial string BatteryPercentText { get; set; } = "Unknown";

    [ObservableProperty] public partial double BatteryPercent { get; set; }

    [ObservableProperty] public partial bool BatteryKnown { get; set; }

    [ObservableProperty] public partial bool BatteryLow { get; set; }

    [ObservableProperty] public partial Tone BatteryTone { get; set; }

    [ObservableProperty] public partial string BatteryNote { get; set; } = "Waiting for a reading";

    [ObservableProperty] public partial bool TuningKnown { get; set; }

    [ObservableProperty] public partial bool TuningMatches { get; set; }

    [ObservableProperty] public partial string MalformedText { get; set; } = "0";

    [ObservableProperty] public partial double[] RollHistory { get; set; } = [];

    [ObservableProperty] public partial double[] GyroHistory { get; set; } = [];

    [ObservableProperty] public partial double[] WheelHistory { get; set; } = [];

    [ObservableProperty] public partial double[] WheelBHistory { get; set; } = [];

    [ObservableProperty] public partial string WheelRangeText { get; set; } = string.Empty;

    // ---- the wheel display (robots with reaction wheels) ----

    /// <summary>All wheels now, for the drawing; null for a robot without reaction wheels.</summary>
    [ObservableProperty] public partial WheelsFrame? Wheels { get; set; }

    [ObservableProperty] public partial bool HasWheels { get; set; }

    /// <summary>Reaction wheel A, reaction wheel B, drive wheel: the rows beside the drawing.</summary>
    public IReadOnlyList<WheelRow> WheelRows { get; } = [new(), new(), new() { IsDrive = true }];

    /// <summary>"Calm", "Close to the limit", "At the stop limit", "No readings".</summary>
    [ObservableProperty] public partial string WheelsState { get; set; } = "No readings";

    [ObservableProperty] public partial Tone WheelsTone { get; set; }

    // ---- the three axes (robots with two reaction wheels and a drive wheel) ----

    /// <summary>Sideways, front to back and turning now, for the robot's picture; null for a robot without them.</summary>
    [ObservableProperty] public partial AxesFrame? Axes { get; set; }

    [ObservableProperty] public partial bool HasAxes { get; set; }

    /// <summary>The robot's picture is seen from behind (Settings).</summary>
    [ObservableProperty] public partial bool SceneFromBehind { get; set; }

    /// <summary>The lean at which the app stops a run: the outer ring of the picture, the full scale of a lean bar.</summary>
    [ObservableProperty] public partial double StopLean { get; set; } = 8;

    /// <summary>Where the warning starts and who stops where.</summary>
    [ObservableProperty] public partial string WheelsLegend { get; set; } = string.Empty;

    /// <summary>For screen readers: changes only when a wheel changes its band, and then at most every few seconds.</summary>
    [ObservableProperty] public partial string WheelsAnnouncement { get; set; } = string.Empty;

    [ObservableProperty] public partial string GyroRangeText { get; set; } = string.Empty;

    // ---- balance health ----
    [ObservableProperty] public partial bool HasHealthIssue { get; set; }

    [ObservableProperty] public partial string HealthText { get; set; } = "Unknown";

    [ObservableProperty] public partial Tone HealthTone { get; set; }

    /// <summary>False when the profile declares no health rules, or nothing is connected.</summary>
    [ObservableProperty] public partial bool HealthMonitored { get; set; }

    /// <summary>"Acknowledged: Battery low" while an acknowledged finding is still active.</summary>
    [ObservableProperty] public partial string? HealthAcknowledged { get; set; }

    [ObservableProperty] public partial string? GyroRestText { get; set; }

    // ---- start guide ----

    /// <summary>The connected robot has a guided start and the guide is not running: offer it.</summary>
    [ObservableProperty] public partial bool GuideOffered { get; set; }

    [ObservableProperty] public partial bool GuideActive { get; set; }

    /// <summary>Steps 1 to 3: waiting for the owner or the robot.</summary>
    [ObservableProperty] public partial bool GuideWaiting { get; set; }

    /// <summary>The robot is started by command and is held near its balance point now.</summary>
    [ObservableProperty] public partial bool GuideHolding { get; set; }

    /// <summary>The "release now" moment.</summary>
    [ObservableProperty] public partial bool GuideIsCue { get; set; }

    [ObservableProperty] public partial bool GuideIsOutcome { get; set; }

    [ObservableProperty] public partial bool GuideFailed { get; set; }

    [ObservableProperty] public partial int GuideNumber { get; set; }

    [ObservableProperty] public partial string GuideTitle { get; set; } = string.Empty;

    [ObservableProperty] public partial string GuideInstruction { get; set; } = string.Empty;

    [ObservableProperty] public partial Tone GuideTone { get; set; }

    [ObservableProperty] public partial IReadOnlyList<GuideStepRow> GuideSteps { get; set; } = [];

    /// <summary>Demo mode: says that the simulated owner does the hands-on steps.</summary>
    [ObservableProperty] public partial string? GuideDemoNote { get; set; }

    [ObservableProperty] public partial bool SoundOn { get; set; }

    // ---- safety ----
    [ObservableProperty] public partial bool IsArmed { get; set; }

    [ObservableProperty] public partial DriveMode? Mode { get; set; }

    [ObservableProperty] public partial string ArmTitle { get; set; } = "Disarmed";

    /// <summary>The steps of connecting, while there is one to wait for or one that failed.</summary>
    [ObservableProperty] public partial ConnectSteps ConnectSteps { get; set; } = ConnectSteps.None;

    [ObservableProperty] public partial bool HasConnectSteps { get; set; }

    [ObservableProperty] public partial string ArmDetail { get; set; } = "Nothing will be sent until you arm.";

    [ObservableProperty] public partial Tone ArmTone { get; set; }

    [ObservableProperty] public partial string? Lockout { get; set; }

    [ObservableProperty] public partial bool HasAlert { get; set; }

    [ObservableProperty] public partial string? AlertTitle { get; set; }

    [ObservableProperty] public partial string? AlertMessage { get; set; }

    [ObservableProperty] public partial Tone AlertTone { get; set; }

    [ObservableProperty] public partial AlertLevel AlertLevel { get; set; }

    [ObservableProperty] public partial DriveIntent Intent { get; set; }

    [ObservableProperty] public partial int DriveDirection { get; set; }

    [ObservableProperty] public partial int TurnDirection { get; set; }

    [ObservableProperty] public partial bool GoingForward { get; set; }

    [ObservableProperty] public partial bool GoingBack { get; set; }

    [ObservableProperty] public partial bool TurningLeft { get; set; }

    [ObservableProperty] public partial bool TurningRight { get; set; }

    [ObservableProperty] public partial bool GoingStraight { get; set; } = true;

    [ObservableProperty] public partial string CommandText { get; set; } = "Stopped";

    [ObservableProperty] public partial string FrameText { get; set; } = "—";

    [ObservableProperty] public partial string FrameDetail { get; set; } = "Nothing sent yet";

    [ObservableProperty] public partial string TxCountText { get; set; } = "0";

    [ObservableProperty] public partial bool StopConfirmed { get; set; } = true;

    /// <summary>
    /// Disarmed, and the last stop was not acknowledged. (While armed and moving a stop is always
    /// outstanding; that is not a fault.)
    /// </summary>
    [ObservableProperty] public partial bool StopOwed { get; set; }

    [ObservableProperty] public partial string DriveHint { get; set; } = "Arm to drive.";

    [ObservableProperty] public partial bool InputLocked { get; set; }

    [ObservableProperty] public partial string SpeedText { get; set; } = "6.00";

    [ObservableProperty] public partial string PadText { get; set; } = string.Empty;

    // ---- runs of a robot that is started by command ----
    [ObservableProperty] public partial bool SupervisedOn { get; set; }

    /// <summary>The app starts it by itself once it is held still.</summary>
    [ObservableProperty] public partial bool AutoStart { get; set; }

    [ObservableProperty] public partial bool IsRunning { get; set; }

    /// <summary>Which other ways stop it, next to the STOP button.</summary>
    [ObservableProperty] public partial string StopHint { get; set; } = string.Empty;

    /// <summary>Start would be sent now.</summary>
    [ObservableProperty] public partial bool CanStart { get; set; }

    /// <summary>The next start is counted down.</summary>
    [ObservableProperty] public partial bool Countdown { get; set; }

    /// <summary>The countdown start is switched on in the settings.</summary>
    [ObservableProperty] public partial bool CountdownOn { get; set; }

    /// <summary>The bench day setting is on: its stricter limits hold in every run.</summary>
    [ObservableProperty] public partial bool BenchDayOn { get; set; }

    /// <summary>How the last run ended is shown until the next arming.</summary>
    [ObservableProperty] public partial bool HasLastRun { get; set; }

    /// <summary>The robot in the reading the last run ended with (<see cref="StopPicture"/>).</summary>
    [ObservableProperty] public partial AxesFrame? StoppedAxes { get; set; }

    [ObservableProperty] public partial bool HasStoppedAxes { get; set; }

    [ObservableProperty] public partial string StoppedText { get; set; } = string.Empty;

    [ObservableProperty] public partial string LastRunTitle { get; set; } = string.Empty;

    [ObservableProperty] public partial string LastRunWhy { get; set; } = string.Empty;

    /// <summary>What the firmware itself said about it.</summary>
    [ObservableProperty] public partial string LastRunFirmware { get; set; } = string.Empty;

    [ObservableProperty] public partial Tone LastRunTone { get; set; }

    /// <summary>A countdown was begun and has not ended.</summary>
    [ObservableProperty] public partial bool CountdownAsked { get; set; }

    [ObservableProperty] public partial string StartLabel { get; set; } = "Start";

    [ObservableProperty] public partial string StartHint { get; set; } = string.Empty;

    /// <summary>What the controller's A button does now.</summary>
    [ObservableProperty] public partial string ControllerStartText { get; set; } = "A starts, like Enter.";

    /// <summary>What happens now, or what Start is waiting for.</summary>
    [ObservableProperty] public partial string RunText { get; set; } = string.Empty;

    /// <summary>How far the run is and when it stops, for the bar that fills.</summary>
    [ObservableProperty] public partial RunTime RunTime { get; set; } = new(0, string.Empty, string.Empty);

    /// <summary>"26.6 s of 30 s left"; says the run length while not running.</summary>
    [ObservableProperty] public partial string RunLeftText { get; set; } = string.Empty;

    // ---- the frames the robot took ----

    /// <summary>"accepted 0.2 s ago": how old the last frame is that the robot acknowledged.</summary>
    [ObservableProperty] public partial string AcceptedText { get; set; } = string.Empty;

    /// <summary>Caution while armed and nothing was accepted for a second.</summary>
    [ObservableProperty] public partial Tone AcceptedTone { get; set; }

    // ---- what the robot's firmware said about itself ----

    /// <summary>"Stock firmware", "Reworked firmware 1.0.0", or "Not read yet".</summary>
    [ObservableProperty] public partial string FirmwareName { get; set; } = "Not read yet";

    [ObservableProperty] public partial Tone FirmwareTone { get; set; }

    [ObservableProperty] public partial string FirmwareDetail { get; set; } = string.Empty;

    /// <summary>"Firmware on trial" or "Firmware confirmed"; empty when the robot did not say.</summary>
    [ObservableProperty] public partial string TrialTitle { get; set; } = string.Empty;

    [ObservableProperty] public partial string TrialText { get; set; } = string.Empty;

    [ObservableProperty] public partial bool IsOnTrial { get; set; }

    /// <summary>Confirmed: the line that stays.</summary>
    [ObservableProperty] public partial bool IsConfirmed { get; set; }

    /// <summary>The balance zeros in use and where they come from.</summary>
    [ObservableProperty] public partial string ZerosInUseText { get; set; } = string.Empty;

    /// <summary>Whether the robot stops by itself when the link fails.</summary>
    [ObservableProperty] public partial string DeadManText { get; set; } = string.Empty;

    [ObservableProperty] public partial Tone DeadManTone { get; set; }

    /// <summary>Why the firmware last refused a start or stopped by itself; empty when it cannot say.</summary>
    [ObservableProperty] public partial string LastStopText { get; set; } = string.Empty;

    [ObservableProperty] public partial Tone LastStopTone { get; set; }

    /// <summary>The firmware's flags in words; empty when none is set.</summary>
    [ObservableProperty] public partial string FirmwareFlagsText { get; set; } = string.Empty;

    /// <summary>The support for the open firmware 2.x is switched on (Settings, Experimental).</summary>
    [ObservableProperty] public partial bool OpenFirmwareOn { get; set; }

    /// <summary>The robot said which program it runs, or the support for the open firmware is on: the Firmware page is in the menu.</summary>
    [ObservableProperty] public partial bool HasFirmwarePage { get; set; }

    /// <summary>The robot runs an open firmware the app knows, and its support is on: turns by angle can be offered.</summary>
    [ObservableProperty] public partial bool HasTurns { get; set; }

    /// <summary>A turn by angle is under way.</summary>
    [ObservableProperty] public partial bool IsTurningBy { get; set; }

    /// <summary>How the last turn by angle ended.</summary>
    [ObservableProperty] public partial string? TurnNote { get; set; }

    /// <summary>The next start plays the test pattern by itself, or this run does.</summary>
    [ObservableProperty] public partial bool PatternOn { get; set; }

    /// <summary>Which pattern is on; null when none is.</summary>
    [ObservableProperty] public partial string? PatternName { get; set; }

    /// <summary>Where the test pattern is, or how it ended.</summary>
    [ObservableProperty] public partial string? PatternText { get; set; }

    /// <summary>A flight that runs itself is on (the owner's order F8).</summary>
    [ObservableProperty] public partial bool FlightOn { get; set; }

    /// <summary>Where it is and what it waits for; after it, how it ended.</summary>
    [ObservableProperty] public partial string? FlightText { get; set; }

    /// <summary>Open firmware 2.5.0 holds its home: the button and the map are shown.</summary>
    [ObservableProperty] public partial bool HasHome { get; set; }

    /// <summary>Where the robot says it stands from home, for the map; null until it told.</summary>
    [ObservableProperty] public partial Core.Telemetry.HomeStatus? Home { get; set; }

    /// <summary>The way home, how coming home ended, or where it says it stands.</summary>
    [ObservableProperty] public partial string? HomeText { get; set; }

    [ObservableProperty] public partial bool ComingHome { get; set; }

    /// <summary>Open firmware 2.7.0 on: what the robot told last by itself, in words.</summary>
    [ObservableProperty] public partial string? ToldText { get; set; }

    [ObservableProperty] public partial bool CanComeHome { get; set; }

    /// <summary>Open firmware 2.3.0: where the fetch of the last run's black box is.</summary>
    [ObservableProperty] public partial string? BlackBoxNote { get; set; }

    /// <summary>Open firmware 2.9.3: it takes the gyro's scale, so the calibration at a wall is offered.</summary>
    [ObservableProperty] public partial bool HasGyroScale { get; set; }

    [ObservableProperty] public partial bool GyroCalibrating { get; set; }

    [ObservableProperty] public partial bool CanCalibrateGyro { get; set; }

    /// <summary>Why the calibration would not begin now, or what it does.</summary>
    [ObservableProperty] public partial string GyroHint { get; set; } = string.Empty;

    /// <summary>What the calibration waits for, or how the last one ended.</summary>
    [ObservableProperty] public partial string? GyroCalibrationText { get; set; }

    [ObservableProperty] public partial string? GyroScaleText { get; set; }

    /// <summary>The firmware has the two zero commands.</summary>
    [ObservableProperty] public partial bool HasZeroCommands { get; set; }

    /// <summary>"Calibrate" would be sent now.</summary>
    [ObservableProperty] public partial bool CanCalibrate { get; set; }

    /// <summary>Why not, for the tooltip.</summary>
    [ObservableProperty] public partial string CalibrateHint { get; set; } = string.Empty;

    [ObservableProperty] public partial bool CanFactoryZero { get; set; }

    [ObservableProperty] public partial string FactoryZeroHint { get; set; } = string.Empty;

    /// <summary>A calibration under way, in words; null when none.</summary>
    [ObservableProperty] public partial string? CalibrationNote { get; set; }
}
