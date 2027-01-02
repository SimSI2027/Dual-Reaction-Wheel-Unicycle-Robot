using System.ComponentModel;
using System.Windows;
using System.Windows.Input;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Safety;
using Wpf.Ui;

namespace BalanceControl.App.Views;

public partial class MainWindow
{
    private readonly SafetyController _safety;
    private readonly InputService _input;
    private readonly SessionService _session;
    private readonly ShellViewModel _shell;
    private readonly SettingsStore _settings;
    private readonly bool _rememberPlacement;
    private readonly TextSize _textSize;
    private double _fittedWidth;
    private bool _closingConfirmed;

    public MainWindow(
        ShellViewModel shell,
        PageProvider pages,
        Navigator navigator,
        IContentDialogService dialogs,
        SafetyController safety,
        InputService input,
        SessionService session,
        SettingsStore settings,
        StartupOptions options,
        TextSize textSize)
    {
        _textSize = textSize;
        _settings = settings;
        _rememberPlacement = options.ScreenshotFolder is null;
        _shell = shell;
        _safety = safety;
        _input = input;
        _session = session;
        DataContext = shell;
        InitializeComponent();
        Navigation.SetPageProviderService(pages);
        navigator.Attach(Navigation);
        navigator.Navigated += OnNavigated;
        dialogs.SetDialogHost(DialogHost);
        input.Attach(this);
        shell.Live.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName == nameof(LiveStatus.IsArmed))
            {
                ArmGlyph.Text = (string)FindResource(shell.Live.IsArmed ? "Glyph.Armed" : "Glyph.Disarmed");
            }
        };
        Loaded += (_, _) => Navigation.Navigate(typeof(DashboardPage));
        ContentRendered += (_, _) => NameChromeButtons(this);
        foreach (var part in new FrameworkElement[] { Navigation, RobotView, CountdownView, ConductorBar, AlertBar, StatusBar, DialogHost })
        {
            part.LayoutTransform = textSize.Transform; // the title bar stays: Windows draws in it as well
        }

        SizeChanged += (_, _) => FitText();
        textSize.Changed += (_, _) => FitText();
        if (!Controls.Motion.Enabled)
        {
            Navigation.Transition = Wpf.Ui.Animations.Transition.None; // reduce motion: pages just appear
        }

        RestorePlacement();
    }

    /// <summary>The Windows text size, as far as this window has room for it; then the pane.</summary>
    private void FitText()
    {
        var title = (double)FindResource("Size.TitleBar");
        _textSize.Apply(
            new Size(ActualWidth, Math.Max(0, ActualHeight - title)),
            new Size((double)FindResource("Size.Window.MinWidth"), (double)FindResource("Size.Window.MinHeight") - title));
        var width = ActualWidth / _textSize.Transform.ScaleX;
        FitPane(_fittedWidth, width);
        _fittedWidth = width;
    }

    /// <summary>
    /// Closes the navigation pane to icons when the window gets narrow and opens it again when it
    /// gets wide. Only on crossing the breakpoint, so the owner's own choice holds in between.
    /// </summary>
    private void FitPane(double before, double now)
    {
        var breakpoint = (double)FindResource("Size.Pane.Breakpoint");
        var wasWide = before <= 0 || before >= breakpoint;
        var isWide = now >= breakpoint;
        if (wasWide != isWide || before <= 0)
        {
            Navigation.IsPaneOpen = isWide;
        }
    }

    /// <summary>
    /// The library's caption buttons and its menu button come without a name; a screen reader
    /// would announce each only as "button".
    /// </summary>
    private static void NameChromeButtons(DependencyObject parent)
    {
        for (var i = 0; i < System.Windows.Media.VisualTreeHelper.GetChildrenCount(parent); i++)
        {
            var child = System.Windows.Media.VisualTreeHelper.GetChild(parent, i);
            if (child is Wpf.Ui.Controls.TitleBarButton caption)
            {
                System.Windows.Automation.AutomationProperties.SetName(caption, caption.ButtonType switch
                {
                    Wpf.Ui.Controls.TitleBarButtonType.Minimize => "Minimize",
                    Wpf.Ui.Controls.TitleBarButtonType.Maximize => "Maximize",
                    Wpf.Ui.Controls.TitleBarButtonType.Restore => "Restore",
                    Wpf.Ui.Controls.TitleBarButtonType.Close => "Close",
                    _ => "Help",
                });
            }
            else if (child is System.Windows.Controls.Primitives.ButtonBase { Name: "PART_ToggleButton" or "ToggleButton" or "PaneToggleButton" } toggle)
            {
                System.Windows.Automation.AutomationProperties.SetName(toggle, "Navigation menu");
                System.Windows.Automation.AutomationProperties.SetHelpText(toggle, "Opens or closes the navigation pane");
            }

            NameChromeButtons(child);
        }
    }

    /// <summary>Opens where it was closed, if that place is still on a screen.</summary>
    private void RestorePlacement()
    {
        if (!_rememberPlacement || _settings.Current.Window is not { } saved)
        {
            return;
        }

        var screen = new Rect(SystemParameters.VirtualScreenLeft, SystemParameters.VirtualScreenTop, SystemParameters.VirtualScreenWidth, SystemParameters.VirtualScreenHeight);
        var wanted = new Rect(saved.Left, saved.Top, Math.Max(MinWidth, saved.Width), Math.Max(MinHeight, saved.Height));
        var visible = Rect.Intersect(screen, wanted);
        if (visible.IsEmpty || visible.Width < MinWidth / 2 || visible.Height < MinHeight / 2)
        {
            return; // the monitor it was on is gone: open centred
        }

        WindowStartupLocation = WindowStartupLocation.Manual;
        Left = wanted.Left;
        Top = wanted.Top;
        Width = wanted.Width;
        Height = wanted.Height;
        if (saved.Maximised)
        {
            WindowState = WindowState.Maximized;
        }
    }

    private void SavePlacement()
    {
        if (!_rememberPlacement || WindowState == WindowState.Minimized)
        {
            return;
        }

        var bounds = WindowState == WindowState.Normal ? new Rect(Left, Top, Width, Height) : RestoreBounds;
        if (!bounds.IsEmpty)
        {
            _settings.Update(s => s with { Window = new WindowPlacement(bounds.Left, bounds.Top, bounds.Width, bounds.Height, WindowState == WindowState.Maximized) });
        }
    }

    /// <summary>
    /// Drive keys do not move focus while armed. Space and Esc never get here while a robot is connected, unless they
    /// may do more than stop: <see cref="InputService"/> takes them first.
    /// </summary>
    protected override void OnPreviewKeyDown(KeyEventArgs e)
    {
        var key = e.Key == Key.System ? e.SystemKey : e.Key;
        if (key is Key.Enter or Key.Back && _safety.IsArmed && e.OriginalSource is not System.Windows.Controls.Primitives.TextBoxBase && _safety.TakesEnter)
        {
            // F32: while the robot walks its safe zone Enter and Backspace mean "too close"; at the question at home Enter means "home, and straight".
            if (!e.IsRepeat)
            {
                _input.PressLargeKey(key == Key.Enter);
            }

            e.Handled = true; // never also a click on the focused button
            return;
        }

        if (_safety.IsArmed && _input.DrivePageActive && _shell.Live.HasStart && key == Key.Enter)
        {
            if (!e.IsRepeat)
            {
                _input.PressEnter();
            }

            e.Handled = true; // never also a click on the focused button
            return;
        }

        // F6: right after a run, Enter arms again from the keyboard at the robot, if the owner's setting allows it. Not while typing.
        if (!_safety.IsArmed && !e.IsRepeat && key == Key.Enter && e.OriginalSource is not System.Windows.Controls.Primitives.TextBoxBase
            && _input.PressEnterDisarmed() is { } again)
        {
            _shell.Live.ArmedAgain(again); // heard at the robot: he cannot see the screen
            e.Handled = true; // never also a click on the focused button
            return;
        }

        if (key == Key.Enter && _input.EnterDoesNothing && e.OriginalSource is DependencyObject source and not System.Windows.Controls.Primitives.TextBoxBase && !InDialog(source))
        {
            e.Handled = true; // the owner's decision, F9: Enter does nothing on a flight day, so it must not click the button that has the focus either
            return;
        }

        if (_safety.IsArmed && _input.DrivePageActive && _input.IsDriveKey(key))
        {
            e.Handled = true;
            return;
        }

        if (key == Key.Enter && e.OriginalSource is System.Windows.Controls.Primitives.ToggleButton toggle)
        {
            // Space stops the robot while connected, so Enter has to tick boxes as well as press buttons.
            KeyboardNavigation.SetAcceptsReturn(toggle, true);
        }

        base.OnPreviewKeyDown(e);
    }

    /// <summary>The arming checklist is ticked with Enter (Space stops), on a flight day too.</summary>
    private static bool InDialog(DependencyObject? at)
    {
        while (at is not null and not Wpf.Ui.Controls.ContentDialog)
        {
            at = (at is System.Windows.Media.Visual ? System.Windows.Media.VisualTreeHelper.GetParent(at) : null) ?? LogicalTreeHelper.GetParent(at);
        }

        return at is not null;
    }

    /// <summary>Closing: stop and disarm, then disconnect, then close.</summary>
    protected override async void OnClosing(CancelEventArgs e)
    {
        if (_closingConfirmed)
        {
            base.OnClosing(e);
            return;
        }

        e.Cancel = true;
        SavePlacement();
        IsEnabled = false;
        try
        {
            var stopped = await _session.ShutdownAsync().ConfigureAwait(true);
            if (!stopped)
            {
                // The robot may still be moving and the app can no longer reach it: say so before
                // the window disappears. A plain system message box works even mid-shutdown.
                System.Windows.MessageBox.Show(
                    this,
                    "The stop was not confirmed. If the robot is moving, switch it off now.",
                    "Balance Control: stop not confirmed",
                    System.Windows.MessageBoxButton.OK,
                    System.Windows.MessageBoxImage.Warning);
            }
        }
        finally
        {
            _closingConfirmed = true;
            await Dispatcher.BeginInvoke(Close);
        }
    }

    private void OnNavigated(object? sender, Type page)
    {
        var onDrive = page == typeof(DrivePage);
        _input.DrivePageActive = onDrive;
        if (!onDrive && _safety.IsArmed)
        {
            _safety.Disarm("left the Drive page");
            _shell.Live.Refresh();
        }
    }
}
