using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>
/// The robot's status line, about five a second, cut into notifications of up to 20 bytes:
/// <c>  A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25; </c>. A and B are the two angles, C the battery,
/// D and E the reaction wheels, F the drive wheel, G to K one page of gains. A line that lost a piece on
/// the way is reported as garbled, never guessed at.
/// </summary>
public sealed partial class UnicycleStatusDecoder : ITelemetryDecoder
{
    public const string BatteryTag = "C";

    public static IReadOnlyList<string> GainTags { get; } = ["G", "H", "I", "J", "K"];

    /// <summary>Longer than two lines; bytes without an end of line beyond this are dropped.</summary>
    private const int Limit = 256;

    private readonly StringBuilder _buffer = new();
    private bool _synced;

    [GeneratedRegex(@"A:(-?\d+\.\d)B:(-?\d+\.\d)C:(-?\d+\.\d{1,2})VD:(-?\d{1,5})E:(-?\d{1,5})F:(-?\d{1,5})G(-?\d{1,6})H(-?\d{1,6})I(-?\d{1,6})J(-?\d{1,6})K(-?\d{1,6})$")]
    private static partial Regex Line();

    public IReadOnlyList<TelemetryPacket> Decode(ReadOnlySpan<byte> data)
    {
        _buffer.Append(Encoding.Latin1.GetString(data));
        var text = _buffer.ToString();
        var packets = new List<TelemetryPacket>();
        var start = 0;
        for (var end = text.IndexOf(';'); end >= 0; end = text.IndexOf(';', start))
        {
            var line = text[start..end];
            start = end + 1;
            var match = Line().Match(line);

            // The first line after connecting is usually cut in half: not a fault.
            if (_synced && (!match.Success || line[..match.Index].Trim().Length > 0))
            {
                packets.Add(new MalformedPacket(Convert.ToHexString(Encoding.Latin1.GetBytes(line))));
            }

            if (match.Success)
            {
                _synced = true;
                Add(packets, match);
            }
        }

        _buffer.Clear();
        _buffer.Append(text.AsSpan(Math.Max(start, text.Length - Limit)));
        return packets;
    }

    private static void Add(List<TelemetryPacket> packets, Match line)
    {
        var g = line.Groups;
        for (var i = 0; i < GainTags.Count; i++)
        {
            packets.Add(new SlowPacket(GainTags[i], g[7 + i].Value, Number(g[7 + i].Value)));
        }

        packets.Add(new SlowPacket(BatteryTag, g[3].Value, Number(g[3].Value)));
        packets.Add(new FastPacket(Number(g[1].Value), (int)Number(g[6].Value), (int)Number(g[4].Value))
        {
            Pitch = Number(g[2].Value),
            WheelB = (int)Number(g[5].Value),
        });
    }

    private static double Number(string text) => double.Parse(text, NumberStyles.Float, CultureInfo.InvariantCulture);
}
