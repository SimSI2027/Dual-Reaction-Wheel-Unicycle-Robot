using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>Every safety rule of the controller, against the simulated bike on a fake clock.</summary>
public sealed class SafetyControllerTests
{
    // ---- receive-only until armed ------------------------------------------------------------

    [Fact]
    public void Connecting_sends_nothing()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Advance(2000);
        Assert.Empty(rig.Frames);
        Assert.True(rig.Telemetry.Snapshot().IsLive);
    }

    [Fact]
    public void Input_while_disarmed_never_moves()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Hold(Rig.Ahead, 1000);
        Assert.Empty(rig.Frames);
        Assert.False(rig.Safety.IsArmed);
    }

    // ---- arming -------------------------------------------------------------------------------

    [Fact]
    public void Arming_needs_the_confirmation()
    {
        using var rig = new Rig();
        rig.Connect();
        var result = rig.Safety.Arm(DriveMode.Bench, confirmed: false);
        Assert.False(result.Success);
        Assert.False(rig.Safety.IsArmed);
    }

    [Fact]
    public void Arming_is_refused_when_not_connected()
    {
        using var rig = new Rig();
        var result = rig.Safety.Arm(DriveMode.Bench, confirmed: true);
        Assert.False(result.Success);
        Assert.Contains("Connect", result.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task Arming_waits_for_the_PID_baseline_and_battery()
    {
        using var rig = new Rig();
        var found = await rig.Connection.ScanAsync(TestContext.Current.CancellationToken);
        await rig.Connection.ConnectAsync(found[0], TestContext.Current.CancellationToken);
        rig.Advance(100); // fast packets only so far
        var readiness = rig.Safety.CheckReadiness(DriveMode.Bench);
        Assert.False(readiness.CanArm);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, true).Success);
        rig.Advance(1000);
        Assert.True(rig.Safety.CheckReadiness(DriveMode.Bench).CanArm);
    }

    [Theory]
    [InlineData(SimulatedPosture.Balancing, DriveMode.Bench)]
    [InlineData(SimulatedPosture.OnSide, DriveMode.Floor)]
    public void Arming_is_refused_in_the_wrong_posture(SimulatedPosture posture, DriveMode mode)
    {
        using var rig = new Rig(posture);
        rig.Connect();
        var result = rig.Safety.Arm(mode, true);
        Assert.False(result.Success);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void Arming_is_refused_below_the_battery_minimum()
    {
        using var rig = new Rig(battery: 3.65);
        rig.Connect();
        var result = rig.Safety.Arm(DriveMode.Bench, true);
        Assert.False(result.Success);
        Assert.Contains("Charge", result.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void Arming_is_refused_while_telemetry_is_stale()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Bike.PauseTelemetry(TimeSpan.FromSeconds(5));
        rig.Advance(400);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, true).Success);
    }

    [Fact]
    public void Arming_sends_a_stop_first_and_keeps_the_PC_awake()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        Assert.Equal(Rig.Stop, rig.Frames[0].Text);
        Assert.True(rig.KeepAwake.Current);
        rig.Safety.Disarm();
        rig.Advance(100);
        Assert.False(rig.KeepAwake.Current);
    }

    [Fact]
    public void A_key_held_while_arming_does_not_move_until_released()
    {
        using var rig = new Rig();
        rig.Connect();
        Assert.True(rig.Safety.Arm(DriveMode.Bench, true).Success);
        rig.Hold(Rig.Ahead, 600);
        Assert.DoesNotContain(Rig.Forward, rig.Texts);
        rig.Release();
        rig.Hold(Rig.Ahead, 100);
        Assert.Contains(Rig.Forward, rig.Texts);
    }

    // ---- driving and the dead-man --------------------------------------------------------------

    [Fact]
    public void Held_input_is_resent_every_200_ms_and_release_stops()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        var start = rig.Mark();
        rig.Hold(Rig.Ahead, 1000);
        var moves = rig.Since(start).Where(f => f.Text == Rig.Forward).ToList();
        Assert.InRange(moves.Count, 5, 6); // at once, then every 200 ms
        var released = rig.Now;
        var mark = rig.Mark();
        rig.Release(300);
        var after = rig.TextsSince(mark).ToList();
        Assert.NotEmpty(after);
        Assert.All(after, t => Assert.Equal(Rig.Stop, t));
        Assert.True(rig.Since(mark)[0].Time - released <= TimeSpan.FromMilliseconds(60));
        rig.AssertFramesWellFormed();
    }

    [Fact]
    public void Each_key_combination_sends_its_verified_frame()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        var cases = new (DriveIntent Intent, string Frame)[]
        {
            (new(1, 0), "f:6.00s:0.00"), (new(-1, 0), "f:-6.00s:0.00"),
            (new(0, 1), "f:0.00s:3.00"), (new(0, -1), "f:0.00s:-3.00"),
            (new(1, 1), "f:6.00s:3.00"), (new(1, -1), "f:6.00s:-3.00"),
            (new(-1, 1), "f:-6.00s:3.00"), (new(-1, -1), "f:-6.00s:-3.00"),
        };
        foreach (var (intent, frame) in cases)
        {
            var t = rig.Mark();
            rig.Hold(intent, 150);
            Assert.Contains(frame, rig.TextsSince(t));
            rig.Release();
        }

        rig.AssertFramesWellFormed();
    }

    [Fact]
    public void No_input_for_300_ms_stops_and_needs_a_release()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        var silent = rig.Now;
        var mark = rig.Mark();
        rig.Advance(500); // the input poller stops reporting (UI frozen)
        var stop = rig.Since(mark).First(f => f.Text == Rig.Stop);
        Assert.InRange((stop.Time - silent).TotalMilliseconds, 250, 400);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.Contains("dead-man", StringComparison.Ordinal));
        var resumed = rig.Mark();
        rig.Hold(Rig.Ahead, 400); // reports come back with the key still held
        Assert.DoesNotContain(Rig.Forward, rig.TextsSince(resumed));
        Assert.True(rig.Safety.IsArmed);
    }

    [Fact]
    public void Focus_loss_stops_and_needs_a_release()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        var lost = rig.Mark();
        rig.Safety.OnFocusLost();
        rig.Advance(60);
        Assert.Equal(Rig.Stop, rig.TextsSince(lost).First());
        rig.Hold(Rig.Ahead, 400);
        Assert.DoesNotContain(Rig.Forward, rig.TextsSince(lost));
        rig.Release();
        var again = rig.Mark();
        rig.Hold(Rig.Ahead, 100);
        Assert.Contains(Rig.Forward, rig.TextsSince(again));
    }

    [Fact]
    public void Emergency_stop_sends_stop_at_once_and_disarms()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        var pressed = rig.Mark();
        rig.Safety.EmergencyStop("Space");
        rig.Advance(60);
        Assert.Equal(Rig.Stop, rig.TextsSince(pressed).First());
        Assert.False(rig.Safety.IsArmed);
        rig.Hold(Rig.Ahead, 500);
        Assert.All(rig.TextsSince(pressed), t => Assert.Equal(Rig.Stop, t));
        Assert.True(rig.Safety.Status.StopConfirmed);
    }

    [Fact]
    public void Emergency_stop_while_disarmed_still_sends_stop()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Safety.EmergencyStop("button");
        rig.Advance(60);
        Assert.Equal([Rig.Stop], rig.Texts);
    }

    [Fact]
    public void Frames_are_never_closer_than_50_ms()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        for (var i = 0; i < 20; i++)
        {
            rig.Safety.ReportInput(new DriveIntent(i % 2, 0));
            rig.Advance(5);
            rig.Safety.ReportInput(DriveIntent.None);
            rig.Advance(10);
        }

        rig.Safety.EmergencyStop("test");
        rig.Advance(200);
        rig.AssertFramesWellFormed();
    }

    // ---- stop first, then disarm -------------------------------------------------------------

    [Fact]
    public void Stale_telemetry_stops_and_disarms()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Bike.PauseTelemetry(TimeSpan.FromSeconds(3));
        var paused = rig.Now;
        var mark = rig.Mark();
        rig.Hold(Rig.Ahead, 600);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
        var stop = rig.Since(mark).First(f => f.Text == Rig.Stop);
        Assert.InRange((stop.Time - paused).TotalMilliseconds, 280, 420);
        Assert.Equal("Telemetry stopped", rig.Safety.Status.Alert?.Title);
    }

    [Fact]
    public void Low_battery_while_driving_stops_and_disarms()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Bike.SetBattery(3.62);
        rig.Hold(Rig.Ahead, 1000);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
        Assert.Equal("Battery low", rig.Safety.Status.Alert?.Title);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, true).Success);
    }

    [Fact]
    public void Bluetooth_error_stops_and_disarms()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Transport.FailNextWrites = 1;
        rig.Hold(Rig.Ahead, 400);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.StartsWith("TX failed", StringComparison.Ordinal));
    }

    [Fact]
    public void A_dead_link_tries_the_stop_three_times_then_says_switch_off()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Transport.FailNextWrites = 100;
        rig.Hold(Rig.Ahead, 1000);
        Assert.False(rig.Safety.IsArmed);
        var failures = rig.Journal.Snapshot().Count(e => e.Message == $"TX failed: {Rig.Stop}");
        Assert.Equal(SafetyLimits.StopTries, failures);
        Assert.False(rig.Safety.Status.StopConfirmed);
        Assert.Equal(AlertLevel.Critical, rig.Safety.Status.Alert?.Level);
        Assert.Contains("Switch the bike off", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void PID_change_stops_disarms_and_blocks_arming_until_reconnect()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Bike.ChangePid("bpx", 380.0);
        rig.Hold(Rig.Ahead, 1000);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
        Assert.NotNull(rig.Safety.Status.Lockout);
        Assert.Contains("bpx 375.0 → 380.0", rig.Safety.Status.Lockout, StringComparison.Ordinal);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, true).Success);
    }

    [Fact]
    public void Garbled_telemetry_while_armed_stops_and_disarms()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Bike.GarbleTelemetry(TimeSpan.FromSeconds(2));
        rig.Hold(Rig.Ahead, 1500);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
        Assert.True(rig.Telemetry.Snapshot().MalformedCount > 0);
    }

    [Fact]
    public void Garbled_telemetry_while_disarmed_transmits_nothing()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Bike.GarbleTelemetry(TimeSpan.FromSeconds(2));
        rig.Advance(2500);
        Assert.Empty(rig.Frames);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Garbled telemetry packet");
    }

    // ---- posture -------------------------------------------------------------------------------

    [Fact]
    public void Bench_mode_trips_when_the_bike_is_stood_up()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Bike.SetPosture(SimulatedPosture.Balancing);
        rig.Hold(Rig.Ahead, 300);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
    }

    [Fact]
    public void Bench_mode_trips_when_the_roll_drifts_more_than_20_degrees()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Bike.SetPosture(SimulatedPosture.OnSide, roll: 5.0); // still "side", but 22.8° from the reference
        rig.Hold(Rig.Ahead, 300);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal("Bike moved", rig.Safety.Status.Alert?.Title);
    }

    [Fact]
    public void Floor_mode_stops_and_disarms_when_the_bike_tips_over()
    {
        using var rig = new Rig(SimulatedPosture.Balancing);
        rig.ConnectAndArm(DriveMode.Floor);
        rig.Hold(Rig.Ahead, 300);
        Assert.Contains(Rig.Forward, rig.Texts);
        rig.Bike.TipOver();
        rig.Hold(Rig.Ahead, 1200);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
        Assert.Equal(0, rig.Bike.State.SpeedHundredths);
    }

    [Fact]
    public void Floor_mode_pauses_while_leaning_and_stays_armed()
    {
        using var rig = new Rig(SimulatedPosture.Balancing);
        rig.ConnectAndArm(DriveMode.Floor);
        rig.Hold(Rig.Ahead, 200);
        rig.Bike.SetPosture(SimulatedPosture.Balancing, roll: 103.0); // leaning, not fallen
        var leaned = rig.Mark();
        rig.Hold(Rig.Ahead, 100);
        Assert.True(rig.Safety.IsArmed);
        Assert.NotNull(rig.Safety.Status.PauseNote);
        Assert.Equal(Rig.Stop, rig.TextsSince(leaned).Last());
    }

    // ---- connection loss and reconnect ----------------------------------------------------------

    [Fact]
    public void Link_drop_while_moving_lands_disarmed_and_reconnect_sends_only_a_stop()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        rig.Bike.DropConnection(TimeSpan.FromSeconds(1));
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(AlertLevel.Critical, rig.Safety.Status.Alert?.Level);
        Assert.Equal(600, rig.Bike.State.SpeedHundredths); // no firmware timeout: it keeps driving
        Assert.Equal(ConnectionPhase.Reconnecting, rig.Connection.Phase);
        var dropped = rig.Mark();
        rig.Hold(Rig.Ahead, 3000); // keys still held throughout
        Assert.Equal(ConnectionPhase.Connected, rig.Connection.Phase);
        Assert.Equal([Rig.Stop], rig.TextsSince(dropped));
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(0, rig.Bike.State.SpeedHundredths);
        Assert.True(rig.Safety.Status.StopConfirmed);
    }

    [Fact]
    public void Link_drop_while_stopped_reconnects_without_transmitting()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Release(300);
        var before = rig.Mark();
        rig.Bike.DropConnection(TimeSpan.FromSeconds(1));
        rig.Advance(3000);
        Assert.Equal(ConnectionPhase.Connected, rig.Connection.Phase);
        Assert.Empty(rig.TextsSince(before));
        Assert.False(rig.Safety.IsArmed);
    }

    [Fact]
    public void A_bike_that_never_returns_ends_in_lost()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Bike.DropConnection(TimeSpan.FromMinutes(5));
        rig.Advance((int)ConnectionManager.ReconnectWindow.TotalMilliseconds + 3000);
        Assert.Equal(ConnectionPhase.Lost, rig.Connection.Phase);
    }

    // ---- closing ----------------------------------------------------------------------------------

    [Fact]
    public async Task Stop_and_disarm_for_app_close_confirms_the_stop()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        var closing = rig.Safety.StopAndDisarmAsync("app closing", TimeSpan.FromSeconds(2));
        rig.Advance(100);
        Assert.True(await closing);
        Assert.Equal(Rig.Stop, rig.Frames[^1].Text);
        Assert.False(rig.Safety.IsArmed);
    }

    [Fact]
    public async Task Stop_and_disarm_reports_an_unconfirmed_stop()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        rig.Transport.FailNextWrites = 100;
        var closing = rig.Safety.StopAndDisarmAsync("system suspend", TimeSpan.FromSeconds(2));
        rig.Advance(2100);
        Assert.False(await closing);
    }

    [Fact]
    public async Task Disconnect_sends_stop_before_closing_the_link()
    {
        using var rig = new Rig();
        rig.Connect();
        var link = rig.Transport.Link!;
        var disconnect = rig.Safety.DisconnectAsync();
        rig.Advance(100);
        Assert.True(await disconnect);
        Assert.Equal([Rig.Stop], rig.Texts);
        Assert.False(link.IsConnected);
        Assert.Equal(ConnectionPhase.Idle, rig.Connection.Phase);
    }

    // ---- policy and journal ------------------------------------------------------------------------

    [Fact]
    public void Only_the_verified_speed_is_sent_by_default()
    {
        using var rig = new Rig();
        rig.Safety.Policy = new DrivePolicy { Speed = 700, SpeedLimit = 700 };
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        Assert.Contains(Rig.Forward, rig.Texts);
        Assert.DoesNotContain("f:7.00s:0.00", rig.Texts);
    }

    [Fact]
    public void Unverified_speeds_stay_within_the_limit_and_the_cap()
    {
        using var rig = new Rig();
        rig.Safety.Policy = new DrivePolicy { AllowUnverifiedSpeeds = true, Speed = 700, SpeedLimit = 650 };
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        Assert.Contains("f:6.50s:0.00", rig.Texts);
        rig.Release();
        rig.Safety.Policy = new DrivePolicy { AllowUnverifiedSpeeds = true, Speed = 999, SpeedLimit = 999 };
        rig.Hold(Rig.Ahead, 200);
        Assert.Contains("f:7.00s:0.00", rig.Texts);
        rig.AssertFramesWellFormed();
    }

    [Fact]
    public void Every_transmitted_frame_is_journaled_with_telemetry()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 500);
        rig.Release();
        var tx = rig.Journal.Snapshot().Where(e => e.Category == EventCategory.Transmit && e.Severity == EventSeverity.Info).ToList();
        Assert.Equal(rig.Frames.Count, tx.Count);
        Assert.All(tx, e => Assert.Contains("RX roll", e.Detail, StringComparison.Ordinal));
        Assert.Equal(rig.Texts, tx.Select(e => e.Message["TX ".Length..]));
    }

    [Fact]
    public void Changed_is_raised_on_arm_and_disarm()
    {
        using var rig = new Rig();
        rig.Connect();
        var count = 0;
        rig.Safety.Changed += (_, _) => count++;
        rig.Safety.Arm(DriveMode.Bench, true);
        Assert.True(count >= 1);
        var before = count;
        rig.Safety.Disarm();
        Assert.True(count > before);
    }
}
