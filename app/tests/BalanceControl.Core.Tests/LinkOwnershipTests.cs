using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>One program per robot, links that die while they are being set up, and what the app says about a link.</summary>
public sealed class LinkOwnershipTests
{
    private sealed class Locks : IRobotLocks
    {
        public bool Free { get; set; } = true;

        public int Held { get; private set; }

        public IDisposable? TryTake(DiscoveredBike bike)
        {
            if (!Free || Held > 0)
            {
                return null;
            }

            Held++;
            return new Handle(this);
        }

        private sealed class Handle(Locks owner) : IDisposable
        {
            public void Dispose() => owner.Held--;
        }
    }

    [Fact]
    public void The_lock_name_is_the_shared_one()
    {
        var names = TestVectors.RobotLock.GetProperty("names").EnumerateArray().ToList();
        Assert.NotEmpty(names);
        Assert.All(names, v =>
        {
            var address = Convert.ToUInt64(v.GetProperty("address").GetString()!.Replace(":", string.Empty, StringComparison.Ordinal), 16);
            Assert.Equal(v.GetProperty("name").GetString(), RobotLockName.For(address));
        });
    }

    [Fact]
    public void A_robot_another_program_controls_is_not_opened()
    {
        var locks = new Locks { Free = false };
        using var rig = new FakeRig(real: true, locks: locks);
        Assert.False(rig.TryConnect());
        Assert.Empty(rig.Transport.Links);
        Assert.Equal(ConnectionPhase.Failed, rig.Connection.Phase);
        Assert.Contains("Another program", rig.Connection.Detail, StringComparison.Ordinal);

        locks.Free = true;
        rig.Connect();
        Assert.Equal(1, locks.Held);
    }

    [Fact]
    public void The_lock_is_kept_while_reconnecting_and_given_back_at_the_end()
    {
        var locks = new Locks();
        using var rig = new FakeRig(real: true, locks: locks);
        rig.Connect();
        rig.Transport.Reachable = false;
        rig.Link.Drop();
        rig.Advance(5000);
        Assert.Equal(ConnectionPhase.Reconnecting, rig.Connection.Phase);
        Assert.Equal(1, locks.Held);

        rig.Advance(40000);
        Assert.Equal(ConnectionPhase.Lost, rig.Connection.Phase);
        Assert.Equal(0, locks.Held);

        rig.Transport.Reachable = true;
        rig.Connect();
        Assert.Equal(1, locks.Held);
        rig.Disconnect();
        Assert.Equal(0, locks.Held);
    }

    [Fact]
    public void A_failed_connect_gives_the_lock_back()
    {
        var locks = new Locks();
        using var rig = new FakeRig(real: true, locks: locks);
        rig.Transport.Reachable = false;
        Assert.False(rig.TryConnect());
        Assert.Equal(0, locks.Held);
    }

    [Fact]
    public void A_link_that_died_before_it_was_handed_over_is_not_connected()
    {
        using var rig = new FakeRig();
        rig.Transport.DeadOnArrival = true;
        Assert.False(rig.TryConnect());
        Assert.Equal(ConnectionPhase.Failed, rig.Connection.Phase);
        Assert.False(rig.Connection.IsConnected);
        Assert.True(rig.Link.Disposed);
    }

    /// <summary>It drops in the moment before anybody listens: the link knows, but nobody was told.</summary>
    [Fact]
    public void A_link_that_dies_while_it_is_attached_is_reconnected()
    {
        using var rig = new FakeRig();
        rig.Transport.OnListen = link =>
        {
            rig.Transport.OnListen = null; // the next link holds
            link.Drop();
        };
        rig.TryConnect();
        Assert.False(rig.Transport.Links[0].IsConnected);
        rig.Advance(3000);
        Assert.Equal(ConnectionPhase.Connected, rig.Connection.Phase);
        Assert.True(rig.Connection.IsConnected);
    }

    [Fact]
    public void After_giving_up_no_message_promises_a_reconnect()
    {
        using var rig = new FakeRig();
        rig.ConnectAndArm();
        rig.Hold(new DriveIntent(1, 0), 600);
        rig.Transport.Reachable = false;
        rig.Link.Drop();
        Assert.Contains("is reconnecting", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);

        rig.Connection.CancelReconnect();
        Assert.Equal(ConnectionPhase.Lost, rig.Connection.Phase);
        Assert.False(rig.Connection.IsBusy); // scanning works again
        var alert = rig.Safety.Status.Alert!;
        Assert.Equal(AlertLevel.Critical, alert.Level);
        Assert.Contains("Switch it off now", alert.Message, StringComparison.Ordinal);
        Assert.Contains("no longer trying", alert.Message, StringComparison.Ordinal);
        Assert.DoesNotContain("is reconnecting", alert.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void Connection_messages_name_the_right_robot()
    {
        using var rig = new UniRig();
        rig.Transport.Reachable = false;
        Assert.False(rig.TryConnect());
        Assert.Contains("unicycle", rig.Connection.Detail, StringComparison.Ordinal);
        rig.Transport.Reachable = true;
        rig.Connect();
        rig.Transport.Reachable = false;
        rig.Link.Drop();
        rig.Advance(40000);
        Assert.Contains("unicycle", rig.Connection.Detail, StringComparison.Ordinal);
        Assert.DoesNotContain("bike", rig.Connection.Detail, StringComparison.Ordinal);
    }

    // ---- an armed robot nobody uses ----

    [Fact]
    public void Five_minutes_without_input_disarm_the_bike()
    {
        using var rig = new FakeRig();
        rig.ConnectAndArm();
        rig.Hold(DriveIntent.None, 200_000);
        rig.Hold(new DriveIntent(1, 0), 500); // using it starts the time again
        rig.Hold(DriveIntent.None, 295_000);
        Assert.True(rig.Safety.IsArmed);

        rig.Hold(DriveIntent.None, 6000);
        Assert.False(rig.Safety.IsArmed);
        Assert.Equal("f:0.00s:0.00", rig.Link.Written[^1]);
        Assert.Contains("5 minutes", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
        Assert.True(rig.Safety.Status.StopConfirmed);
    }
}
