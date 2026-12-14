using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>The approved balance settings after each switch-on (owner approval 2026-12-13).</summary>
public class UnicycleGainsTests
{
    private static readonly string[] Whole = ["gains_1", "next_page", "gains_2", "next_page", "gains_3", "next_page", "next_page"];

    [Fact]
    public void After_switching_on_every_page_is_set_once_and_read_back()
    {
        using var rig = new UniRig();
        rig.Connect();
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Equal(Whole, rig.Setup.Select(f => f.Name));
        Assert.Equal(["700 3 33 5 13", "32 9 3 1400 3", "40 390 64 25 30", "300 100 0 0 0"], rig.Pages.Select(p => string.Join(' ', p)));
        Assert.Equal(0, rig.Page);
        Assert.Empty(rig.Frames);
        Assert.Null(rig.Safety.Status.Lockout);
        Assert.All(rig.Setup.Zip(rig.Setup.Skip(1)), p => Assert.True(p.Second.Time - p.First.Time >= TimeSpan.FromMilliseconds(200)));
        rig.Advance(20000);
        Assert.Equal(Whole.Length, rig.Setup.Count);
    }

    [Fact]
    public void After_a_reconnect_without_switching_off_nothing_is_written_again_and_after_a_power_cycle_it_is()
    {
        using var rig = new UniRig();
        rig.Connect();
        Assert.True(rig.Disconnect());
        rig.Setup.Clear();
        rig.Connect();
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Equal(["next_page", "next_page", "next_page", "next_page"], rig.Setup.Select(f => f.Name));
        rig.Setup.Clear();
        rig.PowerCycle();
        rig.WaitForSettings();
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Equal(Whole, rig.Setup.Select(f => f.Name));
    }

    [Fact]
    public void Values_set_by_hand_for_a_test_are_left_alone()
    {
        using var rig = new UniRig();
        rig.Pages[1] = [32, 9, 3, 1300, 3];
        rig.Connect();
        Assert.Equal(GainsState.Custom, rig.Safety.Status.Gains);
        Assert.DoesNotContain("gains_2", rig.Setup.Select(f => f.Name));
        Assert.Equal([32, 9, 3, 1300, 3], rig.Pages[1]);
        Assert.Contains("32 9 3 1300 3", rig.Safety.Status.GainsNote, StringComparison.Ordinal);
        Assert.Null(rig.Safety.Status.Lockout);
    }

    [Fact]
    public void Nothing_is_sent_unless_it_lies_still_for_two_seconds()
    {
        using var rig = new UniRig();
        rig.Upright();
        rig.Connect();
        rig.Advance(10000);
        Assert.Empty(rig.Setup);
        Assert.Equal(GainsState.Waiting, rig.Safety.Status.Gains);
        Assert.Contains(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks, c => c is { Title: "Balance settings", Passed: false });
        (rig.Roll, rig.Pitch, rig.WheelA) = (1.7, -95, 5);
        rig.Advance(10000);
        Assert.Empty(rig.Setup);
        rig.WheelA = 0;
        rig.Advance(1800);
        Assert.Empty(rig.Setup);
        rig.WaitForSettings();
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
    }

    [Fact]
    public void Picked_up_halfway_it_waits_and_goes_on_once_it_lies_still()
    {
        using var rig = new UniRig();
        rig.Connect(settings: false);
        rig.Advance(2000);
        var sent = rig.Setup.Count;
        Assert.InRange(sent, 1, 3);
        rig.Upright();
        rig.Advance(10000);
        Assert.InRange(rig.Setup.Count, sent, sent + 1);
        Assert.Equal(GainsState.Working, rig.Safety.Status.Gains);
        Assert.False(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        (rig.Roll, rig.Pitch) = (1.7, -95);
        rig.WaitForSettings();
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Equal(Whole, rig.Setup.Select(f => f.Name));
    }

    [Fact]
    public void A_frame_that_is_not_taken_ends_it_and_blocks_driving()
    {
        using var rig = new UniRig { Deaf = true };
        rig.Connect();
        rig.Advance(20000);
        Assert.Equal(GainsState.Failed, rig.Safety.Status.Gains);
        Assert.Equal("gains_1", Assert.Single(rig.Setup).Name);
        Assert.Contains("Switch the robot off", rig.Safety.Status.Lockout, StringComparison.Ordinal);
        Assert.False(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Safety.EmergencyStop("test"); // a stop still goes out
        rig.Advance(1000);
        Assert.Equal(["stop", "neutral"], rig.Names);
    }

    [Fact]
    public void A_write_that_fails_ends_it_and_counts_as_no_stop()
    {
        using var rig = new UniRig { OnWrite = _ => Task.FromException(new InvalidOperationException("radio")) };
        rig.Connect();
        rig.Advance(5000);
        Assert.Equal(GainsState.Failed, rig.Safety.Status.Gains);
        Assert.Single(rig.Setup);
        Assert.True(rig.Safety.Status.StopConfirmed);
    }

    [Fact]
    public void A_wrong_value_read_back_ends_it()
    {
        using var rig = new UniRig();
        rig.OnWrite = frame =>
        {
            if (frame.Command.Kind == CommandKind.Gains)
            {
                rig.Gains = [700, 3, 33, 5, 14];
            }

            return Task.CompletedTask;
        };
        rig.Connect();
        rig.Advance(5000);
        Assert.Equal(GainsState.Failed, rig.Safety.Status.Gains);
        Assert.Single(rig.Setup);
    }

    [Fact]
    public void Factory_values_coming_back_while_connected_block_driving()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Gains = [700, 3, 33, 5, 25]; // it restarted without dropping the link
        rig.Advance(500);
        Assert.Contains("PID values changed", rig.Safety.Status.Lockout, StringComparison.Ordinal);
    }

    [Fact]
    public void Nothing_of_it_is_ever_sent_while_armed_or_running()
    {
        using var rig = new UniRig();
        rig.StartRun();
        var before = rig.Setup.Count;
        rig.Idle(2000);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Equal(before, rig.Setup.Count);
    }

    [Fact]
    public void The_simulated_robot_takes_them_and_forgets_them_when_switched_off()
    {
        var time = new Microsoft.Extensions.Time.Testing.FakeTimeProvider();
        using var robot = new SimulatedUnicycle(time, quiet: true);
        var text = new System.Text.StringBuilder();
        robot.PacketProduced += b => text.Append(System.Text.Encoding.ASCII.GetString(b));
        robot.Receive([.. UnicycleFrameCodec.Find(DriveCommand.Gains(1)).Bytes]);
        time.Advance(TimeSpan.FromSeconds(2));
        Assert.Contains("G700H3I33J5K13;", text.ToString(), StringComparison.Ordinal);
        robot.PowerOff();
        robot.PowerOn();
        text.Clear();
        time.Advance(TimeSpan.FromSeconds(3));
        Assert.Contains("G700H3I33J5K25;", text.ToString(), StringComparison.Ordinal);
    }
}
