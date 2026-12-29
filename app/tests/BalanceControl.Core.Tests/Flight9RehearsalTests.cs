using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 9 on the screen (docs/firmware/FLIGHT-9.md; the owner's order F22, 2026-12-28): open firmware 3.1.2, the sprint without and with a weight on the
/// left side, then curves that roll, circles, turns, and the lab at the end; the app says where each run starts and how the robot pulls.
/// </summary>
public sealed class Flight9RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstThatFindsItsBalance;

    private FlightDayRig Day(IReadOnlyList<TestPattern>? list = null, int version = Version) => new(output, version, list ?? TestPattern.Flight9Day);

    private static void FlyOne(FlightDayRig day, string name)
    {
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.PatternName == name && s.RunElapsed?.TotalSeconds > 1, 400);
        day.Until(() => !day.Safety.Status.IsRunning, 420);
    }

    /// <summary>He hears "switch off", does it, puts the weight on, and switches on.</summary>
    private static void ChangeTheWeight(FlightDayRig day, string says)
    {
        day.Until(() => day.Said[^1] == says, 400);
        day.Robot.PowerOff();
        day.Idle(8000);
        day.Robot.PowerOn();
    }

    [Fact]
    public void The_day_is_the_owners_order_and_every_run_has_its_place()
    {
        Assert.Equal(
            [
                "Flight 9: the sprint, without the weight", "Flight 9: the sprint, with the weight", "Flight 9: curves", "Flight 9: fast curves", "Flight 9: circles, from 45 centimetres",
                "Flight 9: the slalom", "Flight 9: the fast eight", "Flight 9: fast turns on the spot", "Flight 9: spins in a tiny circle", "Flight 9: the lab, which hold",
            ],
            TestPattern.FlightDay.Select(p => p.Name));
        Assert.All(TestPattern.FlightDay, p => Assert.True(p is { CalibratesGyro: false, DropsLink: false, FirstVersion: 312, Approval: TestPattern.FlightApproval } && p.RunLimit == TimeSpan.FromSeconds(420), p.Name));
        Assert.All(TestPattern.FlightDay, p => Assert.Equal(PatternAction.Home, p.Steps.Last(s => s.Action is not PatternAction.Stand and not PatternAction.Radius).Action));
        Assert.Equal(["middle", "middle", "back right", "back right", "back right", "back right", "back right", "middle", "back right", "middle"],
            TestPattern.FlightDay.Select(p => p.Place!.Contains("back right", StringComparison.Ordinal) ? "back right" : "middle"));
        Assert.Equal("Flight 9: curves. Start back right, a hand from the wall.", TestPattern.Flight9Curves.Called);
        using var older = Day(TestPattern.Flight8Day, 311);
        Assert.False(older.Safety.BeginFlight(TestPattern.FlightDay).Success); // nothing older than 3.1.2
    }

    [Theory]
    [InlineData(52, true)]
    [InlineData(95, false)]
    public void After_each_drive_the_pull_is_said_and_after_the_weight_which_was_less(int with, bool keep)
    {
        using var day = Day([TestPattern.Flight9Sprint, TestPattern.Flight9SprintWeight, TestPattern.Flight9FastTurns]);
        day.Begin();
        FlyOne(day, TestPattern.Flight9Sprint.Name);
        Assert.Contains("Flight 9: the sprint, without the weight. Start in the middle.", day.Said[0], StringComparison.Ordinal);
        Assert.Equal(4, day.Said.Count(s => s == "Pull left 8.1."));
        Assert.Contains("Pull left 8.1", day.Safety.Status.FlightText, StringComparison.Ordinal);

        // The weight goes on with the robot switched off, and only once its black box is in; until then nothing is armed.
        ChangeTheWeight(day, "Switch off, put the weight on its left side, switch on.");
        day.Robot.PullTenths = with;
        day.Robot.SetMismatch(4, 0); // and it balances 4 degrees further to the left
        FlyOne(day, TestPattern.Flight9SprintWeight.Name);
        var verdict = day.Said.Single(s => s.Contains("without the weight, ", StringComparison.Ordinal));
        Assert.Contains($"Pull left 8.1 without the weight, pull left {with / 10.0:0.0} with it. {(keep ? "Keep it on." : "Take it off")}", verdict, StringComparison.Ordinal);
        if (!keep)
        {
            ChangeTheWeight(day, "Switch off, take the weight off, switch on.");
            day.Robot.SetMismatch(0, 0);
        }

        FlyOne(day, TestPattern.Flight9FastTurns.Name);
        Assert.Contains("3 of 3 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void End_the_flight_disarms_a_run_that_has_not_started()
    {
        using var day = Day([TestPattern.Flight9Sprint, TestPattern.Flight9Curves]);
        day.Begin();
        FlyOne(day, TestPattern.Flight9Sprint.Name);
        for (var t = 0; t < 120_000 && !day.Safety.Status.IsArmed; t += 25)
        {
            day.Idle(25); // armed for the curves; it lies, he has not stood it up yet
        }

        Assert.True(day.Safety.Status is { IsArmed: true, IsRunning: false });
        Assert.Contains("Start back right, a hand from the wall. Stand it up.", day.Said);
        day.Safety.EndFlight();
        day.Idle(500);
        Assert.False(day.Safety.Status.IsArmed);
        day.Robot.Hold(3, 1); // he stands it up all the same
        day.Idle(15_000);
        Assert.False(day.Robot.State.Started);
        Assert.False(day.Safety.Status.FlightOn);
    }

    [Fact]
    public void A_run_waits_as_long_as_he_likes_until_it_is_stood_up()
    {
        using var day = Day([TestPattern.Flight9Curves]);
        day.Begin();
        for (var minute = 0; minute < 12; minute++)
        {
            day.Idle(60_000);
            Assert.True(day.Safety.Status is { FlightOn: true, IsRunning: false });
        }

        FlyOne(day, TestPattern.Flight9Curves.Name);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void The_whole_day_is_flown_and_each_run_ends_at_home()
    {
        using var day = Day();
        day.Begin();
        foreach (var run in TestPattern.Flight9Day)
        {
            if (run.Before is { } before)
            {
                ChangeTheWeight(day, before);
                day.Robot.PullTenths = 40;
            }

            FlyOne(day, run.Name);
            var (ahead, side, faces) = day.Robot.Place;
            Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{run.Name}: {day.Robot.Place}");
        }

        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("10 of 10 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message == "The lab" || e.Message == "Drive by distance");
    }

    [Fact]
    public void The_words_of_a_pull()
    {
        var note = Assert.IsType<FastNoteFrame>(UnicycleFastData.Decode(UnicycleFastData.Note(7, FastNoteFrame.Pull, 1, 1, 81, -6)));
        Assert.Equal((FastNoteFrame.Pull, 81, -6), (note.What, note.A, note.B));
        Assert.Equal("Pull left 8.1; the law expects pull right 0.6.", note.Words);
        Assert.Equal("No pull", FastNoteFrame.PullWords(0.04));
    }
}
