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
/// Bench day 8, run 3 (docs/firmware/history/BD8-LOG.md): one write was not answered, and no later frame arrived, the stop among them. Reproduced on
/// the simulated link, which follows Bluetooth's rule of one write with response at a time, and then mended (docs/firmware/history/F6-LOG.md, part A): the
/// whole Core against the simulated unicycle, as the app wires them.
/// </summary>
public sealed class LostAnswerTests
{
    private sealed class World : IDisposable
    {
        public World(int version, TimeSpan? connectDelay = null, int fastData = 0, int runSeconds = 30)
        {
            _runSeconds = runSeconds;
            Transport = new SimulatedTransport(Time, new SimulatorOptions
            {
                Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.Zero, Unicycle = true,
            });
            Telemetry = new TelemetryMonitor(Time);
            Journal = new EventJournal(Time);
            Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time);
            Point = new BalancePointCheck(Telemetry);
            Safety = new SafetyController(Connection, Telemetry, Journal, new RecordingKeepAwake(), Time, balancePoint: Point);
            Robot.SetFirmware(version);
            Robot.FrameReceived += _ =>
            {
                var now = Time.GetUtcNow();
                LongestGap = LastFrameAt == default || !Robot.State.Started ? LongestGap : TimeSpan.FromTicks(Math.Max(LongestGap.Ticks, (now - LastFrameAt).Ticks));
                LastFrameAt = now;
            };
            Advance(1500);
            Assert.True(Safety.SetOpenFirmware(true)); // as on the bench: the open firmware's support is on
            if (fastData > 0)
            {
                Assert.True(Safety.SetFastData(true));
                Assert.True(Safety.SetFastDataMost(fastData));
            }

            Run();
            Transport.Bike.Options.ConnectDelay = connectDelay ?? TimeSpan.Zero; // how long making the link again takes
        }

        public FakeTimeProvider Time { get; } = new(new DateTimeOffset(2026, 12, 23, 12, 0, 0, TimeSpan.Zero));

        public SimulatedTransport Transport { get; }

        public SimulatedUnicycle Robot => Transport.Unicycle!;

        public TelemetryMonitor Telemetry { get; }

        public EventJournal Journal { get; }

        public ConnectionManager Connection { get; }

        public BalancePointCheck Point { get; }

        public SafetyController Safety { get; }

        private readonly int _runSeconds;

        /// <summary>The longest the robot waited for a frame while its motors were on.</summary>
        public TimeSpan LongestGap { get; private set; }

        /// <summary>When the robot last got a frame.</summary>
        public DateTimeOffset LastFrameAt { get; private set; }

        public void Advance(int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 5)
            {
                Time.Advance(TimeSpan.FromMilliseconds(5));
            }
        }

        /// <summary>The Drive page is in front and no key is held, for so long; returns the seconds until the motors went off, or null.</summary>
        public double? Wait(int milliseconds)
        {
            var from = Time.GetUtcNow();
            double? off = null;
            for (var t = 0; t < milliseconds; t += 5)
            {
                if (t % 25 == 0)
                {
                    Safety.ReportInput(DriveIntent.None);
                }

                Time.Advance(TimeSpan.FromMilliseconds(5));
                off ??= Robot.State.Started ? null : (Time.GetUtcNow() - from).TotalSeconds;
            }

            return off;
        }

        private void Run()
        {
            var found = Connection.ScanAsync().GetAwaiter().GetResult();
            Assert.True(Connection.ConnectAsync(found.Single(d => d.Profile is UnicycleProfile)).GetAwaiter().GetResult());
            Advance(1000);
            for (var i = 0; i < 100 && Safety.Status.Gains is GainsState.Waiting or GainsState.Working; i++)
            {
                Advance(100);
            }

            for (var i = 0; i < BalancePointCheck.Needed; i++)
            {
                Robot.HoldAtBalancePoint();
                Advance(10500);
                Assert.Null(Point.Record());
            }

            Assert.True(Safety.SetSupervised(true, confirmed: true).Success);
            Assert.True(Safety.SetRunLimit(TimeSpan.FromSeconds(_runSeconds)));
            Robot.HoldAtZeros();
            Advance(400);
            var armed = Safety.Arm(DriveMode.Supervised, confirmed: true);
            Assert.True(armed.Success, armed.Message);
            Wait(1500);
            Safety.RequestStart("test");
            Wait(100);
            Assert.True(Safety.Status.IsRunning, Safety.Status.PauseNote);
            Robot.Release();
            Wait(2000);
            Assert.True(Robot.State.Started);
        }

        public void Dispose()
        {
            Safety.Dispose();
            Transport.Dispose();
        }

        private sealed class Provider(IBikeTransport transport) : ITransportProvider
        {
            public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
        }
    }

    private const int Open211 = 211;
    private const int Open220 = 220;

    // ---- the link by itself ----

    [Fact]
    public void One_unanswered_write_holds_every_later_one_back_until_the_link_drops_after_30_s()
    {
        using var world = new World(Open211);
        var link = world.Transport.Link!;
        var before = world.Robot.ReceivedFrames.Count;
        world.Safety.Dispose(); // the link by itself: nothing else writes
        world.Transport.Faults.LoseAnswerOfWrite = 1;
        var dropped = false;
        link.ConnectionLost += (_, _) => dropped = true;
        var frame = FrameEncoder.Encode(UnicycleProfile.Instance, DriveCommand.Stop, supervised: false, setup: false, reworked: false, open: false);

        var first = link.WriteFrameAsync(frame, CancellationToken.None);
        using var patience = new CancellationTokenSource(TimeSpan.FromMilliseconds(500), world.Time);
        var second = link.WriteFrameAsync(frame, patience.Token);
        world.Advance(1000);

        Assert.True(second.IsCanceled); // the app stopped waiting ...
        Assert.Equal(1, world.Transport.Faults.HeldBack); // ... but the write is still in the line
        var third = link.WriteFrameAsync(frame, CancellationToken.None);
        world.Advance(28900);
        Assert.False(first.IsCompleted || third.IsCompleted || dropped);
        Assert.Equal(before, world.Robot.ReceivedFrames.Count); // nothing arrived in all that time

        world.Advance(200);
        Assert.True(dropped);
        Assert.True(first.IsFaulted && third.IsFaulted);
        Assert.Equal(before, world.Robot.ReceivedFrames.Count);
    }

    // ---- run 3 again, with the app as it is now ----

    /// <summary>The frames the robot got, as words.</summary>
    private static string Name(string hex) => hex switch
    {
        "79 62 02 0A 0D" => "stop",
        "79 64 FF FF 0A 0D" => "neutral",
        "79 62 08 0A 0D" => "page",
        _ => hex,
    };

    [Theory]
    [InlineData(Open211, 3.0)] // the firmware of bench day 8: by itself after 3.0 s, as it was seen there
    public void A_lost_answer_no_longer_holds_the_stop_back(int version, double byItself)
    {
        using var world = new World(version, connectDelay: TimeSpan.FromSeconds(1.5));
        var got = world.Robot.ReceivedFrames.Count;
        var lastGot = world.LastFrameAt;
        world.Transport.Faults.LoseAnswerOfWrite = 1; // the next frame is not answered, and does not arrive
        var from = world.Time.GetUtcNow();

        // 0.3 s without an answer: the run is ended, and the app says what it does. Nothing arrives.
        world.Wait(600);
        Assert.False(world.Safety.IsArmed);
        Assert.Equal("Bluetooth error", world.Safety.Status.Alert?.Title);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("TX failed", StringComparison.Ordinal) && e.Detail == "no answer within 300 ms");
        Assert.True(world.Robot.State.Started);
        Assert.Equal(got, world.Robot.ReceivedFrames.Count);

        // A second without an answer: the app closes the link, which Bluetooth would have kept for 30 s, and makes it again.
        var off = world.Wait(900);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message == "No answer for 1 s: the link is closed and made again");
        Assert.Equal("No answer from the robot", world.Safety.Status.Alert?.Title);
        Assert.Contains(string.Create(System.Globalization.CultureInfo.InvariantCulture, $"stops by itself within {byItself:0} s"), world.Safety.Status.Alert!.Message, StringComparison.Ordinal);
        Assert.Equal(ConnectionPhase.Reconnecting, world.Connection.Phase);

        // The new link has a free line: the stop goes out on it first, and is answered.
        var later = world.Wait(3500);
        off = off is { } early ? 0.6 + early : 1.5 + later!.Value; // counted from the fault
        Assert.True(world.Connection.IsConnected);
        Assert.True(world.Safety.Status.StopConfirmed);
        Assert.Equal(["stop", "neutral"], world.Robot.ReceivedFrames.Skip(got).Take(2).Select(Name));
        Assert.InRange((world.Time.GetUtcNow() - from).TotalSeconds, 0, 5.1); // not 30 s and more

        // The motors: off by the firmware's own rule, counted from the last frame it got, or by the stop on the new link if that came first.
        var sinceLastFrame = off.Value + (from - lastGot).TotalSeconds;
        Assert.InRange(sinceLastFrame, 0.9, byItself + 0.03);
        Assert.False(world.Robot.State.Started);
    }

    /// <summary>
    /// The same with a firmware that stops by itself after 1.0 s (the owner's order for flight 4: lost data must never end a run). A write without an
    /// answer for 0.3 s ends nothing; without one for 1.0 s the line is dead: that is a lost link, and it stops the robot as ever.
    /// </summary>
    [Fact]
    public void With_2_2_0_a_lost_answer_ends_the_run_only_when_the_line_is_dead()
    {
        using var world = new World(Open220, connectDelay: TimeSpan.FromSeconds(1.5));
        var got = world.Robot.ReceivedFrames.Count;
        var lastGot = world.LastFrameAt;
        world.Transport.Faults.LoseAnswerOfWrite = 1;
        var from = world.Time.GetUtcNow();
        world.Wait(600);
        Assert.True(world.Safety.Status.IsRunning);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("TX slow", StringComparison.Ordinal));
        Assert.Equal(got, world.Robot.ReceivedFrames.Count); // and nothing is put behind it

        var off = 0.6 + world.Wait(3500);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message == "No answer for 1 s: the link is closed and made again");
        Assert.False(world.Safety.IsArmed);
        Assert.NotNull(off);
        Assert.InRange(off.Value + (from - lastGot).TotalSeconds, 0.9, 1.03); // the robot's own rule: off 1.0 s after the last frame it got
        Assert.False(world.Robot.State.Started);
        world.Wait(2000);
        Assert.True(world.Connection.IsConnected);
        Assert.True(world.Safety.Status.StopConfirmed);
        Assert.Equal(["stop", "neutral"], world.Robot.ReceivedFrames.Skip(got).Take(2).Select(Name));
    }

    /// <summary>
    /// Space, at any moment around the lost answer, with 2.2.0: the motors are off at most 1.0 s after the last frame the robot got, and that
    /// frame is never later than the press, or it is the stop itself.
    /// </summary>
    [Theory]
    [InlineData(-150)]
    [InlineData(0)]
    [InlineData(100)]
    [InlineData(250)]
    [InlineData(450)]
    [InlineData(900)]
    public void Space_with_a_lost_answer_the_motors_are_off_within_a_second(int pressedAfterMs)
    {
        using var world = new World(Open220, connectDelay: TimeSpan.FromSeconds(3));
        if (pressedAfterMs < 0)
        {
            world.Safety.EmergencyStop("Space key"); // the stop frame itself is the one that is lost
            world.Transport.Faults.LoseAnswerOfWrite = 1;
        }
        else
        {
            world.Transport.Faults.LoseAnswerOfWrite = 1;
            world.Wait(pressedAfterMs);
            world.Safety.EmergencyStop("Space key");
        }

        var off = world.Wait(1300);
        Assert.NotNull(off);
        Assert.InRange(off.Value, 0, 1.0);
    }

    [Fact]
    public void Space_on_a_healthy_link_takes_at_most_one_frame_gap()
    {
        // The stop waits for the line: 200 ms after the frame before it, and for that frame's answer. Here answers are immediate, so
        // the longest wait is the gap. On the robot add the answer of the frame before (at most 153 ms on record) and the stop's own way (the same).
        var longest = 0.0;
        for (var phase = 0; phase < 240; phase += 20)
        {
            using var world = new World(Open220);
            world.Wait(phase);
            world.Safety.EmergencyStop("Space key");
            var off = world.Wait(600);
            Assert.NotNull(off);
            longest = Math.Max(longest, off.Value);
        }

        Assert.InRange(longest, 0.15, 0.225);
    }

    // ---- a slow answer ----

    [Fact]
    public void A_slow_answer_is_not_a_lost_one()
    {
        using var world = new World(Open220);
        world.Transport.Faults.Slow = TimeSpan.FromMilliseconds(100); // every answer takes 200 ms: slower than any on record
        Assert.Null(world.Wait(10000));
        Assert.True(world.Safety.Status.IsRunning);
        Assert.DoesNotContain(world.Journal.Snapshot(), e => e.Message.StartsWith("TX failed", StringComparison.Ordinal));
    }

    /// <summary>Every answer takes half a second: 2.2.0 gets a frame every half second and balances on; the stop still takes its turn.</summary>
    [Fact]
    public void With_2_2_0_answers_slower_than_the_app_waits_end_no_run()
    {
        using var world = new World(Open220);
        world.Transport.Faults.Slow = TimeSpan.FromMilliseconds(250);
        Assert.Null(world.Wait(12_000));
        Assert.True(world.Safety.Status.IsRunning);
        world.Safety.EmergencyStop("Space key");
        var off = world.Wait(1500);
        Assert.NotNull(off);
        Assert.InRange(off.Value, 0, 1.0);
    }

    [Theory]
    [InlineData(Open211)]
    public void Answers_slower_than_the_app_waits_end_the_run_and_the_stop_arrives_in_its_turn(int version)
    {
        using var world = new World(version, connectDelay: TimeSpan.FromSeconds(1.5));
        var got = world.Robot.ReceivedFrames.Count;
        world.Transport.Faults.Slow = TimeSpan.FromMilliseconds(250); // a frame arrives after 250 ms, its answer after 500 ms
        var off = world.Wait(2500);

        // The frame that was under way arrives, then the stop, in that order, on the same link: both were answered within a second.
        Assert.Equal(["neutral", "stop"], world.Robot.ReceivedFrames.Skip(got).Take(2).Select(Name));
        Assert.NotNull(off);
        Assert.InRange(off.Value, 0, 1.3);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("Answered late", StringComparison.Ordinal));
        Assert.DoesNotContain(world.Journal.Snapshot(), e => e.Message.StartsWith("No answer for 1 s", StringComparison.Ordinal));

        // After the stop request nothing but stops went to the robot: it is never fed by anything else.
        Assert.All(world.Robot.ReceivedFrames.Skip(got + 1).Select(Name), name => Assert.Contains(name, new[] { "stop", "neutral" }));
    }

    // ---- a stop that was answered and did nothing ----

    [Fact]
    public void A_robot_that_no_longer_listens_is_not_fed_and_stops_by_itself()
    {
        using var world = new World(Open220);
        world.Robot.Receive([0x79, 0x62]); // a cut frame: this simulated robot understands nothing more, though its link answers
        var written = world.Robot.ReceivedFrames.Count;
        world.Safety.EmergencyStop("Space key");
        var off = world.Wait(1100);

        // The link answered the stop, so the app calls it confirmed; the robot ran on. What the app sent after it: the stop's two frames, nothing else,
        // so the firmware's own rule could act: 1.0 s after the last frame it understood.
        Assert.Equal(["stop", "neutral"], world.Robot.ReceivedFrames.Skip(written).Select(Name));
        Assert.NotNull(off);
        Assert.InRange(off.Value, 0, 1.0);
    }

    // ---- a full link ----

    /// <summary>
    /// The robot's fast data at 50 a second is some 900 bytes a second. A radio that carries less lets the module fill up, and then an answer is
    /// lost with the data: the same fault, and the same way out. At 25 a second the same radio carries everything.
    /// </summary>
    [Theory]
    [InlineData(50, true)]
    [InlineData(25, false)]
    public void A_full_link_loses_an_answer_at_50_a_second_and_none_at_25(int rate, bool lost) // 2.1.1, whose own stop comes after 3 s: the app does not wait
    {
        using var world = new World(Open211, connectDelay: TimeSpan.FromSeconds(1.5), fastData: rate);
        Assert.Equal(rate, world.Robot.FastDataRate);
        world.Transport.Faults.RadioCarries = 800; // bytes a second: between what 25 and what 50 frames a second need
        var off = world.Wait(8000);
        // Too much for this radio: the module drops data, the status line among it, and answers come late or not at all. The run is ended; the stop
        // itself arrives (the way to the robot is free), and the motors are off. With room to spare nothing of this happens.
        Assert.Equal(lost, world.Transport.Faults.DataLost > 0);
        Assert.Equal(lost, world.Journal.Snapshot().Any(e => e.Message.StartsWith("TX failed", StringComparison.Ordinal)));
        Assert.Equal(!lost, world.Safety.Status.IsRunning);
        Assert.Equal(lost, off is not null);
        if (lost)
        {
            Assert.InRange(off!.Value, 0, 2.5);
            Assert.False(world.Robot.State.Started);
            world.Transport.Faults.RadioCarries = 0;
            world.Wait(8000);
            Assert.True(world.Connection.IsConnected);
            Assert.True(world.Safety.Status.StopConfirmed);
        }
    }

    /// <summary>
    /// The proof the owner asked for (F8, 2026-12-24) of flight 1's fix, which had flown for 0.7 s: the app writes to the unicycle without response.
    /// The same full radio that loses an answer within seconds (the test above) carries a whole run of 420 s at 50 frames a second: nothing the
    /// app sends waits for an answer, so nothing stalls; the robot never waits a second for a frame; the run ends by its time, with its stop.
    /// </summary>
    [Theory]
    [InlineData(50, 0)]    // a radio that carries all the robot sends
    [InlineData(50, 2000)] // one that carries what the simulated robot sends at 50 a second, through the model of the module
    [InlineData(25, 800)]  // the radio of the test above, at the rate the app asks for by itself
    public void Without_response_a_full_link_carries_a_whole_run_of_420_s(int rate, int radio)
    {
        using var world = new World(Open220, connectDelay: TimeSpan.FromSeconds(1.5), fastData: rate, runSeconds: 420);
        Assert.Equal(rate, world.Robot.FastDataRate);
        world.Transport.Faults.WritesWithoutResponse = true;
        world.Transport.Faults.RadioCarries = radio;
        var off = world.Wait(425_000);
        Assert.Equal("The run time was over: 420 s.", world.Safety.Status.LastRun!.Why);
        Assert.NotNull(off);
        Assert.InRange(off.Value, 414, 418); // 420 s less what the run had behind it: ended by the app's stop, not by the robot's own after a silence
        Assert.DoesNotContain(world.Journal.Snapshot(), e => e.Message.StartsWith("TX failed", StringComparison.Ordinal));
        Assert.DoesNotContain(world.Journal.Snapshot(), e => e.Message.Contains("no answer", StringComparison.OrdinalIgnoreCase));
        Assert.Equal(0, world.Transport.Faults.AnswersLost);
        Assert.True(world.LongestGap < TimeSpan.FromSeconds(0.5), $"the robot waited {world.LongestGap.TotalSeconds:0.00} s for a frame");
        Assert.True(world.Connection.IsConnected);
        Assert.True(world.Safety.Status.StopConfirmed);
        Assert.False(world.Robot.State.Started);
    }

    /// <summary>The stop goes first, always: asked for at any moment of such a run, it is the next frame the robot gets.</summary>
    [Theory]
    [InlineData(3_000)]
    [InlineData(61_015)]
    [InlineData(200_110)]
    public void On_that_link_the_stop_is_the_next_frame_the_robot_gets(int after)
    {
        using var world = new World(Open220, connectDelay: TimeSpan.FromSeconds(1.5), fastData: 50, runSeconds: 420);
        world.Transport.Faults.WritesWithoutResponse = true;
        world.Transport.Faults.RadioCarries = 2000;
        Assert.Null(world.Wait(after));
        world.Transport.Faults.RadioCarries = 300; // and at this moment the radio fails the robot's data: it is lost on the way
        var written = world.Robot.ReceivedFrames.Count;
        world.Safety.EmergencyStop("Space key");
        var off = world.Wait(1000);
        Assert.Equal("stop", Name(world.Robot.ReceivedFrames[written]));
        Assert.NotNull(off);
        Assert.InRange(off.Value, 0, 0.25); // within one frame gap of the key
    }

    /// <summary>
    /// The owner's order for flight 4 (2026-12-26): a radio that carries less than the robot sends at 50 a second loses the robot's data, the status line
    /// among it, and until then that cost the run. Now the app goes down to 25 a second by itself, which this radio carries, and the run goes on.
    /// </summary>
    [Fact]
    public void A_radio_too_small_for_50_a_second_costs_no_run_the_app_goes_down_to_25()
    {
        using var world = new World(Open220, connectDelay: TimeSpan.FromSeconds(1.5), fastData: 50, runSeconds: 420);
        world.Transport.Faults.WritesWithoutResponse = true; // as the app writes to the unicycle: with response an answer would be lost with the data, and that is a dead line
        world.Transport.Faults.RadioCarries = 800;
        Assert.Null(world.Wait(120_000));
        Assert.True(world.Safety.Status.IsRunning);
        Assert.Equal(25, world.Robot.FastDataRate);
        Assert.Equal(25, world.Telemetry.Snapshot().FastData!.PerSecond);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message == "Fast data: down to 25 a second");
        Assert.DoesNotContain(world.Journal.Snapshot(), e => e.Message.StartsWith("Stop and", StringComparison.Ordinal));
        world.Safety.EmergencyStop("Space key");
        var off = world.Wait(1000);
        Assert.NotNull(off);
        Assert.InRange(off.Value, 0, 0.6);
    }

    /// <summary>And a link that is really gone, though Bluetooth says nothing: 1.0 s without a sign of the robot ends the run, as the robot ends it.</summary>
    [Fact]
    public void A_silence_of_a_second_is_a_lost_link_and_stops_the_run()
    {
        using var world = new World(Open220, fastData: 50, runSeconds: 420);
        world.Transport.Faults.WritesWithoutResponse = true;
        world.Transport.Faults.RadioCarries = 1; // nothing comes through any more
        world.Wait(850);
        Assert.True(world.Safety.Status.IsRunning);
        world.Wait(400);
        Assert.False(world.Safety.IsArmed);
        Assert.Equal("Telemetry stopped", world.Safety.Status.Alert?.Title);
        world.Wait(500);
        Assert.False(world.Robot.State.Started);
    }
}
