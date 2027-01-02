using System.Text;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>The simulated unicycle on its own, and the whole Core against it.</summary>
public sealed class SimulatedUnicycleTests
{
    private static readonly byte[] StartKey = [0x79, 0x62, 0x01, 0x0A, 0x0D];
    private static readonly byte[] StopKey = [0x79, 0x62, 0x02, 0x0A, 0x0D];
    private static readonly byte[] Released = [0x79, 0x64, 0xFF, 0xFF, 0x0A, 0x0D];

    /// <summary>The simulator and the real Core, wired as in the app.</summary>
    private sealed class World : IDisposable
    {
        public World(bool quiet = true)
        {
            Transport = new SimulatedTransport(Time, new SimulatorOptions
            {
                Quiet = quiet, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.Zero, Unicycle = true,
            });
            Telemetry = new TelemetryMonitor(Time);
            Journal = new EventJournal(Time);
            Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time);
            Point = new BalancePointCheck(Telemetry);
            Safety = new SafetyController(Connection, Telemetry, Journal, new RecordingKeepAwake(), Time, balancePoint: Point);
            Health = new BalanceHealthMonitor(Telemetry, Time, Journal);
        }

        public FakeTimeProvider Time { get; } = new(new DateTimeOffset(2026, 12, 13, 2, 0, 0, TimeSpan.Zero));

        public SimulatedTransport Transport { get; }

        public SimulatedUnicycle Robot => Transport.Unicycle!;

        public TelemetryMonitor Telemetry { get; }

        public EventJournal Journal { get; }

        public ConnectionManager Connection { get; }

        public BalancePointCheck Point { get; }

        public SafetyController Safety { get; }

        public BalanceHealthMonitor Health { get; }

        public void Advance(int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 5)
            {
                Time.Advance(TimeSpan.FromMilliseconds(5));
            }
        }

        public void Hold(DriveIntent intent, int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 25)
            {
                Safety.ReportInput(intent);
                Advance(25);
            }
        }

        /// <summary>Another program on the board; it takes a moment to start.</summary>
        public void Board(int version, bool trial = false)
        {
            Robot.SetFirmware(version, trial);
            Advance(1500);
        }

        public void Connect()
        {
            var found = Connection.ScanAsync().GetAwaiter().GetResult();
            Assert.True(Connection.ConnectAsync(found.Single(d => d.Profile is UnicycleProfile)).GetAwaiter().GetResult());
            Advance(1000);
            for (var i = 0; i < 100 && Safety.Status.Gains is GainsState.Waiting or GainsState.Working; i++)
            {
                Advance(100); // lying still, it gets the approved settings first
            }
        }

        public void Disconnect() => Assert.True(Safety.DisconnectAsync().GetAwaiter().GetResult());

        public void Measure()
        {
            for (var i = 0; i < BalancePointCheck.Needed; i++)
            {
                Robot.HoldAtBalancePoint();
                Advance(10500);
                Assert.Null(Point.Record());
            }
        }

        /// <summary>Through the whole procedure up to a running, released robot.</summary>
        public void Run(int limitSeconds = 30, TestPattern? pattern = null)
        {
            Connect();
            Measure();
            Assert.True(Safety.SetSupervised(true, confirmed: true).Success);
            Assert.True(pattern is null ? Safety.SetRunLimit(TimeSpan.FromSeconds(limitSeconds)) : Safety.SetPattern(pattern).Success);
            Robot.HoldAtZeros();
            Advance(400);
            var armed = Safety.Arm(DriveMode.Supervised, confirmed: true);
            Assert.True(armed.Success, armed.Message);
            Hold(DriveIntent.None, 1500);
            Safety.RequestStart("test");
            Hold(DriveIntent.None, 100);
            Assert.True(Safety.Status.IsRunning, Safety.Status.PauseNote);
            Robot.Release();
        }

        public void Dispose()
        {
            Safety.Dispose();
            Health.Dispose();
            Transport.Dispose();
        }

        private sealed class Provider(IBikeTransport transport) : ITransportProvider
        {
            public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
        }
    }

    // ---- the test pattern, played by the app on the simulated robot, and recorded ------------------------

    private sealed class TextStore : IRecordingStore
    {
        public StringWriter Text { get; } = new();

        public TextWriter Open(DateTimeOffset began, bool demo) => Text;

        public void Finished(DateTimeOffset began)
        {
        }

        public List<RecordedLine> Lines() => [.. RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(Text.ToString())))];
    }

    private static SessionRecorder Record(World w, TextStore store) => new(w.Telemetry, w.Connection, w.Safety, w.Journal, w.Time, store,
        new RecorderOptions { Program = "test", Enabled = () => true, Demo = () => true, Settings = () => new Dictionary<string, object>(), People = [] });

    /// <summary>BC_PATTERN_RECORDING names a file to keep the recording in (the proof in docs/firmware/history/S23-LOG.md).</summary>
    [Fact]
    public void The_test_pattern_plays_on_the_simulated_robot_and_is_recorded()
    {
        using var w = new World();
        var store = new TextStore();
        using (var recorder = Record(w, store))
        {
            w.Board(202);
            w.Safety.SetOpenFirmware(true);
            w.Run(pattern: TestPattern.BenchDay6);
            var seen = new HashSet<string?>();
            for (var i = 0; i < 420 && w.Safety.Status.IsRunning; i++)
            {
                seen.Add(w.Safety.Status.PatternText);
                w.Hold(DriveIntent.None, 1000);
            }

            w.Advance(2000);
            var status = w.Safety.Status;
            Assert.Equal("The test pattern was played to its end.", status.LastRun!.Why);
            Assert.InRange(status.LastRun.Ran.TotalSeconds, 90, 400);
            Assert.True(status.StopConfirmed);
            Assert.True(seen.Count >= TestPattern.BenchDay6.Steps.Count - 2, string.Join(" | ", seen)); // it says where it is
            w.Disconnect();
            w.Advance(1000);
        }

        if (Environment.GetEnvironmentVariable("BC_PATTERN_RECORDING") is { Length: > 0 } path)
        {
            File.WriteAllText(path, store.Text.ToString());
        }

        var lines = store.Lines();
        var steps = lines.Where(l => l.Kind == "event" && l.Text("msg")!.StartsWith("Test pattern: step", StringComparison.Ordinal)).ToList();
        Assert.Equal(TestPattern.BenchDay6.Steps.Count, steps.Count);
        var sent = lines.Where(l => l.Kind == "tx").Select(l => l.Text("name")!).ToList();
        const string left = "7978100384080A0D", right = "797810FC7C390A0D"; // by 90°
        Assert.Equal([left, right, left, left, left, left], lines.Where(l => l.Kind == "tx" && l.Text("name") == "turn_by").Select(l => l.Text("hex")));
        Assert.Contains("forward", sent);
        Assert.Contains("back", sent);
        Assert.Equal(1, sent.Count(n => n == "start"));
        Assert.Equal(lines.Count(l => l.Kind == "tx"), lines.Count(l => l.Kind == "ack" && l.Flag("ok") == true));
        Assert.DoesNotContain(lines, l => l.Kind == "input"); // no key was held at any time
        Assert.Equal("disconnected", lines[^1].Text("why"));

        // Its export says what moved the robot, although no key was held: else the whole run would read as standing.
        var folder = Directory.CreateTempSubdirectory("pattern-export").FullName;
        try
        {
            var recording = Path.Combine(folder, "20260102-030405-app.jsonl");
            File.WriteAllText(recording, store.Text.ToString());
            var result = new RecordingExport(new Sanitiser()).Write(recording, null, folder);
            Assert.True(result.Success, result.Message);
            var row = Assert.Single(File.ReadAllLines(Path.Combine(result.Folder!, "runs", "index.csv")).Skip(1));
            var moves = TestPattern.BenchDay6.Steps.Where(s => s.Action != PatternAction.Stand).Select(s => s.Text).ToList();
            Assert.Equal(moves.Count, row.Split("(test pattern)").Length - 1);
            Assert.All(moves, m => Assert.Contains(m, row, StringComparison.Ordinal));
            Assert.DoesNotContain("stand", row, StringComparison.Ordinal);
        }
        finally
        {
            Directory.Delete(folder, recursive: true);
        }
    }

    [Theory]
    [InlineData(10_400)] // driving
    [InlineData(25_000)] // turning
    [InlineData(4_000)]
    public void Space_ends_the_pattern_on_the_simulated_robot(int after)
    {
        using var w = new World();
        w.Board(202);
        w.Safety.SetOpenFirmware(true);
        w.Run(pattern: TestPattern.BenchDay6);
        w.Hold(DriveIntent.None, after);
        Assert.True(w.Safety.Status.PatternPlaying);
        w.Safety.EmergencyStop("Space");
        w.Advance(250);
        Assert.False(w.Robot.State.Started);
        var frames = w.Robot.ReceivedFrames.Count;
        w.Hold(DriveIntent.None, 10_000);
        Assert.False(w.Robot.State.Started);
        Assert.All(w.Robot.ReceivedFrames.Skip(frames), f => Assert.Contains(f, new[] { "79 62 02 0A 0D", "79 64 FF FF 0A 0D", "79 62 08 0A 0D", "79 78 60 00 00" }.Append(f.StartsWith("79 78 6", StringComparison.Ordinal) ? f : "")));
    }

    /// <summary>
    /// A whole test pattern without the USB cable, on the simulated robot with a firmware that has the fast data: 50 frames a second
    /// from arming to the end, none lost, and the heading through the pattern's turns, which the status line never carried.
    /// </summary>
    [Theory]
    [InlineData(204, true, 50, 50)]
    [InlineData(204, true, 25, 25)]
    [InlineData(220, true, 25, 25)] // as the app asks unless told otherwise (F6)
    [InlineData(220, true, 50, 50)]
    [InlineData(204, false, 50, 0)]
    [InlineData(203, true, 50, 0)]
    public void The_pattern_is_played_with_the_fast_data_and_its_heading(int version, bool wanted, int most, int rate)
    {
        using var w = new World();
        w.Board(version);
        w.Safety.SetOpenFirmware(true);
        Assert.True(w.Safety.SetFastData(wanted));
        Assert.True(w.Safety.SetFastDataMost(most));
        var frames = new List<FastDataFrame>();
        w.Telemetry.PacketDecoded += (_, p) =>
        {
            if (p is FastDataFrame frame)
            {
                frames.Add(frame);
            }
        };
        w.Run(pattern: TestPattern.BenchDay6);
        w.Hold(DriveIntent.None, 2000);
        Assert.Equal(rate, w.Robot.FastDataRate);
        Assert.Equal(rate == 0 ? null : rate, w.Telemetry.Snapshot().FastData?.PerSecond);
        Assert.Equal(rate != 0, w.Telemetry.Snapshot().Heading is not null);
        for (var i = 0; i < 4000 && w.Safety.Status.IsRunning; i++)
        {
            w.Hold(DriveIntent.None, 100);
        }

        Assert.Contains("The whole pattern was played", w.Safety.Status.PatternText, StringComparison.Ordinal);
        Assert.False(w.Robot.State.Started);
        if (rate == 0)
        {
            Assert.Empty(frames);
            return;
        }

        var running = frames.Where(f => f.PwmA != 0 || f.PwmB != 0).ToList();
        // The rate that needs a second pair comes after the other one: 25 a second on a firmware before 2.2.0, 50 from it on.
        running = running.SkipWhile(f => f.Every != 200 / rate).ToList();

        Assert.InRange(running.Count, rate * 120, rate * 200); // the pattern takes about three minutes
        Assert.Equal(0, frames.Sum(f => f.Lost));
        Assert.All(running.Zip(running.Skip(1)), pair => Assert.Equal(200 / rate, pair.Second.Tick!.Value - pair.First.Tick!.Value));
        var headings = running.Select(f => f.Heading!.Value).ToList();
        Assert.InRange(headings[^1] - headings[0], 350, 370); // left, right and four times left by 90 degrees
        Assert.InRange(headings.Max() - headings.Min(), 350, 380);
        Assert.Null(w.Safety.Status.Alert is { Title: "Fast data" } alert ? alert.Message : null);
    }

    // ---- the open firmware 2.0.0 on the simulated board -----------------------------------------------

    [Fact]
    public void An_open_firmware_shows_its_flags_and_its_belt_and_takes_a_value_until_switched_off()
    {
        using var w = new World();
        w.Board(200);
        w.Safety.SetOpenFirmware(true);
        w.Connect();
        var firmware = w.Safety.Status.Firmware!;
        Assert.Equal(("Open firmware 2.0.0", BeltSettings.BuiltIn, 2), (firmware.Name, firmware.Belt, firmware.AllFlags));
        Assert.Null(w.Safety.WhyNoBelt());

        Assert.True(w.Safety.RequestBelt(BeltValue.Slack, 60, "test").Success);
        w.Advance(8000);
        Assert.Equal(new BeltSettings(60, 380), w.Safety.Status.Firmware!.Belt);
        Assert.Contains(w.Journal.Snapshot(), e => e.Message == "Drive belt value read back");

        w.Robot.PowerOff();
        w.Robot.PowerOn();
        w.Advance(20000);
        Assert.Equal(BeltSettings.BuiltIn, w.Safety.Status.Firmware!.Belt);
    }

    [Fact]
    public void It_turns_by_an_angle_and_says_when_it_is_done()
    {
        using var w = new World();
        w.Board(200);
        w.Safety.SetOpenFirmware(true);
        w.Run();
        w.Hold(DriveIntent.None, 3000);
        Assert.True(w.Safety.Status.IsRunning, w.Safety.Status.PauseNote);
        Assert.Null(w.Safety.WhyNoTurn(450));
        Assert.True(w.Safety.RequestTurn(450, "test").Success);
        w.Hold(DriveIntent.None, 3000);
        Assert.True(w.Safety.Status.Turning);
        Assert.InRange(w.Robot.State.FlywheelA, -50, -30); // it turns left, below the limits of a turn
        w.Hold(DriveIntent.None, 7000);
        Assert.False(w.Safety.Status.Turning);
        Assert.StartsWith("The turn is over", w.Safety.Status.TurnNote, StringComparison.Ordinal);
        Assert.True(w.Safety.Status.IsRunning);

        // A held direction is repeated often enough for a firmware that lets it go after 0.6 s.
        for (var i = 0; i < 12; i++)
        {
            w.Hold(new DriveIntent(1, 0), 250);
            Assert.NotEqual(510, w.Robot.State.StickAngle);
        }
    }

    [Fact]
    public void Cut_off_from_the_app_it_stops_by_itself()
    {
        using var w = new World();
        w.Board(200);
        w.Run();
        w.Robot.DropConnection(TimeSpan.FromSeconds(30));
        w.Advance(2500);
        Assert.True(w.Robot.State.Started);
        w.Advance(1000);
        Assert.False(w.Robot.State.Started);
    }

    private static (SimulatedUnicycle Robot, FakeTimeProvider Time) Alone()
    {
        var time = new FakeTimeProvider();
        return (new SimulatedUnicycle(time, quiet: true), time);
    }

    private static void Advance(FakeTimeProvider time, double seconds)
    {
        for (var t = 0.0; t < seconds; t += 0.02)
        {
            time.Advance(TimeSpan.FromMilliseconds(20));
        }
    }

    // ---- the robot by itself --------------------------------------------------------------------

    [Fact]
    public void The_status_line_looks_like_the_robots()
    {
        var (robot, time) = Alone();
        using var _ = robot;
        var pieces = new List<byte[]>();
        robot.PacketProduced += pieces.Add;
        Advance(time, 1.0);
        Assert.All(pieces, p => Assert.InRange(p.Length, 1, 20));
        var text = string.Concat(pieces.Select(System.Text.Encoding.ASCII.GetString));
        Assert.StartsWith("  A:1.7B:-95.0C:24.90VD:0E:0F:0G700H3I33J5K25; ", text, StringComparison.Ordinal);
        Assert.Equal(5, text.Count(c => c == ';'));
    }

    [Fact]
    public void A_start_lying_down_cancels_itself()
    {
        var (robot, time) = Alone();
        using var _ = robot;
        robot.Receive(StartKey);
        Advance(time, 0.1);
        Assert.False(robot.State.Started);
        Assert.Equal(0, robot.State.FlywheelA);
    }

    [Fact]
    public void The_stick_has_no_timeout_and_released_clears_it()
    {
        var (robot, time) = Alone();
        using var _ = robot;
        robot.HoldAtZeros();
        robot.Receive(StartKey);
        robot.Release();
        robot.Receive([0x79, 0x64, 0xFF, 0x0F, 0x0A, 0x0D]);
        Advance(time, 10);
        Assert.InRange(robot.State.Drive, 11.5, 12.5);
        robot.Receive(Released);
        Advance(time, 3);
        Assert.InRange(robot.State.Drive, -0.5, 0.5);
        Assert.True(robot.State.Started);
        robot.Receive(StopKey);
        Advance(time, 1);
        Assert.Equal(UnicyclePosture.Lying, robot.State.Posture);
    }

    [Fact]
    public void A_cut_key_frame_locks_the_parser_until_power_off()
    {
        var (robot, time) = Alone();
        using var _ = robot;
        robot.Receive([0x79, 0x62, 0x02]);
        robot.HoldAtZeros();
        robot.Receive(StartKey);
        Assert.False(robot.State.Started);
        robot.PowerOff();
        robot.PowerOn();
        Advance(time, 1.5);
        robot.Receive(StartKey);
        Assert.True(robot.State.Started);
    }

    [Fact]
    public void Held_after_the_start_the_flywheels_run_away()
    {
        var (robot, time) = Alone();
        using var _ = robot;
        robot.HoldAtZeros();
        robot.Receive(StartKey);
        Advance(time, 1);
        Assert.True(Math.Abs(robot.State.FlywheelA) > 100);
        Assert.Equal(robot.State.FlywheelA, -robot.State.FlywheelB, 6);
    }

    [Fact]
    public void Five_seconds_below_the_cut_off_voltage_drop_it()
    {
        var (robot, time) = Alone();
        using var _ = robot;
        robot.HoldAtZeros();
        robot.Receive(StartKey);
        robot.Release();
        robot.SetBattery(22.0);
        Advance(time, 4.5);
        Assert.True(robot.State.Started);
        Advance(time, 2);
        Assert.False(robot.State.Started);
        Assert.Equal(UnicyclePosture.Lying, robot.State.Posture);
    }

    [Fact]
    public void A_spin_stops_itself_at_the_flywheel_limit()
    {
        var (robot, time) = Alone();
        using var _ = robot;
        robot.HoldAtZeros();
        robot.Receive(StartKey);
        robot.Release();
        robot.Receive([0x79, 0x64, 0xB4, 0x00, 0x0A, 0x0D]);
        var peak = 0.0;
        for (var i = 0; i < 100; i++)
        {
            Advance(time, 0.1);
            peak = Math.Max(peak, -robot.State.FlywheelA); // left drives both negative
        }

        Assert.InRange(peak, 155, 165);
        Assert.True(Math.Abs(robot.State.FlywheelA) < 30);
        Assert.Equal(UnicyclePosture.Free, robot.State.Posture);
    }

    // ---- the whole Core against it ----------------------------------------------------------------

    [Fact]
    public void A_good_run_balances_moves_and_stops()
    {
        using var world = new World();
        world.Run();
        world.Hold(DriveIntent.None, 2000);
        Assert.Equal(HealthLevel.Ok, world.Health.Evaluate().Level);
        Assert.Equal("Balancing normally", world.Health.Evaluate().Headline);
        world.Hold(new DriveIntent(1, 0), 1000);
        Assert.True(world.Robot.State.Drive > 5, $"drive {world.Robot.State.Drive}");
        world.Hold(DriveIntent.None, 700);
        Assert.True(world.Safety.Status.IsRunning); // let go: it balances on the spot
        Assert.True(world.Robot.State.Started);
        world.Safety.EmergencyStop("test");
        world.Hold(DriveIntent.None, 700);
        Assert.False(world.Safety.IsArmed);
        Assert.False(world.Robot.State.Started);
        Assert.Equal(["79 62 02 0A 0D", "79 64 FF FF 0A 0D"], world.Robot.ReceivedFrames.TakeLast(2));
        world.Advance(6000);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("Telemetry after the stop", StringComparison.Ordinal));
    }

    [Fact]
    public void A_spin_held_too_long_is_let_go_of_and_the_run_goes_on()
    {
        using var world = new World();
        world.Run();
        world.Hold(DriveIntent.None, 1600);
        var peak = 0.0;
        for (var i = 0; i < 25; i++)
        {
            world.Hold(new DriveIntent(0, 1), 200);
            peak = Math.Max(peak, Math.Max(Math.Abs(world.Robot.State.FlywheelA), Math.Abs(world.Robot.State.FlywheelB)));
        }

        Assert.True(world.Safety.IsArmed);
        Assert.True(world.Robot.State.Started);
        Assert.InRange(peak, 10, 60);
        Assert.Single(world.Journal.Snapshot(), e => e.Message == "Turn released by the app");
    }

    [Fact]
    public void A_wrong_zero_is_caught_by_the_measurement()
    {
        using var world = new World();
        world.Robot.SetMismatch(3.5, 0);
        world.Connect();
        world.Measure();
        Assert.Equal(BalancePointVerdict.NoStart, world.Point.Evaluate().Verdict);
        world.Safety.SetSupervised(true, confirmed: true);
        Assert.False(world.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        Assert.DoesNotContain("79 62 01 0A 0D", world.Robot.ReceivedFrames);
    }

    [Fact]
    public void A_runaway_the_measurement_missed_is_stopped_early()
    {
        using var world = new World();
        world.Run();
        world.Hold(DriveIntent.None, 1000);
        world.Robot.SetMismatch(4, 0); // something shifted on the robot
        world.Hold(DriveIntent.None, 2500);
        Assert.Equal("Reaction wheel too fast", world.Safety.Status.Alert!.Title);
        Assert.False(world.Robot.State.Started);
        Assert.False(world.Robot.State.ZeroMoved);
    }

    [Fact]
    public void Holding_on_after_the_start_is_stopped()
    {
        using var world = new World();
        world.Run();
        world.Robot.HoldAtZeros();
        world.Hold(DriveIntent.None, 1500);
        Assert.False(world.Robot.State.Started);
        Assert.False(world.Safety.IsArmed);
    }

    [Fact]
    public void A_low_battery_ends_no_run_it_is_said_once_and_the_run_goes_on()
    {
        // The owner's order F8 (2026-12-24): flight 1 lost a run to one reading of 22.78 V. The robot's own stop (22.2 V for 5 s) protects the cells.
        using var world = new World();
        var said = new List<string>();
        world.Safety.CountdownCue += (_, cue) => said.Add(cue.Text);
        world.Run();
        world.Hold(DriveIntent.None, 1000);
        world.Robot.SetBattery(22.8);
        world.Hold(DriveIntent.None, 11_000); // F31: by the calm voltage, the middle of 10 s
        Assert.True(world.Safety.Status.IsRunning);
        Assert.True(world.Robot.State.Started);
        Assert.Single(said, "Battery low.");
        Assert.Contains(world.Journal.Snapshot(), e => e.Message == "Battery low");
    }

    [Fact]
    public void A_fall_disarms_and_is_reported()
    {
        using var world = new World();
        world.Run();
        world.Hold(DriveIntent.None, 1000);
        world.Robot.TipOver();
        world.Hold(DriveIntent.None, 1200);
        Assert.Equal("Leaning too far", world.Safety.Status.Alert!.Title);
        Assert.Contains(world.Health.Evaluate().Findings, f => f.Issue == HealthIssue.Fell);
    }

    [Fact]
    public void A_dropped_link_leaves_it_running_until_the_reconnect_stops_it()
    {
        using var world = new World();
        world.Run();
        world.Hold(DriveIntent.None, 1600);
        world.Hold(new DriveIntent(1, 0), 300);
        world.Robot.DropConnection(TimeSpan.FromSeconds(4));
        world.Advance(3000);
        Assert.True(world.Robot.State.Started); // the firmware has no timeout
        Assert.True(world.Robot.State.Drive > 5);
        Assert.Equal(AlertLevel.Critical, world.Safety.Status.Alert!.Level);
        for (var i = 0; i < 4000 && !world.Connection.IsConnected; i++)
        {
            world.Advance(5);
        }

        world.Advance(1000);
        Assert.False(world.Robot.State.Started);
        Assert.Equal(510, world.Robot.State.StickAngle);
        Assert.False(world.Safety.IsArmed);
        Assert.False(world.Safety.Status.SupervisedOn);
        Assert.True(world.Safety.Status.StopConfirmed);
    }

    /// <summary>first-start-plan.md, step 6b: the power switch while it runs, then on again lying down.</summary>
    [Fact]
    public void Switched_off_during_a_run_it_lands_disarmed_and_stays_so_after_switching_on()
    {
        using var world = new World();
        world.Run();
        world.Hold(DriveIntent.None, 1000);
        world.Robot.PowerOff();
        world.Hold(DriveIntent.None, 3000);
        Assert.False(world.Safety.IsArmed);
        Assert.Equal(AlertLevel.Critical, world.Safety.Status.Alert!.Level);
        Assert.Contains("witch it off", world.Safety.Status.Alert.Message, StringComparison.Ordinal);

        world.Robot.LayDown();
        world.Advance(6000);
        world.Robot.PowerOn();
        var before = world.Robot.ReceivedFrames.Count;
        for (var i = 0; i < 8000 && !world.Connection.IsConnected; i++)
        {
            world.Advance(5);
        }

        Assert.True(world.Connection.IsConnected);
        world.Advance(2000);
        Assert.Equal(["79 62 02 0A 0D", "79 64 FF FF 0A 0D"], world.Robot.ReceivedFrames.Skip(before));
        Assert.False(world.Safety.IsArmed);
        Assert.False(world.Safety.Status.SupervisedOn);
        Assert.True(world.Safety.Status.StopConfirmed);
    }

    [Fact]
    public void Failing_writes_stop_it_as_soon_as_one_gets_through()
    {
        using var world = new World();
        world.Run();
        world.Hold(DriveIntent.None, 1000);
        world.Transport.FailNextWrites = 3;
        world.Hold(DriveIntent.None, 2500);
        Assert.False(world.Robot.State.Started);
        Assert.True(world.Safety.Status.StopConfirmed);
    }

    [Fact]
    public async Task Every_robot_is_found_under_its_own_profile()
    {
        using var transport = new SimulatedTransport(
            new FakeTimeProvider(), new SimulatorOptions { Quiet = true, ScanDelay = TimeSpan.Zero, SecondRobot = true, Unicycle = true });
        var found = await transport.ScanAsync(TimeSpan.FromSeconds(1), null, TestContext.Current.CancellationToken);
        Assert.Equal(["stm32-balance-bike", "flywheel-unicycle", "simulated-monitor-only"], found.Select(d => d.Profile.Id));
        Assert.Same(UnicycleProfile.Instance, Devices.DeviceProfiles.Detect(
            new Devices.DeviceAdvertisement(Devices.TransportKind.BluetoothLe, transport.Unicycle!.Name, [])));
    }

    /// <summary>The whole way: its own button, armed or not, no direction, the link drops, the app comes back.</summary>
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Started_at_its_button_and_lost_it_is_really_stopped_after_the_reconnect(bool armed)
    {
        using var world = new World();
        world.Connect();
        if (armed)
        {
            world.Measure();
            Assert.True(world.Safety.SetSupervised(true, confirmed: true).Success);
            world.Robot.HoldAtZeros();
            world.Advance(400);
            Assert.True(world.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
            world.Hold(DriveIntent.None, 300);
        }

        world.Robot.HoldAtZeros();
        world.Robot.PressStartButton();
        world.Hold(DriveIntent.None, 400); // in the hand the reaction wheels speed up at once
        world.Robot.Release();
        world.Hold(DriveIntent.None, 400);
        Assert.True(world.Robot.State.Started);
        Assert.Equal(armed, world.Safety.Status.IsRunning);

        world.Robot.DropConnection(TimeSpan.FromSeconds(4));
        world.Advance(1000);
        Assert.True(world.Robot.State.Started); // nothing has stopped it, and the app says so
        Assert.Equal(AlertLevel.Critical, world.Safety.Status.Alert!.Level);
        Assert.Contains("Switch it off now", world.Safety.Status.Alert.Message, StringComparison.Ordinal);

        world.Advance(8000);
        Assert.True(world.Connection.IsConnected);
        Assert.False(world.Robot.State.Started);
        Assert.True(world.Safety.Status.StopConfirmed);
        Assert.False(world.Safety.IsArmed);
    }

    // ---- an open firmware on trial -------------------------------------------------------------------

    [Fact]
    public void A_firmware_on_trial_confirms_itself_restarts_once_and_the_app_sees_it()
    {
        using var world = new World();
        Assert.True(world.Safety.SetOpenFirmware(true));
        world.Board(200, trial: true);
        world.Connect();
        Assert.True(world.Safety.Status.Firmware!.OnTrial);
        world.Advance(65000);
        Assert.False(world.Robot.OnTrial);
        Assert.False(world.Safety.Status.Firmware!.OnTrial);
        Assert.True(world.Connection.IsConnected); // the restart does not touch the link
        Assert.Null(world.Safety.Status.Lockout);
        Assert.False(world.Safety.Status.TrialUnread);
    }

    [Fact]
    public void On_trial_it_takes_no_start_and_moves_nothing()
    {
        using var world = new World();
        world.Board(200, trial: true);
        world.Robot.HoldAtZeros();
        world.Robot.Receive([0x79, 0x62, 0x01, 0x0A, 0x0D]);
        world.Advance(2000);
        Assert.False(world.Robot.State.Started);
        Assert.Equal(0, world.Robot.State.FlywheelA);
        world.Advance(60000);
        Assert.True(world.Robot.OnTrial); // held, so it does not confirm itself either
    }

    // ---- after a stop, the reason -----------------------------------------------------------------------

    /// <summary>Every way a simulated run can end, with the sentence of the run card.</summary>
    [Theory]
    [InlineData("space", StoppedBy.Owner, "Stop: Space key.", "")]
    [InlineData("time", StoppedBy.App, "The run time was over: 3 s.", "")]
    [InlineData("lean", StoppedBy.App, "away from its zeros; the limit is 8°.", "")]
    [InlineData("wheel", StoppedBy.App, "the app stops above 100.", "")]
    [InlineData("link", StoppedBy.Link, "It sends the stop as soon as the link is back.", "no command arrived for 3 seconds (its dead-man)")]
    [InlineData("firmware", StoppedBy.Firmware, "The app's side: ", "it leaned more than 15° from its zeros")]
    public void Every_end_of_a_run_is_told(string how, StoppedBy by, string why, string firmware)
    {
        using var world = new World();
        Assert.True(world.Safety.SetOpenFirmware(true));
        world.Board(200);
        world.Run(how == "time" ? 3 : 30);
        world.Hold(DriveIntent.None, 1000);
        Assert.True(world.Safety.Status.IsRunning);
        switch (how)
        {
            case "space": world.Safety.EmergencyStop("Space key"); break;
            case "lean": world.Robot.Hold(3.0, 11.0); break; // a fall is through 15° before the next status line
            case "wheel": world.Robot.HoldAtZeros(); break;
            case "battery": world.Robot.SetBattery(22.0); break;
            case "link": world.Robot.DropConnection(TimeSpan.FromSeconds(4)); break;
            case "firmware":
                world.Robot.PauseTelemetry(TimeSpan.FromMilliseconds(800));
                world.Robot.TipOver();
                break;
        }

        world.Hold(DriveIntent.None, how == "link" ? 3500 : 2500);
        Assert.False(world.Safety.Status.IsRunning);
        world.Robot.LayDown();
        for (var i = 0; i < 300 && world.Safety.Status.LastRun!.Firmware is null; i++)
        {
            world.Advance(100);
        }

        var end = world.Safety.Status.LastRun!;
        Assert.Equal((by, firmware), (end.By, end.Firmware));
        Assert.Contains(why, end.Why, StringComparison.Ordinal);
        Assert.InRange(end.Ran.TotalSeconds, 1, 4);
    }
}
