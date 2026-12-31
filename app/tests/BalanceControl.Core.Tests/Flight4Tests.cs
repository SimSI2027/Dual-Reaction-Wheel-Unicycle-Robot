using System.Text;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Xunit;

namespace BalanceControl.Core.Tests;

/// <summary>What flight 4 added (docs/firmware/history/FLIGHT-4.md): the drive by distance, half and full turns, five patterns, three notes, and lost data that ends no run.</summary>
public sealed class Flight4Tests
{
    private const string Sentence = "I approve the flight day for 2026-12-13"; // the rig's day

    private static PatternStep Stand(double seconds) => new(PatternAction.Stand, TimeSpan.FromSeconds(seconds));

    private static UniRig Running(int version, params PatternStep[] steps)
    {
        var rig = new UniRig();
        rig.Open(version);
        (rig.Pages[0], rig.Pages[1], rig.Pages[2]) = ([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25]);
        Assert.True(rig.Safety.SetFastData(true));
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        var pattern = new TestPattern("short", TimeSpan.FromSeconds(420), 3, steps) { Approval = TestPattern.FlightApproval };
        Assert.True(rig.Safety.ApprovePattern(pattern, Sentence).Success);
        var on = rig.Safety.SetPattern(pattern);
        Assert.True(on.Success, on.Message);
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(2500);
        rig.Safety.RequestStart("test");
        for (var i = 0; i < 20 && !rig.Safety.Status.IsRunning; i++)
        {
            rig.Idle(25);
        }

        (rig.WheelA, rig.WheelB) = (12, -12);
        Assert.True(rig.Safety.Status.IsRunning);
        return rig;
    }

    private static void Until(UniRig rig, Func<bool> done, int milliseconds)
    {
        for (var t = 0; t < milliseconds && !done(); t += 25)
        {
            rig.Idle(25);
        }

        Assert.True(done(), $"{string.Join(' ', rig.OpenFrames.TakeLast(6).Select(f => f.Name))} | flags {rig.OpenFlags} | {rig.Safety.Status.PatternText} | {rig.Safety.Status.LastRun?.Why}");
    }

    [Fact]
    public void The_five_patterns_are_those_the_runs_were_foretold_with()
    {
        // firmware/scripts/motion.py, FLIGHT4: d = quarter turns, t = degrees, s = seconds of standing, H = come home. Run 3 has the first six of its eight laps (the owner, 2026-12-26).
        string Lap(int way, string rest) => $"d16 {rest}t{180 * way} d16 {rest}t{-180 * way} ";
        string Laps(string rest) => string.Concat(Enumerable.Range(0, 6).Select(i => Lap(i % 2 == 0 ? 1 : -1, rest)));
        string[] expected =
        [
            $"s6 l11 {Laps("s2 ")}H s6",
            $"s6 l11 {string.Concat(Enumerable.Repeat("t90 ", 8))}{string.Concat(Enumerable.Repeat("t-90 ", 8))}H s6",
            $"s6 l12 {Laps(string.Empty)}H s6",
            "s6 l11 t180 t-180 t360 t-360 t180 t-180 t360 t-360 H s6",
            $"s6 l11 {string.Concat(Enumerable.Repeat("d32 s1 H s2 ", 3))}d32 s1 H s6", // (its last stand is one step: the countdown runs in it)
        ];
        Assert.Equal(expected, TestPattern.Flight4Day.Select(p => string.Join(' ', p.Steps.Select(s => s.Action switch
        {
            PatternAction.Stand => $"s{s.For.TotalSeconds:0}",
            PatternAction.Law => $"l{s.Amount >> 4}{s.Amount & 15}",
            PatternAction.Distance => $"d{s.Amount}",
            PatternAction.Turn => $"t{s.Amount / 10}",
            PatternAction.Home => "H",
            _ => "?",
        }))));
        Assert.Equal([TestPattern.Flight4Day[1]], TestPattern.Flight4DayAgain); // the owner: second turns are what is trusted least
        Assert.All(TestPattern.Flight4Day, p => Assert.True(p.NeedsDistance && p.RunLimit == TimeSpan.FromSeconds(420)));
        Assert.Equal("forward 83 cm", TestPattern.Flight4Day[0].Steps[2].Text);
    }

    [Fact]
    public void Only_2_7_0_gets_these_patterns_and_a_half_turn_is_no_button()
    {
        using var rig = Running(260, Stand(60));
        Assert.DoesNotContain(1800, SafetyController.TurnAngles);
        rig.Safety.EmergencyStop("test");
        rig.Idle(1000);
        var refused = rig.Safety.SetPattern(TestPattern.Flight4OutAndBack);
        Assert.False(refused.Success);
        Assert.Contains("2.7.0", refused.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_half_turn_is_refused_in_a_run_without_a_pattern()
    {
        using var rig = new UniRig();
        rig.Open(290);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(120)));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(2500);
        rig.Safety.RequestStart("test");
        rig.Idle(500);
        (rig.WheelA, rig.WheelB) = (12, -12);
        rig.Idle(3000);
        Assert.Null(rig.Safety.WhyNoTurn(900));
        Assert.Equal("The app does not offer this angle.", rig.Safety.WhyNoTurn(1800));
        Assert.False(rig.Safety.RequestTurn(3600, "test").Success);
    }

    [Fact]
    public void A_drive_by_distance_is_over_when_its_flag_is_out_and_a_lost_frame_is_sent_again()
    {
        using var rig = Running(290, Stand(4), new PatternStep(PatternAction.Distance, Amount: 16), new PatternStep(PatternAction.Distance, Amount: -3), Stand(3));
        rig.DistancesUnheard = 2;
        Until(rig, () => rig.Distances.Count == 1, 12_000);
        Assert.Equal(3, rig.OpenFrames.Count(f => f.Name == "forward_by_16")); // asked again after a second, twice
        Assert.True(rig.OpenFrames[^1].Time - rig.OpenFrames[^2].Time >= TimeSpan.FromSeconds(1));
        rig.Idle(5000);
        Assert.Equal([16], rig.Distances); // under way: nothing is asked again
        rig.Tell(FastNoteFrame.Gone, 836, -12);
        rig.OpenFlags &= ~UnicycleFirmware.FlagHoming;
        Until(rig, () => rig.Distances.Count == 2, 2000);
        Assert.Equal([16, -3], rig.Distances);
        Assert.Equal("Drove 83.6 cm forward, stands 1.2 cm beside its line.", rig.Safety.Status.ToldText);
        rig.Idle(500);
        rig.OpenFlags &= ~UnicycleFirmware.FlagHoming; // at a wall there is no word of an end: the flag alone ends the step
        Until(rig, () => !rig.Safety.Status.IsRunning, 9000);
        Assert.Equal("The test pattern was played to its end.", rig.Safety.Status.LastRun!.Why);
        rig.AssertGaps();
    }

    [Fact]
    public void A_drive_the_robot_never_takes_does_not_end_the_run()
    {
        using var rig = Running(290, Stand(4), new PatternStep(PatternAction.Distance, Amount: 16), Stand(3));
        rig.DistancesUnheard = 99;
        Until(rig, () => !rig.Safety.Status.IsRunning, 25_000);
        Assert.Equal("The test pattern was played to its end.", rig.Safety.Status.LastRun!.Why);
        Assert.Equal(SafetyController.DistanceSendsMost, rig.OpenFrames.Count(f => f.Name == "forward_by_16"));
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Drive by distance" && e.Detail!.Contains("did not take", StringComparison.Ordinal));
    }

    [Fact]
    public void A_direction_takes_a_drive_by_distance_over_and_space_stops_it()
    {
        using var rig = Running(290, Stand(4), new PatternStep(PatternAction.Distance, Amount: 32), Stand(3));
        Until(rig, () => rig.Distances.Count == 1, 12_000);
        rig.Hold(new DriveIntent(1, 0), 600);
        Assert.False(rig.Safety.Status.PatternPlaying);
        Assert.Contains("forward", rig.Names);
        rig.Idle(3000);
        Assert.Single(rig.Distances);

        using var other = Running(290, Stand(4), new PatternStep(PatternAction.Distance, Amount: 32), Stand(3));
        Until(other, () => other.Distances.Count == 1, 12_000);
        var frames = other.OpenFrames.Count;
        other.Safety.EmergencyStop("Space key");
        other.Idle(300);
        Assert.False(other.Safety.Status.IsRunning);
        Assert.Contains(UniRig.Stop, other.Names);
        other.Idle(3000);
        Assert.Equal(frames, other.OpenFrames.Count);
    }

    [Fact]
    public void The_new_notes_are_told_in_words_and_hide_no_law()
    {
        using var rig = Running(290, Stand(3), new PatternStep(PatternAction.Law, Amount: 0x11), Stand(30));
        Until(rig, () => rig.Laws == 0x11, 8000);
        rig.Tell(FastNoteFrame.Learnt, 81, -23); // right behind the robot's word for the law: it must not hide it
        rig.Idle(1500);
        Assert.DoesNotContain(rig.Journal.Snapshot(), e => e.Message.StartsWith("Laws chosen: not confirmed", StringComparison.Ordinal));
        Assert.Equal("Its sensor's misfit, learnt from its own turns: 0.81 % of a turn front to back (0.46°), -0.23 % sideways (-0.13°).", rig.Safety.Status.ToldText);
        rig.Tell(FastNoteFrame.Held, 612, 288);
        rig.Idle(300);
        Assert.Equal("Touched from the side in a turn: 61° turned, 29° to go.", rig.Safety.Status.ToldText);
        rig.Tell(FastNoteFrame.Held, 0, -35);
        rig.Idle(300);
        Assert.Equal("Touched from the side in a drive, 3.5° off its heading.", rig.Safety.Status.ToldText);
        Assert.Equal(2, rig.Telemetry.Snapshot().Told.Touches);
        Assert.True(rig.Safety.Status.IsRunning);
    }

    // ---- lost data ends no run (the owner's order, 2026-12-26) ----

    [Fact]
    public void Garbled_lines_cost_lines_and_no_run()
    {
        using var rig = Running(290, Stand(60));
        for (var i = 0; i < 40; i++)
        {
            rig.Link.Feed(Encoding.ASCII.GetBytes("  A:1.B:x7C::;VD E; "));
            rig.Idle(100);
        }

        Assert.True(rig.Telemetry.Snapshot().MalformedCount > 10);
        Assert.True(rig.Safety.Status.IsRunning);
    }

    [Theory]
    [InlineData(220, true)]
    [InlineData(211, false)] // it stops by itself only after 3 s: the app waits 0.6 s for it, as ever
    public void Without_the_status_line_the_run_goes_on_while_the_fast_data_comes(int version, bool goesOn)
    {
        using var rig = Running(version, Stand(60));
        rig.Idle(3000);
        rig.LineUnheard = true;
        rig.Idle(5000);
        Assert.Equal(goesOn, rig.Safety.Status.IsRunning);
        rig.LineUnheard = false;
        rig.Idle(3000);
        Assert.Equal(goesOn, rig.Safety.Status.IsRunning);
    }

    [Theory]
    [InlineData("wheel")]
    [InlineData("lean")]
    public void Then_the_wheel_speeds_and_the_lean_are_watched_in_the_fast_data(string what)
    {
        using var rig = Running(290, Stand(60));
        rig.Idle(3000);
        rig.LineUnheard = true;
        rig.Idle(2000);
        Assert.True(rig.Safety.Status.IsRunning);
        if (what == "wheel")
        {
            rig.WheelA = 127;
        }
        else
        {
            rig.Roll += 12;
        }

        rig.Idle(200);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal(what == "wheel" ? "Reaction wheel too fast" : "Leaning too far", rig.Safety.Status.Alert?.Title);
    }

    /// <summary>
    /// The owner's decision of 2026-12-27 (F16): the reaction wheels' stops go up by 20, and the app's limits follow. From 2.9.2 on the firmware
    /// stops at 110 for 1 s, 120 for 0.5 s and 130 at once, and the app above 120; with an older firmware the app stops above 100 as ever.
    /// </summary>
    [Theory]
    [InlineData(291, 100, true)]
    [InlineData(291, 105, false)]
    [InlineData(292, 105, true)]
    [InlineData(292, 120, true)]
    [InlineData(292, 121, false)]
    public void From_292_on_the_apps_wheel_stop_is_20_higher_as_the_firmwares_are(int version, int wheel, bool goesOn)
    {
        using var rig = Running(version, Stand(60));
        rig.Idle(3000);
        rig.LineUnheard = true;
        rig.Idle(2000);
        Assert.True(rig.Safety.Status.IsRunning);
        rig.WheelA = wheel;
        rig.Idle(200);
        Assert.Equal(goesOn, rig.Safety.Status.IsRunning);
        if (!goesOn)
        {
            Assert.Equal("Reaction wheel too fast", rig.Safety.Status.Alert?.Title);
        }
    }

    [Fact]
    public void A_second_without_any_sign_of_the_robot_is_a_lost_link()
    {
        using var rig = Running(290, Stand(60));
        rig.Idle(3000);
        rig.Silent = true;
        rig.Idle(800);
        Assert.True(rig.Safety.Status.IsRunning);
        rig.Idle(300);
        Assert.False(rig.Safety.Status.IsArmed);
        Assert.Equal("Telemetry stopped", rig.Safety.Status.Alert?.Title);
        Assert.Contains(UniRig.Stop, rig.Names);
    }
}
