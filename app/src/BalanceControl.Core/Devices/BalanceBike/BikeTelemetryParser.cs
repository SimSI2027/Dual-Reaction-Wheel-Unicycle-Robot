using System.Globalization;
using System.Text;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.BalanceBike;

/// <summary>
/// Decodes the bike's telemetry exactly like stm32bc.telemetry.decode (docs/devices/bike/protocol.md):
/// fast <c>dx\0</c> + roll×100 (5) + gyro (5) + wheel (4); slow tag (3) + value (5).
/// </summary>
public static class BikeTelemetryParser
{
    public const int FastLength = 17;
    public const int SlowLength = 8;

    public static TelemetryPacket Parse(ReadOnlySpan<byte> packet)
    {
        if (packet.Length == FastLength && packet[0] == (byte)'d' && packet[1] == (byte)'x' && packet[2] == 0)
        {
            if (TryInt(packet.Slice(3, 5), out var roll)
                && TryInt(packet.Slice(8, 5), out var gyro)
                && TryInt(packet.Slice(13, 4), out var wheel))
            {
                return new FastPacket(roll / 100.0, gyro, wheel);
            }
        }
        else if (packet.Length == SlowLength)
        {
            var tag = Encoding.ASCII.GetString(packet[..3]);
            if (BikeTelemetryTags.All.Contains(tag) && AllIn(packet[3..], "-.0123456789"))
            {
                var raw = Encoding.ASCII.GetString(packet[3..]);
                double? value = double.TryParse(
                    raw,
                    NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint,
                    CultureInfo.InvariantCulture,
                    out var parsed) ? parsed : null;
                return new SlowPacket(tag, raw, value);
            }
        }

        return new MalformedPacket(Convert.ToHexString(packet));
    }

    private static bool TryInt(ReadOnlySpan<byte> field, out int value)
    {
        value = 0;
        return AllIn(field, "-0123456789")
            && int.TryParse(
                Encoding.ASCII.GetString(field),
                NumberStyles.AllowLeadingSign,
                CultureInfo.InvariantCulture,
                out value);
    }

    private static bool AllIn(ReadOnlySpan<byte> field, string allowed)
    {
        foreach (var b in field)
        {
            if (allowed.IndexOf((char)b, StringComparison.Ordinal) < 0)
            {
                return false;
            }
        }

        return true;
    }
}
