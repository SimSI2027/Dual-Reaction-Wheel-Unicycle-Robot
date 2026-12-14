using System.Windows;
using System.Windows.Media;
using System.Windows.Threading;
using Microsoft.Extensions.Logging;
using Windows.UI.ViewManagement;

namespace BalanceControl.App.Services;

/// <summary>
/// Follows Windows Settings &gt; Accessibility &gt; Text size. Everything below the title bar grows together, as far as
/// the window has room: the layout keeps at least its smallest size, so STOP and the alerts are never cut off.
/// </summary>
public sealed class TextSize : IDisposable
{
    public const double Largest = 2.25; // the end of the Windows slider

    private readonly Dispatcher _dispatcher = Dispatcher.CurrentDispatcher;
    private readonly UISettings? _windows;

    public TextSize(ILogger<TextSize> logger)
    {
        try
        {
            _windows = new UISettings();
            Wanted = Math.Clamp(_windows.TextScaleFactor, 1.0, Largest);
            _windows.TextScaleFactorChanged += OnChanged;
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "The Windows text size could not be read");
        }
    }

    /// <summary>Windows changed it while the app is open.</summary>
    public event EventHandler? Changed;

    /// <summary>1.0 to 2.25, as set in Windows (or by a screenshot run).</summary>
    public double Wanted { get; private set; } = 1.0;

    /// <summary>Shared by every part of the window that grows.</summary>
    public ScaleTransform Transform { get; } = new(1.0, 1.0);

    /// <summary>What fits: the wanted size, or less in a window that is too small for it.</summary>
    public static double Fit(double wanted, Size available, Size smallest) =>
        Math.Clamp(Math.Min(wanted, Math.Min(available.Width / smallest.Width, available.Height / smallest.Height)), 1.0, Largest);

    public void Apply(Size available, Size smallest)
    {
        var scale = Fit(Wanted, available, smallest);
        Transform.ScaleX = scale;
        Transform.ScaleY = scale;
    }

    /// <summary>Also used by screenshot runs, which show every size.</summary>
    public void Use(double wanted)
    {
        Wanted = Math.Clamp(wanted, 1.0, Largest);
        Changed?.Invoke(this, EventArgs.Empty);
    }

    public void Dispose()
    {
        if (_windows is not null)
        {
            _windows.TextScaleFactorChanged -= OnChanged;
        }
    }

    private void OnChanged(UISettings sender, object args)
    {
        var wanted = sender.TextScaleFactor;
        _dispatcher.BeginInvoke(() => Use(wanted));
    }
}
