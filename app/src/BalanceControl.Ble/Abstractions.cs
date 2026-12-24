using BalanceControl.Core.Link;

namespace BalanceControl.Ble;

/// <summary>One advertisement (or scan response) seen by the radio.</summary>
public sealed record BleAdvertisement(ulong Address, string? LocalName, int Rssi, IReadOnlyList<Guid> ServiceUuids);

/// <summary>The radio's advertisement watcher (WinRT: BluetoothLEAdvertisementWatcher).</summary>
public interface IAdvertisementSource
{
    event Action<BleAdvertisement>? Received;

    void Start();

    void Stop();
}

/// <summary>Whether Bluetooth LE can be used on this PC right now.</summary>
public interface IBluetoothRadio
{
    Task<TransportAvailability> GetAvailabilityAsync(CancellationToken cancellationToken);
}

[Flags]
public enum GattProperties
{
    None = 0,
    Read = 1,
    Write = 2,
    WriteWithoutResponse = 4,
    Notify = 8,
    Indicate = 16,
}

public enum GattWriteStatus
{
    Success,
    Unreachable,
    ProtocolError,
    AccessDenied,
}

/// <summary>
/// One GATT characteristic. Only a port opened for writing (the profile's command characteristic)
/// can write; the telemetry port is subscribe-only.
/// </summary>
public interface IGattCharacteristicPort
{
    Guid Uuid { get; }

    GattProperties Properties { get; }

    /// <summary>Raised for every notification, with the value's bytes.</summary>
    event Action<byte[]>? ValueChanged;

    /// <summary>Subscribes to notifications. True on success.</summary>
    Task<bool> SubscribeAsync(CancellationToken cancellationToken);

    /// <summary>Set by the transport for a profile that asks for it, and only if the characteristic can: writes then go without response.</summary>
    bool WithoutResponse { get; set; }

    /// <summary>One write: with response, or without where <see cref="WithoutResponse"/> is set. Throws if the port was not opened for writing.</summary>
    Task<GattWriteStatus> WriteCommandAsync(ReadOnlyMemory<byte> data, CancellationToken cancellationToken);
}

/// <summary>A connected Bluetooth LE device (WinRT: BluetoothLEDevice plus a GattSession).</summary>
public interface IBlePeripheral : IDisposable
{
    ulong Address { get; }

    int? MaxPduSize { get; }

    /// <summary>Raised when the device disconnects after having been connected.</summary>
    event Action? Disconnected;

    Task<IGattCharacteristicPort?> GetCharacteristicAsync(
        Guid service, Guid characteristic, bool forWriting, CancellationToken cancellationToken);
}

public interface IBlePeripheralFactory
{
    /// <summary>Opens the device with this address, or null if Windows cannot find it.</summary>
    Task<IBlePeripheral?> OpenAsync(ulong address, CancellationToken cancellationToken);
}
