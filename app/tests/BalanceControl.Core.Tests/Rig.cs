using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// A deterministic test rig: fake clock, quiet simulated bike (no noise, no delays), and the real
/// ConnectionManager and SafetyController. Time moves only when a test advances it.
/// </summary>
internal sealed class Rig : IDisposable
{
    public const string Stop = "f:0.00s:0.00";
    public const string Forward = "f:6.00s:0.00";

    public Rig(SimulatedPosture posture = SimulatedPosture.OnSide, double battery = 3.9, bool secondRobot = false)
    {
        Time = new FakeTimeProvider(new DateTimeOffset(2026, 12, 11, 22, 0, 0, TimeSpan.Zero));
        Transport = new SimulatedTransport(Time, new SimulatorOptions
        {
            Quiet = true,
            StartPosture = posture,
            StartBattery = battery,
            ScanDelay = TimeSpan.Zero,
            ConnectDelay = TimeSpan.Zero,
            WriteLatency = TimeSpan.Zero,
            SecondRobot = secondRobot,
        });
        Telemetry = new TelemetryMonitor(Time);
        Journal = new EventJournal(Time);
        Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time);
        Safety = new SafetyController(Connection, Telemetry, Journal, KeepAwake, Time);
        Health = new BalanceHealthMonitor(Telemetry, Time, Journal);
        Coach = new StartupCoach(Telemetry, Connection, Time, Journal);
        Transport.Bike.FrameReceived += text => Frames.Add((Time.GetUtcNow(), text));
    }

    public FakeTimeProvider Time { get; }

    public SimulatedTransport Transport { get; }

    public SimulatedBike Bike => Transport.Bike;

    public TelemetryMonitor Telemetry { get; }

    public EventJournal Journal { get; }

    public ConnectionManager Connection { get; }

    public SafetyController Safety { get; }

    public BalanceHealthMonitor Health { get; }

    public StartupCoach Coach { get; }

    public RecordingKeepAwake KeepAwake { get; } = new();

    /// <summary>Every frame the bike received, with the time it arrived.</summary>
    public List<(DateTimeOffset Time, string Text)> Frames { get; } = [];

    public IEnumerable<string> Texts => Frames.Select(f => f.Text);

    /// <summary>A position in <see cref="Frames"/>; frames after it are "since" the mark.</summary>
    public int Mark() => Frames.Count;

    public IReadOnlyList<(DateTimeOffset Time, string Text)> Since(int mark) => Frames.Skip(mark).ToList();

    public IEnumerable<string> TextsSince(int mark) => Frames.Skip(mark).Select(f => f.Text);

    public DateTimeOffset Now => Time.GetUtcNow();

    /// <summary>Moves the clock in 5 ms steps so every timer fires in order.</summary>
    public void Advance(int milliseconds)
    {
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 5)
        {
            Time.Advance(TimeSpan.FromMilliseconds(Math.Min(5, milliseconds - elapsed)));
        }
    }

    /// <summary>Advances while reporting <paramref name="intent"/> every 25 ms, as the app's input poller does.</summary>
    public void Hold(DriveIntent intent, int milliseconds)
    {
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 25)
        {
            Safety.ReportInput(intent);
            Advance(25);
        }
    }

    public void Release(int milliseconds = 100) => Hold(DriveIntent.None, milliseconds);

    public static DriveIntent Ahead => new(1, 0);

    public void Connect()
    {
        var found = Connection.ScanAsync().GetAwaiter().GetResult();
        Assert.Single(found);
        Assert.True(Connection.ConnectAsync(found[0]).GetAwaiter().GetResult());
        Advance(1000); // a full slow-tag cycle: PID values and battery arrive
    }

    public void ConnectAndArm(DriveMode mode = DriveMode.Bench)
    {
        Connect();
        var result = Safety.Arm(mode, confirmed: true);
        Assert.True(result.Success, result.Message);
        Release();
    }

    /// <summary>Asserts every frame was allowed and at least 50 ms after the previous one.</summary>
    public void AssertFramesWellFormed()
    {
        for (var i = 0; i < Frames.Count; i++)
        {
            Assert.Null(Devices.BalanceBike.BikeFrameCodec.ForbiddenReason(System.Text.Encoding.ASCII.GetBytes(Frames[i].Text)));
            if (i > 0)
            {
                Assert.True(Frames[i].Time - Frames[i - 1].Time >= TimeSpan.FromMilliseconds(50),
                    $"frames {i - 1} and {i} only {(Frames[i].Time - Frames[i - 1].Time).TotalMilliseconds} ms apart");
            }
        }
    }

    public void Dispose()
    {
        Safety.Dispose();
        Coach.Dispose();
        Health.Dispose();
        Transport.Dispose();
    }

    private sealed class Provider(IBikeTransport transport) : ITransportProvider
    {
        public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
    }
}

internal sealed class RecordingKeepAwake : IKeepAwake
{
    public List<bool> Calls { get; } = [];

    public bool Current => Calls.Count > 0 && Calls[^1];

    public void Set(bool keepAwake) => Calls.Add(keepAwake);
}
