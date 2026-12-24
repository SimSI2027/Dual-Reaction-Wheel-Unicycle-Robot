using BalanceControl.Core.Conductor;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The bench day setting, for an operator who is alone: a run also ends at a reaction wheel above 90 later than 3 s after GO, at any
/// reaction wheel at 100, and at a lean over 5 degrees. It may end a run sooner than without it, never later. The zeros are 3.0 and 1.0.
/// </summary>
public sealed class BenchDayTests
{
    private static UniRig Running(bool benchDay = true, int seconds = 30)
    {
        var rig = new UniRig();
        Assert.True(rig.Safety.SetBenchDay(benchDay));
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(seconds)));
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        Assert.True(rig.Safety.Status.IsRunning);
        (rig.WheelA, rig.WheelB) = (6, -6);
        return rig;
    }

    /// <summary>Holds the readings and tells when the run ended, in ms from now; null while it still runs.</summary>
    private static int? EndsWithin(UniRig rig, int milliseconds)
    {
        for (var t = 0; t < milliseconds; t += 25)
        {
            rig.Idle(25);
            if (!rig.Safety.Status.IsRunning)
            {
                return t + 25;
            }
        }

        return null;
    }

    private static void AssertStopped(UniRig rig, string why)
    {
        var status = rig.Safety.Status;
        Assert.False(status.IsArmed);
        Assert.Equal(StoppedBy.App, status.LastRun!.By);
        Assert.Contains(why, status.LastRun.Why, StringComparison.Ordinal);
        rig.Idle(800);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2)); // the stop really went out, and nothing after it
        Assert.True(rig.Safety.Status.StopConfirmed);
        rig.AssertGaps();
    }

    // ---- the setting ------------------------------------------------------------------------------------

    [Fact]
    public void It_is_off_at_first_stays_with_the_next_link_and_cannot_be_switched_while_armed()
    {
        using var rig = new UniRig();
        Assert.False(rig.Safety.Status.BenchDayOn);
        Assert.True(rig.Safety.SetBenchDay(true));
        rig.ReadyToStart();
        Assert.True(rig.Safety.Status.BenchDayOn);
        Assert.False(rig.Safety.SetBenchDay(false));
        Assert.True(rig.Safety.Status.BenchDayOn);
        rig.Safety.Disarm();
        rig.Idle(800);
        rig.PowerCycle();
        Assert.True(rig.Safety.Status.BenchDayOn);
        Assert.True(rig.Safety.SetBenchDay(false));
        Assert.False(rig.Safety.Status.BenchDayOn);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Bench day: ON" && e.Detail == BenchDay.Text);
    }

    [Fact]
    public void Its_limits_are_the_decided_ones_and_below_the_ones_that_always_hold()
    {
        Assert.Equal((100, 90, 3.0, 5.0), (BenchDay.WheelAtOnce, BenchDay.Wheel, BenchDay.StartTime.TotalSeconds, BenchDay.Lean)); // wheels: F3-LOG, CD-22 (2026-12-20)
        var rules = UnicycleProfile.Instance.Balance!;
        Assert.Equal((100, 100, 8.0), (rules.StopWheel, rules.TurnStopWheel, rules.StopLean)); // 100 standing too since the owner's decision of 2026-12-20 (CD-22)
        Assert.True(BenchDay.WheelAtOnce <= rules.StopWheel && BenchDay.Lean < rules.StopLean);
    }

    // ---- each stop ----------------------------------------------------------------------------------------

    [Theory]
    [InlineData(91, 0)]
    [InlineData(0, -91)]
    [InlineData(-99, 12)]
    public void A_wheel_above_90_later_than_3_s_ends_it(int a, int b)
    {
        using var rig = Running();
        rig.Idle(3500);
        (rig.WheelA, rig.WheelB) = (a, b);
        Assert.InRange(EndsWithin(rig, 1000) ?? -1, 0, 250); // with the next status line
        AssertStopped(rig, "s after GO; the limit is 90 from 3 s on.");
    }

    [Fact]
    public void A_wheel_at_90_goes_on()
    {
        using var rig = Running();
        rig.Idle(3500);
        (rig.WheelA, rig.WheelB) = (90, -90);
        Assert.Null(EndsWithin(rig, 5000));
    }

    /// <summary>Up to 100 in the first three seconds is a normal start (review F1, CoS 2026-12-20). Still above 90 after them, it is not.</summary>
    [Fact]
    public void A_wheel_above_90_in_the_first_3_s_is_a_normal_start()
    {
        using (var rig = Running())
        {
            (rig.WheelA, rig.WheelB) = (99, -95);
            rig.Idle(2800);
            Assert.True(rig.Safety.Status.IsRunning);
            (rig.WheelA, rig.WheelB) = (20, -20);
            Assert.Null(EndsWithin(rig, 5000));
        }

        using var still = Running();
        (still.WheelA, still.WheelB) = (95, -94);
        Assert.InRange(EndsWithin(still, 5000) ?? -1, 2950, 3250); // 25 ms had passed already
        AssertStopped(still, "Bench day: the reaction wheels read 95 and -94, 3.");
    }

    /// <summary>The controller looks every 20 ms at lines that come every 200 ms: a line from 2.9 s is not held against the robot at 3.05 s.</summary>
    [Theory]
    [InlineData(3050, 150, 95, false)]
    [InlineData(3000, 0, 95, false)]
    [InlineData(3050, 40, 95, true)]
    [InlineData(3050, 40, 90, false)]
    [InlineData(3050, 150, 100, true)]
    public void A_reading_counts_for_the_moment_it_arrived(int ran, int age, int wheel, bool ends)
    {
        var snapshot = new TelemetrySnapshot { Profile = UnicycleProfile.Instance, Roll = 3.0, Pitch = 1.0, Wheel = wheel, WheelB = -wheel, Age = TimeSpan.FromMilliseconds(age) };
        Assert.Equal(ends, BenchDay.Check(TimeSpan.FromMilliseconds(ran), snapshot) is not null);
    }

    [Theory]
    [InlineData(100, 0, 300)]
    [InlineData(0, -100, 300)]
    [InlineData(100, 0, 5000)]
    public void A_wheel_at_100_ends_it_at_any_time(int a, int b, int after)
    {
        using var rig = Running();
        rig.Idle(after);
        (rig.WheelA, rig.WheelB) = (a, b);
        Assert.InRange(EndsWithin(rig, 1000) ?? -1, 0, 250);
        AssertStopped(rig, "the limit is 100 at any time.");
    }

    [Theory]
    [InlineData(8.1, 1.0, 300)]
    [InlineData(-2.1, 1.0, 300)]
    [InlineData(3.0, 6.1, 4000)]
    [InlineData(3.0, -4.1, 4000)]
    public void A_lean_over_5_degrees_ends_it_at_any_time(double roll, double pitch, int after)
    {
        using var rig = Running();
        rig.Idle(after);
        rig.Upright(roll, pitch);
        Assert.InRange(EndsWithin(rig, 1000) ?? -1, 0, 250);
        AssertStopped(rig, "Bench day: it is 5.1\u00B0 away from its zeros; the limit is 5\u00B0.");
    }

    [Fact]
    public void A_lean_of_5_degrees_goes_on()
    {
        using var rig = Running();
        rig.Upright(7.9, -3.9);
        Assert.Null(EndsWithin(rig, 3000));
    }

    [Fact]
    public void A_turn_raises_none_of_them()
    {
        using var rig = Running();
        rig.Idle(1700); // directions are taken from 1.5 s on
        rig.WheelA = 100;
        rig.Hold(new DriveIntent(0, 1), 250);
        Assert.False(rig.Safety.Status.IsRunning); // without the setting: only above 100
    }

    [Fact]
    public void A_run_begun_with_the_robots_own_button_has_them_too()
    {
        using var rig = new UniRig();
        Assert.True(rig.Safety.SetBenchDay(true));
        rig.ReadyToStart();
        rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10));
        (rig.WheelA, rig.WheelB) = (10, -10);
        rig.Idle(400);
        Assert.True(rig.Safety.Status.IsRunning);
        rig.Upright(8.5);
        Assert.NotNull(EndsWithin(rig, 400));
        AssertStopped(rig, "the limit is 5");
    }

    // ---- only sooner ------------------------------------------------------------------------------------------

    /// <summary>
    /// The same made-up readings with and without it, 400 times: the run never lasts longer with it, and an end that is not one of its own
    /// is the same to the millisecond and the word.
    /// </summary>
    [Fact]
    public void It_never_lets_a_run_last_longer_than_without_it()
    {
        static (int Ended, string Why) Play(int seed, bool benchDay)
        {
            var random = new Random(seed);
            using var rig = Running(benchDay, seconds: 10);
            double a = 6, b = -6, roll = 3, pitch = 1;
            var restless = random.NextDouble();
            var driving = random.Next(4) == 0;
            for (var t = 0; t < 11000; t += 200)
            {
                a += (random.NextDouble() - 0.5) * 40 * restless;
                b += (random.NextDouble() - 0.5) * 40 * restless;
                roll += (random.NextDouble() - 0.5) * 4 * restless;
                pitch += (random.NextDouble() - 0.5) * 4 * restless;
                (rig.WheelA, rig.WheelB) = ((int)a, (int)b);
                rig.Upright(Math.Round(roll, 1), Math.Round(pitch, 1));
                rig.Silent = random.Next(60) == 0;
                rig.Volts = random.Next(300) == 0 ? 22 : 24.9;
                var held = driving && random.Next(3) == 0 ? new DriveIntent(0, 1) : DriveIntent.None;
                for (var i = 0; i < 8; i++)
                {
                    rig.Hold(held, 25);
                    if (!rig.Safety.Status.IsRunning)
                    {
                        return (t + ((i + 1) * 25), rig.Safety.Status.LastRun!.Why);
                    }
                }
            }

            return (int.MaxValue, "never");
        }

        int sooner = 0, same = 0;
        for (var seed = 0; seed < 400; seed++)
        {
            var (without, with) = (Play(seed, false), Play(seed, true));
            Assert.True(with.Ended <= without.Ended, $"seed {seed}: {with} with it, {without} without");
            Assert.NotEqual(int.MaxValue, without.Ended); // the time limit at the latest
            if (with.Why.StartsWith("Bench day", StringComparison.Ordinal))
            {
                sooner++;
            }
            else
            {
                Assert.Equal(without, with); // nothing else changes
                same++;
            }
        }

        Assert.True(sooner > 50 && same > 50, $"{sooner} and {same}: the made-up runs show nothing");
    }

    /// <summary>Every other end of a run is where it was.</summary>
    [Theory]
    [InlineData("time")]
    [InlineData("silent")]
    [InlineData("no input")]
    [InlineData("focus")]
    public void The_other_ends_of_a_run_stay(string how)
    {
        (int?, string) Play(bool benchDay)
        {
            using var rig = Running(benchDay, seconds: 3);
            rig.Idle(1000);
            switch (how)
            {
                case "silent": rig.Silent = true; break;
                case "battery": rig.Volts = 22; break;
                case "focus": rig.Safety.OnFocusLost(); break;
                case "no input": rig.Advance(400); break;
            }

            return (EndsWithin(rig, 5000), rig.Safety.Status.LastRun!.Why);
        }

        Assert.Equal(Play(false), Play(true));
    }

    /// <summary>From one status line to the next a wheel or the lean can pass both limits: ended at the same moment, and told aloud.</summary>
    [Theory]
    [InlineData(101, 0, 3.0)]
    [InlineData(-120, 90, 3.0)]
    [InlineData(6, -6, 12.0)]
    [InlineData(6, -6, 25.0)]
    public void Past_both_limits_at_once_it_ends_at_the_same_moment(int a, int b, double roll)
    {
        (int? After, bool Told) Play(bool benchDay)
        {
            using var rig = Running(benchDay);
            var told = false;
            rig.Safety.RunEnded += (_, e) => told = e.BenchDay is not null;
            rig.Idle(1000);
            (rig.WheelA, rig.WheelB) = (a, b);
            rig.Upright(roll);
            return (EndsWithin(rig, 1000), told);
        }

        var (without, with) = (Play(false), Play(true));
        Assert.NotNull(without.After);
        Assert.Equal(without.After, with.After);
        Assert.Equal((false, true), (without.Told, with.Told));
    }

    [Fact]
    public void It_starts_nothing_and_opens_no_gate()
    {
        static string? Gate(bool benchDay)
        {
            using var rig = new UniRig();
            rig.Safety.SetBenchDay(benchDay);
            rig.ReadyToStart();
            rig.Upright(4.2); // 1.2 off: too far for a start by key
            rig.Idle(2000);
            rig.Safety.RequestStart("test");
            rig.Idle(200);
            Assert.Empty(rig.Frames);
            return rig.Safety.Status.StartGate;
        }

        Assert.NotNull(Gate(true));
        Assert.Equal(Gate(false), Gate(true));
    }

    // ---- the operator's own stops -----------------------------------------------------------------------------------

    [Theory]
    [InlineData("Space key")]
    [InlineData("controller B button")]
    [InlineData("STOP button")]
    public void Space_B_and_the_button_stop_it_at_once(string source)
    {
        using var rig = Running();
        rig.Idle(1000);
        rig.Safety.EmergencyStop(source);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal((StoppedBy.Owner, $"Stop: {source}."), (rig.Safety.Status.LastRun!.By, rig.Safety.Status.LastRun.Why));
        rig.Idle(800);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));
    }

    private static (TestConductor Conductor, TestConductorTests.FakeVoice Voice, List<VoiceEvent> Used) Conduct(UniRig rig)
    {
        var voice = new TestConductorTests.FakeVoice();
        var conductor = new TestConductor(voice, () => rig.Safety.Status, rig.Telemetry.Snapshot, rig.Safety.EmergencyStop, rig.Point.Record, rig.Journal, rig.Time);
        var used = new List<VoiceEvent>();
        conductor.VoiceUsed += (_, v) => used.Add(v);
        rig.Safety.RunEnded += (_, e) => // as in App.xaml.cs
        {
            if (e.BenchDay is { } limit)
            {
                conductor.RunStopped(limit.Say);
            }
        };
        return (conductor, voice, used);
    }

    /// <summary>No test and no countdown: the word works all the same, from the arming to the end of the run, and nothing else does.</summary>
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void The_word_stop_is_listened_for_while_armed(bool benchDay)
    {
        using var rig = new UniRig();
        rig.Safety.SetBenchDay(benchDay);
        var (conductor, voice, _) = Conduct(rig);
        using var __ = conductor;
        rig.Connect();
        rig.Advance(1000);
        Assert.False(voice.Listening); // disarmed: closed
        Assert.True(rig.Disconnect());
        rig.ReadyToStart();
        Assert.Equal(benchDay, voice.Listening);
        Assert.Equal(benchDay, conductor.View.Listening);
        rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30));
        rig.Safety.RequestStart("test");
        rig.Idle(3000);
        Assert.Equal(benchDay, voice.Listening);
        if (!benchDay)
        {
            return;
        }

        voice.Hear(VoiceCommand.Ready);
        voice.Hear(VoiceCommand.Done);
        rig.Idle(300);
        Assert.True(rig.Safety.Status.IsRunning);
        voice.Hear(VoiceCommand.Stop, 0.55);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal(StoppedBy.Owner, rig.Safety.Status.LastRun!.By);
        rig.Idle(800);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));
        Assert.False(voice.Listening); // disarmed again
    }

    // ---- shown and spoken --------------------------------------------------------------------------------------------

    [Theory]
    [InlineData("wheel late", "above 90")]
    [InlineData("wheel", "reached 100")]
    [InlineData("lean", "more than 5 degrees")]
    public void Each_stop_is_shown_and_spoken(string how, string words)
    {
        using var rig = Running();
        var (conductor, voice, used) = Conduct(rig);
        using var _ = conductor;
        var ended = new List<RunEndedEventArgs>();
        rig.Safety.RunEnded += (_, e) => ended.Add(e);
        rig.Idle(3500);
        Assert.Empty(voice.Said);
        switch (how)
        {
            case "wheel late": rig.WheelB = -94; break;
            case "wheel": rig.WheelA = 100; break;
            default: rig.Upright(8.6); break;
        }

        Assert.NotNull(EndsWithin(rig, 400));
        var say = Assert.Single(voice.Said);
        Assert.StartsWith("Bench day limit.", say, StringComparison.Ordinal);
        Assert.Contains(words, say, StringComparison.Ordinal);
        Assert.DoesNotContain("stop", say, StringComparison.OrdinalIgnoreCase); // its own microphone could hear it
        Assert.Contains(used, v => v.Direction == "said" && v.Text == say); // what the recording keeps
        Assert.Equal(say, Assert.Single(ended).BenchDay!.Say);

        var alert = rig.Safety.Status.Alert!;
        Assert.Equal(AlertLevel.Critical, alert.Level);
        Assert.StartsWith("Bench day: ", alert.Title, StringComparison.Ordinal);
        Assert.Contains("Stop sent, disarmed. Let it fall; switch it off.", alert.Message, StringComparison.Ordinal);
        Assert.Equal(ended[0].Fault, rig.Safety.Status.LastRun!.Why);
    }

    [Fact]
    public void Another_end_says_nothing_about_the_bench_day()
    {
        using var rig = Running();
        var (conductor, voice, _) = Conduct(rig);
        using var __ = conductor;
        RunEndedEventArgs? ended = null;
        rig.Safety.RunEnded += (_, e) => ended = e;
        rig.Silent = true; // a rule that always holds (the battery no longer ends a run: the owner's order F8)
        Assert.NotNull(EndsWithin(rig, 2000));
        Assert.Null(ended!.BenchDay);
        Assert.Empty(voice.Said);
    }

    /// <summary>A script that goes on by itself when the run is over must not talk over the reason.</summary>
    [Fact]
    public void A_test_script_waits_until_the_reason_was_heard()
    {
        using var rig = Running();
        var (conductor, voice, _) = Conduct(rig);
        using var __ = conductor;
        conductor.Begin(new TestScript
        {
            Id = "t", Title = "A test", Source = "here", About = "x", Needs = "y",
            Steps = [new TestStep { Id = "1", Say = "It runs.", Check = StepCheck.RunOver, Auto = true }, new TestStep { Id = "2", Say = "Switch it off." }],
        });
        rig.Idle(1000);
        rig.Upright(8.6);
        rig.Idle(3000);
        Assert.StartsWith("Bench day limit.", voice.Said[^1], StringComparison.Ordinal);
        rig.Idle(6000);
        Assert.Equal("Switch it off.", voice.Said[^1]);
    }
}
