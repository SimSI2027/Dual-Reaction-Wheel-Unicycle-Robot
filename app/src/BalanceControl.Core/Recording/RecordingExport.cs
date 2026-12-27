using System.Globalization;
using System.IO.Compression;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Recording;

/// <summary>What an export wrote, or why there is none.</summary>
public sealed record ExportResult(bool Success, string Message, string? Folder = null, int Runs = 0);

/// <summary>
/// Turns a recording into a sanitised folder in the form of the test-data pack (protocol/recording-format.md, "Export"). Every line is
/// built again from the fields the format knows; anything else is dropped. At the end the finished files are searched once more, and an
/// export in which anything is found is deleted.
/// </summary>
public sealed class RecordingExport(Sanitiser clean)
{
    private const double Step = 0.005; // one control step of the 200 Hz stream
    private const int Pad = 400; // steps kept before and after a run (2 s)
    private const int Gap = 100; // motors at 0 for fewer steps than this do not split a run (0.5 s)
    private const double PadSeconds = 2.0;

    /// <summary>What a law frame of the fast data tells (open firmware 2.1.1): the columns of law/&lt;session&gt;.csv after rec_s, frame, run and t.</summary>
    private static readonly string[] Law =
        ["phase", "asked", "phase_s", "sweeps", "to_go", "plan_common", "plan_speed", "grip", "creep", "stop_cost", "gentle", "strength", "steering", "tyre"];

    private static readonly string[] Columns =
        ["roll", "pitch", "yaw", "gyro_roll", "gyro_pitch", "gyro_yaw", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c"];

    private static readonly string[] State1 =
        ["version", "mode", "reason", "flags", "zero_roll", "zero_pitch", "features", "deadzone", "tick_us_max", "battery_v", "ticks", "imu_missing"];

    private static readonly string[] State2 =
    [
        "version", "mode", "reason", "flags", "zero_roll", "zero_pitch", "est_roll", "est_pitch", "features", "tick_us_max", "tick_us_last",
        "battery_v", "ticks", "imu_late", "frames_ok", "link_errors", "watchdog_resets",
    ];

    private const string IndexHeader =
        "run,session,firmware,settings,features,start_rec_s,seconds_on,roll_at_start,pitch_at_start,peak_fly,peak_drive,firmware_reason_after,started_by,ended_by,keys,note,source,rate_hz";

    private enum Field
    {
        Number,
        Flag,

        /// <summary>Text, cleaned.</summary>
        Text,

        /// <summary>Bytes a robot sent: kept only if they look like it.</summary>
        Received,

        /// <summary>One frame of a black box: thirteen bytes whose checksum is right, numbers only.</summary>
        Frame,

        /// <summary>Bytes the app sent.</summary>
        Sent,
        Numbers,
    }

    /// <summary>The fields of the format. What is not in here does not get into an export.</summary>
    private static readonly Dictionary<string, (string Name, Field Is)[]> Known = new(StringComparer.Ordinal)
    {
        ["rx"] = [("hex", Field.Received)],
        ["s"] =
        [
            ("roll", Field.Number), ("pitch", Field.Number), ("rate", Field.Number), ("wheel", Field.Number), ("fly_a", Field.Number),
            ("fly_b", Field.Number), ("drive", Field.Number), ("battery", Field.Number), ("page", Field.Numbers),
        ],
        ["tag"] = [("tag", Field.Text), ("raw", Field.Text)],
        ["bad"] = [("hex", Field.Received)],
        ["fd"] =
        [
            ("tick", Field.Number), ("every", Field.Number), ("roll", Field.Number), ("pitch", Field.Number), ("yaw", Field.Number), ("fly_a", Field.Number),
            ("fly_b", Field.Number), ("drive", Field.Number), ("pwm_a", Field.Number), ("pwm_b", Field.Number), ("pwm_c", Field.Number), ("lost", Field.Number),
        ],
        ["fs"] =
        [
            ("tick", Field.Number), ("mode", Field.Number), ("reason", Field.Number), ("battery_v", Field.Number), ("yaw", Field.Number),
            ("est_roll", Field.Number), ("est_pitch", Field.Number), ("late", Field.Number),
        ],
        ["fl"] = [("tick", Field.Number), .. Law.Select(n => (n, Field.Number))],
        ["bb"] = [("hex", Field.Frame)],
        ["fn"] = [("tick", Field.Number), ("what", Field.Number), ("turn_law", Field.Number), ("drive_law", Field.Number), ("a", Field.Number), ("b", Field.Number)],
        ["f1"] = [("v", Field.Numbers)],
        ["f2"] = [("layout", Field.Number), .. State1.Union(State2).Select(n => (n, Field.Number))],
        ["f3"] = [("event", Field.Number), ("tick", Field.Number), ("args", Field.Numbers)],
        ["tx"] = [("n", Field.Number), ("hex", Field.Sent), ("name", Field.Text), ("why", Field.Text)],
        ["ack"] = [("n", Field.Number), ("ok", Field.Flag), ("ms", Field.Number), ("error", Field.Text)],
        ["state"] =
        [
            ("armed", Field.Flag), ("running", Field.Flag), ("supervised", Field.Flag), ("mode", Field.Text), ("stop_confirmed", Field.Flag),
            ("run_limit_s", Field.Number),
        ],
        ["event"] = [("cat", Field.Text), ("sev", Field.Text), ("msg", Field.Text), ("detail", Field.Text)],
        ["fw"] =
        [
            ("version", Field.Number), ("name", Field.Text), ("reason", Field.Number), ("flags", Field.Number), ("zero_roll", Field.Number),
            ("zero_pitch", Field.Number),
        ],
        ["page"] = [("page", Field.Number), ("values", Field.Numbers)],
        ["mark"] = [("script", Field.Text), ("step", Field.Text), ("what", Field.Text), ("text", Field.Text)],
        ["voice"] = [("dir", Field.Text), ("text", Field.Text), ("conf", Field.Number), ("taken", Field.Flag)],
        ["sound"] = [("heard", Field.Flag), ("ms", Field.Number)],
        ["input"] = [("drive", Field.Number), ("turn", Field.Number)],
        ["end"] = [("why", Field.Text), ("lines", Field.Number)],
    };

    /// <summary>One run, from either source, before it gets its number.</summary>
    private sealed class Run
    {
        /// <summary>A run from the fast data: the robot's control step at its t = 0, and the steps and recording seconds its rows span.</summary>
        public (double Zero, double From, double To, double RecFrom, double RecTo)? Ticks { get; init; }

        public required double Start { get; init; } // in the app's recording when there is one
        public required double SecondsOn { get; init; }
        public required string Csv { get; init; }
        public required string Source { get; init; }
        public required double Rate { get; init; }
        public double? Roll { get; init; }
        public double? Pitch { get; init; }
        public double PeakFly { get; init; }
        public double PeakDrive { get; init; }
        public string Features { get; init; } = string.Empty;
        public string Reason { get; init; } = string.Empty;

        /// <summary>Of the firmware, from its state frames over USB.</summary>
        public double? Version { get; init; }
    }

    /// <param name="app">The app's recording; null when there is only the one over USB.</param>
    /// <param name="usb">The recording over USB of the same time, if there is one.</param>
    /// <param name="parent">The folder the export's own folder is made in.</param>
    public ExportResult Write(string? app, string? usb, string parent)
    {
        string? folder = null;
        try
        {
            var headers = new[] { app, usb }.OfType<string>().Select(RecordingReader.ReadHeader).ToList();
            if (headers.Count == 0)
            {
                return new ExportResult(false, "There is nothing to export.");
            }

            var day = (headers[0].Start ?? File.GetLastWriteTime(app ?? usb!)).ToLocalTime().ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
            var session = NewFolder(parent, day, out folder);
            Directory.CreateDirectory(Path.Combine(folder, "runs"));

            var all = app is null ? [] : RecordingReader.Read(app).Where(l => l.Kind is not ("rx" or "bad" or "ack" or "voice")).ToList();
            var lines = all.Where(l => l.Kind is not ("fd" or "fs" or "fl" or "bb" or "fn")).ToList();
            if (app is not null)
            {
                Rewrite(app, Path.Combine(folder, "recording.jsonl.gz"));
            }

            var runs = new List<Run>();
            if (usb is not null)
            {
                Rewrite(usb, Path.Combine(folder, "usb.jsonl.gz"));
                var shift = app is not null && headers[0].Start is { } a && headers[1].Start is { } u ? (u - a).TotalSeconds : 0;
                runs.AddRange(UsbRuns(usb, shift, folder, session));
            }

            // What was also recorded more finely is not written twice: USB (200 a second) before the fast data (50 or 25), that before the status line (5).
            runs.AddRange(FastRuns(all).Where(r => !runs.Any(x => r.Start < x.Start + x.SecondsOn + 1 && x.Start < r.Start + r.SecondsOn + 1)).ToList());
            runs.AddRange(AppRuns(lines, headers[0]).Where(r => !runs.Any(x => r.Start < x.Start + x.SecondsOn + 1 && x.Start < r.Start + r.SecondsOn + 1)).ToList());
            runs.Sort((x, y) => x.Start.CompareTo(y.Start));
            var index = new StringBuilder(IndexHeader).Append('\n');
            for (var i = 0; i < runs.Count; i++)
            {
                var name = string.Create(CultureInfo.InvariantCulture, $"{session}-{i:00}");
                Pack(Path.Combine(folder, "runs", name + ".csv.gz"), w => w.Write(runs[i].Csv));
                index.Append(IndexRow(name, session, runs[i], lines)).Append('\n');
            }

            File.WriteAllText(Path.Combine(folder, "runs", "index.csv"), index.ToString());
            WriteLaw(all, runs, Path.Combine(folder, "law", session + ".csv"));
            File.WriteAllText(Path.Combine(folder, "README.txt"), Readme(session, headers[0], runs.Count));

            var left = Search(folder);
            if (left.Count > 0)
            {
                Directory.Delete(folder, recursive: true);
                return new ExportResult(false, $"The export was deleted: the last check still found {string.Join(", ", left)}. The recording itself is untouched.");
            }

            return new ExportResult(true, runs.Count == 1 ? "Exported, with 1 run." : $"Exported, with {runs.Count} runs.", folder, runs.Count);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or RecordingException or InvalidDataException)
        {
            // Half an export was not searched: it does not stay.
            if (folder is not null && Directory.Exists(folder))
            {
                try
                {
                    Directory.Delete(folder, recursive: true);
                }
                catch (Exception gone) when (gone is IOException or UnauthorizedAccessException)
                {
                    return new ExportResult(false, "The export failed, and its unfinished folder could not be deleted. Do not pass it on.", folder);
                }
            }

            return new ExportResult(false, ex is RecordingException ? ex.Message : "The export failed: a file could not be read or written.");
        }
    }

    // ---- sanitising ---------------------------------------------------------------------------

    /// <summary>Every line again, with the fields the format knows and nothing else.</summary>
    private void Rewrite(string from, string to) => Pack(to, writer =>
    {
        var header = RecordingReader.ReadHeader(from);
        var first = new RecordingLine("recording", 0).Add("format", RecordingLine.Format).Add("source", Word(header.Source)).Add("program", Word(header.Program))
            .Add("robot", Word(header.Robot)).Add("demo", header.Demo).Add("settings", Settings(from));
        writer.Write(first.ToString());
        writer.Write('\n');
        var frames = FrameBytes(RecordingReader.Read(from).Where(l => l.Kind == "rx").Select(l => l.Bytes("hex") ?? []));
        var received = 0;
        foreach (var line in RecordingReader.Read(from))
        {
            if (Sanitised(line, line.Kind == "rx" ? frames[received++] : null) is { } kept)
            {
                writer.Write(kept);
                writer.Write('\n');
            }
        }
    });

    /// <summary>
    /// For each notification, which of its bytes belong to a frame of the open firmware's fast data whose checksum is right. A frame
    /// may begin in one notification and end in the next, so they are read as the one stream they were.
    /// </summary>
    internal static List<bool[]> FrameBytes(IEnumerable<byte[]> notifications)
    {
        var parts = notifications.ToList();
        var stream = parts.SelectMany(p => p).ToArray();
        var inFrame = new bool[stream.Length];
        for (var at = 0; at < stream.Length;)
        {
            if (UnicycleFastData.IsStart(stream[at]) && at + UnicycleFastData.Size <= stream.Length
                && UnicycleFastData.Decode(stream.AsSpan(at, UnicycleFastData.Size)) is not null)
            {
                inFrame.AsSpan(at, UnicycleFastData.Size).Fill(true);
                at += UnicycleFastData.Size;
            }
            else
            {
                at++;
            }
        }

        var result = new List<bool[]>(parts.Count);
        var from = 0;
        foreach (var part in parts)
        {
            result.Add(inFrame[from..(from + part.Length)]);
            from += part.Length;
        }

        return result;
    }

    private JsonObject? Settings(string from)
    {
        using var stream = File.Open(from, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
        var first = RecordingReader.FirstLine(stream);
        if (first is null || !first.Fields.TryGetProperty("settings", out var settings) || settings.ValueKind != JsonValueKind.Object)
        {
            return null;
        }

        var kept = new JsonObject();
        foreach (var item in settings.EnumerateObject())
        {
            if (IsName(item.Name) && Value(item.Value) is { } value)
            {
                kept[item.Name] = value;
            }
        }

        return kept;
    }

    /// <param name="line">One line of a recording.</param>
    /// <param name="frames">For an <c>rx</c> line: which of its bytes belong to a frame of fast data (<see cref="FrameBytes"/>).</param>
    internal string? Sanitised(RecordedLine line, bool[]? frames = null)
    {
        var kept = new RecordingLine(line.Kind, line.T);
        if (line.Kind == "set")
        {
            return line.Text("name") is { } name && IsName(name) && line.Fields.TryGetProperty("value", out var value)
                ? kept.Add("name", name).Add("value", Value(value)).ToString()
                : null;
        }

        if (!Known.TryGetValue(line.Kind, out var fields))
        {
            return null;
        }

        foreach (var (name, kind) in fields)
        {
            switch (kind)
            {
                case Field.Number:
                    kept.Add(name, line.Number(name));
                    break;
                case Field.Flag:
                    kept.Add(name, line.Flag(name));
                    break;
                case Field.Text:
                    kept.Add(name, line.Text(name) is { } text ? clean.Clean(text) : null);
                    break;
                case Field.Numbers:
                    kept.Add(name, line.Numbers(name) is { } numbers ? new JsonArray([.. numbers.Select(n => (JsonNode)n)]) : null);
                    break;
                case Field.Sent:
                    kept.Add(name, line.Bytes(name) is { Length: <= 20 } sent ? Convert.ToHexString(sent) : null);
                    break;
                case Field.Frame:
                    if (line.Bytes(name) is not { } frame || UnicycleFastData.Decode(frame) is not FastBoxFrame)
                    {
                        return null;
                    }

                    kept.Add(name, Convert.ToHexString(frame));
                    break;
                case Field.Received:
                    if (line.Bytes(name) is not { } bytes || !(LooksLikeARobot(bytes) || LooksLikeFastData(bytes, frames)))
                    {
                        return null;
                    }

                    kept.Add(name, Convert.ToHexString(bytes));
                    break;
            }
        }

        return kept.ToString();
    }

    /// <summary>
    /// The letters of the unicycle's status line and of the bicycle's packets, and no others: a name, an address or a path cannot be
    /// written with them.
    /// </summary>
    internal static bool LooksLikeARobot(ReadOnlySpan<byte> bytes)
    {
        if (DeviceProfiles.Find("stm32-balance-bike")!.ParseTelemetry(bytes) is not MalformedPacket)
        {
            return true;
        }

        foreach (var b in bytes)
        {
            if (!(b is (byte)' ' or (byte)'.' or (byte)'-' or (byte)':' or (byte)';' or (byte)'V' or 0 or (byte)'d' or (byte)'x'
                or (>= (byte)'0' and <= (byte)'9') or (>= (byte)'A' and <= (byte)'K')))
            {
                return false;
            }
        }

        // An address has these letters too, but a status line never has five pairs with colons in a row.
        return new Sanitiser().Find(Encoding.Latin1.GetString(bytes)).All(f => f != "[address]" && f != "[id]");
    }

    /// <summary>
    /// A notification of an open firmware that sends its fast data: frames whose checksum is right, and between them nothing but the
    /// letters of a status line. A frame holds numbers only (angles, speeds, commands); what does not check is not kept.
    /// </summary>
    private static bool LooksLikeFastData(byte[] bytes, bool[]? frames)
    {
        if (frames is null || frames.Length != bytes.Length || !frames.Contains(true))
        {
            return false;
        }

        return LooksLikeARobot([.. bytes.Where((_, i) => !frames[i])]);
    }

    private JsonNode? Value(JsonElement value) => value.ValueKind switch
    {
        JsonValueKind.True or JsonValueKind.False => value.GetBoolean(),
        JsonValueKind.Number => value.GetDouble(),
        JsonValueKind.String => clean.Clean(value.GetString()!),
        _ => null,
    };

    private string Word(string text) => clean.Clean(text);

    private static bool IsName(string text) => text.Length is > 0 and <= 40 && text.All(c => char.IsAsciiLetterLower(c) || char.IsAsciiDigit(c) || c == '_');

    /// <summary>Everything that was written, read again and searched. Returns the kinds of what is left.</summary>
    private List<string> Search(string folder)
    {
        var left = new HashSet<string>(StringComparer.Ordinal);
        foreach (var file in Directory.EnumerateFiles(folder, "*", SearchOption.AllDirectories))
        {
            left.UnionWith(clean.Find(Path.GetFileName(file)));
            if (file.EndsWith(".jsonl.gz", StringComparison.Ordinal))
            {
                using var stream = File.OpenRead(file);
                foreach (var line in RecordingReader.Read(stream))
                {
                    Search(line.Fields, left);
                }

                var header = RecordingReader.ReadHeader(file);
                if (header.Start is not null)
                {
                    left.Add("[time]");
                }

                continue;
            }

            using var raw = File.OpenRead(file);
            using Stream plain = file.EndsWith(".gz", StringComparison.Ordinal) ? new GZipStream(raw, CompressionMode.Decompress) : raw;
            using var text = new StreamReader(plain);
            while (text.ReadLine() is { } row)
            {
                left.UnionWith(clean.Find(row));
            }
        }

        return [.. left];
    }

    private void Search(JsonElement fields, HashSet<string> left)
    {
        foreach (var field in fields.EnumerateObject())
        {
            if (field.Name != "hex" && field.Value.ValueKind == JsonValueKind.String)
            {
                left.UnionWith(clean.Find(field.Value.GetString()!));
            }
        }
    }

    // ---- runs over USB ------------------------------------------------------------------------

    private static List<Run> UsbRuns(string usb, double shift, string folder, string session)
    {
        var steps = new List<float[]>();
        var times = new List<double>();
        var states = new List<(double T, int Step, RecordedLine Line)>();
        foreach (var line in RecordingReader.Read(usb))
        {
            if (line.Kind == "f1" && line.Numbers("v") is { Length: 12 } v)
            {
                steps.Add([.. v.Select(x => (float)x)]);
                times.Add(line.T);
            }
            else if (line.Kind == "f2")
            {
                states.Add((line.T, steps.Count, line));
            }
        }

        WriteStates(states, 1, State1, Path.Combine(folder, "states", session + ".csv"));
        WriteStates(states, 2, State2, Path.Combine(folder, "states2", session + ".csv"));

        var runs = new List<Run>();
        for (var i = 0; i < steps.Count; i++)
        {
            if (!On(steps[i]))
            {
                continue;
            }

            var last = i;
            for (var j = i; j < steps.Count && j - last <= Gap; j++)
            {
                last = On(steps[j]) ? j : last;
            }

            var csv = new StringBuilder("t,").AppendJoin(',', Columns).Append('\n');
            for (var j = Math.Max(0, i - Pad); j < Math.Min(steps.Count, last + 1 + Pad); j++)
            {
                csv.Append(CultureInfo.InvariantCulture, $"{(j - i) * Step:0.000}");
                for (var c = 0; c < Columns.Length; c++)
                {
                    csv.Append(',').Append(steps[j][c].ToString(c < 3 ? "0.000" : "0", CultureInfo.InvariantCulture));
                }

                csv.Append('\n');
            }

            var on = steps.GetRange(i, last - i + 1);
            runs.Add(new Run
            {
                Start = times[i] + shift, SecondsOn = (last - i + 1) * Step, Csv = csv.ToString(), Source = "usb", Rate = 200,
                Roll = steps[i][0], Pitch = steps[i][1], PeakFly = on.Max(s => Math.Max(Math.Abs(s[6]), Math.Abs(s[7]))), PeakDrive = on.Max(s => Math.Abs(s[8])),
                Features = Text(states.LastOrDefault(s => s.Step <= i).Line?.Number("features")),
                Version = states.LastOrDefault(s => s.Step <= last).Line?.Number("version"),
                Reason = Text(states.FirstOrDefault(s => s.Step > last).Line?.Number("reason")),
            });
            i = last;
        }

        return runs;

        static bool On(float[] v) => v[9] != 0 || v[10] != 0 || v[11] != 0;
        static string Text(double? value) => value?.ToString("0", CultureInfo.InvariantCulture) ?? string.Empty;
    }

    /// <summary>
    /// What the control law told in its law frames (open firmware 2.1.1), one row each: the recording's seconds, the robot's control step,
    /// the number of the run it fell into (-1: none) and the seconds in that run, on the robot's own clock as the run's rows are.
    /// </summary>
    private static void WriteLaw(List<RecordedLine> all, List<Run> runs, string path)
    {
        var rows = all.Where(l => l.Kind == "fl" && l.Number("tick") is not null).ToList();
        if (rows.Count == 0)
        {
            return;
        }

        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var csv = new StringBuilder("rec_s,frame,run,t,").AppendJoin(',', Law).Append('\n');
        foreach (var line in rows)
        {
            var tick = line.Number("tick")!.Value;
            var run = runs.FindIndex(r => r.Ticks is { } k && tick >= k.From && tick <= k.To && line.T >= k.RecFrom - 1 && line.T <= k.RecTo + 1);
            var t = run < 0 ? 0 : (tick - runs[run].Ticks!.Value.Zero) * Step;
            csv.Append(CultureInfo.InvariantCulture, $"{line.T:0.000},{tick:0},{run},{t:0.000}");
            foreach (var name in Law)
            {
                csv.Append(',').Append(line.Number(name)?.ToString("0.####", CultureInfo.InvariantCulture) ?? "0");
            }

            csv.Append('\n');
        }

        File.WriteAllText(path, csv.ToString());
    }

    private static void WriteStates(List<(double T, int Step, RecordedLine Line)> states, int layout, string[] names, string path)
    {
        var rows = states.Where(s => s.Line.Number("layout") == layout).ToList();
        if (rows.Count == 0)
        {
            return;
        }

        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var csv = new StringBuilder("rec_s,frame,").AppendJoin(',', names).Append('\n');
        foreach (var (t, step, line) in rows)
        {
            csv.Append(CultureInfo.InvariantCulture, $"{t:0.000},{step}");
            foreach (var name in names)
            {
                var digits = name is "zero_roll" or "zero_pitch" or "est_roll" or "est_pitch" or "battery_v" ? "0.00" : "0";
                csv.Append(',').Append(line.Number(name)?.ToString(digits, CultureInfo.InvariantCulture));
            }

            csv.Append('\n');
        }

        File.WriteAllText(path, csv.ToString());
    }

    // ---- runs in the fast data -----------------------------------------------------------------

    /// <summary>
    /// Runs from the open firmware's fast data in the app's recording: as over USB a run is a stretch with a motor command, but a row
    /// comes every 20 or 40 ms and carries no rates of turn. Its time is the robot's own count of control steps.
    /// </summary>
    private static List<Run> FastRuns(List<RecordedLine> lines)
    {
        var runs = new List<Run>();
        var rows = InOrder(lines.Where(l => l.Kind == "fd" && l.Number("tick") is not null && l.Number("yaw") is not null && l.Number("every") is 4.0 or 8.0));
        var states = lines.Where(l => l.Kind == "fs").ToList();
        for (var i = 0; i < rows.Count; i++)
        {
            if (!On(rows[i]))
            {
                continue;
            }

            // One run: the same rate, the robot's count going up (a switch-off begins it again), motors at rest for less than 0.5 s.
            var (every, last) = (rows[i].Number("every")!.Value, i);
            for (var j = i + 1; j < rows.Count && Follows(rows[j - 1], rows[j], every) && Tick(rows[j]) - Tick(rows[last]) <= Gap; j++)
            {
                last = On(rows[j]) ? j : last;
            }

            var first = i;
            while (first > 0 && Follows(rows[first - 1], rows[first], every) && Tick(rows[i]) - Tick(rows[first - 1]) <= Pad)
            {
                first--;
            }

            var end = last;
            while (end + 1 < rows.Count && Follows(rows[end], rows[end + 1], every) && Tick(rows[end + 1]) - Tick(rows[last]) <= Pad)
            {
                end++;
            }

            var csv = new StringBuilder("t,").AppendJoin(',', Columns).Append('\n');
            for (var j = first; j <= end; j++)
            {
                csv.Append(CultureInfo.InvariantCulture, $"{(Tick(rows[j]) - Tick(rows[i])) * Step:0.000}");
                foreach (var column in Columns)
                {
                    var digits = column is "roll" or "pitch" or "yaw" ? "0.00" : column is "fly_a" or "fly_b" or "drive" ? "0.##" : "0";
                    csv.Append(',').Append(rows[j].Number(column)?.ToString(digits, CultureInfo.InvariantCulture));
                }

                csv.Append('\n');
            }

            var on = rows.GetRange(i, last - i + 1);
            runs.Add(new Run
            {
                Start = rows[i].T, SecondsOn = (Tick(rows[last]) - Tick(rows[i]) + every) * Step, Csv = csv.ToString(), Source = "fast", Rate = 200 / every,
                Ticks = (Tick(rows[i]), Tick(rows[first]), Tick(rows[end]), rows[first].T, rows[end].T),
                Roll = rows[i].Number("roll"), Pitch = rows[i].Number("pitch"),
                PeakFly = on.Max(r => Math.Max(Math.Abs(r.Number("fly_a") ?? 0), Math.Abs(r.Number("fly_b") ?? 0))), PeakDrive = on.Max(r => Math.Abs(r.Number("drive") ?? 0)),
                Reason = states.FirstOrDefault(s => s.T > rows[last].T)?.Number("reason")?.ToString("0", CultureInfo.InvariantCulture) ?? string.Empty,
            });
            i = end;
        }

        return runs;

        // Frames that came late or twice (the robot's Bluetooth module overran, see UnicycleStatusDecoder) go to their place, or away: they cut no run.
        static List<RecordedLine> InOrder(IEnumerable<RecordedLine> frames)
        {
            var sorted = new List<RecordedLine>();
            foreach (var frame in frames)
            {
                var at = sorted.Count;
                while (at > 0 && sorted.Count - at < 32 && Tick(sorted[at - 1]) > Tick(frame) && frame.T - sorted[at - 1].T < 1 && sorted[at - 1].Number("every") == frame.Number("every"))
                {
                    at--;
                }

                var back = at < sorted.Count && at > 0 && Tick(sorted[at - 1]) <= Tick(frame); // not a robot that was switched off and counts from 0 again
                if (at == sorted.Count && at > 0 && Tick(sorted[at - 1]) == Tick(frame) && frame.T - sorted[at - 1].T < 1)
                {
                    continue;
                }

                if (at == sorted.Count || !back)
                {
                    sorted.Add(frame);
                }
                else if (Tick(sorted[at - 1]) < Tick(frame))
                {
                    sorted.Insert(at, frame);
                }
            }

            return sorted;
        }

        static bool On(RecordedLine r) => r.Number("pwm_a") is not (null or 0) || r.Number("pwm_b") is not (null or 0) || r.Number("pwm_c") is not (null or 0);
        static double Tick(RecordedLine r) => r.Number("tick")!.Value;
        static bool Follows(RecordedLine before, RecordedLine after, double every) => after.Number("every") == every && Tick(after) > Tick(before);
    }

    // ---- runs in the app's recording ------------------------------------------------------------

    private static List<Run> AppRuns(List<RecordedLine> lines, RecordingHeader header)
    {
        var runs = new List<Run>();
        if (header.Source != "app")
        {
            return runs;
        }

        double? began = null;
        foreach (var line in lines.Where(l => l.Kind is "state" or "end").Append(new RecordedLine("end", lines.Count > 0 ? lines[^1].T : 0, default)))
        {
            var running = line.Kind == "state" && line.Flag("running") == true;
            if (running && began is null)
            {
                // From the start frame, which went out just before.
                began = lines.LastOrDefault(l => l.Kind == "tx" && l.Text("name") == "start" && l.T <= line.T + 0.1 && line.T - l.T < 1)?.T ?? line.T;
            }
            else if (!running && began is { } start)
            {
                runs.Add(AppRun(lines, start, line.T));
                began = null;
            }
        }

        return runs;
    }

    private static Run AppRun(List<RecordedLine> lines, double start, double end)
    {
        var rows = lines.Where(l => l.Kind == "s" && l.T >= start - PadSeconds && l.T <= end + PadSeconds).ToList();
        var csv = new StringBuilder("t,").AppendJoin(',', Columns).Append('\n');
        foreach (var row in rows)
        {
            csv.Append(CultureInfo.InvariantCulture, $"{row.T - start:0.000}");
            foreach (var column in Columns)
            {
                csv.Append(',').Append(row.Number(column)?.ToString(column is "roll" or "pitch" ? "0.000" : "0", CultureInfo.InvariantCulture));
            }

            csv.Append('\n');
        }

        var on = rows.Where(r => r.T >= start && r.T <= end).ToList();
        return new Run
        {
            Start = start, SecondsOn = end - start, Csv = csv.ToString(), Source = "bluetooth",
            Rate = on.Count > 1 ? Math.Round((on.Count - 1) / (on[^1].T - on[0].T), 1) : 0,
            Roll = rows.LastOrDefault(r => r.T <= start)?.Number("roll"), Pitch = rows.LastOrDefault(r => r.T <= start)?.Number("pitch"),
            PeakFly = on.Select(r => Math.Max(Math.Abs(r.Number("fly_a") ?? 0), Math.Abs(r.Number("fly_b") ?? 0))).DefaultIfEmpty().Max(),
            PeakDrive = on.Select(r => Math.Abs(r.Number("drive") ?? 0)).DefaultIfEmpty().Max(),
        };
    }

    // ---- index ----------------------------------------------------------------------------------

    private string IndexRow(string name, string session, Run run, List<RecordedLine> app)
    {
        var end = run.Start + run.SecondsOn;
        var start = app.LastOrDefault(l => l.Kind == "tx" && l.Text("name") == "start" && Math.Abs(l.T - run.Start) < 1.5);
        var stop = app.FirstOrDefault(l => l.Kind == "tx" && l.Text("name") == "stop" && l.T >= run.Start && l.T <= end + 1.5);
        var firmware = app.LastOrDefault(l => l.Kind == "fw" && l.T <= end)?.Number("version") ?? run.Version;
        var reason = run.Reason.Length > 0 ? run.Reason
            : app.FirstOrDefault(l => l.Kind == "fw" && l.T > end)?.Number("reason")?.ToString("0", CultureInfo.InvariantCulture) ?? string.Empty;
        var pages = Enumerable.Range(1, 3).Select(n => app.LastOrDefault(l => l.Kind == "page" && l.Number("page") == n && l.T <= run.Start)?.Numbers("values")).ToList();
        var mark = app.LastOrDefault(l => l.Kind == "mark" && l.T <= end);
        string[] fields =
        [
            name, session,
            firmware switch
            {
                null => "unknown",
                0 => "stock",
                { } v => string.Create(CultureInfo.InvariantCulture, $"{(v >= 200 ? "open" : "rework")} {(int)v / 100}.{(int)v / 10 % 10}.{(int)v % 10}"),
            },
            pages.Any(p => p is null) ? string.Empty : string.Join(" | ", pages.Select(p => string.Join(' ', p!.Select(x => x.ToString("0", CultureInfo.InvariantCulture))))),
            run.Features,
            run.Start.ToString("0.000", CultureInfo.InvariantCulture), run.SecondsOn.ToString("0.00", CultureInfo.InvariantCulture),
            run.Roll?.ToString("0.00", CultureInfo.InvariantCulture) ?? string.Empty, run.Pitch?.ToString("0.00", CultureInfo.InvariantCulture) ?? string.Empty,
            run.PeakFly.ToString("0", CultureInfo.InvariantCulture), run.PeakDrive.ToString("0", CultureInfo.InvariantCulture), reason,
            app.Count == 0 ? string.Empty : start is null ? "own button" : $"app ({start.Text("why")})",
            app.Count == 0 ? string.Empty : stop is null ? "the robot itself, or its switch" : $"app ({stop.Text("why")})",
            Keys(app, run.Start, end),
            mark is null || mark.Text("what") == "end" ? string.Empty : $"{mark.Text("script")} {mark.Text("step")}",
            run.Source, run.Rate.ToString("0.#", CultureInfo.InvariantCulture),
        ];
        // A number stays one: the event log's guard against formulas would quote a minus sign.
        return string.Join(',', fields.Select(f => double.TryParse(f, NumberStyles.Float, CultureInfo.InvariantCulture, out _) ? f : Journal.EventJournal.Csv(clean.Clean(f))));
    }

    /// <summary>
    /// "forward 5.2 to 6.0; left 8.1 to 8.6": the directions held, in seconds since the start; then what the app's test pattern moved with no key
    /// held, "90° left 22.6 to 39.4 (test pattern)". A run with nothing here stood untouched from its start to its end.
    /// </summary>
    private static string Keys(List<RecordedLine> app, double start, double end)
    {
        var held = new List<string>();
        (string Name, double From)? now = null;
        foreach (var line in app.Where(l => l.Kind == "input" && l.T >= start && l.T <= end).Append(new RecordedLine("input", end, default)))
        {
            if (now is { } was)
            {
                held.Add(string.Create(CultureInfo.InvariantCulture, $"{was.Name} {was.From - start:0.0} to {line.T - start:0.0}"));
            }

            var drive = line.Fields.ValueKind == JsonValueKind.Object ? line.Number("drive") ?? 0 : 0;
            var turn = line.Fields.ValueKind == JsonValueKind.Object ? line.Number("turn") ?? 0 : 0;
            var name = string.Join(' ', new[] { drive > 0 ? "forward" : drive < 0 ? "back" : null, turn > 0 ? "left" : turn < 0 ? "right" : null }.OfType<string>());
            now = name.Length > 0 ? (name, line.T) : null;
        }

        // The last step ends with the pattern's own note or with the run.
        var steps = app.Where(l => l.Kind == "event" && l.T >= start - 1.5 && l.T <= end + 1.5 && l.Text("msg")?.StartsWith("Test pattern", StringComparison.Ordinal) == true).ToList();
        for (var i = 0; i < steps.Count; i++)
        {
            if (steps[i].Text("msg")!.StartsWith("Test pattern: step", StringComparison.Ordinal) && steps[i].Text("detail") is { } step && !step.StartsWith("stand", StringComparison.Ordinal))
            {
                var over = i + 1 < steps.Count ? Math.Min(steps[i + 1].T, end) : end;
                held.Add(string.Create(CultureInfo.InvariantCulture, $"{step} {steps[i].T - start:0.0} to {over - start:0.0} (test pattern)"));
            }
        }

        return string.Join("; ", held);
    }

    // ---- files ----------------------------------------------------------------------------------

    /// <summary>"2026-12-16-a", then -b: the date is the only trace of time.</summary>
    private static string NewFolder(string parent, string day, out string folder)
    {
        for (var letter = 'a'; letter <= 'z'; letter++)
        {
            folder = Path.Combine(parent, $"{day}-{letter}");
            if (!Directory.Exists(folder) && !File.Exists(folder))
            {
                Directory.CreateDirectory(folder);
                return $"{day}-{letter}";
            }
        }

        throw new IOException("There are already 26 exports of that day in this folder.");
    }

    /// <summary>No file name and no time in the gzip header: the same recording gives the same bytes.</summary>
    private static void Pack(string path, Action<TextWriter> write)
    {
        using var file = File.Create(path);
        using var zip = new GZipStream(file, CompressionLevel.Optimal);
        using var text = new StreamWriter(zip, new UTF8Encoding(false));
        write(text);
    }

    private static string Readme(string session, RecordingHeader header, int runs) => string.Create(CultureInfo.InvariantCulture,
        $"""
        Session {session} of a {header.Robot}{(header.Demo ? " (SIMULATED, not a real robot)" : string.Empty)}, {runs} run(s).

        Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
        It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
        since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
        Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
        Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
        fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
        mean since the row before, t counted in the robot's own control steps.

        """);
}
