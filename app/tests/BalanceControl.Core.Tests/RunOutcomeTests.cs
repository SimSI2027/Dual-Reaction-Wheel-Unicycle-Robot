using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>After a stop, the reason: who stopped it, the number with its limit, the firmware's own words, and how long it ran.</summary>
public sealed class RunOutcomeTests
{
    private static RunOutcome End(UniRig rig, Action<UniRig> how, int after = 1600)
    {
        rig.ReadyToStart();
        Assert.Null(rig.Safety.Status.LastRun);
        rig.Safety.RequestStart("test");
        (rig.WheelA, rig.WheelB) = (6, -6);
        rig.Idle(after);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Null(rig.Safety.Status.LastRun);
        how(rig);
        Assert.False(rig.Safety.Status.IsRunning);
        return rig.Safety.Status.LastRun!;
    }

    private static void ReadAfterwards(UniRig rig)
    {
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Advance(1000);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
    }

    [Theory]
    [InlineData("Space key", StoppedBy.Owner, "Stop: Space key.")]
    [InlineData("disarm", StoppedBy.Owner, "Disarmed by hand.")]
    [InlineData("supervised", StoppedBy.Owner, "Supervised verification was switched off.")]
    [InlineData("lean", StoppedBy.App, "It is 9.0° away from its zeros; the limit is 8°.")]
    [InlineData("wheel", StoppedBy.App, "The reaction wheels read 101 and -6; the app stops above 100.")]
    [InlineData("battery", StoppedBy.App, "V, below ")]
    [InlineData("time", StoppedBy.App, "The run time was over: 3 s.")]
    [InlineData("silent", StoppedBy.App, "No telemetry for ")]
    [InlineData("no input", StoppedBy.App, "No input for 300 ms (dead-man).")]
    [InlineData("focus", StoppedBy.App, "The window lost focus")]
    [InlineData("link", StoppedBy.Link, "It sends the stop as soon as the link is back.")]
    public void Every_stop_has_its_sentence(string how, StoppedBy by, string why)
    {
        using var rig = new UniRig();
        var end = End(rig, r =>
        {
            switch (how)
            {
                case "disarm": r.Safety.Disarm(); break;
                case "supervised": r.Safety.SetSupervised(false); break;
                case "lean": r.Upright(12.0); r.Idle(300); break;
                case "wheel": r.WheelA = 101; r.Idle(300); break;
                case "battery": r.Volts = 22.0; r.Idle(1200); break;
                case "time": r.Idle(2000); break;
                case "silent": r.Silent = true; r.Idle(1500); break;
                case "no input": r.Advance(500); break;
                case "focus": r.Safety.OnFocusLost(); r.Advance(500); break;
                case "link": r.Link.Drop(); break;
                default: r.Safety.EmergencyStop(how); break;
            }
        });
        Assert.Equal(by, end.By);
        Assert.Contains(why, end.Why, StringComparison.Ordinal);
        Assert.InRange(end.Ran.TotalSeconds, 1.5, 4);
        Assert.Null(end.Firmware); // not read yet
    }

    [Fact]
    public void It_stays_until_the_next_arming()
    {
        using var rig = new UniRig();
        var end = End(rig, r => r.Safety.EmergencyStop("Esc key"));
        Assert.StartsWith("You stopped it after 1.", end.Title.Replace(',', '.'), StringComparison.Ordinal);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Advance(20000);
        rig.Safety.EmergencyStop("Space key"); // a second press changes nothing about the run
        rig.Advance(3000);
        Assert.Equal(end.Why, rig.Safety.Status.LastRun!.Why);
        rig.Upright();
        rig.Advance(400);
        var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        Assert.Null(rig.Safety.Status.LastRun);
    }

    [Fact]
    public void The_firmware_s_own_reason_is_added_once_it_was_read()
    {
        using var rig = new UniRig();
        rig.Reworked();
        End(rig, r =>
        {
            r.Upright(12.0);
            r.Pages[3][3] = 3; // it had stopped for its own reason just before
            r.Idle(300);
        });
        ReadAfterwards(rig);
        var end = rig.Safety.Status.LastRun!;
        Assert.Equal((StoppedBy.Firmware, "a reaction wheel ran too fast"), (end.By, end.Firmware));
        Assert.Equal("The app's side: It is 9.0° away from its zeros; the limit is 8°.", end.Why);
        Assert.StartsWith("Its firmware stopped it, within ", end.Title, StringComparison.Ordinal);
    }

    [Fact]
    public void Without_a_reason_of_the_firmware_the_app_s_stop_stands()
    {
        using var rig = new UniRig();
        rig.Reworked();
        End(rig, r => r.Safety.EmergencyStop("Space key"));
        ReadAfterwards(rig);
        Assert.Equal((StoppedBy.Owner, string.Empty), (rig.Safety.Status.LastRun!.By, rig.Safety.Status.LastRun.Firmware));
    }

    /// <summary>The firmware keeps its last reason through a new start and a stop by the app (02-protocol.md): that is not this run's.</summary>
    [Theory]
    [InlineData(3)]
    [InlineData(20)]
    public void An_old_reason_blames_nobody_for_the_next_run(int reason)
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Pages[3][3] = reason;
        End(rig, r => r.Safety.EmergencyStop("Space key"));
        ReadAfterwards(rig);
        var end = rig.Safety.Status.LastRun!;
        Assert.Equal((StoppedBy.Owner, "Stop: Space key."), (end.By, end.Why));
        Assert.Contains("the old one", end.Firmware, StringComparison.Ordinal);
        Assert.Null(rig.Safety.Status.FirmwareNote);
        Assert.DoesNotContain(rig.Journal.Snapshot(), e => e.Message == "The firmware stopped by itself" && e.Time > rig.Time.GetUtcNow() - TimeSpan.FromSeconds(30));
    }

    [Fact]
    public void A_refused_start_is_no_run()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.ReadyToStart();
        rig.RefuseStart = 22;
        rig.Safety.RequestStart("test");
        rig.Idle(2500);
        Assert.Equal(StoppedBy.Refused, rig.Safety.Status.LastRun!.By);
        ReadAfterwards(rig);
        var end = rig.Safety.Status.LastRun!;
        Assert.Equal((StoppedBy.Refused, "a wheel was turning", "Not started: its firmware refused"), (end.By, end.Firmware, end.Title));
    }
}
