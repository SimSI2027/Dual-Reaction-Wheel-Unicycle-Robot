using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>How the bike is placed while armed. Each mode has its own posture gate.</summary>
public enum DriveMode
{
    /// <summary>Bike lying on its side, wheels free (the default test position).</summary>
    Bench,

    /// <summary>Bike balancing on the floor; moves only while roll is 78-98°.</summary>
    Floor,

    /// <summary>
    /// A device with start and stop commands whose start and movement frames are still unverified.
    /// Must be switched on in every session before it can be armed.
    /// </summary>
    Supervised,
}

/// <summary>The step after switching on that sets the approved balance settings.</summary>
public enum GainsState
{
    /// <summary>Nothing to set on this device, or not connected.</summary>
    None,

    /// <summary>Not lying still yet.</summary>
    Waiting,

    Working,

    /// <summary>Every page was read back with the approved values.</summary>
    Done,

    /// <summary>At least one page holds other values, set by hand for a test; those were left alone.</summary>
    Custom,

    /// <summary>The robot did not answer as expected. Nothing more is sent and arming is blocked.</summary>
    Failed,
}

/// <summary>A frame on its way to the robot, or what became of it (<see cref="Done"/>).</summary>
/// <param name="Number">The same for both notes of one frame.</param>
public sealed record FrameNote(long Number, DriveFrame Frame, string Reason)
{
    public bool Done { get; init; }

    /// <summary>From the write to its result.</summary>
    public TimeSpan Took { get; init; }

    /// <summary>Null when the Bluetooth stack acknowledged it. That is no proof that the robot acted.</summary>
    public string? Error { get; init; }
}

public sealed record ReadinessCheck(string Title, bool Passed, string Detail);

/// <summary>Every condition that must hold before arming, with a plain explanation.</summary>
public sealed record Readiness(DriveMode Mode, IReadOnlyList<ReadinessCheck> Checks)
{
    public bool CanArm => Checks.All(c => c.Passed);

    public ReadinessCheck? FirstFailure => Checks.FirstOrDefault(c => !c.Passed);
}

public enum AlertLevel
{
    Info,
    Warning,
    Critical,
}

/// <summary>The message the UI shows prominently until it is dismissed or replaced.</summary>
public sealed record SafetyAlert(AlertLevel Level, string Title, string Message, DateTimeOffset Time);

/// <summary>The last transmitted frame and what happened to it.</summary>
public sealed record TxRecord(string Text, string Hex, string Reason, DateTimeOffset Time, bool? Acknowledged);

public sealed record ArmResult(bool Success, string Message);

/// <summary>A consistent copy of the safety state for the UI.</summary>
public sealed record SafetyStatus
{
    public bool IsConnected { get; init; }
    public bool IsArmed { get; init; }
    public DriveMode? Mode { get; init; }

    /// <summary>The command being sent now (stop when idle or disarmed).</summary>
    public DriveCommand Current { get; init; }

    public DriveIntent Intent { get; init; }

    /// <summary>True when the last acknowledged frame was a stop (or nothing was ever sent).</summary>
    public bool StopConfirmed { get; init; } = true;

    /// <summary>The robot connected now acknowledged a stop, and nothing that could move it was sent since.</summary>
    public bool StopAcknowledged { get; init; }

    /// <summary>The readings show a robot that balances, whoever started it. Always false for the bike.</summary>
    public bool LooksActive { get; init; }

    /// <summary>Movement is held off until every key is released.</summary>
    public bool InputLocked { get; init; }

    /// <summary>True when movement is locked because the window lost focus (click it, then release the keys).</summary>
    public bool FocusLost { get; init; }

    /// <summary>A device whose stop was never confirmed and that is no longer connected; null when none.</summary>
    public string? Stranded { get; init; }

    /// <summary>Why movement is paused right now, if it is (e.g. leaning in floor mode).</summary>
    public string? PauseNote { get; init; }

    public TuningSnapshot? Baseline { get; init; }

    /// <summary>Set when the PID values changed: arming is blocked until reconnecting.</summary>
    public string? Lockout { get; init; }

    public SafetyAlert? Alert { get; init; }
    public TxRecord? LastTx { get; init; }
    public long TxCount { get; init; }
    public DrivePolicy Policy { get; init; } = DrivePolicy.Default;

    /// <summary>The operator switched supervised verification on in this link session.</summary>
    public bool SupervisedOn { get; init; }

    /// <summary>The app starts the robot by itself once it is held still at its balance point.</summary>
    public bool AutoStart { get; init; }

    /// <summary>The firmware takes the start in his hands and catches the robot (F6): the app's start window is the wide one.</summary>
    public bool WideStart { get; init; }

    /// <summary>
    /// For the tone that leads his hands to the start (<see cref="Telemetry.StartTone"/>): how near the robot is to the wide start window,
    /// 0 (far) to <see cref="Telemetry.StartTone.Inside"/>. Null: nothing to say (not armed for a start by itself, or not upright in his hands).
    /// </summary>
    public int? StartTone { get; init; }

    /// <summary>
    /// The link is lost in a run of a firmware that holds its place (2.9.1 on): the run is still on, the robot stands by itself, and the app connects
    /// again. No stop reaches it now but the power switch.
    /// </summary>
    public bool HoldsWithoutLink { get; init; }

    /// <summary>A stop was pressed while there was no link: it is the first frame of the next connection.</summary>
    public bool StopKept { get; init; }

    /// <summary>A flight that runs itself is on (the owner's order F8): the app arms again, plays the next pattern and goes on until its list is flown or Space ends it.</summary>
    public bool FlightOn { get; init; }

    /// <summary>Where that flight is, and what it waits for; null without one.</summary>
    public string? FlightText { get; init; }

    /// <summary>
    /// A flight day (the owner's decision, F9): a flight is on, or its sentence was typed today. Enter then neither starts nor arms again on
    /// the Drive page; a flight starts and arms by itself.
    /// </summary>
    public bool FlightDay { get; init; }

    /// <summary>Open firmware 2.5.0: the way home, how coming home ended, or where the robot says it stands from home; null when nothing is told.</summary>
    public string? HomeText { get; init; }

    /// <summary>Open firmware 2.7.0: what the robot told last by itself: a drive by distance over, a touch from the side, what its filter learnt; null: nothing in this run.</summary>
    public string? ToldText { get; init; }

    /// <summary>"Come home" was asked for and is not over.</summary>
    public bool ComingHome { get; init; }

    /// <summary><see cref="SafetyController.ComeHome"/> would be taken now.</summary>
    public bool CanComeHome { get; init; }

    /// <summary>The app's setting "Run again with Enter".</summary>
    public bool RunAgainOn { get; init; }

    /// <summary><see cref="SafetyController.ArmAgain"/> may be tried now.</summary>
    public bool CanArmAgain { get; init; }

    /// <summary>The app's setting: that start waits for a key or a click and counts three, two, one, go first.</summary>
    public bool CountdownOn { get; init; }

    /// <summary>The app's setting: the stricter limits of <see cref="Safety.BenchDay"/> hold in every run.</summary>
    public bool BenchDayOn { get; init; }

    /// <summary>Degrees from the zeros at which the app ends a run now: the device's 8°, and 14° while a curve, a circle or a lab run plays (the owner's approval F20).</summary>
    public double? LeanStop { get; init; }

    /// <summary>The set of the standing wheel's hold that a lab kept in this session of the app (open firmware 3.1.0); null: none did.</summary>
    public int? LabKept { get; init; }

    /// <summary>The next start is counted down.</summary>
    public bool Countdown => CountdownOn && AutoStart;

    /// <summary>A key or a click began a countdown: the voice leads to the balance point or counts.</summary>
    public bool CountdownAsked { get; init; }

    /// <summary>The numbers are being counted.</summary>
    public bool CountingDown { get; init; }

    /// <summary>Where the step that sets the approved balance settings is.</summary>
    public GainsState Gains { get; init; }

    /// <summary>The same for the operator; null when the device has no such step.</summary>
    public string? GainsNote { get; init; }

    /// <summary>What the robot's firmware reported about itself in this connection; null until it did.</summary>
    public FirmwareInfo? Firmware { get; init; }

    /// <summary>What a reworked firmware said about the end of the last run, in a sentence; null when nothing.</summary>
    public string? FirmwareNote { get; init; }

    /// <summary>
    /// The robot did not answer when the app asked again whether its new firmware has confirmed itself. The app asks no more in this
    /// connection.
    /// </summary>
    public bool TrialUnread { get; init; }

    /// <summary>A calibration of the balance zero is asked for or under way.</summary>
    public bool Calibrating { get; init; }

    /// <summary>The same for the operator; null when there is nothing to say.</summary>
    public string? CalibrationNote { get; init; }

    /// <summary>A turn by angle is asked for or under way.</summary>
    public bool Turning { get; init; }

    /// <summary>What became of the last turn by angle in this run; null before the first.</summary>
    public string? TurnNote { get; init; }

    /// <summary>The next start plays a test pattern by itself, or this run does.</summary>
    public bool PatternOn { get; init; }

    /// <summary>Which pattern that is; null when none is on.</summary>
    public string? PatternName { get; init; }

    /// <summary>A step of the test pattern is being played.</summary>
    public bool PatternPlaying { get; init; }

    /// <summary>Where the test pattern is, or how it ended; null when there is nothing to say.</summary>
    public string? PatternText { get; init; }

    /// <summary>Open firmware 2.3.0: where the fetch of the black box of the last run is; null when there is nothing to say.</summary>
    public string? BlackBoxNote { get; init; }

    /// <summary>Open firmware 2.9.3: the calibration of the gyro at a wall is on.</summary>
    public bool GyroCalibrating { get; init; }

    /// <summary>What that calibration waits for, or how the last one ended; null before the first.</summary>
    public string? GyroText { get; init; }

    /// <summary>Open firmware 2.9.3: the scale of the gyro the robot was told in this connection, in a sentence; null for any other firmware.</summary>
    public string? GyroScaleText { get; init; }

    /// <summary>Open firmware 2.3.0: the laws it uses as far as this connection knows ("turns at once, drives stride"); null for any other firmware.</summary>
    public string? Laws { get; init; }

    /// <summary>The operator switched the support for the open firmware 2.x on (Settings, Experimental).</summary>
    public bool OpenFirmwareSupport { get; init; }

    /// <summary>When the robot last acknowledged a frame; null before the first.</summary>
    public DateTimeOffset? LastAccepted { get; init; }

    /// <summary>Start was sent and no stop since: the device is balancing under the app's control.</summary>
    public bool IsRunning { get; init; }

    /// <summary>The run stops by itself after this long.</summary>
    public TimeSpan RunLimit { get; init; }

    /// <summary>Time left in the current run; null when not running.</summary>
    public TimeSpan? RunRemaining { get; init; }

    /// <summary>How long the current run has lasted; null when not running.</summary>
    public TimeSpan? RunElapsed { get; init; }

    /// <summary>How the last run ended, until the next arming; null without one.</summary>
    public RunOutcome? LastRun { get; init; }

    /// <summary>Why Start would be refused right now; null when it would be sent (or there is no start).</summary>
    public string? StartGate { get; init; }

    /// <summary>The profile of the connected device (or the default profile).</summary>
    public IDeviceProfile Profile { get; init; } = DeviceProfiles.Default;
}
