using System.Text.RegularExpressions;
using System.Windows.Media;
using System.Xml.Linq;
using BalanceControl.App.Services;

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

    /// <summary>One colour for one axis everywhere: charts, trends and the lean gauge. The bike, with one balancing axis, keeps its own.</summary>
    [Fact]
    public void Charts_take_the_colour_of_the_axis_they_show()
    {
        Assert.Equal(("Brush.Axis.Pitch", "Brush.Axis.Roll"), (Views.Pages.TelemetryPage.RateColour(true), Views.Pages.TelemetryPage.ActuatorColour(true)));
        Assert.Equal(("Brush.Chart.Gyro", "Brush.Chart.Wheel"), (Views.Pages.TelemetryPage.RateColour(false), Views.Pages.TelemetryPage.ActuatorColour(false)));
        foreach (var file in new[] { "Resources/Colors.Light.xaml", "Resources/Colors.Dark.xaml" })
        {
            Assert.Equal(Colours(file)["Brush.Axis.Roll"], Colours(file)["Brush.Gauge.Symbol"]);
        }

        Assert.Contains("LinePattern.Dashed", Sources.Read("Views/Pages/TelemetryPage.xaml.cs"), StringComparison.Ordinal); // A and B without colour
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

    /// <summary>Controls are ink (owner question D2): a label on a filled control, and a pressed key, read well; and neither is an axis or a state.</summary>
    [Theory]
    [InlineData("Resources/Colors.Light.xaml", "#FFFFFF")]
    [InlineData("Resources/Colors.Dark.xaml", "#2B2B2B")]
    public void Controls_are_ink_and_their_labels_are_readable(string file, string card)
    {
        var colours = Colours(file);
        var surface = Parse(card);
        foreach (var (fill, label) in new[] { ("Brush.Ink", "Brush.OnInk"), ("Brush.KeyActive", "Brush.KeyActiveForeground"), ("Brush.PadActive", "Brush.PadActiveForeground") })
        {
            Assert.Equal(colours["Brush.Ink"], colours[fill]);
            Assert.True(Contrast(colours[label], colours[fill]) >= 4.5, $"{label} on {fill}");
            Assert.True(Contrast(colours[fill], surface) >= 3, $"{fill} on {card}");
        }

        // Under the pointer and pressed, the ink lets some of the card through: the label must still read.
        foreach (var (key, value) in InkAccent.Resources(colours["Brush.Ink"], colours["Brush.OnInk"]))
        {
            if (value is SolidColorBrush brush && key.StartsWith("AccentFillColor", StringComparison.Ordinal))
            {
                Assert.True(Contrast(colours["Brush.OnInk"], Over(brush.Color, brush.Opacity, surface)) >= 4.5, key);
            }
        }
    }

    /// <summary>
    /// Found in S28 by changing the theme while the app ran (<c>--shot theme-settings</c>, <c>--shot theme-windows</c>): the window kept
    /// the old theme's background; when Windows changed the theme the window kept all of the old theme; and a primary button kept the
    /// old theme's ink, dark on dark.
    /// </summary>
    [Fact]
    public void A_change_between_light_and_dark_while_the_app_runs_reaches_the_whole_window()
    {
        var theme = Sources.Read("Services/ThemeController.cs");

        // The ink goes in before WPF UI loads its theme, whose filled controls take the accent colour there is at that moment.
        var apply = theme[theme.IndexOf("private void ApplyNow(", StringComparison.Ordinal)..];
        Assert.True(apply.IndexOf("UseSemantic(theme);", StringComparison.Ordinal) is var ink && ink > 0
            && ink < apply.IndexOf("ApplicationThemeManager.Apply(theme, backdrop, updateAccent: contrast);", StringComparison.Ordinal));

        // The window's part comes last, and every time: its copies of the dictionaries, and the backdrop put on afresh.
        Assert.True(apply.IndexOf("UseSemantic(theme, reload);", StringComparison.Ordinal) < apply.IndexOf("Seat(theme);", StringComparison.Ordinal));
        var seat = theme[theme.IndexOf("private void Seat(", StringComparison.Ordinal)..theme.IndexOf("private void Follow(", StringComparison.Ordinal)];
        Assert.Contains("ApplicationThemeManager.Apply(window);", seat, StringComparison.Ordinal);
        Assert.True(seat.IndexOf("fluent.WindowBackdropType = WindowBackdropType.None;", StringComparison.Ordinal) is var off && off > 0
            && off < seat.IndexOf("fluent.WindowBackdropType = Backdrop;", StringComparison.Ordinal));
        Assert.Contains("if (!_loading)", seat, StringComparison.Ordinal); // not while the window loads: that throws inside WPF

        // A change that WPF UI's watcher made (the app follows Windows) gets the same, once the watcher is done.
        Assert.Contains("BeginInvoke(() => Follow(theme))", theme, StringComparison.Ordinal);
        var follow = theme[theme.IndexOf("private void Follow(", StringComparison.Ordinal)..theme.IndexOf("private void ApplyNow(", StringComparison.Ordinal)];
        Assert.Contains("ApplicationThemeManager.Apply(theme, Backdrop, updateAccent: false);", follow, StringComparison.Ordinal);
        Assert.Contains("Seat(theme);", follow, StringComparison.Ordinal);

        // The check itself stays in the app, and starts with the app's own backdrop.
        Assert.Contains("await ThemeSwitch(", Sources.Read("Services/ScreenshotRunner.cs"), StringComparison.Ordinal);
        Assert.Contains("options.Shot?.StartsWith(\"theme-\"", Sources.Read("App.xaml.cs"), StringComparison.Ordinal);
    }

    [Fact]
    public void The_windows_accent_colour_is_never_taken()
    {
        var theme = Sources.Read("Services/ThemeController.cs");
        Assert.DoesNotContain("updateAccent: true", theme, StringComparison.Ordinal);
        Assert.DoesNotContain("updateAccents: true", theme, StringComparison.Ordinal);
        Assert.Equal(2, theme.Split("UseInk(theme);").Length - 1); // with a new theme, and when the same one is applied again

        // A contrast theme switched on while the app is open: the ink is taken away before the system's colours come.
        Assert.True(theme.IndexOf("InkAccent.Remove(", StringComparison.Ordinal) is var removed && removed > 0
            && removed < theme.IndexOf("updateAccent: contrast", StringComparison.Ordinal));
        var resources = new System.Windows.ResourceDictionary { ["Other"] = 1 };
        foreach (var (key, value) in InkAccent.Resources(Colors.Black, Colors.White))
        {
            resources[key] = value;
        }

        InkAccent.Remove(resources);
        Assert.Equal(["Other"], resources.Keys.Cast<string>());
        Assert.DoesNotContain(Sources.Files("*.cs"), f => File.ReadAllText(f).Contains("ApplySystemAccent", StringComparison.Ordinal));
    }

    private static Color Over(Color top, double opacity, Color under)
    {
        byte Mix(byte a, byte b) => (byte)Math.Round((a * opacity) + (b * (1 - opacity)));
        return Color.FromRgb(Mix(top.R, under.R), Mix(top.G, under.G), Mix(top.B, under.B));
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
