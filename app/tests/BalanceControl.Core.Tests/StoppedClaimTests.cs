using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The app may say "stopped" only with evidence. After a lost link it sends a stop first if one is owed, or if the
/// robot looks active: the unicycle has a start button of its own, which the app cannot see being pressed.
/// </summary>
public sealed class StoppedClaimTests
{
    /// <summary>Out of range, so that the message can be read before the app is back.</summary>
    private static void Drop(UniRig rig)
    {
        rig.Transport.Reachable = false;
        rig.Link.Drop();
    }

    private static void Reconnect(UniRig rig)
    {
        rig.Transport.Reachable = true;
        for (var i = 0; i < 1000 && !rig.Connection.IsConnected; i++)
        {
            rig.Advance(5);
        }

        Assert.True(rig.Connection.IsConnected);
        rig.Hook();
    }

    private static void AssertStopOnly(UniRig rig)
    {
        Assert.Equal(2, rig.Link.Written.Count);
        Assert.StartsWith("stop", rig.Link.Written[0], StringComparison.Ordinal);
        Assert.StartsWith("neutral", rig.Link.Written[1], StringComparison.Ordinal);
    }

    private static void AssertSwitchOff(UniRig rig)
    {
        var alert = rig.Safety.Status.Alert!;
        Assert.Equal(AlertLevel.Critical, alert.Level);
        Assert.DoesNotContain("was stopped", alert.Message, StringComparison.Ordinal);
        Assert.Contains("Switch it off now", alert.Message, StringComparison.Ordinal);
        Assert.False(rig.Safety.Status.StopConfirmed);
    }

    /// <summary>The reported case: armed, its own button, no direction pressed, then the link drops.</summary>
    [Fact]
    public void A_run_from_its_own_button_owes_a_stop_when_the_link_drops()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.WheelA = 15;
        rig.Idle(800);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.StopConfirmed);

        Drop(rig);
        AssertSwitchOff(rig);
        Reconnect(rig);
        rig.Advance(1500);
        AssertStopOnly(rig);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.False(rig.Safety.IsArmed);
    }

    [Fact]
    public void It_keeps_reconnecting_to_send_that_stop()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.WheelA = 15;
        rig.Idle(800);
        Drop(rig);
        rig.Advance(60000); // far longer than the normal 30 s
        Reconnect(rig);
        rig.Advance(1500);
        AssertStopOnly(rig);
    }

    /// <summary>Only watched: the app sent nothing, but the last readings show it balancing.</summary>
    [Fact]
    public void Balancing_while_disarmed_is_not_called_stopped_either()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Upright();
        rig.WheelA = 15;
        rig.Idle(2000);
        Assert.Empty(rig.Frames);

        Drop(rig);
        AssertSwitchOff(rig);
        Reconnect(rig);
        rig.Advance(1500);
        AssertStopOnly(rig);
    }

    /// <summary>Somebody pressed its button during the gap: nothing is owed, but it looks active.</summary>
    [Fact]
    public void Found_balancing_after_the_reconnect_it_gets_a_stop()
    {
        using var rig = new UniRig();
        rig.Connect();
        Drop(rig);
        Assert.Equal(AlertLevel.Warning, rig.Safety.Status.Alert!.Level);
        rig.Upright();
        rig.WheelB = -15;
        Reconnect(rig);
        rig.Advance(1500);
        AssertStopOnly(rig);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.Contains("balancing after the reconnect", StringComparison.Ordinal));
    }

    /// <summary>The module acknowledged the stop, but the readings still show it balancing when the link drops.</summary>
    [Fact]
    public void An_acknowledged_stop_is_no_proof_while_it_still_balances()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.WheelA = 20;
        rig.Idle(500);
        rig.Safety.EmergencyStop("test");
        rig.Advance(600);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Drop(rig);
        AssertSwitchOff(rig);
    }

    [Fact]
    public void After_a_reconnect_a_robot_at_rest_gets_no_drive_frame()
    {
        using var rig = new UniRig();
        rig.Connect();
        Drop(rig);
        var alert = rig.Safety.Status.Alert!;
        Assert.DoesNotContain("stopped", alert.Message, StringComparison.Ordinal);
        Assert.Contains("If it is moving, switch it off", alert.Message, StringComparison.Ordinal);
        Reconnect(rig);
        rig.Advance(8000);
        Assert.Empty(rig.Frames);
        Assert.True(rig.Safety.Status.StopConfirmed);
    }

    /// <summary>Started at its own button long after the reconnect: the app only watches, as before.</summary>
    [Fact]
    public void Its_button_long_after_a_reconnect_is_left_alone()
    {
        using var rig = new UniRig();
        rig.Connect();
        Drop(rig);
        Reconnect(rig);
        rig.Advance(8000);
        rig.Upright();
        rig.WheelA = 15;
        rig.Advance(3000);
        Assert.Empty(rig.Frames);
    }

    /// <summary>After a deliberate disconnect a new connection only watches: nobody lost the robot.</summary>
    [Fact]
    public void A_new_connection_to_a_balancing_robot_sends_nothing()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Disconnect();
        rig.Upright();
        rig.WheelA = 15;
        rig.Connect(settings: false);
        rig.Advance(3000);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void The_bike_message_says_what_is_known()
    {
        using var rig = new FakeRig();
        rig.Connect();
        rig.Transport.Reachable = false;
        rig.Link.Drop();
        Assert.Contains("sent it no drive command", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
        rig.Transport.Reachable = true;
        rig.Advance(4000);
        Assert.True(rig.Safety.Arm(DriveMode.Bench, confirmed: true).Success);
        rig.Hold(default, 400);
        rig.Transport.Reachable = false;
        rig.Link.Drop();
        Assert.Contains("acknowledged its last stop", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
    }
}
