using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 6 rehearsed (docs/firmware/history/FLIGHT-6.md): the day's sentence, "Fly the day", the gyro's calibration at a wall, the four runs by themselves, the
/// calibration again; then the same day with what can go wrong. The whole Core against the app's simulated robot, whose gyro misses 1.4 % of a turn.
/// </summary>
public sealed class Flight6RehearsalTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithGyroScale;

    private static readonly string[] Names = [.. TestPattern.Flight6Day.Select(p => p.Name)];

    private FlightDayRig Day(int version = Version, IGyroScaleStore? scales = null, IReadOnlyList<TestPattern>? list = null) =>
        new(output, version, list ?? TestPattern.Flight6Day, scales: scales);

    private static bool Runs(FlightDayRig day, int run, double seconds) =>
        day.Safety.Status is { IsRunning: true } s && s.PatternName == Names[run] && s.RunElapsed?.TotalSeconds > seconds;

    private static List<string> Scales(FlightDayRig day) => [.. day.Frames.Where(f => f.Hex.StartsWith("797866", StringComparison.Ordinal)).Select(f => f.Hex)];

    private static void FlyAll(FlightDayRig day)
    {
        for (var run = 0; run < Names.Length; run++)
        {
            day.Until(() => Runs(day, run, 1), 400);
            day.Until(() => !day.Safety.Status.IsRunning, 420);
            var (ahead, left, faces) = day.Robot.Place;
            Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(left) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{Names[run]}: {day.Robot.Place}");
        }
    }

    [Fact]
    public void The_list_is_the_plans_four_runs()
    {
        Assert.Equal(["Flight 6: turns the same way", "Flight 6: out and back", "Flight 6: eighth turns", "Flight 6: half and full turns"], Names);
        Assert.Equal(TestPattern.Flight5TurnsTheSameWay.Steps, TestPattern.Flight6Day[0].Steps);
        Assert.Equal(TestPattern.Flight5OutAndBack.Steps, TestPattern.Flight6Day[1].Steps);
        Assert.Equal(TestPattern.Flight4HalfAndFullTurns.Steps, TestPattern.Flight6Day[3].Steps);
        var eighths = TestPattern.Flight6Day[2].Steps;
        Assert.Equal((PatternAction.Stand, 6.0), (eighths[0].Action, eighths[0].For.TotalSeconds));
        Assert.Equal((PatternAction.Law, 0x11), (eighths[1].Action, eighths[1].Amount));
        Assert.Equal([.. Enumerable.Repeat(450, 8), .. Enumerable.Repeat(-450, 8)], eighths.Skip(2).SkipLast(2).Select(s => s.Amount));
        Assert.All(eighths.Skip(2).SkipLast(2), s => Assert.Equal(PatternAction.Turn, s.Action));
        Assert.All(TestPattern.Flight6Day, p =>
        {
            Assert.Equal(TestPattern.FlightApproval, p.Approval);
            Assert.False(p.DropsLink);
            Assert.True(p.CalibratesGyro);
            Assert.Equal(PatternAction.Home, p.Steps[^2].Action);
            Assert.Equal((PatternAction.Stand, 6.0), (p.Steps[^1].Action, p.Steps[^1].For.TotalSeconds));
        });
        Assert.All(TestPattern.Flight5Day, p => Assert.Contains(p, TestPattern.Flight)); // flight 5's stay selectable
        Assert.DoesNotContain(TestPattern.Flight.Except(TestPattern.Flight6Day), p => p.CalibratesGyro);
    }

    [Fact]
    public void The_whole_day_is_flown_with_one_arming_by_hand_between_two_calibrations()
    {
        var kept = new GyroScaleMemory();
        using var day = Day(scales: kept);
        Assert.Contains("not calibrated yet", day.Safety.Status.GyroScaleText, StringComparison.Ordinal);
        var began = day.Seconds;
        day.Begin(fifty: true);
        Assert.False(day.Safety.Status.IsArmed); // the calibration comes first, with the motors off
        FlyAll(day);
        Assert.True(day.Safety.Status.FlightOn);
        day.Until(() => !day.Safety.Status.FlightOn, 200);
        output.WriteLine($"minutes: {(day.Seconds - began) / 60:0.0}; {day.Safety.Status.FlightText}");
        Assert.Contains("4 of 4 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Contains("They agree. The flight is flown.", day.Said[^1], StringComparison.Ordinal);
        Assert.Equal(2, day.Said.Count(s => s.Contains("The gyro reads 1.4 per cent too little.", StringComparison.Ordinal)));
        day.Idle(2000);

        // Told twice, each time with no run on, and by nothing but a calibration; and the robot has it.
        Assert.Equal(2, Scales(day).Count);
        Assert.InRange(day.Robot.Scale!.Value.Left, 54, 60); // 1.42 % is 57 of 4000
        Assert.Equal(day.Robot.Scale, kept.Read(day.Connection.Link!.Bike));
        var journal = day.Journal.Snapshot();
        Assert.Equal(2, journal.Count(e => e.Message == "The gyro is calibrated"));
        Assert.Single(journal, e => e.Message == "The day's two calibrations agree");
        Assert.Equal(4, journal.Count(e => e.Message == "The robot: the gyro's scale of this run"));
        Assert.DoesNotContain(journal, e => e.Message == "The run flies without its calibration");
        Assert.Contains("The line is clean: 50 readings a second.", string.Join(" ", day.Said), StringComparison.Ordinal);
    }

    /// <summary>The plan's rehearsal with what can go wrong: two turns for three, and Space between two runs.</summary>
    [Fact]
    public void Two_turns_for_three_are_asked_for_again_and_Space_between_runs_ends_nothing()
    {
        using var day = Day();
        day.HandTurns.Enqueue(2);
        day.Begin();
        day.Until(() => day.Said.Any(s => s.StartsWith("That was 2 turns, not three. Again.", StringComparison.Ordinal)), 60);
        Assert.Empty(Scales(day));
        day.Safety.EmergencyStop("Space key", space: true); // in the middle of the calibration: its stop goes out, the calibration goes on
        Assert.True(day.Safety.Status is { FlightOn: true, GyroCalibrating: true });
        day.Until(() => Runs(day, 0, 5), 300);
        Assert.Single(Scales(day));
        day.Until(() => !day.Safety.Status.IsArmed, 300);
        day.Safety.EmergencyStop("Space key", space: true);
        Assert.True(day.Safety.Status.FlightOn);
        day.Until(() => Runs(day, 1, 1), 300);
        day.Safety.EmergencyStop("Space key", space: true); // and in a run it ends both
        Assert.False(day.Safety.Status.FlightOn);
        day.Idle(3000);
        Assert.False(day.Robot.State.Started);
    }

    [Fact]
    public void A_calibration_that_is_refused_three_times_does_not_end_the_day()
    {
        using var day = Day();
        for (var i = 0; i < 3; i++)
        {
            day.HandTurns.Enqueue(2);
        }

        day.Begin();
        FlyAll(day);
        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains(day.Said, s => s.EndsWith("The runs go on without it. Lay it down.", StringComparison.Ordinal));
        Assert.Contains("4 of 4 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.Contains("There is only one calibration of this day.", day.Said[^1], StringComparison.Ordinal);
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message == "The robot: the gyro's scale of this run"); // told nothing, says nothing
        day.Idle(2000);
        Assert.Single(Scales(day)); // the second one's
    }

    [Fact]
    public void Two_calibrations_that_do_not_agree_are_said_to_be_too_far_apart()
    {
        using var day = Day(list: [TestPattern.Flight6EighthTurns]);
        day.Begin();
        day.Until(() => day.Safety.Status.IsRunning, 300);
        day.Robot.GyroMisses = (0.019, 0.019); // warm, say
        day.Until(() => !day.Safety.Status.FlightOn, 600);
        Assert.Contains("0.5 per cent apart. That is too much.", day.Said[^1], StringComparison.Ordinal);
        Assert.Single(day.Journal.Snapshot(), e => e.Message == "The day's two calibrations do not agree");
    }

    [Fact]
    public void The_kept_value_is_told_once_after_each_connection_and_never_without_a_calibration()
    {
        using (var none = Day())
        {
            none.Idle(5000);
            Assert.Empty(Scales(none));
        }

        using var day = Day(scales: new Always(new GyroScale(57, -3)));
        day.Idle(5000);
        Assert.Equal(["79786639FD" + UnicycleFastData.Crc8([0x66, 0x39, 0xFD]).ToString("X2", CultureInfo.InvariantCulture) + "0A0D"], Scales(day));
        day.Robot.DropConnection(TimeSpan.FromSeconds(2));
        day.Until(() => day.Connection.IsConnected && Scales(day).Count == 2, 60);
        day.Idle(5000);
        Assert.Equal(2, Scales(day).Count);
        Assert.Contains("+1.4 %, -0.1 %", day.Safety.Status.GyroScaleText, StringComparison.Ordinal);
    }

    private sealed class Always(GyroScale scale) : IGyroScaleStore
    {
        public GyroScale? Read(BalanceControl.Core.Link.DiscoveredBike robot) => scale;

        public void Keep(BalanceControl.Core.Link.DiscoveredBike robot, GyroScale found)
        {
        }
    }

    /// <summary>The robot was switched off and on in the middle of the day and somehow not told again: said, and the run goes on.</summary>
    [Fact]
    public void A_run_that_begins_without_its_calibration_says_so()
    {
        using var day = Day(scales: new Always(new GyroScale(57, 57)), list: [TestPattern.Flight5TurnsTheSameWay]);
        day.Idle(3000);
        day.Robot.Forgets();
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 8 }, 200);
        Assert.Equal("The run flies without its calibration", day.Safety.Status.Alert?.Title);
        day.Until(() => !day.Safety.Status.IsRunning, 300);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void Before_2_9_3_none_of_it_is_offered()
    {
        using var day = Day(292, new Always(new GyroScale(57, 57)));
        Assert.Null(day.Safety.Status.GyroScaleText);
        Assert.Contains("needs 2.9.3", day.Safety.WhyNoGyroCalibration(), StringComparison.Ordinal);
        Assert.False(day.Safety.CalibrateGyro("button").Success);
        var begun = day.Safety.BeginFlight(TestPattern.Flight6Day);
        Assert.Contains("needs 2.9.3", begun.Message, StringComparison.Ordinal);
        day.Idle(8000);
        Assert.Empty(Scales(day));
        Assert.True(day.Safety.BeginFlight(TestPattern.Flight5Day).Success); // the days before it stay
    }

    [Fact]
    public void The_button_calibrates_without_a_flight_and_nothing_else_is_sent_meanwhile()
    {
        using var day = Day();
        day.Idle(500);
        var before = day.Frames.Count;
        Assert.True(day.Safety.CalibrateGyro("button").Success);
        Assert.False(day.Safety.CalibrateGyro("button").Success);
        Assert.False(day.Safety.Arm(DriveMode.Supervised, confirmed: true).Success); // never both
        day.Until(() => !day.Safety.Status.GyroCalibrating, 120);
        var sent = day.Frames.Skip(before).Select(f => f.Hex).ToList();
        Assert.All(sent, hex => Assert.True(hex is "7978600000C50A0D" or "7964FFFF0A0D", hex)); // the fast data's own two, as in the link's test
        day.Idle(1000);
        Assert.Single(Scales(day));
        Assert.False(day.Safety.Status.FlightOn);
        Assert.False(day.Safety.Status.IsArmed);
    }

    [Fact]
    public void Space_ends_a_calibration_begun_with_the_button()
    {
        using var day = Day();
        Assert.True(day.Safety.CalibrateGyro("button").Success);
        day.Until(() => day.Robot.IsTurnedByHand, 60);
        day.Safety.EmergencyStop("Space key", space: true);
        Assert.False(day.Safety.Status.GyroCalibrating);
        day.Idle(5000);
        Assert.Empty(Scales(day));
    }

    [Fact]
    public void A_lost_link_in_the_calibration_begins_it_again()
    {
        using var day = Day(list: [TestPattern.Flight6EighthTurns]);
        day.Begin();
        day.Until(() => day.Robot.IsTurnedByHand, 60);
        day.Robot.DropConnection(TimeSpan.FromSeconds(4));
        day.Until(() => day.Safety.Status.IsRunning, 400);
        Assert.Single(Scales(day));
        day.Until(() => !day.Safety.Status.FlightOn, 600);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void The_frame_is_made_only_for_a_robot_that_is_not_armed_and_never_with_minus_128()
    {
        var command = DriveCommand.Scale(new GyroScale(80, -40));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(UnicycleProfile.Instance, command, open: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(UnicycleProfile.Instance, command, motorsOff: true));
        Assert.Equal("797866" + "50D8", FrameEncoder.Encode(UnicycleProfile.Instance, command, open: true, motorsOff: true).Hex[..10]); // the example of PR-26
        foreach (var refused in new[] { new GyroScale(-128, 0), new GyroScale(0, -128), new GyroScale(128, 0) })
        {
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(UnicycleProfile.Instance, DriveCommand.Scale(refused), open: true, motorsOff: true));
        }

        foreach (var left in Enumerable.Range(-128, 256))
        {
            byte[] body = [0x66, (byte)left, 0x05];
            byte[] frame = [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D];
            Assert.Equal(left == -128, UnicycleFrameCodec.ForbiddenReason(frame) is not null);
            frame[5] ^= 1;
            Assert.NotNull(UnicycleFrameCodec.ForbiddenReason(frame));
        }
    }
}
