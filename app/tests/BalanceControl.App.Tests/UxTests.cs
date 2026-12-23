using System.Xml.Linq;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;

namespace BalanceControl.App.Tests;

/// <summary>Version 0.3.0: robot picker, profile-driven pages, health cards, start guide, accessibility.</summary>
[Collection("Motion")] // shares the motion switch with the wheel display's tests
public sealed class UxTests
{
    private const string AutomationName = "AutomationProperties.Name";

    private static DiscoveredBike Found(IDeviceProfile profile, string name) => new(name, 0x112233445566, -60, true, profile);

    // ---- the robot picker and profiles ----

    [Fact]
    public void The_picker_row_comes_from_the_device_profile()
    {
        var bike = new DeviceRow(Found(DeviceProfiles.All[0], "BIKE"));
        Assert.False(bike.MonitorOnly);
        Assert.Equal("Connect", bike.Action);
        Assert.Equal(DeviceProfiles.All[0].DisplayName, bike.TypeName);

        var other = new DeviceRow(Found(SimulatedMonitorProfile.Instance, "OTHER"));
        Assert.True(other.MonitorOnly);
        Assert.Equal("Monitor", other.Action);
        Assert.Equal(SimulatedMonitorProfile.Instance.Summary, other.Summary);
        Assert.Contains("monitor only", other.Spoken, StringComparison.Ordinal);
    }

    /// <summary>The address is shown masked and never reaches a screen reader or a UI Automation dump.</summary>
    [Fact]
    public void A_picker_row_never_exposes_the_full_address()
    {
        var row = new DeviceRow(Found(DeviceProfiles.All[0], "BIKE"));
        foreach (var text in new[] { row.ToString(), row.Spoken, row.MaskedAddress })
        {
            Assert.DoesNotContain("11:22:33", text, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain("112233", text, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain(0x112233445566.ToString(System.Globalization.CultureInfo.InvariantCulture), text, StringComparison.Ordinal);
        }

        Assert.EndsWith("55:66", row.MaskedAddress, StringComparison.Ordinal);
    }

    /// <summary>
    /// A second robot type plugs in as a profile. No page, view model or control names a profile:
    /// the only per-profile thing in the app is an optional icon in the icon resources.
    /// </summary>
    [Fact]
    public void No_view_or_view_model_names_a_device_profile()
    {
        var ids = DeviceProfiles.All.Select(p => p.Id).Append(SimulatedMonitorProfile.Instance.Id).ToList();
        var files = Sources.Files("*.xaml").Concat(Sources.Files("*.cs"))
            .Where(f => !Sources.Relative(f).StartsWith("Resources/", StringComparison.Ordinal));
        foreach (var file in files)
        {
            var text = File.ReadAllText(file);
            foreach (var id in ids)
            {
                Assert.False(text.Contains(id, StringComparison.Ordinal), $"{Sources.Relative(file)} names the profile {id}.");
            }

            Assert.False(text.Contains("BalanceBikeProfile", StringComparison.Ordinal), $"{Sources.Relative(file)} names the bike profile class.");
        }
    }

    [Fact]
    public void A_profile_without_its_own_icon_gets_the_generic_one()
    {
        var icons = Sources.Read("Resources/Icons.xaml");
        Assert.Contains("x:Key=\"Icon.Device.Generic\"", icons, StringComparison.Ordinal);
        Assert.Contains("Icon.Device.Generic", Sources.Read("Controls/DeviceIcon.cs"), StringComparison.Ordinal);
        Assert.DoesNotContain($"Icon.Device.{SimulatedMonitorProfile.Instance.Id}", icons, StringComparison.Ordinal);
    }

    // ---- health cards and the start guide ----

    [Fact]
    public void A_health_card_is_announced_as_its_title_and_steps()
    {
        var card = new HealthCard(HealthIssue.BatteryLow, "Battery low", "Why", [new NumberedStep(1, "Charge it.")], Tone.Caution, true, false);
        Assert.Equal("Battery low. Charge it.", card.ToString());
        Assert.Equal("Step 2, Hold upright, now", new GuideStepRow(2, "Hold upright", false, true).ToString());
        Assert.Equal("1. Charge it.", new NumberedStep(1, "Charge it.").ToString());
    }

    /// <summary>The guide and the health panel only watch: neither can reach the transmit path.</summary>
    [Theory]
    [InlineData("ViewModels/BalanceViewModel.cs")]
    [InlineData("Services/CueSound.cs")]
    [InlineData("Services/DemoOwner.cs")]
    [InlineData("Controls/GuidePanel.xaml.cs")]
    [InlineData("Controls/HealthPanel.xaml.cs")]
    public void The_guide_and_health_code_cannot_transmit(string file)
    {
        var text = Sources.Read(file);
        Assert.DoesNotContain("SafetyController", text, StringComparison.Ordinal);
        Assert.DoesNotContain("IBikeLink", text, StringComparison.Ordinal);
        Assert.DoesNotContain("WriteFrame", text, StringComparison.Ordinal);
    }

    /// <summary>The simulated owner moves the simulated bike only; with Bluetooth it does nothing.</summary>
    [Fact]
    public void The_simulated_owner_acts_only_in_demo_mode()
    {
        var owner = Sources.Read("Services/DemoOwner.cs");
        Assert.Contains("DemoMode", owner, StringComparison.Ordinal);
        Assert.Contains("Simulator.Bike", owner, StringComparison.Ordinal);
    }

    /// <summary>The first screen offers the demo next to the search, through the one demo switch.</summary>
    [Fact]
    public void The_first_screen_offers_the_demo()
    {
        var page = Sources.Read("Controls/ConnectPanel.xaml");
        var start = page.IndexOf("<!-- First run, or not connected -->", StringComparison.Ordinal);
        var firstRun = page[start..page.IndexOf("<!-- End of the first screen's offers -->", start, StringComparison.Ordinal)];
        Assert.Contains("Command=\"{Binding UseDemoCommand}\" Content=\"Try demo\"", firstRun, StringComparison.Ordinal);
        Assert.Contains("_session.SetDemoModeAsync(true)", Sources.Read("ViewModels/DashboardViewModel.cs"), StringComparison.Ordinal);
    }

    // ---- start-up options ----

    [Fact]
    public void Screenshots_always_use_the_simulator()
    {
        var all = StartupOptions.Parse(["--screenshots", "out"]);
        Assert.True(all.ForceDemo);
        Assert.Equal("out", all.ScreenshotFolder);
        Assert.Null(all.Shot);

        var one = StartupOptions.Parse(["--screenshots", "out", "--shot", "dark-150"]);
        Assert.True(one.ForceDemo);
        Assert.Equal("dark-150", one.Shot);

        var none = StartupOptions.Parse(["--shot", "dark-150"]);
        Assert.Null(none.ScreenshotFolder);
        Assert.Null(none.Shot);
        Assert.False(none.ForceDemo);

        Assert.Contains("Screenshots run in demo mode only.", Sources.Read("Services/ScreenshotRunner.cs"), StringComparison.Ordinal);
    }

    // ---- accessibility ----

    /// <summary>Every button has text or a name, so a screen reader never says just "button".</summary>
    [Fact]
    public void Every_button_has_text_or_a_name()
    {
        var problems = new List<string>();
        foreach (var file in Sources.Files("*.xaml").Where(f => !Sources.Relative(f).StartsWith("Resources/", StringComparison.Ordinal)))
        {
            foreach (var button in XDocument.Load(file, LoadOptions.SetLineInfo).Descendants().Where(e => e.Name.LocalName is "Button" or "ToggleButton" or "RepeatButton"))
            {
                var named = button.Attribute(AutomationName) is not null || button.Attribute("Content") is not null;
                if (!named)
                {
                    problems.Add($"{Sources.Relative(file)}:{((System.Xml.IXmlLineInfo)button).LineNumber}");
                }
            }
        }

        Assert.True(problems.Count == 0, "Buttons without text or a name: " + string.Join(", ", problems));
    }

    /// <summary>The status pills are real buttons: reachable with Tab, and each says where it leads.</summary>
    [Fact]
    public void Status_pills_are_buttons_that_open_a_page()
    {
        var window = XDocument.Load(Path.Combine(Sources.AppFolder, "Views", "MainWindow.xaml"));
        var pills = window.Descendants().Where(e => e.Name.LocalName == "Button" && ((string?)e.Attribute("Style"))?.Contains("PillButton", StringComparison.Ordinal) == true).ToList();
        Assert.Equal(5, pills.Count);
        Assert.All(pills, pill =>
        {
            Assert.StartsWith("{Binding GoTo", (string?)pill.Attribute("Command"), StringComparison.Ordinal);
            Assert.NotNull(pill.Attribute(AutomationName));
            Assert.StartsWith("Opens the ", (string?)pill.Attribute("AutomationProperties.HelpText"), StringComparison.Ordinal);
        });
    }

    /// <summary>
    /// Found in the 200 % screenshots of S29: "Open your hands and step back. If it falls, let it fall." ended after "If it falls". Text
    /// wraps only where its panel gives it a width, and a horizontal row of panels gives none.
    /// </summary>
    [Fact]
    public void The_release_cue_is_never_cut_off()
    {
        var texts = XDocument.Load(Path.Combine(Sources.AppFolder, "Controls", "GuidePanel.xaml")).Descendants()
            .Where(e => e.Name.LocalName == "TextBlock" && e.Ancestors().Any(a => a.Attribute("Style")?.Value == "{StaticResource Cue}")).ToList();
        Assert.Equal(2, texts.Count);
        Assert.All(texts, t =>
        {
            Assert.Equal("Wrap", t.Attribute("TextWrapping")?.Value);
            Assert.DoesNotContain(t.Ancestors(), a => a.Name.LocalName == "StackPanel" && a.Attribute("Orientation")?.Value == "Horizontal");
        });
    }

    /// <summary>The same fault in three more places: what to do after a fall, the note beside "Calibrate zero", the "start by itself" box.</summary>
    [Theory]
    [InlineData("HealthPanel.xaml", "{Binding Text}")]
    [InlineData("RunPanel.xaml", "{Binding Live.CalibrationNote}")]
    [InlineData("RunPanel.xaml", "Start by itself when I hold it still at its balance point")]
    public void A_sentence_about_safety_has_room_to_wrap(string file, string text)
    {
        var block = Assert.Single(XDocument.Load(Path.Combine(Sources.AppFolder, "Controls", file)).Descendants(), e => e.Name.LocalName == "TextBlock" && e.Attribute("Text")?.Value == text);
        var panel = block.Ancestors().First(a => a.Name.LocalName is "StackPanel" or "DockPanel" or "Grid" or "WrapPanel");
        Assert.NotEqual("Horizontal", panel.Attribute("Orientation")?.Value);
    }

    /// <summary>
    /// Found in the high contrast screenshots: warning text on a card used the colour meant for
    /// text inside a filled pill, which in high contrast is the window colour's twin: invisible.
    /// </summary>
    [Fact]
    public void Toned_text_on_a_card_stays_visible_in_high_contrast()
    {
        var contrast = Sources.Read("Resources/Colors.HighContrast.xaml");
        foreach (var tone in new[] { "Caution", "Critical", "Safe", "Neutral" })
        {
            var key = tone is "Caution" or "Critical" ? $"Brush.{tone}OnSurface" : $"Brush.{tone}";
            Assert.Contains($"x:Key=\"{key}\" Color=\"{{x:Static SystemColors.WindowTextColor}}\"", contrast, StringComparison.Ordinal);
        }

        var styles = Sources.Read("Resources/Styles.xaml");
        foreach (var style in new[] { "Text.Toned", "Icon.Toned", "AccentBar" })
        {
            var start = styles.IndexOf($"<Style x:Key=\"{style}\"", StringComparison.Ordinal);
            Assert.True(start >= 0, style);
            var body = styles[start..styles.IndexOf("</Style>", start, StringComparison.Ordinal)];
            Assert.DoesNotContain("Brush.Critical}", body, StringComparison.Ordinal);
            Assert.DoesNotContain("Brush.Caution}", body, StringComparison.Ordinal);
            Assert.Contains("Brush.CriticalOnSurface}", body, StringComparison.Ordinal);
        }
    }

    /// <summary>Animations stop when Windows asks for reduced motion (and in screenshot runs).</summary>
    [Fact]
    public void Motion_honours_the_reduce_motion_setting()
    {
        var motion = Sources.Read("Controls/Motion.cs");
        Assert.Contains("SystemParameters.ClientAreaAnimation", motion, StringComparison.Ordinal);
        Assert.Contains("Transition.None", Sources.Read("Views/MainWindow.xaml.cs"), StringComparison.Ordinal);

        var before = Motion.Suppressed;
        try
        {
            Motion.Suppressed = true;
            Assert.False(Motion.Enabled);
            (Motion.Suppressed, Motion.WindowsSetting) = (false, false); // Windows' "Animation effects" off
            Assert.False(Motion.Enabled);
            Motion.WindowsSetting = true;
            Assert.True(Motion.Enabled);
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (before, null);
        }
    }
}
