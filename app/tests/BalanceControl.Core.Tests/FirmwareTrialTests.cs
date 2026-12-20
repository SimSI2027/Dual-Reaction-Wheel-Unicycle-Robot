using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// An open firmware on trial: the app says so, sends no start, and asks again by itself whether it has confirmed itself. Asking is page
/// 5 and back, nothing new, and an answer that does not come never tells anybody to switch the robot off.
/// </summary>
public sealed class FirmwareTrialTests
{
    private const int Trial = 2 | UnicycleFirmware.FlagTrial;

    [Fact]
    public void On_trial_is_known_only_when_the_robot_said_it()
    {
        var page = UnicycleProfile.Instance.ReadFirmware(UnicycleProfile.Page(300, 100, 200, 0, 2))!;
        Assert.Null(page.OnTrial); // page 4 cannot carry the flag
        Assert.True((page with { AllFlags = Trial }).OnTrial);
        Assert.False((page with { AllFlags = 2 }).OnTrial);
        Assert.True((page with { Reason = 28 }).OnTrial); // it refused a start for it
        Assert.False((page with { Reason = 28, AllFlags = 2 }).OnTrial); // and the flags know better
        Assert.Null((page with { Version = 100, Reason = 28 }).OnTrial);
    }

    [Fact]
    public void While_on_trial_no_start_is_sent_and_the_reason_is_said()
    {
        using var rig = new UniRig();
        rig.Open(flags: Trial);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(2500);
        Assert.StartsWith("The firmware is on trial", rig.Safety.Status.StartGate, StringComparison.Ordinal);
        rig.Safety.RequestStart("test");
        rig.Idle(1000);
        Assert.StartsWith("The firmware is on trial", rig.Safety.Status.PauseNote, StringComparison.Ordinal);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void The_app_asks_again_and_sees_the_confirmation_once()
    {
        using var rig = new UniRig();
        rig.Open(flags: Trial);
        rig.Connect();
        rig.OpenFrames.Clear();
        rig.Setup.Clear();
        rig.Advance(30000);
        Assert.Empty(rig.OpenFrames); // not while it may be restarting
        rig.Advance(20000);
        Assert.Equal(["show_flags"], rig.OpenFrames.Select(f => f.Name));
        Assert.Equal(["next_page"], rig.Setup.Select(f => f.Name)); // back to page 1, nothing else
        Assert.True(rig.Safety.Status.Firmware!.OnTrial);
        Assert.Equal((0, GainsState.Done), (rig.Page, rig.Safety.Status.Gains));

        rig.OpenFlags = 2; // it confirmed itself
        rig.Advance(52000);
        Assert.False(rig.Safety.Status.Firmware!.OnTrial);
        Assert.Single(rig.Journal.Snapshot(), e => e.Message == "The firmware has confirmed itself");
        rig.OpenFrames.Clear();
        rig.Advance(120000);
        Assert.Empty(rig.OpenFrames); // confirmed: no more questions
        Assert.Null(rig.Safety.Status.Lockout);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void A_question_without_an_answer_blocks_nothing_and_is_not_repeated()
    {
        using var rig = new UniRig();
        rig.Open(flags: Trial);
        rig.Connect();
        rig.OpenFrames.Clear();
        rig.Deaf = true; // it restarted just then
        rig.Advance(60000);
        var status = rig.Safety.Status;
        Assert.True(status.TrialUnread);
        Assert.True(status.Firmware!.OnTrial); // not known better: still the last it said
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.Null(status.Lockout);
        Assert.Null(status.Alert);
        rig.Deaf = false;
        rig.Advance(120000);
        Assert.Single(rig.OpenFrames);

        Assert.True(rig.Disconnect());
        rig.OpenFlags = 2;
        rig.Connect();
        Assert.False(rig.Safety.Status.TrialUnread);
        Assert.False(rig.Safety.Status.Firmware!.OnTrial);
    }

    [Theory]
    [InlineData("upright")]
    [InlineData("armed")]
    [InlineData("support off")]
    public void It_is_asked_only_lying_still_disarmed_with_the_support_on(string what)
    {
        using var rig = new UniRig();
        rig.Open(flags: Trial);
        rig.Connect();
        if (what == "upright")
        {
            rig.Upright();
        }
        else if (what == "armed")
        {
            rig.MeasureBalancePoint();
            Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
            rig.Advance(4000);
            var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
            Assert.True(armed.Success, armed.Message);
        }
        else
        {
            Assert.True(rig.Safety.SetOpenFirmware(false));
            rig.WaitForSettings();
        }

        rig.OpenFrames.Clear();
        rig.Idle(60000);
        Assert.Empty(rig.OpenFrames);
    }

    /// <summary>With the support off the app does not know it. The firmware refuses the start itself, and its reason is said.</summary>
    [Fact]
    public void A_start_it_refuses_itself_says_why()
    {
        using var rig = new UniRig();
        rig.Open(support: false);
        rig.Connect();
        rig.RefuseStart = 28;
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        rig.Idle(200);
        rig.Safety.EmergencyStop("test");
        rig.Advance(1000);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        Assert.Equal("Not started: the firmware is on trial, it has not confirmed itself yet.", rig.Safety.Status.FirmwareNote);
        Assert.True(rig.Safety.Status.Firmware!.OnTrial);
    }

    [Fact]
    public void The_open_firmware_s_own_start_window_is_said()
    {
        static string Text(int version, int reason) => UnicycleProfile.Instance.ReadFirmware(UnicycleProfile.Page(300, 100, version, reason, 2))!.ReasonText!;
        Assert.Contains("within 3°", Text(100, 20), StringComparison.Ordinal);
        Assert.Contains("more than 2° from its zeros sideways, or more than 3° front to back", Text(200, 20), StringComparison.Ordinal);
        Assert.Contains("1.5°", Text(100, 21), StringComparison.Ordinal);
        Assert.Contains("1.5° or more in the last half second, or faster than 7° a second", Text(200, 21), StringComparison.Ordinal);
        Assert.Contains("reached 60 in the first 2 seconds", Text(200, 11), StringComparison.Ordinal);
        Assert.DoesNotContain("60", Text(100, 11), StringComparison.Ordinal);
        Assert.All([20, 21, 28], r => Assert.StartsWith(UnicycleFirmware.Refused, Text(200, r), StringComparison.Ordinal));
        Assert.Equal(Text(100, 22), Text(200, 22));
    }
}
