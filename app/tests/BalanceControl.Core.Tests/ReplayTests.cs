using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>A recording played in the simulator: the same readings at the same pace, and no way to send anything to it.</summary>
public sealed class ReplayTests : IDisposable
{
    private static readonly string Example = Path.Combine(TestVectors.RepoRoot(), "protocol", "recording-example.jsonl");

    private readonly FakeTimeProvider _time = new();
    private readonly SimulatedTransport _transport;
    private readonly TelemetryMonitor _telemetry;
    private readonly EventJournal _journal;
    private readonly ConnectionManager _connection;
    private readonly SafetyController _safety;
    private readonly ReplayRobot _robot;

    public ReplayTests()
    {
        _transport = new SimulatedTransport(_time, new SimulatorOptions { Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.Zero });
        _telemetry = new TelemetryMonitor(_time);
        _journal = new EventJournal(_time);
        _connection = new ConnectionManager(new Provider(_transport), _telemetry, _journal, _time);
        _safety = new SafetyController(_connection, _telemetry, _journal, new RecordingKeepAwake(), _time);
        _robot = new ReplayRobot(_time, RecordingReader.ReadHeader(Example), RecordingReader.Read(Example));
        _transport.SetReplay(_robot);
        Assert.True(_connection.ConnectAsync(_transport.ReplayDevice!).GetAwaiter().GetResult());
    }

    public void Dispose()
    {
        _safety.Dispose();
        _transport.Dispose();
    }

    private void Advance(double seconds)
    {
        for (var i = 0; i < seconds * 100; i++)
        {
            _time.Advance(TimeSpan.FromMilliseconds(10));
        }
    }

    [Fact]
    public void It_shows_the_readings_again_at_their_pace()
    {
        var ended = 0;
        _robot.Ended += () => ended++;
        _robot.PlayFrom(0);
        Advance(5);
        Assert.Equal(5, _robot.Position, 0.05);
        Assert.Equal(Posture.Side, _telemetry.Snapshot().Posture);
        Advance(7.4); // in the run
        var now = _telemetry.Snapshot();
        Assert.Equal(3.1, now.Roll);
        Assert.Equal((4, -5), (now.Wheel, now.WheelB));
        Assert.True(now.IsLive);
        Advance(6);
        Assert.Equal((1, false), (ended, _robot.IsPlaying));

        var lines = RecordingReader.Read(Example).Count(l => l.Kind == "s");
        Assert.Equal(lines, _telemetry.Snapshot().FastCount);

        _robot.PlayFrom(12);
        Advance(0.5);
        Assert.True(_telemetry.Snapshot().FastCount > lines);
        Assert.Contains(_robot.Story, l => l.Kind == "tx" && l.Text("name") == "start");
    }

    [Fact]
    public void Nothing_can_be_sent_to_it()
    {
        _robot.PlayFrom(0);
        Advance(5);
        Assert.Equal(CommandSupport.MonitorOnly, _robot.Profile.Commands);
        Assert.False(_safety.SetSupervised(true, confirmed: true).Success);
        Assert.False(_safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        _safety.RequestStart("test");
        _safety.EmergencyStop("test");
        Advance(9);
        Assert.DoesNotContain(_journal.Snapshot(), e => e.Category == EventCategory.Transmit);
        Assert.False(_safety.Status.IsArmed);
        Assert.Equal(0, _safety.Status.TxCount);
    }

    [Fact]
    public void What_cannot_be_played_says_why()
    {
        var header = RecordingReader.ReadHeader(Example);
        Assert.Contains("USB", Assert.Throws<RecordingException>(() => new ReplayRobot(_time, header, [])).Message, StringComparison.Ordinal);
        Assert.Throws<RecordingException>(() => new ReplayRobot(_time, header with { Robot = "toaster" }, RecordingReader.Read(Example)));
    }

    private sealed class Provider(IBikeTransport transport) : ITransportProvider
    {
        public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
    }
}
