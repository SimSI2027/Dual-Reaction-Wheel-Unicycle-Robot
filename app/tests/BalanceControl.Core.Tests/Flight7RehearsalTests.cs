using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 7 on the screen (docs/firmware/history/FLIGHT-7.md; the owner's order F19, 2026-12-28): open firmware 3.0.0, no calibration at a wall, ten spins each
/// way with the arrow keys after them, out and back faster, the turns, three shows.
/// </summary>
public sealed class Flight7RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstThatLearns;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version, IGyroScaleStore? scales = null) =>
        new(output, version, list ?? TestPattern.Flight7Day, scales: scales);

    private static List<string> Scales(FlightDayRig day) => [.. day.Frames.Where(f => f.Hex.StartsWith("797866", StringComparison.Ordinal)).Select(f => f.Hex)];

    private static void Key(FlightDayRig day, DriveIntent key)
    {
        for (var t = 0; t < 150; t += 25)
        {
            day.Safety.ReportInput(key);
            day.Pass(25);
        }

        day.Idle(100);
    }

    /// <summary>The owner after ten spins: left or right arrow, a press at a time, until it faces as at the start by the floor; then the up arrow.</summary>
    private static int SetStraight(FlightDayRig day)
    {
        day.Until(() => day.Said.Any(s => s.Contains("Left and right arrow", StringComparison.Ordinal)) && day.Safety.Status.PatternText?.Contains("then up", StringComparison.Ordinal) == true, 400);
        day.Idle(1000);
        var presses = 0;
        while (Math.Abs(day.Robot.FacesTruly) > 2.5 && presses < 12)
        {
            Key(day, new DriveIntent(0, day.Robot.FacesTruly > 0 ? -1 : 1)); // it faces too far left: the right arrow
            day.Idle(3000);
            presses++;
        }

        Key(day, new DriveIntent(1, 0));
        return presses;
    }

    [Fact]
    public void The_day_is_the_plans_list_and_3_0_0_is_the_open_firmware()
    {
        Assert.Equal(
            ["Flight 7: ten spins left", "Flight 7: ten spins right", "Flight 7: out and back, faster", "Flight 7: turns the same way", "Show: the pirouette", "Show: the eight", "Show: the dance"],
            TestPattern.Flight7Day.Select(p => p.Name));
        Assert.All(TestPattern.Flight7Day, p => Assert.True(p is { CalibratesGyro: false, DropsLink: false, FirstVersion: 300, Approval: TestPattern.FlightApproval } && p.RunLimit == TimeSpan.FromSeconds(420)));
        Assert.Equal(10, TestPattern.Flight7TenSpinsLeft.Steps.Count(s => s is { Action: PatternAction.Turn, Amount: 3600 }));
        Assert.Equal(10, TestPattern.Flight7TenSpinsRight.Steps.Count(s => s is { Action: PatternAction.Turn, Amount: -3600 }));
        Assert.Equal(TestPattern.Flight4OutAndBackFast.Steps.Skip(2), TestPattern.Flight7OutAndBackFaster.Steps.Skip(2));

        // A show is turns by the angles the app has, drives by distance of at most 52 cm, and it ends at home.
        Assert.All(TestPattern.Shows, p =>
        {
            Assert.All(p.Steps, s => Assert.True(s.Action is PatternAction.Stand or PatternAction.Law or PatternAction.Home
                || (s.Action == PatternAction.Turn && Math.Abs(s.Amount) is 900 or 1800 or 3600) || (s.Action == PatternAction.Distance && Math.Abs(s.Amount) <= 10), s.Text));
            Assert.Equal(PatternAction.Home, p.Steps[^2].Action);
        });

        var info = UnicycleProfile.Instance.ReadFirmware(UnicycleProfile.Page(300, 100, 300, 0, 2))!;
        Assert.True(info is { IsOpen: true, OpenCommands: true, TakesGyroScale: true, DrivesByDistance: true, HoldsWithoutLink: true });
        Assert.Equal("Open firmware 3.0.0", info.Name);
    }

    [Fact]
    public void An_older_firmware_is_not_flown_with_it()
    {
        using var day = Day(TestPattern.Flight6Day, 294);
        var begun = day.Safety.BeginFlight(TestPattern.Flight7Day);
        Assert.False(begun.Success);
        Assert.Contains("3.0.0", begun.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void After_ten_spins_the_arrow_keys_give_the_gyros_scale()
    {
        var kept = new GyroScaleMemory();
        using var day = Day([TestPattern.Flight7TenSpinsLeft, TestPattern.Flight7TenSpinsRight], scales: kept);
        day.Robot.GyroMissesInRuns = true;
        day.Robot.GyroMisses = (0.004, -0.003); // to the left it reads 0.4 % too little: ten turns by its count are 14.5 degrees too many
        day.Begin();
        Assert.True(day.Safety.Status.IsArmed); // no calibration at a wall comes first

        var drives = day.Frames.Count(f => f.Hex.StartsWith("7964", StringComparison.Ordinal) && f.Hex != "7964FFFF0A0D");
        var left = SetStraight(day);
        Assert.InRange(left, 2, 4);
        day.Until(() => day.Said.Any(s => s.StartsWith("Taken. To the left", StringComparison.Ordinal)), 10);
        Assert.Equal(drives, day.Frames.Count(f => f.Hex.StartsWith("7964", StringComparison.Ordinal) && f.Hex != "7964FFFF0A0D")); // the arrow keys drove nothing
        Assert.Empty(Scales(day)); // never in a run
        day.Until(() => !day.Safety.Status.IsRunning, 120);
        day.Until(() => Scales(day).Count == 1, 60);
        Assert.InRange(day.Robot.Scale!.Value.Left, 14, 19); // 0.4 % is 16 of 4000; a press is 5 degrees of 3600
        Assert.Equal(0, day.Robot.Scale!.Value.Right);

        var right = SetStraight(day);
        Assert.InRange(right, 1, 3);
        day.Until(() => !day.Safety.Status.IsRunning, 120);
        day.Until(() => Scales(day).Count == 2, 60);
        Assert.InRange(day.Robot.Scale!.Value.Right, -15, -9); // 0.3 % too much is -12
        Assert.InRange(day.Robot.Scale!.Value.Left, 14, 19);
        Assert.Equal(day.Robot.Scale, kept.Read(day.Connection.Link!.Bike));
        Assert.Equal(2, day.Journal.Snapshot().Count(e => e.Message == "The gyro's scale from the spins"));
    }

    /// <summary>Flight 7, run 1: the up arrow was still pressed as "come home" began, and the app took it for driving by hand.</summary>
    [Fact]
    public void The_up_arrow_pressed_again_is_no_order_to_drive()
    {
        using var day = Day([TestPattern.Flight7TenSpinsLeft]);
        day.Begin();
        SetStraight(day);
        day.Until(() => day.Said.Any(s => s.StartsWith("Taken.", StringComparison.Ordinal)), 10);
        for (var press = 0; press < 3; press++)
        {
            Key(day, new DriveIntent(1, 0));
            day.Idle(700);
        }

        Assert.DoesNotContain(day.Frames, f => f.Hex == "7964FF0F0A0D"); // nothing drove
        day.Until(() => !day.Safety.Status.IsRunning, 120);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    /// <summary>Once the keys have rested, a direction key ends "come home" as ever.</summary>
    [Fact]
    public void A_direction_key_later_on_the_way_home_still_takes_over()
    {
        using var day = Day([TestPattern.Flight7TenSpinsLeft]);
        day.Begin();
        SetStraight(day);
        day.Until(() => day.Said.Any(s => s.StartsWith("Taken.", StringComparison.Ordinal)), 10);
        day.Idle(2500);
        Key(day, new DriveIntent(1, 0));
        Assert.Contains(day.Frames, f => f.Hex == "7964FF0F0A0D");
    }

    [Fact]
    public void With_no_key_for_20_seconds_it_goes_on_and_no_scale_is_told()
    {
        using var day = Day([TestPattern.Flight7TenSpinsLeft]);
        day.Begin();
        day.Until(() => day.Said.Any(s => s.Contains("Left and right arrow", StringComparison.Ordinal)), 400);
        var at = day.Seconds;
        day.Until(() => day.Said.Contains("No key. It goes on."), 30);
        Assert.InRange(day.Seconds - at, 19, 23);
        day.Until(() => !day.Safety.Status.IsRunning, 120);
        day.Idle(5000);
        Assert.Empty(Scales(day));
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void The_whole_day_is_flown_and_each_run_ends_at_home()
    {
        using var day = Day();
        var began = day.Seconds;
        day.Begin();
        var names = TestPattern.Flight7Day.Select(p => p.Name).ToList();
        for (var run = 0; run < names.Count; run++)
        {
            day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == names[run] && s.RunElapsed?.TotalSeconds > 1, 400);
            var from = day.Seconds;
            day.Until(() => !day.Safety.Status.IsRunning, 420);
            output.WriteLine($"{names[run]}: {day.Seconds - from:0} s");
            var (ahead, side, faces) = day.Robot.Place;
            Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{names[run]}: {day.Robot.Place}");
        }

        day.Until(() => !day.Safety.Status.FlightOn, 200);
        output.WriteLine($"minutes: {(day.Seconds - began) / 60:0.0}; {day.Safety.Status.FlightText}");
        Assert.Contains("7 of 7 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Empty(Scales(day)); // nobody pressed a key: nothing is told
    }

    /// <summary>The owner's order for flight 7: after the seven the shows go round until the battery no longer arms; once the eight broke off, without it.</summary>
    [Fact]
    public void The_shows_go_round_until_the_battery_is_low_and_an_eight_that_broke_off_is_left_out()
    {
        using var day = Day(TestPattern.Shows);
        Assert.True(day.Safety.BeginFlight(TestPattern.Shows, TestPattern.Flight7DayAgain).Success);
        Assert.True(day.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        string[] flown = ["Show: the pirouette", "Show: the eight", "Show: the dance", "Show: the pirouette", "Show: the dance", "Show: the pirouette"];
        for (var run = 0; run < flown.Length; run++)
        {
            day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 20 }, 400);
            Assert.Equal(flown[run], day.Safety.Status.PatternName);
            if (run == 1)
            {
                day.Robot.TipOver();
            }

            if (run == 3)
            {
                day.Robot.SetBattery(23.5); // under the 23.8 V of the flights before: it arms, so it flies on
            }

            if (run == 5)
            {
                day.Robot.SetBattery(22.95);
            }

            day.Until(() => !day.Safety.Status.IsRunning, 420);
        }

        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("The flight is flown. The battery is used up.", day.Said);
        Assert.Contains("5 of 6 runs whole, 1 broke off", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }
}
