using System.Text.Json;

using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// protocol/flight-patterns.json is what the app in the browser flies: flight 6's day still (F19: flight 7 has a step for the arrow keys, which the page has not) and asks for (web/check.mjs holds that page to it). Here this app is held to
/// the same file, so that the two cannot drift apart.
/// </summary>
public sealed class FlightPatternsFileTests
{
    private static readonly JsonElement File = JsonDocument.Parse(
        System.IO.File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "flight-patterns.json"))).RootElement;

    [Fact]
    public void The_file_holds_the_flight_day_step_by_step()
    {
        var written = File.GetProperty("day").EnumerateArray().Select(p =>
            p.GetProperty("name").GetString() + ": " + string.Join(", ", p.GetProperty("steps").EnumerateArray().Select(s => s.GetRawText().Replace(" ", string.Empty, StringComparison.Ordinal))));

        Assert.Equal(TestPattern.Flight6Day.Select(p => p.Name + ": " + string.Join(", ", p.Steps.Select(Written))), written);
    }

    [Fact]
    public void The_file_holds_the_sentence_and_the_points_to_confirm()
    {
        Assert.Equal(TestPattern.FlightApproval, File.GetProperty("approval").GetString());
        Assert.Equal(UnicycleProfile.Instance.Modes[0].Checklist, File.GetProperty("checklist").EnumerateArray().Select(p => p.GetString()));
        Assert.Equal(SafetyController.LostLinkPoint, File.GetProperty("lostLink").GetString());

        // Flight 6 drops no link; it begins and ends at a wall, and both apps say the same there.
        Assert.DoesNotContain(TestPattern.Flight6Day, p => p.DropsLink);
        Assert.False(File.TryGetProperty("droppedLink", out _));
        Assert.All(TestPattern.Flight6Day, p => Assert.True(p.CalibratesGyro));
        var wall = File.GetProperty("calibration");
        Assert.Equal(GyroCalibration.AtTheWall, wall.GetProperty("wall").GetString());
        Assert.Equal(GyroCalibration.ToTheLeft, wall.GetProperty("left").GetString());
        Assert.Equal(GyroCalibration.ToTheRight, wall.GetProperty("right").GetString());
    }

    private static string Written(PatternStep step)
    {
        var what = step.Action switch
        {
            PatternAction.Stand => $"\"stand\":{step.For.TotalSeconds:0}",
            PatternAction.Law => $"\"law\":{step.Amount}",
            PatternAction.Turn => $"\"turn\":{step.Amount / 10}",
            PatternAction.Distance => $"\"dist\":{step.Amount}",
            PatternAction.Home => "\"home\":1",
            _ => $"\"{step.Action}\":the page cannot fly this",
        };

        return step.LinkAway > TimeSpan.Zero ? $"{{{what},\"away\":{step.LinkAway.TotalSeconds:0}}}" : $"{{{what}}}";
    }
}
