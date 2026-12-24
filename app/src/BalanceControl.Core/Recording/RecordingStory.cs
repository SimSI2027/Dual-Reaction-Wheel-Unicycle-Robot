using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;

namespace BalanceControl.Core.Recording;

/// <summary>One run in an app's recording.</summary>
/// <param name="Number">Counts from 1 within its recording.</param>
/// <param name="Start">The start frame, in seconds since the recording began.</param>
/// <param name="End">When the app saw it end.</param>
/// <param name="Ended">What ended it, in the words the recording holds.</param>
public sealed record RecordedRun(int Number, double Start, double End, string Ended)
{
    public double Seconds => End - Start;

    /// <summary>"Ran 30.0 s · time limit".</summary>
    public string Text => string.Create(CultureInfo.CurrentCulture, $"Ran {Seconds:0.0} s · {Ended}");
}

/// <summary>
/// What happened in a recording, in one line. The words for an end are the recording's own, shown as they were written:
/// they may change from version to version (protocol/recording-format.md), so nothing is worked out from them.
/// </summary>
public sealed record RecordingStory(IReadOnlyList<RecordedRun> Runs, int Moves)
{
    /// <summary>The kinds it does not need: nearly all the lines of a recording.</summary>
    public static readonly IReadOnlySet<string> NotNeeded = new HashSet<string>(StringComparer.Ordinal) { "rx", "s", "ack", "tag", "bad", "page", "f1", "f2", "f3" };

    internal const string ByItself = "no stop was sent: it ended by itself, or by its switch";

    private const string Tripped = "Stop and disarm: ";

    public string Line => Runs.Count switch
    {
        0 when Moves > 0 => string.Create(CultureInfo.CurrentCulture, $"Driven: {Moves} movement {(Moves == 1 ? "command" : "commands")} sent"),
        0 => "No run: only watched",
        1 => Runs[0].Text,
        <= 6 => string.Create(CultureInfo.CurrentCulture, $"{Runs.Count} runs: {string.Join(", ", Runs.Select(r => r.Seconds.ToString("0.0", CultureInfo.CurrentCulture)))} s · the last: {Runs[^1].Ended}"),
        _ => string.Create(CultureInfo.CurrentCulture, $"{Runs.Count} runs, the longest {Runs.Max(r => r.Seconds):0.0} s · the last: {Runs[^1].Ended}"),
    };

    public static RecordingStory From(IEnumerable<RecordedLine> lines)
    {
        var all = lines.Where(l => !NotNeeded.Contains(l.Kind)).ToList();
        var runs = new List<RecordedRun>();
        double? began = null;
        foreach (var line in all.Where(l => l.Kind is "state" or "end").Append(new RecordedLine("end", all.Count > 0 ? all[^1].T : 0, default)))
        {
            var running = line.Kind == "state" && line.Flag("running") == true;
            if (running && began is null)
            {
                // From the start frame, which went out just before.
                began = all.LastOrDefault(l => l.Kind == "tx" && l.Text("name") == "start" && l.T <= line.T + 0.1 && line.T - l.T < 1)?.T ?? line.T;
            }
            else if (!running && began is { } start)
            {
                runs.Add(new RecordedRun(runs.Count + 1, start, line.T, Ending(all, start, line.T)));
                began = null;
            }
        }

        return new RecordingStory(runs, all.Count(l => l.Kind == "tx" && IsMove(l.Text("name"))));
    }

    private static bool IsMove(string? name) =>
        name is not null && (name.StartsWith("forward", StringComparison.Ordinal) || name.StartsWith("back", StringComparison.Ordinal)
            || name.StartsWith("steer", StringComparison.Ordinal) || name.StartsWith("spin", StringComparison.Ordinal));

    private static string Ending(List<RecordedLine> all, double start, double end)
    {
        // A rule of the app that tripped says more than its stop frame, whose reason is only "safety".
        var rule = all.FirstOrDefault(l => l.Kind == "event" && l.Text("cat") == "safety" && l.Text("sev") == "error" && Math.Abs(l.T - end) < 0.1)?.Text("msg");
        var stop = all.FirstOrDefault(l => l.Kind == "tx" && l.Text("name") == "stop" && l.T >= start && l.T <= end + 1.5)?.Text("why");
        var words = rule is null ? stop ?? ByItself
            : rule.StartsWith(Tripped, StringComparison.Ordinal) ? rule[Tripped.Length..] : rule;

        // The firmware's own reason, when it has a new one after this run. It keeps an old one through later runs.
        // Only what it reported: whether that came before or after the app's stop, a recording does not hold.
        var before = all.LastOrDefault(l => l.Kind == "fw" && l.T <= start)?.Number("reason");
        var after = all.FirstOrDefault(l => l.Kind == "fw" && l.T > end);
        return after?.Number("reason") is { } reason and > 0 && reason != before
            ? $"{words}; its firmware reported: {UnicycleFirmware.DescribeReason((int)reason, after.Number("version") is >= 200 and < 300, (int)(after.Number("version") ?? 0))}"
            : words;
    }
}

/// <summary>What a mark on the time line stands for.</summary>
public enum TimelineMarkKind
{
    Armed,
    Start,
    Stop,
    Warning,
}

public sealed record TimelineMark(double T, TimelineMarkKind Kind, string Text);

/// <summary>
/// A recording as it is drawn: the leans from the balance point, the reaction wheels against each other, and the moments
/// that matter. For a robot without two leans the second trace is empty.
/// </summary>
public sealed record RecordingTimeline(
    IReadOnlyList<double> T, IReadOnlyList<double> Sideways, IReadOnlyList<double> FrontToBack, IReadOnlyList<double> Wheels,
    IReadOnlyList<TimelineMark> Marks, RecordingStory Story, double Length)
{
    /// <summary>For a screen reader: what is on it, without the traces.</summary>
    public string Spoken => Marks.Count == 0
        ? string.Create(CultureInfo.CurrentCulture, $"{Length:0} seconds, nothing marked.")
        : string.Create(CultureInfo.CurrentCulture, $"{Length:0} seconds. {string.Join(" ", Marks.Take(12).Select(m => string.Create(CultureInfo.CurrentCulture, $"{m.T:0.0}: {m.Text}.")))}");

    public static RecordingTimeline From(IEnumerable<RecordedLine> lines, IDeviceProfile? profile)
    {
        var t = new List<double>();
        var (side, front, wheels) = (new List<double>(), new List<double>(), new List<double>());
        var marks = new List<TimelineMark>();
        var rest = new List<RecordedLine>();
        var (zeroRoll, zeroPitch) = (profile?.Balance?.ZeroRoll ?? 0, profile?.Balance?.ZeroPitch ?? 0);
        double length = 0;
        var armed = false;
        foreach (var line in lines)
        {
            length = Math.Max(length, line.T);
            switch (line.Kind)
            {
                case "s" when line.Number("roll") is { } roll:
                    t.Add(line.T);
                    side.Add(BalanceRules.AngleChange(roll, zeroRoll));
                    if (line.Number("pitch") is { } pitch)
                    {
                        front.Add(BalanceRules.AngleChange(pitch, zeroPitch));
                    }

                    wheels.Add(line.Number("fly_a") is { } a && line.Number("fly_b") is { } b ? a - b : line.Number("wheel") ?? 0);
                    continue;
                case "fw":
                    zeroRoll = line.Number("zero_roll") ?? zeroRoll;
                    zeroPitch = line.Number("zero_pitch") ?? zeroPitch;
                    break;
                case "state":
                    if (line.Flag("armed") is { } now && now != armed)
                    {
                        armed = now;
                        if (now)
                        {
                            marks.Add(new(line.T, TimelineMarkKind.Armed, "Armed"));
                        }
                    }

                    break;
                case "event" when line.Text("sev") == "error" && line.Text("msg") is { } message:
                    marks.Add(new(line.T, TimelineMarkKind.Warning, message));
                    break;
            }

            if (!RecordingStory.NotNeeded.Contains(line.Kind))
            {
                rest.Add(line);
            }
        }

        var story = RecordingStory.From(rest);
        foreach (var run in story.Runs)
        {
            marks.Add(new(run.Start, TimelineMarkKind.Start, "Start"));
            marks.Add(new(run.End, TimelineMarkKind.Stop, $"Stop, {run.Ended}"));
        }

        marks.Sort((x, y) => x.T.CompareTo(y.T));
        return new RecordingTimeline(t, side, front.Count == t.Count ? front : [], wheels, marks, story, length);
    }
}
