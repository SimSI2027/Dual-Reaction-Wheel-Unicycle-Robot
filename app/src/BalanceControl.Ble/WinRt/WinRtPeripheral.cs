using System.Runtime.InteropServices.WindowsRuntime;
using Windows.Devices.Bluetooth;
using Windows.Devices.Bluetooth.GenericAttributeProfile;

namespace BalanceControl.Ble.WinRt;

internal sealed class WinRtPeripheralFactory : IBlePeripheralFactory
{
    public async Task<IBlePeripheral?> OpenAsync(ulong address, CancellationToken cancellationToken)
    {
        var device = await BluetoothLEDevice.FromBluetoothAddressAsync(address).AsTask(cancellationToken).ConfigureAwait(false);
        if (device is null)
        {
            return null;
        }

        GattSession? session = null;
        try
        {
            session = await GattSession.FromDeviceIdAsync(device.BluetoothDeviceId).AsTask(cancellationToken).ConfigureAwait(false);
            session.MaintainConnection = true;
        }
        catch (Exception)
        {
            session?.Dispose();
            session = null;
        }

        return new WinRtPeripheral(device, session);
    }
}

/// <summary>BluetoothLEDevice and its GattSession. Discovery is uncached, so the layout is read fresh.</summary>
internal sealed class WinRtPeripheral : IBlePeripheral
{
    private readonly BluetoothLEDevice _device;
    private readonly GattSession? _session;
    private readonly List<GattDeviceService> _services = [];
    private bool _seenConnected;
    private bool _disposed;

    public WinRtPeripheral(BluetoothLEDevice device, GattSession? session)
    {
        _device = device;
        _session = session;
        _seenConnected = device.ConnectionStatus == BluetoothConnectionStatus.Connected;
        _device.ConnectionStatusChanged += OnConnectionStatusChanged;
    }

    public event Action? Disconnected;

    public ulong Address => _device.BluetoothAddress;

    public int? MaxPduSize => _session?.MaxPduSize;

    public async Task<IGattCharacteristicPort?> GetCharacteristicAsync(
        Guid service, Guid characteristic, bool forWriting, CancellationToken cancellationToken)
    {
        var gattService = await FindServiceAsync(service, cancellationToken).ConfigureAwait(false);
        if (gattService is null)
        {
            return null;
        }

        var characteristics = await gattService.GetCharacteristicsForUuidAsync(characteristic, BluetoothCacheMode.Uncached)
            .AsTask(cancellationToken).ConfigureAwait(false);
        if (characteristics.Status != GattCommunicationStatus.Success || characteristics.Characteristics.Count == 0)
        {
            return null;
        }

        _seenConnected |= _device.ConnectionStatus == BluetoothConnectionStatus.Connected;
        return new WinRtCharacteristicPort(characteristics.Characteristics[0], forWriting);
    }

    /// <summary>
    /// Lists every service and picks one. Asking for a single service by UUID, uncached, fails on the
    /// unicycle's JDY-31 module with 0x80070016 (seen 2026-12-13); the full list works.
    /// </summary>
    private async Task<GattDeviceService?> FindServiceAsync(Guid service, CancellationToken cancellationToken)
    {
        if (_services.Find(s => s.Uuid == service) is { } known)
        {
            return known;
        }

        var result = await _device.GetGattServicesAsync(BluetoothCacheMode.Uncached)
            .AsTask(cancellationToken).ConfigureAwait(false);
        if (result.Status != GattCommunicationStatus.Success)
        {
            return null;
        }

        _services.AddRange(result.Services);   // all of them, so that Dispose closes all of them
        return _services.Find(s => s.Uuid == service);
    }

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _device.ConnectionStatusChanged -= OnConnectionStatusChanged;
        foreach (var service in _services)
        {
            service.Dispose();
        }

        _session?.Dispose();
        _device.Dispose();
    }

    private void OnConnectionStatusChanged(BluetoothLEDevice sender, object args)
    {
        if (sender.ConnectionStatus == BluetoothConnectionStatus.Connected)
        {
            _seenConnected = true;
        }
        else if (_seenConnected && !_disposed)
        {
            Disconnected?.Invoke();
        }
    }
}

/// <summary>
/// A GATT characteristic. The only Bluetooth write in the app is in
/// <see cref="WriteCommandAsync"/>, and only a port opened for writing (the profile's command
/// characteristic, FFF2 for the bike) may use it.
/// </summary>
internal sealed class WinRtCharacteristicPort : IGattCharacteristicPort
{
    private readonly GattCharacteristic _characteristic;
    private readonly bool _forWriting;

    public WinRtCharacteristicPort(GattCharacteristic characteristic, bool forWriting)
    {
        _characteristic = characteristic;
        _forWriting = forWriting;
        _characteristic.ValueChanged += OnValueChanged;
    }

    public event Action<byte[]>? ValueChanged;

    public Guid Uuid => _characteristic.Uuid;

    public bool WithoutResponse { get; set; }

    public GattProperties Properties
    {
        get
        {
            var p = _characteristic.CharacteristicProperties;
            var result = GattProperties.None;
            if (p.HasFlag(GattCharacteristicProperties.Read))
            {
                result |= GattProperties.Read;
            }

            if (p.HasFlag(GattCharacteristicProperties.Write))
            {
                result |= GattProperties.Write;
            }

            if (p.HasFlag(GattCharacteristicProperties.WriteWithoutResponse))
            {
                result |= GattProperties.WriteWithoutResponse;
            }

            if (p.HasFlag(GattCharacteristicProperties.Notify))
            {
                result |= GattProperties.Notify;
            }

            if (p.HasFlag(GattCharacteristicProperties.Indicate))
            {
                result |= GattProperties.Indicate;
            }

            return result;
        }
    }

    public async Task<bool> SubscribeAsync(CancellationToken cancellationToken)
    {
        // Subscribing (the client configuration descriptor) is the only other GATT operation that
        // sends anything, and it is allowed: scan, connect, discover, read, subscribe.
        var status = await _characteristic
            .WriteClientCharacteristicConfigurationDescriptorAsync(GattClientCharacteristicConfigurationDescriptorValue.Notify)
            .AsTask(cancellationToken).ConfigureAwait(false);
        return status == GattCommunicationStatus.Success;
    }

    public async Task<GattWriteStatus> WriteCommandAsync(ReadOnlyMemory<byte> data, CancellationToken cancellationToken)
    {
        if (!_forWriting)
        {
            throw new InvalidOperationException("This characteristic was not opened for writing.");
        }

        var result = await _characteristic
            .WriteValueWithResultAsync(data.ToArray().AsBuffer(), WithoutResponse ? GattWriteOption.WriteWithoutResponse : GattWriteOption.WriteWithResponse)
            .AsTask(cancellationToken).ConfigureAwait(false);
        return result.Status switch
        {
            GattCommunicationStatus.Success => GattWriteStatus.Success,
            GattCommunicationStatus.AccessDenied => GattWriteStatus.AccessDenied,
            GattCommunicationStatus.ProtocolError => GattWriteStatus.ProtocolError,
            _ => GattWriteStatus.Unreachable,
        };
    }

    private void OnValueChanged(GattCharacteristic sender, GattValueChangedEventArgs args) =>
        ValueChanged?.Invoke(args.CharacteristicValue.ToArray());
}
