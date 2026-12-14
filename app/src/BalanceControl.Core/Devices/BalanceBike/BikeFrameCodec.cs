using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using BalanceControl.Core.Protocol;

namespace BalanceControl.Core.Devices.BalanceBike;

/// <summary>
/// The bike's drive frame: ASCII <c>f:&lt;speed&gt;s:&lt;steering&gt;</c>, each value <c>d.dd</c> with
/// an optional minus (docs/devices/bike/protocol.md). Anything else is refused, in particular the firmware's
/// tuning tags (B_KP_x … S_KD_x), which set PID gains.
/// </summary>
public static partial class BikeFrameCodec
{
    public const int MaxFrameBytes = 20;

    /// <summary>The tuning tags the firmware parses. They must never be sent.</summary>
    public static readonly IReadOnlyList<string> TuningTags =
        ["B_KP_x", "B_KI_x", "B_KD_x", "S_KP_x", "S_KI_x", "S_KD_x"];

    [GeneratedRegex(@"\Af:(-?[0-9]\.[0-9]{2})s:(-?[0-9]\.[0-9]{2})\z", RegexOptions.CultureInvariant)]
    private static partial Regex DriveFrameShape();

    public static string Format(DriveCommand command) =>
        $"f:{DriveCommand.FormatValue(command.Speed)}s:{DriveCommand.FormatValue(command.Steering)}";

    /// <summary>
    /// Why these bytes must never be sent, or null when they are an allowed drive frame within the
    /// hard caps. Mirrors stm32bc.transmit.forbidden_reason for the firmware family.
    /// </summary>
    public static string? ForbiddenReason(ReadOnlySpan<byte> data)
    {
        if (data.IsEmpty || data.Length > MaxFrameBytes)
        {
            return $"a frame must be 1-{MaxFrameBytes} bytes";
        }

        foreach (var b in data)
        {
            if (b is < 0x20 or > 0x7E)
            {
                return "contains a non-printable byte";
            }
        }

        var text = Encoding.ASCII.GetString(data);
        foreach (var tag in TuningTags)
        {
            if (text.Contains(tag[..4], StringComparison.OrdinalIgnoreCase))
            {
                return $"contains the tuning tag {tag}";
            }
        }

        var match = DriveFrameShape().Match(text);
        if (!match.Success)
        {
            return "not a drive frame f:<d.dd>s:<d.dd>";
        }

        if (Math.Abs(ParseHundredths(match.Groups[1].Value)) > BikeLimits.MaxSpeed)
        {
            return $"speed above the cap {DriveCommand.FormatValue(BikeLimits.MaxSpeed)}";
        }

        if (Math.Abs(ParseHundredths(match.Groups[2].Value)) > BikeLimits.MaxSteering)
        {
            return $"steering above the cap {DriveCommand.FormatValue(BikeLimits.MaxSteering)}";
        }

        return null;
    }

    private static int ParseHundredths(string value)
    {
        var negative = value.StartsWith('-');
        var digits = value.TrimStart('-').Replace(".", string.Empty, StringComparison.Ordinal);
        var magnitude = int.Parse(digits, NumberStyles.None, CultureInfo.InvariantCulture);
        return negative ? -magnitude : magnitude;
    }
}
