using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 9 on the screen (docs/firmware/history/FLIGHT-9.md; the owner's order F22, 2026-12-28): open firmware 3.1.2, the sprint without and with a weight on the
/// left side, then curves that roll, circles, turns, and the lab at the end; the app says where each run starts and how the robot pulls.
/// </summary>
public sealed class Flight9RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithAlgorithm;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight9Day);

    private static void FlyOne(FlightDayRig day, string name)
    {
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == name && s.RunElapsed?.TotalSeconds > 1, 400);
        day.Until(() => !day.Safety.Status.IsRunning, 420);
    }

    private static readonly EndCue[] Countdown = [EndCue.Five, EndCue.Four, EndCue.Three, EndCue.Two, EndCue.One, EndCue.End];

    public static TheoryData<string> EveryPatternOfFlight9 => [.. TestPattern.Flight9Day.Concat(TestPattern.Flight9Earlier).Append(TestPattern.Flight9FastCurves).Append(TestPattern.Flight9FastTurns).Select(p => p.Name).Distinct()];

    /// <summary>The owner's order, 2026-12-29: one beep each at 5, 4, 3, 2 and 1 s before the end of every run, then the end tone; it stands meanwhile.</summary>
    [Theory]
    [MemberData(nameof(EveryPatternOfFlight9))]
    public void Every_pattern_of_flight_9_is_beeped_to_its_end(string name)
    {
        var run = TestPattern.Flight9Day.Concat(TestPattern.Flight9Earlier).Append(TestPattern.Flight9FastCurves).Append(TestPattern.Flight9FastTurns).First(p => p.Name == name);
        using var day = Day([run with { Before = null }], UnicycleFirmware.FirstThatAnswers);
        day.Begin();
        FlyOne(day, run.Name);
        Assert.Equal(Countdown, day.Beeps.Select(b => b.Cue));
        var end = day.Beeps[^1].At;
        for (var i = 0; i < 5; i++)
        {
            Assert.InRange(end - day.Beeps[i].At, 4.9 - i, 5.1 - i);
        }

        Assert.DoesNotContain(day.Frames, f => f.At > end - 5.5 && f.At < end - 0.1 && f.Hex.StartsWith("7978", StringComparison.Ordinal)); // nothing is ordered in those seconds: it stands
    }

    /// <summary>He hears "switch off", does it, puts the weight on, and switches on.</summary>
    private static void ChangeTheWeight(FlightDayRig day, string says)
    {
        day.Until(() => day.Said[^1] == says, 400);
        day.Robot.PowerOff();
        day.Idle(8000);
        day.Robot.PowerOn();
    }

    [Fact]
    public void The_day_is_the_owners_order_and_every_run_has_its_place()
    {
        Assert.Equal(
            [
                "Flight 9: the lab, the pairs", "Flight 9: orders, the first algorithm", "Flight 9: orders, the one that answers", "Flight 9: to and fro", "Flight 9: hard stops",
                "Flight 9: the slalom at speed", "Flight 9: curves at speed", "Flight 9: the eight at speed",
            ],
            TestPattern.Flight9Day.Select(p => p.Name));
        Assert.All(TestPattern.Flight9Day, p => Assert.True(p is { CalibratesGyro: false, DropsLink: false, Before: null, Approval: TestPattern.FlightApproval } && p.RunLimit == TimeSpan.FromSeconds(420), p.Name));
        Assert.All(TestPattern.Flight9Day.Skip(1), p => Assert.Equal(330, p.FirstVersion));
        Assert.All(TestPattern.Flight9Day, p => Assert.Equal(PatternAction.Home, p.Steps.Last(s => s.Action is not PatternAction.Stand and not PatternAction.Radius).Action));
        Assert.Equal(["middle", "back right", "back right", "middle", "middle", "back right", "back right", "back right"],
            TestPattern.Flight9Day.Select(p => p.Place!.Contains("back right", StringComparison.Ordinal) ? "back right" : "middle"));
        Assert.Equal("Flight 9: curves. Start back right, a hand from the wall.", TestPattern.Flight9Curves.Called);

        // The same orders for both algorithms, but for the set; every other run flies the one that answers.
        static int SetOf(TestPattern p) => p.Steps.Single(s => s.Action is PatternAction.Hold).Amount;
        Assert.Equal((2, 4), (SetOf(TestPattern.Flight9OrdersFirst), SetOf(TestPattern.Flight9OrdersAnswers)));
        Assert.Equal(TestPattern.Flight9OrdersFirst.Steps.Where(s => s.Action != PatternAction.Hold), TestPattern.Flight9OrdersAnswers.Steps.Where(s => s.Action != PatternAction.Hold));
        Assert.All(TestPattern.Flight9Day.Skip(3), p => Assert.Equal(4, SetOf(p)));

        // Nothing older than 3.3.0; what was planned for 3.2.0 is still there to be chosen.
        using var older = Day(TestPattern.Flight9Earlier, 320);
        Assert.False(older.Safety.BeginFlight(TestPattern.Flight9Day).Success);
        Assert.Equal(TestPattern.Flight9Earlier.Skip(4), TestPattern.FlightFrom("Flight 9: curves").List);
    }

    /// <summary>The owner's order F24: the newest order wins, pushes come only while it rolls, and after each run the score is said.</summary>
    [Fact]
    public void The_whole_day_with_3_3_0_is_flown_scored_and_each_run_ends_at_home()
    {
        using var day = Day(version: UnicycleFirmware.FirstThatAnswers);
        day.Begin();
        foreach (var run in TestPattern.Flight9Day)
        {
            var before = day.Frames.Count;
            FlyOne(day, run.Name);
            var (ahead, side, faces) = day.Robot.Place;
            Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");
            var sent = day.Frames.Skip(before).Select(f => f.Hex).ToList();
            Assert.All(sent, f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(Convert.FromHexString(f))));
            Assert.Equal(run.Steps.Count(s => s.Action == PatternAction.Push), sent.Count(f => f.StartsWith("7978670002", StringComparison.Ordinal)));
            Assert.Equal(run.Steps.Where(s => s.Action == PatternAction.Hold).Select(s => $"79786701{s.Amount:X2}"), sent.Where(f => f.StartsWith("79786701", StringComparison.Ordinal)).Select(f => f[..10]));
        }

        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Equal(Enumerable.Repeat(Countdown, 8).SelectMany(c => c), day.Beeps.Select(b => b.Cue)); // every run of the day, and nothing else
        Assert.Contains("8 of 8 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal([2, 1, 1, 4, 1, 2, 4, 1, 2, 1, 1, 4, 1, 2, 4, 1], day.Said.Where(s => s.StartsWith("Set ", StringComparison.Ordinal)).Select(s => int.Parse(s[4..^1], System.Globalization.CultureInfo.InvariantCulture)));
        var scores = day.Journal.Snapshot().Where(e => e.Message.StartsWith("Score ", StringComparison.Ordinal)).ToList();
        foreach (var e in scores)
        {
            output.WriteLine($"{e.Message}: {e.Detail}");
        }

        Assert.Equal(7, scores.Count); // the lab gives its orders by itself: the app has none to score
        Assert.Equal(6, day.Said.Count(s => s.StartsWith("Whole. Score ", StringComparison.Ordinal))); // (after the last run the flight is over)
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message == "The lab" || e.Message == "Drive by distance");
    }

    [Fact]
    public void The_score_counts_orders_done_right()
    {
        // Right: it moves within a second and ends where it was told.
        var score = new OrderScore();
        score.Ordered(false, 0.52, 10, 0);
        score.Look(10.4, 0.05, 0, true, false);
        score.Look(10.8, 0.10, 0, true, false);
        score.Look(12.5, 0.00, 0, false, false);
        score.Rolled(0.49, 12.6);
        Assert.Equal((1, 1, 100), (score.Right, score.Asked, score.OutOf100));

        // Too late, and 8 degrees short.
        score.Ordered(true, 90, 20, 5);
        score.Look(20.9, 0, 6, false, true);
        score.Look(21.5, 0, 20, false, true);
        score.Look(23.0, 0, 87, false, false);
        Assert.Equal((1, 2, 50), (score.Right, score.Asked, score.OutOf100));
        Assert.Equal("90 degrees: it moved after 1.5 s, it ended 8 degrees off", score.Wrong[^1]);

        // Cut off by the next order after it had moved: right by its start; cut off before its second was over and it had moved: it says nothing.
        score.Ordered(false, 0.62, 30, 0);
        score.Look(30.5, 0.2, 0, true, false);
        score.Ordered(false, -0.62, 31, 0);
        Assert.Equal((2, 3), (score.Right, score.Asked));
        score.Ordered(false, 0.62, 31.4, 0);
        Assert.Equal((2, 3), (score.Right, score.Asked));

        // An arc leaves its drive as it is; and a fall is an order done wrong.
        score.Look(32, 0.3, 0, true, false);
        score.Ordered(true, 45, 32.5, 0);
        score.Look(33, 0.3, 10, true, true);
        score.End(33.5, whole: false);

        // An arc whose wheels were spent half way, and whose rest is made on the spot once the drive is over: right. Cut off by a newer order after its end: judged by that end.
        var arc = new OrderScore();
        arc.Ordered(false, 0.62, 10, 0);
        arc.Look(10.5, 0.3, 0, true, false);
        arc.Ordered(true, 90, 11, 0);
        arc.Look(11.5, 0.3, 20, true, true);
        arc.Look(12.5, 0.3, 70, true, false);
        arc.Rolled(0.62, 13);
        arc.Look(13.5, 0, 75, true, true);
        arc.Look(14.5, 0, 89, false, false);
        Assert.Equal((2, 2), (arc.Right, arc.Asked));
        arc.Ordered(false, 0.62, 20, 89);
        arc.Look(20.5, 0.3, 89, true, false);
        arc.Ordered(true, 90, 21, 89);
        arc.Look(21.5, 0.3, 110, true, true);
        arc.Look(22.5, 0.3, 170, true, false);
        arc.Ordered(true, -90, 23, 170);
        Assert.Equal((2, 3), (arc.Right, arc.Asked));
        Assert.Equal("90 degrees: it ended 9 degrees off", arc.Wrong[^1]);
        Assert.Equal((2, 5), (score.Right, score.Asked));
        Assert.All(score.Wrong.TakeLast(2), w => Assert.EndsWith("it fell or stopped", w, StringComparison.Ordinal));
        Assert.Null(new OrderScore().OutOf100);
    }

    /// <summary>Flight 9's hard stop: the 8 degrees switched the robot off as it was coming back from 8.7 (the owner, 2026-12-29: "less rules to stop us from tilting more").</summary>
    [Fact]
    public void Every_pattern_of_the_set_that_answers_may_lean_to_14_degrees_and_an_older_drive_to_8()
    {
        using var day = Day([TestPattern.Flight9Stops, TestPattern.Flight9Sprint], UnicycleFirmware.FirstThatAnswers);
        Assert.False(TestPattern.Flight9Stops.Leans);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 1 }, 400);
        Assert.Equal(14, day.Safety.Status.LeanStop);
        FlyOne(day, TestPattern.Flight9Stops.Name);
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 1 }, 400);
        Assert.Equal(8, day.Safety.Status.LeanStop);
    }

    [Fact]
    public void Version_330_has_a_fifth_set_and_a_box_of_larger_records()
    {
        using var day = Day([TestPattern.Flight9ToAndFro], UnicycleFirmware.FirstThatAnswers);
        day.Begin();
        FlyOne(day, TestPattern.Flight9ToAndFro.Name);
        day.Idle(120_000); // its black box is on its way
        var box = day.Telemetry.Snapshot().Box!;
        Assert.Equal(0x3F, box.Whole); // all six slots, counted with 24 bytes a record
    }

    [Fact]
    public void In_any_other_run_a_pull_that_stays_the_same_is_said_once_and_written_down_after_every_drive()
    {
        using var day = Day([TestPattern.Flight9ToAndFro], UnicycleFirmware.FirstThatAnswers);
        day.Begin();
        FlyOne(day, TestPattern.Flight9ToAndFro.Name);
        Assert.Single(day.Said, s => s.StartsWith("Pull left", StringComparison.Ordinal));
        Assert.True(day.Journal.Snapshot().Count(e => e.Message == "The pull") > 2);
    }

    [Theory]
    [InlineData(52, true)]
    [InlineData(95, false)]
    public void After_each_drive_the_pull_is_said_and_after_the_weight_which_was_less(int with, bool keep)
    {
        using var day = Day([TestPattern.Flight9Sprint, TestPattern.Flight9SprintWeight, TestPattern.Flight9FastTurns]);
        day.Begin();
        FlyOne(day, TestPattern.Flight9Sprint.Name);
        Assert.Contains("Flight 9: the sprint, without the weight. Start in the middle.", day.Said[0], StringComparison.Ordinal);
        Assert.Equal(4, day.Said.Count(s => s == "Pull left 8.1."));
        Assert.Contains("Pull left 8.1", day.Safety.Status.FlightText, StringComparison.Ordinal);

        // The weight goes on with the robot switched off, and only once its black box is in; until then nothing is armed.
        ChangeTheWeight(day, "Switch off, put the weight on its left side, switch on.");
        day.Robot.PullTenths = with;
        day.Robot.SetMismatch(4, 0); // and it balances 4 degrees further to the left
        FlyOne(day, TestPattern.Flight9SprintWeight.Name);
        var verdict = day.Said.Single(s => s.Contains("without the weight, ", StringComparison.Ordinal));
        Assert.Contains($"Pull left 8.1 without the weight, pull left {with / 10.0:0.0} with it. {(keep ? "Keep it on." : "Take it off")}", verdict, StringComparison.Ordinal);
        if (!keep)
        {
            ChangeTheWeight(day, "Switch off, take the weight off, switch on.");
            day.Robot.SetMismatch(0, 0);
        }

        FlyOne(day, TestPattern.Flight9FastTurns.Name);
        Assert.Contains("3 of 3 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void End_the_flight_disarms_a_run_that_has_not_started()
    {
        using var day = Day([TestPattern.Flight9Sprint, TestPattern.Flight9Curves]);
        day.Begin();
        FlyOne(day, TestPattern.Flight9Sprint.Name);
        for (var t = 0; t < 120_000 && !day.Safety.Status.IsArmed; t += 25)
        {
            day.Idle(25); // armed for the curves; it lies, he has not stood it up yet
        }

        Assert.True(day.Safety.Status is { IsArmed: true, IsRunning: false });
        Assert.Contains("Start back right, a hand from the wall. Stand it up.", day.Said);
        day.Safety.EndFlight();
        day.Idle(500);
        Assert.False(day.Safety.Status.IsArmed);
        day.Robot.Hold(3, 1); // he stands it up all the same
        day.Idle(15_000);
        Assert.False(day.Robot.State.Started);
        Assert.False(day.Safety.Status.FlightOn);
    }

    [Fact]
    public void A_run_waits_as_long_as_he_likes_until_it_is_stood_up()
    {
        using var day = Day([TestPattern.Flight9Curves]);
        day.Begin();
        for (var minute = 0; minute < 12; minute++)
        {
            day.Idle(60_000);
            Assert.True(day.Safety.Status is { FlightOn: true, IsRunning: false });
        }

        FlyOne(day, TestPattern.Flight9Curves.Name);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void The_lab_in_pairs_keeps_a_set_and_the_runs_after_it_are_told_it()
    {
        using var day = Day([TestPattern.Flight9LabPairs, TestPattern.Flight9LabNumbers, TestPattern.Flight9Sprint]);
        day.Begin();
        FlyOne(day, TestPattern.Flight9LabPairs.Name);
        static List<string> Lab(FlightDayRig day) => [.. day.Frames.Where(f => f.Hex.StartsWith("797867", StringComparison.Ordinal)).Select(f => f.Hex[6..10])];
        Assert.Equal(["0003"], Lab(day));
        Assert.Equal([2, 1, 1, 3, 1, 2, 3, 1, 2, 1, 1, 3, 1, 2, 3, 1], day.Said.Where(s => s.StartsWith("Set ", StringComparison.Ordinal)).Select(s => int.Parse(s[4..^1], System.Globalization.CultureInfo.InvariantCulture))); // new, old, old, new: eight pairs
        Assert.Contains("The lab keeps set 3.", day.Said);
        Assert.Equal(3, day.Safety.Status.LabKept);
        FlyOne(day, TestPattern.Flight9LabNumbers.Name);
        Assert.Equal(["0003", "0103", "0001"], Lab(day)); // the winner is told again, then its numbers are tuned
        Assert.Equal(3, day.Safety.Status.LabKept);
        Assert.Equal(16, day.Said.Count(s => s.StartsWith("Set ", StringComparison.Ordinal))); // the tuning says no set
        FlyOne(day, TestPattern.Flight9Sprint.Name);
        Assert.Equal(["0003", "0103", "0001", "0103", "0200"], Lab(day));
        Assert.Contains("3 of 3 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    /// <summary>
    /// The owner's approval F23: "keeps what won until power-off. One new frame may send such numbers, bounded, in lab patterns only." The switch-off
    /// for the weight takes the tuned number from the robot; the app tells it again after the set, as the robot itself said it (note 28).
    /// </summary>
    [Fact]
    public void What_the_tuning_kept_is_told_again_after_the_switch_off_for_the_weight()
    {
        using var day = Day([TestPattern.Flight9LabPairs, TestPattern.Flight9LabNumbers, TestPattern.Flight9Sprint, TestPattern.Flight9SprintWeight]);
        day.Begin();
        static List<string> Numbers(FlightDayRig day) => [.. day.Frames.Where(f => f.Hex.StartsWith("797868", StringComparison.Ordinal)).Select(f => f.Hex)];
        FlyOne(day, TestPattern.Flight9LabPairs.Name);
        Assert.All(day.Safety.LabTuned, n => Assert.Null(n));
        FlyOne(day, TestPattern.Flight9LabNumbers.Name);
        Assert.Empty(Numbers(day)); // nothing was tuned before this run: only the set is told
        Assert.Equal([115, null, null, null], day.Safety.LabTuned);
        Assert.Equal([115, 100, 100, 100], day.Robot.Numbers);

        FlyOne(day, TestPattern.Flight9Sprint.Name);
        Assert.Equal(["7978680073CA0A0D"], Numbers(day)); // told at the beginning of every run after the tuning, after the set

        ChangeTheWeight(day, "Switch off, put the weight on its left side, switch on.");
        Assert.Equal([100, 100, 100, 100], day.Robot.Numbers); // gone with the power, as the set is
        FlyOne(day, TestPattern.Flight9SprintWeight.Name);
        Assert.Equal(["7978680073CA0A0D", "7978680073CA0A0D"], Numbers(day));
        Assert.Equal([115, 100, 100, 100], day.Robot.Numbers);
        Assert.Equal([115, null, null, null], day.Safety.LabTuned);
        Assert.All(day.Frames.Where(f => f.Hex.StartsWith("797868", StringComparison.Ordinal)), f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(Convert.FromHexString(f.Hex))));
        Assert.Contains("4 of 4 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void The_notes_of_the_algorithm_have_their_words()
    {
        static string Words(int what, int a, int b) => Assert.IsType<BalanceControl.Core.Telemetry.FastNoteFrame>(UnicycleFastData.Decode(UnicycleFastData.Note(7, what, 1, 1, a, b))).Words;
        Assert.Equal("The old law took it back from the algorithm for a second: it tipped at 13.4 °/s front to back, 2.1 sideways.", Words(25, 134, 21));
        Assert.Equal("The lab: pair 3, set 2: better by 1.8 points.", Words(26, 302, 18));
        Assert.Equal("The lab: pair 1, set 3: the old law had to take it back.", Words(26, 103, -990));
        Assert.Equal("The lab: pair 2, number 1 changed: worse by 0.6 points.", Words(26, 211, -6));
        Assert.Equal("The lab: the winner leads by 2.1 points, 3.1 times its scatter.", Words(27, 21, 31));
        Assert.Equal("The lab: set 1 stays; the algorithm was 4.0 points behind.", Words(27, -40, 0));
        Assert.Equal("The algorithm's number 0 (lean and tipping front to back) is at 115 per cent of the computed value.", Words(28, 0, 115));
    }

    [Fact]
    public void Version_320_is_read_as_the_open_firmware_with_everything_before_it()
    {
        var info = UnicycleProfile.Instance.ReadFirmware(UnicycleProfile.Page(300, 100, 320, 0, 2))!;
        Assert.True(info is { Version: 320, HasLab: true, FindsBalance: true });
        Assert.Equal("Open firmware 3.2.0", info.Name);
    }

    [Fact]
    public void The_day_planned_for_3_2_0_can_still_be_flown()
    {
        using var day = Day(TestPattern.Flight9Earlier);
        day.Begin();
        foreach (var run in TestPattern.Flight9Earlier)
        {
            if (run.Before is { } before)
            {
                ChangeTheWeight(day, before);
                day.Robot.PullTenths = 40;
            }

            FlyOne(day, run.Name);
            var (ahead, side, faces) = day.Robot.Place;
            Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");
        }

        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("9 of 9 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message == "The lab" || e.Message == "Drive by distance");
    }

    [Fact]
    public void The_words_of_a_pull()
    {
        var note = Assert.IsType<FastNoteFrame>(UnicycleFastData.Decode(UnicycleFastData.Note(7, FastNoteFrame.Pull, 1, 1, 81, -6)));
        Assert.Equal((FastNoteFrame.Pull, 81, -6), (note.What, note.A, note.B));
        Assert.Equal("Pull left 8.1; the law expects pull right 0.6.", note.Words);
        Assert.Equal("No pull", FastNoteFrame.PullWords(0.04));
    }
}
