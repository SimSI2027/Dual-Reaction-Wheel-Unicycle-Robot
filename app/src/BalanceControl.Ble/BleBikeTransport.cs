using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.Ble;

/// <summary>
/// Finds devices by their profile's detection rule (the bike: name starting with "@") and connects
/// over Bluetooth LE: checks the GATT layout, then subscribes to telemetry. Allowed BLE use outside
/// the safety controller is scan, connect, discover and subscribe only (CLAUDE.md rule 2).
/// </summary>
public sealed class BleBikeTransport : IBikeTransport
{
    /// <summary>After the first device is found, keep listening this long for others, then stop.</summary>
    public static readonly TimeSpan SettleAfterFirst = TimeSpan.FromSeconds(1.5);

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(100);

    private readonly IBluetoothRadio _radio;
    private readonly IAdvertisementSource _advertisements;
    private readonly IBlePeripheralFactory _peripherals;
    private readonly TimeProvider _time;
    private readonly ILogger _logger;

    public BleBikeTransport(
        IBluetoothRadio radio,
        IAdvertisementSource advertisements,
        IBlePeripheralFactory peripherals,
        TimeProvider time,
        ILogger<BleBikeTransport>? logger = null)
    {
        _radio = radio;
        _advertisements = advertisements;
        _peripherals = peripherals;
        _time = time;
        _logger = logger ?? NullLogger<BleBikeTransport>.Instance;
    }

    public bool IsSimulated => false;

    public TransportKind Kind => TransportKind.BluetoothLe;

    public Task<TransportAvailability> CheckAvailabilityAsync(CancellationToken cancellationToken) =>
        _radio.GetAvailabilityAsync(cancellationToken);

    public async Task<IReadOnlyList<DiscoveredBike>> ScanAsync(
        TimeSpan duration, Action<DiscoveredBike>? found, CancellationToken cancellationToken)
    {
        var gate = new object();
        var seen = new Dictionary<ulong, (string? Name, int Rssi, HashSet<Guid> Services)>();
        var bikes = new Dictionary<ulong, DiscoveredBike>();
        long? firstFound = null;

        void OnAdvertisement(BleAdvertisement ad)
        {
            DiscoveredBike? bike = null;
            lock (gate)
            {
                var entry = seen.TryGetValue(ad.Address, out var known) ? known : (null, ad.Rssi, new HashSet<Guid>());
                var name = string.IsNullOrEmpty(ad.LocalName) ? entry.Name : ad.LocalName;
                entry.Services.UnionWith(ad.ServiceUuids);
                seen[ad.Address] = (name, ad.Rssi, entry.Services);
                var profile = DeviceProfiles.Detect(new DeviceAdvertisement(TransportKind.BluetoothLe, name, [.. entry.Services]));
                if (profile is null)
                {
                    return;
                }

                bike = new DiscoveredBike(name ?? profile.DisplayName, ad.Address, ad.Rssi, IsSimulated: false, profile);
                bikes[ad.Address] = bike;
                firstFound ??= _time.GetTimestamp();
            }

            found?.Invoke(bike);
        }

        var start = _time.GetTimestamp();
        _advertisements.Received += OnAdvertisement;
        try
        {
            _advertisements.Start();
            while (_time.GetElapsedTime(start) < duration)
            {
                lock (gate)
                {
                    if (firstFound is { } first && _time.GetElapsedTime(first) >= SettleAfterFirst)
                    {
                        break;
                    }
                }

                await Task.Delay(PollInterval, _time, cancellationToken).ConfigureAwait(false);
            }
        }
        finally
        {
            _advertisements.Received -= OnAdvertisement;
            try
            {
                _advertisements.Stop();
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "Stopping the advertisement watcher failed");
            }
        }

        lock (gate)
        {
            return [.. bikes.Values.OrderByDescending(b => b.Rssi)];
        }
    }

    public async Task<IBikeLink> ConnectAsync(DiscoveredBike bike, CancellationToken cancellationToken)
    {
        var layout = bike.Profile.Ble ?? throw new LinkException($"{bike.Profile.DisplayName} is not a Bluetooth LE device.");
        var peripheral = await _peripherals.OpenAsync(bike.Address, cancellationToken).ConfigureAwait(false)
            ?? throw new LinkException("Windows could not find the device. Is it on and in range?");
        try
        {
            var telemetry = await peripheral.GetCharacteristicAsync(layout.Service, layout.Telemetry, forWriting: false, cancellationToken)
                .ConfigureAwait(false);
            var command = await peripheral.GetCharacteristicAsync(layout.Service, layout.Command, forWriting: true, cancellationToken)
                .ConfigureAwait(false);
            if (telemetry is null || !telemetry.Properties.HasFlag(GattProperties.Notify))
            {
                throw new LinkException("The telemetry characteristic is missing or cannot notify.");
            }

            if (command is null || !command.Properties.HasFlag(GattProperties.Write))
            {
                throw new LinkException("The command characteristic is missing or not writable with response.");
            }

            command.WithoutResponse = layout.WithoutResponse && command.Properties.HasFlag(GattProperties.WriteWithoutResponse);
            var link = new BleBikeLink(bike, peripheral, telemetry, command);
            if (!await telemetry.SubscribeAsync(cancellationToken).ConfigureAwait(false))
            {
                await link.DisposeAsync().ConfigureAwait(false);
                throw new LinkException("Could not subscribe to telemetry.");
            }

            _logger.LogInformation("Connected to {Name}, max PDU {Pdu}, writes {Mode} response", bike.Name, peripheral.MaxPduSize, command.WithoutResponse ? "without" : "with");
            return link;
        }
        catch
        {
            peripheral.Dispose();
            throw;
        }
    }
}
