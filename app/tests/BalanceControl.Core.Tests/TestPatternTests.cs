using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The test pattern that the app plays by itself (owner's approval, 2026-12-21): it drives and turns with no key held, and every stop ends
/// it at once.
/// </summary>
public sealed class TestPatternTests
{
    private static readonly string[] Movements = ["forward", "back", "left", "right", "forward_left", "forward_right", "back_left", "back_right"];

    private static UniRig Ready(bool pattern = true, int version = 202)
    {
        var rig = new UniRig();
        rig.Open(version);
        rig.Pages[0] = version == 203 ? [720, 900, 600, 100, 10] : [480, 600, 350, 300, 30];
        rig.Pages[1] = version == 203 ? [620, 560, 200, 250, 300] : [440, 500, 180, 200, 560];
        if (version == 203) { rig.Pages[2] = [60, 20, 10, 90, 25]; }
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        if (pattern)
        {
            var on = rig.Safety.SetPattern(TestPattern.BenchDay6);
            Assert.True(on.Success, on.Message);
        }

        return rig;
    }

    private static void Start(UniRig rig)
    {
        rig.Upright();
        rig.Advance(400);
        var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (12, -12); // it balances
        Assert.True(rig.Safety.Status.IsRunning);
    }

    /// <summary>Hands off the keys; a turn is over two seconds after it began.</summary>
    private static void Play(UniRig rig, int milliseconds, Func<bool>? until = null)
    {
        var turning = 0;
        for (var t = 0; t < milliseconds && until?.Invoke() != true; t += 25)
        {
            rig.Safety.ReportInput(DriveIntent.None);
            rig.Advance(25);
            turning = (rig.OpenFlags & UnicycleFirmware.FlagTurning) != 0 ? turning + 25 : 0;
            if (turning >= 2000)
            {
                rig.OpenFlags &= ~UnicycleFirmware.FlagTurning;
            }
        }
    }

    private static List<(DateTimeOffset Time, string Name)> Moves(UniRig rig) =>
        [.. rig.Frames.Concat(rig.OpenFrames).Where(f => Movements.Contains(f.Name) || f.Name.StartsWith("turn_", StringComparison.Ordinal)).OrderBy(f => f.Time)];

    private static void Down(UniRig rig)
    {
        (rig.Roll, rig.Pitch, rig.WheelA, rig.WheelB) = (1.7, -95.0, 0, 0);
        rig.Advance(9000);
        rig.WaitForSettings();
    }

    [Theory]
    [InlineData(202)]
    [InlineData(203)]
    public void It_plays_the_whole_pattern_and_then_stops(int version)
    {
        using var rig = Ready(version: version);
        Assert.Equal(TimeSpan.FromSeconds(420), rig.Safety.Status.RunLimit);
        Assert.Null(rig.Safety.Status.Lockout);
        Assert.Null(rig.Safety.Status.Alert); // the gains of 2.0.2 and 2.0.3 are known
        rig.OpenFrames.Clear();
        Start(rig);
        var began = rig.Time.GetUtcNow();
        Play(rig, 400_000, () => !rig.Safety.Status.IsRunning);
        var moves = Moves(rig);
        var order = moves.Select(m => m.Name).Aggregate(new List<string>(), (list, name) =>
        {
            if (list.Count == 0 || list[^1] != name || name.StartsWith("turn_", StringComparison.Ordinal))
            {
                list.Add(name);
            }

            return list;
        });
        Assert.Equal(["forward", "back", "turn_left_90", "turn_right_90", "turn_left_90", "turn_left_90", "turn_left_90", "turn_left_90"], order);

        double At(string name) => (moves.First(m => m.Name == name).Time - began).TotalSeconds;
        Assert.InRange(At("forward"), 9.9, 10.3);
        Assert.InRange(At("back"), 15.9, 16.4);
        Assert.InRange(At("turn_left_90"), 21.9, 22.9);
        foreach (var way in new[] { "forward", "back" })
        {
            // Held for a second, then released.
            Assert.InRange((moves.Last(m => m.Name == way).Time - moves.First(m => m.Name == way).Time).TotalSeconds, 0.35, 1.05);
            var released = rig.Frames.First(f => f.Name == UniRig.Neutral && f.Time > moves.First(m => m.Name == way).Time);
            Assert.InRange((released.Time - moves.First(m => m.Name == way).Time).TotalSeconds, 0.95, 1.25);
        }

        var stop = rig.Frames.Last(f => f.Name == UniRig.Stop);
        Assert.InRange((stop.Time - moves[^1].Time).TotalSeconds, 60, 64); // the last turn, then a minute of standing
        rig.Advance(600);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Equal(StoppedBy.App, rig.Safety.Status.LastRun!.By);
        Assert.Contains("run 1 of 3", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        Assert.Contains("plays run 2 of 3", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        rig.AssertGaps();
    }

    /// <summary>
    /// The one gap of 0.4 s in every drive of a recorded pattern run is the app's rhythm, no frame that is missing or not logged: a direction
    /// goes out, twice more 0.2 s apart, then every 0.4 s, which leaves a slot free for the release. Firmware 2.x holds a direction for 0.6 s
    /// after its last frame (PR-10), so it never lets go in between.
    /// </summary>
    [Fact]
    public void A_drive_of_a_second_is_four_frames_with_the_longer_pause_before_the_last()
    {
        using var rig = Ready(version: 203);
        Start(rig);
        Play(rig, 18_000);
        foreach (var way in new[] { "forward", "back" })
        {
            var sent = Moves(rig).Where(m => m.Name == way).Select(m => m.Time).ToList();
            var released = rig.Frames.First(f => f.Name == UniRig.Neutral && f.Time > sent[0]).Time;
            var gaps = sent.Append(released).Zip(sent.Skip(1).Append(released), (a, b) => (b - a).TotalMilliseconds).Take(sent.Count).ToList();
            Assert.Equal(4, sent.Count);
            Assert.All(gaps, gap => Assert.InRange(gap, 200, 599)); // never closer than allowed, never as long as the robot's 0.6 s
            Assert.Equal(2, gaps.IndexOf(gaps.Max()));
            Assert.InRange(gaps[2], 400, 450);
            Assert.Equal(sent.Count, rig.Journal.Snapshot().Count(e => e.Category == EventCategory.Transmit && e.Message.Contains($" {way} ", StringComparison.Ordinal)));
        }
    }

    /// <summary>
    /// Bench day 7, run 2: both reaction wheels stood just under 40, one touched it as the first left turn was due, the app's own gate
    /// held the turn back, and the pattern went on to the next step and counted as whole. Now the step waits and asks again.
    /// </summary>
    [Fact]
    public void A_turn_that_the_gate_held_back_is_asked_again_and_the_step_counts_only_once_it_was_made()
    {
        using var rig = Ready(version: 203);
        rig.OpenFrames.Clear();
        Start(rig);
        Play(rig, 60_000, () => rig.Journal.Snapshot().Any(e => e.Message == "Turn by angle asked for"));
        var step = rig.Safety.Status.PatternText;
        Assert.Contains("90° left", step, StringComparison.Ordinal);
        (rig.WheelA, rig.WheelB) = (41, -12); // too fast for a turn in the very moment it would be sent
        Play(rig, 3000);
        Assert.DoesNotContain(rig.OpenFrames, f => f.Name.StartsWith("turn_", StringComparison.Ordinal));
        Assert.Equal(step, rig.Safety.Status.PatternText); // it waits; it does not go on
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Test pattern: the turn waits");
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Null(rig.Safety.Status.Alert); // and no warning for each try

        (rig.WheelA, rig.WheelB) = (12, -12);
        Play(rig, 400_000, () => !rig.Safety.Status.IsRunning);
        var turns = rig.OpenFrames.Where(f => f.Name.StartsWith("turn_", StringComparison.Ordinal)).Select(f => f.Name).ToList();
        Assert.Equal(["turn_left_90", "turn_right_90", "turn_left_90", "turn_left_90", "turn_left_90", "turn_left_90"], turns); // all six, each once
        Assert.Contains("run 1 of 3", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        Assert.Contains("The whole pattern was played", rig.Safety.Status.PatternText, StringComparison.Ordinal);
    }

    [Fact]
    public void A_turn_that_the_robot_refuses_ends_the_run_and_the_pattern_does_not_count()
    {
        using var rig = Ready(version: 203);
        rig.OpenFrames.Clear();
        rig.RefusesTurn = true;
        Start(rig);
        Play(rig, 60_000, () => !rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.IsRunning);
        rig.Advance(600);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Single(rig.OpenFrames, f => f.Name.StartsWith("turn_", StringComparison.Ordinal)); // not tried again: the robot has seen it
        Assert.Contains("was not made", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        Assert.Contains("does not count", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        Assert.Contains("plays run 1 of 3", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        Assert.Contains(UniRig.Stop, rig.Names);
    }

    /// <summary>Every way a run can be stopped, while the pattern stands, drives and turns.</summary>
    public static TheoryData<string, string> Stops()
    {
        var data = new TheoryData<string, string>();
        foreach (var stop in new[]
        {
            "Space, Esc or B", "disarm", "focus lost", "page left", "no input", "lean", "reaction wheel", "battery", "supervised off", "closing", "telemetry", "firmware",
        })
        {
            foreach (var step in new[] { "stand", "forward", "back", "turn asked", "turning" })
            {
                data.Add(stop, step);
            }
        }

        return data;
    }

    [Theory]
    [MemberData(nameof(Stops))]
    public void Every_stop_ends_it_at_once(string stop, string step)
    {
        using var rig = Ready();
        rig.OpenFrames.Clear();
        Start(rig);
        PlayTo(rig, step);
        Assert.True(rig.Safety.Status.PatternPlaying);
        var before = Moves(rig).Count;
        var at = rig.Time.GetUtcNow();
        var reports = true;
        Task<bool>? closing = null;
        switch (stop)
        {
            case "Space, Esc or B":
                rig.Safety.EmergencyStop("Space");
                break;
            case "disarm":
                rig.Safety.Disarm();
                break;
            case "focus lost":
                rig.Safety.OnFocusLost();
                break;
            case "page left":
                rig.Safety.ReleaseInput("page left");
                reports = false;
                break;
            case "no input":
                reports = false;
                break;
            case "lean":
                rig.Roll += 9;
                break;
            case "reaction wheel":
                rig.WheelA = 101;
                break;
            case "battery":
                rig.Volts = 21.0;
                break;
            case "supervised off":
                rig.Safety.SetSupervised(false);
                break;
            case "closing":
                closing = rig.Safety.StopAndDisarmAsync("closing", TimeSpan.FromSeconds(2));
                break;
            case "telemetry":
                rig.Silent = true;
                break;
            case "firmware": // its own reaction wheel limit: the motors are off and it falls
                rig.Pages[3][3] = 3;
                (rig.WheelA, rig.WheelB) = (0, 0);
                rig.Upright(1.7, -95);
                break;
        }

        for (var t = 0; t < 10_000; t += 25)
        {
            if (reports)
            {
                rig.Safety.ReportInput(DriveIntent.None);
            }

            rig.Advance(25);
        }

        // By the operator: with the next free place on the line. By a rule: once the rule has seen it.
        var limit = stop switch { "Space, Esc or B" or "disarm" or "supervised off" or "closing" => 230, "focus lost" => 260, "telemetry" => 1300, _ => 900 };
        var sent = rig.Frames.First(f => f.Time >= at && f.Name == UniRig.Stop);
        Assert.InRange((sent.Time - at).TotalMilliseconds, 0, limit);
        Assert.DoesNotContain(Moves(rig).Skip(before), m => m.Time > sent.Time); // and nothing moves it any more
        var status = rig.Safety.Status;
        Assert.False(status.IsArmed || status.IsRunning || status.PatternPlaying);
        Assert.True(status.StopConfirmed);
        Assert.Null(closing?.IsCompleted == false ? "never closed" : null);
        if (stop != "supervised off")
        {
            Assert.Contains("does not count", status.PatternText, StringComparison.Ordinal);
            Assert.Contains("run 1 of 3", status.PatternText, StringComparison.Ordinal);
        }

        rig.AssertGaps();
    }

    [Theory]
    [InlineData("Space, Esc or B")]
    [InlineData("focus lost")]
    public void No_movement_goes_out_after_the_operators_stop(string stop)
    {
        // At every 25 ms of the first 30 s: also between a step's begin and its frame.
        foreach (var offset in Enumerable.Range(0, 60).Select(i => 9_800 + (i * 235)))
        {
            using var rig = Ready();
            rig.OpenFrames.Clear();
            Start(rig);
            Play(rig, offset);
            var before = Moves(rig).Count;
            if (stop == "focus lost")
            {
                rig.Safety.OnFocusLost();
            }
            else
            {
                rig.Safety.EmergencyStop("Space");
            }

            Play(rig, 1500);
            Assert.Equal(before, Moves(rig).Count);
            Assert.False(rig.Safety.Status.IsRunning);
        }
    }

    [Fact]
    public void A_lost_link_ends_it_and_the_stop_goes_out_when_it_is_back()
    {
        using var rig = Ready();
        Start(rig);
        PlayTo(rig, "forward");
        var before = Moves(rig).Count;
        rig.Link.Drop();
        rig.Advance(200);
        Assert.False(rig.Safety.Status.IsRunning || rig.Safety.Status.PatternOn);
        for (var i = 0; i < 2000 && !rig.Connection.IsConnected; i++)
        {
            rig.Advance(5);
        }

        Assert.True(rig.Connection.IsConnected);
        rig.Advance(2000);
        Assert.Equal(before, Moves(rig).Count);
        Assert.True(rig.Link.Written.Count >= 2); // the stop and the released stick, before anything else
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.False(rig.Safety.Status.IsArmed || rig.Safety.Status.PatternOn);
    }

    [Fact]
    public void A_direction_key_takes_over_and_the_robot_balances_on()
    {
        using var rig = Ready();
        rig.OpenFrames.Clear();
        Start(rig);
        PlayTo(rig, "turning");
        rig.Hold(new DriveIntent(-1, 0), 600);
        Assert.False(rig.Safety.Status.PatternPlaying);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Contains(rig.Frames, f => f.Name == "back");
        var turns = rig.OpenFrames.Count(f => f.Name.StartsWith("turn_", StringComparison.Ordinal));
        Play(rig, 20_000);
        Assert.True(rig.Safety.Status.IsRunning); // under the operator's hands, up to the time limit
        Assert.Equal(turns, rig.OpenFrames.Count(f => f.Name.StartsWith("turn_", StringComparison.Ordinal)));
        Assert.Equal(UniRig.Neutral, rig.Frames[^1].Name);
    }

    [Fact]
    public void It_waits_for_calm_wheels_and_gives_up_on_a_turn_that_never_ends()
    {
        using var rig = Ready();
        rig.OpenFrames.Clear();
        Start(rig);
        PlayTo(rig, "turning");
        rig.OpenFlags &= ~UnicycleFirmware.FlagTurning;
        rig.WheelA = 45;
        rig.Idle(10_000);
        Assert.Equal(1, rig.OpenFrames.Count(f => f.Name.StartsWith("turn_", StringComparison.Ordinal)));
        rig.WheelA = 10;
        rig.Idle(1500);
        Assert.Equal(2, rig.OpenFrames.Count(f => f.Name.StartsWith("turn_", StringComparison.Ordinal)));
        rig.Idle((int)SafetyController.PatternTurnMost.TotalMilliseconds + 1000); // its flag stays on
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Contains(rig.Frames.Skip(1), f => f.Name == UniRig.Stop);
        Assert.Contains("did not come to an end", rig.Safety.Status.LastRun!.Why, StringComparison.Ordinal);
    }

    [Fact]
    public void The_run_limit_holds_over_the_pattern()
    {
        using var rig = Ready();
        Start(rig);
        for (var t = 0; t < 421_000 && rig.Safety.Status.IsRunning; t += 25)
        {
            // Turns that take 70 s each: the pattern would need eight minutes.
            rig.Safety.ReportInput(DriveIntent.None);
            rig.Advance(25);
            if (t % 70_000 == 0)
            {
                rig.OpenFlags &= ~UnicycleFirmware.FlagTurning;
            }
        }

        Assert.False(rig.Safety.Status.IsRunning);
        Assert.InRange(rig.Safety.Status.LastRun!.Ran.TotalSeconds, 60, 420.2);
    }

    [Fact]
    public void It_makes_three_runs_each_armed_and_started_anew_and_is_off_then()
    {
        using var rig = Ready();
        for (var run = 1; run <= 3; run++)
        {
            Assert.True(rig.Safety.Status.PatternOn);
            Start(rig);
            Play(rig, 400_000, () => !rig.Safety.Status.IsRunning);
            Assert.False(rig.Safety.Status.IsArmed);
            var frames = Moves(rig).Count;
            Down(rig);
            Assert.Equal(frames, Moves(rig).Count); // nothing until the next start
        }

        Assert.False(rig.Safety.Status.PatternOn);
        Assert.Equal(3, rig.Names.Count(n => n == UniRig.Start));
        var moves = Moves(rig).Count;
        Start(rig);
        Play(rig, 30_000);
        Assert.Equal(moves, Moves(rig).Count);
    }

    [Fact]
    public void It_can_only_be_switched_on_for_an_open_firmware_supervised_and_disarmed()
    {
        using (var stock = new UniRig())
        {
            Assert.False(stock.Safety.SetPattern(TestPattern.BenchDay6).Success); // not connected
            stock.Connect();
            Assert.False(stock.Safety.SetPattern(TestPattern.BenchDay6).Success);
        }

        using var rig = Ready(pattern: false);
        rig.Safety.SetSupervised(false);
        Assert.Contains("supervised", rig.Safety.WhyNoPattern(), StringComparison.Ordinal);
        rig.Safety.SetSupervised(true, confirmed: true);
        Assert.Null(rig.Safety.WhyNoPattern());
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        Assert.False(rig.Safety.SetPattern(TestPattern.BenchDay6).Success);
        rig.Safety.Disarm();
        Assert.True(rig.Safety.SetPattern(TestPattern.BenchDay6).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
        Assert.False(rig.Safety.Status.PatternOn); // it was approved for its own run length
    }

    [Fact]
    public void A_start_with_the_robots_own_button_does_not_play_it()
    {
        using var rig = Ready();
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1000);
        (rig.WheelA, rig.WheelB) = (25, -25);
        rig.Idle(600);
        Assert.True(rig.Safety.Status.IsRunning);
        (rig.WheelA, rig.WheelB) = (8, -8);
        rig.Idle(30_000);
        Assert.False(rig.Safety.Status.PatternPlaying);
        Assert.Empty(Moves(rig));
    }

    [Fact]
    public void Its_turn_buttons_wait_while_it_plays()
    {
        using var rig = Ready();
        Start(rig);
        Play(rig, 4000);
        Assert.False(rig.Safety.RequestTurn(900, "test").Success);
        Assert.Contains("test pattern", rig.Safety.WhyNoTurn(900), StringComparison.Ordinal);
    }

    [Fact]
    public void Every_step_is_a_frame_the_app_may_send_anyway()
    {
        foreach (var pattern in new[] { TestPattern.BenchDay6, TestPattern.DataDay })
        {
            foreach (var step in pattern.Steps)
            {
                Assert.True(step.Action != PatternAction.Turn || UnicycleFrameCodec.Turns.Contains(step.Amount));
                Assert.True(step.Action != PatternAction.Drive || Math.Abs(step.Amount) == 1);          // forward or back, no other direction
                Assert.True(step.Action != PatternAction.Drive || step.For <= TimeSpan.FromSeconds(2));
            }

            Assert.Contains(pattern.RunLimit, UnicycleProfile.Instance.Balance!.RunLimits);
            Assert.Equal(TimeSpan.FromSeconds(420), pattern.RunLimit);
        }

        Assert.Null(TestPattern.BenchDay6.Approval);     // approved for good on 2026-12-21
        Assert.NotNull(TestPattern.DataDay.Approval);    // this one never is: typed on the day
        Assert.All(TestPattern.DataDay.Steps.Where(s => s.Action == PatternAction.Turn), s => Assert.Contains(Math.Abs(s.Amount), new[] { 150, 450, 900 }));
    }

    /// <summary>
    /// The data day's pattern (F5): off by default, and the switch is refused until the owner typed its sentence with the day's date. The
    /// approval is for that pattern and that day, is never saved, and opens nothing else: the gates of the other pattern all still hold.
    /// </summary>
    [Fact]
    public void The_data_days_pattern_needs_the_owners_typed_approval_of_the_day()
    {
        using var rig = Ready(pattern: false);
        // Five minutes before the owner's midnight, so that the day ends within minutes: a whole day of the app's timers on this clock took
        // five minutes of the test run, and under coverage more than the ten that CI gives it (F6).
        var utc = rig.Time.GetUtcNow().TimeOfDay;
        var beforeMidnight = -(new TimeSpan(utc.Hours, utc.Minutes, 0) + TimeSpan.FromMinutes(5));
        rig.Time.SetLocalTimeZone(TimeZoneInfo.CreateCustomTimeZone("five to midnight", beforeMidnight, "five to midnight", "five to midnight"));
        var today = DateOnly.FromDateTime(rig.Time.GetLocalNow().DateTime);
        Assert.Equal((23, 55), (rig.Time.GetLocalNow().Hour, rig.Time.GetLocalNow().Minute));
        var sentence = TestPattern.DataDay.ApprovalFor(today)!;
        Assert.Equal($"I approve the data day pattern for {today:yyyy-MM-dd}", sentence);
        Assert.False(rig.Safety.Status.PatternOn);
        Assert.False(rig.Safety.IsPatternApproved(TestPattern.DataDay));
        Assert.True(rig.Safety.IsPatternApproved(TestPattern.BenchDay6));

        var refused = rig.Safety.SetPattern(TestPattern.DataDay);
        Assert.False(refused.Success);
        Assert.Contains(sentence, refused.Message, StringComparison.Ordinal);
        Assert.False(rig.Safety.Status.PatternOn);

        foreach (var wrong in new[] { null, string.Empty, "yes", "I approve", TestPattern.DataDay.Approval!, TestPattern.DataDay.ApprovalFor(today.AddDays(-1))!, sentence + " and more" })
        {
            Assert.False(rig.Safety.ApprovePattern(TestPattern.DataDay, wrong).Success);
            Assert.False(rig.Safety.SetPattern(TestPattern.DataDay).Success);
        }

        Assert.True(rig.Safety.ApprovePattern(TestPattern.DataDay, "  " + sentence.ToUpperInvariant() + ". ").Success);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.StartsWith("Owner's typed approval", StringComparison.Ordinal) && e.Detail!.Contains(today.ToString("yyyy-MM-dd", System.Globalization.CultureInfo.InvariantCulture), StringComparison.Ordinal));

        // The approval opens the switch and nothing else: every other gate is the other pattern's.
        rig.Safety.SetSupervised(false);
        Assert.False(rig.Safety.SetPattern(TestPattern.DataDay).Success);
        rig.Safety.SetSupervised(true, confirmed: true);
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        Assert.False(rig.Safety.SetPattern(TestPattern.DataDay).Success); // armed
        rig.Safety.Disarm();
        Assert.Empty(Moves(rig));

        var on = rig.Safety.SetPattern(TestPattern.DataDay);
        Assert.True(on.Success, on.Message);
        Assert.Equal((true, "Data day"), (rig.Safety.Status.PatternOn, rig.Safety.Status.PatternName));
        Assert.Equal(TimeSpan.FromSeconds(420), rig.Safety.Status.RunLimit);
        Assert.Empty(Moves(rig)); // switching it on sends nothing

        // The next day it is gone: a start then plays nothing, and the switch is refused again.
        Assert.True(rig.Safety.IsPatternApproved(TestPattern.DataDay));
        rig.Time.Advance(TimeSpan.FromMinutes(6));
        Assert.Equal(today.AddDays(1), DateOnly.FromDateTime(rig.Time.GetLocalNow().DateTime));
        Assert.False(rig.Safety.IsPatternApproved(TestPattern.DataDay));
        rig.Safety.SetPattern(null);
        Assert.False(rig.Safety.SetPattern(TestPattern.DataDay).Success);
    }

    /// <summary>The pattern the app plays is the one that was simulated: both read protocol/test-vectors.json.</summary>
    [Fact]
    public void The_data_days_pattern_is_the_one_the_simulation_plays()
    {
        var shared = TestVectors.DataDayPattern;
        var steps = shared.GetProperty("steps").EnumerateArray().Select(s => s.EnumerateArray().ToList()).Select(s => s[0].GetString() switch
        {
            "stand" => new PatternStep(PatternAction.Stand, TimeSpan.FromSeconds(s[1].GetInt32())),
            "drive" => new PatternStep(PatternAction.Drive, TimeSpan.FromSeconds(s[2].GetInt32()), s[1].GetInt32()),
            _ => new PatternStep(PatternAction.Turn, Amount: s[1].GetInt32() * 10),
        }).ToList();
        Assert.Equal(steps, TestPattern.DataDay.Steps);
        Assert.Equal(shared.GetProperty("run_limit_s").GetInt32(), TestPattern.DataDay.RunLimit.TotalSeconds);
        Assert.Equal(shared.GetProperty("runs").GetInt32(), TestPattern.DataDay.Runs);
        Assert.Equal(shared.GetProperty("approval").GetString(), TestPattern.DataDay.Approval);
    }

    /// <summary>It plays as the other pattern does: each step a frame the app has anyway, and Space ends it at once.</summary>
    [Fact]
    public void The_data_days_pattern_plays_its_steps_and_stops_like_the_other()
    {
        using var rig = Ready(pattern: false, version: 203);
        var today = DateOnly.FromDateTime(rig.Time.GetLocalNow().DateTime);
        Assert.True(rig.Safety.ApprovePattern(TestPattern.DataDay, TestPattern.DataDay.ApprovalFor(today)).Success);
        Assert.True(rig.Safety.SetPattern(TestPattern.DataDay).Success);
        Start(rig);
        Play(rig, 19_000);
        Assert.Empty(Moves(rig));                                   // it stands 20 s first
        Play(rig, 60_000, () => Moves(rig).Any(m => m.Name == "forward"));
        Assert.Contains(Moves(rig), m => m.Name == "forward");      // after two quarter turns: forward
        Assert.True(rig.Safety.Status.PatternPlaying);
        Assert.Equal(["turn_left_90", "turn_right_90"], Moves(rig).Where(m => m.Name.StartsWith("turn_", StringComparison.Ordinal)).Select(m => m.Name).Distinct());
        Assert.DoesNotContain(Moves(rig), m => m.Name is not ("forward" or "turn_left_90" or "turn_right_90"));
        rig.Safety.EmergencyStop("Space");
        rig.Idle(200);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.PatternPlaying);
        var sent = Moves(rig).Count;
        Play(rig, 5000);
        Assert.Equal(sent, Moves(rig).Count);                       // nothing more of it is sent
    }

    private static void PlayTo(UniRig rig, string step)
    {
        var turns = rig.OpenFrames.Count(f => f.Name.StartsWith("turn_", StringComparison.Ordinal));
        switch (step)
        {
            case "stand":
                Play(rig, 4000);
                break;
            case "turn asked":
                Play(rig, 60_000, () => rig.Safety.Status.Turning);
                break;
            case "turning":
                Play(rig, 60_000, () => rig.OpenFrames.Count(f => f.Name.StartsWith("turn_", StringComparison.Ordinal)) > turns);
                Play(rig, 500);
                Assert.True(rig.Safety.Status.Turning);
                break;
            default:
                Play(rig, 60_000, () => rig.Names.Contains(step));
                break;
        }
    }
}
