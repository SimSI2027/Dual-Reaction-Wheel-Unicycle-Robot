using System.Globalization;
using System.Text.Json.Nodes;
using BalanceControl.Core.Conductor;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Recording;

/// <summary>Where recordings go. Called from a background thread only.</summary>
public interface IRecordingStore
{
    /// <summary>A new file for a session that began then (local time). Throws an <see cref="IOException"/> when there is none.</summary>
    /// <param name="demo">The robot is simulated.</param>
    TextWriter Open(DateTimeOffset began, bool demo);

    /// <summary>The file is complete and closed.</summary>
    void Finished(DateTimeOffset began);
}

/// <summary>What the recorder asks the app.</summary>
public sealed record RecorderOptions
{
    public required string Program { get; init; }

    /// <summary>Asked at each connection: false records nothing.</summary>
    public required Func<bool> Enabled { get; init; }

    /// <summary>The robots are simulated.</summary>
    public required Func<bool> Demo { get; init; }

    /// <summary>The settings of the app that matter for driving.</summary>
    public required Func<IReadOnlyDictionary<string, object>> Settings { get; init; }

    /// <summary>The Windows user and the computer's name: never written.</summary>
    public IReadOnlyList<string> People { get; init; } = [];
}

/// <summary>
/// Records every connected session by itself: what was received, every frame, the safety events, the steps of a test and what was
/// said (protocol/recording-format.md). It only listens. Its listeners put a line into a queue and return; the disk is written by a
/// timer, so a slow or full disk never holds up the safety controller.
/// </summary>
public sealed class SessionRecorder : IDisposable
{
    /// <summary>Written and flushed this often: a crash costs less than a second.</summary>
    private static readonly TimeSpan FlushEvery = TimeSpan.FromMilliseconds(500);

    /// <summary>Many minutes of everything, if the disk hangs. Beyond it the recording ends.</summary>
    private const int QueueLimit = 100_000;

    private readonly object _gate = new();
    private readonly object _io = new();
    private readonly TelemetryMonitor _telemetry;
    private readonly ConnectionManager _connection;
    private readonly SafetyController _safety;
    private readonly EventJournal _journal;
    private readonly TimeProvider _time;
    private readonly IRecordingStore _store;
    private readonly RecorderOptions _options;
    private readonly ITimer _timer;
    private readonly List<Session> _open = [];
    private readonly HashSet<string> _devices = new(StringComparer.OrdinalIgnoreCase);
    private Sanitiser _clean;
    private Session? _current;
    private SoundCheckResult? _sound;
    private bool _disposed;

    private sealed class Session(long start, DateTimeOffset began, IDeviceProfile profile, bool demo)
    {
        public bool Demo { get; } = demo;

        public long Start { get; } = start;

        public DateTimeOffset Began { get; } = began;

        public IDeviceProfile Profile { get; } = profile;

        public Queue<string> Lines { get; } = new();

        public TextWriter? Writer { get; set; }

        public long Count { get; set; }

        public bool Ended { get; set; }

        public bool Failed { get; set; }

        /// <summary>The number the safety controller gave the first frame of this session: here it is 1.</summary>
        public long FirstFrame { get; set; } = -1;

        public object? State { get; set; }

        public (int Drive, int Turn) Input { get; set; }

        public (int Version, int Reason, int Flags, double Roll, double Pitch)? Firmware { get; set; }

        public Dictionary<int, string> Pages { get; } = [];

        public int LastPage { get; set; }

        public IReadOnlyDictionary<string, object> Settings { get; set; } = new Dictionary<string, object>();
    }

    /// <summary>Make it after the safety controller: what that writes when a link drops then belongs to the session.</summary>
    public SessionRecorder(
        TelemetryMonitor telemetry, ConnectionManager connection, SafetyController safety, EventJournal journal, TimeProvider time,
        IRecordingStore store, RecorderOptions options)
    {
        _telemetry = telemetry;
        _connection = connection;
        _safety = safety;
        _journal = journal;
        _time = time;
        _store = store;
        _options = options;
        _clean = new Sanitiser(_devices, options.People);
        telemetry.Cleared += OnNewConnection;
        telemetry.Received += OnReceived;
        connection.Changed += OnConnectionChanged;
        connection.LinkDown += OnLinkDown;
        safety.Changed += OnSafetyChanged;
        safety.FrameNoted += OnFrame;
        journal.EntryAdded += OnEntry;
        _timer = time.CreateTimer(_ => Drain(wait: false), null, FlushEvery, FlushEvery);
    }

    /// <summary>A session is being recorded now.</summary>
    public bool IsRecording
    {
        get
        {
            lock (_gate)
            {
                return _current is { Failed: false };
            }
        }
    }

    /// <summary>When the session being recorded began; its file is named after it. Null when nothing is recorded.</summary>
    public DateTimeOffset? Began
    {
        get
        {
            lock (_gate)
            {
                return _current is { Failed: false } session ? session.Began : null;
            }
        }
    }

    /// <summary>Why the last session is not, or not completely, recorded; null when all is well.</summary>
    public string? Problem { get; private set; }

    /// <summary>Recording began, ended or failed. From any thread.</summary>
    public event EventHandler? Changed;

    public void Mark(TestMark mark) => Write("mark", line => line
        .Add("script", mark.Script).Add("step", mark.Step.Length > 0 ? mark.Step : null).Add("what", mark.What).Add("text", _clean.Clean(mark.Text)));

    /// <summary>The sound check, also when it was done before this connection.</summary>
    public void Sound(SoundCheckResult result)
    {
        lock (_gate)
        {
            _sound = result;
            if (_current is { } session)
            {
                SoundLocked(session, result);
            }
        }
    }

    private void SoundLocked(Session session, SoundCheckResult result) => WriteLocked(session, "sound", line => line
        .Add("heard", result.Heard).Add("ms", result.Delay is { } delay ? Math.Round(delay.TotalMilliseconds) : null));

    public void Voice(VoiceEvent voice) => Write("voice", line =>
    {
        line.Add("dir", voice.Direction).Add("text", _clean.Clean(voice.Text));
        if (voice.Confidence is { } sure)
        {
            line.Add("conf", Math.Round(sure, 3)).Add("taken", voice.Taken);
        }
    });

    /// <summary>The app's settings may have changed: writes those that did.</summary>
    public void NoteSettings()
    {
        var now = _options.Settings();
        lock (_gate)
        {
            if (_current is not { } session)
            {
                return;
            }

            foreach (var (name, value) in now)
            {
                if (!session.Settings.TryGetValue(name, out var before) || !Equals(before, value))
                {
                    WriteLocked(session, "set", line => line.Add("name", name).Add("value", Node(value)));
                }
            }

            session.Settings = now;
        }
    }

    /// <summary>The app closes: everything is on the disk when this returns.</summary>
    public void Close()
    {
        End("closed");
        Drain(wait: true);
    }

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _telemetry.Cleared -= OnNewConnection;
        _telemetry.Received -= OnReceived;
        _connection.Changed -= OnConnectionChanged;
        _connection.LinkDown -= OnLinkDown;
        _safety.Changed -= OnSafetyChanged;
        _safety.FrameNoted -= OnFrame;
        _journal.EntryAdded -= OnEntry;
        _timer.Dispose();
        Close();
    }

    // ---- a session begins and ends ----------------------------------------------------------

    private void OnNewConnection(object? sender, EventArgs e)
    {
        End("lost"); // only if the link before it never said that it ended
        if (!_options.Enabled())
        {
            return;
        }

        var settings = _options.Settings();
        var demo = _options.Demo();
        var profile = _telemetry.Profile;
        lock (_gate)
        {
            var session = new Session(_time.GetTimestamp(), _time.GetLocalNow(), profile, demo) { Settings = settings };
            _current = session;
            _open.Add(session);
            Problem = null;
            WriteLocked(session, "recording", line => line
                .Add("format", RecordingLine.Format).Add("source", "app").Add("program", _options.Program)
                .Add("robot", RecordingLine.RobotId(profile.Id)).Add("demo", demo)
                .Add("start_utc", session.Began.UtcDateTime.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", CultureInfo.InvariantCulture))
                .Add("settings", new JsonObject(settings.Select(s => KeyValuePair.Create(s.Key, Node(s.Value))))));
            if (_sound is { } sound)
            {
                SoundLocked(session, sound);
            }
        }

        Changed?.Invoke(this, EventArgs.Empty);
    }

    private void OnLinkDown(object? sender, string reason) => End("lost");

    private void OnConnectionChanged(object? sender, EventArgs e)
    {
        if (_connection.Bike is { } bike)
        {
            lock (_gate)
            {
                if (_devices.Add(bike.Name))
                {
                    _clean = new Sanitiser(_devices, _options.People);
                }
            }
        }

        if (_connection is { Phase: ConnectionPhase.Idle, IsConnected: false })
        {
            End("disconnected");
        }
    }

    private void End(string why)
    {
        lock (_gate)
        {
            if (_current is not { } session)
            {
                return;
            }

            WriteLocked(session, "end", line => line.Add("why", why).Add("lines", session.Count + 1));
            session.Ended = true;
            _current = null;
        }

        Changed?.Invoke(this, EventArgs.Empty);
    }

    // ---- what happens in it -----------------------------------------------------------------

    private void OnReceived(object? sender, NotificationReceived e)
    {
        lock (_gate)
        {
            if (_current is not { } session)
            {
                return;
            }

            WriteLocked(session, "rx", line => line.Add("hex", e.Hex));

            // One notification can complete two status lines; each ends with its fast packet.
            var values = new Dictionary<string, SlowPacket>(StringComparer.Ordinal);
            foreach (var packet in e.Packets)
            {
                switch (packet)
                {
                    case MalformedPacket bad:
                        WriteLocked(session, "bad", line => line.Add("hex", bad.Hex));
                        break;
                    case SlowPacket slow when session.Profile.Balance is not null:
                        values[slow.Tag] = slow;
                        break;
                    case SlowPacket slow:
                        WriteLocked(session, "tag", line => line.Add("tag", slow.Tag).Add("raw", slow.Raw));
                        break;
                    case FastPacket fast when session.Profile.Balance is not null:
                        StatusLineLocked(session, fast, values);
                        break;
                    case FastPacket fast:
                        WriteLocked(session, "s", line => line.Add("roll", fast.Roll).Add("rate", fast.Gyro).Add("wheel", fast.Wheel));
                        break;
                    case FastDataFrame data:
                        WriteLocked(session, "fd", line => line
                            .Add("tick", data.Tick).Add("every", data.Every).Add("roll", data.Roll).Add("pitch", data.Pitch).Add("yaw", data.Heading)
                            .Add("fly_a", data.FlyA).Add("fly_b", data.FlyB).Add("drive", data.Drive).Add("pwm_a", data.PwmA).Add("pwm_b", data.PwmB)
                            .Add("pwm_c", data.PwmC).Add("lost", data.Lost == 0 ? null : (int?)data.Lost));
                        break;
                    case FastStateFrame state:
                        WriteLocked(session, "fs", line => line
                            .Add("tick", state.Tick).Add("mode", state.Mode).Add("reason", state.Reason).Add("battery_v", state.Battery).Add("yaw", state.Heading)
                            .Add("est_roll", state.BalanceRoll).Add("est_pitch", state.BalancePitch).Add("late", state.Late));
                        break;
                    case FastBoxFrame box:
                        WriteLocked(session, "bb", line => line.Add("hex", box.Hex)); // as it came: prep/fast_frames.py puts the slots together
                        break;
                    case FastNoteFrame note:
                        WriteLocked(session, "fn", line => line
                            .Add("tick", note.Tick).Add("what", note.What).Add("turn_law", note.TurnLaw).Add("drive_law", note.DriveLaw).Add("a", note.A).Add("b", note.B));
                        break;
                    case FastLawFrame law:
                        WriteLocked(session, "fl", line => line
                            .Add("tick", law.Tick).Add("phase", law.Phase).Add("asked", law.Asked).Add("phase_s", law.PhaseSeconds).Add("sweeps", law.Sweeps)
                            .Add("to_go", law.ToGo).Add("plan_common", law.PlanCommon).Add("plan_speed", law.PlanSpeed).Add("grip", law.Grip).Add("creep", law.Creep)
                            .Add("stop_cost", law.StopCost).Add("gentle", law.Gentle).Add("strength", law.Strength).Add("steering", law.Steering).Add("tyre", law.Tyre));
                        break;
                }
            }
        }
    }

    private void StatusLineLocked(Session session, FastPacket fast, Dictionary<string, SlowPacket> values)
    {
        var page = TuningSnapshot.From(session.Profile.TuningTags, values.ToDictionary(v => v.Key, v => v.Value.Raw));
        JsonArray? Numbers() => page is null ? null : new JsonArray([.. page.Items.Select(i => (JsonNode)int.Parse(i.Value, CultureInfo.InvariantCulture))]);
        WriteLocked(session, "s", line => line
            .Add("roll", fast.Roll).Add("pitch", fast.Pitch).Add("fly_a", fast.Wheel).Add("fly_b", fast.WheelB).Add("drive", fast.Gyro)
            .Add("battery", values.GetValueOrDefault(session.Profile.BatteryTag)?.Value).Add("page", Numbers()));
        if (page is null)
        {
            return;
        }

        // Values tuned by hand do not tell which page it is. Then it is the last one again, or the one after it.
        var text = page.ToString();
        var last = session.LastPage;
        var number = session.Profile.PageNumber(page)
            ?? (last > 0 && session.Pages.GetValueOrDefault(last) == text ? last : last is 1 or 2 ? last + 1 : 0);
        if (number == 0)
        {
            return;
        }

        session.LastPage = number;
        if (session.Pages.GetValueOrDefault(number) != text)
        {
            session.Pages[number] = text;
            WriteLocked(session, "page", line => line.Add("page", number).Add("values", Numbers()));
        }
    }

    private void OnFrame(object? sender, FrameNote e)
    {
        lock (_gate)
        {
            if (_current is not { } session)
            {
                return;
            }

            if (!e.Done)
            {
                if (session.FirstFrame < 0)
                {
                    session.FirstFrame = e.Number;
                }

                WriteLocked(session, "tx", line => line.Add("n", e.Number - session.FirstFrame + 1).Add("hex", e.Frame.Hex)
                    .Add("name", RecordingLine.FrameName(e.Frame.Command, session.Profile.Balance is not null)).Add("why", _clean.Clean(e.Reason)));
            }
            else if (session.FirstFrame >= 0 && e.Number >= session.FirstFrame)
            {
                WriteLocked(session, "ack", line => line.Add("n", e.Number - session.FirstFrame + 1).Add("ok", e.Error is null)
                    .Add("ms", Math.Round(e.Took.TotalMilliseconds)).Add("error", e.Error is null ? null : _clean.Clean(e.Error)));
            }
        }
    }

    private void OnSafetyChanged(object? sender, EventArgs e)
    {
        var s = _safety.Status; // before the own lock: the controller has one too
        lock (_gate)
        {
            if (_current is not { } session)
            {
                return;
            }

            var state = (s.IsArmed, s.IsRunning, s.SupervisedOn, s.Mode, s.StopConfirmed, s.RunLimit);
            if (!state.Equals(session.State))
            {
                session.State = state;
                WriteLocked(session, "state", line => line.Add("armed", s.IsArmed).Add("running", s.IsRunning).Add("supervised", s.SupervisedOn)
                    .Add("mode", s.IsArmed ? s.Mode?.ToString().ToLowerInvariant() : null).Add("stop_confirmed", s.StopConfirmed)
                    .Add("run_limit_s", session.Profile.Balance is null ? null : s.RunLimit.TotalSeconds));
            }

            var input = (s.Intent.Drive, s.Intent.Turn);
            if (input != session.Input)
            {
                session.Input = input;
                WriteLocked(session, "input", line => line.Add("drive", input.Drive).Add("turn", input.Turn));
            }

            if (s.Firmware is { } f)
            {
                var flags = f.AllFlags ?? f.Flags;
                var firmware = (f.Version, f.Reason, flags, f.ZeroRoll, f.ZeroPitch);
                if (session.Firmware != firmware)
                {
                    session.Firmware = firmware;
                    WriteLocked(session, "fw", line => line.Add("version", f.Version).Add("name", f.Name).Add("reason", f.Reason)
                        .Add("flags", flags).Add("zero_roll", f.ZeroRoll).Add("zero_pitch", f.ZeroPitch));
                }
            }
        }
    }

    /// <summary>Called inside the safety controller's lock: no question to anyone here, only a line into the queue.</summary>
    private void OnEntry(object? sender, JournalEntry e)
    {
        if (e.Category == EventCategory.Transmit)
        {
            return; // the frames have their own lines
        }

        // These name robots, also ones that were only seen in a scan: the first word is enough.
        var names = e.Category == EventCategory.Connection
            && (e.Message.StartsWith("Connect", StringComparison.Ordinal) || e.Message.StartsWith("Found", StringComparison.Ordinal))
            && e.Message != "Connection lost";
        Write("event", line => line.Add("cat", e.Category.ToString().ToLowerInvariant()).Add("sev", e.Severity.ToString().ToLowerInvariant())
            .Add("msg", names ? e.Message.Split(' ')[0] : _clean.Clean(e.Message))
            .Add("detail", names || string.IsNullOrEmpty(e.Detail) ? null : _clean.Clean(e.Detail)));
    }

    // ---- lines ------------------------------------------------------------------------------

    private void Write(string kind, Action<RecordingLine> fill)
    {
        lock (_gate)
        {
            if (_current is { } session)
            {
                WriteLocked(session, kind, fill);
            }
        }
    }

    private void WriteLocked(Session session, string kind, Action<RecordingLine> fill)
    {
        if (session.Failed)
        {
            return;
        }

        if (session.Lines.Count >= QueueLimit)
        {
            session.Failed = true;
            Problem = "The disk does not keep up: the rest of this session is not recorded.";
            return;
        }

        var line = new RecordingLine(kind, _time.GetElapsedTime(session.Start).TotalSeconds);
        fill(line);
        session.Lines.Enqueue(line.ToString());
        session.Count++;
    }

    private static JsonNode? Node(object value) => value switch
    {
        bool b => b,
        int i => i,
        double d => d,
        _ => value.ToString(),
    };

    // ---- the disk, away from everything else ------------------------------------------------

    private void Drain(bool wait)
    {
        if (wait)
        {
            Monitor.Enter(_io);
        }
        else if (!Monitor.TryEnter(_io))
        {
            return; // still busy with the last lot
        }

        try
        {
            Session[] sessions;
            lock (_gate)
            {
                sessions = [.. _open];
            }

            foreach (var session in sessions)
            {
                DrainOne(session);
            }
        }
        finally
        {
            Monitor.Exit(_io);
        }
    }

    private void DrainOne(Session session)
    {
        string[] lines;
        bool ended;
        lock (_gate)
        {
            lines = [.. session.Lines];
            session.Lines.Clear();
            ended = session.Ended;
        }

        try
        {
            if (lines.Length > 0)
            {
                session.Writer ??= _store.Open(session.Began, session.Demo);
                foreach (var line in lines)
                {
                    session.Writer.Write(line);
                    session.Writer.Write('\n');
                }

                session.Writer.Flush();
            }

            if (ended && session.Writer is { } writer)
            {
                session.Writer = null;
                writer.Dispose();
                _store.Finished(session.Began);
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ObjectDisposedException)
        {
            Fail(session, ex);
        }

        if (ended)
        {
            lock (_gate)
            {
                _open.Remove(session);
            }

            Changed?.Invoke(this, EventArgs.Empty);
        }
    }

    private void Fail(Session session, Exception error)
    {
        lock (_gate)
        {
            session.Failed = true;
            session.Lines.Clear();
            Problem = "The last session is not completely recorded: its file could not be written.";
        }

        try
        {
            session.Writer?.Dispose();
        }
        catch (Exception ex) when (ex is IOException or ObjectDisposedException)
        {
            // The disk is gone; nothing more to save.
        }

        session.Writer = null;
        _journal.Add(EventCategory.App, EventSeverity.Warning, "Recording failed", error.GetType().Name);
        Changed?.Invoke(this, EventArgs.Empty);
    }
}
