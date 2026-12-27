using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.Core.Link;

public enum ConnectionPhase
{
    /// <summary>Nothing connected, nothing running.</summary>
    Idle,
    Scanning,
    NoBikeFound,
    BluetoothUnavailable,
    Connecting,
    Connected,

    /// <summary>The link dropped; trying to get it back (lands disarmed).</summary>
    Reconnecting,

    /// <summary>The link dropped and could not be restored.</summary>
    Lost,

    /// <summary>A connection attempt failed.</summary>
    Failed,
}

/// <summary>
/// Scans, connects and reconnects. Feeds every notification to the <see cref="TelemetryMonitor"/>.
/// It never transmits: frames go only through the SafetyController, which also owns disconnecting
/// (a stop is sent before any connection is closed).
/// </summary>
public sealed class ConnectionManager : IAsyncDisposable
{
    public static readonly TimeSpan ScanDuration = TimeSpan.FromSeconds(8);
    public static readonly TimeSpan ConnectTimeout = TimeSpan.FromSeconds(15);
    public static readonly TimeSpan ReconnectWindow = TimeSpan.FromSeconds(30);
    public static readonly TimeSpan ReconnectInterval = TimeSpan.FromSeconds(2);

    /// <summary>
    /// After the app closed a link itself (<see cref="Remake"/>), it waits this long before it connects again, so that Bluetooth has let
    /// go of the old connection: one that is taken up again at once would still have the unanswered write in its line. Twice as long each
    /// time it has to do so again within <see cref="RemakeMemory"/>, up to <see cref="RemakePauseMost"/>.
    /// </summary>
    public static readonly TimeSpan RemakePause = TimeSpan.FromMilliseconds(500);
    public static readonly TimeSpan RemakePauseMost = TimeSpan.FromSeconds(4);
    public static readonly TimeSpan RemakeMemory = TimeSpan.FromSeconds(20);

    private readonly object _gate = new();
    private readonly ITransportProvider _transports;
    private readonly TelemetryMonitor _telemetry;
    private readonly EventJournal _journal;
    private readonly TimeProvider _time;
    private readonly ILogger _logger;
    private readonly List<DiscoveredBike> _discovered = [];
    private IBikeLink? _link;
    private CancellationTokenSource? _reconnect;
    private CancellationTokenSource? _scan;
    private readonly IRobotLocks? _locks;
    private IDisposable? _held; // the right to control Bike; kept while reconnecting
    private long _lastMalformedLog;
    private long _packetFailures;
    private long? _remadeAt;
    private TimeSpan _remakePause;
    private CancellationTokenSource? _pause; // the wait before the next attempt

    public ConnectionManager(
        ITransportProvider transports,
        TelemetryMonitor telemetry,
        EventJournal journal,
        TimeProvider time,
        ILogger<ConnectionManager>? logger = null,
        IRobotLocks? locks = null)
    {
        _locks = locks;
        _transports = transports;
        _telemetry = telemetry;
        _journal = journal;
        _time = time;
        _logger = logger ?? NullLogger<ConnectionManager>.Instance;
    }

    /// <summary>Raised on any change of phase, discovered bikes or connected bike.</summary>
    public event EventHandler? Changed;

    internal event EventHandler<IBikeLink>? LinkUp;

    internal event EventHandler<string>? LinkDown;

    /// <summary>
    /// Set by the safety controller: true while a stop is still owed to the device. Reconnecting then
    /// does not give up after <see cref="ReconnectWindow"/>, because the device keeps its last command.
    /// </summary>
    internal Func<bool>? StopOwed { get; set; }

    /// <summary>When the current link came up (a timestamp of the time provider); null when not connected.</summary>
    public long? LinkUpAt { get; private set; }

    public ConnectionPhase Phase { get; private set; } = ConnectionPhase.Idle;

    /// <summary>A short, plain explanation of the current phase (errors in particular).</summary>
    public string? Detail { get; private set; }

    /// <summary>The bike connected now, or the last one (kept while reconnecting).</summary>
    public DiscoveredBike? Bike { get; private set; }

    public bool IsSimulated => _transports.Current.Any(t => t.IsSimulated);

    public bool AutoReconnect { get; set; } = true;

    /// <summary>
    /// Pause between reconnect attempts. The start guide shortens it while it waits for the device
    /// to be switched on again, so the link is back before the control loop starts.
    /// </summary>
    public TimeSpan RetryInterval { get; set; } = ReconnectInterval;

    /// <summary>
    /// Set by the start guide while it waits for the device to be switched on again: the operator
    /// decides how long that takes, so reconnecting does not give up after <see cref="ReconnectWindow"/>.
    /// </summary>
    public bool KeepReconnecting { get; set; }

    /// <summary>
    /// Set by the safety controller while a robot holds its place without a link (open firmware 2.9.1 on): until this moment the app connects again
    /// whatever <see cref="AutoReconnect"/> says, with <see cref="HurryInterval"/> between two attempts.
    /// </summary>
    internal long? HurryUntil { get; set; }

    internal static readonly TimeSpan HurryInterval = TimeSpan.FromMilliseconds(200);

    private bool Hurries => HurryUntil is { } until && _time.GetTimestamp() < until;

    public int? Mtu => _link?.Mtu;

    public IReadOnlyList<DiscoveredBike> Discovered
    {
        get
        {
            lock (_gate)
            {
                return _discovered.ToList();
            }
        }
    }

    internal IBikeLink? Link
    {
        get
        {
            lock (_gate)
            {
                return _link;
            }
        }
    }

    public bool IsConnected => Link is { IsConnected: true };

    public bool IsBusy => Phase is ConnectionPhase.Scanning or ConnectionPhase.Connecting or ConnectionPhase.Reconnecting;

    public async Task<IReadOnlyList<DiscoveredBike>> ScanAsync(CancellationToken cancellationToken = default)
    {
        if (IsBusy || IsConnected)
        {
            return Discovered;
        }

        var transports = _transports.Current;
        using var scan = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        _scan = scan;
        lock (_gate)
        {
            _discovered.Clear();
        }

        SetPhase(ConnectionPhase.Scanning, "Looking for devices nearby…");
        _journal.Add(EventCategory.Connection, EventSeverity.Info,
            IsSimulated ? "Scanning (demo mode)" : "Scanning for devices");
        try
        {
            var ready = new List<IBikeTransport>();
            var unavailable = TransportAvailability.Unknown;
            foreach (var transport in transports)
            {
                var availability = await transport.CheckAvailabilityAsync(scan.Token).ConfigureAwait(false);
                if (availability == TransportAvailability.Ready)
                {
                    ready.Add(transport);
                }
                else
                {
                    unavailable = availability;
                }
            }

            if (ready.Count == 0)
            {
                var message = unavailable switch
                {
                    TransportAvailability.RadioOff => "Bluetooth is off. Turn it on in Windows Settings.",
                    TransportAvailability.NoAdapter => "No Bluetooth adapter found on this PC.",
                    _ => "Bluetooth is not available.",
                };
                _journal.Add(EventCategory.Connection, EventSeverity.Warning, message);
                SetPhase(ConnectionPhase.BluetoothUnavailable, message);
                return [];
            }

            var results = await Task.WhenAll(ready.Select(t => t.ScanAsync(ScanDuration, OnFound, scan.Token)))
                .ConfigureAwait(false);
            foreach (var bike in results.SelectMany(r => r))
            {
                OnFound(bike);
            }

            var list = Discovered;
            _journal.Add(EventCategory.Connection, EventSeverity.Info,
                list.Count == 0 ? "No device found" : $"Found {list.Count} device(s)",
                string.Join(", ", list.Select(b => $"{b.Name} {b.MaskedAddress} {b.Rssi} dBm")));
            if (Phase == ConnectionPhase.Scanning)
            {
                // A connect started from the list while the scan ran owns the phase now.
                SetPhase(
                    list.Count == 0 ? ConnectionPhase.NoBikeFound : ConnectionPhase.Idle,
                    list.Count == 0 ? "Nothing found. Switch the robot on and keep it within a few metres." : null);
            }

            return list;
        }
        catch (OperationCanceledException)
        {
            if (Phase == ConnectionPhase.Scanning)
            {
                SetPhase(ConnectionPhase.Idle, null);
            }

            return Discovered;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Scan failed");
            _journal.Add(EventCategory.Connection, EventSeverity.Error, "Scan failed", ex.Message);
            SetPhase(ConnectionPhase.Failed, "The scan did not work. Check that Bluetooth is on, then try again.");
            return [];
        }
        finally
        {
            _scan = null;
        }
    }

    public void CancelScan() => _scan?.Cancel();

    public async Task<bool> ConnectAsync(DiscoveredBike bike, CancellationToken cancellationToken = default)
    {
        if (IsConnected || Phase is ConnectionPhase.Connecting)
        {
            return IsConnected;
        }

        CancelScan();
        EndReconnect();
        Release();
        Bike = bike;
        if (!bike.IsSimulated && _locks is not null)
        {
            _held = _locks.TryTake(bike);
            if (_held is null)
            {
                _journal.Add(EventCategory.Connection, EventSeverity.Warning, $"Did not connect to {bike.Name}",
                    "Another program on this PC is controlling it.");
                SetPhase(ConnectionPhase.Failed, $"Another program on this PC is controlling this {bike.Profile.ShortName}. Close it, then try again.");
                return false;
            }
        }

        SetPhase(ConnectionPhase.Connecting, $"Connecting to {bike.Name}…");
        _journal.Add(EventCategory.Connection, EventSeverity.Info, $"Connecting to {bike.Name}", bike.MaskedAddress);
        try
        {
            var link = await OpenAsync(bike, cancellationToken).ConfigureAwait(false);
            return await AttachAsync(link).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Connect failed");
            _journal.Add(EventCategory.Connection, EventSeverity.Error, $"Could not connect to {bike.Name}", ex.Message);
            Release();
            SetPhase(ConnectionPhase.Failed, $"Could not connect. Check that the {bike.Profile.ShortName} is on and nearby, then try again.");
            return false;
        }
    }

    /// <summary>Closes the link. Internal: the SafetyController sends stop first.</summary>
    internal async Task DisconnectAsync(string reason)
    {
        EndReconnect();
        IBikeLink? link;
        lock (_gate)
        {
            link = _link;
            _link = null;
            LinkUpAt = null;
        }

        if (link is not null)
        {
            Detach(link);
            try
            {
                await link.DisposeAsync().ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Disconnect failed");
            }

            _journal.Add(EventCategory.Connection, EventSeverity.Info, $"Disconnected ({reason})");
        }

        Release();
        SetPhase(ConnectionPhase.Idle, null);
    }

    public async ValueTask DisposeAsync()
    {
        await DisconnectAsync("closing").ConfigureAwait(false);
    }

    /// <summary>The operator does not want to wait for the device any longer.</summary>
    public void CancelReconnect()
    {
        EndReconnect();
        if (Phase == ConnectionPhase.Reconnecting && Bike is { } bike)
        {
            Release();
            _journal.Add(EventCategory.Connection, EventSeverity.Info, "Reconnecting stopped");
            SetPhase(ConnectionPhase.Lost, $"Connection lost. The app is not trying to reconnect. If the {bike.Profile.ShortName} is moving, switch it off.");
        }
    }

    private void EndReconnect()
    {
        var cts = Interlocked.Exchange(ref _reconnect, null);
        cts?.Cancel();
        cts?.Dispose();
    }

    private void Release() => Interlocked.Exchange(ref _held, null)?.Dispose();

    private async Task<IBikeLink> OpenAsync(DiscoveredBike bike, CancellationToken cancellationToken)
    {
        using var timeout = new CancellationTokenSource(ConnectTimeout, _time);
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken, timeout.Token);
        var transport = _transports.Current.FirstOrDefault(
                t => t.IsSimulated == bike.IsSimulated && t.Kind == bike.Profile.Transport)
            ?? throw new LinkException($"No {bike.Profile.Transport} transport is available.");
        var connecting = transport.ConnectAsync(bike, linked.Token);
        try
        {
            return await connecting.WaitAsync(ConnectTimeout, _time, cancellationToken).ConfigureAwait(false);
        }
        catch
        {
            _ = DiscardAsync(connecting);
            throw;
        }
    }

    /// <summary>
    /// An attempt we gave up on can still end later. Its failure must be observed (an unobserved
    /// one fires the app's emergency stop), and a link that opens late must be closed.
    /// </summary>
    private async Task DiscardAsync(Task<IBikeLink> abandoned)
    {
        try
        {
            var link = await abandoned.ConfigureAwait(false);
            await link.DisposeAsync().ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Abandoned connect attempt ended");
        }
    }

    /// <summary>
    /// Makes <paramref name="link"/> the one link. If another attempt (a reconnect racing a manual
    /// connect) already attached one, the newcomer is closed instead: two live links would feed
    /// telemetry twice and leave one of them unowned.
    /// </summary>
    internal async Task<bool> AttachAsync(IBikeLink link)
    {
        if (!link.IsConnected)
        {
            // It dropped while it was being set up, when nobody listened for that yet.
            await link.DisposeAsync().ConfigureAwait(false);
            throw new LinkException("The connection dropped while it was being set up.");
        }

        var attached = link;
        lock (_gate)
        {
            if (_link is null)
            {
                _link = link;
                link = null!;
            }
        }

        if (link is not null)
        {
            _journal.Add(EventCategory.Connection, EventSeverity.Warning, "Second connection closed", "Another attempt had already connected.");
            await link.DisposeAsync().ConfigureAwait(false);
            return IsConnected;
        }

        Attach(attached);
        if (!attached.IsConnected)
        {
            OnLost(attached, new ConnectionLostEventArgs("dropped while connecting")); // ignored if it was heard already
        }

        return IsConnected;
    }

    private void Attach(IBikeLink link)
    {
        _telemetry.Reset(link.Bike.Profile);
        LinkUpAt = _time.GetTimestamp();

        link.PacketReceived += OnPacket;
        link.ConnectionLost += OnLost;
        Bike = link.Bike;
        _journal.Add(EventCategory.Connection, EventSeverity.Info,
            $"Connected to {link.Bike.Name}", $"{link.Bike.MaskedAddress}, MTU {link.Mtu?.ToString(System.Globalization.CultureInfo.InvariantCulture) ?? "unknown"}");
        SetPhase(ConnectionPhase.Connected, null);
        LinkUp?.Invoke(this, link);
    }

    private void Detach(IBikeLink link)
    {
        link.PacketReceived -= OnPacket;
        link.ConnectionLost -= OnLost;
    }

    private void OnPacket(object? sender, PacketReceivedEventArgs e)
    {
        // This runs on the radio's thread. A listener that throws must not escape into the Bluetooth
        // stack (which may then drop the subscription); the packet itself is already recorded.
        try
        {
            var packet = _telemetry.Feed(e.Data.Span);
            if (packet is MalformedPacket bad)
            {
                var now = _time.GetTimestamp();
                var last = Interlocked.Read(ref _lastMalformedLog);
                if (last == 0 || _time.GetElapsedTime(last, now) >= TimeSpan.FromSeconds(1))
                {
                    Interlocked.Exchange(ref _lastMalformedLog, now);
                    _journal.Add(EventCategory.Telemetry, EventSeverity.Warning, "Garbled telemetry packet", bad.Hex);
                }
            }
        }
        catch (Exception ex)
        {
            if (Interlocked.Increment(ref _packetFailures) == 1)
            {
                _logger.LogError(ex, "A telemetry listener failed");
                _journal.Add(EventCategory.Telemetry, EventSeverity.Error, "A telemetry listener failed", ex.GetType().Name);
            }
        }
    }

    /// <summary>
    /// The safety controller found the link useless for writes while the robot's data still arrives over it (F6: an unanswered write holds
    /// every later one back for 30 s). It is closed and made again, whatever <see cref="AutoReconnect"/> says: only a new connection has
    /// a free line, and a stop may be owed. In every other respect this is a lost link.
    /// </summary>
    /// <param name="stayAway">Closed on purpose: not connected again before this has passed, or until <see cref="CutPause"/>.</param>
    internal void Remake(IBikeLink link, string reason, TimeSpan? stayAway = null) => Lost(link, reason, remake: true, stayAway);

    /// <summary>Ends a pause before the next attempt: a stop is waiting for the link.</summary>
    internal void CutPause()
    {
        try
        {
            Volatile.Read(ref _pause)?.Cancel();
        }
        catch (ObjectDisposedException)
        {
            // It was over already.
        }
    }

    private void OnLost(object? sender, ConnectionLostEventArgs e)
    {
        if (sender is IBikeLink link)
        {
            Lost(link, e.Reason, remake: false);
        }
    }

    private void Lost(IBikeLink link, string why, bool remake, TimeSpan? stayAway = null)
    {
        var e = new ConnectionLostEventArgs(why);
        var pause = TimeSpan.Zero;
        lock (_gate)
        {
            if (!ReferenceEquals(_link, link))
            {
                return;
            }

            _link = null;
            LinkUpAt = null;
            if (stayAway is { } chosen)
            {
                pause = chosen;
            }
            else if (remake)
            {
                var now = _time.GetTimestamp();
                var again = _remadeAt is { } last && _time.GetElapsedTime(last, now) < RemakeMemory;
                pause = _remakePause = !again ? RemakePause : _remakePause + _remakePause < RemakePauseMost ? _remakePause + _remakePause : RemakePauseMost;
                _remadeAt = now;
            }
        }

        Detach(link);
        _ = link.DisposeAsync().AsTask().ContinueWith(
            t => _logger.LogDebug(t.Exception, "Dispose after loss failed"),
            CancellationToken.None,
            TaskContinuationOptions.OnlyOnFaulted,
            TaskScheduler.Default);
        _journal.Add(EventCategory.Connection, EventSeverity.Error, remake ? "Link closed by the app, to make it again" : "Connection lost",
            remake ? string.Create(System.Globalization.CultureInfo.InvariantCulture, $"{e.Reason}; connecting again in {pause.TotalSeconds:0.0} s") : e.Reason);
        LinkDown?.Invoke(this, e.Reason);
        if ((AutoReconnect || remake || Hurries) && Bike is { } bike)
        {
            var cts = new CancellationTokenSource();
            var previous = Interlocked.Exchange(ref _reconnect, cts);
            previous?.Cancel();
            previous?.Dispose();
            _ = ReconnectAsync(bike, cts.Token, pause);
        }
        else
        {
            Release();
            SetPhase(ConnectionPhase.Lost, $"Connection lost. If the {link.Bike.Profile.ShortName} is moving, switch it off.");
        }
    }

    private async Task ReconnectAsync(DiscoveredBike bike, CancellationToken cancellationToken, TimeSpan first = default)
    {
        SetPhase(ConnectionPhase.Reconnecting, first > TimeSpan.Zero ? "The app closed the link to make it again. Reconnecting…" : "Connection lost. Reconnecting…");
        if (first > TimeSpan.Zero)
        {
            using var pause = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            Volatile.Write(ref _pause, pause);
            try
            {
                await Task.Delay(first, _time, pause.Token).ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                if (cancellationToken.IsCancellationRequested)
                {
                    return;
                }
            }
            finally
            {
                Interlocked.CompareExchange(ref _pause, null, pause);
            }
        }

        var start = _time.GetTimestamp();
        var attempt = 0;
        var extended = false;
        while (!cancellationToken.IsCancellationRequested)
        {
            if (_time.GetElapsedTime(start) >= ReconnectWindow && !Hurries)
            {
                var stopOwed = StopOwed?.Invoke() == true;
                if (!stopOwed && !KeepReconnecting)
                {
                    break;
                }

                if (stopOwed && !extended)
                {
                    // The device may still be driving with its last command: keep trying for as long
                    // as the app runs, so a stop goes out the moment it is back in range.
                    extended = true;
                    _journal.Add(EventCategory.Connection, EventSeverity.Warning, "Still reconnecting: a stop is owed",
                        "The last stop was never confirmed, so the app keeps trying.");
                    SetPhase(ConnectionPhase.Reconnecting, "Still trying to reconnect to send a stop. If the robot is moving, switch it off.");
                }
            }

            attempt++;
            try
            {
                var link = await OpenAsync(bike, cancellationToken).ConfigureAwait(false);
                if (cancellationToken.IsCancellationRequested)
                {
                    await link.DisposeAsync().ConfigureAwait(false);
                    return;
                }

                if (await AttachAsync(link).ConfigureAwait(false))
                {
                    _journal.Add(EventCategory.Connection, EventSeverity.Info, $"Reconnected after {attempt} attempt(s)");
                }

                return; // if it dropped again at once, that loss has started its own reconnect
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "Reconnect attempt {Attempt} failed", attempt);
            }

            try
            {
                await Task.Delay(Hurries && HurryInterval < RetryInterval ? HurryInterval : RetryInterval, _time, cancellationToken).ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                return;
            }
        }

        if (!cancellationToken.IsCancellationRequested)
        {
            _journal.Add(EventCategory.Connection, EventSeverity.Error, "Could not reconnect", $"{attempt} attempt(s)");
            Release();
            SetPhase(ConnectionPhase.Lost, $"Connection lost and could not be restored. If the {bike.Profile.ShortName} is moving, switch it off.");
        }
    }

    private void OnFound(DiscoveredBike bike)
    {
        lock (_gate)
        {
            var index = _discovered.FindIndex(b => b.Address == bike.Address);
            if (index >= 0)
            {
                _discovered[index] = bike;
            }
            else
            {
                _discovered.Add(bike);
            }
        }

        Changed?.Invoke(this, EventArgs.Empty);
    }

    private void SetPhase(ConnectionPhase phase, string? detail)
    {
        Phase = phase;
        Detail = detail;
        Changed?.Invoke(this, EventArgs.Empty);
    }
}
