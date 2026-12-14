using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The robot keeps its last command when the PC crashes. The next start of the app must know that a stop is owed, warn,
/// and send it first.
/// </summary>
public sealed class OwedStopTests
{
    private sealed class Memory(OwedStop? left = null) : IStopMarker
    {
        public OwedStop? Value { get; private set; } = left;

        public int Writes { get; private set; }

        public OwedStop? Read() => Value;

        public void Set(OwedStop? owed)
        {
            Value = owed;
            Writes++;
        }
    }

    private static readonly OwedStop Earlier = new("@TEST0", BalanceBikeProfile.Instance.Id, new DateTimeOffset(2026, 12, 11, 20, 0, 0, TimeSpan.Zero));

    [Fact]
    public void The_marker_is_there_before_the_movement_frame_and_gone_after_the_stop()
    {
        var memory = new Memory();
        using var rig = new FakeRig(real: true, marker: memory);
        rig.ConnectAndArm();
        Assert.Null(memory.Value);

        OwedStop? atFirstMove = null;
        rig.Link.OnWrite = frame =>
        {
            atFirstMove ??= frame.Command.IsStop ? null : memory.Value;
            return Task.CompletedTask;
        };
        rig.Hold(new DriveIntent(1, 0), 600);
        Assert.Equal("@TEST0", atFirstMove?.Name);
        Assert.Equal(BalanceBikeProfile.Instance.Id, memory.Value?.ProfileId);
        Assert.Equal(1, memory.Writes); // not again with every repeat

        rig.Hold(DriveIntent.None, 300);
        Assert.Null(memory.Value);
    }

    [Fact]
    public void A_simulated_robot_leaves_no_marker()
    {
        var memory = new Memory();
        using var rig = new FakeRig(marker: memory);
        rig.ConnectAndArm();
        rig.Hold(new DriveIntent(1, 0), 600);
        rig.Link.Drop();
        Assert.Equal(0, memory.Writes);
    }

    [Fact]
    public void After_a_crash_the_app_warns_and_sends_stop_first()
    {
        var memory = new Memory(Earlier);
        using var rig = new FakeRig(real: true, marker: memory);
        var alert = rig.Safety.Status.Alert!;
        Assert.Equal(AlertLevel.Critical, alert.Level);
        Assert.Contains("switch it off", alert.Message, StringComparison.Ordinal);
        Assert.False(rig.Safety.Status.StopConfirmed);

        rig.Connect();
        Assert.Equal(["f:0.00s:0.00"], rig.Link.Written);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Equal("Stop confirmed", rig.Safety.Status.Alert!.Title);
        Assert.Null(memory.Value);
        Assert.True(rig.Safety.Arm(DriveMode.Bench, confirmed: true).Success);
    }

    [Fact]
    public void It_stays_owed_until_the_robot_confirms()
    {
        var memory = new Memory(Earlier);
        using var rig = new FakeRig(real: true, marker: memory);
        rig.Transport.OnListen = link => link.OnWrite = _ => Task.FromException(new InvalidOperationException("radio"));
        rig.Connect();
        Assert.NotNull(memory.Value);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, confirmed: true).Success);
        rig.Link.OnWrite = null;
        rig.Advance(1500);
        Assert.Null(memory.Value);
    }

    /// <summary>A stop that another robot confirms proves nothing, so the warning stays until somebody looked.</summary>
    [Fact]
    public void Another_robot_gets_no_stop_and_arming_waits_for_the_operator()
    {
        var memory = new Memory(Earlier);
        using var rig = new FakeRig(devices: 2, real: true, marker: memory);
        rig.Connect(device: 1);
        Assert.Empty(rig.Link.Written);
        Assert.Equal("@TEST0", rig.Safety.Status.Stranded);
        Assert.False(rig.Safety.Arm(DriveMode.Bench, confirmed: true).Success);
        Assert.NotNull(memory.Value);

        rig.Safety.DismissAlert();
        Assert.Null(memory.Value);
        Assert.True(rig.Safety.Arm(DriveMode.Bench, confirmed: true).Success);
    }

    [Fact]
    public void Dismissed_before_connecting_nothing_is_owed_any_more()
    {
        var memory = new Memory(Earlier);
        using var rig = new FakeRig(real: true, marker: memory);
        rig.Safety.DismissAlert();
        Assert.Null(memory.Value);
        Assert.True(rig.Safety.Status.StopConfirmed);
        rig.Connect();
        Assert.Empty(rig.Link.Written);
    }

    [Fact]
    public void A_lost_link_while_moving_leaves_the_marker()
    {
        var memory = new Memory();
        using (var rig = new FakeRig(real: true, marker: memory))
        {
            rig.ConnectAndArm();
            rig.Hold(new DriveIntent(1, 0), 600);
            rig.Transport.Reachable = false;
            rig.Link.Drop();
            rig.Advance(2000);
        }

        Assert.Equal("@TEST0", memory.Value?.Name);
    }

    [Fact]
    public void The_unicycle_gets_its_own_two_frames()
    {
        var memory = new Memory();
        using (var first = new UniRig(real: true, marker: memory))
        {
            first.StartRun();
            Assert.NotNull(memory.Value);
        }

        using var rig = new UniRig(real: true, marker: new Memory(memory.Value));
        Assert.Contains("JDY-31-T0", rig.Safety.Status.Alert!.Message, StringComparison.Ordinal);
        rig.Connect(settings: false);
        Assert.Equal(2, rig.Link.Written.Count);
        Assert.StartsWith("stop", rig.Link.Written[0], StringComparison.Ordinal);
        Assert.StartsWith("neutral", rig.Link.Written[1], StringComparison.Ordinal);
        Assert.True(rig.Safety.Status.StopConfirmed);
    }
}
