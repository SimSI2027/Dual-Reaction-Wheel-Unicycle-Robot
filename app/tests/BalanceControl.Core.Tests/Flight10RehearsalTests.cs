using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 10 on the screen (docs/firmware/history/FLIGHT-10.md; the owner's order F25, 2026-12-29): open firmware 3.4.0, three runs of about ten minutes, one start
/// each, in blocks that are said aloud; a run that a fall ended goes on at its next block once the robot is stood up again.
/// </summary>
public sealed class Flight10RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithArcLaw;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight10Day);

    private static readonly EndCue[] Countdown = [EndCue.Five, EndCue.Four, EndCue.Three, EndCue.Two, EndCue.One, EndCue.End];

    private static string[] BlocksOf(TestPattern run) => [.. run.Steps.Where(s => s.Block is not null).Select(s => s.Block!)];

    [Fact]
    public void The_day_is_three_long_runs_in_blocks()
    {
        Assert.Equal(["Flight 10: run A, at speed", "Flight 10: run B, old and new", "Flight 10: run C, the free ride"], TestPattern.Flight10Day.Select(p => p.Name));
        Assert.All(TestPattern.Flight10Day, p => Assert.True(p is { HasBlocks: true, FirstVersion: 350, CalibratesGyro: false, DropsLink: false, Before: null, Approval: TestPattern.FlightApproval }
            && p.RunLimit == TimeSpan.FromSeconds(720) && p.Place!.StartsWith("back right", StringComparison.Ordinal), p.Name));
        Assert.Equal(["hard stops", "turns on the spot", "to and fro", "the slalom", "tight curves", "turns on the spot", "the eight", "circles"], BlocksOf(TestPattern.Flight10AtSpeed));
        Assert.Equal([.. new[] { 5, 6, 6, 5 }.SelectMany(set => new[] { $"the slalom, set {set}", $"tight curves, set {set}", $"the eight, set {set}" })], BlocksOf(TestPattern.Flight10OldAndNew));
        Assert.Equal(["the ride", "turns on the spot", "the ride", "turns on the spot", "the ride", "turns on the spot", "the ride", "turns on the spot", "the ride"], BlocksOf(TestPattern.Flight10FreeRide));
        Assert.All(TestPattern.Flight10DayAgain, p => Assert.Same(TestPattern.Flight10FreeRide, p)); // then on until the battery is low

        foreach (var run in TestPattern.Flight10Day)
        {
            // Every block stands 2 s at most, tells its laws and its set, and ends at home; the run ends with the stand of the beeps.
            for (var at = 0; at < run.Steps.Count; at++)
            {
                if (run.Steps[at].Block is null)
                {
                    continue;
                }

                Assert.True(run.Steps[at] is { Action: PatternAction.Stand } stand && stand.For == TimeSpan.FromSeconds(2), run.Name);
                Assert.Equal([PatternAction.Law, PatternAction.Hold, PatternAction.Radius], run.Steps.Skip(at + 1).Take(3).Select(s => s.Action));
                var end = (run.NextBlock(at) ?? (run.Steps.Count - 1)) - 1;
                Assert.Equal(PatternAction.Home, run.Steps[end].Action);
            }

            Assert.Equal(PatternAction.Stand, run.Steps[^1].Action);
            Assert.Null(run.NextBlock(run.Steps.Count - 1));
        }

        // Old and new in mixed pairs (F26): set 5, set 6, set 6, set 5; the same slalom, curves and eight under each.
        static int[] Sets(TestPattern p) => [.. p.Steps.Where(s => s.Action == PatternAction.Hold).Select(s => s.Amount)];
        Assert.Equal([5, 5, 5, 6, 6, 6, 6, 6, 6, 5, 5, 5], Sets(TestPattern.Flight10OldAndNew));
        Assert.All(Sets(TestPattern.Flight10AtSpeed).Concat(Sets(TestPattern.Flight10FreeRide)), set => Assert.Equal(5, set));

        // Nothing older than 3.5.0 flies them (3.4.0 has no set 6); flight 9's are still there to be chosen.
        using var older = Day(version: UnicycleFirmware.FirstThatRides);
        Assert.False(older.Safety.BeginFlight(TestPattern.Flight10Day).Success);
        Assert.Equal(TestPattern.Flight9Day.Skip(3), TestPattern.FlightFrom("Flight 9: to and fro").List);
        Assert.Equal(TestPattern.Flight10Day.Skip(1), TestPattern.FlightFrom("Flight 10: run B, old and new").List);
    }

    /// <summary>"One run may last up to 12 minutes" (the owner's approval F25): for a pattern in blocks only. By hand the longest run stays 7 minutes.</summary>
    [Fact]
    public void Twelve_minutes_are_for_patterns_in_blocks_only()
    {
        using var day = Day();
        Assert.False(day.Safety.SetRunLimit(TestPattern.LongRunLimit));
        Assert.True(day.Safety.SetRunLimit(TimeSpan.FromSeconds(420)));
        var plain = new TestPattern("long, but no blocks", TestPattern.LongRunLimit, 3, TestPattern.Flight9ToAndFro.Steps) { Approval = TestPattern.FlightApproval, OfFlight4s = true };
        Assert.False(day.Safety.BeginFlight([plain]).Success);
    }

    public static TheoryData<string> EveryRun => [.. TestPattern.Flight10Day.Select(p => p.Name)];

    /// <summary>Each run is flown whole in its twelve minutes, says its blocks in their order, sends only frames the app may send, ends at home and is beeped to its end.</summary>
    [Theory]
    [MemberData(nameof(EveryRun))]
    public void Every_run_is_flown_whole_block_after_block(string name)
    {
        var run = TestPattern.Flight10Day.First(p => p.Name == name);
        using var day = Day([run]);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == name && s.RunElapsed?.TotalSeconds > 1, 400);
        var began = day.Seconds;
        day.Until(() => !day.Safety.Status.IsRunning, 720);
        var took = day.Seconds - began;
        output.WriteLine($"{name}: {took:0} s");
        Assert.InRange(took, 300, 715); // 8 to 12 minutes on the robot; the simulator of the app is quicker than the robot
        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(BlocksOf(run).Select(b => $"{b}."), day.Said.Where(s => BlocksOf(run).Contains(s.TrimEnd('.'))));
        Assert.Equal(Countdown, day.Beeps.Select(b => b.Cue));
        Assert.All(day.Frames, f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(Convert.FromHexString(f.Hex))));
        Assert.Equal(run.Steps.Where(s => s.Action == PatternAction.Hold).Select(s => $"79786701{s.Amount:X2}"), day.Frames.Where(f => f.Hex.StartsWith("79786701", StringComparison.Ordinal)).Select(f => f.Hex[..10]));
        var (ahead, side, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");
    }

    /// <summary>The owner's order F25: "After a fall or a stop the run goes on at the NEXT block: the owner only stands the robot up."</summary>
    [Fact]
    public void A_fall_in_a_block_and_the_run_goes_on_at_the_next_block()
    {
        var run = TestPattern.Flight10AtSpeed;
        using var day = Day([run]);
        day.Begin();
        day.Until(() => day.Said.Contains("to and fro."), 400);
        day.Idle(4000);
        day.Robot.TipOver();
        day.Until(() => !day.Safety.Status.IsRunning, 15);
        Assert.True(day.Safety.Status.FlightOn);
        day.Until(() => day.Said.Contains("That block broke off. Stand it up again: it goes on with the slalom."), 60);
        day.Until(() => day.Said.Contains("It goes on with: the slalom."), 400); // the app arms again by itself, the rig stands the robot up
        var resumed = day.Seconds;
        Assert.DoesNotContain(day.Frames, f => f.At > resumed && f.At < resumed + 4.5 && f.Hex.StartsWith("7978", StringComparison.Ordinal)); // five seconds of standing first: it was just let go
        day.Until(() => !day.Safety.Status.FlightOn, 720);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Single(day.Said, s => s == "hard stops.");
        Assert.Single(day.Said, s => s == "to and fro.");
        Assert.Equal(["the slalom", "tight curves", "turns on the spot", "the eight", "circles"],
            day.Said.SkipWhile(s => s != "It goes on with: the slalom.").Select(s => s.Replace("It goes on with: ", string.Empty, StringComparison.Ordinal).TrimEnd('.')).Where(s => BlocksOf(run).Contains(s)));
        Assert.Equal([EndCue.Stopped, .. Countdown], day.Beeps.Select(b => b.Cue)); // the stop sound at the fall, the beeps at the one planned end
    }

    /// <summary>A fall in the last block: nothing is left to go on with, and the next run follows.</summary>
    [Fact]
    public void A_fall_in_the_last_block_ends_the_run()
    {
        using var day = Day([TestPattern.Flight10FreeRide, TestPattern.Flight10FreeRide]);
        day.Begin();
        day.Until(() => day.Said.Count(s => s == "the ride.") == 5, 720);
        day.Idle(3000);
        day.Robot.TipOver();
        day.Until(() => !day.Safety.Status.IsRunning, 15);
        day.Until(() => day.Said.Any(s => s.StartsWith("That run broke off.", StringComparison.Ordinal)), 60);
        Assert.DoesNotContain(day.Said, s => s.StartsWith("That block broke off.", StringComparison.Ordinal));
    }

    /// <summary>The owner for flight 10 (2026-12-30): "A block that falls twice is left out of that run." The ride falls twice: the turns are left, and the next run has the ride again.</summary>
    [Fact]
    public void A_block_that_falls_twice_is_left_out_of_that_run()
    {
        using var day = Day([TestPattern.Flight10FreeRide, TestPattern.Flight10FreeRide]);
        day.Begin();
        for (var fall = 1; fall <= 2; fall++)
        {
            var rides = fall;
            day.Until(() => day.Said.Count(s => s == "the ride.") == rides, 720);
            day.Idle(3000);
            day.Robot.TipOver();
            day.Until(() => !day.Safety.Status.IsRunning, 15);
            day.Until(() => day.Said.Count(s => s == "That block broke off. Stand it up again: it goes on with turns on the spot.") == rides, 60);
        }

        day.Until(() => day.Said.Any(s => s.StartsWith("Whole.", StringComparison.Ordinal)), 720);
        Assert.Equal(2, day.Said.Count(s => s == "the ride."));
        Assert.Equal(4, day.Said.Count(s => s is "turns on the spot." or "It goes on with: turns on the spot."));
        day.Until(() => day.Said.Count(s => s == "the ride.") == 3, 400); // the next run begins anew
    }

    /// <summary>"Run C goes round until the app no longer arms or I say stop": breaking off in its last block twice does not take it from the later rounds.</summary>
    [Fact]
    public void The_free_ride_goes_round_also_after_it_broke_off_twice()
    {
        using var day = new FlightDayRig(output, Version, [TestPattern.Flight10FreeRide]);
        day.Begin(again: true);
        for (var run = 1; run <= 2; run++)
        {
            var rides = 5 * run;
            day.Robot.SetBattery(24.5);
            day.Until(() => day.Said.Count(s => s == "the ride.") == rides, 1000);
            day.Idle(3000);
            day.Robot.TipOver();
            day.Until(() => !day.Safety.Status.IsRunning, 15);
        }

        day.Robot.SetBattery(24.5);
        day.Until(() => day.Said.Count(s => s == "the ride.") == 11, 400);
        Assert.True(day.Safety.Status.FlightOn);
    }

    /// <summary>
    /// "The app's lean stop no longer cuts in before the robot's own front to back while it brakes" (the owner's approval F25): in a pattern made for 3.4.0 the
    /// app's stop front to back is 7° further out than sideways, beyond the robot's own 20°; sideways it stays at 14°.
    /// </summary>
    [Fact]
    public void Front_to_back_the_apps_lean_stop_is_beyond_the_robots_own()
    {
        Assert.Equal(21.0, SafetyController.LeanStopInArcs + SafetyController.FrontToBackMore);
        using var day = Day([TestPattern.Flight10AtSpeed]);
        day.Begin();
        day.Until(() => day.Said.Contains("hard stops."), 400);
        Assert.Equal(SafetyController.LeanStopInArcs, day.Safety.Status.LeanStop);
    }
}
