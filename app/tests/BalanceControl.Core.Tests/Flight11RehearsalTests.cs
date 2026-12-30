using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 11 on the screen (docs/firmware/FLIGHT-11.md; the owner's order F27, 2026-12-30): open firmware 3.6.0, three long runs under its set 7, the slalom
/// also under set 5 in pairs; as many turns to the left as to the right; the yardstick for "forward" at every start; a hit ends the figure.
/// </summary>
public sealed class Flight11RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithRoom;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight11Day);

    private static string[] BlocksOf(TestPattern run) => [.. run.Steps.Where(s => s.Block is not null).Select(s => s.Block!)];

    [Fact]
    public void The_day_is_three_long_runs_under_set_7()
    {
        Assert.Equal(360, Version);
        Assert.Same(TestPattern.Flight11Day, TestPattern.FlightDay);
        Assert.Equal(["Flight 11: run A, arcs and room", "Flight 11: run B, set 7 and set 5", "Flight 11: run C, the free ride"], TestPattern.FlightDay.Select(p => p.Name));
        Assert.All(TestPattern.FlightDay, p => Assert.True(p is { HasBlocks: true, FirstVersion: Version, CalibratesGyro: false, DropsLink: false, Before: null, Approval: TestPattern.FlightApproval }
            && p.RunLimit == TimeSpan.FromSeconds(720) && p.Place!.StartsWith("back, in the middle", StringComparison.Ordinal), p.Name));
        Assert.Equal(["turns on the spot", "the slalom", "tight curves", "to and fro", "hard stops", "the eight", "circles"], BlocksOf(TestPattern.Flight11ArcsAndRoom));
        Assert.Equal(["the slalom, set 7", "the slalom, set 5", "the slalom, set 5", "the slalom, set 7", "turns on the spot", "tight curves"], BlocksOf(TestPattern.Flight11SevenAndFive));
        Assert.Equal(["the ride", "turns on the spot", "the ride", "turns on the spot", "the ride", "turns on the spot", "the ride"], BlocksOf(TestPattern.Flight11FreeRide));
        Assert.All(TestPattern.Flight11DayAgain, p => Assert.Same(TestPattern.Flight11FreeRide, p));

        static int[] Sets(TestPattern p) => [.. p.Steps.Where(s => s.Action == PatternAction.Hold).Select(s => s.Amount)];
        Assert.Equal([7, 5, 5, 7, 7, 7], Sets(TestPattern.Flight11SevenAndFive));
        Assert.All(Sets(TestPattern.Flight11ArcsAndRoom).Concat(Sets(TestPattern.Flight11FreeRide)), set => Assert.Equal(7, set));

        foreach (var run in TestPattern.FlightDay)
        {
            // "As many turns left as right": what a run turns to one side it turns to the other, on the spot and in its arcs.
            Assert.Equal(0, run.Steps.Where(s => s.Action is PatternAction.Turn or PatternAction.Arc).Sum(s => s.Amount));
            for (var at = 0; at < run.Steps.Count; at++)
            {
                if (run.Steps[at].Block is null)
                {
                    continue;
                }

                Assert.Equal([PatternAction.Law, PatternAction.Hold, PatternAction.Radius], run.Steps.Skip(at + 1).Take(3).Select(s => s.Action));
                Assert.Equal(PatternAction.Home, run.Steps[(run.NextBlock(at) ?? (run.Steps.Count - 1)) - 1].Action);
            }
        }

        // Nothing older than 3.6.0 flies them (3.5.0 has no set 7); flight 10's are still there to be chosen.
        using var older = Day(version: UnicycleFirmware.FirstWithArcLaw);
        Assert.False(older.Safety.BeginFlight(TestPattern.FlightDay).Success);
        Assert.Equal(TestPattern.Flight10Day.Skip(1), TestPattern.FlightFrom("Flight 10: run B, old and new").List);
        Assert.Equal(TestPattern.Flight11Day.Skip(2), TestPattern.FlightFrom("Flight 11: run C, the free ride").List);
    }

    public static TheoryData<string> EveryRun => [.. TestPattern.Flight11Day.Select(p => p.Name)];

    /// <summary>Each run is flown whole in its twelve minutes, says its blocks in their order, tells each block's set, sends only frames the app may send and ends at home.</summary>
    [Theory]
    [MemberData(nameof(EveryRun))]
    public void Every_run_is_flown_whole_block_after_block(string name)
    {
        var run = TestPattern.Flight11Day.First(p => p.Name == name);
        using var day = Day([run]);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == name && s.RunElapsed?.TotalSeconds > 1, 400);
        var began = day.Seconds;
        day.Until(() => !day.Safety.Status.IsRunning, 720);
        output.WriteLine($"{name}: {day.Seconds - began:0} s");
        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(BlocksOf(run).Select(b => $"{b}."), day.Said.Where(s => BlocksOf(run).Contains(s.TrimEnd('.'))));
        Assert.All(day.Frames, f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(Convert.FromHexString(f.Hex))));
        Assert.Equal(run.Steps.Where(s => s.Action == PatternAction.Hold).Select(s => $"79786701{s.Amount:X2}"), day.Frames.Where(f => f.Hex.StartsWith("79786701", StringComparison.Ordinal)).Select(f => f.Hex[..10]));
        Assert.DoesNotContain(day.Said, s => s.StartsWith("It hit something", StringComparison.Ordinal));
        var (ahead, side, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");
    }

    /// <summary>The owner's order F27: "After a hit it says so, stops the figure and does not drive on as if it knew its place."</summary>
    [Fact]
    public void A_hit_ends_the_figure_and_the_run_goes_on_at_the_next_block()
    {
        var run = TestPattern.Flight11ArcsAndRoom;
        using var day = Day([run]);
        day.Robot.Room = (1.5, 0.5, 0.65, 0.65); // a wall 1.5 m ahead: the slalom needs 2.5
        day.Begin();
        day.Until(() => day.Said.Contains("the slalom."), 400);
        var slalom = day.Seconds;
        day.Until(() => !day.Safety.Status.IsRunning, 60);
        Assert.True(day.Safety.Status.FlightOn);
        Assert.Contains(day.Journal.Snapshot(), e => e.Message == "Stop and disarm: It hit something");
        day.Until(() => day.Said.Contains("It hit something, so the figure is off. Stand it up at the start: it goes on with tight curves."), 60);
        Assert.DoesNotContain(day.Frames, f => f.Hex.StartsWith("79786400", StringComparison.Ordinal) && f.At > slalom); // no "come home" from a place it no longer knows
        day.Robot.Room = null;
        day.Until(() => day.Said.Contains("It goes on with: tight curves."), 400);
        day.Until(() => !day.Safety.Status.FlightOn, 720);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Single(day.Said, s => s == "the slalom.");

        // The yardstick: the second start is held against the first, and written down.
        Assert.Contains(day.Journal.Snapshot(), e => e.Message == "Forward: the first start");
        Assert.Contains(day.Journal.Snapshot(), e => e.Message == "Forward at this start");
        Assert.NotNull(day.Safety.ForwardOff);
    }

    /// <summary>An older pattern, or an older firmware, is not ended by a wall: the firmware's own way with one stays (it rolls back and stands).</summary>
    [Fact]
    public void A_wall_ends_no_figure_of_flight_10()
    {
        using var day = new FlightDayRig(output, UnicycleFirmware.FirstWithArcLaw, [TestPattern.Flight10AtSpeed]);
        day.Robot.Room = (1.0, 0.35, 1.0, 0.35);
        day.Begin();
        day.Until(() => day.Said.Contains("turns on the spot."), 400);
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message == "Stop and disarm: It hit something");
        Assert.True(day.Safety.Status.IsRunning);
    }
}
