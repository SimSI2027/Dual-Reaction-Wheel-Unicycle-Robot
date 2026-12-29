using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The end beep (S28; five of them since F24b, 2026-12-29): 5, 4, 3, 2, 1 before every planned end of a run, one tone at that end, and the stop sound when anything else ends the run.
/// On the clock, with the real controller; the beep is looked at every 25 ms as the app does, and it changes no frame and no stop.
/// </summary>
public sealed class EndBeepTests
{
    /// <summary>The cues of a run, each with its time since the run began.</summary>
    private sealed class Listener
    {
        private readonly UniRig _rig;
        private readonly RunEndSignal _signal = new();
        private DateTimeOffset _began;

        public Listener(UniRig rig)
        {
            _rig = rig;
            rig.Safety.RunStarted += (_, _) => _began = rig.Time.GetUtcNow();
            rig.Safety.RunEnded += (_, e) => Add(_signal.Ended(e.Planned));
        }

        public List<(double At, EndCue Cue)> Heard { get; } = [];

        public IEnumerable<EndCue> Cues => Heard.Select(h => h.Cue);

        /// <summary>Hands off the keys for this long; a turn is over two seconds after it began.</summary>
        public void Play(int milliseconds, Func<bool>? until = null, bool reports = true)
        {
            var turning = 0;
            for (var t = 0; t < milliseconds && until?.Invoke() != true; t += 25)
            {
                if (reports)
                {
                    _rig.Safety.ReportInput(DriveIntent.None);
                }

                _rig.Advance(25);
                Add(_signal.Look(_rig.Safety.PlannedEndIn));
                turning = (_rig.OpenFlags & UnicycleFirmware.FlagTurning) != 0 ? turning + 25 : 0;
                if (turning >= 2000)
                {
                    _rig.OpenFlags &= ~UnicycleFirmware.FlagTurning;
                }
            }
        }

        private void Add(EndCue cue)
        {
            if (cue != EndCue.None)
            {
                Heard.Add(((_rig.Time.GetUtcNow() - _began).TotalSeconds, cue));
            }
        }
    }

    private static UniRig Running(int seconds, out Listener listener)
    {
        var rig = new UniRig();
        listener = new Listener(rig);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(seconds)));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (12, -12); // it balances
        Assert.True(rig.Safety.Status.IsRunning);
        return rig;
    }

    private static UniRig Pattern(out Listener listener)
    {
        var rig = new UniRig();
        listener = new Listener(rig);
        rig.Open(203);
        rig.Pages[0] = [720, 900, 600, 100, 10];
        rig.Pages[1] = [620, 560, 200, 250, 300];
        rig.Pages[2] = [60, 20, 10, 90, 25];
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetPattern(TestPattern.BenchDay6).Success);
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (12, -12);
        Assert.True(rig.Safety.Status.IsRunning);
        return rig;
    }

    private static readonly EndCue[] Whole = [EndCue.Five, EndCue.Four, EndCue.Three, EndCue.Two, EndCue.One, EndCue.End];

    [Theory]
    [InlineData(10)]
    [InlineData(30)]
    [InlineData(60)]
    public void A_run_to_its_time_limit_beeps_five_times_and_plays_the_end_tone(int seconds)
    {
        using var rig = Running(seconds, out var heard);
        heard.Play((seconds * 1000) + 2000);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal(Whole, heard.Cues);
        for (var i = 0; i < 5; i++)
        {
            Assert.InRange(heard.Heard[i].At, seconds - 5.0 + i, seconds - 4.95 + i);
        }

        Assert.InRange(heard.Heard[5].At, seconds, seconds + 0.06);

        // And the run ended as it always did: the stop at the limit, by the app.
        var stop = rig.Frames.First(f => f.Name == UniRig.Stop);
        var start = rig.Frames.First(f => f.Name == UniRig.Start);
        Assert.InRange((stop.Time - start.Time).TotalSeconds, seconds - 0.1, seconds + 0.3);
        Assert.Equal(StoppedBy.App, rig.Safety.Status.LastRun!.By);
        rig.AssertGaps();
    }

    [Fact]
    public void A_run_of_three_seconds_does_not_beep_as_it_starts()
    {
        using var rig = Running(3, out var heard);
        heard.Play(5000);
        Assert.Equal([EndCue.Two, EndCue.One, EndCue.End], heard.Cues);
        Assert.InRange(heard.Heard[0].At, 1.0, 1.05);
    }

    /// <summary>Every way a run is stopped early, at 7.4 s of 10: after the beep at 3 and before the one at 2.</summary>
    [Theory]
    [InlineData("Space, Esc or B", 0.06)]
    [InlineData("disarm", 0.06)]
    [InlineData("lean", 0.5)]
    [InlineData("reaction wheel", 0.5)]
    [InlineData("link lost", 0.3)]
    [InlineData("telemetry", 1.3)]
    [InlineData("no input", 0.5)]
    [InlineData("firmware", 0.9)]
    public void A_stop_inside_the_last_seconds_plays_the_stop_sound_and_no_more_countdown(string stop, double within)
    {
        using var rig = Running(10, out var heard);
        heard.Play(7375);
        Assert.Equal([EndCue.Five, EndCue.Four, EndCue.Three], heard.Cues);
        var reports = true;
        switch (stop)
        {
            case "Space, Esc or B":
                rig.Safety.EmergencyStop("Space");
                break;
            case "disarm":
                rig.Safety.Disarm();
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
            case "link lost":
                rig.Link.Drop();
                break;
            case "telemetry":
                rig.Silent = true;
                break;
            case "no input":
                reports = false;
                break;
            case "firmware": // its own stop: the motors are off and it falls
                (rig.WheelA, rig.WheelB) = (0, 0);
                rig.Upright(1.7, -95);
                break;
        }

        heard.Play(6000, reports: reports);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal([EndCue.Five, EndCue.Four, EndCue.Three, EndCue.Stopped], heard.Cues); // no 2, no 1, no end tone: not then and not later
        Assert.InRange(heard.Heard[3].At, 7.4, 7.4 + within); // as soon as the app knows
    }

    [Theory]
    [InlineData("Space, Esc or B")]
    [InlineData("reaction wheel")]
    [InlineData("link lost")]
    public void A_run_stopped_early_plays_no_countdown_at_all(string stop)
    {
        using var rig = Running(30, out var heard);
        heard.Play(5000);
        switch (stop)
        {
            case "Space, Esc or B":
                rig.Safety.EmergencyStop("B");
                break;
            case "reaction wheel":
                rig.WheelA = 101;
                break;
            default:
                rig.Link.Drop();
                break;
        }

        heard.Play(40_000); // past the time the run would have ended
        Assert.Equal([EndCue.Stopped], heard.Cues);
    }

    [Fact]
    public void A_start_that_the_firmware_refuses_plays_the_stop_sound()
    {
        var rig = new UniRig();
        var heard = new Listener(rig);
        rig.Reworked();
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        heard.Play(6000); // no wheel ever turns: it refused
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal([EndCue.Stopped], heard.Cues);
        Assert.Equal(StoppedBy.Refused, rig.Safety.Status.LastRun!.By);
        rig.Dispose();
    }

    [Fact]
    public void The_test_pattern_beeps_before_its_own_end_not_before_the_time_limit()
    {
        using var rig = Pattern(out var heard);
        heard.Play(400_000, () => !rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal(Whole, heard.Cues);
        var end = heard.Heard[5].At;
        Assert.InRange(end, 80, 300); // long before the 420 s of its run limit
        for (var i = 0; i < 5; i++)
        {
            Assert.InRange(end - heard.Heard[i].At, 4.95 - i, 5.1 - i);
        }

        Assert.Equal("The test pattern was played to its end.", rig.Safety.Status.LastRun!.Why);
    }

    [Fact]
    public void A_stop_in_the_patterns_last_seconds_plays_the_stop_sound()
    {
        using var rig = Pattern(out var heard);
        heard.Play(400_000, () => heard.Cues.Contains(EndCue.Two));
        Assert.True(rig.Safety.Status.IsRunning);
        rig.Safety.EmergencyStop("B");
        heard.Play(5000);
        Assert.Equal([EndCue.Five, EndCue.Four, EndCue.Three, EndCue.Two, EndCue.Stopped], heard.Cues);
    }

    [Fact]
    public void A_direction_key_in_the_patterns_last_seconds_takes_over_and_the_countdown_waits_for_the_time_limit()
    {
        using var rig = Pattern(out var heard);
        heard.Play(400_000, () => heard.Cues.Contains(EndCue.Five));
        var at = heard.Heard[0].At;
        rig.Hold(new DriveIntent(1, 0), 300); // you drive now: the pattern is over, the run is not
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.PatternPlaying);
        heard.Play(15_000);
        Assert.Equal([EndCue.Five], heard.Cues); // nothing ends in the next seconds, so nothing counts down
        heard.Play(420_000, () => !rig.Safety.Status.IsRunning);
        Assert.Equal([EndCue.Five, .. Whole], heard.Cues);
        Assert.InRange(heard.Heard[1].At, 415.0, 415.05); // the run limit's own countdown
        Assert.True(heard.Heard[1].At - at > 100);
    }

    /// <summary>
    /// The owner's order, 2026-12-29: before flight 9 a run's end was mostly told by one beep. Its end is known only once the last step runs, and that was a
    /// stand of 1 to 3 s, or a step without a time. Whatever a pattern is written as, it ends with one stand that holds the whole countdown.
    /// </summary>
    [Fact]
    public void Every_pattern_ends_with_a_stand_that_holds_the_countdown()
    {
        Assert.True(TestPattern.Flight.Count > 40);
        foreach (var p in TestPattern.Flight.Concat(TestPattern.Shows).Append(TestPattern.BenchDay6).Append(TestPattern.DataDay))
        {
            Assert.Equal(PatternAction.Stand, p.Steps[^1].Action);
            Assert.True(p.Approval == TestPattern.FlightApproval ? p.Steps[^1].For == S(6) : p.Steps[^1].For >= S(6), $"{p.Name}: {p.Steps[^1].Text}");
            Assert.False(p.Steps[^2].Action == PatternAction.Stand, p.Name); // one step, not two: only the last one is counted
        }

        static PatternStep Stand(double seconds) => new(PatternAction.Stand, S(seconds));
        static IEnumerable<double> Of(params PatternStep[] steps) => new TestPattern("t", S(60), 1, steps).Steps.Select(s => s.For.TotalSeconds);
        var turn = new PatternStep(PatternAction.Turn, Amount: 900);
        Assert.Equal([4, 0, 6], Of(Stand(4), turn, Stand(2), Stand(1)));
        Assert.Equal([0, 6], Of(turn));
        Assert.Equal([0, 9], Of(turn, Stand(4), Stand(5)));
    }

    // ---- the signal by itself ----

    private static TimeSpan S(double seconds) => TimeSpan.FromSeconds(seconds);

    [Fact]
    public void Each_second_is_beeped_once()
    {
        var signal = new RunEndSignal();
        var cues = new List<EndCue>();
        for (var left = 7.0; left >= 0; left -= 0.025)
        {
            cues.Add(signal.Look(S(left)));
        }

        Assert.Equal(Whole.SkipLast(1), cues.Where(c => c != EndCue.None));
        Assert.Equal(EndCue.End, signal.Ended(planned: true));
        Assert.Equal(EndCue.None, signal.Look(null));
    }

    [Fact]
    public void A_beep_that_would_come_half_a_second_late_is_left_out()
    {
        var signal = new RunEndSignal();
        Assert.Equal(EndCue.None, signal.Look(S(3.8)));
        Assert.Equal(EndCue.None, signal.Look(S(2.4))); // the PC hung past the 3: no beep now, it would count wrongly
        Assert.Equal(EndCue.Two, signal.Look(S(1.99)));
        Assert.Equal(EndCue.None, signal.Look(S(0.2))); // and past the 1
        Assert.Equal(EndCue.None, signal.Look(S(0.1)));
    }

    [Fact]
    public void A_planned_end_that_appears_close_by_counts_only_what_is_still_to_come()
    {
        var signal = new RunEndSignal();
        Assert.Equal(EndCue.None, signal.Look(S(300)));
        Assert.Equal(EndCue.None, signal.Look(S(2.5))); // the pattern's last step began, and it is short
        Assert.Equal(EndCue.Two, signal.Look(S(2.0)));
        Assert.Equal(EndCue.One, signal.Look(S(1.0)));
    }

    [Fact]
    public void An_early_end_is_the_stop_sound_whatever_was_counted()
    {
        var signal = new RunEndSignal();
        signal.Look(S(3.5));
        Assert.Equal(EndCue.Three, signal.Look(S(3)));
        Assert.Equal(EndCue.Stopped, signal.Ended(planned: false));
        Assert.Equal(EndCue.None, signal.Look(null));

        // The next run counts from the top again.
        Assert.Equal(EndCue.None, signal.Look(S(10)));
        Assert.Equal(EndCue.Three, signal.Look(S(3)));
    }
}
