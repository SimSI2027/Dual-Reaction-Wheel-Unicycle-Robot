using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Link;

namespace BalanceControl.Ble.Tests;

internal sealed class FakeRadio(TransportAvailability availability = TransportAvailability.Ready) : IBluetoothRadio
{
    public Task<TransportAvailability> GetAvailabilityAsync(CancellationToken cancellationToken) => Task.FromResult(availability);
}

internal sealed class FakeAdvertisements : IAdvertisementSource
{
    public event Action<BleAdvertisement>? Received;

    public bool Running { get; private set; }

    public int Starts { get; private set; }

    public void Start()
    {
        Running = true;
        Starts++;
    }

    public void Stop() => Running = false;

    public void Emit(ulong address, string? name, int rssi, params Guid[] services) =>
        Received?.Invoke(new BleAdvertisement(address, name, rssi, services));
}

internal sealed class FakePort(Guid uuid, GattProperties properties, bool forWriting) : IGattCharacteristicPort
{
    public bool ForWriting { get; } = forWriting;

    public Guid Uuid { get; } = uuid;

    public GattProperties Properties { get; } = properties;

    public event Action<byte[]>? ValueChanged;

    public bool Subscribed { get; private set; }

    public bool SubscribeResult { get; set; } = true;

    public GattWriteStatus NextStatus { get; set; } = GattWriteStatus.Success;

    public bool WithoutResponse { get; set; }

    public List<byte[]> Writes { get; } = [];

    public Task<bool> SubscribeAsync(CancellationToken cancellationToken)
    {
        Subscribed = SubscribeResult;
        return Task.FromResult(SubscribeResult);
    }

    public Task<GattWriteStatus> WriteCommandAsync(ReadOnlyMemory<byte> data, CancellationToken cancellationToken)
    {
        if (!ForWriting)
        {
            throw new InvalidOperationException("This characteristic was not opened for writing.");
        }

        Writes.Add(data.ToArray());
        return Task.FromResult(NextStatus);
    }

    public void Notify(byte[] value) => ValueChanged?.Invoke(value);
}

internal sealed class FakePeripheral : IBlePeripheral
{
    public FakePeripheral(
        GattProperties telemetry = GattProperties.Notify | GattProperties.Read | GattProperties.Write | GattProperties.WriteWithoutResponse,
        GattProperties command = GattProperties.Write | GattProperties.WriteWithoutResponse,
        bool hasCommand = true)
    {
        TelemetryProperties = telemetry;
        CommandProperties = command;
        HasCommand = hasCommand;
    }

    public GattProperties TelemetryProperties { get; }

    public GattProperties CommandProperties { get; }

    public bool HasCommand { get; }

    public FakePort? Telemetry { get; private set; }

    public FakePort? Command { get; private set; }

    public bool Disposed { get; private set; }

    public ulong Address => 0x0A1B2C3D4E5F;

    public int? MaxPduSize => 247;

    public event Action? Disconnected;

    public Task<IGattCharacteristicPort?> GetCharacteristicAsync(Guid service, Guid characteristic, bool forWriting, CancellationToken cancellationToken)
    {
        Assert.Equal(BikeGatt.Service, service);
        if (characteristic == BikeGatt.Telemetry)
        {
            Assert.False(forWriting, "telemetry must never be opened for writing");
            Telemetry = new FakePort(characteristic, TelemetryProperties, forWriting);
            return Task.FromResult<IGattCharacteristicPort?>(Telemetry);
        }

        if (characteristic == BikeGatt.Command && HasCommand)
        {
            Command = new FakePort(characteristic, CommandProperties, forWriting);
            return Task.FromResult<IGattCharacteristicPort?>(Command);
        }

        return Task.FromResult<IGattCharacteristicPort?>(null);
    }

    public void Drop() => Disconnected?.Invoke();

    public void Dispose() => Disposed = true;
}

internal sealed class FakePeripherals(FakePeripheral? peripheral) : IBlePeripheralFactory
{
    public List<ulong> Opened { get; } = [];

    public Task<IBlePeripheral?> OpenAsync(ulong address, CancellationToken cancellationToken)
    {
        Opened.Add(address);
        return Task.FromResult<IBlePeripheral?>(peripheral);
    }
}
