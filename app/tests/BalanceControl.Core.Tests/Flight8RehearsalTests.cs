using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 8 on the screen (docs/firmware/history/FLIGHT-8.md; the owner's order F20, 2026-12-28): open firmware 3.1.1, the lab first, then the sprint, curves,
/// circles that get tighter, fast turns, the slalom, the eight, ten spins in a tiny circle and the lab's pushes (his order F21: all of it on his landing).
/// </summary>
public sealed class Flight8RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithSimpleLaws;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight8Day);

    /// <summary>The frames of command 67 that went out, as their two argument bytes.</summary>
    private static List<string> Lab(FlightDayRig day) => [.. day.Frames.Where(f => f.Hex.StartsWith("797867", StringComparison.Ordinal)).Select(f => f.Hex[6..10])];

    private static void FlyOne(FlightDayRig day, string name, double most = 420)
    {
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == name && s.RunElapsed?.TotalSeconds > 1, 400);
        day.Until(() => !day.Safety.Status.IsRunning, most);
    }

    [Fact]
    public void The_day_is_the_plans_list_and_command_67_has_nineteen_frames()
    {
        Assert.Equal(
            [
                "Flight 8: the lab, which hold", "Flight 8: the sprint", "Flight 8: curves", "Flight 8: fast curves", "Flight 8: circles, tighter and tighter", "Flight 8: fast turns on the spot",
                "Flight 8: the slalom", "Flight 8: the fast eight", "Flight 8: ten spins in a tiny circle", "Flight 8: the lab, pushes and random orders",
            ],
            TestPattern.Flight8Day.Select(p => p.Name));
        Assert.All(TestPattern.Flight8Day, p => Assert.True(p is { CalibratesGyro: false, DropsLink: false, FirstVersion: 311, Approval: TestPattern.FlightApproval } && p.RunLimit == TimeSpan.FromSeconds(420), p.Name));
        Assert.Equal(
            ["Flight 8: the lab, which hold", "Flight 8: curves", "Flight 8: fast curves", "Flight 8: circles, tighter and tighter", "Flight 8: the slalom", "Flight 8: the fast eight", "Flight 8: ten spins in a tiny circle", "Flight 8: the lab, pushes and random orders"],
            TestPattern.Flight8Day.Where(p => p.Leans).Select(p => p.Name)); // where the app's stop for the lean is at 14 degrees
        Assert.Equal([45, 30, 20, 15, 12, 0], TestPattern.Flight8Circles.Steps.Where(s => s.Action == PatternAction.Radius).Select(s => s.Amount)); // step by step, and the law's own at the end
        Assert.Equal(10, TestPattern.Flight8TenSpins.Steps.Count(s => s is { Action: PatternAction.Arc, Amount: 3600 }));
        Assert.All(TestPattern.Flight8Day, p => Assert.All(p.Steps.Where(s => s.Action is PatternAction.Arc or PatternAction.Turn), s => Assert.Contains(Math.Abs(s.Amount), new[] { 450, 900, 1800, 3600 })));
        Assert.All(TestPattern.Flight8Day, p => Assert.Equal(PatternAction.Home, p.Steps.Last(s => s.Action is not PatternAction.Stand and not PatternAction.Radius).Action)); // each ends at home

        // Command 67: the lab's five frames, the hold's sets (seven until 3.5.0, eight in 3.6.0, nine numbers from 3.7.0 on, ten with 3.8.0, eleven with 3.9.0, twelve with 3.9.1), seven radii and the ring's three more (40, 35, 25 cm; F32). Nothing else of it may be sent.
        var frames = UnicycleFrameCodec.Frames.Where(f => f.Command.Kind == CommandKind.Lab && f.Bytes[2] == 0x67).ToList();
        Assert.Equal(27, frames.Count);
        Assert.All(frames, f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(f.Bytes.ToArray())));
        Assert.Equal("7978670003DA0A0D", Convert.ToHexString(UnicycleFrameCodec.Find(DriveCommand.LabProgram(3)).Bytes.ToArray()));
        foreach (var (high, low) in new[] { (0, 5), (1, 12), (2, 11), (2, 61), (2, 26), (3, 0), (0, 255) })
        {
            byte[] body = [0x67, (byte)high, (byte)low];
            Assert.NotNull(UnicycleFrameCodec.ForbiddenReason([0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]));
        }

        // Never outside a supervised run.
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(UnicycleProfile.Instance, DriveCommand.HoldSet(2), supervised: false, open: true));

        var info = UnicycleProfile.Instance.ReadFirmware(UnicycleProfile.Page(311, 100, 311, 0, 2))!;
        Assert.True(info is { IsOpen: true, OpenCommands: true, HasLab: true, DrivesByDistance: true });
        Assert.Equal("Open firmware 3.1.1", info.Name);
        Assert.False(UnicycleProfile.Instance.ReadFirmware(UnicycleProfile.Page(300, 100, 300, 0, 2))!.HasLab);
    }

    [Fact]
    public void A_note_above_15_is_read()
    {
        var note = Assert.IsType<Telemetry.FastNoteFrame>(UnicycleFastData.Decode(UnicycleFastData.Note(7, Telemetry.FastNoteFrame.LabBest, 1, 1, 2, 118)));
        Assert.Equal((Telemetry.FastNoteFrame.LabBest, 2, 118), (note.What, note.A, note.B));
        Assert.Equal("The lab keeps set 2: its score is 11.8.", note.Words);
        var old = Assert.IsType<Telemetry.FastNoteFrame>(UnicycleFastData.Decode(UnicycleFastData.Note(7, Telemetry.FastNoteFrame.Gone, 1, 1, 830, -4)));
        Assert.Equal(Telemetry.FastNoteFrame.Gone, old.What);
    }

    [Fact]
    public void An_older_firmware_is_not_flown_with_it()
    {
        using var day = Day(TestPattern.Flight7Day, 300);
        var begun = day.Safety.BeginFlight(TestPattern.Flight8Day);
        Assert.False(begun.Success);
        Assert.Contains("3.1", begun.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void The_lab_keeps_a_set_and_the_next_run_is_told_it()
    {
        using var day = Day([TestPattern.Flight8LabSets, TestPattern.Flight8Sprint]);
        day.Begin();
        day.Until(() => day.Robot.IsInLab, 60);
        Assert.Equal(14, day.Safety.Status.LeanStop); // a lab run: the app's stop for the lean is at 14 degrees
        Assert.Equal(["0003"], Lab(day));
        var from = day.Seconds;
        day.Until(() => !day.Robot.IsInLab, 300);
        Assert.InRange(day.Seconds - from, 235, 255);
        Assert.Equal([0, 3, 5, 1, 4, 6, 2, 2, 6, 4, 1, 5, 3, 0], day.Said.Where(s => s.StartsWith("Set ", StringComparison.Ordinal)).Select(s => int.Parse(s[4..^1], System.Globalization.CultureInfo.InvariantCulture))); // each set's number as it begins, twice each
        Assert.True(day.Safety.Status.IsRunning); // the run goes on: it comes home
        day.Until(() => !day.Safety.Status.IsRunning, 120);
        Assert.Contains("The lab keeps set 2.", day.Said);
        Assert.Equal(2, day.Safety.Status.LabKept);
        Assert.Equal(8, day.Safety.Status.LeanStop);

        FlyOne(day, TestPattern.Flight8Sprint.Name);
        Assert.Equal(["0003", "0102", "0200"], Lab(day)); // the sprint is told the hold the lab kept, and the law's own radius
        Assert.Contains("2 of 2 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(4, day.Frames.Count(f => f.Hex.StartsWith("797865001E", StringComparison.Ordinal))); // four legs of 156 cm
    }

    [Fact]
    public void Without_a_lab_before_it_no_set_is_told()
    {
        using var day = Day([TestPattern.Flight8Sprint]);
        day.Begin();
        FlyOne(day, TestPattern.Flight8Sprint.Name);
        Assert.Equal(["0200"], Lab(day));
        Assert.Null(day.Safety.Status.LabKept);
    }

    [Fact]
    public void A_direction_key_ends_the_lab()
    {
        using var day = Day([TestPattern.Flight8LabPushes]);
        day.Begin();
        day.Until(() => day.Robot.IsInLab, 60);
        day.Idle(3000);
        for (var t = 0; t < 400; t += 25)
        {
            day.Safety.ReportInput(new DriveIntent(1, 0));
            day.Pass(25);
        }

        Assert.False(day.Robot.IsInLab);
        Assert.Contains("you drive now", day.Safety.Status.PatternText, StringComparison.Ordinal);
    }

    [Fact]
    public void The_circles_get_tighter_step_by_step_and_each_ends_at_home()
    {
        using var day = Day([TestPattern.Flight8Circles]);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 1 }, 400);
        Assert.Equal(14, day.Safety.Status.LeanStop);
        var radii = new List<int>();
        day.Until(
            () =>
            {
                if (day.Robot.IsDrivingByDistance && day.Robot.LabSettings.ArcCm is var cm && (radii.Count == 0 || radii[^1] != cm))
                {
                    radii.Add(cm);
                }

                return !day.Safety.Status.IsRunning;
            }, 420);
        Assert.Equal([45, 30, 20, 15, 12], radii);
        Assert.Equal(["022D", "021E", "0214", "020F", "020C", "0200"], Lab(day));
        Assert.Equal(5, day.Frames.Count(f => f.Hex.StartsWith("7978100E10", StringComparison.Ordinal))); // five full circles, each asked for while it rolled
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        var (ahead, side, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{day.Robot.Place}");
        Assert.Equal(60, day.Robot.LabSettings.ArcCm); // the law's own again
    }

    [Fact]
    public void Ten_circles_are_asked_for_as_one_arc_while_it_rolls()
    {
        using var day = Day([TestPattern.Flight8TenSpins]);
        day.Begin();
        day.Until(() => day.Robot.IsDrivingByDistance, 120);
        var asked = day.Seconds;
        day.Until(() => day.Frames.Count(f => f.At >= asked && f.Hex.StartsWith("7978100E10", StringComparison.Ordinal)) == 10, 10); // ten within seconds: it does not wait for each
        day.Until(() => !day.Robot.IsDrivingByDistance, 120);
        Assert.InRange(day.Seconds - asked, 17, 26); // ten circles of 15 cm are 9.4 m: 18 s at the sprint's speed, and 62 cm straight
        Assert.InRange(Math.Abs(Math.IEEERemainder(day.Robot.Place.Faces, 360)), 0, 1); // whole circles: it faces as before
        day.Until(() => !day.Safety.Status.IsRunning, 120);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    /// <summary>The owner's order of the day (2026-12-28): the lab once more above 23.6 V, then the wild ones until the battery no longer arms; a run that broke off twice is left out.</summary>
    [Theory]
    [InlineData(23.7, true)]
    [InlineData(23.5, false)]
    public void After_the_ten_the_lab_once_more_then_the_wild_ones_until_the_battery_is_low(double volts, bool lab)
    {
        using var day = Day([TestPattern.Flight8LabPushes]);
        day.Robot.QuickLab = true;
        Assert.True(day.Safety.BeginFlight([TestPattern.Flight8LabPushes], TestPattern.Flight8DayAgain).Success);
        Assert.True(day.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        var (circles, eight, spins, sprint) = (TestPattern.Flight8Circles, TestPattern.Flight8Eight, TestPattern.Flight8TenSpins, TestPattern.Flight8Sprint);
        TestPattern[] flown = [TestPattern.Flight8LabPushes, .. lab ? [TestPattern.Flight8LabSets] : Array.Empty<TestPattern>(), circles, eight, spins, sprint, circles, eight, spins, sprint, eight, spins];
        var falls = 0;
        for (var run = 0; run < flown.Length; run++)
        {
            day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 5 }, 400);
            Assert.Equal(flown[run].Name, day.Safety.Status.PatternName);
            if (flown[run] == circles)
            {
                day.Robot.TipOver(); // the circles fall twice: the third round goes without them
                falls++;
            }

            day.Until(() => !day.Safety.Status.IsRunning, 420);
            day.Robot.SetBattery(run == 0 ? volts : run < flown.Length - 1 ? 23.4 : 22.95); // the wild ones fly under 23.6 V too, as long as it arms
        }

        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Equal(2, falls);
        Assert.Contains("The flight is flown. The battery is used up.", day.Said);
        Assert.Contains($"{flown.Length - 2} of {flown.Length} runs whole, 2 broke off", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void The_whole_day_is_flown_and_each_run_ends_at_home()
    {
        using var day = Day();
        var began = day.Seconds;
        day.Begin();
        var names = TestPattern.Flight8Day.Select(p => p.Name).ToList();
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
        Assert.Contains("10 of 10 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message == "The lab" || e.Message == "Drive by distance"); // no step was given up
    }
}
