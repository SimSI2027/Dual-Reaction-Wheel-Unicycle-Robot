using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 12 on the screen (docs/firmware/history/FLIGHT-12.md; the owner's order F28, 2026-12-30): open firmware 3.7.0 and its set 8. Run A, the best of set 8, begun with
/// the drive's sound at 20 and at 10 kHz; run B, the limit run, in five ladders ("harder step by step until it fails twice, then the next; at most 12 falls"); run C,
/// the free ride, "leaning at 80 % of what B held".
/// </summary>
public sealed class Flight12RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithLean;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight12Day);

    private static string[] BlocksOf(TestPattern run) => [.. run.Steps.Where(s => s.Block is not null).Select(s => s.Block!)];

    /// <summary>The robot is pushed over once the block that is said next has begun to roll.</summary>
    private static void FallsIn(FlightDayRig day, string said)
    {
        day.Until(() => day.Said.Contains(said), 400);
        var rolls = day.Frames.Count(f => f.Hex.StartsWith("797865", StringComparison.Ordinal));
        day.Until(() => day.Frames.Count(f => f.Hex.StartsWith("797865", StringComparison.Ordinal)) > rolls, 400);
        day.Robot.TipOver();
        day.Until(() => !day.Safety.Status.IsRunning, 60);
    }

    private static string[] Limits(FlightDayRig day) => [.. day.Frames.Where(f => f.Hex.StartsWith("797869", StringComparison.Ordinal)).Select(f => f.Hex[6..10])];

    [Fact]
    public void The_day_is_the_best_of_set_8_the_limit_run_and_the_free_ride()
    {
        Assert.Equal(370, Version);
        Assert.Same(TestPattern.Flight14MapDay, TestPattern.FlightDay); // (F32: flight 14's one run is the day now; flight 12's stay in the list)
        Assert.Equal(["Flight 12: run A, the best of set 8", "Flight 12: run B, the limit run", "Flight 12: run C, the free ride"], TestPattern.Flight12Day.Select(p => p.Name));
        Assert.All(TestPattern.Flight12Day, p => Assert.True(p is { HasBlocks: true, FirstVersion: Version, CalibratesGyro: false, DropsLink: false, Before: null, Approval: TestPattern.FlightApproval }
            && p.RunLimit == TimeSpan.FromSeconds(720) && p.Place!.StartsWith("back, in the middle", StringComparison.Ordinal), p.Name));
        Assert.Equal(["the sound at 20 kilohertz", "the sound at 10 kilohertz", "hard stops", "the long lean", "the slalom", "tight curves", "turns on the spot", "circles to the left",
            "circles to the right", "the spiral"], BlocksOf(TestPattern.Flight12Best));
        Assert.Equal(["the ride", "turns on the spot", "the ride"], BlocksOf(TestPattern.Flight12FreeRide));
        Assert.All(TestPattern.Flight12DayAgain, p => Assert.Same(TestPattern.Flight12FreeRide, p));
        Assert.All(TestPattern.Flight12Day.SelectMany(p => p.Steps).Where(s => s.Action == PatternAction.Hold), s => Assert.Equal(8, s.Amount));

        // Falls are the purpose only where a limit is told: run A flies under the stops of every flight.
        Assert.False(TestPattern.Flight12Best.LimitRun);
        Assert.True(TestPattern.Flight12Limits.LimitRun);
        Assert.True(TestPattern.Flight12FreeRide.LimitRun);
        Assert.Equal(12, TestPattern.Flight12Limits.FallsMost);
        Assert.Equal(3, TestPattern.Flight12Best.FallsMost); // the owner, 2026-12-31: then run B all the same
        Assert.Equal([20, 10, 0, 0, 0, 0, 0, 0, 0, 0], TestPattern.Flight12Best.Steps.Where(s => s.Action == PatternAction.Pwm).Select(s => s.Amount));

        // Run B: five ladders, each rung harder than the one before it, each rung a block that tells its limit, ends it and comes home.
        var rungs = TestPattern.Flight12Limits.Steps.Where(s => s.Block is not null).ToList();
        Assert.All(rungs, r => Assert.NotNull(r.Ladder));
        Assert.Equal([TestPattern.LadderStop, TestPattern.LadderSlow, TestPattern.LadderLong, TestPattern.LadderSpeed, TestPattern.LadderTight, TestPattern.LadderCatch], rungs.Select(r => r.Ladder!).Distinct());
        Assert.Equal([5, 4, 5, 3, 2, 7], rungs.GroupBy(r => r.Ladder).Select(g => g.Count())); // (the hard stop to 20 degrees: the owner, 2026-12-31)
        Assert.Equal([3, 2, 3, 3, 3, 1], rungs.GroupBy(r => r.Ladder).Select(g => TestPattern.Flight12Limits.Steps.SkipWhile(s => !ReferenceEquals(s, g.First())).ElementAt(1).Amount & 15)); // the driving law: the slow stop rolls at 0.33 m/s
        Assert.All(rungs.GroupBy(r => r.Ladder), g => Assert.Equal(g.Select(r => r.Rung).OrderBy(v => v), g.Select(r => r.Rung)));
        Assert.Equal("the hard stop, 12 degrees", rungs[0].Block);
        Assert.Equal("the tightest circle, 12 centimetres", rungs[18].Block);
        Assert.Equal("the catch, 10 degrees", rungs[^1].Block);
        var run = TestPattern.Flight12Limits;
        for (var at = 0; at < run.Steps.Count; at++)
        {
            if (run.Steps[at].Block is null)
            {
                continue;
            }

            var end = run.NextBlock(at) ?? (run.Steps.Count - 1);
            var block = run.Steps.Skip(at).Take(end - at).ToList();
            Assert.Equal([PatternAction.Law, PatternAction.Hold, PatternAction.Radius], block.Skip(1).Take(3).Select(s => s.Action));
            Assert.Equal(run.Steps[at].Ladder == TestPattern.LadderCatch ? 2 : 1, block.Count(s => s is { Action: PatternAction.Limit, Amount: not 0 }));
            Assert.Equal([PatternAction.Rolled, PatternAction.Limit, PatternAction.Home], block.TakeLast(3).Select(s => s.Action)); // the limit is over before it comes home
            Assert.Equal(0, block[^2].Amount);
        }

        // Every limit a pattern can tell is one the app may send.
        Assert.All(TestPattern.Flight12Day.SelectMany(p => p.Steps).Where(s => s is { Action: PatternAction.Limit, OfLadder: null }),
            s => Assert.Null(UnicycleFrameCodec.ForbiddenReason(UnicycleFrameCodec.Find(BalanceControl.Core.Protocol.DriveCommand.Limit(s.Amount >> 8, s.Amount & 0xFF)).Bytes.ToArray())));

        // Nothing older than 3.7.0 flies them (3.6.0 has no set 8 and no limit run); flight 11's are still there to be chosen.
        using var older = Day(version: UnicycleFirmware.FirstWithRoom);
        Assert.False(older.Safety.BeginFlight(TestPattern.Flight12Day).Success);
        Assert.Equal(TestPattern.Flight11Day.Skip(1), TestPattern.FlightFrom("Flight 11: run B, set 7 and set 5").List);
        Assert.Equal(TestPattern.Flight12Day.Skip(2), TestPattern.FlightFrom("Flight 12: run C, the free ride").List);
    }

    public static TheoryData<string> EveryRun => [.. TestPattern.Flight12Day.Select(p => p.Name)];

    /// <summary>Each run is flown whole in its twelve minutes, says its blocks in their order, sends only frames the app may send and ends at home.</summary>
    [Theory]
    [MemberData(nameof(EveryRun))]
    public void Every_run_is_flown_whole_block_after_block(string name)
    {
        var run = TestPattern.Flight12Day.First(p => p.Name == name);
        using var day = Day([run]);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == name && s.RunElapsed?.TotalSeconds > 1, 400);
        var began = day.Seconds;
        day.Until(() => !day.Safety.Status.IsRunning, 720);
        output.WriteLine($"{name}: {day.Seconds - began:0} s");
        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(BlocksOf(run).Select(b => $"{b}."), day.Said.Select(s => s[(s.LastIndexOf(". ", StringComparison.Ordinal) + 1)..].TrimStart()).Where(s => BlocksOf(run).Contains(s.TrimEnd('.'))));
        Assert.All(day.Frames, f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(Convert.FromHexString(f.Hex))));
        Assert.All(day.Frames.Where(f => f.Hex.StartsWith("79786701", StringComparison.Ordinal)), f => Assert.Equal("7978670108", f.Hex[..10]));
        var (ahead, side, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");

        if (run == TestPattern.Flight12Best)
        {
            Assert.Empty(Limits(day)); // no limit run: the stops of every flight
            Assert.Equal(["0014", "000A", "0014"], day.Frames.Where(f => f.Hex.StartsWith("79786B", StringComparison.Ordinal)).Select(f => f.Hex[6..10])); // 20 kHz, 10 kHz, and 20 again for the rest
            Assert.Equal(20, day.Robot.Pwm);
        }
        else if (run == TestPattern.Flight12Limits)
        {
            // Every rung told its limit and ended it: 26 rungs, the catch twice each.
            var told = run.Steps.Where(s => s.Action == PatternAction.Limit).Select(s => $"{s.Amount >> 8:X2}{s.Amount & 0xFF:X2}").ToArray();
            Assert.Equal(told, Limits(day));
            Assert.Equal((0, 0), day.Robot.Limit);
            Assert.Equal(20, day.Safety.LadderHeld(TestPattern.LadderStop));
            Assert.Equal(23, day.Safety.LadderHeld(TestPattern.LadderSlow));
            Assert.Equal(20, day.Safety.LadderHeld(TestPattern.LadderLong));
            Assert.Equal(11, day.Safety.LadderHeld(TestPattern.LadderSpeed));
            Assert.Equal(18, day.Safety.LadderHeld(TestPattern.LadderTight));
            Assert.Equal(10, day.Safety.LadderHeld(TestPattern.LadderCatch));
            Assert.Contains("The hard stop held 20 degrees. the slow stop, 14 degrees.", day.Said);
            Assert.Contains(day.Said, s => s.StartsWith("The catch held 10 degrees. ", StringComparison.Ordinal));
        }
        else
        {
            // Run C by itself: run B held nothing in this session, so no limit is told and the ride is flown on the firmware's own plan.
            Assert.All(Limits(day), l => Assert.Equal("0000", l));
        }
    }

    /// <summary>The owner's order F28: "harder step by step until it fails twice, then the next", and run C leans "at 80 % of what B held".</summary>
    [Fact]
    public void A_ladder_ends_after_two_falls_and_the_free_ride_leans_by_what_held()
    {
        using var day = Day([TestPattern.Flight12Limits, TestPattern.Flight12FreeRide]);
        day.Begin();
        FallsIn(day, "the hard stop, 16 degrees.");
        FallsIn(day, "It goes on with: the hard stop, 18 degrees.");

        // Two rungs of the hard stop broke off: it held the 14 degrees it flew whole before them, and the next ladder follows.
        day.Until(() => day.Said.Contains("The hard stop held 14 degrees. It goes on with: the slow stop, 14 degrees."), 400);
        Assert.Equal(14, day.Safety.LadderHeld(TestPattern.LadderStop));
        day.Until(() => day.Said.Contains("the ride."), 2400);
        Assert.Equal(11, day.Safety.LadderHeld(TestPattern.LadderSpeed));

        // Run C: 80 % of 14 degrees front to back is 11 (the long lean held 20, the lower of the two counts), 80 % of 11 into an arc is 8. Each ride tells them at
        // its beginning and again after every "come home" but its last, five times: the way home ends a limit run, and no 69 00 00 is needed.
        day.Until(() => !day.Safety.Status.FlightOn, 900);
        var ride = Limits(day).SkipWhile(l => l != "010B").ToArray();
        Assert.Equal(Enumerable.Repeat(new[] { "010B", "0208" }, 10).SelectMany(x => x), ride);
        Assert.Equal((0, 0), day.Robot.Limit);
        Assert.False(day.Safety.LimitWide);
        Assert.Contains("2 of 2 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    /// <summary>
    /// The gate after part 4: what a ladder held counts for the free ride only below its first rung that broke, and never for more than 12 degrees front to back
    /// (simulated, a ride that plans 14 ends at the wheel-speed stop in half the runs).
    /// </summary>
    [Fact]
    public void A_rung_flown_whole_above_one_that_broke_does_not_count_for_the_ride()
    {
        using var day = Day([TestPattern.Flight12Limits, TestPattern.Flight12FreeRide]);
        day.Begin();
        FallsIn(day, "the hard stop, 14 degrees.");
        day.Until(() => day.Said.Contains("It goes on with: the hard stop, 16 degrees."), 400);
        FallsIn(day, "the hard stop, 18 degrees.");
        day.Until(() => day.Said.Contains("The hard stop held 16 degrees. It goes on with: the slow stop, 14 degrees."), 400);
        Assert.Equal(16, day.Safety.LadderHeld(TestPattern.LadderStop)); // the highest rung flown whole: for the map
        Assert.Equal(12, day.Safety.LadderSure(TestPattern.LadderStop)); // below the first that broke: for the ride

        day.Until(() => !day.Safety.Status.FlightOn, 3400);
        Assert.Equal(20, day.Safety.LadderSure(TestPattern.LadderLong));
        var ride = Limits(day).SkipWhile(l => l != "0109").ToArray(); // 80 % of 12 is 9
        Assert.Equal(Enumerable.Repeat(new[] { "0109", "0208" }, 10).SelectMany(x => x), ride);
    }

    [Fact]
    public void The_ride_leans_twelve_degrees_at_most()
    {
        using var day = Day([TestPattern.Flight12Limits, TestPattern.Flight12FreeRide]);
        day.Begin();
        day.Until(() => !day.Safety.Status.FlightOn, 3400);
        Assert.Equal(20, day.Safety.LadderSure(TestPattern.LadderStop)); // 80 % would be 16
        var ride = Limits(day).TakeLast(20).ToArray(); // (the hard stop's first rung tells 12 degrees too)
        Assert.Equal(Enumerable.Repeat(new[] { "010C", "0208" }, 10).SelectMany(x => x), ride);
    }

    /// <summary>The gate: the app's wide stops (27 and 34 degrees) hold only while a limit is told, and three seconds longer, as the firmware's own.</summary>
    [Fact]
    public void The_wide_stops_hold_only_while_a_limit_is_told()
    {
        using var day = Day([TestPattern.Flight12Limits]);
        day.Begin();
        day.Until(() => day.Said.Contains("the hard stop, 12 degrees."), 400);
        day.Until(() => day.Frames.Any(f => f.Hex.StartsWith("797865", StringComparison.Ordinal)), 60);
        var at = day.Seconds;
        day.Until(() => day.Seconds > at + 0.3, 1);
        Assert.False(day.Safety.LimitWide);
        Assert.Equal(SafetyController.LeanStopInArcs, day.Safety.Status.LeanStop); // it drives its 125 cm ahead under the stops of every flight
        day.Until(() => Limits(day).Contains("010C"), 60);
        Assert.True(day.Safety.LimitWide);
        Assert.Equal(SafetyController.LeanStopInLimitRun, day.Safety.Status.LeanStop);
        day.Until(() => Limits(day).Contains("0000"), 60);
        Assert.True(day.Safety.LimitWide); // the firmware lets its wide stops go within three seconds: the app's stay behind them
        at = day.Seconds;
        day.Until(() => day.Seconds > at + 3.2, 4);
        Assert.False(day.Safety.LimitWide);
        Assert.Equal(SafetyController.LeanStopInArcs, day.Safety.Status.LeanStop);
    }

    /// <summary>The gate: a limit is confirmed by the robot's own word (note 30); a frame that was lost is asked again.</summary>
    [Fact]
    public void A_limit_that_was_lost_is_asked_again()
    {
        using var day = Day([TestPattern.Flight12Limits]);
        day.Robot.LimitDeaf = 1;
        day.Begin();
        day.Until(() => day.Said.Contains("the hard stop, 14 degrees."), 400);
        Assert.Equal(["010C", "010C", "0000"], Limits(day).Take(3));
        Assert.Equal(12, day.Safety.LadderHeld(TestPattern.LadderStop));
    }

    /// <summary>... and a rung whose limit the robot never confirmed does not count as held, though it was flown whole.</summary>
    [Fact]
    public void A_rung_whose_limit_was_not_confirmed_does_not_count()
    {
        using var day = Day([TestPattern.Flight12Limits]);
        day.Robot.LimitNotes = false;
        day.Begin();
        day.Until(() => day.Said.Contains("the hard stop, 16 degrees."), 600);
        Assert.Equal(["010C", "010C", "010C", "0000"], Limits(day).Take(4));
        Assert.Null(day.Safety.LadderHeld(TestPattern.LadderStop));
        Assert.Equal(0, day.Safety.LadderSure(TestPattern.LadderStop));
    }

    /// <summary>
    /// The gate: after a gap in the link that the app rides out no page is turned, and the decoder made for the new link read the leans of a limit run at half. It is
    /// told what the controller holds; and page 2, whose third number can be 200, no longer takes it back.
    /// </summary>
    [Fact]
    public void The_wide_leans_are_read_after_a_gap_in_the_link_and_after_page_two()
    {
        var decoder = new UnicycleStatusDecoder();
        var frame = UnicycleFastData.Data(4, 7, 24.0, -18.5, 0, 0, 0, 0, 0, 0, 0, wide: true);
        var narrow = Assert.IsType<FastDataFrame>(Assert.Single(decoder.Decode(frame)));
        decoder.Knows(new FirmwareInfo { Version = Version, ZeroRoll = 0, ZeroPitch = 0 });
        var wide = Assert.IsType<FastDataFrame>(Assert.Single(decoder.Decode(frame)));
        Assert.Equal(12.0, narrow.Roll, 3);
        Assert.Equal(24.0, wide.Roll, 3);
        _ = decoder.Decode(System.Text.Encoding.ASCII.GetBytes("A:0.0B:0.0C:25.00VD:0E:0F:0G620H560I200J250K300\r\n"));
        var still = Assert.IsType<FastDataFrame>(Assert.Single(decoder.Decode(frame)));
        Assert.Equal(wide.Roll, still.Roll, 3);
    }

    /// <summary>The owner, 2026-12-31: "if run A breaks off three blocks, go on to run B all the same".</summary>
    [Fact]
    public void Three_blocks_that_broke_off_end_run_A_and_run_B_follows()
    {
        using var day = Day([TestPattern.Flight12Best, TestPattern.Flight12Limits]);
        day.Begin();
        FallsIn(day, "hard stops.");
        FallsIn(day, "It goes on with: the long lean.");
        FallsIn(day, "It goes on with: the slalom.");
        day.Until(() => day.Said.Any(s => s.StartsWith("3 falls: this run is over. ", StringComparison.Ordinal) && s.Contains("run B", StringComparison.Ordinal)), 200);
        day.Until(() => day.Said.Contains("the hard stop, 12 degrees."), 400);
        Assert.True(day.Safety.Status.FlightOn);
        Assert.DoesNotContain(day.Said, s => s.Contains("tight curves", StringComparison.Ordinal));
    }

    /// <summary>The owner, 2026-12-31: "if 20 kHz makes the robot stand rougher than 10, fly the rest at 10". Chosen in the middle of a run, told by the next block, once.</summary>
    [Fact]
    public void The_rest_of_the_flight_can_be_flown_at_ten_kilohertz()
    {
        using var day = Day([TestPattern.Flight12Best, TestPattern.Flight12FreeRide]);
        day.Begin();
        day.Until(() => day.Said.Contains("hard stops."), 400);
        day.Until(() => day.Robot.Pwm == 20, 30);
        day.Safety.ChooseRestPwm(10);
        day.Until(() => !day.Safety.Status.FlightOn, 1600);
        Assert.Equal(["0014", "000A", "0014", "000A"], day.Frames.Where(f => f.Hex.StartsWith("79786B", StringComparison.Ordinal)).Select(f => f.Hex[6..10]));
        Assert.Equal(10, day.Robot.Pwm);
        Assert.Throws<ArgumentOutOfRangeException>(() => day.Safety.ChooseRestPwm(15));
    }

    /// <summary>"At most 12 falls": the run is over with its twelfth block that broke off.</summary>
    [Fact]
    public void Twelve_falls_end_the_limit_run()
    {
        var short12 = TestPattern.Flight12Limits with { FallsMost = 3 };
        using var day = Day([short12]);
        day.Begin();
        foreach (var rung in new[] { "the hard stop, 12 degrees.", "It goes on with: the hard stop, 14 degrees.", "The hard stop held no rung. It goes on with: the slow stop, 14 degrees." })
        {
            FallsIn(day, rung);
        }

        day.Until(() => day.Said.Contains("3 falls: this run is over. The flight is flown."), 200);
        Assert.False(day.Safety.Status.FlightOn);
        Assert.DoesNotContain(day.Said, s => s.Contains("the slow stop, 17 degrees", StringComparison.Ordinal));
    }
}
