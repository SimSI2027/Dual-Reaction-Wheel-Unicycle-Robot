using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;

namespace BalanceControl.Core.Link;

public enum TransportAvailability
{
    Ready,
    RadioOff,
    NoAdapter,
    Unknown,
}

/// <summary>
/// Finds and connects to devices over one kind of transport: the real Bluetooth LE stack, the
/// simulator, or later Bluetooth SPP / USB serial. Each discovered device carries the profile that
/// matched it.
/// </summary>
public interface IBikeTransport
{
    bool IsSimulated { get; }

    TransportKind Kind { get; }

    Task<TransportAvailability> CheckAvailabilityAsync(CancellationToken cancellationToken);

    /// <summary>Scans for up to <paramref name="duration"/>; reports only devices a profile matches.</summary>
    Task<IReadOnlyList<DiscoveredBike>> ScanAsync(
        TimeSpan duration, Action<DiscoveredBike>? found, CancellationToken cancellationToken);

    /// <summary>Connects, checks the GATT layout and subscribes to telemetry.</summary>
    Task<IBikeLink> ConnectAsync(DiscoveredBike bike, CancellationToken cancellationToken);
}

/// <summary>Raw bytes of one notification and when it arrived.</summary>
public sealed class PacketReceivedEventArgs(ReadOnlyMemory<byte> data) : EventArgs
{
    public ReadOnlyMemory<byte> Data { get; } = data;
}

public sealed class ConnectionLostEventArgs(string reason) : EventArgs
{
    public string Reason { get; } = reason;
}

/// <summary>
/// One live connection to a device. Writes take a <see cref="DriveFrame"/>, which only the Core
/// safety controller can create; there is no way to write raw bytes.
/// </summary>
public interface IBikeLink : IAsyncDisposable
{
    DiscoveredBike Bike { get; }

    IDeviceProfile Profile => Bike.Profile;

    bool IsConnected { get; }

    /// <summary>Negotiated MTU (or maximum PDU size) when known.</summary>
    int? Mtu { get; }

    event EventHandler<PacketReceivedEventArgs>? PacketReceived;

    /// <summary>Raised once when the link drops on its own (not after DisposeAsync).</summary>
    event EventHandler<ConnectionLostEventArgs>? ConnectionLost;

    /// <summary>Writes one frame to the command characteristic, with response. Throws on failure.</summary>
    Task WriteFrameAsync(DriveFrame frame, CancellationToken cancellationToken);
}

/// <summary>
/// The transports in use: the simulator in demo mode; otherwise every real transport (tonight only
/// Bluetooth LE). A second device type adds its transport here.
/// </summary>
public interface ITransportProvider
{
    IReadOnlyList<IBikeTransport> Current { get; }
}

public sealed class LinkException : Exception
{
    public LinkException()
    {
    }

    public LinkException(string message)
        : base(message)
    {
    }

    public LinkException(string message, Exception inner)
        : base(message, inner)
    {
    }
}
