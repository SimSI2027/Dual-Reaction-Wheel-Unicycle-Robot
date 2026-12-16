using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;

namespace BalanceControl.Simulator;

/// <summary>Demo mode: finds and connects to the simulated robots instead of real ones.</summary>
public sealed class SimulatedTransport : IBikeTransport, IDisposable
{
    private readonly TimeProvider _time;
    private readonly Random _random;
    private SimulatedBikeLink? _link;

    public SimulatedTransport(TimeProvider time, SimulatorOptions? options = null)
    {
        _time = time;
        Bike = new SimulatedBike(time, options);
        _random = new Random(Bike.Options.Seed + 1);
        if (Bike.Options.SecondRobot)
        {
            // A second device type, standing and balancing, that may only be watched.
            SecondRobot = new SimulatedBike(
                time,
                new SimulatorOptions
                {
                    Seed = Bike.Options.Seed + 11,
                    StartPosture = SimulatedPosture.Balancing,
                    StartBattery = 4.02,
                    Quiet = Bike.Options.Quiet,
                    ConnectDelay = Bike.Options.ConnectDelay,
                    WriteLatency = Bike.Options.WriteLatency,
                },
                SimulatedMonitorProfile.DeviceName,
                address: 0x0A5E00000B07,
                SimulatedMonitorProfile.Instance);
        }

        if (Bike.Options.Unicycle)
        {
            Unicycle = new SimulatedUnicycle(time, quiet: Bike.Options.Quiet, seed: Bike.Options.Seed + 24);
        }
    }

    public SimulatedBike Bike { get; }

    /// <summary>The monitor-only demo robot, when <see cref="SimulatorOptions.SecondRobot"/> is set.</summary>
    public SimulatedBike? SecondRobot { get; }

    /// <summary>The dual-reaction-wheel unicycle, when <see cref="SimulatorOptions.Unicycle"/> is set.</summary>
    public SimulatedUnicycle? Unicycle { get; }

    /// <summary>A recording that is being played, when there is one. It is found and connected to like any other robot.</summary>
    public ReplayRobot? Replay { get; private set; }

    /// <summary>Puts in another recording, or none. The last one ends.</summary>
    public void SetReplay(ReplayRobot? replay)
    {
        var old = Replay;
        Replay = replay;
        old?.Dispose();
    }

    /// <summary>How the replay is connected to.</summary>
    public DiscoveredBike? ReplayDevice => Replay is { } replay ? Discovered(replay) : null;

    public bool IsSimulated => true;

    public TransportKind Kind => TransportKind.BluetoothLe;

    /// <summary>The live link, if connected (tests and the demo page).</summary>
    public SimulatedBikeLink? Link => _link;

    /// <summary>The next <paramref name="count"/> writes fail, as on a flaky Bluetooth link.</summary>
    public int FailNextWrites { get; set; }

    public Task<TransportAvailability> CheckAvailabilityAsync(CancellationToken cancellationToken) =>
        Task.FromResult(TransportAvailability.Ready);

    public async Task<IReadOnlyList<DiscoveredBike>> ScanAsync(
        TimeSpan duration, Action<DiscoveredBike>? found, CancellationToken cancellationToken)
    {
        var delay = Bike.Options.ScanDelay < duration ? Bike.Options.ScanDelay : duration;
        if (delay > TimeSpan.Zero)
        {
            await Task.Delay(delay, _time, cancellationToken).ConfigureAwait(false);
        }

        var result = new List<DiscoveredBike>();
        foreach (var device in Devices())
        {
            if (device.InRange)
            {
                var discovered = Discovered(device);
                found?.Invoke(discovered);
                result.Add(discovered);
            }
        }

        return result;
    }

    public async Task<IBikeLink> ConnectAsync(DiscoveredBike bike, CancellationToken cancellationToken)
    {
        if (Bike.Options.ConnectDelay > TimeSpan.Zero)
        {
            await Task.Delay(Bike.Options.ConnectDelay, _time, cancellationToken).ConfigureAwait(false);
        }

        var device = Devices().FirstOrDefault(d => d.Address == bike.Address);
        if (device is null || !device.InRange)
        {
            throw new LinkException("The simulated device is out of range.");
        }

        var link = new SimulatedBikeLink(this, device, Discovered(device));
        _link = link;
        return link;
    }

    private IEnumerable<ISimulatedDevice> Devices()
    {
        yield return Bike;
        if (Unicycle is not null)
        {
            yield return Unicycle;
        }

        if (SecondRobot is not null)
        {
            yield return SecondRobot;
        }

        if (Replay is not null)
        {
            yield return Replay;
        }
    }

    internal void Closed(SimulatedBikeLink link)
    {
        if (ReferenceEquals(_link, link))
        {
            _link = null;
        }
    }

    internal TimeProvider Time => _time;

    private DiscoveredBike Discovered(ISimulatedDevice device)
    {
        var rssi = ReferenceEquals(device, Bike) ? -58 + _random.Next(-4, 5) : -71 + _random.Next(-3, 4);
        return new DiscoveredBike(device.Name, device.Address, rssi, IsSimulated: true, device.Profile);
    }

    public void Dispose()
    {
        Bike.Dispose();
        SecondRobot?.Dispose();
        Unicycle?.Dispose();
        Replay?.Dispose();
    }
}

/// <summary>A connection to a simulated robot. Writes go to its firmware-like parser.</summary>
public sealed class SimulatedBikeLink : IBikeLink
{
    private readonly SimulatedTransport _transport;
    private readonly ISimulatedDevice _device;
    private bool _connected = true;

    internal SimulatedBikeLink(SimulatedTransport transport, ISimulatedDevice device, DiscoveredBike bike)
    {
        _transport = transport;
        _device = device;
        Bike = bike;
        device.PacketProduced += OnPacket;
        device.LinkDropped += OnDropped;
    }

    public DiscoveredBike Bike { get; }

    public bool IsConnected => _connected;

    public int? Mtu => 247;

    public event EventHandler<PacketReceivedEventArgs>? PacketReceived;

    public event EventHandler<ConnectionLostEventArgs>? ConnectionLost;

    public async Task WriteFrameAsync(DriveFrame frame, CancellationToken cancellationToken)
    {
        if (!_connected)
        {
            throw new LinkException("Not connected.");
        }

        if (Bike.Profile.Commands == CommandSupport.MonitorOnly)
        {
            throw new LinkException("This device is monitor only: there is no transmit path.");
        }

        var latency = _transport.Bike.Options.WriteLatency;
        if (latency > TimeSpan.Zero)
        {
            await Task.Delay(latency, _transport.Time, cancellationToken).ConfigureAwait(false);
        }

        if (_transport.FailNextWrites > 0)
        {
            _transport.FailNextWrites--;
            throw new LinkException("Simulated write failure (GATT error).");
        }

        if (!_connected)
        {
            throw new LinkException("Not connected.");
        }

        _device.Receive(frame.Bytes.Span);
    }

    public ValueTask DisposeAsync()
    {
        Close();
        return ValueTask.CompletedTask;
    }

    private void OnPacket(byte[] packet)
    {
        if (_connected)
        {
            PacketReceived?.Invoke(this, new PacketReceivedEventArgs(packet));
        }
    }

    private void OnDropped()
    {
        if (!_connected)
        {
            return;
        }

        Close();
        ConnectionLost?.Invoke(this, new ConnectionLostEventArgs("The simulated device went out of range."));
    }

    private void Close()
    {
        _connected = false;
        _device.PacketProduced -= OnPacket;
        _device.LinkDropped -= OnDropped;
        _transport.Closed(this);
    }
}
