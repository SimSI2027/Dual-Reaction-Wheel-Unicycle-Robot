using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// F30's flight 14 on the screen (docs/firmware/history/FLIGHT-14-F30.md; the owner's order F30, 2027-01-01, "SILK AND LONG RUNS"): open firmware 3.9.0 and its set 10.
/// Run A, the eight first; run B, silk; run C, the ride. One start a run; no block is a limit run; no frame is new but set 10's own. It was not flown: F32's
/// flight 14 (Flight14MapTests) is the day; these three runs stay in the list.
/// </summary>
public sealed class Flight14RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithSilk;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight14Day);

    private static string[] BlocksOf(TestPattern run) => [.. run.Steps.Where(s => s.Block is not null).Select(s => s.Block!)];

    private static string[] Of(FlightDayRig day, string command) => [.. day.Frames.Where(f => f.Hex.StartsWith(command, StringComparison.Ordinal)).Select(f => f.Hex[6..10])];

    [Fact]
    public void The_day_is_the_eight_first_silk_and_the_ride()
    {
        Assert.Equal(390, Version);
        Assert.Equal(["Flight 14: run A, the eight first", "Flight 14: run B, silk", "Flight 14: run C, the ride"], TestPattern.Flight14Day.Select(p => p.Name));
        Assert.All(TestPattern.Flight14Day, p => Assert.True(p.FirstVersion == Version && p.RunLimit == TestPattern.LongRunLimit && p.HasBlocks));
        Assert.All(TestPattern.Flight14Day, p => Assert.Contains(p, TestPattern.Flight));
        Assert.Equal(0, TestPattern.AgainAbove(TestPattern.Flight14Ride));

        // Every block tells the landing, 315 cm ahead, 45 behind, 60 to either side, then "every rule as built", and moves no dial. Its set is 10, or 9 where its
        // name says so. Nothing in the day is a limit run, a push, a lab or another PWM rate: nothing falls on purpose.
        foreach (var run in TestPattern.Flight14Day)
        {
            var steps = run.Steps.ToList();
            Assert.DoesNotContain(steps, s => s.Action is PatternAction.Limit or PatternAction.Push or PatternAction.Lab or PatternAction.Pwm);
            foreach (var at in Enumerable.Range(0, steps.Count).Where(k => steps[k].Block is not null))
            {
                var next = steps.FindIndex(at + 1, s => s.Block is not null);
                var block = steps.GetRange(at, (next < 0 ? steps.Count : next) - at);
                Assert.Equal([0x0C3F, 0x0D09, 0x0E0C, 0x0F0C, 0xFFFF], block.Where(s => s.Action == PatternAction.Dial).Select(s => s.Amount));
                Assert.Equal(steps[at].Block!.EndsWith("set 9", StringComparison.Ordinal) ? 9 : 10, block.Single(s => s.Action == PatternAction.Hold).Amount);
            }
        }

        // The eight is the heart: four in run A, two in run B, four in run C, as many to the right as to the left; every run begins with the calm.
        Assert.Equal([4, 2, 4], TestPattern.Flight14Day.Select(p => BlocksOf(p).Count(b => b.StartsWith("the eight", StringComparison.Ordinal))));
        Assert.All(TestPattern.Flight14Day, p => Assert.Equal(BlocksOf(p).Count(b => b == "the eight, left first"), BlocksOf(p).Count(b => b == "the eight, right first")));
        Assert.All(TestPattern.Flight14Day, p => Assert.Equal("the calm", BlocksOf(p)[0]));

        // The eight is asked by frames the app had: a drive by distance and three full circles in turn, each a step of its own.
        var eight = TestPattern.Flight14Eights.Steps.SkipWhile(s => s.Block != "the eight, left first").Skip(1).TakeWhile(s => s.Block is null).ToList();
        Assert.Equal([3600, -3600, 3600], eight.Where(s => s.Action == PatternAction.Arc).Select(s => s.Amount));
        var mirrored = TestPattern.Flight14Eights.Steps.SkipWhile(s => s.Block != "the eight, right first").Skip(1).TakeWhile(s => s.Block is null).ToList();
        Assert.Equal([-3600, 3600, -3600], mirrored.Where(s => s.Action == PatternAction.Arc).Select(s => s.Amount));
    }

    public static TheoryData<string> EveryRun => [.. TestPattern.Flight14Day.Select(p => p.Name)];

    /// <summary>Each run is flown whole within its twelve minutes, says its blocks in their order, sends only frames the app may send and ends at home.</summary>
    [Theory]
    [MemberData(nameof(EveryRun))]
    public void Every_run_is_flown_whole_block_after_block(string name)
    {
        var run = TestPattern.Flight14Day.First(p => p.Name == name);
        using var day = Day([run]);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == name && s.RunElapsed?.TotalSeconds > 1, 400);
        var began = day.Seconds;
        day.Until(() => !day.Safety.Status.IsRunning, 720);
        output.WriteLine($"{name}: {day.Seconds - began:0} s");
        Assert.InRange(day.Seconds - began, 300, 690); // room for eights that fly more laps than this robot's one
        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(BlocksOf(run).Select(b => $"{b}."), day.Said.Select(s => s[(s.LastIndexOf(". ", StringComparison.Ordinal) + 1)..].TrimStart()).Where(s => BlocksOf(run).Contains(s.TrimEnd('.'))));
        Assert.All(day.Frames, f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(Convert.FromHexString(f.Hex))));
        Assert.All(day.Frames.Where(f => f.Hex.StartsWith("79786701", StringComparison.Ordinal)), f => Assert.Contains(f.Hex[..10], new[] { "7978670109", "797867010A" }));
        Assert.Contains(day.Frames, f => f.Hex.StartsWith("797867010A", StringComparison.Ordinal));
        Assert.Empty(Of(day, "797869")); // no limit run
        Assert.Empty(Of(day, "79786B"));
        Assert.Empty(Of(day, "79786A"));
        var (ahead, side, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");

        // The landing is told in every block, and no dial is moved.
        var blocks = BlocksOf(run).Length;
        var dials = Of(day, "79786C");
        Assert.Equal(blocks, dials.Count(d => d == "0C3F"));
        Assert.Equal(blocks, dials.Count(d => d == "FFFF"));
        Assert.Equal(5 * blocks, dials.Length);

        // Each eight: three full circles asked in turn, and the robot's lap is said.
        var eights = BlocksOf(run).Count(b => b.StartsWith("the eight", StringComparison.Ordinal));
        var circles = Of(day, "797810").Where(a => a is "0E10" or "F1F0").ToArray();
        Assert.True(circles.Length >= 3 * eights, $"{circles.Length} full circles asked for {eights} eights");
        Assert.Equal(eights, day.Said.Count(s => s.Contains("Lap 1.", StringComparison.Ordinal)));
    }

    /// <summary>3.8.0 has no set 10: the patterns are made for 3.9.0 and are not flown on it, and a set 10 asked of it would be its set 9.</summary>
    [Fact]
    public void An_older_firmware_is_not_flown_and_gets_no_set_10()
    {
        using var day = Day(version: UnicycleFirmware.FirstWithFence);
        var refused = Assert.ThrowsAny<Exception>(() => day.Begin());
        Assert.Contains("is made for 3.9.0 or later", refused.Message, StringComparison.Ordinal);
        Assert.False(day.Safety.Status.FlightOn);
        Assert.DoesNotContain(day.Frames, f => f.Hex.StartsWith("797867010A", StringComparison.Ordinal));
        Assert.Equal(9, UnicycleFirmware.SetFor(UnicycleFirmware.FirstWithFence, 10));
        Assert.Equal(10, UnicycleFirmware.SetFor(Version, 10));
        Assert.Equal(9, UnicycleFirmware.SetFor(Version, 9));
        Assert.Equal(8, UnicycleFirmware.SetFor(Version, 5));
        Assert.Equal([0, 1, 8, 9, 10], UnicycleFirmware.SetsOfSilk);
        Assert.Equal(12, UnicycleFrameCodec.HoldSets);
        Assert.Equal(10, UnicycleFirmware.SetFor(Version, 11)); // 3.9.0 has no set 11: asked of it, it would be its set 10
    }
}
