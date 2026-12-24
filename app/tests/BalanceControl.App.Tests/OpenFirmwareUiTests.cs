using System.Text.RegularExpressions;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Tests;

/// <summary>The experimental page for the open firmware 2.x and the turn buttons: hidden by default, and one way to the robot.</summary>
public sealed class OpenFirmwareUiTests
{
    [Fact]
    public void Nothing_of_it_is_shown_until_it_is_switched_on()
    {
        var window = Sources.Read("Views/MainWindow.xaml");
        var item = window[window.IndexOf("AutomationProperties.Name=\"Firmware\"", StringComparison.Ordinal)..];
        Assert.Contains("Visibility=\"{Binding Live.HasFirmwarePage", item[..item.IndexOf('>')], StringComparison.Ordinal);

        // The page is there for every robot that names its program; what is experimental on it is not.
        var page = Sources.Read("Views/Pages/FirmwarePage.xaml");
        foreach (var card in new[] { "Reports", "Its own timing", "Drive belt" })
        {
            var at = page[page.IndexOf($"AutomationProperties.Name=\"{card}\"", StringComparison.Ordinal)..];
            Assert.Contains("Visibility=\"{Binding Live.OpenFirmwareOn", at[..at.IndexOf('>')], StringComparison.Ordinal);
        }

        Assert.Contains("Visibility=\"{Binding Live.HasTurns", Sources.Read("Controls/RunPanel.xaml"), StringComparison.Ordinal);
        Assert.Contains("HasTurns = status is { OpenFirmwareSupport: true, Firmware.OpenCommands: true }", Sources.Read("Services/LiveStatus.cs"), StringComparison.Ordinal);

        var settings = Sources.Read("Views/Pages/SettingsPage.xaml");
        Assert.True(settings.IndexOf("Text=\"Experimental\"", StringComparison.Ordinal) is var section && section > 0
            && settings.IndexOf("{Binding OpenFirmware}", StringComparison.Ordinal) > section);
        var session = Sources.Read("Services/SessionService.cs");
        Assert.Contains("safety.SetOpenFirmware(settings.Current.OpenFirmware)", session, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("RequestBelt(", "ViewModels/FirmwareViewModel.cs")]
    [InlineData("RequestTurn(", "ViewModels/RunViewModel.cs")]
    public void Its_commands_go_only_through_the_safety_controller(string call, string from) =>
        Assert.Equal([from], Sources.Files("*.cs").Where(f => File.ReadAllText(f).Contains(call, StringComparison.Ordinal)).Select(Sources.Relative));

    /// <summary>The page shows; its one button sets a belt value. Saving, updating and everything else of the firmware's commands stay out.</summary>
    [Fact]
    public void The_firmware_page_offers_no_save_and_no_update()
    {
        var page = Sources.Read("Views/Pages/FirmwarePage.xaml");
        Assert.Equal(["{Binding DataContext.SetCommand, RelativeSource={RelativeSource AncestorType=Page}}"],
            Regex.Matches(page, " Command=\"(?<c>[^\"]*)\"").Select(m => m.Groups["c"].Value));
        Assert.Single(Regex.Matches(page, "<(ui:)?(Button|HyperlinkButton|ToggleSwitch|CheckBox)\\b"));
        foreach (var part in new[] { "Controls/SlotCard.xaml", "Controls/FlagList.xaml", "Controls/TrialBanner.xaml" })
        {
            Assert.DoesNotContain("Command=", Sources.Read(part), StringComparison.Ordinal);
            Assert.DoesNotContain("Button", Sources.Read(part), StringComparison.Ordinal);
        }

        Assert.DoesNotContain("SafetyController", Sources.Read("Services/FirmwareReport.cs"), StringComparison.Ordinal);
        var code = Sources.Read("ViewModels/FirmwareViewModel.cs");
        Assert.Single(Regex.Matches(code, @"\[RelayCommand\]"));
        Assert.Equal(["_safety.RequestBelt("], Regex.Matches(code, @"_safety\.(Request|Arm|Set|Send|Start|Emergency)\w*\(").Select(m => m.Value));
    }

    [Fact]
    public void A_rule_is_ticked_only_when_the_version_is_known_to_have_it()
    {
        static FirmwareReport Report(FirmwareInfo? firmware, bool connected = true) => FirmwareReport.From(
            new SafetyStatus { IsConnected = connected, Profile = UnicycleProfile.Instance, Firmware = firmware });
        static FirmwareInfo Read(int version, int flags) =>
            UnicycleFirmware.Read(new TuningSnapshot(new[] { ("G", 300), ("H", 100), ("I", version), ("J", 0), ("K", flags) }
                .Select(v => new KeyValuePair<string, string>(v.Item1, $"{v.Item2}"))), UnicycleProfile.Instance.Balance!)!;

        var reworked = Report(Read(100, 1));
        Assert.Equal("Reworked firmware 1.0.0", reworked.Running.ProgramText);
        Assert.Contains(new FirmwareRule("Stops at 15° of lean", RuleState.Has), reworked.Rules);
        Assert.Contains(new FirmwareRule("Stops 3 s after the last command, if the link is lost", RuleState.Has), reworked.Rules);
        Assert.Contains(new FirmwareRule("Stops a reaction wheel at 72 for 0.5 s, 85 at once", RuleState.Has), reworked.Rules);
        Assert.Contains(reworked.Rules, r => r.Text.StartsWith("Stops the drive wheel at 25", StringComparison.Ordinal));
        Assert.DoesNotContain(reworked.Rules, r => r.Text.Contains("on trial", StringComparison.Ordinal)); // it has no trial

        // The program it came with: the lean is its only rule, and the missing ones are said.
        var stock = Report(Read(0, 0));
        Assert.Equal("Stock firmware", stock.Running.ProgramText);
        Assert.Equal([RuleState.Has, RuleState.HasNot, RuleState.HasNot, RuleState.HasNot, RuleState.HasNot], stock.Rules.Select(r => r.State));

        // A version the app does not know: nothing is claimed, and no number is shown.
        var unknown = Report(new FirmwareInfo { Version = 310, ZeroRoll = 3, ZeroPitch = 1 });
        Assert.All(unknown.Rules, r => Assert.Equal(("Not reported", false), (r.StateText, r.Text.Any(char.IsDigit))));

        // Nobody reports slots or a checksum yet: it is said, not left blank or guessed.
        foreach (var report in new[] { reworked, stock, unknown, Report(null), Report(null, connected: false) })
        {
            Assert.Equal((FirmwareSlot.NotSaid, FirmwareSlot.NotSaid), (report.Running.PlaceText, report.Running.ChecksumText));
            Assert.Equal((FirmwareSlot.NotSaid, FirmwareSlot.NotSaid), (report.Other.ProgramText, report.Other.ChecksumText));
        }

        Assert.Empty(Report(null).Rules);
        Assert.True(reworked.SameAs(Report(Read(100, 1))));
        Assert.False(reworked.SameAs(stock));
    }

    [Fact]
    public void The_belt_row_speaks_in_counts_and_sends_the_robots_numbers()
    {
        var row = new BeltRow(BeltValue.Slack, "Slack", "x", 10, 0.5, "0.0", "counts");
        Assert.Equal((0.0, 20.0, 85), (row.Minimum, row.Maximum, row.Wanted));
        Assert.Equal("Not read yet", row.InUseText);
        row.Show(null, allowed: true);
        Assert.False(row.CanSet); // never before the robot's own value is known

        row.Show(85, allowed: true);
        Assert.False(row.CanSet); // it has that value
        row.Value = 6;
        row.Show(85, allowed: true);
        Assert.Equal((60, true), (row.Wanted, row.CanSet)); // the pick stays while the robot's value does not change
        Assert.Null(row.Caution);
        row.Show(85, allowed: false);
        Assert.False(row.CanSet);

        row.Value = 2.5;
        Assert.NotNull(row.Caution);
        row.Show(40, allowed: true); // another value in the robot: the slider follows
        Assert.Equal(40, row.Wanted);
    }

    [Fact]
    public void The_turn_buttons_lie_as_the_robot_turns()
    {
        var left = new TurnOption(900);
        var right = new TurnOption(-150);
        Assert.Equal(("← 90°", "Turn left by 90 degrees"), (left.Label, left.Name));
        Assert.Equal(("→ 15°", "Turn right by 15 degrees"), (right.Label, right.Name));
        Assert.False(left.IsPossible);
    }

    /// <summary>A stop key that came right after the window was pulled to the front says so in the log; it stops all the same.</summary>
    [Fact]
    public void A_stop_key_says_where_it_came_from()
    {
        var input = Sources.Read("Services/InputService.cs");
        Assert.Contains("_safety.EmergencyStop(StopSource(key), space: key == Key.Space)", input, StringComparison.Ordinal);
        Assert.Contains("window.Activated +=", input, StringComparison.Ordinal);
        Assert.Contains("after the window came to the front", input, StringComparison.Ordinal);
    }

    [Fact]
    public void Trial_and_confirmed_are_said_as_plainly_as_each_other()
    {
        static FirmwareView View(int? flags, bool connected = true, bool unread = false) => FirmwareView.From(
            new SafetyStatus
            {
                IsConnected = connected, Profile = UnicycleProfile.Instance, OpenFirmwareSupport = true, TrialUnread = unread,
                Firmware = new FirmwareInfo { Version = 200, AllFlags = flags, ZeroRoll = 3, ZeroPitch = 1 },
            },
            new TelemetrySnapshot { Profile = UnicycleProfile.Instance });

        var trial = View(1026);
        Assert.Equal(("Firmware on trial", true), (trial.TrialTitle, trial.OnTrial));
        Assert.Contains("takes no start until it has confirmed itself", trial.TrialText, StringComparison.Ordinal);
        Assert.Contains("Do not switch it off", trial.TrialText, StringComparison.Ordinal);
        Assert.Contains("disconnect and connect", View(1026, unread: true).TrialText, StringComparison.Ordinal);
        var confirmed = View(2);
        Assert.Equal(("Firmware confirmed", false), (confirmed.TrialTitle, confirmed.OnTrial));
        Assert.Contains("has confirmed itself", confirmed.TrialText, StringComparison.Ordinal);
        Assert.Equal(string.Empty, View(null).TrialTitle); // it did not say: nothing is claimed
        Assert.Equal(string.Empty, View(1026, connected: false).TrialTitle);
    }

    [Fact]
    public void The_trial_banner_is_on_both_pages_and_tells_a_screen_reader_once()
    {
        Assert.Single(Regex.Matches(Sources.Read("Views/Pages/DashboardPage.xaml"), "<c:TrialBanner />"));
        Assert.Single(Regex.Matches(Sources.Read("Views/Pages/FirmwarePage.xaml"), "<c:TrialBanner />"));
        var banner = Sources.Read("Controls/TrialBanner.xaml");
        Assert.Single(Regex.Matches(banner, "LiveSetting"));
        Assert.Contains("Visibility=\"{Binding Live.IsOnTrial", banner, StringComparison.Ordinal);
        Assert.Contains("Visibility=\"{Binding Live.IsConfirmed", banner, StringComparison.Ordinal);
        Assert.DoesNotContain("Button", banner, StringComparison.Ordinal);
        var code = Sources.Read("Controls/TrialBanner.xaml.cs");
        Assert.Contains("if (IsVisible &&", code, StringComparison.Ordinal);
        Assert.Contains("LiveRegionChanged", code, StringComparison.Ordinal);
    }
}
