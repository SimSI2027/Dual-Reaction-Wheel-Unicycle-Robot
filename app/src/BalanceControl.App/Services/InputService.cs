using System.Windows;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Threading;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using CommunityToolkit.Mvvm.ComponentModel;

namespace BalanceControl.App.Services;

/// <summary>
/// Polls every input source each 25 ms and reports the combined intent to the safety core while
/// armed. Polling (not key events) avoids key-repeat delays tripping the dead-man, and makes key
/// repeat irrelevant: a held key is one press. If this timer stops (UI frozen), reports stop and
/// the safety core sends stop after 300 ms.
/// <para>
/// Between the keys and the safety core sits an <see cref="IntentShaper"/>: a release counts at once, a
/// press after 40 ms (so a diagonal arrives as one direction), the opposite direction after a short
/// pause. It can only delay a movement or leave it out.
/// </para>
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
    private long? _cameToFrontAt;
    private long _disarmedKeysUntil;
    private readonly IntentShaper _shaper = new(TimeProvider.System);
    private long _noteUntil;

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

    /// <summary>A direction is pressed on the Drive page while disarmed, or was a moment ago: the page says why nothing happens.</summary>
    [ObservableProperty] public partial bool DisarmedKeys { get; set; }

    [ObservableProperty] public partial bool GamepadConnected { get; set; }

    [ObservableProperty] public partial DriveIntent GamepadIntent { get; set; }

    /// <summary>Why the direction that is pressed does nothing right now; null when it is on its way (or nothing is pressed).</summary>
    [ObservableProperty] public partial string? IgnoredNote { get; set; }

    /// <summary>Space and Esc are the e-stop at all times while connected (owner's decision, docs/development/decisions.md 30).</summary>
    public static bool IsStopKey(Key key) => key is Key.Space or Key.Escape;

    /// <summary>
    /// Space or Esc: emergency stop while a robot is connected, armed or not, once per press. Returns true when the
    /// press must do nothing else. Armed, that is always so. Disarmed, Space never presses the focused button as well,
    /// but Esc still closes a dialog, and <paramref name="passOn"/> (typing, Alt+Space) keeps its normal effect.
    /// One exception (owner, F6, 2026-12-23): a space <paramref name="typing"/> into a text box while disarmed is a space and nothing else, as
    /// long as nothing shows the robot balancing. The approval sentence has spaces in it, and each one was logged as an emergency stop.
    /// </summary>
    public bool HandleStopKey(Key key, bool isRepeat, bool passOn, bool typing = false)
    {
        if (!IsStopKey(key) || _safety.Status is not { } status || !(status.IsConnected || status.IsArmed))
        {
            return false;
        }

        if (typing && key == Key.Space && status is { IsArmed: false, IsRunning: false, LooksActive: false })
        {
            return false;
        }

        if (!isRepeat)
        {
            _safety.EmergencyStop(StopSource(key), space: key == Key.Space);
        }

        return status.IsArmed || (key == Key.Space && !passOn);
    }

    /// <summary>
    /// Names the key, and says so when the window had only just come to the front: such a press may have been meant for another
    /// program (that happened on 2026-12-14, when a script pulled the app to the front). It stops all the same.
    /// </summary>
    private string StopSource(Key key)
    {
        var name = key == Key.Space ? "Space key" : "Esc key";
        return _cameToFrontAt is { } at && Environment.TickCount64 - at is >= 0 and < 5000 and var ms
            ? string.Create(System.Globalization.CultureInfo.InvariantCulture, $"{name}, {ms / 1000.0:0.0} s after the window came to the front")
            : name;
    }

    public void Attach(Window window)
    {
        _window = window;
        window.Activated += (_, _) => _cameToFrontAt = Environment.TickCount64;

        // Before anything in any window of the app, so that a dialog or an open list cannot take the key.
        EventManager.RegisterClassHandler(typeof(Window), Keyboard.PreviewKeyDownEvent, new KeyEventHandler(OnAnyKeyDown));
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

    /// <summary>
    /// Enter on the Drive page while armed: begins the countdown when the next start is counted down, otherwise it is Start.
    /// On a flight day it does nothing (the owner's decision, F9, 2026-12-24): a flight starts by itself.
    /// </summary>
    public void PressEnter()
    {
        if (DrivePageActive && _safety.Status is { IsArmed: true, FlightDay: false } status)
        {
            if (status.Countdown)
            {
                _safety.BeginCountdown(CountdownPress.EnterKey);
            }
            else
            {
                _safety.RequestStart("Enter key");
            }
        }
    }

    /// <summary>
    /// Enter or Backspace while a flight pattern has a use for them (the owner's order F32 and its change, 2027-01-01): while the robot walks its safe zone
    /// both mean "too close" ("One large key"); at the question "Am I home and straight?" Enter means "true". True: the key was taken.
    /// </summary>
    public bool PressLargeKey(bool enter)
    {
        if (!DrivePageActive || !_safety.TakesEnter)
        {
            return false;
        }

        return _safety.TooClose(enter ? "Enter key" : "Backspace key") || (enter && _safety.ConfirmHome("Enter key"));
    }

    /// <summary>
    /// Enter on the Drive page while disarmed: arms again right after a run, if the owner's setting allows it and the safety core agrees (F6).
    /// Null: the key was not taken, and Enter does what it always does.
    /// </summary>
    public ArmResult? PressEnterDisarmed()
    {
        if (!DrivePageActive || _safety.Status is not { IsArmed: false, CanArmAgain: true, FlightDay: false })
        {
            return null; // also on a flight day (the owner's decision, F9): on flight 2 Enter armed a run by hand, and "Fly the day" then did nothing
        }

        return _safety.ArmAgain("Enter key");
    }

    /// <summary>
    /// Whether Enter must be swallowed: on the Drive page of a flight day, the robot not armed. "Fly the day" keeps the keyboard's focus and becomes
    /// "End the flight"; Enter between two runs pressed it and ended the flight (seen in the rehearsal of 2026-12-25).
    /// </summary>
    public bool EnterDoesNothing => DrivePageActive && _safety.Status is { IsArmed: false, FlightDay: true };

    /// <summary>Start (Enter or A): only on the Drive page and while armed; the safety core decides.</summary>
    public void RequestStart(string source)
    {
        if (DrivePageActive && _safety.Status is { IsArmed: true } status && !(status.FlightDay && source.StartsWith("Enter", StringComparison.Ordinal)))
        {
            _safety.RequestStart(source);
        }
    }

    public void Dispose() => _timer.Stop();

    private void OnAnyKeyDown(object sender, KeyEventArgs e)
    {
        var key = e.Key switch
        {
            Key.System => e.SystemKey,
            Key.ImeProcessed => e.ImeProcessedKey,
            _ => e.Key,
        };
        if (HandleStopKey(key, e.IsRepeat, passOn: e.Key == Key.System || e.OriginalSource is TextBoxBase, typing: e.OriginalSource is TextBoxBase))
        {
            e.Handled = true;
        }
    }

    private const int StopHotKey = 0x5350;
    private bool _hotKey;
    private bool _spaceSeen;

    /// <summary>Whether Space is down, or was since the last look, in whatever window. The tests put their own key here.</summary>
    internal Func<bool> SpaceDown { get; set; } = () => GetAsyncKeyState(0x20) != 0;

    private System.Windows.Interop.HwndSource? _source;

    /// <summary>The key's state for the whole PC: down now (top bit), or pressed since it was last asked (lowest bit).</summary>
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    private static extern short GetAsyncKeyState(int key);

    [System.Runtime.InteropServices.DllImport("user32.dll", SetLastError = true)]
    [return: System.Runtime.InteropServices.MarshalAs(System.Runtime.InteropServices.UnmanagedType.Bool)]
    private static extern bool RegisterHotKey(IntPtr window, int id, uint modifiers, uint key);

    [System.Runtime.InteropServices.DllImport("user32.dll", SetLastError = true)]
    [return: System.Runtime.InteropServices.MarshalAs(System.Runtime.InteropServices.UnmanagedType.Bool)]
    private static extern bool UnregisterHotKey(IntPtr window, int id);

    /// <summary>
    /// The owner's order F8 (2026-12-24): losing the window's focus must not end a flight, and Space stops it, always. While a flight that runs
    /// itself is on and the window is not in front, Space is taken from the whole PC (a hot key of Windows) and is the emergency stop; the
    /// window's loop tells the safety controller that it is alive, so that a frozen app still ends the run. In front again, the key is the
    /// window's own as ever. Without a flight nothing here does anything.
    /// The owner's decision F9 (2026-12-24): only while the robot is armed, running or seen balancing. Between two runs, with the robot not
    /// armed, the key is left to whatever window he types in, and it does not end the flight.
    /// </summary>
    internal void WatchFlight(bool active)
    {
        var flight = _safety.Status is { FlightOn: true } and ({ IsArmed: true } or { IsRunning: true } or { LooksActive: true });
        var want = flight && !active;
        if (want != _hotKey && _window is not null)
        {
            var handle = new System.Windows.Interop.WindowInteropHelper(_window).Handle;
            if (handle != IntPtr.Zero)
            {
                if (_source is null)
                {
                    _source = System.Windows.Interop.HwndSource.FromHwnd(handle);
                    _source?.AddHook(OnWindowMessage);
                }

                if (want)
                {
                    _hotKey = RegisterHotKey(handle, StopHotKey, 0x4000, 0x20); // no repeat; Space
                }
                else
                {
                    UnregisterHotKey(handle, StopHotKey);
                    _hotKey = false;
                }
            }
        }

        // Windows gives a hot key to one program only: if another has Space, or a key like Shift is held with it, the message never comes. So the
        // key itself is looked at as well, on every pass (asking also clears "pressed since", so a space typed before does not count later).
        var space = SpaceDown();
        if (want && space && !_spaceSeen && _safety.Status is { FlightOn: true })
        {
            _safety.EmergencyStop("Space key, seen with the window not in front", space: true);
        }

        _spaceSeen = space;
        if (want && _safety.Status is { IsArmed: true })
        {
            _safety.ReportAlive();
        }
    }

    private IntPtr OnWindowMessage(IntPtr window, int message, IntPtr wParam, IntPtr lParam, ref bool handled)
    {
        if (message == 0x0312 && wParam.ToInt32() == StopHotKey) // WM_HOTKEY
        {
            _safety.EmergencyStop("Space key, the window not in front", space: true);
            handled = true;
        }

        return IntPtr.Zero;
    }

    private void ReportFocusLost()
    {
        if (!_focusLostReported)
        {
            _focusLostReported = true;
            _safety.OnFocusLost();
        }
    }

    private void NoteDisarmedKeys(DriveIntent pressed)
    {
        var now = Environment.TickCount64;
        if (_safety.IsArmed || !DrivePageActive)
        {
            _disarmedKeysUntil = 0;
        }
        else if (!pressed.IsNeutral && Keyboard.FocusedElement is not (TextBoxBase or RangeBase or Selector))
        {
            _disarmedKeysUntil = now + 4000; // long enough to read
        }

        DisarmedKeys = now < _disarmedKeysUntil;
    }

    /// <summary>A reason stays long enough to be read after the key was let go.</summary>
    private void ShowNote(string? note)
    {
        var now = Environment.TickCount64;
        if (note is not null)
        {
            IgnoredNote = note;
            _noteUntil = now + 1500;
        }
        else if (now >= _noteUntil)
        {
            IgnoredNote = null;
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
        NoteDisarmedKeys(KeyboardIntent.Combine(pad.Intent));

        WatchFlight(active);
        if (!active)
        {
            _shaper.Reset();
            ShowNote(null);
            ReportFocusLost();
            return;
        }

        _focusLostReported = false;
        var pressed = KeyboardIntent.Combine(PointerIntent).Combine(pad.Intent);
        var opposite = (KeyForward && KeyBack) || (KeyLeft && KeyRight)
            || (pressed.Drive == 0 && (KeyboardIntent.Drive != 0 || PointerIntent.Drive != 0 || pad.Intent.Drive != 0))
            || (pressed.Turn == 0 && (KeyboardIntent.Turn != 0 || PointerIntent.Turn != 0 || pad.Intent.Turn != 0));
        var driving = DrivePageActive && _safety.IsArmed;
        var shaped = driving ? _shaper.Update(pressed) : DriveIntent.None;
        // Disarmed, the hint bar's own rule decides (not while typing or moving a slider with the arrows).
        ShowNote(_safety.IsArmed || DisarmedKeys
            ? InputFeedback.WhyIgnored(_safety.Status, pressed, opposite, driving && _shaper.Reversing, DrivePageActive)
            : null);
        if (!driving)
        {
            _shaper.Reset();
            if (_safety.Status is { FlightOn: true, IsArmed: true })
            {
                _safety.ReportAlive(); // the Drive page was left in a flight: nothing is held, and the flight goes on
            }

            return;
        }

        _safety.ReportInput(shaped);
        if (start && !pad.StopPressed)
        {
            RequestStart("controller A button");
        }
    }
}
