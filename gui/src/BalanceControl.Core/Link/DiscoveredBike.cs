using System.Globalization;
using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Link;

/// <summary>
/// A device found by a scan, with the profile whose detection rule matched it. Addresses are never
/// hard-coded: devices are found by their detection rule (the bike: name starting with "@").
/// </summary>
public sealed record DiscoveredBike(string Name, ulong Address, int? Rssi, bool IsSimulated, IDeviceProfile Profile)
{
    /// <summary>Six hex bytes separated by colons.</summary>
    public string AddressText => FormatAddress(Address);

    /// <summary>The address with all but the last four hex digits hidden: "••:••:••:••:" + the last two bytes.</summary>
    public string MaskedAddress => "••:••:••:••:" + AddressText[^5..];

    public static string FormatAddress(ulong address) =>
        string.Join(':', Enumerable.Range(0, 6)
            .Select(i => ((address >> (8 * (5 - i))) & 0xFF).ToString("X2", CultureInfo.InvariantCulture)));

    /// <summary>Signal quality for display: Excellent, Good, Fair or Weak.</summary>
    public static string SignalQuality(int? rssi) => rssi switch
    {
        null => "Unknown",
        >= -55 => "Excellent",
        >= -67 => "Good",
        >= -80 => "Fair",
        _ => "Weak",
    };
}
