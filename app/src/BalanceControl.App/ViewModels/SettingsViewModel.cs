using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Windows.Input;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

public sealed partial class KeyBindingRow(string action, string fixedKey, Key key, Action<Key> apply) : ObservableObject
{
    public string Action { get; } = action;

    public string FixedKey { get; } = fixedKey;

    [ObservableProperty] public partial Key Key { get; set; } = key;

    [ObservableProperty] public partial bool IsCapturing { get; set; }

    public string KeyText => IsCapturing ? "Press a key" : DriveViewModel.KeyName(Key);

    partial void OnKeyChanged(Key value) => OnPropertyChanged(nameof(KeyText));

    partial void OnIsCapturingChanged(bool value) => OnPropertyChanged(nameof(KeyText));

    public void Apply(Key key) => apply(key);

    public override string ToString() => $"{Action}: {KeyText}";
}

public sealed partial class SettingsViewModel : ObservableObject
{
    private readonly SettingsStore _settings;
    private readonly ThemeController _theme;
    private readonly SessionService _session;
    private bool _loading;

    private readonly CueSound _sound;
    private readonly EndBeep _beep;

    public SettingsViewModel(SettingsStore settings, ThemeController theme, SessionService session, LiveStatus live, CueSound sound, EndBeep beep)
    {
        _sound = sound;
        _beep = beep;
        _settings = settings;
        _theme = theme;
        _session = session;
        Live = live;
        var caps = DeviceProfiles.Default.Caps;
        SpeedLimitMinimum = caps.MinSelectableSpeed / 100.0;
        SpeedLimitMaximum = caps.MaxSpeed / 100.0;
        SpeedStep = caps.SpeedStep / 100.0;
        CapsText = string.Create(CultureInfo.CurrentCulture, $"Hard limits, fixed in the app: speed {DriveCommand.FormatValue(caps.MaxSpeed)}, steering {DriveCommand.FormatValue(caps.MaxSteering)}.");
        Keys =
        [
            new("Forward", "↑", settings.Current.Keys.Forward, k => Rebind(b => b with { Forward = k })),
            new("Back", "↓", settings.Current.Keys.Back, k => Rebind(b => b with { Back = k })),
            new("Steer left", "←", settings.Current.Keys.Left, k => Rebind(b => b with { Left = k })),
            new("Steer right", "→", settings.Current.Keys.Right, k => Rebind(b => b with { Right = k })),
        ];
        settings.Changed += (_, _) => Load();
        Load();
    }

    public LiveStatus Live { get; }

    public IReadOnlyList<KeyBindingRow> Keys { get; }

    public double SpeedLimitMinimum { get; }

    public double SpeedLimitMaximum { get; }

    public double SpeedStep { get; }

    public string CapsText { get; }

    public string Version => AppInfo.Version;

    public string Copyright => AppInfo.Copyright;

    public string LogFolder => AppPaths.LogFolderDisplay;

    public string SettingsFile => AppPaths.SettingsFileDisplay;

    [ObservableProperty] public partial ThemeChoice Theme { get; set; }

    [ObservableProperty] public partial bool SceneFromBehind { get; set; }

    [ObservableProperty] public partial bool AllowUnverifiedSpeeds { get; set; }

    [ObservableProperty] public partial double SpeedLimit { get; set; }

    [ObservableProperty] public partial bool DemoMode { get; set; }

    /// <summary>The "release now" tone and the runaway warning.</summary>
    [ObservableProperty] public partial bool CueSoundOn { get; set; }

    /// <summary>Experimental: the extra pages and commands of the open firmware 2.x.</summary>
    [ObservableProperty] public partial bool OpenFirmware { get; set; }

    partial void OnOpenFirmwareChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { OpenFirmware = value });
        }
    }

    /// <summary>Experimental: the open firmware's fast data over Bluetooth while armed.</summary>
    [ObservableProperty] public partial bool FastData { get; set; }

    partial void OnFastDataChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { FastData = value });
        }
    }

    /// <summary>Experimental: the fast data 50 times a second instead of 25.</summary>
    [ObservableProperty] public partial bool FastDataFull { get; set; }

    partial void OnFastDataFullChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { FastDataFull = value });
        }
    }

    /// <summary>Experimental: hands-on tests led by voice.</summary>
    [ObservableProperty] public partial bool TestConductor { get; set; }

    partial void OnTestConductorChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { TestConductor = value });
        }
    }

    /// <summary>Experimental: the start by itself is counted down.</summary>
    [ObservableProperty] public partial bool CountdownStart { get; set; }

    partial void OnCountdownStartChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { CountdownStart = value });
        }
    }

    /// <summary>Experimental: Enter arms again right after a run, from the keyboard at the robot.</summary>
    [ObservableProperty] public partial bool RunAgain { get; set; }

    partial void OnRunAgainChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { RunAgain = value });
        }
    }

    /// <summary>Experimental: the stricter limits for an operator who is alone.</summary>
    [ObservableProperty] public partial bool BenchDay { get; set; }

    partial void OnBenchDayChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { BenchDay = value });
        }
    }

    partial void OnCueSoundOnChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { CueSound = value });
        }
    }

    [RelayCommand]
    private void TestSound() => _sound.PlayRelease();

    /// <summary>The countdown, the end tone and the stop sound, as a run plays them: to hear from where one will stand.</summary>
    [RelayCommand]
    private Task TestEndBeep() => _beep.PlayAllAsync();

    [ObservableProperty] public partial string? KeyMessage { get; set; }

    [ObservableProperty] public partial KeyBindingRow? Capturing { get; set; }

    partial void OnThemeChanged(ThemeChoice value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { Theme = value });
            _theme.Apply(value);
        }
    }

    partial void OnSceneFromBehindChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { SceneFromBehind = value });
        }
    }

    partial void OnAllowUnverifiedSpeedsChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { AllowUnverifiedSpeeds = value });
        }
    }

    partial void OnSpeedLimitChanged(double value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { SpeedLimit = (int)Math.Round(value * 100) });
        }
    }

    partial void OnDemoModeChanged(bool value)
    {
        if (!_loading)
        {
            _ = _session.SetDemoModeAsync(value);
        }
    }

    [RelayCommand]
    private void StartCapture(KeyBindingRow? row)
    {
        foreach (var r in Keys)
        {
            r.IsCapturing = ReferenceEquals(r, row);
        }

        Capturing = row;
        KeyMessage = row is null ? null : $"Press the key for {row.Action.ToLowerInvariant()}. Esc cancels.";
    }

    /// <summary>Called by the page with the next key pressed while capturing. True if handled.</summary>
    public bool TryCapture(Key key)
    {
        if (Capturing is not { } row)
        {
            return false;
        }

        row.IsCapturing = false;
        Capturing = null;
        if (key == System.Windows.Input.Key.Escape)
        {
            KeyMessage = null;
            return true;
        }

        if (KeyBindings.Reserved.Contains(key))
        {
            KeyMessage = $"{DriveViewModel.KeyName(key)} cannot be used: it is reserved for stopping or navigation.";
            return true;
        }

        row.Apply(key);
        return true;
    }

    [RelayCommand]
    private void ResetKeys()
    {
        _settings.Update(s => s with { Keys = KeyBindings.Default });
        KeyMessage = "Keys reset to W A S D.";
    }

    [RelayCommand]
    private static void OpenLogFolder()
    {
        Directory.CreateDirectory(AppPaths.LogFolder);
        Process.Start(new ProcessStartInfo(AppPaths.LogFolder) { UseShellExecute = true });
    }

    [RelayCommand]
    private static void OpenNotices() =>
        Process.Start(new ProcessStartInfo(Notices.Save(Path.GetDirectoryName(AppPaths.LogFolder)!)) { UseShellExecute = true });

    private void Rebind(Func<KeyBindings, KeyBindings> change)
    {
        var next = change(_settings.Current.Keys);
        if (!next.IsValid)
        {
            KeyMessage = "That key is already used for another direction.";
            return;
        }

        _settings.Update(s => s with { Keys = next });
        KeyMessage = "Saved.";
    }

    private void Load()
    {
        _loading = true;
        var s = _settings.Current;
        CueSoundOn = s.CueSound;
        OpenFirmware = s.OpenFirmware;
        FastData = s.FastData;
        FastDataFull = s.FastDataFull;
        TestConductor = s.TestConductor;
        CountdownStart = s.CountdownStart;
        BenchDay = s.BenchDay;
        RunAgain = s.RunAgain;
        Theme = s.Theme;
        SceneFromBehind = s.SceneFromBehind;
        AllowUnverifiedSpeeds = s.AllowUnverifiedSpeeds;
        SpeedLimit = s.SpeedLimit / 100.0;
        DemoMode = _session.DemoMode;
        Keys[0].Key = s.Keys.Forward;
        Keys[1].Key = s.Keys.Back;
        Keys[2].Key = s.Keys.Left;
        Keys[3].Key = s.Keys.Right;
        _loading = false;
    }
}
