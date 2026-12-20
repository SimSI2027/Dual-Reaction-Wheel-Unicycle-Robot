using System.IO;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Link;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

/// <summary>The first screen: the steps of connecting, the robot used last, and no dashboard without a robot.</summary>
public sealed class ConnectTests
{
    private static string Marks(ConnectSteps steps) => string.Concat(steps.Steps.Select(s => s.State.ToString()[0])); // Done, Now, Waiting, Failed

    [Theory]
    [InlineData(ConnectionPhase.Connecting, true, false, false, "DNWW")]
    [InlineData(ConnectionPhase.Connected, true, false, false, "DDNW")]
    [InlineData(ConnectionPhase.Connected, true, true, false, "DDDN")]
    [InlineData(ConnectionPhase.Connected, true, true, true, "")] // all done: nothing to show
    [InlineData(ConnectionPhase.Connected, true, true, null, "")] // a robot that does not say its program has three steps
    [InlineData(ConnectionPhase.Connected, true, false, null, "DDN")]
    [InlineData(ConnectionPhase.Failed, true, false, false, "DFWW")]
    [InlineData(ConnectionPhase.Failed, false, false, null, "")] // the search failed: nothing was found
    [InlineData(ConnectionPhase.Idle, true, false, null, "")]
    [InlineData(ConnectionPhase.Scanning, true, false, null, "")]
    [InlineData(ConnectionPhase.Lost, true, true, true, "")]
    public void Connecting_is_shown_step_by_step(ConnectionPhase phase, bool found, bool readings, bool? program, string marks)
    {
        var steps = ConnectSteps.From(phase, found, readings, program);
        Assert.Equal(marks, Marks(steps));
        Assert.Equal(marks.Length == 0, steps.Line.Length == 0);
    }

    private static DiscoveredBike Robot(string name, ulong address, IDeviceProfile? profile = null) => new(name, address, -60, false, profile ?? UnicycleProfile.Instance);

    [Fact]
    public void The_last_robot_is_taken_only_if_it_can_be_no_other()
    {
        var last = new LastRobot(UnicycleProfile.Instance.Id, "ROBOT", new DateTime(2026, 12, 19, 23, 0, 0));
        var it = Robot("ROBOT", 1);
        Assert.Same(it, last.In([Robot("OTHER", 2), it]));
        Assert.Null(last.In([it, Robot("ROBOT", 3)])); // two of that name: the owner picks
        Assert.Null(last.In([Robot("ROBOT", 4, DeviceProfiles.Default)])); // another type
        Assert.Null(last.In([]));
    }

    [Fact]
    public void It_says_when_it_was_used()
    {
        var last = new LastRobot("x", "y", new DateTime(2026, 12, 19, 23, 0, 0));
        Assert.Equal("last used today", last.UsedText(new DateTime(2026, 12, 19, 23, 30, 0)));
        Assert.Equal("last used yesterday", last.UsedText(new DateTime(2026, 12, 20, 1, 0, 0)));
        Assert.Equal("last used 5 days ago", last.UsedText(new DateTime(2026, 12, 24, 1, 0, 0)));
        Assert.StartsWith("last used on ", last.UsedText(new DateTime(2027, 3, 1)), StringComparison.Ordinal);
    }

    [Fact]
    public void The_settings_keep_its_name_and_type_but_no_address()
    {
        var path = Path.Combine(Path.GetTempPath(), $"bc-last-{Guid.NewGuid():N}.json");
        try
        {
            var store = new SettingsStore(NullLogger<SettingsStore>.Instance, path);
            var before = store.Current.ToPolicy();
            store.Update(s => s with { LastRobot = new LastRobot("dual-reaction-wheel-unicycle", "ROBOT", new DateTime(2026, 12, 20)) });
            Assert.Equal(before, store.Current.ToPolicy()); // nothing about driving changes
            Assert.Equal("ROBOT", new SettingsStore(NullLogger<SettingsStore>.Instance, path).Current.LastRobot?.Name);
            Assert.DoesNotContain("ddress", File.ReadAllText(path), StringComparison.Ordinal);
            Assert.Equal(["Name", "ProfileId", "Used"], typeof(LastRobot).GetProperties().Where(p => p.Name != "EqualityContract").Select(p => p.Name).Order());
            Assert.DoesNotContain("last_robot", store.Current.ForRecording().Keys);
        }
        finally
        {
            File.Delete(path);
        }
    }

    [Fact]
    public void Without_a_robot_the_first_screen_takes_the_place_of_the_dashboard()
    {
        var page = Sources.Read("Views/Pages/DashboardPage.xaml");
        Assert.Contains("<c:ConnectPanel Visibility=\"{Binding HasDashboard, Converter={StaticResource VisibleWhen}, ConverterParameter=Invert}\" />", page, StringComparison.Ordinal);
        Assert.Contains("<StackPanel Visibility=\"{Binding HasDashboard, Converter={StaticResource VisibleWhen}}\">", page, StringComparison.Ordinal);

        var panel = Sources.Read("Controls/ConnectPanel.xaml");
        Assert.Contains("See what it takes to stand on one wheel.", panel, StringComparison.Ordinal);
        Assert.DoesNotContain("nothing is sent until", panel, StringComparison.OrdinalIgnoreCase); // the calm settings are
        var causes = new[] { "switched off", "out of reach", "Another program" }.Select(c => panel.IndexOf(c, StringComparison.Ordinal)).ToList();
        Assert.All(causes, c => Assert.True(c > 0));
        Assert.Equal(causes.Order(), causes);
    }
}
