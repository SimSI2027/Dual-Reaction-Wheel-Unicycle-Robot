using System.Diagnostics;
using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using BalanceControl.App.ViewModels;
using BalanceControl.App.Views;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Simulator;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// <c>--screenshots &lt;folder&gt;</c>: drives the app through every page and key state against the
/// simulator and saves each one in light, dark and high contrast at 100 %, 150 % and 200 %.
/// Demo mode only; never uses Bluetooth. The 100 % run also writes the UI Automation tree.
/// <para>
/// A larger scale is taken in a smaller window, as on a real display of the same size: 1280 x 840
/// at 100 %, 1100 x 740 at 150 % and the minimum 960 x 640 at 200 %, so the larger scales also show
/// the tightest layout. High contrast uses the app's high contrast resources with the system
/// colours of the machine that runs it (see <see cref="ThemeController.ForceHighContrast"/>).
/// </para>
/// </summary>
public sealed partial class ScreenshotRunner(
    Navigator navigator,
    ThemeController theme,
    SettingsViewModel settingsPage,
    DashboardViewModel dashboard,
    DriveViewModel drive,
    SimulatorViewModel simulator,
    ConductorViewModel conductor,
    RecordingsViewModel recordings,
    RunReplayViewModel runReplay,
    SafetyController safety,
    DialogService dialogs,
    AppTransportProvider transports,
    InputService input,
    LiveStatus live,
    TextSize textSize,
    StartupOptions options,
    ILogger<ScreenshotRunner> logger)
{
    public static readonly string[] Themes = ["light", "dark", "contrast"];
    public static readonly int[] Scales = [100, 150, 200];

    private static readonly (Type Page, string Name)[] Pages =
    [
        (typeof(DashboardPage), "dashboard"),
        (typeof(DrivePage), "drive"),
        (typeof(RobotPage), "robot"),
        (typeof(TelemetryPage), "telemetry"),
        (typeof(EventLogPage), "event-log"),
        (typeof(SettingsPage), "settings"),
        (typeof(SimulatorPage), "simulator"),
    ];

    private readonly AccessibilityAudit _audit = new();
    private string _folder = string.Empty;
    private string _variant = "light-100";
    private double _scale = 1.0;
    private bool _auditing;

    /// <summary>Starts this app once per theme and scale and waits for each run.</summary>
    public static void RunEveryVariant(string folder)
    {
        var exe = Environment.ProcessPath ?? throw new InvalidOperationException("No process path.");
        foreach (var themeName in Themes)
        {
            foreach (var scale in Scales)
            {
                using var child = Process.Start(new ProcessStartInfo(exe)
                {
                    ArgumentList = { "--screenshots", folder, "--shot", $"{themeName}-{scale}" },
                    UseShellExecute = false,
                });
                child?.WaitForExit(TimeSpan.FromMinutes(6));
            }
        }
    }

    public async Task RunAsync(string folder)
    {
        _folder = Path.GetFullPath(folder);
        Directory.CreateDirectory(_folder);
        _variant = options.Shot ?? "light-100";
        var parts = _variant.Split('-');
        var scalePercent = parts.Length > 1 && int.TryParse(parts[1], out var parsed) ? parsed : 100;
        _scale = scalePercent / 100.0;
        _auditing = _variant == "light-100";

        // By hand: --shot light-100-150 also uses the Windows text size 150 %. Otherwise 100 %, whatever the PC uses.
        textSize.Use(parts.Length > 2 && int.TryParse(parts[2], out var text) ? text / 100.0 : 1.0);
        var window = (MainWindow)Application.Current.MainWindow;
        (window.Width, window.Height) = scalePercent switch
        {
            >= 200 => (window.MinWidth, window.MinHeight),
            >= 150 => (1100.0, 740.0),
            _ => (1280.0, 840.0),
        };
        var bike = transports.Simulator.Bike;
        var second = transports.Simulator.SecondRobot!;
        var unicycle = transports.Simulator.Unicycle!;
        try
        {
            if (!transports.DemoMode)
            {
                throw new InvalidOperationException("Screenshots run in demo mode only.");
            }

            // --shot watch-dark, watchslow-light, measure-light: the wheel drawing watched through a whole test pattern (ScreenshotRunner.Watch.cs).
            // --shot flight-light, flightrough-light: the whole flight day on the screen (ScreenshotRunner.Flight.cs).
            var flying = parts[0] is "flight" or "flightrough";
            var watching = flying || parts[0] is "watch" or "watchslow" or "measure" or "compare";
            if (parts[0] == "theme")
            {
                await ThemeSwitch(parts.ElementAtOrDefault(1) ?? "settings"); // ScreenshotRunner.Theme.cs
                return;
            }

            switch (watching ? parts.ElementAtOrDefault(1) ?? "light" : parts[0])
            {
                case "dark":
                    settingsPage.Theme = ThemeChoice.Dark;
                    break;
                case "contrast":
                    theme.ForceHighContrast = true;
                    theme.Apply(ThemeChoice.Light);
                    break;
                default:
                    settingsPage.Theme = ThemeChoice.Light;
                    break;
            }

            await Settle(900);
            if (flying)
            {
                await FlyTheDay(unicycle, parts[0] == "flightrough");
                return;
            }

            if (watching)
            {
                await Watch(parts[0], unicycle);
                return;
            }

            // ---- finding and choosing a robot ----
            await Shoot(typeof(DashboardPage), "state-first-run");
            bike.SetInRange(false);
            second.SetInRange(false);
            unicycle.SetInRange(false);
            await dashboard.FindBikeCommand.ExecuteAsync(null);
            await Settle(300);
            await Shoot(typeof(DashboardPage), "state-nothing-found");
            bike.SetInRange(true);
            second.SetInRange(true);
            unicycle.SetInRange(true);
            var scan = dashboard.FindBikeCommand.ExecuteAsync(null);
            await Settle(700);
            await Shoot(typeof(DashboardPage), "state-scanning");
            await scan;
            await Settle(300);
            await Shoot(typeof(DashboardPage), "state-robot-picker");

            // ---- the bike, connected, lying on its side: every page ----
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == bike.Name));
            await Settle(2500);
            foreach (var (page, name) in Pages)
            {
                await Shoot(page, name);
            }

            // ---- arming and driving ----
            navigator.Navigate(typeof(DrivePage));
            await Settle(400);
            var arming = drive.ArmCommand.ExecuteAsync(null);
            await Settle(800);
            await Capture("state-arm-dialog");
            dialogs.Current?.Hide();
            await arming;

            // Through the same input path as the keyboard.
            safety.Arm(DriveMode.Bench, confirmed: true);
            input.PointerIntent = DriveIntent.None;
            await Settle(300);
            input.PointerIntent = new DriveIntent(1, 1);
            await Settle(900);
            await Shoot(typeof(DrivePage), "state-armed-driving", navigate: false);
            input.PointerIntent = DriveIntent.None;
            await Settle(300);

            // A safety trip: the battery drops while armed.
            bike.SetBattery(3.55);
            await Settle(2500);
            await Shoot(typeof(DrivePage), "state-battery-trip", navigate: false);
            safety.DismissAlert();
            bike.SetBattery(3.92);
            await Settle(1500);

            // Connection lost and reconnecting.
            bike.DropConnection(TimeSpan.FromSeconds(5));
            await Settle(1200);
            await Shoot(typeof(DashboardPage), "state-reconnecting");
            await WaitFor(() => live.IsLive, 12);
            safety.DismissAlert();

            // ---- the guided start with the release cue (the simulated owner does the hands-on steps) ----
            simulator.OwnerMode = DemoOwnerMode.FollowsGuide;
            navigator.Navigate(typeof(DashboardPage));
            await Settle(400);
            dashboard.Balance.StartGuideCommand.Execute(null);
            await WaitFor(() => live.GuideNumber == 1, 3);
            await Capture("state-guide-1-switch-off");
            await WaitFor(() => live.GuideNumber == 2, 6);
            await Settle(250);
            await Capture("state-guide-2-hold-and-switch-on");
            await WaitFor(() => live.GuideNumber == 3, 8);
            await Settle(300);
            await Capture("state-guide-3-keep-still");
            await WaitFor(() => live.GuideIsCue, 8);
            await Capture("state-guide-4-release-now", settle: false);
            await WaitFor(() => live.GuideIsOutcome, 8);
            await Settle(300);
            await Capture("state-guide-5-balancing");
            await Shoot(typeof(TelemetryPage), "state-telemetry-after-start");
            dashboard.Balance.CloseGuideCommand.Execute(null);

            // ---- the same start, let go too late: runaway, the fix, and the wound-up controller ----
            simulator.OwnerMode = DemoOwnerMode.LetsGoLate;
            bike.LayOnSide();
            await Settle(1500);
            navigator.Navigate(typeof(DashboardPage));
            dashboard.Balance.StartGuideCommand.Execute(null);
            await WaitFor(() => live.GuideIsCue, 16);
            await WaitFor(() => live.HealthCards.Any(c => c.Issue == Core.Telemetry.HealthIssue.WheelRunaway), 8);
            await Settle(200);
            await Capture("state-runaway-after-late-release");
            await Shoot(typeof(DrivePage), "state-runaway-drive-page");
            await WaitFor(() => live.HealthCards.Any(c => c.Issue == Core.Telemetry.HealthIssue.WoundUp), 10);
            await Shoot(typeof(DashboardPage), "state-wound-up-after-fall");
            dashboard.Balance.CloseGuideCommand.Execute(null);
            simulator.OwnerMode = DemoOwnerMode.Off;

            // A restart clears it (the bike stays on its side).
            bike.PowerOff();
            await Settle(700);
            bike.PowerOn();
            await WaitFor(() => live.IsLive, 12);
            await Settle(800);

            // ---- several health warnings at once, then one acknowledged ----
            bike.SetBattery(3.55);
            bike.SetGyroOffset(80);
            await WaitFor(() => live.HealthCards.Count >= 2, 10);
            await Settle(300);
            await Shoot(typeof(DashboardPage), "state-health-warnings");
            dashboard.Balance.AcknowledgeCommand.Execute(live.HealthCards.FirstOrDefault(c => c.CanAcknowledge));
            await Settle(400);
            await Capture("state-health-acknowledged");
            bike.SetBattery(3.92);
            bike.SetGyroOffset(0);
            await Settle(1200);

            // ---- a second robot type: monitor only, pages driven by its profile ----
            await dashboard.DisconnectCommand.ExecuteAsync(null);
            await Settle(500);
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.MonitorOnly));
            await Settle(2500);
            await Shoot(typeof(DashboardPage), "state-monitor-only-dashboard");
            await Shoot(typeof(DrivePage), "state-monitor-only-drive");
            await Shoot(typeof(TelemetryPage), "state-monitor-only-telemetry");

            // ---- a robot that is started by command: supervised verification, balance point, a run ----
            await dashboard.DisconnectCommand.ExecuteAsync(null);
            await Settle(500);
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == unicycle.Name));
            await Shoot(typeof(DashboardPage), "state-connecting"); // its program is still to be read
            await Settle(2500);
            await Shoot(typeof(DashboardPage), "state-unicycle-dashboard");
            await Shoot(typeof(DrivePage), "state-unicycle-drive");
            await Shoot(typeof(SimulatorPage), "state-unicycle-simulator");
            await WaitFor(() => live.HasFirmwarePage, 15);
            await Shoot(typeof(FirmwarePage), "state-firmware");
            navigator.Navigate(typeof(DrivePage));
            await Settle(400);
            var turningOn = drive.Run.ToggleSupervisedCommand.ExecuteAsync(null);
            await Settle(800);
            await Capture("state-unicycle-supervised-dialog");
            dialogs.Current?.Hide();
            await turningOn;
            for (var i = 0; i < Core.Telemetry.BalancePointCheck.Needed; i++)
            {
                unicycle.HoldAtBalancePoint();
                await Settle(11000);
                drive.Run.RecordPointCommand.Execute(null);
            }

            // The guided start: the simulated owner lays it down, holds it and lets go.
            unicycle.LayDown();
            simulator.OwnerMode = DemoOwnerMode.FollowsGuide;
            dashboard.Balance.StartGuideCommand.Execute(null);
            await WaitFor(() => live.GuideNumber == 2, 8);
            await Capture("state-unicycle-guide-2-wait");
            await WaitFor(() => live.GuideNumber == 3, 20);
            safety.SetSupervised(true, confirmed: true);
            safety.SetRunLimit(TimeSpan.FromSeconds(30));
            var armingRun = drive.ArmCommand.ExecuteAsync(null);
            await Settle(800);
            await Capture("state-unicycle-arm-dialog");
            dialogs.Current?.Hide();
            await armingRun;
            safety.Arm(DriveMode.Supervised, confirmed: true);
            await WaitFor(() => live.CanStart && live.GuideNumber == 4, 8);
            await Capture("state-unicycle-ready");
            input.RequestStart("screenshots");
            await WaitFor(() => live.GuideIsCue, 2);
            await Capture("state-unicycle-let-go", settle: false);
            await Settle(2500);
            dashboard.Balance.CloseGuideCommand.Execute(null);
            input.PointerIntent = new DriveIntent(1, 0);
            await Settle(700);
            await Capture("state-unicycle-running");
            input.PointerIntent = DriveIntent.None;
            await ScrollTo<Controls.RobotScene>(); // a run as it is watched: the picture and the run's time
            await Settle(1200);
            await Capture("state-unicycle-run-watched");
            input.PointerIntent = new DriveIntent(1, 0);
            await Settle(500);

            // The wheel display: driving ahead, then in a turn, where the reaction wheels speed up and the limit is higher.
            await ScrollTo<Controls.WheelsPanel>();
            await Capture("state-unicycle-wheels");
            input.PointerIntent = DriveIntent.None;
            await Settle(400);
            input.PointerIntent = new DriveIntent(0, 1);
            await Settle(450);
            await Capture("state-unicycle-wheels-turning", settle: false);
            input.PointerIntent = DriveIntent.None;
            await Settle(1500);
            await Shoot(typeof(TelemetryPage), "state-unicycle-telemetry");

            // ---- the same robot with the open firmware 2.0.2 (Settings, Experimental) ----
            // First on trial: the banner on both pages, a start refused, and the line once it has confirmed itself.
            await safety.DisconnectAsync("screenshots");
            settingsPage.OpenFirmware = true;
            unicycle.TrialTime = TimeSpan.FromHours(1);
            unicycle.SetFirmware(202, trial: true);
            unicycle.LayDown();
            await Settle(2000);
            await dashboard.FindBikeCommand.ExecuteAsync(null);
            await WaitFor(() => dashboard.Devices.Any(d => d.Name == unicycle.Name), 5);
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == unicycle.Name));
            await WaitFor(() => live.IsOnTrial && safety.Status.Gains == GainsState.Done, 25);
            await Shoot(typeof(DashboardPage), "state-firmware-on-trial");
            await Shoot(typeof(FirmwarePage), "state-firmware-on-trial-page");
            safety.SetSupervised(true, confirmed: true);
            navigator.Navigate(typeof(DrivePage));
            await WaitFor(() => safety.CheckReadiness(DriveMode.Supervised).CanArm, 25);
            safety.Arm(DriveMode.Supervised, confirmed: true);
            await Settle(500);
            input.RequestStart("screenshots");
            await Settle(300);
            await Capture("state-firmware-on-trial-no-start");
            safety.Disarm();
            unicycle.TrialTime = TimeSpan.Zero;
            await WaitFor(() => !unicycle.OnTrial, 5);
            await safety.DisconnectAsync("screenshots"); // connecting again reads it at once; the app asks by itself only every 45 s
            await Settle(2000);
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == unicycle.Name));
            await WaitFor(() => live.IsConfirmed, 25);
            await Shoot(typeof(DashboardPage), "state-firmware-confirmed");

            await safety.DisconnectAsync("screenshots");
            unicycle.SetFirmware(202);
            unicycle.LayDown();
            await Settle(2000);
            await dashboard.FindBikeCommand.ExecuteAsync(null);
            await WaitFor(() => dashboard.Devices.Any(d => d.Name == unicycle.Name), 5);
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == unicycle.Name));
            await WaitFor(() => safety.WhyNoBelt() is null, 20);
            await Settle(500);
            await Shoot(typeof(FirmwarePage), "state-open-firmware");

            // The test pattern that the app plays by itself (owner's approval, 2026-12-21), up to its first turn; then Space.
            safety.SetSupervised(true, confirmed: true);
            await WaitFor(() => safety.CheckReadiness(DriveMode.Supervised).CanArm, 25);
            navigator.Navigate(typeof(DrivePage));
            drive.Run.PlayPattern = true;
            await Settle(500);
            await ScrollTo<Wpf.Ui.Controls.ToggleSwitch>(s => System.Windows.Automation.AutomationProperties.GetName(s) == "Play the test pattern by itself");
            await Capture("state-test-pattern-on");
            unicycle.HoldAtZeros();
            await Settle(1000);
            safety.Arm(DriveMode.Supervised, confirmed: true);
            await WaitFor(() => live.CanStart, 8);
            input.RequestStart("screenshots");
            await Settle(400);
            unicycle.Release();
            await WaitFor(() => safety.Status.Turning, 40);
            await Settle(2500);
            await Capture("state-test-pattern-turning", settle: false);
            safety.EmergencyStop("screenshots");
            await Settle(1000);
            unicycle.LayDown();
            safety.SetSupervised(false);
            await WaitFor(() => safety.WhyNoBelt() is null, 25);
            navigator.Navigate(typeof(SettingsPage));
            await Settle(400);
            await ScrollTo<Wpf.Ui.Controls.ToggleSwitch>(s => s.DataContext is SettingsViewModel && System.Windows.Automation.AutomationProperties.GetName(s).StartsWith("Countdown", StringComparison.Ordinal));
            await Capture("state-settings-experimental");
            await ScrollTo<System.Windows.Controls.Border>(b => b.DataContext is SettingsViewModel && System.Windows.Automation.AutomationProperties.GetName(b) == "About");
            await Capture("state-settings-about");

            // ---- the test conductor (Settings, Experimental); no sound and no microphone here ----
            settingsPage.TestConductor = true;
            await Shoot(typeof(ConductorPage), "state-conductor");
            await conductor.BeginCommand.ExecuteAsync(conductor.Scripts.First(s => s.Id == "u3"));
            await Settle(700);
            await Capture("state-conductor-at-the-robot");
            conductor.DoneCommand.Execute(null);
            await WaitFor(() => conductor.WaitsForHold, 10);
            unicycle.HoldAtBalancePoint();
            await Settle(6000);
            await Capture("state-conductor-hold", settle: false);
            unicycle.LayDown();
            conductor.SkipCommand.Execute(null);
            safety.SetSupervised(true, confirmed: true);
            var armingByVoice = drive.ArmCommand.ExecuteAsync(null);
            await Settle(800);
            conductor.DoneCommand.Execute(null);
            await Settle(400);
            await Capture("state-conductor-arm-dialog");
            dialogs.Current?.Hide();
            await armingByVoice;
            conductor.HideCommand.Execute(null);
            await Settle(400);
            await Capture("state-conductor-bar");
            conductor.OpenCommand.Execute(null);
            while (conductor.IsRunning)
            {
                conductor.SkipCommand.Execute(null);
                await Settle(60);
            }

            await Settle(300);
            await Capture("state-conductor-finished");
            conductor.EndCommand.Execute(null);

            // ---- the countdown start (Settings, Experimental): the first number, large ----
            settingsPage.TestConductor = false;
            settingsPage.CountdownStart = true;
            unicycle.LayDown();
            await Settle(2500);
            safety.SetAutoStart(true);
            drive.Run.Sound.BeginCommand.Execute(null);
            await Settle(400);
            navigator.Navigate(typeof(DrivePage));
            await Settle(700);
            await ScrollTo<Wpf.Ui.Controls.Button>(b => b.Content is "Yes, at the robot");
            await Capture("state-sound-check");
            drive.Run.Sound.YesCommand.Execute(null);
            await Settle(400);
            await Capture("state-sound-check-heard");
            safety.Arm(DriveMode.Supervised, confirmed: true);
            await Settle(500);
            input.PressEnter();
            await WaitFor(() => live.HasLevel && !live.IsLevel, 15);
            await Capture("state-countdown-not-level", settle: false);
            await WaitFor(() => safety.Status.CountingDown, 15);
            await Capture("state-countdown", settle: false);
            await WaitFor(() => live.IsRunning, 10);
            await Settle(1200);
            await Capture("state-countdown-run", settle: false);
            safety.EmergencyStop("screenshots");
            settingsPage.CountdownStart = false;
            await Settle(500);
            if (_auditing)
            {
                await ShootRunEnds(unicycle); // a run for each: once is enough
                await ShootBenchDay(unicycle);
            }

            // ---- the recordings: this run's own, and one of them played ----
            await safety.DisconnectAsync("screenshots");
            await Settle(1500);
            await Shoot(typeof(DashboardPage), "state-not-connected"); // the robot used last is offered first
            safety.DismissAlert(); // of the last run above
            await Shoot(typeof(RecordingsPage), "state-recordings");
            for (var i = 0; i < 40 && recordings.Runs.Count == 0; i++)
            {
                await Settle(250); // the list is there first, then what happened in each
            }

            var longest = recordings.Runs.OrderByDescending(r => r.Run.Seconds).Take(2).ToList();
            if (longest.Count == 2)
            {
                (recordings.FirstRun, recordings.SecondRun) = (longest[0], longest[1]);
                await Settle(800);
                await Capture("state-recordings-two-runs");
                (recordings.FirstRun, recordings.SecondRun) = (null, null);
            }

            await recordings.PlayCommand.ExecuteAsync(recordings.Rows.Where(r => r.Robot.Contains("unicycle", StringComparison.OrdinalIgnoreCase)).MaxBy(r => r.File.Length));
            recordings.JumpCommand.Execute("12");
            await Settle(2500);
            await Capture("state-recordings-playing");
            if (recordings.Windows.Skip(1).MaxBy(w => w.To - w.From) is { } one)
            {
                recordings.Window = one;
                await Settle(3000);
                await Capture("state-recordings-one-run");
            }

            await Shoot(typeof(DashboardPage), "state-replay-dashboard");
            await Shoot(typeof(DrivePage), "state-replay-drive");

            // The robot's picture, from the recorded run: leaving the Drive page ends a live run, a replay goes on.
            if (recordings.Windows.Skip(1).MaxBy(w => w.To - w.From) is { } again)
            {
                recordings.Window = null;
                recordings.Window = again; // from the run's beginning: it must not be over before the pictures are taken
                await Settle(2000);
            }

            await Shoot(typeof(RobotPage), "state-replay-robot");
            settingsPage.SceneFromBehind = true;
            await Settle(300);
            await Capture("state-replay-robot-behind", settle: false);
            settingsPage.SceneFromBehind = false;
            await recordings.StopReplayCommand.ExecuteAsync(null);

            // The run that is always there, 41 s into it: held at a moment, so that the picture is the same each time.
            await safety.DisconnectAsync("screenshots");
            await Shoot(typeof(RobotPage), "state-robot-nothing-to-draw");
            await runReplay.PlayExampleCommand.ExecuteAsync(null);
            runReplay.Pause();
            runReplay.SeekCommand.Execute((runReplay.Stretch?.Origin ?? 0) + 41);
            await Settle(700);
            await Capture("state-robot-replay");
            runReplay.Close();

            if (_auditing)
            {
                _audit.Save(_folder);
            }

            logger.LogInformation("Screenshots saved ({Variant})", _variant);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Screenshot run failed");
            await File.WriteAllTextAsync(Path.Combine(_folder, $"error-{_variant}.txt"), ex.ToString());
        }
        finally
        {
            await safety.DisconnectAsync("screenshots finished");
            window.Close();
        }
    }

    /// <summary>How each way to end a run is told on the run card, until the next arming.</summary>
    private async Task ShootRunEnds(SimulatedUnicycle unicycle)
    {
        async Task Run(string name, Func<Task> end, int seconds = 30)
        {
            safety.SetSupervised(true, confirmed: true);
            safety.SetAutoStart(false);
            safety.SetRunLimit(TimeSpan.FromSeconds(seconds));
            unicycle.LayDown();
            await WaitFor(() => safety.CheckReadiness(DriveMode.Supervised).CanArm, 25);
            navigator.Navigate(typeof(DrivePage));
            unicycle.HoldAtZeros();
            await Settle(500);
            safety.Arm(DriveMode.Supervised, confirmed: true);
            await WaitFor(() => live.CanStart, 8);
            input.RequestStart("screenshots");
            await WaitFor(() => unicycle.State.Started, 3);
            unicycle.Release();
            await Settle(1200);
            await end();
            await WaitFor(() => live.HasLastRun, 6);
            await Settle(name == "link" ? 3200 : 0); // its own dead-man
            await WaitFor(() => !unicycle.State.Started, 5); // laid down before the stop arrives, it would report the lean
            unicycle.LayDown();
            await WaitFor(() => safety.Status.LastRun is { Firmware: not null }, 25);
            await Capture($"state-last-run-{name}");
        }

        await Run("owner", () =>
        {
            safety.EmergencyStop("Space key");
            return Task.CompletedTask;
        });
        await Run("time", () => Settle(2000), seconds: 3);
        // Before "lean": a 2.x keeps its last reason, and the same one twice could be the old one.
        await Run("firmware", async () =>
        {
            unicycle.PauseTelemetry(TimeSpan.FromMilliseconds(800)); // it falls before the app can see it
            unicycle.TipOver();
            await Settle(900);
        });
        await Run("lean", () =>
        {
            unicycle.Hold(3.0, 11.0);
            return Task.CompletedTask;
        });
        await Run("link", () =>
        {
            unicycle.DropConnection(TimeSpan.FromSeconds(4));
            return Task.CompletedTask;
        });
        await Run("wheel", () =>
        {
            unicycle.HoldAtZeros(); // not let go: the reaction wheels run away
            return Task.CompletedTask;
        });
    }

    /// <summary>The bench day setting, and each of its stops in a connection of its own, so that each has its own recording.</summary>
    private async Task ShootBenchDay(SimulatedUnicycle unicycle)
    {
        async Task Run(string name, int after, Action<SimulatedUnicycle> fault)
        {
            await safety.DisconnectAsync("screenshots");
            unicycle.SetMismatch(0, 0);
            unicycle.LayDown();
            await Settle(2500);
            await dashboard.FindBikeCommand.ExecuteAsync(null);
            await WaitFor(() => dashboard.Devices.Any(d => d.Name == unicycle.Name), 5);
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == unicycle.Name));
            safety.SetSupervised(true, confirmed: true);
            safety.SetRunLimit(TimeSpan.FromSeconds(10));
            await WaitFor(() => safety.CheckReadiness(DriveMode.Supervised).CanArm, 40);
            navigator.Navigate(typeof(DrivePage));
            unicycle.HoldAtZeros();
            await Settle(500);
            safety.Arm(DriveMode.Supervised, confirmed: true);
            await WaitFor(() => live.CanStart, 8);
            await Capture($"state-bench-day-{name}-armed", settle: false);
            input.RequestStart("screenshots");
            await WaitFor(() => unicycle.State.Started, 3);
            unicycle.Release();
            await Settle(after);
            fault(unicycle);
            await WaitFor(() => safety.Status.LastRun is not null, 5);
            await WaitFor(() => !unicycle.State.Started, 5);
            unicycle.LayDown();
            if (safety.Status.LastRun?.Why.StartsWith("Bench day", StringComparison.Ordinal) != true)
            {
                throw new InvalidOperationException($"The run \u201C{name}\u201D did not end at a bench day limit: {safety.Status.LastRun?.Why}");
            }

            await Settle(800);
            await Capture($"state-bench-day-{name}");
            await WaitFor(() => safety.Status.LastRun is { Firmware: not null }, 25);
        }

        settingsPage.BenchDay = true;
        navigator.Navigate(typeof(SettingsPage));
        await Settle(400);
        await ScrollTo<Wpf.Ui.Controls.ToggleSwitch>(s => s.DataContext is SettingsViewModel && System.Windows.Automation.AutomationProperties.GetName(s) == "Bench day");
        await Capture("state-settings-bench-day");
        await Run("wheel-late", 2600, u => u.SetMismatch(3.0, 0)); // its balance point moves away: the wheels speed up slowly
        await Run("wheel-at-once", 100, u => u.HoldAtZeros()); // caught again at once: they run away before the two seconds are over
        await Run("lean", 1500, u => u.Hold(3.0, 7.2)); // 6.2 degrees: below the 8 that always hold
        await safety.DisconnectAsync("screenshots");
        unicycle.SetMismatch(0, 0);
        unicycle.LayDown();
        settingsPage.BenchDay = false;
        await Settle(500);
    }

    private async Task Shoot(Type page, string name, bool navigate = true)
    {
        if (navigate)
        {
            navigator.Navigate(page);
        }

        await Settle(700);
        await Capture(name);
    }

    private async Task Capture(string name, bool settle = true)
    {
        live.Refresh();
        if (settle)
        {
            await Settle(150);
        }
        else
        {
            await Application.Current.Dispatcher.InvokeAsync(() => { }, DispatcherPriority.ApplicationIdle);
        }

        var window = Application.Current.MainWindow!;
        var root = (FrameworkElement)window.Content;
        var width = root.ActualWidth;
        var height = root.ActualHeight;
        var bitmap = new RenderTargetBitmap((int)Math.Round(width * _scale), (int)Math.Round(height * _scale), 96 * _scale, 96 * _scale, PixelFormats.Pbgra32);
        var background = new DrawingVisual();
        using (var dc = background.RenderOpen())
        {
            var brush = Application.Current.TryFindResource("ApplicationBackgroundBrush") as Brush ?? Brushes.White;
            dc.DrawRectangle(brush, null, new Rect(0, 0, width, height));
        }

        bitmap.Render(background);
        bitmap.Render(root);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bitmap));
        await using (var stream = File.Create(Path.Combine(_folder, $"{name}-{_variant}.png")))
        {
            encoder.Save(stream);
        }

        if (_auditing)
        {
            _audit.Record(window, name);
        }
    }

    /// <summary>
    /// Arms the simulated robot for the watch and measure modes (ScreenshotRunner.Watch.cs). It is here so that every arming of this
    /// class stays in this one file, which a test names as the only one beside the Drive page's (ConductorUiTests). Simulator only.
    /// </summary>
    private void ArmSimulated()
    {
        if (!transports.DemoMode)
        {
            throw new InvalidOperationException("Screenshots run in demo mode only.");
        }

        safety.Arm(DriveMode.Supervised, confirmed: true);
    }

    /// <summary>Scrolls the page until the first visible <typeparamref name="T"/> is in view.</summary>
    private static async Task ScrollTo<T>(Func<T, bool>? which = null)
        where T : FrameworkElement
    {
        if (Find(Application.Current.MainWindow!, which) is { } element)
        {
            element.BringIntoView(new Rect(0, 0, element.ActualWidth, element.ActualHeight));
            await Settle(300);
        }
    }

    private static T? Find<T>(DependencyObject parent, Func<T, bool>? which = null)
        where T : FrameworkElement
    {
        for (var i = 0; i < VisualTreeHelper.GetChildrenCount(parent); i++)
        {
            var child = VisualTreeHelper.GetChild(parent, i);
            if (child is T { IsVisible: true, ActualHeight: > 0 } found && which?.Invoke(found) != false)
            {
                return found;
            }

            if (Find(child, which) is { } deeper)
            {
                return deeper;
            }
        }

        return null;
    }

    /// <summary>Waits until <paramref name="condition"/> holds; fails the run if it never does.</summary>
    private async Task WaitFor(Func<bool> condition, double seconds)
    {
        var until = Stopwatch.GetTimestamp() + (long)(seconds * Stopwatch.Frequency);
        while (!condition())
        {
            if (Stopwatch.GetTimestamp() > until)
            {
                throw new TimeoutException($"A state expected by the screenshot run did not arrive within {seconds} s.");
            }

            await Task.Delay(20);
            live.Refresh();
        }
    }

    private static async Task Settle(int milliseconds)
    {
        await Task.Delay(milliseconds);
        await Application.Current.Dispatcher.InvokeAsync(() => { }, DispatcherPriority.ApplicationIdle);
    }
}
