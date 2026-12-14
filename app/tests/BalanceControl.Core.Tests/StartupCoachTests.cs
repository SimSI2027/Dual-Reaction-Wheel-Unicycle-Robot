using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The guided start and its "release now" cue, against the simulated bike's power-on behaviour:
/// Bluetooth after 1 s, first telemetry after 3.5 s with roll 88.0 and wheel 0, and a wheel that
/// runs away within about a second when the bike is still held.
/// </summary>
public sealed class StartupCoachTests
{
    private static int Cues(Rig rig, Action run)
    {
        var cues = 0;
        void OnCue(object? sender, EventArgs e) => cues++;
        rig.Coach.ReleaseCue += OnCue;
        try
        {
            run();
        }
        finally
        {
            rig.Coach.ReleaseCue -= OnCue;
        }

        return cues;
    }

    /// <summary>Advances time while polling the coach, as the UI does at 20 Hz.</summary>
    private static StartupStatus Run(Rig rig, int milliseconds)
    {
        var status = rig.Coach.Evaluate();
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 50)
        {
            rig.Advance(50);
            status = rig.Coach.Evaluate();
        }

        return status;
    }

    /// <summary>Runs until the coach reaches <paramref name="step"/> (or the time is up).</summary>
    private static StartupStatus RunUntil(Rig rig, StartupStep step, int limit = 20_000)
    {
        var status = rig.Coach.Evaluate();
        for (var elapsed = 0; elapsed < limit && status.Step != step; elapsed += 20)
        {
            rig.Advance(20);
            status = rig.Coach.Evaluate();
        }

        return status;
    }

    private static void GuideToSwitchOn(Rig rig, double holdAt = 88.3)
    {
        rig.Connect();
        Assert.True(rig.Coach.Begin(out var refusal), refusal);
        Assert.Equal(StartupStep.SwitchOff, rig.Coach.Evaluate().Step);
        rig.Bike.PowerOff();
        Assert.Equal(StartupStep.HoldAndSwitchOn, Run(rig, 300).Step);
        rig.Bike.HoldUpright(holdAt);
        rig.Bike.PowerOn();
    }

    [Fact]
    public void The_guide_needs_a_connection()
    {
        using var rig = new Rig();
        Assert.False(rig.Coach.Begin(out var refusal));
        Assert.Contains("Connect", refusal, StringComparison.Ordinal);
        Assert.False(rig.Coach.Evaluate().IsActive);
    }

    [Fact]
    public void The_cue_comes_within_a_tenth_of_a_second_of_the_start_and_a_prompt_release_balances()
    {
        using var rig = new Rig();
        GuideToSwitchOn(rig);
        var powerOn = rig.Now;

        StartupStatus status = StartupStatus.Idle;
        var cues = Cues(rig, () => status = RunUntil(rig, StartupStep.Release));

        Assert.Equal(1, cues);
        Assert.True(status.IsCue);
        Assert.Equal("Release now", status.Title);
        Assert.Equal(4, status.Number);
        var delay = rig.Now - powerOn;
        Assert.InRange(delay, SimulatedBike.BootTime, SimulatedBike.BootTime + TimeSpan.FromMilliseconds(100));
        Assert.InRange(rig.Telemetry.Snapshot().Wheel ?? 99, -20, 20); // still calm
        Assert.Empty(rig.Frames); // the guide is receive only

        rig.Advance(200); // the owner's reaction time
        rig.Bike.Release();
        status = Run(rig, 3500);

        Assert.Equal(StartupStep.Balancing, status.Step);
        Assert.True(status.Succeeded);
        Assert.Empty(rig.Health.Evaluate().Findings);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.StartsWith("Start guide: release cue", StringComparison.Ordinal));
        Assert.Equal(StartupStep.Idle, Run(rig, 9000).Step); // a good result closes by itself
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void The_link_is_back_before_the_loop_starts_because_reconnecting_is_fast_during_the_guide()
    {
        using var rig = new Rig();
        GuideToSwitchOn(rig);
        Assert.Equal(StartupCoach.FastRetry, rig.Connection.RetryInterval);
        var status = RunUntil(rig, StartupStep.Starting);
        Assert.Equal(StartupStep.Starting, status.Step);
        Assert.Equal(3, status.Number);
        Assert.True(rig.Connection.IsConnected);
        Assert.False(rig.Telemetry.Snapshot().IsLive); // connected, but the board is still starting
        RunUntil(rig, StartupStep.Release);
        rig.Bike.Release();
        Run(rig, 4000);
        Assert.Equal(ConnectionManager.ReconnectInterval, rig.Connection.RetryInterval);
    }

    [Fact]
    public void Holding_on_after_the_cue_ends_in_a_runaway_with_the_health_fix()
    {
        using var rig = new Rig();
        GuideToSwitchOn(rig);
        RunUntil(rig, StartupStep.Release);

        var status = Run(rig, 3000); // never let go

        Assert.Equal(StartupStep.Runaway, status.Step);
        Assert.False(status.Succeeded);
        var top = rig.Health.Evaluate().Top;
        Assert.Equal(HealthIssue.WheelRunaway, top?.Issue);
        Assert.True(top!.OffersStartGuide);
        Assert.False(top.CanAcknowledge);
        Assert.Equal(3, top.Steps.Count);
    }

    [Fact]
    public void A_late_release_runs_away_falls_and_leaves_the_controller_wound_up()
    {
        using var rig = new Rig();
        GuideToSwitchOn(rig);
        RunUntil(rig, StartupStep.Release);
        rig.Advance(1200); // far too late
        rig.Bike.Release();
        var status = Run(rig, 5000);
        Assert.Equal(StartupStep.Runaway, status.Step);
        Assert.Equal(SimulatedPosture.OnSide, rig.Bike.State.Posture); // it fell
        Assert.Equal(HealthIssue.WoundUp, rig.Health.Evaluate().Top?.Issue);

        // Standing it up again without a restart runs away at once (the firmware's integral).
        rig.Bike.StandUp();
        Run(rig, 2500);
        Assert.Equal(HealthIssue.WheelRunaway, rig.Health.Evaluate().Top?.Issue);

        // A restart through the guide clears it.
        rig.Bike.LayOnSide();
        Run(rig, 1500);
        Assert.True(rig.Coach.Begin(out _));
        rig.Bike.PowerOff();
        Run(rig, 300);
        rig.Bike.HoldUpright();
        rig.Bike.PowerOn();
        RunUntil(rig, StartupStep.Release);
        rig.Advance(150);
        rig.Bike.Release();
        Assert.Equal(StartupStep.Balancing, Run(rig, 3500).Step);
        Assert.Empty(rig.Health.Evaluate().Open);
    }

    [Fact]
    public void Connecting_after_the_loop_started_gives_no_cue()
    {
        using var rig = new Rig();
        rig.Connect();
        Assert.True(rig.Coach.Begin(out _));
        rig.Bike.PowerOff();
        Run(rig, 300);
        rig.Bike.HoldUpright();
        rig.Bike.PowerOn();
        rig.Bike.DropConnection(TimeSpan.FromSeconds(4.4)); // the link comes back 0.9 s after the loop started

        StartupStatus status = StartupStatus.Idle;
        var cues = Cues(rig, () => status = Run(rig, 7000));

        Assert.Equal(0, cues);
        Assert.Equal(StartupStep.Missed, status.Step);
        Assert.Contains("already started", status.Instruction, StringComparison.Ordinal);
    }

    [Fact]
    public void A_bike_held_far_from_upright_is_called_out_right_after_the_start()
    {
        using var rig = new Rig();
        GuideToSwitchOn(rig, holdAt: 74.0);

        // The first packet always shows 88.0 (the firmware's filter starts there); the next ones show
        // the real angle, so there is no cue and the guide says why.
        StartupStatus status = StartupStatus.Idle;
        var cues = Cues(rig, () => status = RunUntil(rig, StartupStep.NotUpright));

        Assert.Equal(0, cues);
        Assert.Equal(StartupStep.NotUpright, status.Step);
        Assert.Contains("not upright", status.Instruction, StringComparison.Ordinal);
    }

    /// <summary>The first packets of real starts on the bike, 2026-12-12: milliseconds, roll, wheel.</summary>
    [Theory]
    [InlineData(true, "0 88.0 0, 1 88.0 0, 16 87.9 0, 60 87.8 -1")]
    [InlineData(true, "0 88.5 0, 1 89.3 3, 16 89.7 5, 50 90.0 9")]
    [InlineData(true, "0 88.3 0, 1 88.9 1, 27 89.2 2, 60 89.4 4")]
    [InlineData(false, "0 89.4 0, 1 92.1 7, 16 93.3 19, 49 95.3 37, 94 95.7 56, 128 95.6 75")]
    [InlineData(false, "0 90.5 0, 1 94.9 12, 15 98.2 32, 49 100.3 60, 94 101.1 91")]
    [InlineData(false, "0 87.1 0, 1 85.5 -4, 16 84.9 -9, 61 84.4 -19, 95 83.4 -33, 140 83.0 -51")]
    [InlineData(false, "0 96.3 2, 1 109.3 36, 16 118.5 77, 50 123.7 90")]
    [InlineData(false, "0 76.7 2, 1 66.4 -8, 16 29.6 -28, 61 58.0 -19, 95 62.2 -32, 253 72.3 -46")]
    public void Recorded_starts_give_the_cue_only_when_the_bike_was_upright(bool upright, string packets)
    {
        using var rig = new Rig();
        rig.Connect();
        Assert.True(rig.Coach.Begin(out _));
        rig.Bike.PowerOff();
        Assert.Equal(StartupStep.HoldAndSwitchOn, Run(rig, 4000).Step);

        var at = 0;
        var cues = Cues(rig, () =>
        {
            foreach (var packet in packets.Split(", "))
            {
                var p = packet.Split(' ').Select(v => double.Parse(v, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
                rig.Advance((int)p[0] - at);
                at = (int)p[0];
                var text = string.Create(System.Globalization.CultureInfo.InvariantCulture, $"dx\0{(int)Math.Round(p[1] * 100):00000}00000{(int)p[2]:0000;-000}");
                rig.Telemetry.Feed(System.Text.Encoding.ASCII.GetBytes(text));
            }
        });

        Assert.Equal(upright ? 1 : 0, cues);
        Assert.Equal(upright ? StartupStep.Release : StartupStep.NotUpright, rig.Coach.Evaluate().Step);
    }

    [Fact]
    public void A_lean_just_after_the_cue_is_not_called_a_failed_start()
    {
        // 2026-12-12, on the bike: 87.3, 86.8, 86.2, then 85.0 for a moment, then 17 s of balancing.
        // The guide called it "not upright".
        using var rig = new Rig();
        rig.Connect();
        Assert.True(rig.Coach.Begin(out _));
        rig.Bike.PowerOff();
        Run(rig, 4000);
        foreach (var roll in new[] { 8730, 8680, 8620, 8500, 8490 }.Concat(Enumerable.Repeat(8800, 80)))
        {
            rig.Telemetry.Feed(System.Text.Encoding.ASCII.GetBytes($"dx\0{roll:00000}000000000"));
            rig.Advance(40);
        }

        Assert.Equal(StartupStep.Balancing, rig.Coach.Evaluate().Step);
    }

    [Fact]
    public void The_guide_waits_as_long_as_the_bike_stays_off()
    {
        // 2026-12-12, on the bike: the app gave up 40 s after the switch-off, so the guide could
        // not see the start that followed.
        using var rig = new Rig();
        rig.Connect();
        Assert.True(rig.Coach.Begin(out _));
        rig.Bike.PowerOff();
        var status = Run(rig, (4 * (int)ConnectionManager.ReconnectWindow.TotalMilliseconds) + 3000);
        Assert.Equal(StartupStep.HoldAndSwitchOn, status.Step);
        Assert.Equal(ConnectionPhase.Reconnecting, rig.Connection.Phase);

        rig.Bike.HoldUpright(88.3);
        rig.Bike.PowerOn();
        var cues = Cues(rig, () => status = RunUntil(rig, StartupStep.Release));
        Assert.Equal(1, cues);
        Assert.Equal(StartupStep.Release, status.Step);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void Closing_the_guide_lets_reconnecting_give_up_again()
    {
        using var rig = new Rig();
        rig.Connect();
        Assert.True(rig.Coach.Begin(out _));
        rig.Bike.PowerOff();
        Run(rig, (int)ConnectionManager.ReconnectWindow.TotalMilliseconds + 3000);
        rig.Coach.Cancel();
        Assert.Equal(ConnectionManager.ReconnectInterval, rig.Connection.RetryInterval);
        Run(rig, 20_000);
        Assert.Equal(ConnectionPhase.Lost, rig.Connection.Phase);
    }

    [Fact]
    public void The_guide_can_begin_with_the_bike_already_switched_off()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Bike.PowerOff();
        Run(rig, 5000);
        Assert.Equal(ConnectionPhase.Reconnecting, rig.Connection.Phase);
        Assert.True(rig.Coach.Begin(out var refusal), refusal);
        Assert.Equal(StartupStep.HoldAndSwitchOn, rig.Coach.Evaluate().Step);
        rig.Bike.HoldUpright(88.3);
        rig.Bike.PowerOn();
        Assert.Equal(StartupStep.Release, RunUntil(rig, StartupStep.Release).Step);
    }

    [Fact]
    public void A_battery_dip_from_before_the_restart_is_not_shown_after_a_good_start()
    {
        // 2026-12-12, on the bike: "Battery dips 0.61 V" stayed up over a clean, balancing start.
        using var rig = new Rig(SimulatedPosture.Balancing);
        rig.Connect();
        rig.Bike.SetBatterySag(0.12);
        Run(rig, 3000);
        rig.Bike.StartWheelRunaway();
        Run(rig, 2000);
        Assert.Contains(rig.Health.Evaluate().Findings, f => f.Issue == HealthIssue.BatterySag);

        Assert.True(rig.Coach.Begin(out _));
        rig.Bike.PowerOff();
        Run(rig, 1000);
        rig.Bike.HoldUpright(88.3);
        rig.Bike.PowerOn();
        Assert.Equal(StartupStep.Release, RunUntil(rig, StartupStep.Release).Step);
        Assert.DoesNotContain(rig.Health.Evaluate().Findings, f => f.Issue == HealthIssue.BatterySag);
    }

    [Fact]
    public void Cancel_closes_the_guide_and_no_cue_follows()
    {
        using var rig = new Rig();
        GuideToSwitchOn(rig);
        rig.Coach.Cancel();
        StartupStatus status = StartupStatus.Idle;
        var cues = Cues(rig, () => status = Run(rig, 6000));
        Assert.Equal(0, cues);
        Assert.False(status.IsActive);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Start guide: cancelled");
    }

    [Fact]
    public void Without_the_guide_a_power_cycle_gives_no_cue()
    {
        using var rig = new Rig();
        rig.Connect();
        var cues = Cues(rig, () =>
        {
            rig.Bike.PowerOff();
            Run(rig, 500);
            rig.Bike.PowerOn();
            Run(rig, 6000);
        });
        Assert.Equal(0, cues);
    }

    [Fact]
    public async Task A_monitor_only_robot_has_no_start_guide()
    {
        using var rig = new Rig(secondRobot: true);
        var robot = (await rig.Connection.ScanAsync(TestContext.Current.CancellationToken)).Single(d => d.Profile.Startup is null);
        Assert.True(await rig.Connection.ConnectAsync(robot, TestContext.Current.CancellationToken));
        rig.Advance(500);
        Assert.False(rig.Coach.IsAvailable);
        Assert.False(rig.Coach.Begin(out var refusal));
        Assert.Contains("no start guide", refusal, StringComparison.Ordinal);
        Assert.Equal(HealthLevel.Unknown, rig.Health.Evaluate().Level);
        Assert.Equal("No health checks for this robot", rig.Health.Evaluate().Headline);
    }
}
