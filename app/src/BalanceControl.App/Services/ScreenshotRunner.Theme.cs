using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Wpf.Ui.Appearance;
using Wpf.Ui.Controls;

namespace BalanceControl.App.Services;

/// <summary>
/// <c>--screenshots &lt;folder&gt; --shot theme-settings</c> (or <c>theme-windows</c>): the theme changed while the app runs, with the
/// backdrop the app really has, simulator only.
/// <list type="bullet">
/// <item><c>settings</c>: from light to dark and back by the choice on the Settings page.</item>
/// <item><c>windows</c>: the app follows Windows, and the theme is changed the way WPF UI's watcher changes it when Windows itself goes
/// from light to dark or back. The PC's own setting is not touched.</item>
/// </list>
/// After every change it writes down which colours an element inside the window gets, and a picture of the window's content.
/// </summary>
public sealed partial class ScreenshotRunner
{
    private static readonly string[] ThemeKeys =
        ["ApplicationBackgroundBrush", "CardBackgroundFillColorDefaultBrush", "TextFillColorPrimaryBrush", "ControlFillColorDefaultBrush", "Brush.Chart.Background", "Brush.SafeBackground"];

    private async Task ThemeSwitch(string how)
    {
        var window = Application.Current.MainWindow!;
        // The backdrop is the app's own here (App.xaml.cs): every other screenshot run takes none.
        var steps = new List<object>();

        async Task Step(string name, Action change)
        {
            change();
            await Settle(1500);
            steps.Add(new { step = name, theme = theme.Current.ToString(), colours = Look(window) });
            await SaveContent(window, $"{_variant}-{steps.Count}-{name}");
        }

        if (how == "windows")
        {
            await Step("follows-windows", () => settingsPage.Theme = ThemeChoice.System);
            var first = theme.Current == ApplicationTheme.Dark ? ApplicationTheme.Light : ApplicationTheme.Dark;
            var second = first == ApplicationTheme.Dark ? ApplicationTheme.Light : ApplicationTheme.Dark;
            await Step($"windows-goes-{first}".ToLowerInvariant(), () => ApplicationThemeManager.Apply(first, theme.Backdrop, updateAccent: false));
            await Step($"windows-goes-{second}".ToLowerInvariant(), () => ApplicationThemeManager.Apply(second, theme.Backdrop, updateAccent: false));
        }
        else
        {
            await Step("light", () => settingsPage.Theme = ThemeChoice.Light);
            await Step("dark", () => settingsPage.Theme = ThemeChoice.Dark);
            await Step("light-again", () => settingsPage.Theme = ThemeChoice.Light);
            await Step("dark-again", () => settingsPage.Theme = ThemeChoice.Dark);
        }

        await File.WriteAllTextAsync(Path.Combine(_folder, $"{_variant}.json"), JsonSerializer.Serialize(steps, new JsonSerializerOptions { WriteIndented = true }));

        // Held for a look from outside: the backdrop is drawn by Windows and is in no picture that the app makes of itself.
        await File.WriteAllTextAsync(Path.Combine(_folder, $"{_variant}.ready"), string.Empty);
        await Settle(6000);
    }

    /// <summary>The colours as an element deep inside the window gets them, beside the application's own; and what the first card really has.</summary>
    private static object Look(Window window)
    {
        var inside = Find<System.Windows.Controls.TextBlock>((DependencyObject)window.Content) ?? (FrameworkElement)window.Content;
        static string Colour(object? brush) => brush is SolidColorBrush solid ? solid.Color.ToString() : brush?.GetType().Name ?? "none";
        var card = Find<Border>((DependencyObject)window.Content, b => b.Background is SolidColorBrush && b.ActualWidth > 200 && b.ActualHeight > 60);
        return new
        {
            inWindow = ThemeKeys.ToDictionary(k => k, k => Colour(inside.TryFindResource(k))),
            inApplication = ThemeKeys.ToDictionary(k => k, k => Colour(Application.Current.TryFindResource(k))),
            firstCard = Colour(card?.Background),
            windowBackground = Colour(window.Background),
            dictionariesInWindow = window.Resources.MergedDictionaries.Count,
        };
    }

    private async Task SaveContent(Window window, string name)
    {
        var root = (FrameworkElement)window.Content;
        var bitmap = new RenderTargetBitmap((int)Math.Ceiling(root.ActualWidth), (int)Math.Ceiling(root.ActualHeight), 96, 96, PixelFormats.Pbgra32);
        var back = new DrawingVisual();
        using (var dc = back.RenderOpen())
        {
            // Where the backdrop would be: the application's own background colour, which is what the backdrop is tinted with.
            dc.DrawRectangle(Application.Current.TryFindResource("ApplicationBackgroundBrush") as Brush ?? Brushes.Gray, null, new Rect(0, 0, root.ActualWidth, root.ActualHeight));
        }

        bitmap.Render(back);
        bitmap.Render(root);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bitmap));
        await using var stream = File.Create(Path.Combine(_folder, $"{name}.png"));
        encoder.Save(stream);
    }
}
