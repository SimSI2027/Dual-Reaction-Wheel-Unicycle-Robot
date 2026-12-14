using Windows.Devices.Bluetooth.Advertisement;

namespace BalanceControl.Ble.WinRt;

/// <summary>BluetoothLEAdvertisementWatcher. Active scanning, so scan responses (names) arrive too.</summary>
internal sealed class WinRtAdvertisementSource : IAdvertisementSource
{
    private BluetoothLEAdvertisementWatcher? _watcher;

    public event Action<BleAdvertisement>? Received;

    public void Start()
    {
        Stop();
        _watcher = new BluetoothLEAdvertisementWatcher { ScanningMode = BluetoothLEScanningMode.Active };
        _watcher.Received += OnReceived;
        _watcher.Start();
    }

    public void Stop()
    {
        var watcher = Interlocked.Exchange(ref _watcher, null);
        if (watcher is null)
        {
            return;
        }

        watcher.Received -= OnReceived;
        if (watcher.Status is BluetoothLEAdvertisementWatcherStatus.Started or BluetoothLEAdvertisementWatcherStatus.Created)
        {
            watcher.Stop();
        }
    }

    private void OnReceived(BluetoothLEAdvertisementWatcher sender, BluetoothLEAdvertisementReceivedEventArgs args) =>
        Received?.Invoke(new BleAdvertisement(
            args.BluetoothAddress,
            args.Advertisement.LocalName,
            args.RawSignalStrengthInDBm,
            [.. args.Advertisement.ServiceUuids]));
}
