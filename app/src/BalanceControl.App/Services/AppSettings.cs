using System.IO;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Windows.Input;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

public enum ThemeChoice
{
    System,
    Light,
    Dark,
}

/// <summary>The extra keys for each direction. The arrow keys always work as well.</summary>
public sealed record KeyBindings
{
    public static KeyBindings Default { get; } = new();

    /// <summary>Keys that cannot drive: e-stop, navigation and the arrows (always bound).</summary>
    public static IReadOnlySet<Key> Reserved { get; } = new HashSet<Key>
    {
        Key.Space, Key.Escape, Key.Tab, Key.Enter, Key.Up, Key.Down, Key.Left, Key.Right,
        Key.LeftAlt, Key.RightAlt, Key.System, Key.LWin, Key.RWin, Key.F4, Key.LeftCtrl, Key.RightCtrl,
        Key.LeftShift, Key.RightShift, Key.Apps, Key.None,
    };

    public Key Forward { get; init; } = Key.W;

    public Key Back { get; init; } = Key.S;

    public Key Left { get; init; } = Key.A;

    public Key Right { get; init; } = Key.D;

    public bool IsValid =>
        new[] { Forward, Back, Left, Right }.Distinct().Count() == 4 &&
        !Reserved.Contains(Forward) && !Reserved.Contains(Back) && !Reserved.Contains(Left) && !Reserved.Contains(Right);
}

/// <summary>Where the window was when the app last closed (device-independent pixels).</summary>
public sealed record WindowPlacement(double Left, double Top, double Width, double Height, bool Maximised);

/// <summary>User settings, stored as JSON. Addresses are never stored.</summary>
public sealed record AppSettings
{
    public int SchemaVersion { get; init; } = 1;

    public ThemeChoice Theme { get; init; } = ThemeChoice.System;

    /// <summary>The robot's picture is seen from behind, not from the front.</summary>
    public bool SceneFromBehind { get; init; }

    public bool DemoMode { get; init; }

    /// <summary>Off: only the verified speed (6.00) is sent. On: 5.25 up to the speed limit.</summary>
    public bool AllowUnverifiedSpeeds { get; init; }

    /// <summary>Hundredths, within the profile's caps.</summary>
    public int SpeedLimit { get; init; } = 600;

    /// <summary>Hundredths; the selected drive speed.</summary>
    public int Speed { get; init; } = 600;

    public KeyBindings Keys { get; init; } = KeyBindings.Default;

    public bool Welcomed { get; init; }

    /// <summary>The robot connected last: its name and type, never its address. Simulated ones are not kept.</summary>
    public LastRobot? LastRobot { get; init; }

    public int TelemetryWindowSeconds { get; init; } = 30;

    /// <summary>The "release now" tone and the runaway warning tone.</summary>
    public bool CueSound { get; init; } = true;

    /// <summary>Telemetry charts: scale each chart to its data instead of keeping the upright band in view.</summary>
    public bool FitChartsToData { get; init; }

    /// <summary>Event log: tighter rows.</summary>
    public bool CompactEventLog { get; init; }

    /// <summary>Experimental: pages 5 and 6, the drive belt and turns by angle of the open firmware 2.x.</summary>
    public bool OpenFirmware { get; init; }

    /// <summary>
    /// Experimental: while armed, an open firmware from 2.0.4 on is asked for its fast data over Bluetooth (heading, wheel speeds, motor
    /// commands, 25 times a second), which is what the USB cable carried. Needs <see cref="OpenFirmware"/>.
    /// </summary>
    public bool FastData { get; init; }

    /// <summary>Experimental: the fast data 50 times a second, which fills the robot's link. Needs <see cref="FastData"/>.</summary>
    public bool FastDataFull { get; init; }

    /// <summary>Experimental: hands-on tests led by voice.</summary>
    public bool TestConductor { get; init; }

    /// <summary>Experimental: the start by itself waits for a key or a click, talks the robot upright and counts three, two, one, go.</summary>
    public bool CountdownStart { get; init; }

    /// <summary>Experimental: for an operator alone with the robot, the app ends a run at stricter limits (<see cref="Core.Safety.BenchDay"/>). It can only stop sooner.</summary>
    public bool BenchDay { get; init; }

    /// <summary>
    /// Enter on the Drive page arms again within three minutes of a run's end, without the dialog (<see cref="Core.Safety.SafetyController.ArmAgain"/>;
    /// owner's order F6, 2026-12-23). Off until the owner turns it on.
    /// </summary>
    public bool RunAgain { get; init; }

    /// <summary>Every session with a robot is recorded by itself, on this PC only.</summary>
    public bool RecordSessions { get; init; } = true;

    /// <summary>The confidence a spoken word needs, in percent.</summary>
    public int VoiceThreshold { get; init; } = 70;

    public WindowPlacement? Window { get; init; }

    /// <summary>What a recording keeps of the settings: what matters for driving, nothing else.</summary>
    public IReadOnlyDictionary<string, object> ForRecording() => new Dictionary<string, object>
    {
        ["experimental_fw2"] = OpenFirmware,
        ["fast_data"] = FastData,
        ["fast_data_50"] = FastDataFull,
        ["test_conductor"] = TestConductor,
        ["countdown_start"] = CountdownStart,
        ["bench_day"] = BenchDay,
        ["run_again"] = RunAgain,
        ["untested_speeds"] = AllowUnverifiedSpeeds,
        ["speed"] = Speed / 100.0,
        ["speed_limit"] = SpeedLimit / 100.0,
    };

    public DrivePolicy ToPolicy() => new()
    {
        AllowUnverifiedSpeeds = AllowUnverifiedSpeeds,
        SpeedLimit = SpeedLimit,
        Speed = Speed,
    };

    /// <summary>Clamps every value into its allowed range for <paramref name="caps"/>.</summary>
    public AppSettings Normalised(DeviceCaps caps)
    {
        static int Snap(int value, int min, int max, int step) =>
            Math.Clamp((int)Math.Round(value / (double)step) * step, min, max);

        var limit = Snap(SpeedLimit, caps.MinSelectableSpeed, caps.MaxSpeed, caps.SpeedStep);
        return this with
        {
            SpeedLimit = limit,
            Speed = Snap(Speed, caps.MinSelectableSpeed, limit, caps.SpeedStep),
            Keys = Keys is { IsValid: true } ? Keys : KeyBindings.Default,
            TelemetryWindowSeconds = TelemetryWindowSeconds is 10 or 30 or 60 or 300 ? TelemetryWindowSeconds : 30,
            VoiceThreshold = Math.Clamp(VoiceThreshold, 50, 95),
            Theme = Enum.IsDefined(Theme) ? Theme : ThemeChoice.System,
        };
    }
}

/// <summary>Loads and saves <see cref="AppSettings"/> (atomic write; defaults if unreadable).</summary>
public sealed class SettingsStore
{
    private static readonly JsonSerializerOptions Json = new()
    {
        WriteIndented = true,
        Converters = { new JsonStringEnumConverter() },
    };

    private readonly ILogger<SettingsStore> _logger;
    private readonly string _path;
    private readonly object _gate = new();
    private AppSettings _current;

    public SettingsStore(ILogger<SettingsStore> logger, string? path = null)
    {
        _logger = logger;
        _path = path ?? AppPaths.SettingsFile;
        _current = Load();
    }

    public event EventHandler<AppSettings>? Changed;

    public AppSettings Current
    {
        get
        {
            lock (_gate)
            {
                return _current;
            }
        }
    }

    /// <summary>True when the file could not be read and defaults are in use.</summary>
    public bool LoadedDefaults { get; private set; }

    public void Update(Func<AppSettings, AppSettings> change)
    {
        AppSettings next;
        lock (_gate)
        {
            next = change(_current).Normalised(DeviceProfiles.Default.Caps);
            if (next == _current)
            {
                return;
            }

            _current = next;
            Save(next);
        }

        Changed?.Invoke(this, next);
    }

    private AppSettings Load()
    {
        try
        {
            if (!File.Exists(_path))
            {
                return new AppSettings();
            }

            var loaded = JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(_path), Json) ?? new AppSettings();
            return loaded.Normalised(DeviceProfiles.Default.Caps);
        }
        catch (Exception ex) when (ex is IOException or JsonException or UnauthorizedAccessException or NotSupportedException)
        {
            _logger.LogWarning(ex, "Settings could not be read; using defaults");
            LoadedDefaults = true;
            return new AppSettings();
        }
    }

    private void Save(AppSettings settings)
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
            var temp = _path + ".tmp";
            File.WriteAllText(temp, JsonSerializer.Serialize(settings, Json));
            File.Move(temp, _path, overwrite: true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            _logger.LogWarning(ex, "Settings could not be saved");
        }
    }
}
