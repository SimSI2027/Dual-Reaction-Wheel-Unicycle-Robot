using System.Windows.Input;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

public sealed class SettingsTests : IDisposable
{
    private static readonly DeviceCaps Caps = BalanceBikeProfile.Instance.Caps;
    private readonly string _folder = Path.Combine(Path.GetTempPath(), "BalanceControl.App.Tests", Guid.NewGuid().ToString("N"));

    public void Dispose()
    {
        if (Directory.Exists(_folder))
        {
            Directory.Delete(_folder, recursive: true);
        }
    }

    [Fact]
    public void Defaults_send_only_the_verified_speed()
    {
        var s = new AppSettings().Normalised(Caps);
        Assert.False(s.AllowUnverifiedSpeeds);
        Assert.Equal(600, s.Speed);
        Assert.Equal(600, s.SpeedLimit);
        Assert.False(s.DemoMode);
        Assert.False(s.OpenFirmware); // experimental: off until the operator turns it on
        Assert.False(s.CountdownStart);
        Assert.False(s.RunAgain); // F6: Enter arms again only once the owner turned it on
    }

    [Theory]
    [InlineData(5000, 700)]
    [InlineData(-300, 525)]
    [InlineData(612, 600)]
    [InlineData(663, 675)]
    public void Speed_limit_is_clamped_to_the_caps_and_snapped(int stored, int expected)
    {
        Assert.Equal(expected, (new AppSettings { SpeedLimit = stored }.Normalised(Caps)).SpeedLimit);
    }

    [Fact]
    public void Speed_never_exceeds_the_limit()
    {
        var s = new AppSettings { SpeedLimit = 625, Speed = 700 }.Normalised(Caps);
        Assert.Equal(625, s.Speed);
    }

    [Fact]
    public void Invalid_keys_and_window_fall_back_to_defaults()
    {
        var s = new AppSettings
        {
            Keys = new KeyBindings { Forward = Key.Space },
            TelemetryWindowSeconds = 7,
            Theme = (ThemeChoice)42,
        }.Normalised(Caps);
        Assert.Equal(KeyBindings.Default, s.Keys);
        Assert.Equal(30, s.TelemetryWindowSeconds);
        Assert.Equal(ThemeChoice.System, s.Theme);
    }

    [Theory]
    [InlineData(Key.Space)]
    [InlineData(Key.Escape)]
    [InlineData(Key.Up)]
    [InlineData(Key.Tab)]
    public void Reserved_keys_cannot_drive(Key key)
    {
        Assert.False(new KeyBindings { Left = key }.IsValid);
    }

    [Fact]
    public void A_key_cannot_drive_two_directions()
    {
        Assert.False(new KeyBindings { Forward = Key.A }.IsValid);
        Assert.True(new KeyBindings { Forward = Key.I, Back = Key.K, Left = Key.J, Right = Key.L }.IsValid);
    }

    [Fact]
    public void Store_round_trips_and_never_writes_an_address()
    {
        var path = Path.Combine(_folder, "settings.json");
        var store = new SettingsStore(NullLogger<SettingsStore>.Instance, path);
        store.Update(s => s with { Theme = ThemeChoice.Dark, Speed = 650, AllowUnverifiedSpeeds = true, SpeedLimit = 700 });

        var reloaded = new SettingsStore(NullLogger<SettingsStore>.Instance, path).Current;
        Assert.Equal(ThemeChoice.Dark, reloaded.Theme);
        Assert.Equal(650, reloaded.Speed);
        Assert.True(reloaded.AllowUnverifiedSpeeds);
        var json = File.ReadAllText(path);
        Assert.DoesNotContain("Address", json, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotMatch(@"[0-9A-F]{2}(:[0-9A-F]{2}){5}", json);
        Assert.False(File.Exists(path + ".tmp"));
    }

    [Fact]
    public void A_corrupt_file_loads_defaults()
    {
        Directory.CreateDirectory(_folder);
        var path = Path.Combine(_folder, "settings.json");
        File.WriteAllText(path, "{ not json");
        var store = new SettingsStore(NullLogger<SettingsStore>.Instance, path);
        Assert.Equal(new AppSettings().Normalised(Caps), store.Current);
    }

    [Fact]
    public void Screenshots_always_use_the_simulator()
    {
        Assert.Equal(new StartupOptions(true, "out"), StartupOptions.Parse(["--screenshots", "out"]));
        Assert.Equal(new StartupOptions(true, null), StartupOptions.Parse(["--DEMO"]));
        Assert.Equal(new StartupOptions(false, null), StartupOptions.Parse([]));
        Assert.False(StartupOptions.Parse([]).Camera); // the camera tool is heard only when asked for
        Assert.Equal(new StartupOptions(false, null, Camera: true), StartupOptions.Parse(["--camera"]));
        Assert.False(StartupOptions.Parse(["--camera", "--screenshots", "out"]).Camera);
        Assert.Equal(new StartupOptions(false, null), StartupOptions.Parse(["--screenshots"]));
    }
}
