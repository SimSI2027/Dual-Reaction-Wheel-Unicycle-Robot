using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;

namespace BalanceControl.Ble;

/// <summary>
/// A Bluetooth LE connection. Notifications from the telemetry characteristic become
/// <see cref="PacketReceived"/>; frames are written, with response, to the command characteristic
/// only, one frame per write.
/// </summary>
public sealed class BleBikeLink : IBikeLink
{
    private readonly IBlePeripheral _peripheral;
    private readonly IGattCharacteristicPort _telemetry;
    private readonly IGattCharacteristicPort _command;
    private int _state; // 0 connected, 1 lost, 2 disposed

    internal BleBikeLink(DiscoveredBike bike, IBlePeripheral peripheral, IGattCharacteristicPort telemetry, IGattCharacteristicPort command)
    {
        if (bike.Profile.Ble is not { } layout || command.Uuid != layout.Command || telemetry.Uuid != layout.Telemetry)
        {
            throw new LinkException("Characteristics do not match the device profile.");
        }

        Bike = bike;
        _peripheral = peripheral;
        _telemetry = telemetry;
        _command = command;
        _telemetry.ValueChanged += OnValue;
        _peripheral.Disconnected += OnDisconnected;
    }

    public DiscoveredBike Bike { get; }

    public IDeviceProfile Profile => Bike.Profile;

    public bool IsConnected => Volatile.Read(ref _state) == 0;

    public int? Mtu => _peripheral.MaxPduSize;

    public event EventHandler<PacketReceivedEventArgs>? PacketReceived;

    public event EventHandler<ConnectionLostEventArgs>? ConnectionLost;

    public async Task WriteFrameAsync(DriveFrame frame, CancellationToken cancellationToken)
    {
        if (!IsConnected)
        {
            throw new LinkException("Not connected.");
        }

        if (!ReferenceEquals(frame.Profile, Bike.Profile))
        {
            throw new LinkException("The frame was built for a different device type.");
        }

        if (_peripheral.MaxPduSize is { } pdu && frame.Bytes.Length > pdu - 3)
        {
            throw new LinkException("The frame does not fit in one Bluetooth packet, and a cut frame can lock the robot.");
        }

        var status = await _command.WriteWithResponseAsync(frame.Bytes, cancellationToken).ConfigureAwait(false);
        if (status != GattWriteStatus.Success)
        {
            throw new LinkException($"The write was not acknowledged ({status}).");
        }
    }

    public ValueTask DisposeAsync()
    {
        if (Interlocked.Exchange(ref _state, 2) != 2)
        {
            _telemetry.ValueChanged -= OnValue;
            _peripheral.Disconnected -= OnDisconnected;
            _peripheral.Dispose();
        }

        return ValueTask.CompletedTask;
    }

    private void OnValue(byte[] value)
    {
        if (IsConnected)
        {
            PacketReceived?.Invoke(this, new PacketReceivedEventArgs(value));
        }
    }

    private void OnDisconnected()
    {
        if (Interlocked.CompareExchange(ref _state, 1, 0) == 0)
        {
            ConnectionLost?.Invoke(this, new ConnectionLostEventArgs("The Bluetooth connection dropped."));
        }
    }
}
