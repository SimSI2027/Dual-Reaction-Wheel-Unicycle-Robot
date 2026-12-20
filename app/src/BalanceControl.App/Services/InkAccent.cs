using System.Windows;
using System.Windows.Media;
using Wpf.Ui.Appearance;

namespace BalanceControl.App.Services;

/// <summary>
/// Controls are drawn in ink, not in the Windows accent colour (docs/design/BRAND.md, owner question D2): colour then
/// always means an axis or a state. A red accent would look like a stop, a blue one like the sideways axis.
/// </summary>
public static class InkAccent
{
    /// <summary>The share of the ink in a filled control: at rest, under the pointer, pressed.</summary>
    private static readonly (string Key, double Opacity)[] Fills =
    [
        ("AccentFillColorDefault", 1.0),
        ("AccentFillColorSecondary", 0.9),
        ("AccentFillColorTertiary", 0.8),
    ];

    private static readonly string[] Texts = ["AccentTextFillColorPrimary", "AccentTextFillColorSecondary", "AccentTextFillColorTertiary"];

    /// <summary>Every resource of the control library that would otherwise carry the accent, with its value.</summary>
    public static IReadOnlyDictionary<string, object> Resources(Color ink, Color onInk)
    {
        var all = new Dictionary<string, object>();
        foreach (var (key, opacity) in Fills)
        {
            all[key] = Color.FromArgb((byte)Math.Round(255 * opacity), ink.R, ink.G, ink.B);
            all[key + "Brush"] = Frozen(ink, opacity);
        }

        foreach (var key in Texts)
        {
            all[key + "Brush"] = Frozen(ink);
        }

        foreach (var key in new[] { "SystemAccentColor", "SystemAccentColorPrimary", "SystemAccentColorSecondary", "SystemAccentColorTertiary" })
        {
            all[key] = ink;
            all[key + "Brush"] = Frozen(ink);
        }

        all["SystemAccentBrush"] = Frozen(ink);
        all["AccentFillColorSelectedTextBackgroundBrush"] = Frozen(ink);
        foreach (var key in new[] { "TextOnAccentFillColorPrimary", "TextOnAccentFillColorSecondary", "TextOnAccentFillColorSelectedText" })
        {
            all[key] = onInk;
            all[key + "Brush"] = Frozen(onInk);
        }

        return all;
    }

    /// <summary>Takes the ink of the theme in use. After the theme's own colours are in place, before the window copies them.</summary>
    public static void Apply(ResourceDictionary resources)
    {
        if (resources["Brush.Ink"] is not SolidColorBrush ink || resources["Brush.OnInk"] is not SolidColorBrush onInk)
        {
            return;
        }

        ApplicationAccentColorManager.Apply(ink.Color, ink.Color, ink.Color, ink.Color);
        foreach (var (key, value) in Resources(ink.Color, onInk.Color))
        {
            resources[key] = value;
        }
    }

    /// <summary>Before a contrast theme: its controls take the system's colours, so nothing of the ink may stay behind.</summary>
    public static void Remove(ResourceDictionary resources)
    {
        foreach (var key in Resources(default, default).Keys)
        {
            resources.Remove(key);
        }
    }

    private static SolidColorBrush Frozen(Color colour, double opacity = 1)
    {
        var brush = new SolidColorBrush(colour) { Opacity = opacity };
        brush.Freeze();
        return brush;
    }
}
