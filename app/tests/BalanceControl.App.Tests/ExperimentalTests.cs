using System.IO;
using BalanceControl.App.Services;

namespace BalanceControl.App.Tests;

/// <summary>The fence round what is not finished, and the robot's picture inside the app.</summary>
public sealed class ExperimentalTests
{
    [Fact]
    public void Every_switch_says_what_it_turns_on_what_was_tried_and_what_stays()
    {
        Assert.Equal(["Open firmware 2.x", "Fast data without the cable", "Fast data at 50 a second", "Test conductor", "Countdown start", "Bench day", "Run again with Enter"], Experimental.All.Select(e => e.Name));
        var page = Sources.Read("Views/Pages/SettingsPage.xaml");
        Assert.All(Experimental.All, e =>
        {
            Assert.Contains($"AutomationProperties.Name=\"{e.Name}\"", page, StringComparison.Ordinal);
            Assert.True(e.TurnsOn.Length > 40);
            Assert.True(e.Tried.Contains("simulator only", StringComparison.OrdinalIgnoreCase) || e.Tried.Contains("On the unicycle on", StringComparison.Ordinal), e.Tried);
            Assert.True(e.Stays.Contains("never", StringComparison.OrdinalIgnoreCase) || e.Stays.Contains("Nothing", StringComparison.Ordinal), e.Stays);
        });
        Assert.Contains("{x:Static s:Experimental.Fence}", page, StringComparison.Ordinal);
        Assert.Contains(BalanceControl.Core.Safety.BenchDay.Text, Experimental.BenchDay.TurnsOn, StringComparison.Ordinal); // the limits as they are in force
    }

    /// <summary>The same renders as in the repository, and small: the app stays one file that is quick to load.</summary>
    [Fact]
    public void The_robots_picture_adds_less_than_a_megabyte()
    {
        var renders = Directory.GetFiles(Path.Combine(Sources.AppFolder, "..", "..", "..", "model", "export", "app"), "robot-*.png");
        Assert.Equal(["robot-dark.png", "robot-light.png"], renders.Select(Path.GetFileName).Order());
        Assert.True(renders.Sum(f => new FileInfo(f).Length) < 1024 * 1024);
        Assert.Contains("model\\export\\app\\robot-*.png", Sources.Read("BalanceControl.App.csproj"), StringComparison.Ordinal);
        Assert.DoesNotContain("robot-", Sources.Read("Resources/Colors.HighContrast.xaml"), StringComparison.Ordinal); // there the mark stands for it
    }
}
