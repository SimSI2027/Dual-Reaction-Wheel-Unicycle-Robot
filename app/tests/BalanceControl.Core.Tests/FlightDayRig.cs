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
/// The whole flight day, played: the whole Core and the app's simulated robot, connected, its zeros measured, lying down, the day's sentence typed.
/// </summary>
internal sealed class FlightDayRig : IDisposable
{
    private readonly ITestOutputHelper _output;
    private string _heard = string.Empty;
    private double _since;

    private readonly IReadOnlyList<TestPattern> _list;

    public FlightDayRig(ITestOutputHelper output, int version = 292, IReadOnlyList<TestPattern>? list = null, IStopMarker? marker = null, IGyroScaleStore? scales = null)
    {
        _output = output;
        _list = list ?? TestPattern.Flight5Day;
        Transport = new SimulatedTransport(Time, new SimulatorOptions
        {
            Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.FromMilliseconds(2), Unicycle = true,
        });
        Transport.Faults.WritesWithoutResponse = true;
        Telemetry = new TelemetryMonitor(Time);
        Journal = new EventJournal(Time);
        Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time);
        var point = new BalancePointCheck(Telemetry);
        Safety = new SafetyController(Connection, Telemetry, Journal, new RecordingKeepAwake(), Time, balancePoint: point, marker: marker, scales: scales ?? new GyroScaleMemory());
        Assert.True(Safety.SetOpenFirmware(true));
        Assert.True(Safety.SetFastData(true));
        Robot.SetFirmware(version);
        Robot.FrameReceived += hex =>
        {
            hex = hex.Replace(" ", string.Empty, StringComparison.Ordinal).ToUpperInvariant();
            Frames.Add((Seconds, hex));
            HomeFrames += hex == "79786400006E0A0D" ? 1 : 0;
            LapFrames += hex == "7978650010750A0D" ? 1 : 0;
            WallFrames += hex == "7978650020E50A0D" ? 1 : 0;
            TurnFrames += hex.StartsWith("797810", StringComparison.Ordinal) ? 1 : 0;
        };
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
        Assert.Equal(string.Join(".", version.ToString(System.Globalization.CultureInfo.InvariantCulture).ToCharArray()), Safety.Status.Firmware?.VersionText);
        Assert.True(Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(Safety.ApprovePattern(_list[0], "I approve the flight day for 2026-12-13").Success);
        Safety.CountdownCue += (_, cue) =>
        {
            Said.Add(cue.Text);
            _output.WriteLine($"{Seconds:0.0} SAY {cue.Text}");
            if (!cue.Text.Contains("It goes on with:", StringComparison.Ordinal)) // (flight 10; flight 12 says before it what a ladder held: said with the start, while his hands still hold it: he goes on standing it up)
            {
                (_heard, _since) = (cue.Text, Seconds);
            }
        };
        Safety.RunEnded += (_, e) => Beeps.Add((Seconds, _signal.Ended(e.Planned)));
    }

    private readonly RunEndSignal _signal = new();

    /// <summary>The sounds of a run's end, and when: looked at every 25 ms, as the app does.</summary>
    public List<(double At, EndCue Cue)> Beeps { get; } = [];

    public FakeTimeProvider Time { get; } = new(new DateTimeOffset(2026, 12, 13, 2, 0, 0, TimeSpan.Zero));

    public double Seconds => (Time.GetUtcNow() - new DateTimeOffset(2026, 12, 13, 2, 0, 0, TimeSpan.Zero)).TotalSeconds;

    public SimulatedTransport Transport { get; }

    public SimulatedUnicycle Robot => Transport.Unicycle!;

    public TelemetryMonitor Telemetry { get; }

    public EventJournal Journal { get; }

    public ConnectionManager Connection { get; }

    public SafetyController Safety { get; }

    public List<string> Said { get; } = [];

    /// <summary>Every frame that reached the robot, in hexadecimal, and when.</summary>
    public List<(double At, string Hex)> Frames { get; } = [];

    /// <summary>How often the robot was sent "come home".</summary>
    public int HomeFrames { get; private set; }

    /// <summary>Drives by distance of 83 cm and of 1.66 m, and turns by angle, that the robot was sent.</summary>
    public int LapFrames { get; private set; }

    public int WallFrames { get; private set; }

    public int TurnFrames { get; private set; }

    public void Pass(int milliseconds)
    {
        for (var t = 0; t < milliseconds; t += 5)
        {
            Time.Advance(TimeSpan.FromMilliseconds(5));
        }
    }

    /// <summary>The app's window with no key pressed, for so long.</summary>
    public void Idle(int milliseconds)
    {
        for (var t = 0; t < milliseconds; t += 25)
        {
            Safety.ReportInput(DriveIntent.None);
            Pass(25);
        }
    }

    /// <summary>25 ms of the app's window, and of the owner: he hears "stand it up", lifts it crookedly, and lets go once it pushes back.</summary>
    public void Look()
    {
        Safety.ReportInput(DriveIntent.None);
        Pass(25);
        if (_signal.Look(Safety.PlannedEndIn) is var cue && cue != EndCue.None)
        {
            Beeps.Add((Seconds, cue));
        }

        var waited = Seconds - _since;
        if (_heard.Contains(GyroCalibration.AtTheWall, StringComparison.Ordinal) && waited > 2)
        {
            Robot.HoldAtZeros();
        }
        else if (_heard is GyroCalibration.ToTheLeft or GyroCalibration.ToTheRight && waited > 1)
        {
            var truth = _heard == GyroCalibration.ToTheLeft ? 1080 : -1080;
            Robot.TurnByHand(HandTurns.TryDequeue(out var other) ? Math.Sign(truth) * 360 * other : truth, 14);
            _heard = string.Empty;
        }
        else if (_heard.EndsWith("Lay it down.", StringComparison.Ordinal) && waited > 1)
        {
            Robot.LayDown();
            _heard = string.Empty;
        }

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

    /// <summary>How many turns his hands make at the wall instead of three, half by half; empty: three.</summary>
    public Queue<double> HandTurns { get; } = new();

    public void Until(Func<bool> done, double seconds)
    {
        for (var end = Seconds + seconds; Seconds < end && !done();)
        {
            Look();
        }

        Assert.True(done(), $"{Safety.Status.FlightText} | {Safety.Status.Alert?.Title}: {Safety.Status.Alert?.Message} | {Safety.Status.PatternText} | {Safety.Status.LastRun?.Why} | {Safety.Status.BlackBoxNote}");
    }

    public void Begin(bool again = false, bool fifty = false)
    {
        var begun = Safety.BeginFlight(_list, again ? TestPattern.FlightFrom(_list[0].Name).Again : null, fifty);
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
