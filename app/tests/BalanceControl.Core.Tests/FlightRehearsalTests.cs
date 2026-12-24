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
/// The whole flight day as it is flown (docs/firmware/FLIGHT-2.md): the four real patterns, the whole Core and the app's simulated robot with
/// firmware 2.4.0, from the first arming to "The flight is flown.", with a run that breaks off, a slot that breaks off and a link that drops.
/// </summary>
public sealed class FlightRehearsalTests(ITestOutputHelper output)
{
    private sealed class Day : IDisposable
    {
        private readonly ITestOutputHelper _output;
        private string _heard = string.Empty;
        private double _since;

        public Day(ITestOutputHelper output)
        {
            _output = output;
            Transport = new SimulatedTransport(Time, new SimulatorOptions
            {
                Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.FromMilliseconds(2), Unicycle = true,
            });
            Transport.Faults.WritesWithoutResponse = true;
            Telemetry = new TelemetryMonitor(Time);
            Journal = new EventJournal(Time);
            Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time);
            var point = new BalancePointCheck(Telemetry);
            Safety = new SafetyController(Connection, Telemetry, Journal, new RecordingKeepAwake(), Time, balancePoint: point);
            Assert.True(Safety.SetOpenFirmware(true));
            Assert.True(Safety.SetFastData(true));
            Robot.SetFirmware(240);
            Pass(1500);
            var found = Connection.ScanAsync().GetAwaiter().GetResult();
            var connect = Connection.ConnectAsync(found.Single(d => d.Profile is UnicycleProfile));
            Pass(50);
            Assert.True(connect.GetAwaiter().GetResult());
            Pass(12_000);
            for (var i = 0; i < BalancePointCheck.Needed; i++)
            {
                Robot.HoldAtBalancePoint();
                Pass(10_500);
                Assert.Null(point.Record());
            }

            Robot.LayDown();
            Pass(6000);
            Assert.Equal("2.4.0", Safety.Status.Firmware?.VersionText);
            Assert.True(Safety.SetSupervised(true, confirmed: true).Success);
            Assert.True(Safety.ApprovePattern(TestPattern.FlightDay[0], "I approve the flight day for 2026-12-13").Success);
            Safety.CountdownCue += (_, cue) =>
            {
                Said.Add(cue.Text);
                _output.WriteLine($"{Seconds:0.0} SAY {cue.Text}");
                (_heard, _since) = (cue.Text, Seconds);
            };
        }

        public FakeTimeProvider Time { get; } = new(new DateTimeOffset(2026, 12, 13, 2, 0, 0, TimeSpan.Zero));

        public double Seconds => (Time.GetUtcNow() - new DateTimeOffset(2026, 12, 13, 2, 0, 0, TimeSpan.Zero)).TotalSeconds;

        public SimulatedTransport Transport { get; }

        public SimulatedUnicycle Robot => Transport.Unicycle!;

        public TelemetryMonitor Telemetry { get; }

        public EventJournal Journal { get; }

        public ConnectionManager Connection { get; }

        public SafetyController Safety { get; }

        public List<string> Said { get; } = [];

        public void Pass(int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 5)
            {
                Time.Advance(TimeSpan.FromMilliseconds(5));
            }
        }

        /// <summary>25 ms of the app's window, and of the owner: he hears "stand it up", lifts it crookedly, and lets go once it pushes back.</summary>
        public void Look()
        {
            Safety.ReportInput(DriveIntent.None);
            Pass(25);
            var waited = Seconds - _since;
            if (_heard.Contains("tand it up", StringComparison.Ordinal))
            {
                if (Robot.State is { Posture: UnicyclePosture.Lying } && waited > 2)
                {
                    Robot.Hold(3.0 + 4.5, 1.0 - 5.8); // raised, not yet where it can be caught
                }
                else if (Robot.State is { Posture: UnicyclePosture.Held, Started: false } && waited > 4)
                {
                    Robot.Hold(3.0 + 1.5, 1.0 - 2.0);
                }
                else if (Robot.State is { Posture: UnicyclePosture.Held, Started: true })
                {
                    Pass(200);
                    Robot.Release();
                    _heard = string.Empty;
                }
            }
        }

        public void Until(Func<bool> done, double seconds)
        {
            for (var end = Seconds + seconds; Seconds < end && !done();)
            {
                Look();
            }

            Assert.True(done(), $"{Safety.Status.FlightText} | {Safety.Status.Alert?.Title}: {Safety.Status.Alert?.Message} | {Safety.Status.PatternText} | {Safety.Status.LastRun?.Why} | {Safety.Status.BlackBoxNote}");
        }

        public void Begin(bool again = false)
        {
            var begun = Safety.BeginFlight(TestPattern.FlightDay, again ? [TestPattern.FlightDay[0], TestPattern.FlightDay[2]] : null);
            Assert.True(begun.Success, begun.Message);
            var armed = Safety.Arm(DriveMode.Supervised, confirmed: true);
            Assert.True(armed.Success, armed.Message);
        }

        public void Dispose()
        {
            foreach (var e in Journal.Snapshot().Where(e => e.Severity >= EventSeverity.Warning || e.Message.Contains("ox", StringComparison.Ordinal)))
            {
                _output.WriteLine($"{e.Time:HH:mm:ss} {e.Severity} {e.Message} | {e.Detail}");
            }

            Safety.Dispose();
            Transport.Dispose();
        }

        private sealed class Provider(IBikeTransport transport) : ITransportProvider
        {
            public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
        }
    }

    [Fact]
    public void The_whole_day_is_flown_with_one_arming_by_hand()
    {
        using var day = new Day(output);
        day.Begin();
        var began = day.Seconds;
        day.Until(() => !day.Safety.Status.FlightOn, 40 * 60);
        output.WriteLine($"minutes: {(day.Seconds - began) / 60:0.0}");
        Assert.Contains("The flight is flown.", day.Said);
        Assert.Contains("4 of 4 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
        Assert.DoesNotContain(day.Journal.Snapshot(), e => e.Message.StartsWith("Laws chosen: not confirmed", StringComparison.Ordinal) || e.Message.StartsWith("Fast data: switched off", StringComparison.Ordinal));
        Assert.Equal(4, day.Journal.Snapshot().Count(e => e.Message == "Black box stored with the recording") + (day.Robot.HasBox ? 1 : 0));
    }

    [Fact]
    public void A_broken_run_a_broken_slot_and_a_dropped_link_do_not_stop_the_day()
    {
        using var day = new Day(output);
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 20 }, 60);
        day.Robot.BoxBreaksAfter = 90;
        day.Robot.TipOver(); // run 1 breaks off
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 30 }, 180);
        Assert.Contains("That run broke off. It is flown again.", day.Said);
        Assert.Equal("Flight: turns and drives", day.Safety.Status.PatternName);
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "Flight: long drives", RunElapsed.TotalSeconds: > 40 }, 500);
        day.Robot.DropConnection(TimeSpan.FromSeconds(45)); // in run 2, and for longer than the app's usual patience of 30 s
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "Flight: long drives" }, 240);
        Assert.Contains(day.Said, s => s.StartsWith("The link is back.", StringComparison.Ordinal));
        day.Until(() => !day.Safety.Status.FlightOn, 40 * 60);
        Assert.Contains("4 of 4 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void An_empty_battery_is_asked_for_aloud_changed_and_the_day_goes_on_with_runs_1_and_3_again()
    {
        using var day = new Day(output);
        day.Begin(again: true);
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "Flight: long drives", RunElapsed.TotalSeconds: > 20 }, 500);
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
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "Flight: curves and roam" }, 120);
        day.Robot.SetBattery(24.9);
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "Flight: turns and drives" }, 1200); // run 5: run 1 again
        day.Robot.SetBattery(23.0);
        day.Until(() => !day.Safety.Status.FlightOn, 600);
        Assert.Contains("The flight is flown. The battery is used up.", day.Said); // run 6 is not worth another battery
        Assert.Equal(1, day.Said.Count(s => s.StartsWith("The battery is low.", StringComparison.Ordinal)));
        Assert.Contains("5 of 6 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);
    }

    [Fact]
    public void A_flight_that_waits_says_what_for()
    {
        using var day = new Day(output);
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
        using var day = new Day(output);
        day.Begin();
        day.Robot.DropConnection(TimeSpan.FromSeconds(5)); // armed, still lying
        day.Until(() => day.Safety.Status is { IsRunning: true, RunElapsed.TotalSeconds: > 15 }, 180);
        Assert.Contains(day.Said, s => s.StartsWith("The link is back.", StringComparison.Ordinal));
        day.Until(() => !day.Safety.Status.IsRunning, 500);
        day.Until(() => day.Safety.Status.BlackBoxNote?.StartsWith("Fetching", StringComparison.Ordinal) == true, 30);
        day.Robot.DropConnection(TimeSpan.FromSeconds(5));
        day.Until(() => day.Safety.Status is { IsRunning: true, PatternName: "Flight: long drives" }, 180);
        Assert.False(day.Robot.HasBox && day.Journal.Snapshot().All(e => e.Message != "Black box stored with the recording")); // it was fetched all the same
    }
}
