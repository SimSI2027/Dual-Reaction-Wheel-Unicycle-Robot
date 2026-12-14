using System.Collections.ObjectModel;
using System.Globalization;
using System.Windows.Threading;
using BalanceControl.App.Controls;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;

namespace BalanceControl.App.Services;

public sealed record TuningRow(string Name, string Tag, string Value, string? Recorded, bool Matches)
{
    /// <summary>The automation name of the row (a record's own ToString lists every field).</summary>
    public override string ToString() => $"{Name} {Value}";
}

public sealed record NumberedStep(int Number, string Text)
{
    public override string ToString() => $"{Number}. {Text}";
}

/// <summary>One balance health finding as the UI shows it: what, why, and what to do, in order.</summary>
public sealed record HealthCard(
    HealthIssue Issue, string Title, string Why, IReadOnlyList<NumberedStep> Steps, Tone Tone, bool CanAcknowledge, bool OffersStartGuide)
{
    /// <summary>What a screen reader announces for the card.</summary>
    public string Spoken => $"{Title}. {string.Join(' ', Steps.Select(s => s.Text))}";

    public override string ToString() => Spoken;

    /// <summary>Compared instead of the record itself (lists have no value equality).</summary>
    public string Signature => $"{Issue}|{Title}|{Why}|{Tone}|{CanAcknowledge}|{OffersStartGuide}|{string.Join('|', Steps.Select(s => s.Text))}";
}

/// <summary>One of the four steps of the start guide, for the step strip.</summary>
public sealed record GuideStepRow(int Number, string Label, bool IsDone, bool IsCurrent)
{
    public string Spoken => $"Step {Number}, {Label}{(IsDone ? ", done" : IsCurrent ? ", now" : string.Empty)}";

    public override string ToString() => Spoken;
}

/// <summary>
/// One place the UI reads the live state from. Polls the connection, telemetry and safety core on
/// the UI thread (20 Hz) so no page ever handles a background-thread event.
/// </summary>
public sealed partial class LiveStatus : ObservableObject, IDisposable
{
    private static readonly TimeSpan SparkWindow = TimeSpan.FromSeconds(10);
    private const int SparkPoints = 200;

    private readonly ConnectionManager _connection;
    private readonly SafetyController _safety;
    private readonly TelemetryMonitor _telemetry;
    private readonly BalanceHealthMonitor _health;
    private readonly AppTransportProvider _transports;
    private readonly StartupCoach _coach;
    private readonly CueSound _sound;
    private readonly DemoOwner _owner;
    private readonly DispatcherTimer _timer;
    private int _tick;
    private TuningSnapshot? _shownTuning;
    private HealthIssue? _alarmed;
    private int _guideShown = -1;
    private IReadOnlyList<string>? _guideLabels;

    public LiveStatus(
        ConnectionManager connection,
        SafetyController safety,
        TelemetryMonitor telemetry,
        BalanceHealthMonitor health,
        AppTransportProvider transports,
        StartupCoach coach,
        CueSound sound,
        DemoOwner owner)
    {
        _connection = connection;
        _safety = safety;
        _telemetry = telemetry;
        _health = health;
        _transports = transports;
        _coach = coach;
        _sound = sound;
        _owner = owner;

        // The tone starts on the thread that saw the packet: no wait for the next screen refresh.
        coach.ReleaseCue += (_, _) => sound.PlayRelease();
        _timer = new DispatcherTimer(DispatcherPriority.Normal) { Interval = TimeSpan.FromMilliseconds(50) };
        _timer.Tick += (_, _) => Refresh();
        Refresh();
        _timer.Start();
    }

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

    [ObservableProperty] public partial string WheelBText { get; set; } = "—";

    /// <summary>Both flywheels, or the one actuator.</summary>
    [ObservableProperty] public partial string WheelsText { get; set; } = "—";

    [ObservableProperty] public partial string LeanText { get; set; } = "—";

    [ObservableProperty] public partial string BatteryText { get; set; } = "—";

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

    /// <summary>What happens now, or what Start is waiting for.</summary>
    [ObservableProperty] public partial string RunText { get; set; } = string.Empty;

    /// <summary>Re-reads everything now (after an action, so the UI does not wait for the next tick).</summary>
    public void Refresh()
    {
        _tick++;
        var snapshot = _telemetry.Snapshot();
        var status = _safety.Status;
        RefreshProfile(snapshot.Profile);
        RefreshConnection();
        RefreshTelemetry(snapshot);
        RefreshGuide();
        RefreshHealth();
        RefreshSafety(status, snapshot);
        if (_tick % 2 == 0)
        {
            RefreshHistory();
        }
    }

    public void Dispose() => _timer.Stop();

    private void RefreshProfile(IDeviceProfile profile)
    {
        if (ReferenceEquals(profile, Profile) && BandsTip.Length > 0)
        {
            return;
        }

        Profile = profile;
        CanCommand = profile.Commands != CommandSupport.MonitorOnly;
        CommandNote = profile.CommandNote;
        HasStart = profile.Balance is not null;
        HasSpeed = CanCommand && !HasStart;
        TurnLeftText = $"{profile.TurnVerb} left";
        TurnRightText = $"{profile.TurnVerb} right";
        DriveSubtitle = HasStart
            ? $"Measure, arm, start, let go. Let go of a direction and the {profile.ShortName} balances on the spot. When it stops, it falls onto its mat."
            : $"Arm, then hold a direction to move. Let go and the {profile.ShortName} stops.";
        GuideSummary = HasStart
            ? $"Switch on lying still, wait, hold near balance, start, let go. The app watches the {profile.ShortName} and tells you the moment to let go."
            : $"Switch off, hold upright, switch on. The app watches the {profile.ShortName} start and tells you the moment to let go.";
        StopHint = HasStart ? "Space or Esc, armed or not. Letting go of a direction does not stop it." : "Space or Esc, armed or not. Releasing every key also stops.";
        ZerosText = profile.Balance is { } zeros
            ? string.Create(CultureInfo.CurrentCulture, $"Balance zeros {zeros.ZeroRoll:0.0}° sideways, {zeros.ZeroPitch:0.0}° front to back")
            : string.Empty;
        HasTuning = profile.TuningTags.Count > 0;
        Noun = profile.ShortName;
        var bands = profile.Rules.Bands;
        BandsTip = string.Create(
            CultureInfo.CurrentCulture,
            $"Green: upright band ({bands.UprightMin:0}–{bands.UprightMax:0}°). Amber: held range ({bands.HeldMin:0}–{bands.HeldMax:0}°).");
    }

    private void RefreshConnection()
    {
        Phase = _connection.Phase;
        IsBusy = _connection.IsBusy;
        IsDemo = _transports.DemoMode;
        IsConnected = _connection.IsConnected;
        var bike = _connection.Bike;
        DeviceName = bike?.Name;
        DeviceType = bike?.Profile.DisplayName;
        MaskedAddress = bike?.MaskedAddress;
        SignalText = DiscoveredBike.SignalQuality(bike?.Rssi);
        SignalDetail = bike?.Rssi is { } rssi ? string.Create(CultureInfo.CurrentCulture, $"{rssi} dBm when found") : null;
        SignalBars = bike?.Rssi switch
        {
            null => 0,
            >= -55 => 4,
            >= -67 => 3,
            >= -80 => 2,
            _ => 1,
        };
        (ConnectionTitle, ConnectionTone) = Phase switch
        {
            ConnectionPhase.Connected => ("Connected", Tone.Safe),
            ConnectionPhase.Scanning => ("Looking for robots", Tone.Neutral),
            ConnectionPhase.Connecting => ("Connecting", Tone.Neutral),
            ConnectionPhase.Reconnecting => ("Reconnecting", Tone.Caution),
            ConnectionPhase.NoBikeFound => ("Nothing found", Tone.Neutral),
            ConnectionPhase.BluetoothUnavailable => ("Bluetooth is off", Tone.Caution),
            ConnectionPhase.Lost => ("Connection lost", Tone.Critical),
            ConnectionPhase.Failed => ("Could not connect", Tone.Critical),
            _ => ("Not connected", Tone.Neutral),
        };
        ConnectionDetail = _connection.Detail;
        var found = _connection.Discovered;
        if (!found.SequenceEqual(Discovered))
        {
            Discovered.Clear();
            foreach (var b in found)
            {
                Discovered.Add(b);
            }
        }
    }

    private void RefreshTelemetry(TelemetrySnapshot s)
    {
        var culture = CultureInfo.CurrentCulture;
        IsLive = s.IsLive;
        TelemetryTone = s.IsLive ? Tone.Safe : IsConnected ? Tone.Critical : Tone.Neutral;
        RateText = s.IsLive ? string.Create(culture, $"{s.RateHz:0} Hz") : IsConnected ? "Stale" : "No data";
        Roll = s.IsLive ? s.Roll : null;
        RollText = s.Roll is { } roll && s.IsLive ? string.Create(culture, $"{roll:0.0}°") : "—";
        Posture = s.IsLive ? s.Posture : Posture.Unknown;
        PostureText = HasStart && Posture == Posture.Side
            ? "Lying down" // it lies on its front as well as on its side
            : BalanceControl.Core.Telemetry.PostureText.Describe(Posture);
        GyroText = s.Gyro is { } gyro && s.IsLive ? gyro.ToString(culture) : "—";
        WheelText = s.Wheel is { } wheel && s.IsLive ? wheel.ToString(culture) : "—";
        PitchText = s.Pitch is { } pitch && s.IsLive ? string.Create(culture, $"{pitch:0.0}°") : "—";
        WheelBText = s.WheelB is { } wheelB && s.IsLive ? wheelB.ToString(culture) : "—";
        WheelsText = HasStart ? $"{WheelText} / {WheelBText}" : WheelText;
        LeanText = s.Lean is { } lean && s.IsLive ? string.Create(culture, $"{lean:0.0}° from the zeros") : "—";
        MalformedText = s.MalformedCount.ToString(culture);

        var min = s.Profile.Rules.MinBattery;
        BatteryKnown = s.Battery is not null;
        BatteryText = s.Battery is { } volts ? string.Create(culture, $"{volts:0.00}") : s.BatteryRaw ?? "—";
        BatteryPercent = s.BatteryPercent ?? 0;
        BatteryPercentText = s.BatteryPercent is { } pct ? string.Create(culture, $"About {pct} %") : "Unknown";
        BatteryLow = s.Battery is > 0 and { } v && v < min;
        (BatteryTone, BatteryNote) = s.Battery switch
        {
            // Not live: the number on screen is the last one received, not the battery now.
            not null when !s.IsLive => (Tone.Neutral, "Last reading. Telemetry has stopped."),
            null when s.BatteryRaw is not null => (Tone.Caution, "The reading could not be understood"),
            0.0 => (Tone.Neutral, "Just switched on. The first reading takes about 6 seconds."),
            null => (Tone.Neutral, IsConnected ? "Waiting for a reading" : "Connect to read the battery"),
            { } v2 when v2 < min => (Tone.Critical, string.Create(culture, $"Below {min:0.0} V. Charge before driving.")),
            { } v3 when v3 < min + (HasStart ? 0.4 : 0.1) => (Tone.Caution, "Low. Charge soon."),
            _ => (Tone.Safe, "Ready to drive"),
        };

        var tuning = s.Tuning;
        TuningKnown = tuning is not null;
        var recorded = s.Profile.RecordedTuning;
        TuningMatches = tuning is not null && recorded is not null && s.Profile.IsRecordedTuning(tuning);
        if (!ReferenceEquals(tuning, _shownTuning) && tuning != _shownTuning)
        {
            _shownTuning = tuning;
            Tuning.Clear();
            foreach (var tag in s.Profile.TuningTags)
            {
                var value = tuning?[tag];
                var expected = recorded?[tag];
                Tuning.Add(new TuningRow(s.Profile.DescribeTag(tag), tag, value ?? "—", expected, value is null || value == expected || TuningMatches));
            }
        }
    }

    private void RefreshHealth()
    {
        var report = IsConnected ? _health.Evaluate() : BalanceHealthReport.Unknown;
        HealthText = report.Headline;
        HealthMonitored = IsConnected && Profile.MonitorsHealth;
        GyroRestText = report.GyroAtRest is { } rest ? string.Create(CultureInfo.CurrentCulture, $"At rest: {rest}") : null;
        var acknowledged = report.Findings.Where(f => f.Acknowledged).Select(f => f.Title).ToList();
        HealthAcknowledged = acknowledged.Count == 0 ? null : "Acknowledged: " + string.Join(", ", acknowledged);

        var cards = report.Open.Select(f => new HealthCard(
            f.Issue,
            f.Title,
            f.Why.Length > 0 ? f.Why : f.Fix,
            [.. f.Steps.Select((text, i) => new NumberedStep(i + 1, text))],
            f.Level == HealthLevel.Critical ? Tone.Critical : Tone.Caution,
            f.CanAcknowledge,
            f.OffersStartGuide && Profile.HasStartGuide && !GuideActive)).ToList(); // the open guide has its own "Try again"
        if (!cards.Select(c => c.Signature).SequenceEqual(HealthCards.Select(c => c.Signature)))
        {
            HealthCards.Clear();
            foreach (var card in cards)
            {
                HealthCards.Add(card);
            }
        }

        // The one finding that needs hands within seconds also gets a sound, once per episode.
        var urgent = report.Top is { Level: HealthLevel.Critical } critical ? critical.Issue : (HealthIssue?)null;
        if (urgent is not null && urgent != _alarmed)
        {
            _sound.PlayWarning();
        }

        _alarmed = urgent;

        HealthTone = report.Level switch
        {
            HealthLevel.Critical => Tone.Critical,
            HealthLevel.Warning => Tone.Caution,
            HealthLevel.Ok => Tone.Safe,
            _ => Tone.Neutral,
        };
        HasHealthIssue = cards.Count > 0;
    }

    private void RefreshGuide()
    {
        var status = _coach.Evaluate();
        SoundOn = _sound.Enabled;
        GuideActive = status.IsActive;
        GuideOffered = IsConnected && Profile.HasStartGuide && !status.IsActive;
        GuideIsCue = status.IsCue;
        GuideIsOutcome = status.IsOutcome;
        GuideFailed = status.IsOutcome && !status.Succeeded;
        GuideWaiting = status.Number is >= 1 and <= 3;
        GuideNumber = status.Number;
        GuideTitle = status.Title;
        GuideInstruction = status.Instruction;
        GuideTone = status switch
        {
            { IsCue: true } or { Succeeded: true } => Tone.Safe,
            { Step: StartupStep.Runaway } => Tone.Critical,
            { IsOutcome: true } => Tone.Caution,
            _ => Tone.Neutral,
        };
        GuideDemoNote = !IsDemo ? null
            : _owner.IsActive ? "Demo: a simulated owner does the hands-on steps for you."
            : "Demo: use the Simulator page to switch the simulated robot off and on, hold it and let go.";

        // Done steps: everything before the current one; after the cue, all four.
        var reached = status.Step switch
        {
            StartupStep.Balancing => 5,
            StartupStep.Release => 4,
            _ when status.IsOutcome => 0,
            _ => status.Number,
        };
        if (reached != _guideShown || !ReferenceEquals(status.Labels, _guideLabels))
        {
            _guideShown = reached;
            _guideLabels = status.Labels;
            GuideSteps = [.. status.Labels.Select((label, i) => new GuideStepRow(i + 1, label, i + 1 < reached, i + 1 == reached))];
        }
    }

    private void RefreshSafety(SafetyStatus status, TelemetrySnapshot snapshot)
    {
        var culture = CultureInfo.CurrentCulture;
        IsArmed = status.IsArmed;
        Mode = status.Mode;
        Lockout = status.Lockout;
        GainsNote = status.GainsNote;
        GainsTone = status.Gains switch
        {
            GainsState.Done => Tone.Safe,
            GainsState.Failed => Tone.Critical,
            GainsState.Custom or GainsState.Waiting => Tone.Caution,
            _ => Tone.Neutral,
        };
        StopConfirmed = status.StopConfirmed;
        StopOwed = !status.StopConfirmed && !status.IsArmed;
        InputLocked = status.InputLocked;
        Intent = status.Intent;
        var modeTitle = status.Mode is { } m ? status.Profile.Modes.FirstOrDefault(x => x.Mode == m)?.Title ?? m.ToString() : null;
        (ArmTitle, ArmDetail, ArmTone) = status switch
        {
            { Lockout: { } why } => ("Locked", why, Tone.Critical),
            { IsRunning: true } => ($"Running · {modeTitle}", "Space or Esc stops it.", Tone.Caution),
            { IsArmed: true } when HasStart => ($"Armed · {modeTitle}", $"Nothing is sent until you press Start, or the {Noun}'s own button.", Tone.Caution),
            { IsArmed: true, PauseNote: { } note } => ($"Armed · {modeTitle}", note, Tone.Caution),
            { IsArmed: true } => ($"Armed · {modeTitle}", $"Movement keys drive the {Noun}. Space or Esc stops.", Tone.Caution),
            { StopConfirmed: false } => ("Disarmed", "The last stop was not confirmed.", Tone.Critical),
            { Gains: GainsState.Waiting or GainsState.Working } => ("Disarmed", "Only the calm settings are sent until you arm.", Tone.Neutral),
            _ => ("Disarmed", "Nothing will be sent until you arm.", Tone.Neutral),
        };

        if (status.Alert is { } alert)
        {
            HasAlert = true;
            AlertTitle = alert.Title;
            AlertMessage = alert.Message;
            AlertLevel = alert.Level;
            AlertTone = alert.Level switch
            {
                AlertLevel.Critical => Tone.Critical,
                AlertLevel.Warning => Tone.Caution,
                _ => Tone.Neutral,
            };
        }
        else
        {
            HasAlert = false;
        }

        var current = status.Current;
        DriveDirection = Math.Sign(current.Speed);
        TurnDirection = Math.Sign(current.Steering);
        GoingForward = DriveDirection > 0;
        GoingBack = DriveDirection < 0;
        TurningLeft = TurnDirection > 0;
        TurningRight = TurnDirection < 0;
        GoingStraight = TurnDirection == 0;
        CommandText = NowText(status);
        SupervisedOn = status.SupervisedOn;
        AutoStart = status.AutoStart;
        IsRunning = status.IsRunning;
        CanStart = HasStart && status is { IsArmed: true, IsRunning: false, StartGate: null };
        RunText = status switch
        {
            { IsRunning: true, RunRemaining: { } left } => string.Create(culture, $"Running. It stops by itself in {left.TotalSeconds:0.0} s."),
            { IsArmed: true, AutoStart: true, StartGate: { } gate } => $"It starts by itself. {gate}",
            { IsArmed: true, StartGate: { } gate } => gate,
            { IsArmed: true } => "Ready. Press Start, then let go at once.",
            { IsArmed: false, IsConnected: true, LooksActive: true } =>
                "It is running, but the app is not armed, so the arrow keys do nothing. Space, Esc and STOP stop it.",
            { SupervisedOn: false } => "Switch supervised verification on first.",
            _ => "Measure the balance point, then arm.",
        };
        SpeedText = DriveCommand.FormatValue(status.Policy.EffectiveSpeed(status.Profile.Caps));
        PadText = HasStart ? "Hold to move" : $"Speed {SpeedText}";
        if (!CanCommand && IsConnected)
        {
            FrameText = "—";
            FrameDetail = "Nothing is sent to a monitor-only robot";
        }
        else if (status.LastTx is { } tx)
        {
            FrameText = tx.Text;
            var ack = tx.Acknowledged switch
            {
                true => "acknowledged",
                false => "not acknowledged",
                null => "sending",
            };
            FrameDetail = string.Create(culture, $"{tx.Reason}, {ack}, {tx.Time.ToLocalTime():HH:mm:ss.fff}");
        }

        TxCountText = status.TxCount.ToString("N0", culture);
        DriveHint = status switch
        {
            { IsConnected: false } => "Connect to a robot to drive.",
            _ when !CanCommand => "This robot is monitor only. Telemetry is shown; nothing can be sent.",
            { Stranded: { } name } => $"Switch {name} off, then dismiss the alert below.",
            { IsRunning: true } => "Hold a direction to move. Let go and it balances on the spot. Space or Esc stops it, and it falls.",
            _ when HasStart => RunText,
            { IsArmed: false } => "Arm to drive. Nothing is sent until then.",
            { PauseNote: { } note } => note,
            { FocusLost: true } => "Click here to drive again. Input stopped when the window lost focus.",
            { InputLocked: true } => "Release all keys to start.",
            _ => "Hold an arrow key or W A S D to drive. Space or Esc stops.",
        };
        _ = snapshot;
    }

    private void RefreshHistory()
    {
        var history = _telemetry.History(SparkWindow);
        if (history.Count == 0)
        {
            if (RollHistory.Length > 0)
            {
                RollHistory = [];
                GyroHistory = [];
                WheelHistory = [];
                WheelBHistory = [];
                WheelRangeText = string.Empty;
                GyroRangeText = string.Empty;
            }

            return;
        }

        var step = Math.Max(1, history.Count / SparkPoints);
        var n = history.Count / step;
        var roll = new double[n];
        var gyro = new double[n];
        var wheel = new double[n];
        var wheelB = new double[HasStart ? n : 0];
        for (var i = 0; i < n; i++)
        {
            var s = history[i * step];
            roll[i] = s.Roll;
            gyro[i] = s.Gyro;
            wheel[i] = s.Wheel;
            if (HasStart)
            {
                wheelB[i] = s.WheelB ?? 0;
            }
        }

        RollHistory = roll;
        GyroHistory = gyro;
        WheelHistory = wheel;
        WheelBHistory = wheelB;
        WheelRangeText = Range(wheel);
        GyroRangeText = Range(gyro);
    }

    /// <summary>The scale of a sparkline in words: "−12 to 14".</summary>
    private static string Range(double[] values) => values.Length == 0
        ? string.Empty
        : string.Create(CultureInfo.CurrentCulture, $"{values.Min():0} to {values.Max():0}");

    /// <summary>What the robot does now, as far as the app can know. "Stopped" needs an acknowledged stop.</summary>
    public static string NowText(SafetyStatus status) => status switch
    {
        { Current.IsStop: false } => Describe(status.Current, status.Profile.TurnVerb),
        { IsConnected: false } => "Not connected",
        { LooksActive: true } => "Balancing",
        { StopConfirmed: false, IsArmed: false } => "Stop not confirmed",
        { StopAcknowledged: true } => "Stopped",
        _ => "No command sent",
    };

    public static string Describe(DriveCommand command, string turnVerb = "Steer")
    {
        if (command.IsStop)
        {
            return "Stopped";
        }

        if (command.Kind != CommandKind.Drive)
        {
            return command.IsStart ? "Starting" : "Balancing";
        }

        var drive = command.Speed switch
        {
            > 0 => "Forward",
            < 0 => "Back",
            _ => null,
        };
        var turn = command.Steering switch
        {
            > 0 => "left",
            < 0 => "right",
            _ => null,
        };
        return (drive, turn) switch
        {
            (null, { } t) => $"{turnVerb} {t}",
            ({ } d, null) => d,
            ({ } d, { } t) => $"{d}, {t}",
            _ => "Stopped",
        };
    }
}
