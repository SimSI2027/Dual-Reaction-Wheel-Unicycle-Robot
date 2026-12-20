using System.Windows;
using System.Windows.Threading;
using Microsoft.Extensions.Logging;
using Microsoft.Win32;
using Wpf.Ui.Appearance;
using Wpf.Ui.Controls;

namespace BalanceControl.App.Services;

/// <summary>
/// Applies System, Light or Dark (and high contrast whenever Windows uses it) to WPF UI and swaps
/// the app's semantic colour dictionary to match. Controls take the theme's ink (<see cref="InkAccent"/>), never the
/// Windows accent colour; a contrast theme keeps its own.
/// </summary>
public sealed class ThemeController
{
    private const string SemanticPrefix = "Resources/Colors.";

    /// <summary>Windows changes the system colours in several steps; wait until they have settled.</summary>
    private static readonly TimeSpan ColoursSettle = TimeSpan.FromMilliseconds(700);

    private readonly ILogger<ThemeController> _logger;
    private Window? _window;
    private ThemeChoice _choice;
    private bool _watching;
    private bool _wasHighContrast = SystemParameters.HighContrast;
    private readonly DispatcherTimer _recolour;

    public ThemeController(ILogger<ThemeController> logger)
    {
        _logger = logger;
        ApplicationThemeManager.Changed += (theme, _) => UseSemantic(theme);
        SystemParameters.StaticPropertyChanged += (_, e) =>
        {
            if (e.PropertyName == nameof(SystemParameters.HighContrast))
            {
                Apply(_choice);
                Recolour();
            }
        };

        // Switching a contrast theme on, off or to another one while the app is open: the colours
        // read during the switch are a mix of old and new, so everything is applied again after it.
        _recolour = new DispatcherTimer(DispatcherPriority.Normal) { Interval = ColoursSettle };
        _recolour.Tick += (_, _) =>
        {
            _recolour.Stop();
            _wasHighContrast = SystemParameters.HighContrast;
            Apply(_choice, reload: true);
        };
        SystemEvents.UserPreferenceChanged += (_, e) =>
        {
            if (e.Category is UserPreferenceCategory.Color or UserPreferenceCategory.Accessibility or UserPreferenceCategory.VisualStyle)
            {
                _recolour.Dispatcher.BeginInvoke(() =>
                {
                    if (SystemParameters.HighContrast || _wasHighContrast)
                    {
                        Recolour();
                    }
                });
            }
        };
    }

    private void Recolour()
    {
        _recolour.Stop();
        _recolour.Start();
    }

    /// <summary>
    /// Screenshots only: use the high contrast resources although Windows is not in high contrast
    /// mode. The system colours are then the normal ones, so this shows the mapping (every colour
    /// from the system palette, meaning carried by text and icons), not a real contrast theme.
    /// </summary>
    public bool ForceHighContrast { get; set; }

    /// <summary>Mica normally; none for screenshots (Mica is drawn by the compositor).</summary>
    public WindowBackdropType Backdrop { get; set; } = WindowBackdropType.Mica;

    public ApplicationTheme Current => ApplicationThemeManager.GetAppTheme();

    public void Attach(Window window)
    {
        _window = window;
        if (!window.IsLoaded)
        {
            window.Loaded += (_, _) => Apply(_choice);
        }
    }

    public void Apply(ThemeChoice choice) => Apply(choice, reload: false);

    private void Apply(ThemeChoice choice, bool reload)
    {
        _choice = choice;
        var loaded = _window is { IsLoaded: true };
        if (_watching && loaded)
        {
            SystemThemeWatcher.UnWatch(_window!);
            _watching = false;
        }

        ApplicationTheme theme;
        if (SystemParameters.HighContrast || ForceHighContrast)
        {
            theme = ApplicationTheme.HighContrast;
        }
        else if (choice == ThemeChoice.System)
        {
            theme = ApplicationThemeManager.GetSystemTheme() == SystemTheme.Dark ? ApplicationTheme.Dark : ApplicationTheme.Light;
            if (loaded && Backdrop != WindowBackdropType.None)
            {
                SystemThemeWatcher.Watch(_window!, Backdrop, updateAccents: false); // controls are in ink (InkAccent)
                _watching = true;
            }
        }
        else
        {
            theme = choice == ThemeChoice.Dark ? ApplicationTheme.Dark : ApplicationTheme.Light;
        }

        // Contrast themes get a plain background. Leaving one puts the backdrop on afresh: it is
        // otherwise drawn with the colours of the theme that just went away.
        var backdrop = theme == ApplicationTheme.HighContrast ? WindowBackdropType.None : Backdrop;
        if (loaded && reload && _window is FluentWindow stale)
        {
            stale.WindowBackdropType = WindowBackdropType.None;
        }

        // A contrast theme keeps the colours Windows gives its controls; the ink of the theme before it goes first.
        var contrast = theme == ApplicationTheme.HighContrast;
        if (contrast)
        {
            InkAccent.Remove(Application.Current.Resources);
        }

        ApplicationThemeManager.Apply(theme, backdrop, updateAccent: contrast);
        UseSemantic(theme, reload);
        if (loaded)
        {
            ApplicationThemeManager.Apply(_window!); // copies the app's dictionaries: after the swap
        }

        // Also before the window is shown: changing it while the window loads throws inside WPF
        // (seen in screenshot mode; a start with a contrast theme on takes the same path).
        if (_window is FluentWindow window)
        {
            window.WindowBackdropType = backdrop;
        }

        _logger.LogInformation("Theme {Choice} → {Theme}", choice, theme);
    }

    private static void UseSemantic(ApplicationTheme theme, bool reload = false)
    {
        var name = theme switch
        {
            ApplicationTheme.Dark => "Dark",
            ApplicationTheme.HighContrast => "HighContrast",
            _ => "Light",
        };
        var dictionaries = Application.Current.Resources.MergedDictionaries;
        var current = dictionaries.FirstOrDefault(d => d.Source?.OriginalString.Contains(SemanticPrefix, StringComparison.Ordinal) == true);
        var wanted = new Uri($"pack://application:,,,/BalanceControl;component/{SemanticPrefix}{name}.xaml", UriKind.Absolute);
        if (current?.Source == wanted && !reload)
        {
            UseInk(theme);
            return;
        }

        var replacement = new ResourceDictionary { Source = wanted };
        if (current is null)
        {
            dictionaries.Add(replacement);
        }
        else
        {
            dictionaries[dictionaries.IndexOf(current)] = replacement;
        }

        UseInk(theme);
    }

    private static void UseInk(ApplicationTheme theme)
    {
        if (theme != ApplicationTheme.HighContrast)
        {
            InkAccent.Apply(Application.Current.Resources);
        }
    }
}
