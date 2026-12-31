using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 5 rehearsed (docs/firmware/history/FLIGHT-5.md): the day's sentence, "Fly the day", the four runs by themselves with firmware 2.9.2, each ending with
/// "come home" and 5 s of standing; then the same day with what can go wrong. The whole Core against the app's simulated robot.
/// </summary>
public sealed class Flight5RehearsalTests(ITestOutputHelper output)
{
    private static readonly TimeSpan BusyPc = TimeSpan.FromMinutes(1);

    private const string Stop = "7962020A0D";

    private static readonly string[] Names = [.. TestPattern.Flight5Day.Select(p => p.Name)];

    private static int Said(FlightDayRig day, string text) => day.Said.Count(s => s == text);

    private static bool Runs(FlightDayRig day, int run, double seconds) =>
        day.Safety.Status is { IsRunning: true } s && s.PatternName == Names[run] && s.RunElapsed?.TotalSeconds > seconds;

    /// <summary>Stands at home, and has stood there without a move for the pattern's last five seconds.</summary>
    private static void AtHome(FlightDayRig day)
    {
        var (ahead, left, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(left) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{day.Robot.Place}");
    }

    [Fact]
    public void The_list_is_the_plans_four_runs()
    {
        Assert.Equal(["Flight 5: turns the same way", "Flight 5: the link", "Flight 5: out and back", "Flight 5: turns the same way, once more"], Names);
        Assert.Equal(TestPattern.Flight4TurnsTheSameWay.Steps, TestPattern.Flight5Day[0].Steps);
        Assert.Equal(TestPattern.Flight4OutAndBack.Steps, TestPattern.Flight5Day[2].Steps);
        Assert.Equal(TestPattern.Flight5Day[0].Steps, TestPattern.Flight5Day[3].Steps);
        var link = TestPattern.Flight5Day[1];
        Assert.Equal([(PatternAction.Stand, 5.0), (PatternAction.Distance, 8.0), (PatternAction.Turn, 5.0), (PatternAction.Home, 5.0)],
            link.Steps.Where(s => s.LinkAway > TimeSpan.Zero).Select(s => (s.Action, s.LinkAway.TotalSeconds)));
        Assert.Equal(1, TestPattern.Flight.Count(p => p.DropsLink)); // in no other pattern
        Assert.Equal(1, TestPattern.Flight5Day.Count(p => p.DropsLink));
        Assert.Contains(link.Steps, s => s.Text == "forward 83 cm (the app drops its link for 8 s)"); // what the page and the journal show
        Assert.All(TestPattern.Flight5Day, p =>
        {
            Assert.Equal(TestPattern.FlightApproval, p.Approval);
            Assert.Equal(PatternAction.Home, p.Steps[^2].Action);
            Assert.Equal((PatternAction.Stand, 6.0), (p.Steps[^1].Action, p.Steps[^1].For.TotalSeconds));
        });
        Assert.All(TestPattern.Flight4Day, p => Assert.Contains(p, TestPattern.Flight)); // flight 4's stay selectable
    }

    [Fact]
    public void The_run_that_drops_the_link_needs_the_days_sentence_and_2_9_1()
    {
        using var older = new FlightDayRig(output, 290, TestPattern.Flight5Day);
        Assert.Contains("needs 2.9.1", older.Safety.BeginFlight(TestPattern.Flight5Day).Message, StringComparison.Ordinal);
        Assert.Contains("2.9.1", older.Safety.SetPattern(TestPattern.Flight5TheLink).Message, StringComparison.Ordinal);
        using var day = new FlightDayRig(output);
        day.Safety.ForgetPatternApprovals();
        Assert.False(day.Safety.BeginFlight(TestPattern.Flight5Day).Success);
        Assert.False(day.Safety.SetPattern(TestPattern.Flight5TheLink).Success);
        Assert.Single(day.Safety.ExtraChecklist);
        Assert.True(day.Safety.ApprovePattern(TestPattern.Flight5Day[0], "I approve the flight day for 2026-12-13").Success);
        Assert.True(day.Safety.BeginFlight(TestPattern.Flight5Day).Success);
        Assert.Contains(day.Safety.ExtraChecklist, p => p.Contains("drops its own link 4 times, for 5 to 8 s", StringComparison.Ordinal) && p.Contains("power switch", StringComparison.Ordinal));
    }

    [Fact]
    public void The_whole_day_is_flown_with_one_arming_by_hand()
    {
        using var day = new FlightDayRig(output);
        day.Begin(fifty: true);
        var began = day.Seconds;
        for (var run = 0; run < Names.Length; run++)
        {
            day.Until(() => Runs(day, run, 1), 300);
            var drops = Said(day, "Link lost. It holds its place.");
            var at = day.Seconds;
            day.Until(() => !day.Safety.Status.IsRunning, 420);
            output.WriteLine($"{Names[run]}: {day.Seconds - at:0} s");
            AtHome(day);
            Assert.Equal(run == 1 ? 4 : 0, Said(day, "Link lost. It holds its place.") - drops);
        }

        Assert.False(day.Safety.Status.FlightOn);
        output.WriteLine($"minutes: {(day.Seconds - began) / 60:0.0}");
        Assert.Contains("4 of 4 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Contains("The flight is flown.", day.Said);
        Assert.Equal(4, Said(day, "Link is back."));
        Assert.Equal(4, day.Journal.Snapshot().Count(e => e.Message == "The app drops its own link"));
        Assert.DoesNotContain(day.Said, s => s.Contains("tape", StringComparison.OrdinalIgnoreCase) || s.Contains("video", StringComparison.OrdinalIgnoreCase));
    }

    /// <summary>The owner's order, 2026-12-27: above 23.8 V run 3 is flown once more after the four.</summary>
    [Theory]
    [InlineData(24.6, 5)]
    [InlineData(23.7, 4)]
    public void Run_3_is_flown_once_more_while_the_battery_is_good(double volts, int runs)
    {
        using var day = new FlightDayRig(output);
        day.Begin(again: true);
        day.Until(() => Runs(day, 3, 1), 1500);
        day.Robot.SetBattery(volts);
        day.Until(() => !day.Safety.Status.FlightOn, 900);
        Assert.Contains($"{runs} of {runs} runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(runs - 4, Said(day, "The battery is good. Flight 5: out and back, once more. Stand it up."));
        Assert.Contains("The flight is flown.", day.Said);
    }

    /// <summary>In the seconds the app stays away nothing at all is sent, and the gaps are as long as the plan says.</summary>
    [Fact]
    public void In_the_run_the_link_nothing_is_sent_while_it_is_down()
    {
        using var day = new FlightDayRig(output, list: [TestPattern.Flight5TheLink]);
        day.Begin();
        var gaps = new List<double>();
        day.Until(() => day.Safety.Status.IsRunning, 60);
        var began = day.Seconds;
        day.Until(() => !day.Safety.Status.IsRunning, 200);
        var frames = day.Frames.Where(f => f.At >= began).Select(f => f.At).ToList();
        for (var i = 1; i < frames.Count; i++)
        {
            if (frames[i] - frames[i - 1] > 2)
            {
                gaps.Add(Math.Round(frames[i] - frames[i - 1]));
            }
        }

        Assert.Equal([5, 8, 5, 5], gaps);
        AtHome(day);
        Assert.InRange(day.Seconds - began, 60, 130);
    }

    /// <summary>A real loss in every run: the run "The link" has it on top of its own four.</summary>
    [Fact]
    public void With_a_loss_of_the_link_in_every_run_every_run_is_whole()
    {
        using var day = new FlightDayRig(output);
        day.Begin();
        for (var run = 0; run < Names.Length; run++)
        {
            day.Until(() => Runs(day, run, 8), 300);
            day.Robot.DropConnection(TimeSpan.FromSeconds(3 + (2 * run)));
            day.Until(() => !day.Safety.Status.IsRunning, 420);
            AtHome(day);
        }

        Assert.Contains("4 of 4 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Equal(8, Said(day, "Link lost. It holds its place."));
        Assert.Equal(8, Said(day, "Link is back."));
    }

    /// <summary>FLIGHT-5.md: if the robot falls in a gap of run 2, the run is over and the flight goes on with run 3.</summary>
    [Fact]
    public void A_fall_in_a_gap_ends_that_run_and_run_3_follows()
    {
        using var day = new FlightDayRig(output);
        day.Begin();
        day.Until(() => Runs(day, 1, 1) && day.Safety.Status.HoldsWithoutLink, 400);
        day.Idle(2000);
        day.Robot.TipOver();
        day.Until(() => !day.Safety.Status.IsRunning, 15);
        Assert.True(day.Safety.Status.FlightOn);
        day.Until(() => Runs(day, 2, 1), 240);
        day.Until(() => !day.Safety.Status.FlightOn, 1200);
        Assert.Contains("3 of 4 runs whole, 1 broke off", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(PatternAction.Stand)]
    [InlineData(PatternAction.Distance)]
    [InlineData(PatternAction.Turn)]
    [InlineData(PatternAction.Home)]
    public void Space_in_a_gap_is_kept_sent_first_and_ends_the_flight_without_waiting_for_the_pause(PatternAction step)
    {
        using var day = new FlightDayRig(output, list: [TestPattern.Flight5TheLink, TestPattern.Flight5OutAndBack]);
        day.Begin();
        var wanted = TestPattern.Flight5TheLink.Steps.Where(s => s.LinkAway > TimeSpan.Zero).TakeWhile(s => s.Action != step).Count() + 1;
        day.Until(() => day.Safety.Status.HoldsWithoutLink && day.Journal.Snapshot().Count(e => e.Message == "The app drops its own link") == wanted, 200);
        day.Idle(1500);
        var pressed = day.Seconds;
        day.Safety.EmergencyStop("Space key", space: true);
        Assert.False(day.Safety.Status.FlightOn);
        // A cut pause goes on in a thread of the pool, outside the played time, and on a build server whose every core plays a flight that thread comes late.
        // How soon the stop goes out is asked below, in played time.
        var waited = System.Diagnostics.Stopwatch.StartNew();
        Assert.True(SpinWait.SpinUntil(() => day.Connection.IsConnected, BusyPc));
        output.WriteLine($"connected again after {waited.Elapsed.TotalSeconds:0.0} s of the PC's time");
        for (var played = 0; played < 1000; played += 25)
        {
            day.Idle(25);
            Thread.Sleep(10); // that thread writes the stop, and needs a turn of its own: played at full speed, the whole second was over before it had one
        }

        Assert.Equal(1, Said(day, "Stop is kept."));
        var first = day.Frames.First(f => f.At > pressed);
        Assert.Equal(Stop, first.Hex);
        Assert.InRange(first.At - pressed, 0, 0.5); // the app's own pause ends with the stop
        Assert.False(day.Robot.State.Started);
        day.Idle(30_000);
        Assert.False(day.Safety.Status.IsArmed);
    }

    [Fact]
    public void Space_between_two_runs_does_not_end_the_flight()
    {
        using var day = new FlightDayRig(output);
        day.Begin();
        day.Until(() => Runs(day, 0, 5), 60);
        day.Until(() => !day.Safety.Status.IsArmed, 300);
        day.Safety.EmergencyStop("Space key", space: true);
        Assert.True(day.Safety.Status.FlightOn);
        day.Until(() => Runs(day, 1, 1), 240);
        Assert.True(day.Safety.Status.FlightDay); // Enter does nothing on the Drive page (StopKeyTests has the key itself)
    }
}
