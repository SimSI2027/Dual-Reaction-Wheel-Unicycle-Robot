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

    /// <summary>Answers that never come or come late, and a link that is full (F6). They stay through a new connection, but for the one lost answer.</summary>
    public SimulatedLinkFaults Faults { get; } = new();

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

/// <summary>
/// What can go wrong on the way between the PC and the robot's Bluetooth module (F6; bench day 8, run 3). The simulated link follows Bluetooth's
/// own rule for a write with response: one at a time. The next is sent only when the one before was answered, so an answer that never comes holds
/// every later write back, and <see cref="GivenUpAfter"/> later Bluetooth drops the link. The app giving up its wait frees nothing: only a new
/// connection has a free line.
/// </summary>
public sealed class SimulatedLinkFaults
{
    /// <summary>How long Bluetooth waits for an answer before it drops the link (the attribute protocol's rule).</summary>
    public static readonly TimeSpan GivenUpAfter = TimeSpan.FromSeconds(30);

    /// <summary>The answer to this write, counted from now (1: the next), never comes. 0: every write is answered.</summary>
    public int LoseAnswerOfWrite { get; set; }

    /// <summary>The frame whose answer is lost reaches the robot all the same (the answer was lost, not the frame).</summary>
    public bool LostAnswersFrameArrives { get; set; }

    /// <summary>A slow link: every frame arrives this much later, and its answer as much later again.</summary>
    public TimeSpan Slow { get; set; }

    /// <summary>
    /// A full link. Bytes a second the radio carries from the robot to the PC; 0: no limit. What the robot sends beyond it waits in its
    /// Bluetooth module, which holds <see cref="ModuleHolds"/> bytes: the answer to a write waits there behind the data, and when the module is full
    /// the newest bytes, an answer among them, are lost. A model of the cheapest kind of module, not a measurement of the robot's.
    /// </summary>
    public int RadioCarries { get; set; }

    /// <summary>
    /// Writes go without response, as the app writes to the unicycle since flight 1 (BleLayout.WithoutResponse): the frame goes to the robot and
    /// nothing comes back for it, so no answer can wait behind the robot's data or be lost with it. The robot's data shares the radio as before.
    /// </summary>
    public bool WritesWithoutResponse { get; set; }

    public int ModuleHolds { get; set; } = 256;

    /// <summary>Bytes waiting in the module now.</summary>
    public int Waiting { get; internal set; }

    /// <summary>Bytes of the robot's data that the full module dropped.</summary>
    public long DataLost { get; internal set; }

    /// <summary>Answers that the full module dropped.</summary>
    public int AnswersLost { get; internal set; }

    /// <summary>Writes that wait behind one that was not answered.</summary>
    public int HeldBack { get; internal set; }
}

/// <summary>A connection to a simulated robot. Writes go to its firmware-like parser, one at a time as Bluetooth sends them.</summary>
public sealed class SimulatedBikeLink : IBikeLink
{
    private static readonly TimeSpan RadioStep = TimeSpan.FromMilliseconds(20);

    /// <summary>The room an answer needs in a full module.</summary>
    private const int AnswerBytes = 5;

    private readonly SimulatedTransport _transport;
    private readonly ISimulatedDevice _device;
    private readonly object _line = new();
    private readonly Queue<byte[]> _module = new(); // the robot's bytes that wait for the radio; an empty array stands for an answer
    private readonly List<TaskCompletionSource<bool>> _answers = [];
    private Task _last = Task.CompletedTask; // the write under way, with those that wait behind it
    private ITimer? _radio;
    private double _credit;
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

    public Task WriteFrameAsync(DriveFrame frame, CancellationToken cancellationToken)
    {
        if (!_connected)
        {
            throw new LinkException("Not connected.");
        }

        if (Bike.Profile.Commands == CommandSupport.MonitorOnly)
        {
            throw new LinkException("This device is monitor only: there is no transmit path.");
        }

        Task write;
        lock (_line)
        {
            write = _last = SendInTurnAsync(_last, frame);
        }

        if (write.IsCompleted || !cancellationToken.CanBeCanceled)
        {
            return write;
        }

        // Whoever stops waiting takes nothing out of the line: the write stays where it is, and its end is looked at here.
        _ = write.ContinueWith(static t => _ = t.Exception, CancellationToken.None, TaskContinuationOptions.OnlyOnFaulted, TaskScheduler.Default);
        return write.WaitAsync(cancellationToken);
    }

    private async Task SendInTurnAsync(Task before, DriveFrame frame)
    {
        var faults = _transport.Faults;
        if (!before.IsCompleted)
        {
            faults.HeldBack++;
            try
            {
                await before.ConfigureAwait(false);
            }
            catch (Exception)
            {
                // Whatever became of the write before: this one is next.
            }
            finally
            {
                faults.HeldBack--;
            }
        }

        var time = _transport.Time;
        var latency = _transport.Bike.Options.WriteLatency + faults.Slow;
        if (latency > TimeSpan.Zero)
        {
            await Task.Delay(latency, time).ConfigureAwait(false);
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

        var lost = faults.LoseAnswerOfWrite > 0 && --faults.LoseAnswerOfWrite == 0;
        if (!lost || faults.LostAnswersFrameArrives)
        {
            _device.Receive(frame.Bytes.Span);
        }

        if (!lost && faults.RadioCarries > 0 && !faults.WritesWithoutResponse)
        {
            lost = !await AnswerThroughModuleAsync().ConfigureAwait(false);
        }

        if (lost)
        {
            // No answer: Bluetooth sends nothing more on this connection, and drops it when its patience is over.
            await Task.Delay(SimulatedLinkFaults.GivenUpAfter, time).ConfigureAwait(false);
            if (_connected)
            {
                Close();
                ConnectionLost?.Invoke(this, new ConnectionLostEventArgs("The simulated link dropped: a write got no answer for 30 s."));
            }

            throw new LinkException("The write was not answered.");
        }

        if (faults.Slow > TimeSpan.Zero)
        {
            await Task.Delay(faults.Slow, time).ConfigureAwait(false);
        }
    }

    public ValueTask DisposeAsync()
    {
        Close();
        return ValueTask.CompletedTask;
    }

    // ---- a full link: the robot's bytes and the answers share the module and the radio ----

    private void OnPacket(byte[] packet)
    {
        if (!_connected)
        {
            return;
        }

        var faults = _transport.Faults;
        if (faults.RadioCarries <= 0)
        {
            PacketReceived?.Invoke(this, new PacketReceivedEventArgs(packet));
            return;
        }

        lock (_module)
        {
            _radio ??= _transport.Time.CreateTimer(_ => Carry(), null, RadioStep, RadioStep);
            if (faults.Waiting + packet.Length > faults.ModuleHolds)
            {
                faults.DataLost += packet.Length;
                return;
            }

            faults.Waiting += packet.Length;
            _module.Enqueue(packet);
        }
    }

    /// <summary>True when the answer got through; false when the module was full and dropped it.</summary>
    private Task<bool> AnswerThroughModuleAsync()
    {
        var faults = _transport.Faults;
        var answer = new TaskCompletionSource<bool>();
        lock (_module)
        {
            if (faults.Waiting + AnswerBytes > faults.ModuleHolds)
            {
                faults.AnswersLost++;
                return Task.FromResult(false);
            }

            _answers.Add(answer);
            _module.Enqueue([]);
        }

        return answer.Task;
    }

    private void Carry()
    {
        var faults = _transport.Faults;
        List<byte[]> carried = [];
        List<TaskCompletionSource<bool>> answered = [];
        lock (_module)
        {
            _credit = Math.Min(_credit + (faults.RadioCarries * RadioStep.TotalSeconds), Math.Max(faults.RadioCarries * RadioStep.TotalSeconds, 20));
            while (_module.Count > 0 && _module.Peek().Length <= _credit)
            {
                var next = _module.Dequeue();
                if (next.Length == 0)
                {
                    answered.Add(_answers[0]);
                    _answers.RemoveAt(0);
                    continue;
                }

                _credit -= next.Length;
                faults.Waiting -= next.Length;
                carried.Add(next);
            }
        }

        foreach (var packet in carried)
        {
            if (_connected)
            {
                PacketReceived?.Invoke(this, new PacketReceivedEventArgs(packet));
            }
        }

        foreach (var answer in answered)
        {
            answer.TrySetResult(true);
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
        _radio?.Dispose();
        lock (_module)
        {
            _transport.Faults.Waiting = 0;
            _module.Clear();
        }

        _transport.Closed(this);
    }
}
