using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>One test per finding of docs/development/history/audit-2026-12.md that was fixed in the safety core.</summary>
public sealed class AuditRegressionTests
{
    // ---- H1: an exception inside the safety check must stop, not leave the last command standing ----

    [Fact]
    public void H1_a_throwing_journal_listener_does_not_disable_the_dead_man()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        Assert.Equal(600, rig.Bike.State.SpeedHundredths);

        rig.Journal.EntryAdded += (_, _) => throw new InvalidOperationException("listener bug");
        rig.Advance(600); // no input reports at all: the dead-man must fire, even though its log line throws

        Assert.Equal(0, rig.Bike.State.SpeedHundredths);
        Assert.Equal(Rig.Stop, rig.Texts.Last());
        Assert.True(rig.Journal.SubscriberFailures > 0);
    }

    [Fact]
    public void H1_an_exception_in_the_safety_check_stops_and_disarms()
    {
        var profile = new FaultyProfile();
        using var rig = new FakeRig(profile);
        rig.ConnectAndArm();
        rig.Hold(new DriveIntent(1, 0), 300);
        Assert.Equal("f:6.00s:0.00", rig.Link.Written[^1]);

        profile.ThrowOnMovement = true; // from now on the evaluation throws while a direction is held
        var before = rig.Link.Written.Count;
        rig.Hold(new DriveIntent(1, 0), 600);

        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(AlertLevel.Critical, rig.Safety.Status.Alert?.Level);
        Assert.Equal("Internal error", rig.Safety.Status.Alert?.Title);
        var after = rig.Link.Written.Skip(before).ToList();
        Assert.NotEmpty(after);
        Assert.All(after, frame => Assert.Equal(Rig.Stop, frame));
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Safety check failed: stop and disarm");
    }

    // ---- H2: a stop that failed three times is still owed ----------------------------------------

    [Fact]
    public void H2_the_stop_is_retried_every_second_until_the_bike_acknowledges_it()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Transport.FailNextWrites = 6; // the movement resend, three stops, then two slow retries
        rig.Hold(Rig.Ahead, 1000);
        Assert.False(rig.Safety.Status.StopConfirmed);
        Assert.Equal("Stop not confirmed", rig.Safety.Status.Alert?.Title);
        Assert.Equal(600, rig.Bike.State.SpeedHundredths); // still driving: the firmware has no timeout

        rig.Advance(4000);

        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Equal(0, rig.Bike.State.SpeedHundredths);
        Assert.Equal("Stop confirmed", rig.Safety.Status.Alert?.Title);
        var failures = rig.Journal.Snapshot().Count(e => e.Message == $"TX failed: {Rig.Stop}");
        Assert.Equal(5, failures);
        rig.AssertFramesWellFormed();
    }

    [Fact]
    public void H2_slow_retries_are_one_second_apart_not_every_tick()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 200);
        rig.Transport.FailNextWrites = 1000;
        rig.Advance(5300);
        var failures = rig.Journal.Snapshot().Where(e => e.Message == $"TX failed: {Rig.Stop}").ToList();
        Assert.InRange(failures.Count, SafetyLimits.StopTries + 3, SafetyLimits.StopTries + 6);
        for (var i = SafetyLimits.StopTries + 1; i < failures.Count; i++)
        {
            Assert.True(failures[i].Time - failures[i - 1].Time >= SafetyLimits.StopRetryInterval);
        }
    }

    // ---- M1: a stop owed to one device is not "confirmed" by another ------------------------------

    [Fact]
    public void M1_a_stop_owed_to_one_device_is_never_sent_to_or_confirmed_by_another()
    {
        using var rig = new FakeRig(devices: 2);
        rig.Connection.AutoReconnect = false;
        rig.ConnectAndArm();
        rig.Hold(new DriveIntent(1, 0), 300);
        var first = rig.Link;
        first.Drop(); // device 0 keeps driving
        Assert.False(rig.Safety.Status.StopConfirmed);

        rig.Connect(device: 1);

        Assert.Empty(rig.Link.Written); // nothing was sent to the other device
        Assert.Equal("@TEST0", rig.Safety.Status.Stranded);
        Assert.Equal(AlertLevel.Critical, rig.Safety.Status.Alert?.Level);
        Assert.Contains("@TEST0", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
        var readiness = rig.Safety.CheckReadiness(DriveMode.Bench);
        Assert.False(readiness.CanArm);
        Assert.Equal("Earlier robot stopped", readiness.FirstFailure!.Title);

        rig.Safety.DismissAlert(); // the operator confirms it is switched off
        Assert.Null(rig.Safety.Status.Stranded);
        Assert.True(rig.Safety.CheckReadiness(DriveMode.Bench).CanArm);
        Assert.Empty(rig.Link.Written);
    }

    // ---- M2: reconnecting does not give up while a stop is owed -----------------------------------

    [Fact]
    public void M2_reconnecting_continues_past_the_window_while_a_stop_is_owed()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        rig.Bike.SetInRange(false); // drops the link; the bike keeps driving out of range
        rig.Advance((int)ConnectionManager.ReconnectWindow.TotalMilliseconds + 20_000);
        Assert.Equal(ConnectionPhase.Reconnecting, rig.Connection.Phase);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Still reconnecting: a stop is owed");

        var mark = rig.Mark();
        rig.Bike.SetInRange(true);
        rig.Advance(5000);

        Assert.Equal(ConnectionPhase.Connected, rig.Connection.Phase);
        Assert.Equal([Rig.Stop], rig.TextsSince(mark));
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Equal(0, rig.Bike.State.SpeedHundredths);
    }

    // ---- M3: the result of a write belongs to its link --------------------------------------------

    [Fact]
    public void M3_a_late_result_from_a_dropped_link_does_not_touch_the_new_one()
    {
        using var rig = new FakeRig();
        rig.Connect();
        var oldLink = rig.Link;
        var oldWrite = new TaskCompletionSource();
        oldLink.OnWrite = _ => oldWrite.Task;
        rig.Safety.EmergencyStop("test"); // a stop is now in flight on the old link
        rig.Advance(50);
        Assert.Single(oldLink.Written);

        oldLink.Drop();
        rig.Advance(100); // the reconnect loop opens a new link
        var newLink = rig.Link;
        Assert.NotSame(oldLink, newLink);
        var newWrite = new TaskCompletionSource();
        newLink.OnWrite = _ => newWrite.Task;
        rig.Advance(1000);
        rig.Safety.EmergencyStop("test");
        rig.Advance(50);
        Assert.Single(newLink.Written); // in flight on the new link

        oldWrite.SetException(new LinkException("the old link is gone"));
        rig.Advance(200); // less than the time a write is waited for

        Assert.Single(newLink.Written); // no second write was started while the first is still in flight
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.StartsWith("Late result ignored", StringComparison.Ordinal));
        newWrite.SetResult();
        rig.Advance(100);
        Assert.True(rig.Safety.Status.StopConfirmed);
    }

    // ---- M4: only one link is ever attached -------------------------------------------------------

    [Fact]
    public async Task M4_a_second_link_for_the_same_session_is_closed_not_attached()
    {
        using var rig = new FakeRig();
        rig.Connect();
        var first = rig.Link;
        var second = new FakeLink(rig.Devices[0]);

        var attached = await rig.Connection.AttachAsync(second);

        Assert.True(attached);
        Assert.True(second.Disposed);
        Assert.False(first.Disposed);
        Assert.True(rig.Connection.IsConnected);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Second connection closed");
    }

    // ---- M5: a telemetry listener that throws stays on its side of the fence ----------------------

    [Fact]
    public void M5_a_throwing_telemetry_listener_does_not_stop_telemetry()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Telemetry.PacketDecoded += (_, _) => throw new InvalidOperationException("listener bug");
        rig.Advance(1000); // must not throw out of the simulated radio thread
        Assert.True(rig.Telemetry.Snapshot().IsLive);
        Assert.Single(rig.Journal.Snapshot(), e => e.Message == "A telemetry listener failed");
    }

    // ---- M7: what was confirmed for one link session does not carry over ---------------------------

    [Fact]
    public void M7_the_link_session_changes_on_every_drop_and_reconnect()
    {
        using var rig = new Rig();
        var start = rig.Safety.LinkSession;
        rig.Connect();
        var connected = rig.Safety.LinkSession;
        Assert.NotEqual(start, connected);
        rig.Advance(500);
        Assert.Equal(connected, rig.Safety.LinkSession); // stable while the link is up

        rig.Bike.DropConnection(TimeSpan.FromSeconds(1));
        var dropped = rig.Safety.LinkSession;
        Assert.NotEqual(connected, dropped);
        rig.Advance(3000);
        Assert.True(rig.Connection.IsConnected);
        Assert.NotEqual(dropped, rig.Safety.LinkSession);
    }

    // ---- M8: never stay armed on a link that says it is down --------------------------------------

    [Fact]
    public void M8_a_link_that_goes_down_without_its_event_disarms()
    {
        using var rig = new FakeRig();
        rig.ConnectAndArm();
        Assert.True(rig.Safety.IsArmed);
        rig.Link.Connected = false; // no ConnectionLost event
        rig.Advance(100);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal(AlertLevel.Critical, rig.Safety.Status.Alert?.Level);
    }

    // ---- wording and state the UI relies on -------------------------------------------------------

    [Fact]
    public void Readiness_says_nothing_sent_yet_before_the_first_frame()
    {
        using var rig = new Rig();
        rig.Connect();
        var check = rig.Safety.CheckReadiness(DriveMode.Bench).Checks.Single(c => c.Title == "Last stop confirmed");
        Assert.True(check.Passed);
        Assert.Equal("Nothing sent yet.", check.Detail);

        Assert.True(rig.Safety.Arm(DriveMode.Bench, true).Success);
        rig.Release(300);
        rig.Safety.Disarm();
        rig.Advance(200);
        check = rig.Safety.CheckReadiness(DriveMode.Bench).Checks.Single(c => c.Title == "Last stop confirmed");
        Assert.Contains("acknowledged the last stop", check.Detail, StringComparison.Ordinal);
    }

    [Fact]
    public void Focus_loss_is_reported_and_logged_even_when_already_stopped()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Release(200);
        Assert.False(rig.Safety.Status.FocusLost);

        rig.Safety.OnFocusLost();

        Assert.True(rig.Safety.Status.FocusLost);
        Assert.True(rig.Safety.Status.InputLocked);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Window lost focus: input locked");
        rig.Release(100); // back in the window, all keys released
        Assert.False(rig.Safety.Status.FocusLost);
        Assert.False(rig.Safety.Status.InputLocked);
    }

    [Fact]
    public void Disarm_is_logged_as_stop_and_disarm_and_the_stop_follows()
    {
        using var rig = new Rig();
        rig.ConnectAndArm();
        rig.Hold(Rig.Ahead, 300);
        rig.Safety.Disarm("left the Drive page");
        rig.Advance(200);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Stop and disarm (left the Drive page)");
        Assert.Equal(Rig.Stop, rig.Texts.Last());
    }

    // ---- a second device type: monitor only, no transmit path -------------------------------------

    [Fact]
    public async Task A_monitor_only_device_is_never_written_to()
    {
        using var rig = new Rig(secondRobot: true);
        var found = await rig.Connection.ScanAsync(TestContext.Current.CancellationToken);
        Assert.Equal(2, found.Count);
        var robot = found.Single(d => d.Profile.Commands == CommandSupport.MonitorOnly);
        Assert.True(await rig.Connection.ConnectAsync(robot, TestContext.Current.CancellationToken));
        rig.Advance(1500);
        Assert.True(rig.Telemetry.Snapshot().IsLive);
        Assert.Equal("Pitch", rig.Telemetry.Snapshot().Profile.Labels.Attitude);

        var readiness = rig.Safety.CheckReadiness(DriveMode.Bench);
        Assert.False(readiness.CanArm);
        Assert.Equal("Commands verified", readiness.FirstFailure!.Title);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, confirmed: true).Success);

        rig.Safety.EmergencyStop("STOP button");
        rig.Hold(Rig.Ahead, 500);
        Assert.Equal("Nothing was sent", rig.Safety.Status.Alert?.Title);
        Assert.True(await rig.Safety.DisconnectAsync());

        Assert.Empty(rig.Transport.SecondRobot!.ReceivedFrames);
        Assert.Empty(rig.Frames);
        Assert.DoesNotContain(rig.Journal.Snapshot(), e => e.Category == EventCategory.Transmit);
    }

    [Fact]
    public void The_frame_encoder_refuses_a_monitor_only_profile()
    {
        var error = Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(SimulatedMonitorProfile.Instance, DriveCommand.Stop));
        Assert.Contains("monitor only", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void The_registry_of_real_devices_does_not_contain_the_demo_robot()
    {
        Assert.Equal(["flywheel-unicycle", "stm32-balance-bike"], DeviceProfiles.All.Select(p => p.Id).Order());
        Assert.DoesNotContain(DeviceProfiles.All, p => p.Commands == CommandSupport.MonitorOnly);
        Assert.Null(DeviceProfiles.Find(SimulatedMonitorProfile.Instance.Id));
    }
}
