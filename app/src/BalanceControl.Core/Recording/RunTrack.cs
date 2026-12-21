using System.Globalization;
using System.IO.Compression;
using System.Text;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Recording;

/// <summary>A stretch of a track with the motors on.</summary>
public sealed record TrackRun(double Start, double End, string Text)
{
    public double Seconds => End - Start;
}

/// <summary>
/// One moment of a recorded run. The leans are from the balance point, in degrees; the wheels' readings are in the robot's own units;
/// <see cref="Turns"/> is how far each wheel has turned since the track began, in whole turns, and <see cref="Rates"/> how fast, in turns a second:
/// reaction wheel A, reaction wheel B, the drive wheel.
/// </summary>
public sealed record TrackMoment(double T, AxesFrame Axes, double? Heading, double WheelA, double WheelB, double Drive, WheelTurns Turns, WheelTurns Rates);

/// <summary>The three wheels, in turns or in turns a second.</summary>
public readonly record struct WheelTurns(double A, double B, double Drive);

/// <summary>
/// A recording as numbers over time, for drawing it: read once from the app's or the toolkit's recording or from an exported run, then asked for
/// any moment. It has no link, no robot and no way to send: it is a picture of what is over.
/// </summary>
public sealed class RunTrack
{
    /// <summary>
    /// How many turns a second a reaction wheel makes for a reading of 1: the reading is the counts of 5 ms divided by 20, and its magnetic sensor
    /// has 1024 lines, so 4096 counts a turn (docs/devices/unicycle/hardware.md, from the robot's documents; "about 1 turn a second for each unit" in the data pack).
    /// </summary>
    public const double ReactionTurnsPerUnit = 20 * 200 / 4096.0;

    /// <summary>The drive wheel's reading is its counts in 5 ms; five turns by hand gave 3117 a turn (bench day 2).</summary>
    public const double DriveTurnsPerUnit = 200 / 3117.0;

    /// <summary>The change of the wheels is taken over this long: the push that an arrow shows.</summary>
    private const double PushOver = 0.4;

    private const double Step = 0.005;
    private const double Gap = 0.1;
    private const double RunGap = 0.5;

    private readonly double[] _t;
    private readonly double[] _side;
    private readonly double[] _front;
    private readonly double[]? _heading;
    private readonly double[] _a;
    private readonly double[] _b;
    private readonly double[] _drive;
    private readonly WheelTurns[] _turns;

    private RunTrack(Rows rows, IReadOnlyList<TrackRun> runs)
    {
        (_t, _side, _front, _a, _b, _drive) = ([.. rows.T], [.. rows.Side], [.. rows.Front], [.. rows.A], [.. rows.B], [.. rows.Drive]);
        _heading = rows.Heading.Count == _t.Length ? Unwrapped(rows.Heading) : null;
        _turns = new WheelTurns[_t.Length];
        for (var i = 1; i < _t.Length; i++)
        {
            // Between two readings the speed goes straight from one to the other. A gap counts as nothing: nobody knows what it did there.
            var half = _t[i] - _t[i - 1] is var step && step <= 1 ? step / 2 : 0;
            _turns[i] = new WheelTurns(
                _turns[i - 1].A + ((_a[i] + _a[i - 1]) * half * ReactionTurnsPerUnit),
                _turns[i - 1].B + ((_b[i] + _b[i - 1]) * half * ReactionTurnsPerUnit),
                _turns[i - 1].Drive + ((_drive[i] + _drive[i - 1]) * half * DriveTurnsPerUnit));
        }

        Runs = runs;
        RowsPerSecond = (_t.Length - 1) / Math.Max(Step, _t[^1] - _t[0]);
    }

    public IReadOnlyList<double> T => _t;

    public IReadOnlyList<double> Sideways => _side;

    public IReadOnlyList<double> FrontToBack => _front;

    /// <summary>The heading from where the track began, in degrees, plus to the left; null when the recording has none (Bluetooth does not carry it).</summary>
    public IReadOnlyList<double>? Heading => _heading;

    public IReadOnlyList<double> WheelA => _a;

    public IReadOnlyList<double> WheelB => _b;

    public IReadOnlyList<double> Drive => _drive;

    public IReadOnlyList<TrackRun> Runs { get; }

    public double Start => _t[0];

    public double End => _t[^1];

    /// <summary>About 200 over USB, about 5 over Bluetooth.</summary>
    public double RowsPerSecond { get; }

    /// <summary>Reads any recording of a robot with two reaction wheels, packed or not: a session of the app or the toolkit, or one exported run (CSV).</summary>
    public static RunTrack Read(string path)
    {
        using var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        return Read(stream);
    }

    public static RunTrack Read(Stream stream)
    {
        using var buffer = new MemoryStream();
        stream.CopyTo(buffer);
        buffer.Position = 0;
        var packed = buffer.Length > 2 && buffer.ReadByte() == 0x1F && buffer.ReadByte() == 0x8B;
        buffer.Position = 0;
        try
        {
            using var plain = packed ? new GZipStream(buffer, CompressionMode.Decompress, leaveOpen: true) : (Stream)buffer;
            var first = plain.ReadByte();
            buffer.Position = 0;
            return first == '{' ? FromSession(buffer) : FromCsv(packed ? new GZipStream(buffer, CompressionMode.Decompress) : buffer);
        }
        catch (InvalidDataException)
        {
            throw new RecordingException("This file is damaged.");
        }
    }

    /// <summary>The moment at this second, between two readings in proportion; before the first and after the last, those.</summary>
    public TrackMoment At(double second)
    {
        var (i, share) = Find(second);
        double Of(double[] v) => share == 0 ? v[i] : v[i] + ((v[i + 1] - v[i]) * share);
        var (before, beforeShare) = Find(second - PushOver);
        double Was(double[] v) => beforeShare == 0 ? v[before] : v[before] + ((v[before + 1] - v[before]) * beforeShare);
        var over = Math.Max(Step, Math.Clamp(second, Start, End) - Math.Clamp(second - PushOver, Start, End));

        var (a, b, drive) = (Of(_a), Of(_b), Of(_drive));
        var (wasA, wasB, wasDrive) = (Was(_a), Was(_b), Was(_drive));
        var axes = new AxesFrame(
            new(Axis.Roll, Of(_side), a - b, (a - b - (wasA - wasB)) / over),
            new(Axis.Pitch, Of(_front), drive, (drive - wasDrive) / over),
            new(Axis.Yaw, null, a + b, (a + b - (wasA + wasB)) / over),
            Live: true);
        var (from, to) = (_turns[i], _turns[Math.Min(i + 1, _turns.Length - 1)]);
        return new TrackMoment(
            Math.Clamp(second, Start, End), axes, _heading is null ? null : Of(_heading), a, b, drive,
            new WheelTurns(from.A + ((to.A - from.A) * share), from.B + ((to.B - from.B) * share), from.Drive + ((to.Drive - from.Drive) * share)),
            new WheelTurns(a * ReactionTurnsPerUnit, b * ReactionTurnsPerUnit, drive * DriveTurnsPerUnit));
    }

    /// <summary>The last reading at or before this second, and how far it is to the next.</summary>
    private (int Index, double Share) Find(double second)
    {
        if (second <= _t[0])
        {
            return (0, 0);
        }

        if (second >= _t[^1])
        {
            return (_t.Length - 1, 0);
        }

        var at = Array.BinarySearch(_t, second);
        var i = at >= 0 ? at : ~at - 1;
        return i >= _t.Length - 1 ? (_t.Length - 1, 0) : (i, (second - _t[i]) / Math.Max(1e-9, _t[i + 1] - _t[i]));
    }

    private static RunTrack FromSession(Stream stream)
    {
        var header = RecordingReader.Header(RecordingReader.FirstLine(new Kept(stream)));
        stream.Position = 0;
        var balance = DeviceProfiles.Find(header.ProfileId)?.Balance
            ?? throw new RecordingException("The Robot page draws a robot with two reaction wheels. This recording is of another one.");
        var (zeroRoll, zeroPitch) = (balance.ZeroRoll, balance.ZeroPitch);
        var (slow, fast) = (new Rows(), new Rows());
        var on = new List<double>(); // when a motor had a command
        var rest = new List<RecordedLine>();
        double tick = double.NaN;
        foreach (var line in RecordingReader.Read(new Kept(stream), Unused))
        {
            switch (line.Kind)
            {
                case "f1" when line.Numbers("v") is { Length: 12 } v:
                    // A step is 5 ms; the time in the file is when the PC read a block of them. Count, follow the PC's clock slowly, start again after a gap.
                    tick = double.IsNaN(tick) || Math.Abs(line.T - tick - Step) > Gap ? line.T : tick + Step + ((line.T - tick - Step) * 0.002);
                    if (fast.T.Count > 0 && tick <= fast.T[^1])
                    {
                        tick = fast.T[^1] + (Step / 10);
                    }

                    fast.Add(tick, BalanceRules.AngleChange(v[0], zeroRoll), BalanceRules.AngleChange(v[1], zeroPitch), v[2], v[6], v[7], v[8]);
                    if (v[9] != 0 || v[10] != 0 || v[11] != 0)
                    {
                        on.Add(tick);
                    }

                    break;
                case "s" when line.Number("roll") is { } roll && line.Number("pitch") is { } pitch && line.Number("fly_a") is { } a && line.Number("fly_b") is { } b:
                    if (slow.T.Count == 0 || line.T > slow.T[^1])
                    {
                        slow.Add(line.T, BalanceRules.AngleChange(roll, zeroRoll), BalanceRules.AngleChange(pitch, zeroPitch), null, a, b, line.Number("drive") ?? 0);
                    }

                    break;
                case "fw" or "f2":
                    zeroRoll = line.Number("zero_roll") ?? zeroRoll;
                    zeroPitch = line.Number("zero_pitch") ?? zeroPitch;
                    break;
            }

            if (!RecordingStory.NotNeeded.Contains(line.Kind))
            {
                rest.Add(line);
            }
        }

        var rows = fast.T.Count > 1 ? fast : slow;
        if (rows.T.Count < 2)
        {
            throw new RecordingException("This recording holds no readings that can be drawn.");
        }

        var runs = fast.T.Count > 1 ? RunsOf(on) : [.. RecordingStory.From(rest).Runs.Select(r => new TrackRun(r.Start, r.End, r.Text))];
        return new RunTrack(rows, runs);
    }

    private static readonly HashSet<string> Unused = new(StringComparer.Ordinal) { "rx", "ack", "tag", "bad", "page", "f3" };

    /// <summary>An exported run (docs/research/data-pack): seconds from its start; the columns that Bluetooth does not carry are empty.</summary>
    private static RunTrack FromCsv(Stream stream)
    {
        using var text = new StreamReader(stream, Encoding.UTF8);
        var names = (text.ReadLine() ?? string.Empty).Split(',');
        int Column(string name) => Array.IndexOf(names, name);
        var (t, roll, pitch, yaw, a, b, drive) = (Column("t"), Column("roll"), Column("pitch"), Column("yaw"), Column("fly_a"), Column("fly_b"), Column("drive"));
        int[] motors = [Column("pwm_a"), Column("pwm_b"), Column("pwm_c")];
        if (t < 0 || roll < 0 || pitch < 0 || a < 0 || b < 0 || drive < 0)
        {
            throw new RecordingException("This file is no recording.");
        }

        var balance = Devices.Unicycle.UnicycleProfile.Instance.Balance!;
        var rows = new Rows();
        var on = new List<double>();
        while (text.ReadLine() is { } line)
        {
            var cells = line.Split(',');
            double? Cell(int i) => i >= 0 && i < cells.Length && double.TryParse(cells[i], NumberStyles.Float, CultureInfo.InvariantCulture, out var v) && double.IsFinite(v) ? v : null;
            if (Cell(t) is not { } second || Cell(roll) is not { } r || Cell(pitch) is not { } p || (rows.T.Count > 0 && second <= rows.T[^1]))
            {
                continue;
            }

            rows.Add(second, BalanceRules.AngleChange(r, balance.ZeroRoll), BalanceRules.AngleChange(p, balance.ZeroPitch), Cell(yaw), Cell(a) ?? 0, Cell(b) ?? 0, Cell(drive) ?? 0);
            if (Array.Exists(motors, m => Cell(m) is { } command && command != 0))
            {
                on.Add(second);
            }
        }

        if (rows.T.Count < 2)
        {
            throw new RecordingException("This recording holds no readings that can be drawn.");
        }

        return new RunTrack(rows, on.Count > 0 ? RunsOf(on) : [Whole(Math.Max(0, rows.T[0]), rows.T[^1])]);
    }

    /// <summary>Stretches with the motors on; less than half a second between two is one (protocol/recording-format.md, "Runs").</summary>
    private static List<TrackRun> RunsOf(List<double> on)
    {
        var runs = new List<TrackRun>();
        for (var i = 0; i < on.Count;)
        {
            var last = i;
            while (last + 1 < on.Count && on[last + 1] - on[last] < RunGap)
            {
                last++;
            }

            runs.Add(Whole(on[i], on[last]));
            i = last + 1;
        }

        return runs;
    }

    private static TrackRun Whole(double start, double end) => new(start, end, string.Create(CultureInfo.CurrentCulture, $"Ran {end - start:0.0} s"));

    /// <summary>A heading that passes 180° goes on, and it counts from where the track began.</summary>
    private static double[] Unwrapped(List<double> heading)
    {
        var whole = new double[heading.Count];
        for (var i = 1; i < whole.Length; i++)
        {
            whole[i] = whole[i - 1] + BalanceRules.AngleChange(heading[i], heading[i - 1]);
        }

        return whole;
    }

    private sealed class Rows
    {
        public List<double> T { get; } = [];

        public List<double> Side { get; } = [];

        public List<double> Front { get; } = [];

        public List<double> Heading { get; } = [];

        public List<double> A { get; } = [];

        public List<double> B { get; } = [];

        public List<double> Drive { get; } = [];

        public void Add(double t, double side, double front, double? heading, double a, double b, double drive)
        {
            T.Add(t);
            Side.Add(side);
            Front.Add(front);
            if (heading is { } h)
            {
                Heading.Add(h);
            }

            A.Add(a);
            B.Add(b);
            Drive.Add(drive);
        }
    }

    /// <summary>The recording's reader closes what it reads from; this is read twice.</summary>
    private sealed class Kept(Stream inner) : Stream
    {
        public override bool CanRead => true;

        public override bool CanSeek => true;

        public override bool CanWrite => false;

        public override long Length => inner.Length;

        public override long Position { get => inner.Position; set => inner.Position = value; }

        public override int Read(byte[] buffer, int offset, int count) => inner.Read(buffer, offset, count);

        public override long Seek(long offset, SeekOrigin origin) => inner.Seek(offset, origin);

        public override void Flush()
        {
        }

        public override void SetLength(long value) => throw new NotSupportedException();

        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }
}

/// <summary>
/// Where a replay is: a second of its track that moves on with the clock, at a chosen pace, and stops at the end of the stretch that is shown.
/// </summary>
public sealed class TrackClock(TimeProvider time)
{
    private double _from;
    private long _since;

    /// <summary>The stretch that is played, in seconds of the track.</summary>
    public (double From, double To) Stretch { get; private set; } = (0, 1);

    /// <summary>1: as fast as it happened.</summary>
    public double Pace { get; private set; } = 1;

    public bool IsPlaying { get; private set; }

    public double Position => IsPlaying ? Math.Min(Stretch.To, _from + (time.GetElapsedTime(_since).TotalSeconds * Pace)) : _from;

    /// <summary>It played to its end.</summary>
    public bool IsOver => Position >= Stretch.To;

    public void Show(double from, double to)
    {
        Stretch = (from, Math.Max(from, to));
        IsPlaying = false;
        _from = from;
    }

    /// <summary>Goes on from where it is; from the beginning when it was over.</summary>
    public void Play()
    {
        _from = IsOver ? Stretch.From : Position;
        _since = time.GetTimestamp();
        IsPlaying = true;
    }

    public void Pause()
    {
        _from = Position;
        IsPlaying = false;
    }

    public void Seek(double second)
    {
        _from = Math.Clamp(second, Stretch.From, Stretch.To);
        _since = time.GetTimestamp();
    }

    public void SetPace(double pace)
    {
        _from = Position;
        _since = time.GetTimestamp();
        Pace = Math.Clamp(pace, 0.05, 4);
    }
}
