using BalanceControl.Core.Link;
using Windows.Devices.Bluetooth;
using Windows.Devices.Radios;

namespace BalanceControl.Ble.WinRt;

/// <summary>Reads the Bluetooth adapter and radio state. Never changes them.</summary>
internal sealed class WinRtRadio : IBluetoothRadio
{
    public async Task<TransportAvailability> GetAvailabilityAsync(CancellationToken cancellationToken)
    {
        try
        {
            var adapter = await BluetoothAdapter.GetDefaultAsync().AsTask(cancellationToken).ConfigureAwait(false);
            if (adapter is null || !adapter.IsLowEnergySupported)
            {
                return TransportAvailability.NoAdapter;
            }

            var radio = await adapter.GetRadioAsync().AsTask(cancellationToken).ConfigureAwait(false);
            return radio?.State == RadioState.On ? TransportAvailability.Ready : TransportAvailability.RadioOff;
        }
        catch (Exception) when (!cancellationToken.IsCancellationRequested)
        {
            return TransportAvailability.Unknown;
        }
    }
}
