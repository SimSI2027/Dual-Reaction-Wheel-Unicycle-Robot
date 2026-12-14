using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>A link whose writes the test decides: pending, failing or acknowledged.</summary>
internal sealed class FakeLink(DiscoveredBike bike) : IBikeLink
{
    public DiscoveredBike Bike { get; } = bike;

    public bool Connected { get; set; } = true;

    public bool IsConnected => Connected;

    public int? Mtu => 247;

    public bool Disposed { get; private set; }

    /// <summary>Every frame handed to the link, in order.</summary>
    public List<string> Written { get; } = [];

    /// <summary>The result of each write; null (default) acknowledges at once.</summary>
    public Func<DriveFrame, Task>? OnWrite { get; set; }

    public event EventHandler<PacketReceivedEventArgs>? PacketReceived;

    public Action<FakeLink>? OnListen { get; init; }

    private EventHandler<ConnectionLostEventArgs>? _lost;

    public event EventHandler<ConnectionLostEventArgs>? ConnectionLost
    {
        add
        {
            OnListen?.Invoke(this); // before the handler is in place: the moment nobody hears it
            _lost += value;
        }
        remove => _lost -= value;
    }

    public Task WriteFrameAsync(DriveFrame frame, CancellationToken cancellationToken)
    {
        Written.Add(frame.Text);
        return OnWrite?.Invoke(frame) ?? Task.CompletedTask;
    }

    public void Feed(byte[] packet)
    {
        if (Connected)
        {
            PacketReceived?.Invoke(this, new PacketReceivedEventArgs(packet));
        }
    }

    public void Drop()
    {
        Connected = false;
        _lost?.Invoke(this, new ConnectionLostEventArgs("dropped by the test"));
    }

    public ValueTask DisposeAsync()
    {
        Connected = false;
        Disposed = true;
        return ValueTask.CompletedTask;
    }
}

/// <summary>Finds the devices the test lists and hands out a new <see cref="FakeLink"/> per connect.</summary>
internal sealed class FakeTransport(params DiscoveredBike[] devices) : IBikeTransport
{
    public List<FakeLink> Links { get; } = [];

    public FakeLink Last => Links[^1];

    public bool Reachable { get; set; } = true;

    public bool IsSimulated { get; } = devices[0].IsSimulated;

    /// <summary>The next link is already dead when it is handed over, and never says so.</summary>
    public bool DeadOnArrival { get; set; }

    /// <summary>What happens the moment somebody listens for a lost link.</summary>
    public Action<FakeLink>? OnListen { get; set; }

    public TransportKind Kind => TransportKind.BluetoothLe;

    public Task<TransportAvailability> CheckAvailabilityAsync(CancellationToken cancellationToken) =>
        Task.FromResult(TransportAvailability.Ready);

    public Task<IReadOnlyList<DiscoveredBike>> ScanAsync(TimeSpan duration, Action<DiscoveredBike>? found, CancellationToken cancellationToken) =>
        Task.FromResult<IReadOnlyList<DiscoveredBike>>(devices);

    public Task<IBikeLink> ConnectAsync(DiscoveredBike bike, CancellationToken cancellationToken)
    {
        if (!Reachable)
        {
            return Task.FromException<IBikeLink>(new LinkException("not reachable"));
        }

        var link = new FakeLink(bike) { Connected = !DeadOnArrival, OnListen = OnListen };
        Links.Add(link);
        return Task.FromResult<IBikeLink>(link);
    }
}

/// <summary>The bike's profile, except that building a frame can be made to throw.</summary>
internal sealed class FaultyProfile : IDeviceProfile
{
    private readonly IDeviceProfile _inner = BalanceBikeProfile.Instance;

    /// <summary>When set, building a movement frame throws (as a bug in a profile would).</summary>
    public bool ThrowOnMovement { get; set; }

    public string Id => "faulty-test-profile";

    public string DisplayName => _inner.DisplayName;

    public string ShortName => _inner.ShortName;

    public string Summary => _inner.Summary;

    public CommandSupport Commands => CommandSupport.Verified;

    public string? CommandNote => null;

    public BalanceHealthOptions? Health => _inner.Health;

    public StartupRules? Startup => _inner.Startup;

    public TransportKind Transport => _inner.Transport;

    public BleLayout? Ble => _inner.Ble;

    public DeviceCaps Caps => _inner.Caps;

    public DeviceSafetyRules Rules => _inner.Rules;

    public TelemetryLabels Labels => _inner.Labels;

    public IReadOnlyList<ModeInfo> Modes => _inner.Modes;

    public IReadOnlyList<string> TuningTags => _inner.TuningTags;

    public TuningSnapshot? RecordedTuning => _inner.RecordedTuning;

    public string BatteryTag => _inner.BatteryTag;

    public bool Matches(DeviceAdvertisement advertisement) => false;

    public TelemetryPacket ParseTelemetry(ReadOnlySpan<byte> packet) => _inner.ParseTelemetry(packet);

    public string FormatFrame(DriveCommand command) => _inner.FormatFrame(command);

    public byte[] BuildFrame(DriveCommand command) =>
        ThrowOnMovement && !command.IsStop ? throw new InvalidOperationException("profile bug") : _inner.BuildFrame(command);

    public string? ForbiddenReason(ReadOnlySpan<byte> frame) => _inner.ForbiddenReason(frame);

    public string DescribeTag(string tag) => _inner.DescribeTag(tag);

    public int BatteryPercent(double reading) => _inner.BatteryPercent(reading);
}

/// <summary>
/// Like <see cref="Rig"/>, but with <see cref="FakeLink"/>s, so a test controls each write. A quiet
/// simulated bike only produces the telemetry; it never receives the frames.
/// </summary>
internal sealed class FakeRig : IDisposable
{
    private readonly SimulatedBike _source;

    public FakeRig(IDeviceProfile? profile = null, int devices = 1, bool real = false, IStopMarker? marker = null, IRobotLocks? locks = null)
    {
        Time = new FakeTimeProvider(new DateTimeOffset(2026, 12, 12, 9, 0, 0, TimeSpan.Zero));
        Profile = profile ?? BalanceBikeProfile.Instance;
        Devices = [.. Enumerable.Range(0, devices).Select(i => new DiscoveredBike($"@TEST{i}", 0x0A0000000000UL + (ulong)i, -60, !real, Profile))];
        Transport = new FakeTransport(Devices);
        Telemetry = new TelemetryMonitor(Time);
        Journal = new EventJournal(Time);
        Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time, locks: locks);
        Safety = new SafetyController(Connection, Telemetry, Journal, new RecordingKeepAwake(), Time, marker: marker);
        _source = new SimulatedBike(Time, new SimulatorOptions { Quiet = true, StartBattery = 3.9 });
        _source.PacketProduced += packet =>
        {
            if (Transport.Links.Count > 0)
            {
                Transport.Last.Feed(packet);
            }
        };
    }

    public FakeTimeProvider Time { get; }

    public IDeviceProfile Profile { get; }

    public DiscoveredBike[] Devices { get; }

    public FakeTransport Transport { get; }

    public TelemetryMonitor Telemetry { get; }

    public EventJournal Journal { get; }

    public ConnectionManager Connection { get; }

    public SafetyController Safety { get; }

    public FakeLink Link => Transport.Last;

    public void Advance(int milliseconds)
    {
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 5)
        {
            Time.Advance(TimeSpan.FromMilliseconds(Math.Min(5, milliseconds - elapsed)));
        }
    }

    public void Hold(DriveIntent intent, int milliseconds)
    {
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 25)
        {
            Safety.ReportInput(intent);
            Advance(25);
        }
    }

    public void Connect(int device = 0)
    {
        Assert.True(Connection.ConnectAsync(Devices[device]).GetAwaiter().GetResult());
        Advance(1000);
    }

    public bool TryConnect() => Connection.ConnectAsync(Devices[0]).GetAwaiter().GetResult();

    public bool Disconnect() => Safety.DisconnectAsync().GetAwaiter().GetResult();

    public void ConnectAndArm()
    {
        Connect();
        var result = Safety.Arm(DriveMode.Bench, confirmed: true);
        Assert.True(result.Success, result.Message);
        Hold(DriveIntent.None, 100);
    }

    public void Dispose()
    {
        Safety.Dispose();
        _source.Dispose();
    }

    private sealed class Provider(IBikeTransport transport) : ITransportProvider
    {
        public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
    }
}
