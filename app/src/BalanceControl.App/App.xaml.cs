using System.Windows;
using System.Windows.Threading;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.App.Views;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Conductor;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Win32;
using Wpf.Ui;

namespace BalanceControl.App;

public partial class App
{
    private IHost? _host;
    private ILogger<App>? _logger;
    private int _crashing;
    private SingleInstance? _instance;

    public static IServiceProvider Services => ((App)Current)._host!.Services;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        var options = StartupOptions.Parse(e.Args);
        if (options is { ScreenshotFolder: { } all, Shot: null })
        {
            // Every theme and scale, each in a fresh process (a clean first-run state every time).
            ScreenshotRunner.RunEveryVariant(all);
            Shutdown();
            return;
        }

        if (options.ScreenshotFolder is null)
        {
            _instance = SingleInstance.TryClaim();
            if (_instance is null)
            {
                Shutdown(); // two copies could drive one robot; the first one shows its window now
                return;
            }
        }

        var builder = Host.CreateApplicationBuilder(new HostApplicationBuilderSettings { Args = e.Args, DisableDefaults = true });
        builder.Logging.ClearProviders();
        builder.Logging.AddProvider(new FileLoggerProvider(AppPaths.LogFolder));
        builder.Logging.SetMinimumLevel(LogLevel.Information);
        builder.Services.Configure<ConsoleLifetimeOptions>(o => o.SuppressStatusMessages = true);
        ConfigureServices(builder.Services, options);
        _host = builder.Build();
        _logger = _host.Services.GetRequiredService<ILogger<App>>();
        _logger.LogInformation("Balance Control {Version} starting{Demo}", AppInfo.Version, options.ForceDemo ? " (demo)" : string.Empty);

        DispatcherUnhandledException += OnDispatcherException;
        AppDomain.CurrentDomain.UnhandledException += OnDomainException;
        TaskScheduler.UnobservedTaskException += OnUnobservedTask;
        SystemEvents.PowerModeChanged += OnPowerModeChanged;
        SystemEvents.SessionEnding += OnSessionEnding;

        _host.Start();
        _host.Services.GetRequiredService<JournalFeed>(); // writes every event to the log file from the start
        _host.Services.GetRequiredService<SessionService>().Initialise();
        _host.Services.GetRequiredService<SessionRecorder>(); // listens from the first connection on
        _ = Task.Run(_host.Services.GetRequiredService<RecordingStore>().Tidy);
        var theme = _host.Services.GetRequiredService<ThemeController>();
        if (options.ScreenshotFolder is not null)
        {
            // The check of the theme change (--shot theme-…) starts as the app really starts: with its backdrop.
            if (options.Shot?.StartsWith("theme-", StringComparison.Ordinal) != true)
            {
                theme.Backdrop = Wpf.Ui.Controls.WindowBackdropType.None;
            }

            Controls.Motion.Suppressed = true;
        }

        var window = _host.Services.GetRequiredService<MainWindow>();
        MainWindow = window;
        theme.Attach(window);
        theme.Apply(_host.Services.GetRequiredService<SettingsStore>().Current.Theme);
        window.Show();
        _instance?.OnSecondStart(() => Dispatcher.BeginInvoke(() =>
        {
            if (window.WindowState == WindowState.Minimized)
            {
                window.WindowState = WindowState.Normal;
            }

            window.Activate();
        }));

        if (options.ScreenshotFolder is { } folder)
        {
            _ = _host.Services.GetRequiredService<ScreenshotRunner>().RunAsync(folder);
        }
    }

    protected override void OnExit(ExitEventArgs e)
    {
        SystemEvents.PowerModeChanged -= OnPowerModeChanged;
        SystemEvents.SessionEnding -= OnSessionEnding;
        if (_host is not null)
        {
            _logger?.LogInformation("Balance Control closed");
            _host.StopAsync(TimeSpan.FromSeconds(2)).GetAwaiter().GetResult();
            _host.Dispose();
        }

        _instance?.Dispose();

        base.OnExit(e);
    }

    private static void ConfigureServices(IServiceCollection services, StartupOptions options)
    {
        services.AddSingleton(options);
        services.AddSingleton(TimeProvider.System);
        services.AddSingleton(sp => new EventJournal(sp.GetRequiredService<TimeProvider>()));
        services.AddSingleton(sp => new TelemetryMonitor(sp.GetRequiredService<TimeProvider>()));

        // The wheel drawing's feed: it listens to what the telemetry decodes, on the thread that decoded it. It has no link.
        services.AddSingleton(sp =>
        {
            var motion = new WheelMotion(sp.GetRequiredService<TimeProvider>());
            var telemetry = sp.GetRequiredService<TelemetryMonitor>();
            telemetry.PacketDecoded += (_, packet) => motion.Feed(packet);
            telemetry.Cleared += (_, _) => motion.Forget();
            return motion;
        });
        services.AddSingleton<AppTransportProvider>();
        services.AddSingleton<ITransportProvider>(sp => sp.GetRequiredService<AppTransportProvider>());
        services.AddSingleton(sp => new ConnectionManager(
            sp.GetRequiredService<ITransportProvider>(), sp.GetRequiredService<TelemetryMonitor>(), sp.GetRequiredService<EventJournal>(),
            sp.GetRequiredService<TimeProvider>(), sp.GetRequiredService<ILogger<ConnectionManager>>(), new RobotLocks()));
        services.AddSingleton(sp => new BalanceHealthMonitor(
            sp.GetRequiredService<TelemetryMonitor>(), sp.GetRequiredService<TimeProvider>(), sp.GetRequiredService<EventJournal>()));
        services.AddSingleton(sp => new StartupCoach(
            sp.GetRequiredService<TelemetryMonitor>(), sp.GetRequiredService<ConnectionManager>(), sp.GetRequiredService<TimeProvider>(),
            sp.GetRequiredService<EventJournal>()));
        if (options.ScreenshotFolder is null)
        {
            services.AddSingleton<IStopMarker>(sp => new StopMarkerFile(sp.GetRequiredService<ILogger<StopMarkerFile>>()));
        }

        if (options.Camera)
        {
            // Only when the owner starts the app with --camera: otherwise no port is open and no program on this PC can tell the robot a place (the gate, F28).
            services.AddSingleton(sp => new CameraTruth(sp.GetRequiredService<TimeProvider>(), sp.GetRequiredService<ILogger<CameraTruth>>()));
        }

        services.AddSingleton<TextSize>();
        services.AddSingleton<IKeepAwake>(_ => new WindowsKeepAwake(Current.Dispatcher));
        services.AddSingleton(sp => new BalancePointCheck(sp.GetRequiredService<TelemetryMonitor>(), sp.GetRequiredService<EventJournal>()));
        services.AddSingleton(sp => new RunLog(
            sp.GetRequiredService<TelemetryMonitor>(), sp.GetRequiredService<EventJournal>(), sp.GetRequiredService<AppTransportProvider>(),
            sp.GetRequiredService<TimeProvider>(), sp.GetRequiredService<ILogger<RunLog>>()));
        services.AddSingleton(sp =>
        {
            var safety = new SafetyController(
                sp.GetRequiredService<ConnectionManager>(), sp.GetRequiredService<TelemetryMonitor>(), sp.GetRequiredService<EventJournal>(),
                sp.GetRequiredService<IKeepAwake>(), sp.GetRequiredService<TimeProvider>(), sp.GetRequiredService<ILogger<SafetyController>>(),
                sp.GetRequiredService<BalancePointCheck>(), sp.GetService<IStopMarker>(), sp.GetRequiredService<IGyroScaleStore>());
            safety.UseTruth(sp.GetService<CameraTruth>()); // the camera tool's readings, only when the app was started with --camera (F28)
            safety.UseZones(sp.GetRequiredService<ISafeZoneStore>()); // the safe zone each robot walked, kept in the settings folder (F32)

            // The guide is told about a start and its end; it has no way to ask for one.
            var coach = sp.GetRequiredService<StartupCoach>();
            safety.RunStarted += (_, _) => coach.NoteStarted();
            safety.RunEnded += (_, e) => coach.NoteStopped(e.Ran, e.Fault);
            var owner = sp.GetRequiredService<DemoOwner>(); // demo mode only: the simulated hands follow the countdown
            safety.CountdownCue += (_, cue) => owner.FollowCountdown(cue.Text);
            var runs = sp.GetRequiredService<RunLog>();
            safety.RunEnded += (_, e) => _ = runs.SaveAsync(e.Ran);

            // The end beep reads how long the run still has and is told of its end. It has no way to end one.
            var beep = sp.GetRequiredService<EndBeep>();
            safety.RunEnded += (_, e) => beep.RunEnded(e.Planned);
            beep.Watch(() => safety.PlannedEndIn);
            return safety;
        });

        // Screenshots use a throw-away settings file so the user's settings are never touched.
        var settingsPath = options.ScreenshotFolder is null ? null : System.IO.Path.Combine(System.IO.Path.GetTempPath(), "BalanceControl-screenshots", "settings.json");
        if (settingsPath is not null && System.IO.File.Exists(settingsPath))
        {
            System.IO.File.Delete(settingsPath);
        }

        services.AddSingleton<ISafeZoneStore>(sp => new SafeZoneFile(sp.GetRequiredService<ILogger<SafeZoneFile>>(), sp.GetRequiredService<TimeProvider>()));
        services.AddSingleton<IGyroScaleStore>(sp => new GyroScaleFile(
            sp.GetRequiredService<ILogger<GyroScaleFile>>(), sp.GetRequiredService<TimeProvider>(),
            settingsPath is null ? null : System.IO.Path.Combine(System.IO.Path.GetDirectoryName(settingsPath)!, "gyro-scale.json")));
        services.AddSingleton(sp => new SettingsStore(sp.GetRequiredService<ILogger<SettingsStore>>(), settingsPath));
        services.AddSingleton(sp => new BalancePointStore(
            sp.GetRequiredService<BalancePointCheck>(), sp.GetRequiredService<AppTransportProvider>(), sp.GetRequiredService<TimeProvider>(),
            sp.GetRequiredService<ILogger<BalancePointStore>>(),
            settingsPath is null ? null : System.IO.Path.Combine(System.IO.Path.GetDirectoryName(settingsPath)!, "balance-point.json")));
        services.AddSingleton(sp => new FlightApprovalStore(
            sp.GetRequiredService<SafetyController>(), sp.GetRequiredService<AppTransportProvider>(),
            settingsPath is null ? null : System.IO.Path.Combine(System.IO.Path.GetDirectoryName(settingsPath)!, "flight-approval.txt")));
        services.AddSingleton<SessionService>();
        // Every session is recorded, on this PC only. The recorder listens; it has no way to send.
        services.AddSingleton(sp => new RecordingStore(
            sp.GetRequiredService<ILogger<RecordingStore>>(),
            settingsPath is null ? null : System.IO.Path.Combine(System.IO.Path.GetDirectoryName(settingsPath)!, "recordings")));
        services.AddSingleton(sp =>
        {
            var settings = sp.GetRequiredService<SettingsStore>();
            var transports = sp.GetRequiredService<AppTransportProvider>();
            var recorder = new SessionRecorder(
                sp.GetRequiredService<TelemetryMonitor>(), sp.GetRequiredService<ConnectionManager>(), sp.GetRequiredService<SafetyController>(),
                sp.GetRequiredService<EventJournal>(), sp.GetRequiredService<TimeProvider>(), sp.GetRequiredService<RecordingStore>(),
                new RecorderOptions
                {
                    Program = AppInfo.Version,
                    Enabled = () => settings.Current.RecordSessions && !(transports.DemoMode && transports.Simulator.Replay is not null),
                    Demo = () => transports.DemoMode,
                    Settings = () => settings.Current.ForRecording(),
                    People = AppInfo.People,
                });
            settings.Changed += (_, _) => recorder.NoteSettings();
            return recorder;
        });
        services.AddSingleton<ReplayService>();
        services.AddSingleton<ThemeController>();
        services.AddSingleton<CueSound>();
        services.AddSingleton<EndBeep>();
        services.AddSingleton<DemoOwner>();
        services.AddSingleton<LiveStatus>();
        services.AddSingleton<JournalFeed>();
        services.AddSingleton<GamepadService>();
        services.AddSingleton<InputService>();
        services.AddSingleton<TelemetryRecorder>();
        services.AddSingleton<Navigator>();
        services.AddSingleton<PageProvider>();
        services.AddSingleton<IContentDialogService, ContentDialogService>();
        services.AddSingleton<DialogService>();
        services.AddSingleton<ScreenshotRunner>();

        // Voice: the Windows speech engine on this PC. The conductor gets the safety controller's state and its emergency stop,
        // never the controller itself: no word can arm the robot or start a motor.
        if (options.ScreenshotFolder is null)
        {
            services.AddSingleton<IVoice, WindowsVoice>();
        }
        else
        {
            services.AddSingleton<IVoice, SilentVoice>();
        }

        services.AddSingleton(sp =>
        {
            var safety = sp.GetRequiredService<SafetyController>();
            var conductor = new TestConductor(
                sp.GetRequiredService<IVoice>(), () => safety.Status, sp.GetRequiredService<TelemetryMonitor>().Snapshot, safety.EmergencyStop,
                sp.GetRequiredService<BalancePointCheck>().Record, sp.GetRequiredService<EventJournal>(), sp.GetRequiredService<TimeProvider>());
            var recorder = sp.GetRequiredService<SessionRecorder>();
            conductor.Marked += (_, mark) => recorder.Mark(mark);
            conductor.CloseHeard += (_, how) => safety.TooClose(how); // F32: the word "close" while the robot walks its safe zone; it can only stop it there and make the zone smaller
            conductor.VoiceUsed += (_, voice) => recorder.Voice(voice);
            conductor.SoundChecked += (_, result) => recorder.Sound(result);
            safety.CountdownBlocked = conductor.CountdownBlocked; // the sound check can refuse a countdown, nothing else
            safety.CountdownCue += (_, cue) => conductor.Cue(cue.Text); // the controller counts, the conductor is only its voice
            safety.RunEnded += (_, e) =>
            {
                if (e.BenchDay is { } limit)
                {
                    conductor.RunStopped(limit.Say); // after the stop: the controller has ended the run already
                }
            };
            return conductor;
        });
        services.AddSingleton<ConductorViewModel>();
        services.AddSingleton<SoundCheckViewModel>();

        services.AddSingleton<ShellViewModel>();
        services.AddSingleton<BalanceViewModel>();
        services.AddSingleton<DashboardViewModel>();
        services.AddSingleton<RunViewModel>();
        services.AddSingleton<DriveViewModel>();
        services.AddSingleton<TelemetryViewModel>();
        services.AddSingleton<RunReplayViewModel>();
        services.AddSingleton<RobotViewModel>();
        services.AddSingleton<EventLogViewModel>();
        services.AddSingleton<SettingsViewModel>();
        services.AddSingleton<SimulatorViewModel>();
        services.AddSingleton<FirmwareViewModel>();
        services.AddSingleton<RecordingsViewModel>();

        services.AddSingleton<MainWindow>();
        services.AddSingleton<DashboardPage>();
        services.AddSingleton<DrivePage>();
        services.AddSingleton<TelemetryPage>();
        services.AddSingleton<RobotPage>();
        services.AddSingleton<EventLogPage>();
        services.AddSingleton<SettingsPage>();
        services.AddSingleton<SimulatorPage>();
        services.AddSingleton<FirmwarePage>();
        services.AddSingleton<ConductorPage>();
        services.AddSingleton<RecordingsPage>();
    }

    // ---- failures: stop first, then log, then a plain message ----

    private void StopFirst(string why)
    {
        try
        {
            _host?.Services.GetService<SafetyController>()?.EmergencyStop(why);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Stop after an error failed");
        }
    }

    private void OnDispatcherException(object sender, DispatcherUnhandledExceptionEventArgs e)
    {
        StopFirst("unexpected error");
        _logger?.LogError(e.Exception, "Unhandled UI exception");
        e.Handled = true;
        if (Interlocked.Exchange(ref _crashing, 1) == 0)
        {
            _ = ShowCrashAsync();
        }
    }

    private async Task ShowCrashAsync()
    {
        try
        {
            var box = new Wpf.Ui.Controls.MessageBox
            {
                Title = "Something went wrong",
                Content = "Balance Control hit an unexpected problem. It disarmed, and sends a stop if a robot is connected.\n\n" +
                    "You can keep using the app. If the robot is moving, switch it off.\n\nDetails are in the log: " + AppPaths.LogFolderDisplay,
                CloseButtonText = "OK",
            };
            await box.ShowDialogAsync().ConfigureAwait(true);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Could not show the error dialog");
        }
        finally
        {
            Interlocked.Exchange(ref _crashing, 0);
        }
    }

    private void OnDomainException(object sender, UnhandledExceptionEventArgs e)
    {
        StopFirst("fatal error");
        try
        {
            _host?.Services.GetService<SafetyController>()?.StopAndDisarmAsync("fatal error", TimeSpan.FromSeconds(1)).Wait(TimeSpan.FromSeconds(1.5));
        }
        catch (Exception)
        {
            // Best effort only: the process is going down.
        }

        _logger?.LogCritical(e.ExceptionObject as Exception, "Fatal unhandled exception");
    }

    private void OnUnobservedTask(object? sender, UnobservedTaskExceptionEventArgs e)
    {
        StopFirst("background error");
        _logger?.LogError(e.Exception, "Unobserved task exception");
        e.SetObserved();
    }

    private void OnPowerModeChanged(object sender, PowerModeChangedEventArgs e)
    {
        if (e.Mode == PowerModes.Suspend)
        {
            _logger?.LogInformation("System suspending: stop and disarm");
            _host?.Services.GetService<SafetyController>()?.StopAndDisarmAsync("system suspend", TimeSpan.FromSeconds(1)).Wait(TimeSpan.FromSeconds(1.5));
        }
    }

    private void OnSessionEnding(object sender, SessionEndingEventArgs e)
    {
        _logger?.LogInformation("Windows session ending: stop and disarm");
        _host?.Services.GetService<SafetyController>()?.StopAndDisarmAsync("Windows sign-out", TimeSpan.FromSeconds(1)).Wait(TimeSpan.FromSeconds(1.5));
    }
}
