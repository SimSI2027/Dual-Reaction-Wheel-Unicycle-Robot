using BalanceControl.Ble.WinRt;
using Microsoft.Extensions.Logging;

namespace BalanceControl.Ble;

/// <summary>Creates the Bluetooth LE transport on the Windows (WinRT) stack.</summary>
public static class BleTransportFactory
{
    public static BleBikeTransport Create(TimeProvider time, ILogger<BleBikeTransport>? logger = null) =>
        new(new WinRtRadio(), new WinRtAdvertisementSource(), new WinRtPeripheralFactory(), time, logger);
}
