using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>
/// A lost link in a run of firmware 2.9.1 (docs/firmware/APP-CHANGES.md, row 18; firmware-spec SF-6): the robot holds its place, and the app keeps
/// the run, connects again, sends a kept stop first and goes on from the step it was in. The whole Core against the app's simulated robot.
/// </summary>
public sealed class LostLinkTests(ITestOutputHelper output)
{
    private const string Stop = "7962020A0D";
    private const string Home = "79786400006E0A0D";

    private static readonly TestPattern Next = Pattern("the next run", Stand(8));

    private static PatternStep Stand(double seconds) => new(PatternAction.Stand, TimeSpan.FromSeconds(seconds));

    private static PatternStep Turn(int degrees) => new(PatternAction.Turn, TimeSpan.Zero, degrees * 10);

    private static PatternStep Way(int quarters) => new(PatternAction.Distance, TimeSpan.Zero, quarters);

    private static TestPattern Pattern(string name, params PatternStep[] steps) =>
        new(name, TimeSpan.FromSeconds(420), 3, steps) { Approval = TestPattern.FlightApproval };

    /// <summary>A flight of two runs, in the first of them, a while after the hands let go.</summary>
    private FlightDayRig Flying(int version, double seconds, params PatternStep[] steps)
    {
        var day = new FlightDayRig(output, version, [Pattern("the run", steps), Next]);
        day.Begin();
        day.Until(() => day.Safety.Status.IsRunning && day.Robot.State.Posture != UnicyclePosture.Held && day.Robot.State.Started, 60);
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.RunElapsed?.TotalSeconds >= seconds, 60);
        return day;
    }

    private static int Said(FlightDayRig day, string text) => day.Said.Count(s => s == text);

    private static bool RunOver(FlightDayRig day) => !day.Safety.Status.IsRunning;

    private static void WholeAfterOneGap(FlightDayRig day)
    {
        day.Until(() => RunOver(day), 240);
        Assert.Equal(1, Said(day, "Link lost. It holds its place."));
        Assert.Equal(1, Said(day, "Link is back."));
        Assert.Equal(StoppedBy.App, day.Safety.Status.LastRun?.By);
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "the next run" }, 240); // and the flight goes on
        day.Until(() => !day.Safety.Status.FlightOn, 240);
        Assert.Contains("2 of 2 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void In_a_stand_the_run_goes_on_and_the_gap_is_added_to_its_time()
    {
        using var day = Flying(291, 4, Stand(10));
        var began = day.Seconds;
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => day.Robot.IsHoldingWithoutLink, 2);
        Assert.True(day.Safety.Status is { IsRunning: true, IsArmed: true, FlightOn: true, HoldsWithoutLink: true, StopKept: false });
        day.Until(() => day.Safety.Status.IsConnected, 10);
        Assert.DoesNotContain(day.Frames, f => f.At > began && f.Hex == Stop);
        day.Until(() => Said(day, "Link is back.") == 1, 4);
        Assert.Contains(day.Journal.Snapshot(), e => e.Message == "The link is back: the run goes on" && e.Detail!.Contains("held its place", StringComparison.Ordinal));
        day.Until(() => RunOver(day), 60);
        Assert.InRange(day.Seconds - began, 10.5, 16); // 6 s of the stand were left, and 5 s of gap
        WholeAfterOneGap(day);
    }

    [Fact]
    public void In_a_drive_by_distance_what_is_left_of_it_is_driven()
    {
        using var day = Flying(291, 3, Stand(2), Way(16), Stand(6));
        day.Until(() => day.Robot.Place.Ahead > 0.2, 30);
        day.Robot.DropConnection(TimeSpan.FromSeconds(8));
        day.Until(() => Said(day, "Link is back.") == 1, 20);
        Assert.InRange(day.Robot.Place.Ahead, 0.2, 0.7); // it ended its drive and stands where that left it
        day.Until(() => RunOver(day), 90);
        Assert.InRange(day.Robot.Place.Ahead, 0.74, 0.90);
        var drives = day.Frames.Where(f => f.Hex.StartsWith("797865", StringComparison.Ordinal)).Select(f => f.Hex).ToList();
        Assert.Equal(2, drives.Count);
        Assert.Equal("7978650010750A0D", drives[0]);
        Assert.NotEqual(drives[0], drives[1]);
        WholeAfterOneGap(day);
    }

    [Theory]
    [InlineData(90)]
    [InlineData(-90)]
    [InlineData(360)]
    public void In_a_turn_what_is_left_of_it_is_turned(int degrees)
    {
        using var day = Flying(291, 3, Stand(2), Turn(degrees), Stand(6));
        day.Until(() => Math.Abs(day.Robot.Place.Faces) > 20, 30);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => Said(day, "Link is back.") == 1, 20);
        day.Until(() => RunOver(day), 90);
        var off = Math.IEEERemainder(day.Robot.Place.Faces - degrees, 360);
        Assert.InRange(off, -9, 9); // the app's smallest angle is 15 degrees
        Assert.Contains(day.Journal.Snapshot(), e => e.Message == "The turn the link was lost in");
        WholeAfterOneGap(day);
    }

    [Fact]
    public void As_a_turn_is_asked_for_the_whole_turn_is_asked_for_again()
    {
        using var day = Flying(291, 3, Stand(2), Turn(90), Stand(6));
        day.Until(() => day.Frames.Any(f => f.Hex.StartsWith("797810", StringComparison.Ordinal)), 30);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => RunOver(day), 90);
        Assert.InRange(day.Robot.Place.Faces, 81, 99);
        WholeAfterOneGap(day);
    }

    [Fact]
    public void On_the_way_home_it_is_asked_to_come_home_again()
    {
        using var day = Flying(291, 3, Stand(2), Way(16), Stand(2), new PatternStep(PatternAction.Home, TimeSpan.Zero), Stand(5));
        day.Until(() => day.Robot.IsComingHome, 60);
        day.Idle(1000);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => !day.Robot.IsComingHome, 3);
        Assert.True(day.Robot.State.Started);
        day.Until(() => RunOver(day), 120);
        Assert.Equal(2, day.Frames.Count(f => f.Hex == Home));
        Assert.True(Math.Abs(day.Robot.Place.Ahead) < 0.06 && Math.Abs(day.Robot.Place.Left) < 0.06, $"{day.Robot.Place}");
        WholeAfterOneGap(day);
    }

    [Fact]
    public void A_direction_that_was_held_is_not_sent_again()
    {
        using var day = Flying(291, 3, Stand(2), new PatternStep(PatternAction.Drive, TimeSpan.FromSeconds(4), 1), Stand(4));
        day.Until(() => day.Robot.Place.Ahead > 0.1, 30);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => Said(day, "Link is back.") == 1, 20);
        var place = day.Robot.Place.Ahead;
        day.Until(() => RunOver(day), 60);
        Assert.InRange(day.Robot.Place.Ahead, place - 0.05, place + 0.05);
        WholeAfterOneGap(day);
    }

    [Theory]
    [InlineData(0.3)]
    [InlineData(2.0)]
    public void Within_three_seconds_of_the_hands_it_goes_on_too(double after)
    {
        using var day = Flying(291, 0, Stand(10));
        day.Idle((int)(after * 1000));
        day.Robot.DropConnection(TimeSpan.FromSeconds(6));
        WholeAfterOneGap(day);
    }

    [Fact]
    public void A_gap_too_short_for_the_robot_to_notice_costs_nothing()
    {
        using var day = Flying(291, 3, Stand(10));
        day.Robot.DropConnection(TimeSpan.FromMilliseconds(100));
        day.Until(() => Said(day, "Link is back.") == 1, 5);
        WholeAfterOneGap(day);
    }

    [Fact]
    public void The_link_may_be_lost_again_before_the_run_went_on()
    {
        using var day = Flying(291, 3, Stand(2), Way(16), Stand(6));
        day.Until(() => day.Robot.Place.Ahead > 0.2, 30);
        day.Robot.DropConnection(TimeSpan.FromSeconds(4));
        day.Until(() => day.Safety.Status.IsConnected, 10);
        day.Pass(50);
        day.Robot.DropConnection(TimeSpan.FromSeconds(4));
        day.Until(() => day.Safety.Status.IsConnected && Said(day, "Link is back.") >= 1, 15);
        day.Until(() => RunOver(day), 90);
        Assert.InRange(day.Robot.Place.Ahead, 0.74, 0.90);
        Assert.Equal(StoppedBy.App, day.Safety.Status.LastRun?.By);
    }

    [Fact]
    public void After_seventy_seconds_the_run_is_over_and_the_flight_goes_on()
    {
        using var day = Flying(291, 4, Stand(20));
        var lost = day.Seconds;
        day.Robot.DropConnection(TimeSpan.FromSeconds(70));
        day.Until(() => Said(day, "No link for a minute: the motors go off in three seconds.") == 1, 65);
        Assert.InRange(day.Seconds - lost, 59, 61);
        Assert.True(day.Safety.Status.IsRunning);
        Assert.True(day.Robot.State.Started);
        day.Until(() => RunOver(day), 5);
        Assert.InRange(day.Seconds - lost, 62, 64);
        Assert.False(day.Robot.State.Started);
        Assert.Equal(StoppedBy.Link, day.Safety.Status.LastRun?.By);
        Assert.Contains("63 seconds", day.Safety.Status.LastRun?.Why, StringComparison.Ordinal);
        Assert.True(day.Safety.Status.FlightOn);
        day.Until(() => day.Safety.Status.LastRun?.Firmware is { Length: > 0 }, 60);
        Assert.Contains("63 seconds", day.Safety.Status.LastRun?.Firmware, StringComparison.Ordinal);
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "the next run" }, 240);
        Assert.Contains(day.Journal.Snapshot(), e => e.Message == "Black box stored with the recording");
    }

    [Theory]
    [InlineData("Space key")]
    [InlineData("Esc key")]
    [InlineData("voice, confidence 0.90")]
    [InlineData("STOP button")]
    public void A_stop_in_the_gap_is_kept_said_aloud_and_sent_first(string how)
    {
        using var day = Flying(291, 4, Stand(30));
        day.Robot.DropConnection(TimeSpan.FromSeconds(6));
        day.Idle(3000);
        var pressed = day.Seconds;
        day.Safety.EmergencyStop(how, space: how == "Space key");

        day.Idle(100);
        Assert.Equal(1, Said(day, "Stop is kept."));
        Assert.True(day.Safety.Status.StopKept);
        Assert.Equal("The stop is kept", day.Safety.Status.Alert?.Title);
        Assert.Contains("power switch", day.Safety.Status.Alert?.Message, StringComparison.Ordinal);
        Assert.False(day.Safety.Status.IsRunning);
        Assert.False(day.Safety.Status.IsArmed);
        Assert.True(day.Robot.State.Started); // nothing can reach it yet
        day.Until(() => day.Frames.Any(f => f.At > pressed), 10);
        Assert.Equal(Stop, day.Frames.First(f => f.At > pressed).Hex);
        day.Idle(1000);
        Assert.False(day.Robot.State.Started);
        Assert.False(day.Safety.Status.FlightOn);
        day.Idle(60_000);
        Assert.False(day.Safety.Status.IsArmed); // nothing begins again by itself
    }

    [Fact]
    public void A_fall_in_the_gap_ends_the_run_and_the_flight_goes_on()
    {
        using var day = Flying(291, 4, Stand(30));
        day.Robot.DropConnection(TimeSpan.FromSeconds(6));
        day.Idle(3000);
        day.Robot.TipOver();
        day.Until(() => RunOver(day), 15);
        Assert.Contains("no longer running", day.Safety.Status.LastRun?.Why, StringComparison.Ordinal);
        Assert.Equal(0, Said(day, "Link is back."));
        Assert.Equal(1, day.Said.Count(s => s.StartsWith("The link is back, but the robot no longer runs.", StringComparison.Ordinal)));
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "the next run" }, 240);
    }

    [Fact]
    public void Disconnected_by_hand_in_the_gap_the_run_is_over()
    {
        using var day = Flying(291, 4, Stand(30));
        day.Robot.DropConnection(TimeSpan.FromSeconds(20));
        day.Idle(2000);
        _ = day.Safety.DisconnectAsync();
        day.Idle(500);
        Assert.False(day.Safety.Status.IsRunning);
        Assert.False(day.Safety.Status.IsArmed);
    }

    /// <summary>The link is there, but nothing of the robot arrives for more than a second: closed, made again, and the run goes on.</summary>
    [Fact]
    public void A_silent_link_is_made_again_and_the_run_goes_on()
    {
        using var day = Flying(291, 4, Stand(12));
        day.Robot.PauseTelemetry(TimeSpan.FromSeconds(2.5));
        day.Until(() => Said(day, "Link lost. It holds its place.") == 1, 4);
        WholeAfterOneGap(day);
    }

    [Fact]
    public void Until_290_a_lost_link_is_what_it_was()
    {
        using var day = Flying(290, 4, Stand(30));
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Idle(100);
        Assert.False(day.Safety.Status.IsRunning);
        Assert.Contains("The link dropped. Reconnecting.", day.Said);
        Assert.DoesNotContain(day.Said, s => s.Contains("holds its place", StringComparison.Ordinal));
        day.Idle(2000);
        Assert.False(day.Robot.State.Started);
    }

    [Fact]
    public void Every_frame_after_a_gap_is_one_the_app_has_anyway()
    {
        using var day = Flying(291, 3, Stand(2), Turn(90), Way(16), Stand(1), new PatternStep(PatternAction.Home, TimeSpan.Zero), Stand(5));
        for (var i = 0; i < 6 && day.Safety.Status is { IsRunning: true, PatternName: "the run" }; i++)
        {
            day.Idle(3000);
            day.Robot.DropConnection(TimeSpan.FromSeconds(5));
            day.Idle(9000);
        }

        string[] known = [Stop, "7964FFFF0A0D", "7962080A0D", "7962010A0D", Home];
        Assert.All(day.Frames, f => Assert.True(
            known.Contains(f.Hex) || f.Hex[..6] is "797860" or "797861" or "797810" or "797862" or "797865" || f.Hex.StartsWith("AAAF", StringComparison.Ordinal) || f.Hex.StartsWith("7976C", StringComparison.Ordinal),
            f.Hex));
        day.Until(() => RunOver(day), 200);
        Assert.Equal(StoppedBy.App, day.Safety.Status.LastRun?.By);
    }

    [Theory]
    [InlineData(90, 0, 900)]
    [InlineData(90, 86, 0)]
    [InlineData(90, 84, 0)] // 6 degrees: nearer than 15 would bring it
    [InlineData(90, 50, 450)]
    [InlineData(-90, -30, -450)]
    [InlineData(-90, -75, -150)]
    [InlineData(360, 100, 900)]
    [InlineData(90, 97, 0)]
    [InlineData(90, -4, 900)]
    [InlineData(-180, 0, -900)]
    public void What_is_left_of_a_turn_is_made_of_the_angles_the_app_has(double asked, double made, int piece) =>
        Assert.Equal(piece, SafetyController.TurnPiece(asked, made));

    [Theory]
    [InlineData(16, 0.0, 16)]
    [InlineData(16, 0.40, 8)]
    [InlineData(16, 0.80, 0)]
    [InlineData(-16, -0.40, -8)]
    [InlineData(16, 0.95, 0)]
    [InlineData(16, -0.10, 16)]
    public void What_is_left_of_a_drive_is_whole_quarter_turns(int asked, double metres, int left) =>
        Assert.Equal(left, SafetyController.QuartersLeft(asked, metres));

    [Theory]
    [InlineData(290, 0)]
    [InlineData(291, 1)]
    public void The_checklist_says_once_what_a_lost_link_means(int version, int points)
    {
        using var day = new FlightDayRig(output, version, [Next]);
        Assert.Equal(points, day.Safety.ExtraChecklist.Count(p => p.Contains("Space works again when the link is back, the power switch always", StringComparison.Ordinal)));
    }

    private sealed class Memory(OwedStop? left) : IStopMarker
    {
        public OwedStop? Value { get; private set; } = left;

        public OwedStop? Read() => Value;

        public void Set(OwedStop? owed) => Value = owed;
    }

    /// <summary>The app was closed in a run of 2.9.1: it says that the robot still runs, offers the stop, sends nothing by itself and arms nothing.</summary>
    [Fact]
    public void Started_again_it_says_that_the_robot_still_runs_and_offers_the_stop()
    {
        var left = new OwedStop("JDY-31-T0", UnicycleProfile.Instance.Id, new DateTimeOffset(2026, 12, 13, 0, 59, 40, TimeSpan.Zero), Holds: true);
        using var rig = new UniRig(real: true, marker: new Memory(left));
        rig.Open(291);
        rig.Upright();
        (rig.WheelA, rig.WheelB) = (30, -28);
        rig.Connect();
        rig.Idle(3000);
        Assert.Equal("It is still running", rig.Safety.Status.Alert?.Title);
        Assert.DoesNotContain(rig.Frames, f => f.Name == UniRig.Stop);
        Assert.False(rig.Safety.Status.IsArmed);
        rig.Safety.EmergencyStop("Space key", space: true);
        rig.Idle(300);
        Assert.Contains(rig.Frames, f => f.Name == UniRig.Stop);
    }

    [Fact]
    public void Started_again_with_the_robot_down_the_owed_stop_goes_out_as_ever()
    {
        var left = new OwedStop("JDY-31-T0", UnicycleProfile.Instance.Id, new DateTimeOffset(2026, 12, 13, 0, 50, 0, TimeSpan.Zero), Holds: true);
        using var rig = new UniRig(real: true, marker: new Memory(left));
        rig.Open(291);
        rig.Connect();
        rig.Idle(3000);
        Assert.Contains(rig.Frames, f => f.Name == UniRig.Stop);
        Assert.NotEqual("It is still running", rig.Safety.Status.Alert?.Title);
    }
}
