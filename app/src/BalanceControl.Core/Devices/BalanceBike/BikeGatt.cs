namespace BalanceControl.Core.Devices.BalanceBike;

/// <summary>
/// The bike's Bluetooth LE layout (docs/devices/bike/protocol.md). Telemetry arrives as notifications on
/// <see cref="Telemetry"/>; drive frames are written to <see cref="Command"/> and nowhere else.
/// </summary>
public static class BikeGatt
{
    public static readonly Guid Service = new("0000fff0-0000-1000-8000-00805f9b34fb");
    public static readonly Guid Telemetry = new("0000fff1-0000-1000-8000-00805f9b34fb");
    public static readonly Guid Command = new("0000fff2-0000-1000-8000-00805f9b34fb");

    /// <summary>The bike advertises as "@" followed by ten hex digits from its address.</summary>
    public const string NamePrefix = "@";

    public static bool IsBikeName(string? name) =>
        name is { Length: > 1 } && name.StartsWith(NamePrefix, StringComparison.Ordinal);
}
