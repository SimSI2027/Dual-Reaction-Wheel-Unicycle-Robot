using System.Globalization;
using System.IO.Compression;
using System.Text;
using System.Text.Json;

namespace BalanceControl.Core.Recording;

/// <summary>The file is no recording, or one of a later format.</summary>
public sealed class RecordingException(string message) : Exception(message);

/// <summary>The first line of a recording.</summary>
public sealed record RecordingHeader(int Format, string Source, string Program, string Robot, bool Demo, DateTimeOffset? Start)
{
    /// <summary>The id of the app's profile for this robot.</summary>
    public string ProfileId => RecordingLine.ProfileId(Robot);
}

/// <summary>One line: its kind, its time and its fields.</summary>
public sealed record RecordedLine(string Kind, double T, JsonElement Fields)
{
    public string? Text(string name) => Fields.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    public double? Number(string name) => Fields.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;

    public bool? Flag(string name) => Fields.TryGetProperty(name, out var v) && v.ValueKind is JsonValueKind.True or JsonValueKind.False ? v.GetBoolean() : null;

    /// <summary>A list of numbers; null when it is not there or holds anything else.</summary>
    public double[]? Numbers(string name)
    {
        if (!Fields.TryGetProperty(name, out var v) || v.ValueKind != JsonValueKind.Array)
        {
            return null;
        }

        var list = new double[v.GetArrayLength()];
        for (var i = 0; i < list.Length; i++)
        {
            if (v[i].ValueKind != JsonValueKind.Number)
            {
                return null;
            }

            list[i] = v[i].GetDouble();
        }

        return list;
    }

    public byte[]? Bytes(string name)
    {
        var hex = Text(name);
        return hex is { Length: > 0 } && hex.Length % 2 == 0 && hex.All(char.IsAsciiHexDigit) ? Convert.FromHexString(hex) : null;
    }
}

/// <summary>
/// Reads recordings (protocol/recording-format.md), packed or not, a line at a time: an hour of the 200 Hz stream has 720,000 of
/// them. Unknown kinds and fields come through as they are; a line that is cut short is left out.
/// </summary>
public static class RecordingReader
{
    /// <summary>Longer than any line this format has.</summary>
    private const int LineLimit = 64 * 1024;

    /// <summary>The first line alone.</summary>
    public static RecordingHeader ReadHeader(string path)
    {
        using var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        return Header(Lines(stream).FirstOrDefault());
    }

    /// <summary>Every line after the first.</summary>
    /// <param name="leaveOut">Kinds the caller does not need. Their lines are passed over without being read, which is most of the work.</param>
    public static IEnumerable<RecordedLine> Read(string path, IReadOnlySet<string>? leaveOut = null)
    {
        using var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        foreach (var line in Read(stream, leaveOut))
        {
            yield return line;
        }
    }

    public static IEnumerable<RecordedLine> Read(Stream stream, IReadOnlySet<string>? leaveOut = null)
    {
        var first = true;
        foreach (var line in Lines(stream, leaveOut))
        {
            if (first)
            {
                Header(line);
                first = false;
            }
            else
            {
                yield return line;
            }
        }

        if (first)
        {
            throw new RecordingException("This file is no recording.");
        }
    }

    internal static RecordedLine? FirstLine(Stream stream) => Lines(stream).FirstOrDefault();

    internal static RecordingHeader Header(RecordedLine? line)
    {
        if (line is not { Kind: "recording" } || line.Number("format") is not { } format)
        {
            throw new RecordingException("This file is no recording.");
        }

        if (format > RecordingLine.Format)
        {
            throw new RecordingException("This recording was made by a newer version of the app.");
        }

        return new RecordingHeader(
            (int)format, line.Text("source") ?? "app", line.Text("program") ?? string.Empty, line.Text("robot") ?? string.Empty, line.Flag("demo") == true,
            DateTimeOffset.TryParse(line.Text("start_utc"), CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var start) ? start : null);
    }

    private static IEnumerable<RecordedLine> Lines(Stream stream, IReadOnlySet<string>? leaveOut = null)
    {
        var starts = leaveOut?.Select(k => $"{{\"k\":\"{k}\",").ToArray() ?? [];
        using var text = new StreamReader(Unpacked(stream), Encoding.UTF8);
        while (NextLine(text) is { } line)
        {
            if (Array.Exists(starts, s => line.StartsWith(s, StringComparison.Ordinal)))
            {
                continue;
            }

            if (Parse(line) is { } parsed && leaveOut?.Contains(parsed.Kind) != true)
            {
                yield return parsed;
            }
        }
    }

    /// <summary>A packed file that was cut short gives what is readable of it.</summary>
    private static string? NextLine(StreamReader text)
    {
        try
        {
            return text.ReadLine();
        }
        catch (InvalidDataException)
        {
            return null;
        }
    }

    private static RecordedLine? Parse(string line)
    {
        if (line.Length is 0 or > LineLimit)
        {
            return null;
        }

        try
        {
            var fields = JsonSerializer.Deserialize<JsonElement>(line);
            return fields.ValueKind == JsonValueKind.Object
                && fields.TryGetProperty("k", out var kind) && kind.ValueKind == JsonValueKind.String
                && fields.TryGetProperty("t", out var t) && t.ValueKind == JsonValueKind.Number
                ? new RecordedLine(kind.GetString()!, t.GetDouble(), fields)
                : null;
        }
        catch (JsonException)
        {
            return null;
        }
    }

    private static Stream Unpacked(Stream stream)
    {
        var buffered = new BufferedStream(stream, 64 * 1024);
        var a = buffered.ReadByte();
        var b = buffered.ReadByte();
        buffered.Position = 0;
        return a == 0x1F && b == 0x8B ? new GZipStream(buffered, CompressionMode.Decompress) : buffered;
    }
}
