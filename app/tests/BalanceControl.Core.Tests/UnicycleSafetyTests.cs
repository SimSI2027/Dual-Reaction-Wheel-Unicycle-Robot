using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>The supervised path of the safety controller (docs/devices/unicycle/safety.md).</summary>
public sealed class UnicycleSafetyTests
{
    private static readonly DriveIntent Ahead = new(1, 0);

    // ---- the gate -----------------------------------------------------------------------------

    [Fact]
    public void Nothing_is_sent_by_connecting_watching_or_disconnecting()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Advance(5000);
        rig.Safety.ReportInput(Ahead);
        rig.Safety.RequestStart("test");
        rig.Advance(500);
        Assert.True(rig.Disconnect());
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void Arming_needs_supervised_verification_confirmed_in_this_session()
    {
        using var rig = new UniRig();
        Assert.False(rig.Safety.SetSupervised(true, confirmed: true).Success); // not connected
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.Equal("Supervised verification", rig.Safety.CheckReadiness(DriveMode.Supervised).FirstFailure!.Title);
        Assert.False(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        Assert.False(rig.Safety.SetSupervised(true).Success);
        Assert.False(rig.Safety.Status.SupervisedOn);
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.False(rig.Safety.Arm(DriveMode.Supervised, confirmed: false).Success);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, confirmed: true).Success);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(2000);
        Assert.Empty(rig.Frames); // armed and silent
    }

    [Fact]
    public void Supervision_ends_with_the_link()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Link.Drop();
        Assert.False(rig.Safety.Status.SupervisedOn);
        rig.Advance(3000);
        Assert.True(rig.Connection.IsConnected);
        Assert.False(rig.Safety.Status.SupervisedOn);
        Assert.False(rig.Safety.IsArmed);
    }

    [Fact]
    public void Switching_supervision_off_stops_a_run()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Safety.SetSupervised(false);
        rig.Advance(600);
        Assert.Equal([UniRig.Start, UniRig.Stop, UniRig.Neutral], rig.Names);
        Assert.False(rig.Safety.IsArmed);
    }

    [Fact]
    public void The_bike_has_no_supervised_mode()
    {
        using var rig = new Rig();
        rig.Connect();
        Assert.False(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.False(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
    }

    [Theory]
    [InlineData("battery")]
    [InlineData("balance point")]
    [InlineData("wheels")]
    [InlineData("telemetry")]
    public void Arming_checks(string what)
    {
        using var rig = new UniRig();
        rig.Connect();
        if (what != "balance point")
        {
            rig.MeasureBalancePoint();
        }

        rig.Safety.SetSupervised(true, confirmed: true);
        rig.Volts = what == "battery" ? 23.4 : 24.5; // the start limit is 23.5 V
        rig.WheelB = what == "wheels" ? 9 : 0;
        rig.Silent = what == "telemetry";
        rig.Advance(1000);
        Assert.False(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Advance(500);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void A_balance_point_too_far_off_blocks_the_start()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.MeasureBalancePoint(roll: 5.4);
        Assert.Equal(BalancePointVerdict.NoStart, rig.Point.Evaluate().Verdict);
        rig.Safety.SetSupervised(true, confirmed: true);
        Assert.Equal("Balance point measured", rig.Safety.CheckReadiness(DriveMode.Supervised).FirstFailure!.Title);
    }

    // ---- start --------------------------------------------------------------------------------

    [Fact]
    public void Start_is_refused_with_a_reason_and_never_sent_later()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Upright(roll: 4.3);
        rig.Idle(400);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        Assert.Contains("within 1°", rig.Safety.Status.PauseNote, StringComparison.Ordinal);
        rig.Upright();
        rig.Idle(3000);
        Assert.Empty(rig.Frames);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        Assert.Equal([UniRig.Start], rig.Names);
    }

    [Fact]
    public void Start_lying_down_with_a_key_held_or_before_a_second_at_the_zeros_is_refused()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Roll = 1.7;
        rig.Pitch = -95;
        rig.Idle(400);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        rig.Upright();
        rig.Idle(400);
        rig.Safety.RequestStart("too early");
        rig.Idle(1500);
        rig.Safety.ReportInput(Ahead);
        rig.Safety.RequestStart("key held");
        rig.Idle(25);
        Assert.Empty(rig.Frames);
    }

    // ---- start by itself ------------------------------------------------------------------------

    /// <summary>Armed lying down with the start by itself on, as in a real run.</summary>
    private static UniRig AutoArmed()
    {
        var rig = new UniRig();
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.False(rig.Safety.SetAutoStart(true)); // not without supervised verification
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetAutoStart(true));
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(500);
        return rig;
    }

    [Fact]
    public void It_starts_by_itself_after_one_second_held_still_within_two_degrees()
    {
        using var rig = AutoArmed();
        rig.Idle(5000);
        Assert.Empty(rig.Frames); // lying: nothing
        rig.Upright(roll: 4.8, pitch: -0.8);
        rig.Idle(900);
        Assert.Empty(rig.Frames);
        rig.Idle(500);
        Assert.Equal(UniRig.Start, rig.Names.First());
        Assert.Equal(1, rig.Names.Count(n => n == UniRig.Start));
        Assert.True(rig.Safety.Status.IsRunning);
        rig.Idle(4000); // the 3 s limit ends it; it must not start again
        rig.Idle(4000);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(1, rig.Names.Count(n => n == UniRig.Start));
    }

    [Fact]
    public void It_does_not_start_by_itself_outside_two_degrees_or_while_it_tips()
    {
        using var rig = AutoArmed();
        rig.Upright(roll: 5.2);
        rig.Idle(5000);
        Assert.Empty(rig.Frames);
        for (var i = 0; i < 25; i++) // always within 2 degrees, but 1.4 degrees from line to line
        {
            rig.Upright(pitch: i % 2 == 0 ? 0.3 : 1.7);
            rig.Idle(200);
        }

        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void The_start_by_key_keeps_the_narrow_gate()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Upright(roll: 4.8);
        rig.Idle(3000);
        rig.Safety.RequestStart("test");
        rig.Idle(300);
        Assert.Empty(rig.Frames);
        Assert.Contains("within 1°", rig.Safety.Status.StartGate, StringComparison.Ordinal);
    }

    [Fact]
    public void It_does_not_start_by_itself_when_armed_upright_or_too_long_ago()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.MeasureBalancePoint();
        rig.Safety.SetSupervised(true, confirmed: true);
        rig.Safety.SetAutoStart(true);
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(4000);
        Assert.Empty(rig.Frames);
        Assert.Contains("Lay it down first", rig.Safety.Status.StartGate, StringComparison.Ordinal);
        rig.Pitch = -95;
        rig.Idle(125000);
        rig.Upright();
        rig.Idle(4000);
        Assert.Empty(rig.Frames);
        Assert.Contains("expired", rig.Safety.Status.StartGate, StringComparison.Ordinal);
    }

    [Fact]
    public void Start_by_itself_needs_the_page_and_goes_off_with_the_link_and_with_supervision()
    {
        using var rig = AutoArmed();
        rig.Upright();
        rig.Advance(4000); // nobody on the Drive page: no input arrives
        Assert.Empty(rig.Frames);
        rig.Link.Drop();
        rig.Advance(3000);
        Assert.False(rig.Safety.Status.AutoStart);
        rig.Hook();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.False(rig.Safety.Status.AutoStart);
        Assert.True(rig.Safety.SetAutoStart(true));
        rig.Safety.SetSupervised(false);
        Assert.False(rig.Safety.Status.AutoStart);
        Assert.DoesNotContain(UniRig.Start, rig.Names);
    }

    [Fact]
    public void A_start_that_falls_is_stopped_at_the_fall_angle()
    {
        using var rig = AutoArmed();
        rig.Upright();
        rig.Idle(1900);
        Assert.True(rig.Safety.Status.IsRunning);
        rig.Upright(pitch: 9.4); // 8.4 degrees from the zero
        rig.Idle(650);
        Assert.False(rig.Safety.IsArmed);
        Assert.Contains(UniRig.Stop, rig.Names);
        Assert.Equal("Leaning too far", rig.Safety.Status.Alert!.Title);
    }

    [Fact]
    public void Released_follows_the_start_at_once_and_is_repeated_every_200_ms()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
        rig.Safety.RequestStart("test");
        rig.Idle(20000);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Equal(UniRig.Start, rig.Names.First());
        Assert.All(rig.Names.Skip(1), n => Assert.Equal(UniRig.Neutral, n));
        Assert.All(rig.Frames.Zip(rig.Frames.Skip(1)), p => Assert.InRange((p.Second.Time - p.First.Time).TotalMilliseconds, 200, 230));
        rig.AssertGaps();
    }

    [Fact]
    public void After_a_direction_released_is_repeated_every_200_ms_again()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Safety.RequestStart("test");
        rig.Idle(2000);
        rig.Hold(Ahead, 3000);
        Assert.InRange(rig.Names.Count(n => n == "forward"), 4, 6); // three quick ones, then one a second
        var count = rig.Frames.Count;
        rig.Idle(2000);
        Assert.All(rig.Names.Skip(count), n => Assert.Equal(UniRig.Neutral, n));
        Assert.InRange(rig.Frames.Count - count, 9, 11);
        rig.AssertGaps();
    }

    [Fact]
    public void A_press_waits_at_most_200_ms_and_a_release_goes_out_at_once()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Safety.RequestStart("test");
        rig.Idle(2000);
        var delays = new List<double>();
        foreach (var (intent, name) in new[] { (Ahead, "forward"), (DriveIntent.None, UniRig.Neutral), (Ahead, "forward"), (DriveIntent.None, UniRig.Neutral) })
        {
            var (from, count) = (rig.Time.GetUtcNow(), rig.Frames.Count);
            rig.Hold(intent, 900);
            var first = rig.Frames.Skip(count).First(f => f.Name == name);
            delays.Add((first.Time - from).TotalMilliseconds);
        }

        Assert.All(delays, d => Assert.InRange(d, 0, 200));
        Assert.All(delays.Where((_, i) => i % 2 == 1), d => Assert.InRange(d, 0, 60)); // the releases
        rig.AssertGaps();
    }

    [Fact]
    public void A_run_ends_at_its_limit_with_stop_then_released_then_disarmed()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Idle(3600);
        Assert.False(rig.Safety.IsArmed);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));
        Assert.InRange((rig.Frames[^2].Time - rig.Frames[0].Time).TotalSeconds, 2.9, 3.3);
        var count = rig.Frames.Count;
        rig.Idle(3000);
        Assert.Equal(count, rig.Frames.Count); // a stop is sent once, not repeated
        rig.AssertGaps();
    }

    [Fact]
    public void Only_the_listed_run_limits_are_accepted_and_not_during_a_run()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.False(rig.Safety.SetRunLimit(TimeSpan.FromMinutes(5)));
        Assert.False(rig.Safety.SetRunLimit(TimeSpan.FromMinutes(10)));
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromMinutes(7))); // bench day 6's one test pattern
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        Assert.False(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
        rig.Idle(9500);
        Assert.True(rig.Safety.Status.IsRunning);
        rig.Idle(1000);
        Assert.False(rig.Safety.Status.IsRunning);
    }

    // ---- started with the robot's own button ------------------------------------------------------

    [Fact]
    public void The_robots_own_button_starts_a_run_with_the_same_limits()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Upright(roll: 4.5);
        rig.WheelB = 15;
        rig.Idle(1700);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.DoesNotContain(UniRig.Start, rig.Names);
        rig.Hold(Ahead, 400);
        Assert.Equal("forward", rig.Names.Last());
        rig.Idle(1800);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2)); // the 3 s limit
        Assert.False(rig.Safety.IsArmed);
        rig.AssertGaps();
    }

    [Fact]
    public void A_run_started_with_the_button_ends_at_the_limit_or_when_a_flywheel_gets_fast()
    {
        foreach (var wheel in new[] { 15, 101 })
        {
            using var rig = new UniRig();
            rig.ReadyToStart();
            rig.WheelA = 15;
            rig.Idle(800);
            Assert.True(rig.Safety.Status.IsRunning);
            rig.WheelA = wheel;
            rig.Idle(wheel > 100 ? 800 : 3000);
            Assert.False(rig.Safety.IsArmed);
            Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));
        }
    }

    [Theory]
    [InlineData(3.0, 1.0, 5)] // nudged by hand
    [InlineData(1.7, -95.0, 20)] // turned while it lies down
    public void A_flywheel_turned_by_hand_is_no_run(double roll, double pitch, int wheel)
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Upright(roll, pitch);
        rig.WheelA = wheel;
        rig.Idle(1500);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void The_button_without_the_window_in_front_is_stopped_at_once()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Safety.OnFocusLost();
        rig.WheelA = 15;
        rig.Advance(900);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names);
    }

    [Fact]
    public void The_button_while_disarmed_sends_nothing()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Upright();
        rig.WheelA = 15;
        rig.Idle(3000);
        Assert.Empty(rig.Frames);
    }

    // ---- moving -------------------------------------------------------------------------------

    [Fact]
    public void Letting_go_of_a_direction_keeps_it_balancing_so_several_moves_fit_in_one_run()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Safety.RequestStart("test");
        rig.Idle(1700);
        rig.Hold(Ahead, 400);
        Assert.Equal("forward", rig.Names.Last());
        rig.Idle(250);
        Assert.Equal(UniRig.Neutral, rig.Names.Last());
        rig.Idle(1500);
        rig.Hold(new DriveIntent(-1, 0), 400);
        Assert.Equal("back", rig.Names.Last());
        rig.Idle(1000);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.DoesNotContain(UniRig.Stop, rig.Names);
        rig.Safety.EmergencyStop("test");
        rig.Idle(600);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));
        rig.AssertGaps();
    }

    [Fact]
    public void Directions_wait_until_it_has_settled()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Hold(Ahead, 1200);
        Assert.DoesNotContain("forward", rig.Names);
        rig.Hold(Ahead, 700);
        Assert.Contains("forward", rig.Names);
    }

    // ---- every way a run must end ---------------------------------------------------------------

    [Theory]
    [InlineData("space")]
    [InlineData("disarm")]
    [InlineData("focus")]
    [InlineData("page")]
    [InlineData("dead-man")]
    [InlineData("silence")]
    [InlineData("battery")]
    [InlineData("runaway")]
    [InlineData("lean")]
    [InlineData("gains")]
    [InlineData("garbled")]
    [InlineData("close")]
    public async Task Each_of_these_stops_and_disarms(string cause)
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Idle(1700);
        var moving = cause is "dead-man";
        if (moving)
        {
            rig.Hold(Ahead, 300);
        }

        var from = rig.Time.GetUtcNow();
        Task<bool>? closing = null;
        switch (cause)
        {
            case "space": rig.Safety.EmergencyStop("test"); break;
            case "disarm": rig.Safety.Disarm(); break;
            case "focus": rig.Safety.OnFocusLost(); break;
            case "page": rig.Safety.ReleaseInput("left the page"); break;
            case "silence": rig.Silent = true; break;
            case "battery": rig.Volts = 22.95; break;
            case "runaway": rig.WheelA = 101; rig.WheelB = -101; break;
            case "lean": rig.Pitch = 9.5; break;
            case "gains": rig.Gains = [700, 3, 33, 5, 26]; break;
            case "garbled":
                for (var i = 0; i < 3; i++)
                {
                    rig.Link.Feed("  A:1.7B:-C:24.60;"u8.ToArray());
                }

                break;
            case "close": closing = rig.Safety.StopAndDisarmAsync("app closing", TimeSpan.FromSeconds(1)); break;
        }

        if (closing is not null)
        {
            // The answer arrives on another thread. Wait for it in real time before the fake clock passes
            // the one-second limit; the stop itself must be confirmed well within that second.
            rig.Idle(500);
            Assert.True(await closing.WaitAsync(TimeSpan.FromSeconds(10), TestContext.Current.CancellationToken));
        }

        if (moving)
        {
            rig.Advance(1000);
        }
        else
        {
            rig.Idle(1300);
        }

        Assert.False(rig.Safety.IsArmed);
        Assert.False(rig.Safety.Status.IsRunning);
        var stop = rig.Frames.Last(f => f.Name == UniRig.Stop);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));

        // Telemetry arrives every 200 ms and frames stay 200 ms apart; silence takes 600 ms to notice.
        Assert.InRange((stop.Time - from).TotalMilliseconds, 0, cause == "silence" ? 1000 : moving ? 550 : 450);
        Assert.True(rig.Safety.Status.StopConfirmed);
        rig.AssertGaps();
    }

    [Theory]
    [InlineData(0, 1, 0, 0, -12, -31, true)] // left drives both negative
    [InlineData(0, 1, 0, 0, 35, 45, false)]
    [InlineData(0, -1, 0, 0, 31, 12, true)] // right drives both positive
    [InlineData(0, -1, 0, 0, -35, -45, false)]
    [InlineData(-1, 1, 0, 0, 31, 12, true)] // towards the back left it turns right
    [InlineData(1, 0, 0, 0, -35, 35, false)] // no turn
    [InlineData(0, 1, -30, 30, -45, 30, false)] // stood at 30 against each other (stage 4): 15 gained is no release
    [InlineData(0, 1, -25, 25, -56, 25, true)] // 31 gained (below the standing limit of 60 once released)
    [InlineData(0, -1, -30, 30, -10, 45, false)] // 20 and 15 gained
    [InlineData(0, -1, 25, -25, 56, -20, true)] // already at 25 in the turn's direction: released only at 31 more
    public void A_turn_is_released_once_a_flywheel_has_gained_enough_since_it_began(int ahead, int left, int a0, int b0, int a, int b, bool released)
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Safety.RequestStart("test");
        rig.Idle(1700);
        var intent = new DriveIntent(ahead, left);
        (rig.WheelA, rig.WheelB) = (a0, b0);
        rig.Idle(300);
        rig.Hold(intent, 100); // it begins with whatever the reaction wheels read
        (rig.WheelA, rig.WheelB) = (a, b);
        rig.Hold(intent, 300);
        Assert.Equal(released, rig.Names.Last() == UniRig.Neutral);
        rig.WheelA = 4;
        rig.WheelB = -4;
        rig.Hold(intent, 1200);
        Assert.Equal(released || left != 0, rig.Names.Last() == UniRig.Neutral); // still down: no second go, and no turn is longer than 0.6 s
        Assert.True(rig.Safety.Status.IsRunning);
        rig.Idle(400);
        rig.Hold(intent, 300);
        Assert.NotEqual(UniRig.Neutral, rig.Names.Last()); // let go and pressed again
    }

    [Fact]
    public void A_turn_that_changes_direction_is_measured_afresh()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Safety.RequestStart("test");
        rig.Idle(1700);
        rig.Hold(new DriveIntent(0, 1), 50); // left from 0 and 0
        (rig.WheelA, rig.WheelB) = (-25, -20);
        rig.Hold(new DriveIntent(0, 1), 200);
        Assert.NotEqual(UniRig.Neutral, rig.Names.Last());
        rig.Hold(new DriveIntent(0, -1), 50); // right, from -25 and -20: 31 more is needed, not 56
        Assert.NotEqual(UniRig.Neutral, rig.Names.Last());
        (rig.WheelA, rig.WheelB) = (6, -18);
        rig.Hold(new DriveIntent(0, -1), 250); // 550 ms of turning in all: before the 0.6 s rule
        Assert.Equal(UniRig.Neutral, rig.Names.Last());
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Turn released by the app" && e.Detail!.Contains("31 gained", StringComparison.Ordinal));
    }

    [Fact]
    public void Turning_may_use_more_flywheel_speed_than_standing()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Idle(1600);
        rig.Hold(new DriveIntent(0, 1), 50);
        rig.WheelA = rig.WheelB = 85;
        rig.Hold(new DriveIntent(0, 1), 250);
        Assert.True(rig.Safety.Status.IsRunning);
        rig.WheelA = rig.WheelB = 101;
        rig.Hold(new DriveIntent(0, 1), 250);
        Assert.False(rig.Safety.Status.IsRunning);
    }

    [Fact]
    public void Emergency_stop_works_disarmed_and_unsupervised()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Safety.EmergencyStop("Space");
        rig.Advance(500);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names);
    }

    // ---- failed writes and lost links -----------------------------------------------------------

    [Fact]
    public void The_stop_counts_only_when_both_frames_were_acknowledged()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Idle(500);
        rig.OnWrite = f => f.Command.IsNeutral ? Task.FromException(new LinkException("no")) : Task.CompletedTask;
        rig.Safety.EmergencyStop("test");
        rig.Advance(500);
        Assert.Contains(UniRig.Stop, rig.Names);
        Assert.False(rig.Safety.Status.StopConfirmed);
        rig.OnWrite = null;
        rig.Advance(1500);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Equal(UniRig.Neutral, rig.Names.Last());
    }

    [Fact]
    public void A_stop_that_fails_is_retried_and_the_owner_is_told()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.OnWrite = _ => Task.FromException(new LinkException("no"));
        rig.Idle(2500);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal("Stop not confirmed", rig.Safety.Status.Alert!.Title);
        Assert.Contains("Switch the unicycle off", rig.Safety.Status.Alert.Message, StringComparison.Ordinal);
        var tries = rig.Names.Count(n => n == UniRig.Stop);
        rig.Advance(3000);
        Assert.InRange(rig.Names.Count(n => n == UniRig.Stop) - tries, 2, 4);
    }

    [Fact]
    public void After_a_drop_during_a_run_the_reconnect_sends_stop_and_stays_disarmed()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Idle(600);
        var before = rig.Frames.Count;
        rig.Link.Drop();
        Assert.Contains("Switch it off now", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
        for (var i = 0; i < 1000 && !rig.Connection.IsConnected; i++)
        {
            rig.Advance(5);
        }

        // The stop may go out inside the reconnect, before the test can listen: read the link itself.
        rig.Hook();
        rig.Advance(1500);
        var sent = rig.Link.Written;
        Assert.Equal(2, sent.Count);
        Assert.StartsWith("stop", sent[0], StringComparison.Ordinal);
        Assert.StartsWith("neutral", sent[1], StringComparison.Ordinal);
        Assert.False(rig.Safety.IsArmed);
        Assert.False(rig.Safety.Status.SupervisedOn);
        Assert.True(rig.Frames.Count >= before);
        rig.Idle(2000);
        Assert.Equal(2, sent.Count);
    }

    // ---- after the stop ---------------------------------------------------------------------------

    [Fact]
    public void An_acknowledged_stop_that_did_not_stop_it_raises_the_alarm()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.WheelA = 20;
        rig.WheelB = -20;
        rig.Idle(500);
        rig.Safety.EmergencyStop("test");
        rig.Advance(4500);
        Assert.Equal("It may still be running", rig.Safety.Status.Alert!.Title);
    }

    [Fact]
    public void A_stop_that_worked_is_noted_without_an_alarm()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.WheelA = 20;
        rig.Idle(500);
        rig.Safety.EmergencyStop("test");
        rig.Pitch = 40;
        rig.Advance(4500);
        Assert.NotEqual(AlertLevel.Critical, rig.Safety.Status.Alert?.Level);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.StartsWith("Telemetry after the stop", StringComparison.Ordinal));
    }

    [Fact]
    public void After_a_fast_run_it_must_be_switched_off_first()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.WheelA = 130;
        rig.WheelB = -130;
        rig.Idle(800);
        rig.WheelA = rig.WheelB = 0;
        rig.Advance(1000);
        Assert.Equal("No fast run before", rig.Safety.CheckReadiness(DriveMode.Supervised).FirstFailure!.Title);

        // A short radio gap does not count as switched off.
        rig.Link.Drop();
        rig.Advance(3000);
        rig.Hook();
        rig.Safety.SetSupervised(true, confirmed: true);
        rig.Advance(500);
        Assert.Contains(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks, c => c.Title == "No fast run before" && !c.Passed);

        rig.PowerCycle();
        Assert.Contains(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks, c => c.Title == "No fast run before" && c.Passed);
    }

    [Fact]
    public void A_quick_switch_off_and_on_is_recognised_by_the_first_battery_reading()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.WheelA = 130;
        rig.Advance(400);
        rig.WheelA = 0;
        rig.Advance(400);

        // Back within 5 s of the drop Windows reported. A module that only lost the radio link still knows its battery.
        foreach (var (volts, passed) in new[] { (24.9, false), (0.0, true) })
        {
            rig.Volts = volts;
            rig.Link.Drop();
            for (var i = 0; i < 900 && !rig.Connection.IsConnected; i++)
            {
                rig.Advance(5);
            }

            rig.Hook();
            rig.Advance(500);
            Assert.True(rig.Connection.IsConnected);
            Assert.Equal(passed, rig.Safety.CheckReadiness(DriveMode.Supervised).Checks.Single(c => c.Title == "No fast run before").Passed);
            Assert.Equal(passed, !rig.Health.Evaluate().Findings.Any(f => f.Issue == HealthIssue.WoundUp));
        }

        // 0.00 V later on, in a link that already had a reading, proves nothing.
        rig.Volts = 24.9;
        rig.Advance(400);
        rig.WheelA = 130;
        rig.Advance(400);
        rig.WheelA = 0;
        rig.Volts = 0;
        rig.Advance(400);
        Assert.False(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks.Single(c => c.Title == "No fast run before").Passed);
    }

    [Fact]
    public void Turning_the_gain_page_is_no_alarm_but_a_changed_gain_is()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Page = 1;
        rig.Advance(1000);
        Assert.Null(rig.Safety.Status.Lockout);
        rig.Gains = [32, 9, 3, 1560, 3];
        rig.Advance(1000);
        Assert.NotNull(rig.Safety.Status.Lockout);
        Assert.Contains("unicycle", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
    }
}
