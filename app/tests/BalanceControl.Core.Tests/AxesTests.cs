using System.Reflection;
using System.Text.Json;
using System.Text.RegularExpressions;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>The three axes of a robot on one wheel, from its status lines: what the Robot page shows.</summary>
public sealed partial class AxesTests
{
    private static readonly BalanceRules Rules = UnicycleProfile.Instance.Balance!;

    [Fact]
    public void Sideways_is_A_minus_B_turning_is_A_plus_B_and_front_to_back_is_the_drive_wheel()
    {
        var frame = new AxesMonitor(new FakeTimeProvider()).Update(Line(1, a: 12, b: -8, drive: 3))!;
        Assert.True(frame.Live);
        Assert.Equal((20, 3, 4), (frame.Roll.Speed, frame.Pitch.Speed, frame.Yaw.Speed));
        Assert.Equal(("Reaction wheels, A − B", "Drive wheel", "Reaction wheels, A + B"), (frame.Roll.Motors, frame.Pitch.Motors, frame.Yaw.Motors));
        Assert.Equal(("Sideways", "Front to back", "Turning"), (frame.Roll.Name, frame.Pitch.Name, frame.Yaw.Name));
    }

    [Fact]
    public void A_lean_is_measured_from_the_balance_point_in_use_and_turning_has_none()
    {
        var frame = new AxesMonitor(new FakeTimeProvider()).Update(Line(1, 0, 0, 0) with { Roll = Rules.ZeroRoll + 1.4, Pitch = Rules.ZeroPitch - 0.5 })!;
        Assert.Equal(1.4, frame.Roll.Lean!.Value, 6);
        Assert.Equal(-0.5, frame.Pitch.Lean!.Value, 6);
        Assert.Null(frame.Yaw.Lean); // the status line carries no heading
        Assert.Equal("+1.4°", frame.Roll.LeanText);
        Assert.Equal("−0.5°", frame.Pitch.LeanText); // a true minus sign
        Assert.Equal("—", frame.Yaw.LeanText);
    }

    /// <summary>A wheel pushes the body only while its speed changes: the push is that change, a second, eased.</summary>
    [Fact]
    public void The_push_is_the_change_of_speed_between_two_lines_eased()
    {
        var time = new FakeTimeProvider();
        var monitor = new AxesMonitor(time);
        Assert.Equal(0, monitor.Update(Line(1, 0, 0, 0))!.Roll.Push); // one line says nothing about change
        time.Advance(TimeSpan.FromSeconds(0.2));
        var frame = monitor.Update(Line(2, a: 10, b: -10, drive: 4))!;

        var blend = 1 - Math.Exp(-0.2 / AxesMonitor.PushEase);
        Assert.Equal(100 * blend, frame.Roll.Push!.Value, 6); // A − B went from 0 to 20 in 0.2 s
        Assert.Equal(20 * blend, frame.Pitch.Push!.Value, 6);
        Assert.Equal(0, frame.Yaw.Push!.Value, 6); // A + B did not change

        // The same line looked at again (the screen refreshes faster than lines arrive) changes nothing.
        time.Advance(TimeSpan.FromSeconds(0.05));
        Assert.Equal(frame, monitor.Update(Line(2, 10, -10, 4)));

        // Steady speed: the push dies away.
        for (var i = 3; i < 40; i++)
        {
            time.Advance(TimeSpan.FromSeconds(0.2));
            frame = monitor.Update(Line(i, 10, -10, 4))!;
        }

        Assert.True(Math.Abs(frame.Roll.Push!.Value) < 0.01);
        Assert.Equal(20, frame.Roll.Speed);
    }

    [Fact]
    public void A_pause_or_a_stale_line_starts_the_push_from_nothing()
    {
        var time = new FakeTimeProvider();
        var monitor = new AxesMonitor(time);
        monitor.Update(Line(1, 0, 0, 0));
        time.Advance(TimeSpan.FromSeconds(0.2));
        Assert.NotEqual(0, monitor.Update(Line(2, 30, 0, 0))!.Roll.Push);

        var stale = monitor.Update(Line(2, 30, 0, 0) with { IsLive = false })!;
        Assert.False(stale.Live);
        Assert.Null(stale.Roll.Speed);
        Assert.Null(stale.Roll.Push);
        Assert.Equal("No live readings.", stale.Spoken);
        Assert.Equal("—", stale.Roll.SpeedText);

        Assert.Equal(0, monitor.Update(Line(3, 60, 0, 0))!.Roll.Push); // back: no jump from the old reading
        time.Advance(AxesMonitor.LongestStep + TimeSpan.FromSeconds(1));
        Assert.Equal(0, monitor.Update(Line(4, 0, 0, 0))!.Roll.Push); // a long pause is not a change
    }

    [Fact]
    public void A_robot_without_two_reaction_wheels_has_no_axes()
    {
        var monitor = new AxesMonitor(new FakeTimeProvider());
        Assert.Null(monitor.Update(new TelemetrySnapshot { Profile = DeviceProfiles.Default, IsLive = true, FastCount = 1, Roll = 88, Gyro = 0, Wheel = 0 }));
    }

    [Fact]
    public void The_axes_are_said_in_words_with_minus_and_plus_spoken()
    {
        var frame = new AxesMonitor(new FakeTimeProvider()).Update(Line(1, 12, -8, 3) with { Roll = Rules.ZeroRoll + 1.4 })!;
        Assert.Equal("Sideways: lean 1.4 degrees, reaction wheels, a minus b 20, push 0 a second.", frame.Roll.Spoken);
        Assert.StartsWith("Turning: reaction wheels, a plus b 4", frame.Yaw.Spoken, StringComparison.Ordinal);
    }

    // ---- how a lean is drawn ------------------------------------------------------------------------------

    [Theory]
    [InlineData(0, 0)]
    [InlineData(1, 4)]
    [InlineData(-2.5, -10)]
    [InlineData(10, 40)]
    [InlineData(25, 40)] // held at the knee's value until the lean itself is larger
    [InlineData(57, 57)]
    [InlineData(-120, -90)] // never through the floor
    public void A_small_lean_is_drawn_four_times_larger_a_large_one_as_it_is(double lean, double shown) =>
        Assert.Equal(shown, LeanDrawing.Shown(lean), 9);

    [Fact]
    public void The_drawn_lean_never_falls_as_the_lean_grows_and_is_never_smaller_than_it()
    {
        var before = 0.0;
        for (var lean = 0.0; lean <= 90; lean += 0.25)
        {
            var shown = LeanDrawing.Shown(lean);
            Assert.True(shown >= before && shown >= lean, $"{lean}: {shown}");
            before = shown;
        }
    }

    // ---- the robot's shape: one set of numbers for the app's drawing and the renders -----------------------

    [Fact]
    public void The_apps_drawing_and_the_renders_are_built_from_the_same_numbers()
    {
        var file = Path.Combine(TestVectors.RepoRoot(), "model", "dimensions.json");
        var dimensions = JsonDocument.Parse(File.ReadAllText(file)).RootElement.GetProperty("dimensions");
        var fields = typeof(RobotShape).GetFields(BindingFlags.Public | BindingFlags.Static).Where(f => f.IsLiteral).ToList();
        Assert.Equal(dimensions.EnumerateObject().Count(), fields.Count);
        foreach (var field in fields)
        {
            var key = Words().Replace(field.Name, "$1_$2").ToLowerInvariant();
            Assert.True(dimensions.TryGetProperty(key, out var entry), key);
            Assert.Equal((double)field.GetRawConstantValue()!, entry.GetProperty("value").GetDouble());
            _ = entry.GetProperty("measured").GetBoolean(); // every number says whether it was measured
        }
    }

    private static TelemetrySnapshot Line(long line, int a, int b, int drive) => new()
    {
        Profile = UnicycleProfile.Instance,
        IsLive = true,
        FastCount = line,
        Roll = Rules.ZeroRoll,
        Pitch = Rules.ZeroPitch,
        Wheel = a,
        WheelB = b,
        Gyro = drive,
    };

    [GeneratedRegex("([a-z])([A-Z])")]
    private static partial Regex Words();
}
