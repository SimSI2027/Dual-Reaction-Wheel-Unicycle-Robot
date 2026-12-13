using System.Windows;
using System.Windows.Input;
using System.Windows.Threading;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using CommunityToolkit.Mvvm.ComponentModel;

namespace BalanceControl.App.Services;

/// <summary>
/// Polls every input source each 25 ms and reports the combined intent to the safety core while
/// armed. Polling (not key events) avoids key-repeat delays tripping the dead-man. If this timer
/// stops (UI frozen), reports stop and the safety core sends stop after 300 ms.
/// </summary>
public sealed partial class InputService : ObservableObject, IDisposable
{
    private readonly SafetyController _safety;
    private readonly SettingsStore _settings;
    private readonly GamepadService _gamepad;
    private readonly DispatcherTimer _timer;
    private Window? _window;
    private bool _wasStopPressed;
    private bool _wasStartPressed;
    private bool _focusLostReported;

    public InputService(SafetyController safety, SettingsStore settings, GamepadService gamepad)
    {
        _safety = safety;
        _settings = settings;
        _gamepad = gamepad;
        _timer = new DispatcherTimer(DispatcherPriority.Input) { Interval = TimeSpan.FromMilliseconds(25) };
        _timer.Tick += (_, _) => Poll();
    }

    /// <summary>True while the Drive page is shown; only then do inputs drive.</summary>
    public bool DrivePageActive { get; set; }

    /// <summary>Set by the on-screen direction pad while it is pressed.</summary>
    public DriveIntent PointerIntent { get; set; }

    [ObservableProperty] public partial DriveIntent KeyboardIntent { get; set; }

    [ObservableProperty] public partial bool KeyForward { get; set; }

    [ObservableProperty] public partial bool KeyBack { get; set; }

    [ObservableProperty] public partial bool KeyLeft { get; set; }

    [ObservableProperty] public partial bool KeyRight { get; set; }

    [ObservableProperty] public partial bool GamepadConnected { get; set; }

    [ObservableProperty] public partial DriveIntent GamepadIntent { get; set; }

    /// <summary>Space and Esc are the e-stop while armed (also handled in the window's key handler).</summary>
    public static bool IsStopKey(Key key) => key is Key.Space or Key.Escape;

    public void Attach(Window window)
    {
        _window = window;
        window.Deactivated += (_, _) => ReportFocusLost();
        _timer.Start();
    }

    /// <summary>True when <paramref name="key"/> drives (arrows or the bound keys).</summary>
    public bool IsDriveKey(Key key)
    {
        var keys = _settings.Current.Keys;
        return key is Key.Up or Key.Down or Key.Left or Key.Right ||
            key == keys.Forward || key == keys.Back || key == keys.Left || key == keys.Right;
    }

    /// <summary>Start (Enter or A): only on the Drive page and while armed; the safety core decides.</summary>
    public void RequestStart(string source)
    {
        if (DrivePageActive && _safety.IsArmed)
        {
            _safety.RequestStart(source);
        }
    }

    public void Dispose() => _timer.Stop();

    private void ReportFocusLost()
    {
        if (!_focusLostReported)
        {
            _focusLostReported = true;
            _safety.OnFocusLost();
        }
    }

    private void Poll()
    {
        var active = _window?.IsActive == true;
        var keys = _settings.Current.Keys;
        KeyboardIntent = active
            ? DriveIntent.From(
                Keyboard.IsKeyDown(Key.Up) || Keyboard.IsKeyDown(keys.Forward),
                Keyboard.IsKeyDown(Key.Down) || Keyboard.IsKeyDown(keys.Back),
                Keyboard.IsKeyDown(Key.Left) || Keyboard.IsKeyDown(keys.Left),
                Keyboard.IsKeyDown(Key.Right) || Keyboard.IsKeyDown(keys.Right))
            : DriveIntent.None;
        KeyForward = active && (Keyboard.IsKeyDown(Key.Up) || Keyboard.IsKeyDown(keys.Forward));
        KeyBack = active && (Keyboard.IsKeyDown(Key.Down) || Keyboard.IsKeyDown(keys.Back));
        KeyLeft = active && (Keyboard.IsKeyDown(Key.Left) || Keyboard.IsKeyDown(keys.Left));
        KeyRight = active && (Keyboard.IsKeyDown(Key.Right) || Keyboard.IsKeyDown(keys.Right));

        var pad = _gamepad.Poll();
        GamepadConnected = pad.Connected;
        GamepadIntent = pad.Intent;
        if (pad.StopPressed && !_wasStopPressed && active)
        {
            _safety.EmergencyStop("controller B button");
        }

        _wasStopPressed = pad.StopPressed;
        var start = pad.StartPressed && !_wasStartPressed;
        _wasStartPressed = pad.StartPressed;

        if (!active)
        {
            ReportFocusLost();
            return;
        }

        _focusLostReported = false;
        if (!DrivePageActive || !_safety.IsArmed)
        {
            return;
        }

        _safety.ReportInput(KeyboardIntent.Combine(PointerIntent).Combine(pad.Intent));
        if (start && !pad.StopPressed)
        {
            RequestStart("controller A button");
        }
    }
}
