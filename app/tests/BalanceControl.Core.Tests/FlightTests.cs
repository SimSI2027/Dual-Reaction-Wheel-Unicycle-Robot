using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Xunit;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The flight that runs itself (the owner's order F8, 2026-12-24): one sentence, one click, the checklist once; then the app starts when the
/// robot is stood up, plays the next pattern, fetches the black box, arms again by itself and goes on until its list is flown or Space ends it.
/// </summary>
public sealed class FlightTests
{
    private const string Sentence = "I approve the flight day for 2026-12-13"; // the rig's day

    private static TestPattern Short(string name, double seconds = 2) =>
        new(name, TimeSpan.FromSeconds(420), 3, [new PatternStep(PatternAction.Stand, TimeSpan.FromSeconds(seconds))]) { Approval = TestPattern.FlightApproval };

    private static readonly TestPattern[] Two = [Short("one"), Short("two")];

    private static (UniRig Rig, List<string> Said) Ready(int version = 240)
    {
        var rig = new UniRig();
        rig.Open(version);
        (rig.Pages[0], rig.Pages[1], rig.Pages[2]) = ([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25]);
        Assert.True(rig.Safety.SetFastData(true));
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.ApprovePattern(TestPattern.FlightTurns, Sentence).Success);
        var said = new List<string>();
        rig.Safety.CountdownCue += (_, cue) => said.Add(cue.Text);
        Down(rig, 3000);
        rig.OpenFrames.Clear();
        rig.Frames.Clear();
        return (rig, said);
    }

    private static void Down(UniRig rig, int milliseconds = 500)
    {
        (rig.Roll, rig.Pitch, rig.WheelA, rig.WheelB) = (1.7, -95.0, 0, 0);
        rig.Idle(milliseconds);
    }

    /// <summary>He stands it up; the robot balances as soon as the start frame is out.</summary>
    private static void StandUp(UniRig rig)
    {
        rig.Upright();
        for (var i = 0; i < 200 && !rig.Safety.Status.IsRunning; i++)
        {
            rig.Idle(25);
        }

        Assert.True(rig.Safety.Status.IsRunning, rig.Safety.Status.StartGate);
        (rig.WheelA, rig.WheelB) = (12, -12);
    }

    private static void Until(UniRig rig, Func<bool> done, int milliseconds = 60_000, bool alive = false)
    {
        for (var t = 0; t < milliseconds && !done(); t += 25)
        {
            if (alive)
            {
                rig.Safety.ReportAlive();
                rig.Advance(25);
            }
            else
            {
                rig.Idle(25);
            }
        }

        Assert.True(done());
    }

    private static void FirstArming(UniRig rig)
    {
        var begun = rig.Safety.BeginFlight(Two);
        Assert.True(begun.Success, begun.Message);
        Assert.True(rig.Safety.Status.FlightOn);
        Assert.Contains("Arm once", rig.Safety.Status.FlightText, StringComparison.Ordinal);
        var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
    }

    [Fact]
    public void It_needs_the_sentence_of_the_day_and_everything_a_pattern_needs()
    {
        var rig = new UniRig();
        using var _ = rig;
        rig.Open(240);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.False(rig.Safety.BeginFlight(Two).Success); // no sentence
        Assert.True(rig.Safety.ApprovePattern(TestPattern.FlightTurns, Sentence).Success);
        Assert.Contains("supervised", rig.Safety.BeginFlight(Two).Message, StringComparison.OrdinalIgnoreCase);
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.False(rig.Safety.BeginFlight([]).Success);
        Assert.True(rig.Safety.BeginFlight(Two).Success);
        Assert.False(rig.Safety.Status.IsArmed); // the click arms nothing: the first arming is his, with the checklist
        rig.Idle(5000);
        Assert.False(rig.Safety.Status.IsArmed);
        rig.Safety.EndFlight();
        Assert.False(rig.Safety.Status.FlightOn);
    }

    [Fact]
    public void After_the_first_arming_it_flies_its_list_by_itself()
    {
        var (rig, said) = Ready();
        using var _ = rig;
        FirstArming(rig);
        Assert.Contains("one. Stand it up and let go.", said);
        StandUp(rig);
        Until(rig, () => !rig.Safety.Status.IsRunning);
        Assert.Equal("The test pattern was played to its end.", rig.Safety.Status.LastRun!.Why);
        Assert.Contains("Whole. Next: two.", said);
        Assert.False(rig.Safety.Status.IsArmed);

        // It still stands in his hands: nothing is armed. Lying still, the black box comes first, slot by slot, then it arms again by itself.
        rig.Idle(3000);
        Assert.False(rig.Safety.Status.IsArmed);
        Down(rig);
        Until(rig, () => rig.Safety.Status.IsArmed);
        Assert.Equal([2, 3, 4, 5, 1, 0], rig.SlotsAsked); // the end of a run that was played whole comes last: it only stood
        Assert.True(rig.BoxHeld);
        Assert.Contains("Stand it up.", said);
        Assert.Equal("two", rig.Safety.Status.PatternName);
        Assert.Contains("run 2 of 2", rig.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Armed again (the flight)");

        StandUp(rig);
        Until(rig, () => !rig.Safety.Status.IsRunning);
        Assert.Contains("The flight is flown.", said);
        Assert.False(rig.Safety.Status.FlightOn);
        Assert.Contains("2 of 2 runs whole", rig.Safety.Status.FlightText, StringComparison.Ordinal);
        Down(rig, 20_000);
        Assert.False(rig.Safety.Status.IsArmed); // flown: nothing more is armed
        rig.AssertGaps();
    }

    [Fact]
    public void A_run_that_breaks_off_is_flown_again_once_and_then_skipped()
    {
        var (rig, said) = Ready();
        using var _ = rig;
        FirstArming(rig);
        for (var again = 0; again < 2; again++)
        {
            StandUp(rig);
            rig.Idle(500);
            rig.Roll += 20; // it falls
            Until(rig, () => !rig.Safety.Status.IsRunning);
            Down(rig);
            Until(rig, () => rig.Safety.Status.IsArmed);
            Assert.Equal([0, 1, 2, 3, 4, 5], rig.SlotsAsked); // after a fall the end comes first
            rig.SlotsAsked.Clear();
            Assert.Equal(again == 0 ? "one" : "two", rig.Safety.Status.PatternName);
        }

        Assert.Contains("That run broke off. It is flown again.", said);
        Assert.Contains("Skipped. Next: two.", said);
        StandUp(rig);
        Until(rig, () => !rig.Safety.Status.IsRunning);
        Assert.Contains("1 of 2 runs whole, 1 skipped", rig.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Space_ends_the_flight_in_a_run_and_between_runs(bool inRun)
    {
        var (rig, _) = Ready();
        using var __ = rig;
        FirstArming(rig);
        StandUp(rig);
        if (!inRun)
        {
            Until(rig, () => !rig.Safety.Status.IsRunning);
            Assert.True(rig.Safety.Status.FlightOn);
        }

        rig.Safety.EmergencyStop("Space key");
        rig.Idle(200);
        Assert.False(rig.Safety.Status.FlightOn);
        Assert.Contains("stopped (Space key)", rig.Safety.Status.FlightText, StringComparison.Ordinal);
        Down(rig, 30_000);
        Assert.False(rig.Safety.Status.IsArmed); // nothing is armed again
    }

    [Fact]
    public void Losing_the_focus_does_not_end_a_flight_and_a_frozen_app_still_does()
    {
        var (rig, _) = Ready();
        using var __ = rig;
        var long_ = new[] { Short("long", 20), Short("two") };
        Assert.True(rig.Safety.BeginFlight(long_).Success);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        StandUp(rig);
        rig.Safety.OnFocusLost();
        Until(rig, () => false || rig.Safety.Status.RunElapsed > TimeSpan.FromSeconds(8), alive: true); // the window's loop still runs: no key counts
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Window lost focus: the flight goes on");
        rig.Advance(500); // nothing at all from the app's window: the dead-man, as ever
        Assert.False(rig.Safety.Status.IsRunning);
    }

    [Fact]
    public void Without_a_flight_losing_the_focus_ends_a_run_as_before()
    {
        var (rig, _) = Ready();
        using var __ = rig;
        Assert.True(rig.Safety.SetAutoStart(true));
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        StandUp(rig);
        rig.Safety.OnFocusLost();
        rig.Safety.ReportAlive(); // counts for nothing without a flight
        rig.Advance(500);
        Assert.False(rig.Safety.Status.IsRunning);
    }

    [Fact]
    public void A_lost_link_ends_the_run_and_the_flight_goes_on_when_it_is_back()
    {
        var (rig, said) = Ready();
        using var _ = rig;
        FirstArming(rig);
        StandUp(rig);
        rig.Idle(500);
        rig.Transport.Reachable = false;
        rig.Link.Drop();
        rig.Advance(3000);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.True(rig.Safety.Status.FlightOn);
        Assert.Contains("The link dropped. Reconnecting.", said);
        (rig.Roll, rig.Pitch, rig.WheelA, rig.WheelB) = (1.7, -95.0, 0, 0); // its motors went off after a second: it lies
        rig.Transport.Reachable = true;
        for (var i = 0; i < 4000 && !rig.Connection.IsConnected; i++)
        {
            rig.Advance(5);
        }

        Assert.True(rig.Connection.IsConnected);
        rig.Hook();
        Until(rig, () => rig.Safety.Status.IsArmed, 120_000);
        Assert.True(rig.Safety.Status.SupervisedOn);
        Assert.Equal("one", rig.Safety.Status.PatternName); // the run that the link broke is flown again
        Assert.Contains(said, s => s.StartsWith("The link is back.", StringComparison.Ordinal));
        StandUp(rig);
        Until(rig, () => !rig.Safety.Status.IsRunning);
        Assert.Contains("Whole. Next: two.", said);
    }

    [Fact]
    public void With_2_4_0_the_start_goes_out_as_soon_as_the_robot_is_raised_and_the_firmware_may_take_ten_seconds()
    {
        var (rig, _) = Ready();
        using var __ = rig;
        Assert.True(rig.Safety.SetAutoStart(true));
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1000);
        rig.Upright(roll: 3.0 + 6.0, pitch: 1.0 - 6.0); // 6 degrees off both ways and no holding still: 2.3.0's window was 3.5 and 4.5 for two lines
        rig.Idle(300);
        Assert.True(rig.Safety.Status.IsRunning, $"{rig.Safety.Status.StartGate} / {rig.Safety.Status.Alert?.Title} {rig.Safety.Status.Alert?.Message} / {rig.Safety.Status.LastRun?.Why}");
        Assert.Single(rig.Frames, f => f.Name == UniRig.Start); // asked once
        rig.Idle(9000); // no wheel yet: the firmware waits for its moment, and the app with it
        Assert.True(rig.Safety.Status.IsRunning, $"{rig.Safety.Status.Alert?.Title}: {rig.Safety.Status.Alert?.Message} / {rig.Safety.Status.LastRun?.Why}");
        (rig.WheelA, rig.WheelB) = (12, -12);
        rig.Idle(1000);
        Assert.True(rig.Safety.Status.RunElapsed < TimeSpan.FromSeconds(2)); // the run counts from the catch
    }

    [Fact]
    public void A_start_that_2_4_0_refuses_in_the_end_is_no_run_of_a_flight()
    {
        var (rig, said) = Ready();
        using var _ = rig;
        FirstArming(rig);
        rig.Upright();
        rig.Idle(13_000); // no wheel ever moves
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Contains("Not started. Again.", said);
        Down(rig);
        Until(rig, () => rig.Safety.Status.IsArmed);
        Assert.Equal("one", rig.Safety.Status.PatternName);
        Assert.DoesNotContain("That run broke off. It is flown again.", said);
    }

    [Fact]
    public void A_slot_that_breaks_off_is_asked_for_again_and_the_others_are_not()
    {
        var (rig, _) = Ready();
        using var __ = rig;
        Assert.True(rig.Safety.SetAutoStart(true));
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        StandUp(rig);
        rig.Idle(1000);
        rig.Safety.EmergencyStop("test");
        rig.BoxBreaksAfter = 40; // slot 0 has 60 records: 96 frames of data
        Down(rig, 30_000);
        Assert.Equal([0, 0, 1, 2, 3, 4, 5], rig.SlotsAsked);
        Assert.True(rig.BoxHeld);
        Assert.Equal(0x3F, rig.Telemetry.Snapshot().Box!.Whole);
        Assert.Contains("6 slots, whole", rig.Safety.Status.BlackBoxNote, StringComparison.Ordinal);
        Assert.DoesNotContain(rig.OpenFrames, f => f.Name == "fetch_box"); // 2.4.0 is never asked for all of it at once
    }
}
