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
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.Services;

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
    private readonly BalancePointCheck _point;
    private readonly StopPicture _stop = new();
    private readonly DispatcherTimer _timer;
    private int _tick;
    private TuningSnapshot? _shownTuning;
    private HashSet<HealthIssue> _alarmed = [];
    private int _guideShown = -1;
    private readonly WheelMonitor _wheels;
    private readonly AxesMonitor _axes = new(TimeProvider.System);
    private bool _wasRunning;
    private IReadOnlyList<string>? _guideLabels;

    public LiveStatus(
        ConnectionManager connection,
        SafetyController safety,
        TelemetryMonitor telemetry,
        BalanceHealthMonitor health,
        AppTransportProvider transports,
        StartupCoach coach,
        CueSound sound,
        DemoOwner owner,
        BalancePointCheck point,
        WheelMotion wheelMotion)
    {
        WheelMotion = wheelMotion;
        _connection = connection;
        _safety = safety;
        _telemetry = telemetry;
        _health = health;
        _transports = transports;
        _coach = coach;
        _sound = sound;
        _owner = owner;
        _point = point;
        _wheels = new WheelMonitor(TimeProvider.System);

        // The tone starts on the thread that saw the packet: no wait for the next screen refresh.
        coach.ReleaseCue += (_, _) => sound.PlayRelease(clear: safety.Status.WideStart);
        _timer = new DispatcherTimer(DispatcherPriority.Normal) { Interval = TimeSpan.FromMilliseconds(50) };
        _timer.Tick += (_, _) => Refresh();
        Refresh();
        _timer.Start();
    }

    /// <summary>What the wheel drawing reads at every picture: the wheels as the data has them, finer than the status line when the fast data runs.</summary>
    public WheelMotion WheelMotion { get; }

    /// <summary>Enter armed again, or was refused (F6): said by sound, because he is at the robot.</summary>
    public void ArmedAgain(ArmResult result)
    {
        if (result.Success)
        {
            _sound.PlayArmed();
        }
        else
        {
            _sound.PlayWarning();
        }

        Refresh();
    }

    /// <summary>Re-reads everything now (after an action, so the UI does not wait for the next tick).</summary>
    public void Refresh()
    {
        _tick++;
        var snapshot = _telemetry.Snapshot();
        var status = _safety.Status;
        RefreshProfile(snapshot.Profile);
        RefreshConnection();
        RefreshConnectSteps(status, snapshot);
        RefreshTelemetry(snapshot);
        RefreshLevel(snapshot);
        RefreshGuide();
        RefreshHealth();
        RefreshSafety(status, snapshot);
        RefreshWheels(status, snapshot);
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
        var gap = _safety.Status;
        (ConnectionTitle, ConnectionTone) = Phase switch
        {
            _ when gap.StopKept => ("No link: the stop is kept", Tone.Critical),
            _ when gap.HoldsWithoutLink => ("Link lost: it holds its place", Tone.Caution),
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

    private void RefreshConnectSteps(SafetyStatus status, TelemetrySnapshot snapshot)
    {
        // A robot that balances says which program it runs, and the app asks it only where it may send. Not while it runs: then nothing is read.
        bool? program = HasStart && CanCommand && !status.IsRunning ? status.Firmware is not null : null;
        var steps = ConnectSteps.From(Phase, Discovered.Count > 0, snapshot.Roll is not null, program);
        if (!steps.SameAs(ConnectSteps))
        {
            ConnectSteps = steps;
        }

        HasConnectSteps = steps.Steps.Count > 0;
    }

    private void RefreshTelemetry(TelemetrySnapshot s)
    {
        var culture = CultureInfo.CurrentCulture;
        IsLive = s.IsLive;
        TelemetryTone = s.IsLive ? Tone.Safe : IsConnected ? Tone.Critical : Tone.Neutral;
        var fast = s.IsLive && s.FastData is { PerSecond: > 0 } ? s.FastData : null;
        RateText = !s.IsLive ? IsConnected ? "Stale" : "No data"
            : fast is null ? string.Create(culture, $"{s.RateHz:0} Hz") : string.Create(culture, $"{s.RateHz:0} + {fast.RateHz:0} Hz");
        HasFastData = fast is not null;
        HeadingText = fast is not null && s.Heading is { } heading ? string.Create(culture, $"Heading {heading:+0.0;-0.0;0.0}°") : "—";
        Home = s.Home;
        FastDataText = fast is null ? string.Empty : string.Create(culture,
            $"Fast data: {fast.RateHz:0} of {fast.PerSecond} a second arrive, {(fast.Lost + fast.Damaged == 0 ? "none lost" : $"{fast.Lost} lost and {fast.Damaged} damaged so far")}");
        Roll = s.IsLive ? s.Roll : null;
        RollText = s.Roll is { } roll && s.IsLive ? string.Create(culture, $"{roll:0.0}°") : "—";
        Posture = s.IsLive ? s.Posture : Posture.Unknown;
        PostureText = HasStart && Posture == Posture.Side
            ? "Lying down" // it lies on its back as well as on its side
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
        var battery = s.BatteryState?.Calm ?? s.Battery; // F31: a dip under load is not the battery
        BatteryText = battery is { } volts ? string.Create(culture, $"{volts:0.00}") : s.BatteryRaw ?? "—";
        BatteryLoadText = s.BatteryState is { Calm: not null, UnderLoad: { } load } ? string.Create(culture, $"{load:0.00} V under load") : null;
        var percent = battery is { } full ? s.Profile.BatteryPercent(full) : (int?)null;
        BatteryPercent = percent ?? 0;
        BatteryPercentText = percent is { } pct ? string.Create(culture, $"About {pct} %") : "Unknown";
        BatteryLow = battery is > 0 and { } v && v < min;
        (BatteryTone, BatteryNote) = battery switch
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

    /// <summary>Never more than was read: a firmware without a reason of its own is not "fine", it only took the app's stop.</summary>
    internal static string FirmwareSays(RunOutcome last, SafetyStatus status) => last.Firmware switch
    {
        { Length: > 0 } reason => $"Its firmware says: {reason}.",
        { } => "Its firmware reports no reason of its own.",
        null when status.Firmware is { IsReworked: false } => "This firmware reports no reasons.",
        null when !status.IsConnected => "Its firmware's own reason is read after the next connection.",
        null => "Its firmware's own reason is read once it lies still.",
    };

    private void RefreshLevel(TelemetrySnapshot snapshot)
    {
        // Lying down the bars would only be full.
        var level = snapshot.Lean <= snapshot.Profile.Balance?.CutoffLean ? LevelReading.From(snapshot, _point.Evaluate()) : null;
        Level = level;
        HasLevel = level is not null;
        IsLevel = level is { IsLevel: true };
        if (level is null)
        {
            return;
        }

        var culture = CultureInfo.CurrentCulture;
        LevelText = level.Measured ? "Against the balance point you measured" : "Against the robot's zeros: the balance point is not measured yet";
        LevelRollText = string.Create(culture, $"{level.Roll:+0.0;-0.0;0.0}°");
        LevelPitchText = string.Create(culture, $"{level.Pitch:+0.0;-0.0;0.0}°");
    }

    private void RefreshHealth()
    {
        var report = IsConnected ? _health.Evaluate() : BalanceHealthReport.Unknown;
        HealthText = report.Headline;
        HealthMonitored = IsConnected && Profile.MonitorsHealth;
        GyroRestText = report.GyroAtRest is { } rest ? string.Create(CultureInfo.CurrentCulture, $"At rest: {rest}") : null;
        var acknowledged = report.Findings.Where(f => f.Acknowledged).Select(f => f.Title).ToList();
        HealthAcknowledged = acknowledged.Count == 0 ? null : "Already seen: " + string.Join(", ", acknowledged);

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
        var urgent = report.Findings.Where(f => f is { Level: HealthLevel.Critical, Acknowledged: false, Silent: false }).Select(f => f.Issue).ToHashSet();
        if (!urgent.IsSubsetOf(_alarmed))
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
        GuideHolding = status.Step is StartupStep.HoldNear or StartupStep.ReadyToStart;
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
        Countdown = status.Countdown;
        _sound.PlayApproach(status.StartTone); // F6: the tone that leads his hands to the start window
        CountdownOn = HasStart && status.CountdownOn;
        BenchDayOn = HasStart && status.BenchDayOn;
        CanStart = HasStart && (status.Countdown
            ? status is { IsArmed: true, IsRunning: false, CountdownAsked: false }
            : status is { IsArmed: true, IsRunning: false, StartGate: null });
        ControllerStartText = status.Countdown ? "A does nothing now: a countdown begins with Enter or a click." : "A starts, like Enter.";
        StartLabel = status.Countdown ? "Start countdown" : "Start";
        StartHint = status.Countdown ? "Enter does the same. Nothing else begins the countdown." : "Enter does the same, and A on a controller";
        CountdownAsked = status.CountdownAsked;
        HasLastRun = status is { IsArmed: false, LastRun: not null };
        if (status.LastRun is { } last)
        {
            LastRunTitle = last.Title;
            LastRunWhy = last.Why;
            LastRunFirmware = FirmwareSays(last, status);
            LastRunTone = last.By switch
            {
                StoppedBy.Link => Tone.Critical,
                StoppedBy.Firmware or StoppedBy.Refused => Tone.Caution,
                StoppedBy.App => Tone.Caution,
                _ => Tone.Neutral,
            };
        }

        RunText = status switch
        {
            { IsRunning: true, RunRemaining: { } left } => string.Create(culture, $"Running. It stops by itself in {left.TotalSeconds:0.0} s."),
            { IsArmed: true, CountingDown: true } => "Counting down. Hold it still.",
            { IsArmed: true, CountdownAsked: true, StartGate: null } when !IsLevel => "The countdown is on. It counts once the robot is held level.",
            { IsArmed: true, CountdownAsked: true } => $"The countdown is on. {status.StartGate}",
            { IsArmed: true, Countdown: true, PauseNote: { } note } => note,
            { IsArmed: true, Countdown: true } => "Press Enter or Start countdown. The app talks you in, counts three, two, one, and starts it at go.",
            { IsArmed: true, AutoStart: true, StartGate: { } gate } => $"It starts by itself. {gate}",
            { IsArmed: true, StartGate: { } gate } => gate,
            { IsArmed: true } => "Ready. Press Start, then let go at once.",
            { IsArmed: false, IsConnected: true, LooksActive: true } =>
                "It is running, but the app is not armed, so the arrow keys do nothing. Space, Esc and STOP stop it.",
            { IsConnected: true, Firmware.OnTrial: true } => "The firmware is on trial: it takes no start until it has confirmed itself.",
            { SupervisedOn: false } => "Switch supervised verification on first.",
            _ => "Measure the balance point, then arm.",
        };
        RefreshRunTime(status);
        RefreshFirmware(status, snapshot);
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
                true => "confirmed",
                false => "not confirmed",
                null => "sending",
            };
            FrameDetail = string.Create(culture, $"{tx.Reason}, {ack}, {tx.Time.ToLocalTime():HH:mm:ss.fff}");
        }

        var age = status.LastAccepted is { } accepted ? DateTimeOffset.Now - accepted : (TimeSpan?)null;
        AcceptedText = !CanCommand ? string.Empty
            : age is { } old ? $"Last confirmed {InputFeedback.Ago(old)}"
            : "No command confirmed yet";
        AcceptedTone = status.IsArmed && status.IsRunning && age > TimeSpan.FromSeconds(1) ? Tone.Caution : Tone.Neutral;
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

    private void RefreshRunTime(SafetyStatus status)
    {
        var culture = CultureInfo.CurrentCulture;
        var limit = status.RunLimit;
        RunTime = RunTime.Of(status.IsRunning, status.RunRemaining, HasStart ? limit : TimeSpan.Zero);
        if (status is { IsRunning: true, RunRemaining: { } left } && limit > TimeSpan.Zero)
        {
            RunLeftText = string.Create(culture, $"{left.TotalSeconds:0.0} s of {limit.TotalSeconds:0} s left");
        }
        else
        {
            RunLeftText = HasStart ? string.Create(culture, $"A run lasts {limit.TotalSeconds:0} s") : string.Empty;
        }
    }

    /// <summary>What the robot's firmware said about itself (<see cref="FirmwareView"/>), and whether its zero commands would go out now.</summary>
    private void RefreshFirmware(SafetyStatus status, TelemetrySnapshot snapshot)
    {
        var view = FirmwareView.From(status, snapshot);
        ZerosText = view.Zeros;
        FirmwareName = view.Name;
        FirmwareTone = view.Tone;
        FirmwareDetail = view.Detail;
        ZerosInUseText = view.ZerosInUse;
        TrialText = view.TrialText;
        IsOnTrial = view.OnTrial;
        IsConfirmed = view.TrialTitle.Length > 0 && !view.OnTrial;
        TrialTitle = view.TrialTitle; // last: a screen reader is told when this changes
        DeadManText = view.DeadMan;
        DeadManTone = view.DeadManTone;
        LastStopText = view.LastStop;
        LastStopTone = view.LastStopTone;
        FirmwareFlagsText = view.Flags;
        HasZeroCommands = view.HasZeroCommands;
        CalibrationNote = status.CalibrationNote;
        OpenFirmwareOn = status.OpenFirmwareSupport;

        // For every robot that said which program it runs; it stays after a disconnect, so the page does not go away under one's hands.
        HasFirmwarePage = OpenFirmwareOn || (status.IsConnected ? status.Firmware is not null : HasFirmwarePage);
        HasTurns = status is { OpenFirmwareSupport: true, Firmware.OpenCommands: true };
        IsTurningBy = status.Turning;
        TurnNote = status.TurnNote;
        PatternOn = status.PatternOn;
        PatternName = status.PatternName;
        PatternText = status.PatternText;
        FlightOn = status.FlightOn;
        FlightText = status.FlightText;
        HasHome = status is { OpenFirmwareSupport: true, Firmware.ComesHome: true };
        HomeText = status.HomeText;
        ToldText = status.ToldText;
        ComingHome = status.ComingHome;
        CanComeHome = status.CanComeHome;
        BlackBoxNote = status.BlackBoxNote;
        HasGyroScale = status.GyroScaleText is not null;
        GyroCalibrating = status.GyroCalibrating;
        GyroCalibrationText = status.GyroText;
        GyroScaleText = status.GyroScaleText;
        if (HasGyroScale)
        {
            var whyNoGyro = _safety.WhyNoGyroCalibration();
            CanCalibrateGyro = GyroCalibrating || whyNoGyro is null;
            GyroHint = GyroCalibrating ? "Ends it without a result. Space does the same." : whyNoGyro ?? "Motors off. You hold it upright with one side flat against a wall and turn it three full turns to the left, then three to the right, as the app says. It finds how much the gyro misses and tells the robot.";
        }

        if (!HasZeroCommands)
        {
            CanCalibrate = CanFactoryZero = false;
            return;
        }

        var (whyNot, whyNotFactory) = (_safety.WhyNoCalibration(), _safety.WhyNoFactoryZero());
        CanCalibrate = whyNot is null;
        CalibrateHint = whyNot ?? (status.Firmware is { IsOpen: true }
            ? "It waits until it stands calm, then takes the lean of 5 seconds as the balance zero. Touch nothing meanwhile. Until switch-off."
            : "Takes the lean of the next 5 seconds as the balance zero. Touch nothing meanwhile. Until switch-off.");
        CanFactoryZero = whyNotFactory is null;
        FactoryZeroHint = whyNotFactory ?? "Brings the factory zeros back. Until switch-off.";
    }

    /// <summary>The peaks of the wheel display start again.</summary>
    [RelayCommand]
    public void ResetPeaks()
    {
        _wheels.ResetPeaks();
        Refresh();
    }

    private void RefreshWheels(SafetyStatus status, TelemetrySnapshot snapshot)
    {
        if (status.IsRunning && !_wasRunning)
        {
            _wheels.ResetPeaks(); // each run shows its own peaks
        }

        _wasRunning = status.IsRunning;
        var frame = _wheels.Update(snapshot, turning: status.IsRunning && (status.Turning || status.Current.Steering != 0),
            status.BenchDayOn ? BenchDay.WheelLimit(status.RunElapsed) : null);
        var axes = _axes.Update(snapshot);
        Axes = axes;
        HasAxes = axes is not null;
        _stop.Update(status.IsRunning, axes, linkLost: status.LastRun is { By: StoppedBy.Link });
        StoppedAxes = _stop.At;
        StoppedText = _stop.Text;
        HasStoppedAxes = _stop.At is not null && status is { IsArmed: false, LastRun: not null };
        StopLean = status.BenchDayOn ? BenchDay.Lean : status.LeanStop ?? snapshot.Profile.Balance?.StopLean ?? StopLean;
        WheelMotion.ZeroPitch = snapshot.ZerosInUse?.Pitch ?? 0;
        Wheels = frame;
        HasWheels = frame is not null;
        if (frame is null)
        {
            return;
        }

        WheelRows[0].Show(frame.A, frame.Live);
        WheelRows[1].Show(frame.B, frame.Live);
        WheelRows[2].Show(frame.Drive, frame.Live);
        (WheelsState, WheelsTone) = !frame.Live ? ("No readings", Tone.Neutral) : frame.Worst switch
        {
            WheelBand.Limit => ("At the stop limit", Tone.Critical),
            WheelBand.Warning => ("Close to the limit", Tone.Caution),
            _ => ("Calm", Tone.Safe),
        };
        WheelsLegend = frame.Legend;
        WheelsAnnouncement = _wheels.Announcement;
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
                foreach (var row in WheelRows)
                {
                    row.History = [];
                }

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
        WheelRows[0].History = wheel;
        WheelRows[1].History = wheelB;
        WheelRows[2].History = gyro;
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
            return command.IsStart ? "Starting" : command.Kind == CommandKind.Calibrate ? "Calibrating the zero" : "Balancing";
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
