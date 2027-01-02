using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 13 on the screen (docs/firmware/history/FLIGHT-13.md; the owner's order F29, 2026-12-31): open firmware 3.8.0 and its set 9. Run A, the drive and the lean; run
/// B, circles; run C, the catch, spins and dials; run D, the free ride. Every block tells the landing: the fence is the firmware's.
/// </summary>
public sealed class Flight13RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithFence;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight13Day);

    private static string[] BlocksOf(TestPattern run) => [.. run.Steps.Where(s => s.Block is not null).Select(s => s.Block!)];

    private static string[] Of(FlightDayRig day, string command) => [.. day.Frames.Where(f => f.Hex.StartsWith(command, StringComparison.Ordinal)).Select(f => f.Hex[6..10])];

    [Fact]
    public void The_day_is_the_lean_circles_the_rest_and_the_free_ride()
    {
        Assert.Equal(380, Version);
        Assert.Same(TestPattern.Flight14MapDay, TestPattern.FlightDay); // (F32: flight 14's one run is the day now; flight 13's stay in the list)
        Assert.Equal(["Flight 13: run A, the drive and the lean", "Flight 13: run B, circles", "Flight 13: run C, the catch, spins and dials", "Flight 13: run D, the free ride"],
            TestPattern.Flight13Day.Select(p => p.Name));
        Assert.All(TestPattern.Flight13Day, p => Assert.True(p.FirstVersion == Version && p.RunLimit == TestPattern.LongRunLimit && p.HasBlocks));
        Assert.All(TestPattern.FlightFrom(TestPattern.Flight13Day[0].Name).Again, p => Assert.Same(TestPattern.Flight13FreeRide, p));
        Assert.Equal(TestPattern.Flight13Day, TestPattern.FlightFrom(TestPattern.Flight13Day[0].Name).List);

        // Every block tells the landing, 315 cm ahead, 45 behind, 60 to either side, and then "every rule as built"; a block under set 9 only.
        foreach (var run in TestPattern.Flight13Day)
        {
            var steps = run.Steps.ToList();
            foreach (var at in Enumerable.Range(0, steps.Count).Where(k => steps[k].Block is not null))
            {
                var next = steps.FindIndex(at + 1, s => s.Block is not null);
                var block = steps.GetRange(at, (next < 0 ? steps.Count : next) - at);
                Assert.Equal([0x0C3F, 0x0D09, 0x0E0C, 0x0F0C, 0xFFFF], block.Where(s => s.Action == PatternAction.Dial).Take(5).Select(s => s.Amount));
                Assert.Equal(9, block.Single(s => s.Action == PatternAction.Hold).Amount);
            }
        }

        // The dials a block moves: the sprint's speed for a rung of the lean, the planned lean with the room kept, how quickly an arc gets fast. Nothing else.
        var moved = TestPattern.Flight13Day.SelectMany(p => p.Steps).Where(s => s.Action == PatternAction.Dial && s.Amount >> 8 < 12).Select(s => s.Amount >> 8).Distinct().Order();
        Assert.Equal([6, 7, 8, 9, 11], moved);
    }

    public static TheoryData<string> EveryRun => [.. TestPattern.Flight13Day.Select(p => p.Name)];

    /// <summary>Each run is flown whole in its twelve minutes, says its blocks in their order, sends only frames the app may send and ends at home.</summary>
    [Theory]
    [MemberData(nameof(EveryRun))]
    public void Every_run_is_flown_whole_block_after_block(string name)
    {
        var run = TestPattern.Flight13Day.First(p => p.Name == name);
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
        Assert.All(day.Frames.Where(f => f.Hex.StartsWith("79786701", StringComparison.Ordinal)), f => Assert.Equal("7978670109", f.Hex[..10])); // set 9 only
        Assert.Empty(Of(day, "79786A")); // 3.8.0 has no frame for a true place
        var (ahead, side, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");

        // The landing is told in every block, and every dial the run sends is one of the pattern's own.
        var blocks = BlocksOf(run).Length;
        var dials = Of(day, "79786C");
        Assert.Equal(blocks, dials.Count(d => d == "0C3F"));
        Assert.Equal(blocks, dials.Count(d => d == "0D09"));
        Assert.Equal(blocks, dials.Count(d => d == "FFFF"));
        var own = run.Steps.Where(s => s.Action == PatternAction.Dial).Select(s => $"{s.Amount >> 8:X2}{s.Amount & 0xFF:X2}").ToArray();
        Assert.Equal(own, dials);
    }

    /// <summary>The owner's additions of the day (2027-01-01): "No run starts unless the robot has confirmed the fence", and "Set it down straight" before every start.</summary>
    [Fact]
    public void Nothing_drives_until_the_robot_has_confirmed_the_fence()
    {
        Assert.All(TestPattern.Flight13Day, p => Assert.EndsWith(" Set it down straight.", p.Called, StringComparison.Ordinal));
        Assert.DoesNotContain("straight", TestPattern.Flight12Day[0].Called, StringComparison.Ordinal);
        using var day = Day();
        day.Robot.IgnoresLanding = true;
        day.Begin();
        day.Until(() => day.Said.Any(s => s.Contains("did not confirm the fence", StringComparison.Ordinal)), 400);
        day.Until(() => !day.Safety.Status.IsRunning, 5);
        Assert.False(day.Safety.Status.FlightOn);
        Assert.Equal(5, Of(day, "79786C").Length); // the first side, five times, and no other
        Assert.Empty(Of(day, "797865"));
        Assert.Empty(Of(day, "797810"));
        Assert.Contains(day.Said, s => s.Contains("Set it down straight.", StringComparison.Ordinal));
    }

    /// <summary>"If it ever leaves the landing by its own count ... the day stops there."</summary>
    [Fact]
    public void A_robot_outside_by_its_own_count_ends_the_day()
    {
        using var day = Day();
        day.Begin();
        day.Until(() => day.Safety.Status.IsRunning && Of(day, "79786C").Length >= 5, 400);
        day.Robot.SaysFurtherLeft = 64;
        day.Until(() => !day.Safety.Status.IsRunning, 10);
        Assert.False(day.Safety.Status.FlightOn);
        Assert.Contains(day.Said, s => s.Contains("It left the landing. The day stops here.", StringComparison.Ordinal));
    }

    /// <summary>Run B again, one block to a start: the blocks are run B's own, step for step, and the free ride follows them.</summary>
    [Fact]
    public void The_short_runs_are_run_Bs_blocks_one_to_a_start()
    {
        Assert.Equal(10, TestPattern.Flight13Short.Count);
        var long13 = TestPattern.Flight13Circles.Steps.ToList();
        foreach (var run in TestPattern.Flight13Short)
        {
            var block = run.Steps.Skip(1).SkipLast(1).ToList();
            var at = long13.FindIndex(s => s.Block == block[0].Block);
            Assert.True(at > 0, run.Name);
            Assert.Equal(block, long13.GetRange(at, block.Count));
            Assert.True(run.FirstVersion == Version && run.Approval == TestPattern.FlightApproval);
        }

        var (list, again) = TestPattern.FlightFrom(TestPattern.Flight13Short[0].Name);
        Assert.Equal(TestPattern.Flight13Short, list);
        Assert.All(again, p => Assert.Same(TestPattern.Flight13FreeRide, p));
        using var day = Day([TestPattern.Flight13Short[0], TestPattern.Flight13Short[2]]);
        day.Begin();
        day.Until(() => !day.Safety.Status.FlightOn, 1500);
        Assert.Contains("2 of 2 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    /// <summary>A firmware older than 3.8.0 is told no dial and no landing: the pattern is made for 3.8.0 and is not flown on it.</summary>
    [Fact]
    public void An_older_firmware_is_not_flown_and_gets_no_dial()
    {
        using var day = Day(version: UnicycleFirmware.FirstWithLean);
        var refused = Assert.ThrowsAny<Exception>(() => day.Begin());
        Assert.Contains("is made for 3.8.0 or later", refused.Message, StringComparison.Ordinal);
        Assert.False(day.Safety.Status.FlightOn);
        Assert.Empty(Of(day, "79786C"));
        Assert.DoesNotContain(day.Frames, f => f.Hex.StartsWith("7978670109", StringComparison.Ordinal));
    }
}
