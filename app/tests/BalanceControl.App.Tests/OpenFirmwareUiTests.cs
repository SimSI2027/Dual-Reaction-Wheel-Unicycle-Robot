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
        var item = window[window.IndexOf("AutomationProperties.Name=\"Open firmware\"", StringComparison.Ordinal)..];
        Assert.Contains("Visibility=\"{Binding Live.OpenFirmwareOn", item[..item.IndexOf('>')], StringComparison.Ordinal);
        Assert.Contains("Visibility=\"{Binding Live.HasTurns", Sources.Read("Controls/RunPanel.xaml"), StringComparison.Ordinal);
        Assert.Contains("HasTurns = status is { OpenFirmwareSupport: true, Firmware.OpenCommands: true }", Sources.Read("Services/LiveStatus.cs"), StringComparison.Ordinal);

        var settings = Sources.Read("Views/Pages/SettingsPage.xaml");
        Assert.True(settings.IndexOf("Text=\"Experimental\"", StringComparison.Ordinal) is var section && section > 0
            && settings.IndexOf("{Binding OpenFirmware}", StringComparison.Ordinal) > section);
        var session = Sources.Read("Services/SessionService.cs");
        Assert.Contains("safety.SetOpenFirmware(settings.Current.OpenFirmware)", session, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("RequestBelt(", "ViewModels/OpenFirmwareViewModel.cs")]
    [InlineData("RequestTurn(", "ViewModels/RunViewModel.cs")]
    public void Its_commands_go_only_through_the_safety_controller(string call, string from) =>
        Assert.Equal([from], Sources.Files("*.cs").Where(f => File.ReadAllText(f).Contains(call, StringComparison.Ordinal)).Select(Sources.Relative));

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
        Assert.Contains("_safety.EmergencyStop(StopSource(key))", input, StringComparison.Ordinal);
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
        Assert.Single(Regex.Matches(Sources.Read("Views/Pages/OpenFirmwarePage.xaml"), "<c:TrialBanner />"));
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
