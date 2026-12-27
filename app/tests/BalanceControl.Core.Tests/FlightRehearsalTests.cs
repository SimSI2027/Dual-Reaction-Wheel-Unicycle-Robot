using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The whole flight day as it is flown (docs/firmware/FLIGHT-4.md): the five real patterns, the whole Core and the app's simulated robot with
/// firmware 2.9.0, from the first arming to "The flight is flown.", with a run that breaks off, a slot that breaks off, a link that drops and one
/// that does not carry 50 readings a second.
/// </summary>
public sealed class FlightRehearsalTests(ITestOutputHelper output)
{
    private static readonly string Run1 = TestPattern.Flight4Day[0].Name, Run2 = TestPattern.Flight4Day[1].Name, Run3 = TestPattern.Flight4Day[2].Name, Run5 = TestPattern.Flight4Day[4].Name;

    /// <summary>The owner's decision F9: between two runs, with the robot not armed, Space sends a stop and the flight stays; armed, it ends the run and the flight.</summary>
    [Fact]
    public void Space_between_two_runs_does_not_end_the_flight_and_space_while_armed_does()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 5 }, 60);
        day.Robot.TipOver();
        day.Until(() => !day.Safety.Status.IsArmed, 10);
        day.Safety.EmergencyStop("Space key", space: true);
        Assert.True(day.Safety.Status.FlightOn);
        Assert.Contains(day.Journal.Snapshot(), e => e.Message == "The flight stays");
        day.Until(() => day.Safety.Status.IsArmed, 120); // it arms again by itself, as if nothing had been pressed
        day.Safety.EmergencyStop("Space key", space: true);
        Assert.False(day.Safety.Status.FlightOn);
        Assert.False(day.Safety.Status.IsArmed);
        Assert.Contains("stopped (Space key)", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    /// <summary>The owner's decision F9: any other stop ends the flight between runs too.</summary>
    [Fact]
    public void Esc_between_two_runs_ends_the_flight()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 5 }, 60);
        day.Robot.TipOver();
        day.Until(() => !day.Safety.Status.IsArmed, 10);
        day.Safety.EmergencyStop("Esc key");
        Assert.False(day.Safety.Status.FlightOn);
    }

    /// <summary>The owner's decision F9: "Fly the day" says why it cannot start, on the screen and aloud.</summary>
    [Fact]
    public void Fly_the_day_says_why_it_cannot_start()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        Assert.True(day.Safety.Status.FlightDay); // the sentence was typed today: Enter does nothing on the Drive page
        Assert.True(day.Safety.Arm(DriveMode.Supervised, confirmed: true).Success); // armed by hand, outside a flight (flight 2)
        var refused = day.Safety.BeginFlight(TestPattern.Flight4Day);
        Assert.False(refused.Success);
        Assert.Contains("armed for a run by hand", refused.Message, StringComparison.Ordinal);
        Assert.Contains(refused.Message, day.Said);
        day.Safety.Disarm();
        day.Pass(1000);

        Assert.True(day.Safety.SetSupervised(false).Success);
        Assert.Contains("supervised verification is off", day.Safety.BeginFlight(TestPattern.Flight4Day).Message, StringComparison.Ordinal);
        Assert.True(day.Safety.SetSupervised(true, confirmed: true).Success);

        day.Safety.ForgetPatternApprovals();
        Assert.False(day.Safety.Status.FlightDay);
        Assert.Contains("I approve the flight day for 2026-12-13", day.Safety.BeginFlight(TestPattern.Flight4Day).Message, StringComparison.Ordinal);
    }

    /// <summary>The button "Come home" (the owner's order F9): in a run driven by hand, from wherever it stands.</summary>
    [Fact]
    public void Come_home_brings_it_back_from_a_drive_by_hand()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        Assert.False(day.Safety.ComeHome("test").Success); // not in a run
        Assert.True(day.Safety.SetRunLimit(TimeSpan.FromSeconds(120)));
        Assert.True(day.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        day.Idle(2000); // seen lying since it was armed
        day.Robot.Hold(3.0 + 1.5, 1.0 - 2.0);
        day.Idle(2500);
        day.Safety.RequestStart("test");
        for (var t = 0; t < 12_000 && !day.Robot.State.Started; t += 25)
        {
            day.Idle(25);
        }

        day.Idle(200);
        day.Robot.Release();
        day.Idle(4000);

        Assert.True(day.Safety.Status.IsRunning, day.Safety.Status.LastRun?.Why);
        for (var t = 0; t < 5000; t += 25)
        {
            day.Safety.ReportInput(new DriveIntent(1, 0)); // forward for 5 s
            day.Pass(25);
        }

        for (var t = 0; t < 3000; t += 25)
        {
            day.Safety.ReportInput(DriveIntent.None);
            day.Pass(25);
        }

        Assert.True(day.Robot.Place.Ahead > 0.3, $"{day.Robot.Place}");
        Assert.True(day.Telemetry.Snapshot().Home?.Away > 0.3); // the robot tells where it stands from home
        Assert.Contains("m from home", day.Safety.Status.HomeText, StringComparison.Ordinal);
        Assert.True(day.Safety.Status.CanComeHome);
        var asked = day.Safety.ComeHome("test");
        Assert.True(asked.Success, asked.Message);
        Assert.False(day.Safety.ComeHome("test").Success); // already on its way
        for (var t = 0; t < 60_000 && (day.Safety.Status.ComingHome || t < 2000); t += 25)
        {
            day.Safety.ReportInput(DriveIntent.None);
            day.Pass(25);
        }

        Assert.False(day.Safety.Status.ComingHome);
        Assert.StartsWith("Home: ", day.Safety.Status.HomeText, StringComparison.Ordinal);
        Assert.True(Math.Abs(day.Robot.Place.Ahead) < 0.05 && Math.Abs(day.Robot.Place.Left) < 0.05 && Math.Abs(day.Robot.Place.Faces) < 1, $"{day.Robot.Place}");
        Assert.Equal(1, day.HomeFrames);
        Assert.True(day.Safety.Status.IsRunning);

        // A direction ends it at once: the robot is his.
        for (var t = 0; t < 3000; t += 25)
        {
            day.Safety.ReportInput(new DriveIntent(1, 0));
            day.Pass(25);
        }

        for (var t = 0; t < 2000; t += 25)
        {
            day.Safety.ReportInput(DriveIntent.None);
            day.Pass(25);
        }

        Assert.True(day.Safety.ComeHome("test").Success);
        for (var t = 0; t < 1500; t += 25)
        {
            day.Safety.ReportInput(DriveIntent.None);
            day.Pass(25);
        }

        Assert.True(day.Robot.IsComingHome);
        for (var t = 0; t < 1000; t += 25)
        {
            day.Safety.ReportInput(new DriveIntent(-1, 0));
            day.Pass(25);
        }

        Assert.False(day.Robot.IsComingHome);
        Assert.False(day.Safety.Status.ComingHome);
        Assert.True(day.Safety.Status.IsRunning);
    }

    [Fact]
    public void The_whole_day_is_flown_with_one_arming_by_hand()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin(again: true, fifty: true); // as "Fly the day" begins it
        Assert.Contains("I test the link for one minute. Leave it lying, hands off.", day.Said);
        var began = day.Seconds;
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 8 } && day.Safety.Status.PatternName == Run5, 40 * 60);
        Assert.Equal(50, day.Robot.FastDataRate);
        day.Robot.SetBattery(24.2);
        day.Until(() => !day.Safety.Status.FlightOn, 40 * 60);
        output.WriteLine($"minutes: {(day.Seconds - began) / 60:0.0}");
        Assert.Contains("The line is clean: 50 readings a second. Flight 4: out and back. Stand it up and let go.", day.Said);
        Assert.Contains("Whole. Next: Flight 4: turns the same way.", day.Said);
        Assert.Contains("Whole. The list is flown. I look at the battery.", day.Said);
        Assert.Contains("The battery is good. Flight 4: turns the same way, once more. Stand it up.", day.Said);
        Assert.Contains("The flight is flown.", day.Said);
        Assert.DoesNotContain(day.Said, s => s.Contains("tape", StringComparison.OrdinalIgnoreCase)); // the owner, on flight 4: there is no tape
        Assert.Contains("6 of 6 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message.StartsWith("Laws chosen: not confirmed", StringComparison.Ordinal) || e.Message.StartsWith("Fast data: switched off", StringComparison.Ordinal));
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message.StartsWith("Fast data: down", StringComparison.Ordinal) || e.Message == "Drive by distance");
        Assert.Equal(6, day.Journal.Snapshot().Count(e => e.Message == "Black box stored with the recording") + (day.Robot.HasBox ? 1 : 0));

        // Two runs of six laps, two legs each; four times to the wall; every frame sent once and taken. 12 + 16 + 12 + 8 turns, and run 2's 16 again.
        Assert.Equal((24, 4, 64), (day.LapFrames, day.WallFrames, day.TurnFrames));

        // Every run ended with "come home": asked once, taken, and the robot said that it stands at home; the wall's run comes home four times.
        Assert.Equal(9, day.HomeFrames);
        Assert.Equal(9, day.Journal.Snapshot().Count(e => e.Message == "Come home" && e.Detail!.StartsWith("Home: ", StringComparison.Ordinal)));
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message == "Come home" && e.Severity >= EventSeverity.Warning);
    }

    [Fact]
    public void A_broken_run_a_broken_slot_and_a_dropped_link_do_not_stop_the_day()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 20 }, 60);
        day.Robot.BoxBreaksAfter = 90;
        day.Robot.TipOver(); // run 1 breaks off, and is not flown again
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 22 }, 180);
        Assert.Contains("That run broke off. Next: Flight 4: turns the same way.", day.Said);
        Assert.Equal(Run2, day.Safety.Status.PatternName);
        day.Robot.DropConnection(TimeSpan.FromSeconds(45)); // in run 2, and for longer than the app's usual patience of 30 s
        day.Until(() => day.Safety.Status is { IsRunning: true }, 240);
        Assert.Equal(Run3, day.Safety.Status.PatternName);
        Assert.Contains(day.Said, s => s.StartsWith("The link is back.", StringComparison.Ordinal));
        day.Until(() => !day.Safety.Status.FlightOn, 40 * 60);
        Assert.Contains("3 of 5 runs whole, 2 broke off", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(23.0)]
    [InlineData(23.7)]
    public void An_empty_battery_is_asked_for_aloud_and_changed_and_a_weak_one_flies_nothing_more(double volts)
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin(again: true);
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 20 } && day.Safety.Status.PatternName == Run2, 500);
        day.Robot.SetBattery(22.95);
        day.Until(() => day.Said.Any(s => s.StartsWith("The battery is low.", StringComparison.Ordinal)), 500);
        Assert.False(day.Safety.Status.IsArmed);
        day.Robot.PowerOff();
        for (var i = 0; i < 40 * 40; i++)
        {
            day.Look();
        }

        day.Robot.SetBattery(25.0);
        day.Robot.PowerOn();
        day.Until(() => day.Safety.Status is { IsRunning: true } && day.Safety.Status.PatternName == Run3, 120);
        day.Until(() => day.Safety.Status is { IsRunning: true } && day.Safety.Status.PatternName == Run5, 1200);
        day.Robot.SetBattery(volts);
        day.Until(() => !day.Safety.Status.FlightOn, 600);
        Assert.Contains(volts < 23.1 ? "The flight is flown. The battery is used up." : "The flight is flown.", day.Said); // the owner: run 2 again only above 23.8 V
        Assert.Equal(1, day.Said.Count(s => s.StartsWith("The battery is low.", StringComparison.Ordinal)));
        Assert.Contains(volts < 23.1 ? "5 of 6 runs whole" : "5 of 5 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.False(day.Safety.Status.IsArmed);
    }

    /// <summary>The owner's order for flight 4: 60 s at 50 a second, lying, before the first run; not clean: 25, and it stays 25 for the whole flight.</summary>
    [Theory]
    [InlineData("small radio")]
    [InlineData("lost frames")]
    [InlineData("picked up")]
    public void A_link_that_does_not_carry_50_flies_at_25(string what)
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Transport.Faults.RadioCarries = what == "small radio" ? 800 : 0;
        day.Robot.FastDataDropEvery = what == "lost frames" ? 40 : 0; // 2.5 in 100: a run would go on with it, the check asks for better
        day.Begin(fifty: true);
        if (what == "picked up")
        {
            day.Idle(20_000);
            Assert.StartsWith("The link is tested", day.Safety.Status.StartGate, StringComparison.Ordinal);
            day.Robot.Hold(3.0 + 1.5, 1.0 - 2.0);
        }

        day.Until(() => day.Said.Contains("25 readings a second. Flight 4: out and back. Stand it up and let go."), 90);
        day.Robot.FastDataDropEvery = 0;
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 20 }, 60);
        Assert.Equal(25, day.Robot.FastDataRate);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 20 } && day.Safety.Status.PatternName == Run2, 240);
        Assert.Equal(25, day.Robot.FastDataRate); // over a new connection too
        Assert.Equal(1, day.Said.Count(s => s.Contains("I test the link", StringComparison.Ordinal)));
    }

    /// <summary>The link gets worse in a run: the app goes down to 25 by itself, also in the middle of a full turn, and every run goes on to its end.</summary>
    [Fact]
    public void A_link_that_gets_worse_in_a_run_costs_no_run()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin(fifty: true);
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 30 }, 180);
        Assert.Equal(50, day.Robot.FastDataRate);
        day.Transport.Faults.RadioCarries = 800; // from now on a radio that carries 25 a second and no more
        day.Until(() => day.Robot.FastDataRate == 25, 30);
        Assert.True(day.Safety.Status.IsRunning);
        day.Until(() => !day.Safety.Status.FlightOn, 40 * 60);
        Assert.Contains("5 of 5 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(1, day.Journal.Snapshot().Count(e => e.Message == "Fast data: down to 25 a second"));
    }

    [Fact]
    public void A_link_that_drops_in_the_line_check_is_checked_again()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin(fifty: true);
        day.Idle(20_000);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 5 }, 200);
        Assert.Equal(2, day.Said.Count(s => s.Contains("I test the link", StringComparison.Ordinal)));
        Assert.Equal(50, day.Robot.FastDataRate);
        Assert.Equal(Run1, day.Safety.Status.PatternName);
    }

    [Fact]
    public void A_flight_that_waits_says_what_for()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 5 }, 60);
        day.Robot.TipOver();
        day.Until(() => !day.Safety.Status.IsRunning, 10);
        day.Robot.Hold(20, -30); // he picked it up before anything was fetched
        day.Until(() => day.Said.Contains("Lay it down."), 60);
        day.Robot.LayDown();
        day.Until(() => day.Safety.Status.IsArmed, 90);
    }

    [Fact]
    public void Links_that_drop_while_it_is_armed_and_while_the_black_box_comes_cost_no_run()
    {
        using var day = new FlightDayRig(output, 290, TestPattern.Flight4Day);
        day.Begin();
        day.Robot.DropConnection(TimeSpan.FromSeconds(5)); // armed, still lying
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 15 }, 180);
        Assert.Contains(day.Said, s => s.StartsWith("The link is back.", StringComparison.Ordinal));
        day.Until(() => !day.Safety.Status.IsRunning, 500);
        day.Until(() => day.Safety.Status.BlackBoxNote?.StartsWith("Fetching", StringComparison.Ordinal) == true, 30);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => day.Safety.Status is { IsRunning: true } && day.Safety.Status.PatternName == Run2, 180);
        Assert.False(day.Robot.HasBox && day.Journal.Snapshot().All(e => e.Message != "Black box stored with the recording")); // it was fetched all the same
    }
}
