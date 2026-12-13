using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.App.Tests;

/// <summary>The controls for a robot that is started by command (the unicycle).</summary>
public sealed class UnicycleUiTests
{
    private static IDeviceProfile Unicycle => DeviceProfiles.All.Single(p => p.Balance is not null);

    [Fact]
    public void The_picker_offers_to_connect_not_only_to_monitor()
    {
        var row = new DeviceRow(new DiscoveredBike("ROBOT", 0x112233445566, -60, true, Unicycle));
        Assert.False(row.MonitorOnly);
        Assert.Equal("Connect", row.Action);
    }

    [Fact]
    public void Commands_are_described_in_the_words_of_the_robot()
    {
        var caps = Unicycle.Caps;
        var left = DrivePolicy.Default.CommandFor(new DriveIntent(0, 1), caps);
        Assert.Equal("Spin left", LiveStatus.Describe(left, Unicycle.TurnVerb));
        Assert.Equal("Steer left", LiveStatus.Describe(left));
        Assert.Equal("Balancing", LiveStatus.Describe(DriveCommand.Neutral, Unicycle.TurnVerb));
        Assert.Equal("Starting", LiveStatus.Describe(DriveCommand.Start, Unicycle.TurnVerb));
        Assert.Equal("Stopped", LiveStatus.Describe(DriveCommand.Stop, Unicycle.TurnVerb));
    }

    [Fact]
    public void Picking_a_run_length_reports_it_once()
    {
        var picked = new List<TimeSpan>();
        var option = new RunLimitOption(TimeSpan.FromSeconds(10), picked.Add);
        Assert.Equal("10 s", option.Label);
        option.IsSelected = true;
        option.IsSelected = true;
        option.IsSelected = false;
        Assert.Equal([TimeSpan.FromSeconds(10)], picked);
    }

    /// <summary>Every way to start ends in the safety controller, which refuses unless all is in order.</summary>
    [Fact]
    public void Start_goes_only_through_the_safety_controller()
    {
        var callers = Sources.Files("*.cs")
            .Where(f => File.ReadAllText(f).Contains("_safety.RequestStart(", StringComparison.Ordinal))
            .Select(Sources.Relative)
            .Order(StringComparer.Ordinal)
            .ToList();
        Assert.Equal(["Services/InputService.cs", "ViewModels/RunViewModel.cs"], callers);
        Assert.Contains("DrivePageActive && _safety.IsArmed", Sources.Read("Services/InputService.cs"), StringComparison.Ordinal);
    }

    /// <summary>Enter starts only while armed on the Drive page, once per press, and never clicks a button too.</summary>
    [Fact]
    public void Enter_starts_once_per_press()
    {
        var window = Sources.Read("Views/MainWindow.xaml.cs");
        var at = window.IndexOf("key == Key.Enter", StringComparison.Ordinal);
        Assert.True(at > 0);
        var rule = window[(at - 120)..(at + 260)];
        Assert.Contains("_safety.IsArmed && _input.DrivePageActive", rule, StringComparison.Ordinal);
        Assert.Contains("!e.IsRepeat", rule, StringComparison.Ordinal);
        Assert.Contains("e.Handled = true", rule, StringComparison.Ordinal);
    }

    /// <summary>The switch asks first, and a link that dropped meanwhile cancels the answer.</summary>
    [Fact]
    public void Supervised_verification_is_confirmed_in_a_dialog()
    {
        var run = Sources.Read("ViewModels/RunViewModel.cs");
        Assert.Contains("ContentDialogResult.Primary", run, StringComparison.Ordinal);
        Assert.Contains("confirmed: session == _safety.LinkSession", run, StringComparison.Ordinal);
        Assert.Contains("DefaultButton = ContentDialogButton.Close", run, StringComparison.Ordinal);
    }

    /// <summary>The backdrop is set before the window is shown; changing it while loading crashed the start.</summary>
    [Fact]
    public void The_backdrop_is_set_before_the_window_loads()
    {
        var theme = Sources.Read("Services/ThemeController.cs");
        var apply = theme[theme.IndexOf("ApplicationThemeManager.Apply(_window!)", StringComparison.Ordinal)..];
        var closed = apply.IndexOf('}', StringComparison.Ordinal);
        Assert.True(apply.IndexOf("window.WindowBackdropType = backdrop", StringComparison.Ordinal) > closed);
    }
}
