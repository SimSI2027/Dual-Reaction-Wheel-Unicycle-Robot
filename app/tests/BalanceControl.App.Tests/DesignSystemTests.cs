using System.Text.RegularExpressions;
using System.Windows.Media;
using System.Xml.Linq;

namespace BalanceControl.App.Tests;

/// <summary>The design system holds together: tokens instead of numbers, complete themes, real glyphs, readable colours.</summary>
public sealed partial class DesignSystemTests
{
    private static readonly XNamespace X = "http://schemas.microsoft.com/winfx/2006/xaml";

    [Fact]
    public void Views_use_tokens_not_numbers()
    {
        var offenders = new List<string>();
        foreach (var file in Sources.Files("*.xaml").Where(f => !Sources.Relative(f).StartsWith("Resources/", StringComparison.Ordinal)))
        {
            foreach (Match m in LayoutNumber().Matches(File.ReadAllText(file)))
            {
                var value = m.Groups["value"].Value;
                if (value is not "0" && !StarSize().IsMatch(value))
                {
                    offenders.Add($"{Sources.Relative(file)}: {m.Value}");
                }
            }
        }

        Assert.Empty(offenders);
    }

    /// <summary>
    /// Found with a real contrast theme switched on while the app was open: the system colours were
    /// read once, in the middle of the switch, and the status bar, key caps and menu went blank.
    /// </summary>
    [Fact]
    public void A_contrast_theme_switched_on_while_the_app_is_open_is_read_again_once_settled()
    {
        var theme = Sources.Read("Services/ThemeController.cs");
        Assert.Contains("SystemEvents.UserPreferenceChanged +=", theme, StringComparison.Ordinal);
        Assert.Contains("Apply(_choice, reload: true)", theme, StringComparison.Ordinal);
        Assert.Contains("current?.Source == wanted && !reload", theme, StringComparison.Ordinal);

        // The window copies the app's dictionaries, so the swap must come first (the status bar kept
        // the old colours when it did not).
        Assert.True(theme.IndexOf("UseSemantic(theme, reload);", StringComparison.Ordinal)
            < theme.IndexOf("ApplicationThemeManager.Apply(_window!);", StringComparison.Ordinal));
    }

    [Fact]
    public void Light_dark_and_high_contrast_define_the_same_brushes()
    {
        var light = Keys("Resources/Colors.Light.xaml");
        Assert.NotEmpty(light);
        Assert.Equal(light, Keys("Resources/Colors.Dark.xaml"));
        Assert.Equal(light, Keys("Resources/Colors.HighContrast.xaml"));
    }

    [Fact]
    public void Every_brush_used_by_the_views_exists()
    {
        var defined = Keys("Resources/Colors.Light.xaml");
        var used = Sources.Files("*.xaml").Concat(Sources.Files("*.cs"))
            .SelectMany(f => BrushReference().Matches(File.ReadAllText(f)).Select(m => m.Groups["key"].Value))
            .ToHashSet();
        Assert.Empty(used.Except(defined));
    }

    [Fact]
    public void Every_glyph_exists_in_the_icon_font()
    {
        var font = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "Fonts", "SegoeIcons.ttf");
        Assert.SkipUnless(File.Exists(font), "Segoe Fluent Icons is not installed.");
        var typeface = new GlyphTypeface(new Uri(font));
        var glyphs = XDocument.Parse(Sources.Read("Resources/Icons.xaml")).Root!.Elements()
            .Select(e => (Key: (string?)e.Attribute(X + "Key"), Text: e.Value))
            .Where(g => g.Key?.StartsWith("Glyph.", StringComparison.Ordinal) == true)
            .ToList();
        Assert.NotEmpty(glyphs);
        Assert.All(glyphs, g => Assert.True(
            g.Text.Length == 1 && typeface.CharacterToGlyphMap.ContainsKey(g.Text[0]),
            $"{g.Key} is not in Segoe Fluent Icons."));
    }

    [Theory]
    [InlineData("Resources/Colors.Light.xaml", "#FFFFFF")] // card on light
    [InlineData("Resources/Colors.Light.xaml", "#F3F3F3")] // page on light
    [InlineData("Resources/Colors.Dark.xaml", "#2B2B2B")] // card on dark
    [InlineData("Resources/Colors.Dark.xaml", "#202020")] // page on dark
    public void Status_colours_are_readable_as_text(string file, string background)
    {
        var colours = Colours(file);
        var bg = Parse(background);
        foreach (var key in new[] { "Brush.Safe", "Brush.Caution", "Brush.Critical", "Brush.Demo" })
        {
            var ratio = Contrast(colours[key], bg);
            Assert.True(ratio >= 4.5, $"{key} on {background}: {ratio:F2}:1, needs 4.5:1.");
        }
    }

    /// <summary>
    /// The three axis colours (docs/design/BRAND.md) carry numbers and names, so each must read as text on a card
    /// and on the page; and none may be taken for a state: an axis is never green, yellow or red.
    /// </summary>
    [Theory]
    [InlineData("Resources/Colors.Light.xaml", "#FFFFFF")]
    [InlineData("Resources/Colors.Light.xaml", "#F3F3F3")]
    [InlineData("Resources/Colors.Dark.xaml", "#2B2B2B")]
    [InlineData("Resources/Colors.Dark.xaml", "#202020")]
    public void Axis_colours_are_readable_as_text_and_are_not_state_colours(string file, string background)
    {
        var colours = Colours(file);
        var bg = Parse(background);
        foreach (var key in new[] { "Brush.Axis.Roll", "Brush.Axis.Pitch", "Brush.Axis.Yaw" })
        {
            var ratio = Contrast(colours[key], bg);
            Assert.True(ratio >= 4.5, $"{key} on {background}: {ratio:F2}:1, needs 4.5:1.");
            var c = colours[key];
            Assert.True(c.B >= c.R, $"{key} is a warm colour: warm colours are states."); // blue, violet, teal
            foreach (var state in new[] { "Brush.Safe", "Brush.Caution", "Brush.Critical", "Brush.Stop" })
            {
                Assert.NotEqual(colours[state], c);
            }
        }

        Assert.Equal(3, new[] { "Brush.Axis.Roll", "Brush.Axis.Pitch", "Brush.Axis.Yaw" }.Select(k => colours[k]).Distinct().Count());
    }

    [Theory]
    [InlineData("Resources/Colors.Light.xaml")]
    [InlineData("Resources/Colors.Dark.xaml")]
    public void Stop_label_is_readable(string file)
    {
        var colours = Colours(file);
        Assert.True(Contrast(colours["Brush.StopForeground"], colours["Brush.Stop"]) >= 4.5);
    }

    private static HashSet<string> Keys(string file) =>
        XDocument.Parse(Sources.Read(file)).Root!.Elements()
            .Select(e => (string?)e.Attribute(X + "Key"))
            .OfType<string>()
            .ToHashSet();

    private static Dictionary<string, Color> Colours(string file) =>
        XDocument.Parse(Sources.Read(file)).Root!.Elements()
            .Where(e => e.Attribute("Color") is not null)
            .ToDictionary(e => (string)e.Attribute(X + "Key")!, e => Parse((string)e.Attribute("Color")!));

    private static Color Parse(string hex) => (Color)ColorConverter.ConvertFromString(hex);

    private static double Contrast(Color a, Color b)
    {
        var (la, lb) = (Luminance(a), Luminance(b));
        return (Math.Max(la, lb) + 0.05) / (Math.Min(la, lb) + 0.05);
    }

    private static double Luminance(Color c)
    {
        static double Channel(byte v)
        {
            var s = v / 255.0;
            return s <= 0.03928 ? s / 12.92 : Math.Pow((s + 0.055) / 1.055, 2.4);
        }

        return (0.2126 * Channel(c.R)) + (0.7152 * Channel(c.G)) + (0.0722 * Channel(c.B));
    }

    [GeneratedRegex("""\b(?:Margin|Padding|FontSize|Width|Height|MinWidth|MaxWidth|MinHeight|MaxHeight|CornerRadius|Spacing|BorderThickness)="(?<value>-?[0-9][^"]*)" """, RegexOptions.IgnorePatternWhitespace)]
    private static partial Regex LayoutNumber();

    [GeneratedRegex(@"^[0-9.]*\*$")]
    private static partial Regex StarSize();

    [GeneratedRegex("""(?<key>Brush\.[A-Za-z.]+[A-Za-z])""")]
    private static partial Regex BrushReference();
}
