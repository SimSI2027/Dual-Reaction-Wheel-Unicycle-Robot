using System.Globalization;
using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Telemetry;

/// <summary>One fast sample with the time it arrived, in seconds since the monitor was reset.</summary>
public readonly record struct TelemetrySample(double Time, double Roll, int Gyro, int Wheel, double? Pitch = null, int? WheelB = null);

/// <summary>
/// The open firmware's fast data as it arrives (firmware 2.0.4 on, asked for by the app): frames a second the robot sends now (0: none,
/// 25 or 50), how many arrive, and how many went missing or arrived damaged since the connection began.
/// </summary>
public sealed record FastDataStatus(int PerSecond, double RateHz, long Frames, long Lost, long Damaged, FastStateFrame? State);

/// <summary>
/// The black box of an open firmware 2.3.0 as it arrives after a run: frames of it since the connection began, how many fetches came to
/// their end, and how many records the slots of the fetch under way said they hold.
/// </summary>
public sealed record BlackBoxStatus(long Frames, long Fetches, int Records)
{
    /// <summary>One bit per slot that arrived whole since <see cref="TelemetryMonitor.ForgetBox"/>: its head, every frame its head promised, its end.</summary>
    public int Whole { get; init; }

    /// <summary>How many slots have ended, whole or not.</summary>
    public long Ends { get; init; }
}

/// <summary>
/// What an open firmware 2.5.0 tells of its home in a run (firmware-spec PR-24): the place and the direction its hands let it go in, kept by
/// the robot itself. All of it is the robot's own count, from its wheel and its gyro: it cannot see the floor.
/// </summary>
/// <param name="Ahead">Metres it stands ahead of home, as home faces; null until told.</param>
/// <param name="Left">Metres to the left of home.</param>
/// <param name="Faces">Degrees it faces away from home's direction, positive = left; null until told.</param>
/// <param name="Course">Degrees its course is away from home's direction: where it means to face.</param>
/// <param name="Arrivals">How often it said "home" in this connection.</param>
/// <param name="ArrivedOff">Metres from home when it last said so.</param>
/// <param name="ArrivedFaces">Degrees off home's direction then.</param>
public sealed record HomeStatus(double? Ahead, double? Left, double? Faces, double? Course, long Arrivals, double ArrivedOff, double ArrivedFaces)
{
    /// <summary>Metres from home in a straight line; null until its place was told.</summary>
    public double? Away => Ahead is { } x && Left is { } y ? Math.Sqrt((x * x) + (y * y)) : null;
}

/// <summary>
/// What an open firmware from 2.7.0 on told by itself in this connection, beside its place: how often each, and the last of each.
/// </summary>
public sealed record RobotNotes(long Drives, FastNoteFrame? Drive, long Touches, FastNoteFrame? Touch, long Learnings, FastNoteFrame? Learnt)
{
    /// <summary>2.9.1: how often the link was lost and came back in a run, by the robot's own word, and the last of these words.</summary>
    public (long Count, FastNoteFrame? Last) LinkBack { get; init; }

    /// <summary>2.9.3: how often a run began with the gyro's scale told, and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Scale { get; init; }

    /// <summary>3.1.0: how often a set of the hold was chosen (3.1.1: or began in the lab), and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) LabSet { get; init; }

    /// <summary>3.1.0: how often the lab said which set of the hold it keeps, and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) LabBest { get; init; }

    /// <summary>3.1.0: how often the radius of the arcs to come was answered, and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Radius { get; init; }

    /// <summary>3.1.2: how often a drive's pull to one side was told, and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Pull { get; init; }

    /// <summary>3.2.0: how often one of the algorithm's numbers was changed, and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Tuned { get; init; }

    /// <summary>3.7.0: how often the robot said that it took a limit run's frame (command 69), and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Limit { get; init; }

    /// <summary>3.7.0: how often it said at which rate its drive is driven (command 6B), and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Pwm { get; init; }

    /// <summary>3.8.0: how often it said that it took a dial or a side of the landing (command 6C), and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Dial { get; init; }

    /// <summary>3.9.1: how often it said that it took a true place (command 6A), and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Truth { get; init; }

    /// <summary>3.9.1: how often it said that its gyro's zero is lost (a knock, a thermometer that does not move), and the last such word.</summary>
    public (long Count, FastNoteFrame? Last) Lost { get; init; }

    /// <summary>3.9.1: how often it said a round of the ring, and the last such word; and how round the rounds were.</summary>
    public (long Count, FastNoteFrame? Last) Ring { get; init; }

    /// <inheritdoc cref="Ring"/>
    public (long Count, FastNoteFrame? Last) RingRound { get; init; }

    /// <summary>3.8.0: how often its fence ended what was under way.</summary>
    public long Fences { get; init; }
}

/// <summary>One notification: its bytes as hex and the packets it completed.</summary>
public sealed record NotificationReceived(string Hex, IReadOnlyList<TelemetryPacket> Packets);

/// <summary>A consistent copy of the latest telemetry, safe to read from any thread.</summary>
public sealed record TelemetrySnapshot
{
    public double? Roll { get; init; }
    public int? Gyro { get; init; }
    public int? Wheel { get; init; }

    /// <summary>The second angle and the second reaction wheel, for devices that have them.</summary>
    public double? Pitch { get; init; }
    public int? WheelB { get; init; }

    /// <summary>
    /// Which way the robot points, in degrees since it was switched on, positive = turned left; null unless its fast data arrives
    /// (the status line does not carry it).
    /// </summary>
    public double? Heading { get; init; }

    /// <summary>The fast data of an open firmware; null until a frame of it arrived in this connection.</summary>
    public FastDataStatus? FastData { get; init; }

    /// <summary>The black box of an open firmware 2.3.0; null until a frame of it arrived in this connection.</summary>
    public BlackBoxStatus? Box { get; init; }

    /// <summary>The last thing the control law told by itself (open firmware 2.3.0), and how many it told in this connection.</summary>
    public FastNoteFrame? Note { get; init; }

    public long NoteCount { get; init; }

    /// <summary>Open firmware 2.5.0: where the robot says it is from home; null until it told. Its notes of that are not counted in <see cref="NoteCount"/>.</summary>
    public HomeStatus? Home { get; init; }

    /// <summary>Open firmware 2.7.0: drives by distance that ended, touches from the side, what its filter learnt. Not counted in <see cref="NoteCount"/>.</summary>
    public RobotNotes Told { get; init; } = TelemetryMonitor.NothingTold;

    /// <summary>
    /// Time since anything at all was read from the robot, a status line or a good frame of its fast data: how old the link's last sign of life is.
    /// <see cref="Age"/> is the status line's alone.
    /// </summary>
    public TimeSpan HeardAge { get; init; } = TimeSpan.MaxValue;

    /// <summary>The last data frame of the fast data while it arrives; null otherwise.</summary>
    public FastDataFrame? LastFrame { get; init; }

    /// <summary>The faster of the two balancing actuators, without sign.</summary>
    public int? WheelPeak => Wheel is { } a ? Math.Max(Math.Abs(a), Math.Abs(WheelB ?? 0)) : null;

    /// <summary>Degrees away from the balance zeros (the larger direction); null without <see cref="BalanceRules"/>.</summary>
    public double? Lean => Profile.Balance?.Lean(Roll, Pitch, Zeros);

    /// <summary>What the firmware reported about itself in this connection; null until it did.</summary>
    public FirmwareInfo? Firmware { get; init; }

    /// <summary>The zeros a reworked firmware reported; null: the profile's.</summary>
    public BalanceZeros? Zeros => Firmware is { IsReworked: true } f ? new BalanceZeros(f.ZeroRoll, f.ZeroPitch) : null;

    /// <summary>The balance zeros in use: the firmware's own when it reported them, else the profile's.</summary>
    public BalanceZeros? ZerosInUse => Zeros ?? (Profile.Balance is { } rules ? new BalanceZeros(rules.ZeroRoll, rules.ZeroPitch) : null);

    public double? Battery { get; init; }

    /// <summary>The battery by its calm voltage; null for a robot without <see cref="BalanceRules"/>. The checks before a start go by <see cref="Battery"/>.</summary>
    public BatteryState? BatteryState { get; init; }

    public string? BatteryRaw { get; init; }
    public TuningSnapshot? Tuning { get; init; }
    public IReadOnlyDictionary<string, string> Tags { get; init; } = new Dictionary<string, string>();

    /// <summary>Time since the last fast packet; <see cref="TimeSpan.MaxValue"/> before the first.</summary>
    public TimeSpan Age { get; init; } = TimeSpan.MaxValue;

    public double RateHz { get; init; }
    public long FastCount { get; init; }
    public long SlowCount { get; init; }
    public long MalformedCount { get; init; }
    public string? LastMalformedHex { get; init; }

    /// <summary>True while the last fast packet is younger than the profile's maximum age (300 ms).</summary>
    public bool IsLive { get; init; }

    public Posture Posture { get; init; }

    public IDeviceProfile Profile { get; init; } = DeviceProfiles.Default;

    public int? BatteryPercent => Battery is { } volts ? Profile.BatteryPercent(volts) : null;
}

/// <summary>
/// Latest telemetry plus a history for charts, fed one notification at a time from any thread.
/// Receive only: nothing here can transmit.
/// </summary>
public sealed class TelemetryMonitor
{
    private readonly object _gate = new();
    private readonly TimeProvider _time;
    private readonly TelemetrySample[] _history;
    private readonly Dictionary<string, string> _tags = new(StringComparer.Ordinal);
    private readonly Queue<long> _recentMalformed = new();
    private readonly Queue<(long At, int Lost, bool Damaged)> _recentFast = new();
    private long _start;
    private readonly object _decodeGate = new();
    private IDeviceProfile _profile = DeviceProfiles.Default;
    private ITelemetryDecoder _decoder = DeviceProfiles.Default.CreateDecoder();
    private long? _lastFast;
    private int _head;
    private int _count;
    private double? _roll;
    private int? _gyro;
    private int? _wheel;
    private double? _pitch;
    private int? _wheelB;
    private long _fastCount;
    private long _slowCount;
    private long _malformedCount;
    private string? _lastMalformed;
    private FirmwareInfo? _firmware;
    private double? _heading;
    private long? _lastFastData;
    private int _fastPerSecond;
    private long _fastFrames;
    private long _fastLost;
    private long _fastDamaged;
    private FastStateFrame? _fastState;
    private long _boxFrames;
    private long _boxFetches;
    private int _boxRecords;
    private int _boxWhole;
    private long _boxEnds;
    private (int Slot, int Records, int Got)? _boxSlot;
    private FastNoteFrame? _note;
    private long _noteCount;
    private HomeStatus? _home;
    private RobotNotes _told = NothingTold;
    private long? _lastHeard;
    private FastDataFrame? _lastFrame;
    private BatteryWatch? _battery;
    private double? _volts;

    internal static readonly RobotNotes NothingTold = new(0, null, 0, null, 0, null);

    /// <summary>A data frame older than this means the robot no longer sends them (at 25 a second they are 40 ms apart).</summary>
    public static readonly TimeSpan FastDataMaxAge = TimeSpan.FromMilliseconds(600);

    private static readonly TimeSpan FastDataWindow = TimeSpan.FromSeconds(10);

    public TelemetryMonitor(TimeProvider time, int historyCapacity = 25 * 60 * 10)
    {
        _time = time;
        _history = new TelemetrySample[historyCapacity];
        _start = time.GetTimestamp();
    }

    /// <summary>Raised after each packet is decoded (on the thread that fed it).</summary>
    public event EventHandler<TelemetryPacket>? PacketDecoded;

    /// <summary>
    /// Raised once for each notification, after <see cref="PacketDecoded"/>, with its bytes exactly as received and what they
    /// completed (often nothing: a text line spans several). For the recordings.
    /// </summary>
    public event EventHandler<NotificationReceived>? Received;

    /// <summary>Raised after <see cref="Reset"/>, e.g. for a new connection.</summary>
    public event EventHandler? Cleared;

    /// <summary>Seconds since the last reset, on the same clock as sample times.</summary>
    public double Now => _time.GetElapsedTime(Volatile.Read(ref _start)).TotalSeconds;

    public IDeviceProfile Profile
    {
        get
        {
            lock (_gate)
            {
                return _profile;
            }
        }
    }

    /// <summary>Clears everything for a new connection to a device of <paramref name="profile"/>.</summary>
    public void Reset(IDeviceProfile? profile = null)
    {
        lock (_gate)
        {
            var next = profile ?? _profile;
            if (_battery is null || !ReferenceEquals(next, _profile))
            {
                _battery = next.Balance is { } rules ? new BatteryWatch(rules, _time) : null;
            }

            _battery?.OnLinkReset();
            _volts = null;
            _profile = next;
            _decoder = _profile.CreateDecoder(); // half a line from the old link must not join the new one
            _start = _time.GetTimestamp();
            _lastFast = null;
            _head = 0;
            _count = 0;
            _roll = null;
            _gyro = null;
            _wheel = null;
            _pitch = null;
            _wheelB = null;
            _tags.Clear();
            _recentMalformed.Clear();
            _fastCount = _slowCount = _malformedCount = 0;
            _lastMalformed = null;
            _firmware = null;
            _recentFast.Clear();
            _heading = null;
            _lastFastData = null;
            _fastPerSecond = 0;
            _fastFrames = _fastLost = _fastDamaged = 0;
            _fastState = null;
            _boxFrames = _boxFetches = _noteCount = _boxEnds = 0;
            (_boxWhole, _boxSlot) = (0, null);
            _boxRecords = 0;
            _note = null;
            _home = null;
            (_told, _lastHeard, _lastFrame) = (NothingTold, null, null);
        }

        Cleared?.Invoke(this, EventArgs.Empty);
    }

    /// <summary>What the firmware reported about itself; forgotten with the connection.</summary>
    public FirmwareInfo? Firmware
    {
        get
        {
            lock (_gate)
            {
                return _firmware;
            }
        }

        set
        {
            lock (_gate)
            {
                _firmware = value;
                _decoder.Knows(value); // (a decoder made after a link gap has seen no version yet)
            }
        }
    }

    /// <summary>
    /// One notification. It may complete no packet (a text line that spans several notifications) or
    /// more than one. Returns the garbled one if there was any, else the last, else null.
    /// </summary>
    public TelemetryPacket? Feed(ReadOnlySpan<byte> data)
    {
        ITelemetryDecoder decoder;
        lock (_gate)
        {
            decoder = _decoder;
        }

        IReadOnlyList<TelemetryPacket> packets;
        lock (_decodeGate)
        {
            packets = decoder.Decode(data);
        }

        // One notification is recorded in one step: a reader never sees half a status line.
        var now = _time.GetTimestamp();
        lock (_gate)
        {
            foreach (var packet in packets)
            {
                RecordLocked(packet, now);
            }
        }

        foreach (var packet in packets)
        {
            PacketDecoded?.Invoke(this, packet);
        }

        Received?.Invoke(this, new NotificationReceived(Convert.ToHexString(data), packets));
        return packets.OfType<MalformedPacket>().FirstOrDefault() ?? packets.LastOrDefault();
    }

    private void RecordLocked(TelemetryPacket packet, long now)
    {
        if (packet is FastPacket or FastFramePacket)
        {
            _lastHeard = now;
        }

        switch (packet)
        {
            case FastPacket fast:
                _fastCount++;
                _lastFast = now;
                _roll = fast.Roll;
                _gyro = fast.Gyro;
                _wheel = fast.Wheel;
                _pitch = fast.Pitch;
                _wheelB = fast.WheelB;
                if (_volts is { } reading)
                {
                    _battery?.OnLine(now, reading, fast.Wheel, fast.WheelB ?? 0, fast.Gyro); // (this robot's third number is its drive wheel)
                }

                _history[_head] = new TelemetrySample(
                    _time.GetElapsedTime(_start, now).TotalSeconds, fast.Roll, fast.Gyro, fast.Wheel, fast.Pitch, fast.WheelB);
                _head = (_head + 1) % _history.Length;
                _count = Math.Min(_count + 1, _history.Length);
                break;
            case SlowPacket slow:
                _slowCount++;
                _tags[slow.Tag] = slow.Raw;
                _volts = slow.Tag == _profile.BatteryTag ? slow.Value : _volts; // a status line brings it before its wheels
                break;
            case MalformedPacket bad:
                _malformedCount++;
                _lastMalformed = bad.Hex;
                _recentMalformed.Enqueue(now);
                break;

            // The fast data never counts as a status line: what is live, and what the stop rules read, stays the line's.
            case FastDataFrame data:
                _fastFrames++;
                var lost = FastDataOnLocked(now) ? data.Lost : 0; // switched off and on again (between two runs): the pause lost nothing
                _fastLost += lost;
                _lastFastData = now;
                _fastPerSecond = data.PerSecond;
                _heading = data.Heading ?? _heading;
                _lastFrame = data;
                _recentFast.Enqueue((now, lost, false));
                break;
            case FastStateFrame state:
                _fastState = state;
                break;

            // The black box is read and stored only; no rule of the app acts on it.
            case FastBoxFrame box:
                _boxFrames++;
                _boxRecords = box.Part == 1 ? (box.Slot == 0 ? 0 : _boxRecords) + box.Records : _boxRecords;
                _boxFetches += box is { Part: 3, Last: true } ? 1 : 0;
                switch (box.Part)
                {
                    case 1:
                        _boxSlot = (box.Slot, box.Records, 0);
                        break;
                    case 2 when _boxSlot is { } filling:
                        _boxSlot = filling with { Got = filling.Got + 1 };
                        break;
                    case 3:
                        _boxWhole |= _boxSlot is { } ended && ended.Slot == box.Slot && (ended.Got == BoxFramesOf(ended.Records, 16) || ended.Got == BoxFramesOf(ended.Records, 24)) ? 1 << box.Slot : 0;
                        _boxEnds++;
                        _boxSlot = null;
                        break;
                }

                break;
            case FastNoteFrame { What: FastNoteFrame.Place } place:
                _home = (_home ?? NoHome) with { Ahead = place.A / 100.0, Left = place.B / 100.0 };
                break;
            case FastNoteFrame { What: FastNoteFrame.Faces } faces:
                _home = (_home ?? NoHome) with { Faces = faces.A / 10.0, Course = faces.B / 10.0 };
                break;
            case FastNoteFrame { What: FastNoteFrame.HomeReached } reached:
                _home = (_home ?? NoHome) with { Arrivals = (_home?.Arrivals ?? 0) + 1, ArrivedOff = reached.A / 1000.0, ArrivedFaces = reached.B / 10.0 };
                break;
            case FastNoteFrame { What: FastNoteFrame.Gone } gone:
                _told = _told with { Drives = _told.Drives + 1, Drive = gone };
                break;
            case FastNoteFrame { What: FastNoteFrame.Held } held:
                _told = _told with { Touches = _told.Touches + 1, Touch = held };
                break;
            case FastNoteFrame { What: FastNoteFrame.Learnt } learnt:
                _told = _told with { Learnings = _told.Learnings + 1, Learnt = learnt };
                break;
            case FastNoteFrame { What: FastNoteFrame.LinkBack } back:
                _told = _told with { LinkBack = (_told.LinkBack.Count + 1, back) };
                break;
            case FastNoteFrame { What: FastNoteFrame.Scale } scale:
                _told = _told with { Scale = (_told.Scale.Count + 1, scale) };
                break;
            case FastNoteFrame { What: FastNoteFrame.HoldSet } set:
                _told = _told with { LabSet = (_told.LabSet.Count + 1, set) };
                break;
            case FastNoteFrame { What: FastNoteFrame.LabBest } best:
                _told = _told with { LabBest = (_told.LabBest.Count + 1, best) };
                break;
            case FastNoteFrame { What: FastNoteFrame.ArcRadius } radius:
                _told = _told with { Radius = (_told.Radius.Count + 1, radius) };
                break;
            case FastNoteFrame { What: FastNoteFrame.Pull } pull:
                _told = _told with { Pull = (_told.Pull.Count + 1, pull) };
                break;
            case FastNoteFrame note:
                if (note.What == FastNoteFrame.Tuned)
                {
                    _told = _told with { Tuned = (_told.Tuned.Count + 1, note) }; // kept for the runs to come, and shown as every other word
                }
                else if (note.What == FastNoteFrame.LimitTold)
                {
                    _told = _told with { Limit = (_told.Limit.Count + 1, note) }; // the pattern waits for it, whatever is told after it
                }
                else if (note.What == FastNoteFrame.PwmChosen)
                {
                    _told = _told with { Pwm = (_told.Pwm.Count + 1, note) };
                }
                else if (note.What == FastNoteFrame.DialSet)
                {
                    _told = _told with { Dial = (_told.Dial.Count + 1, note) };
                }
                else if (note.What == FastNoteFrame.TruthTaken)
                {
                    _told = _told with { Truth = (_told.Truth.Count + 1, note) };
                }
                else if (note.What == FastNoteFrame.ZeroLost)
                {
                    _told = _told with { Lost = (_told.Lost.Count + 1, note) };
                }
                else if (note.What == FastNoteFrame.Ring)
                {
                    _told = _told with { Ring = (_told.Ring.Count + 1, note) };
                }
                else if (note.What == FastNoteFrame.RingRound)
                {
                    _told = _told with { RingRound = (_told.RingRound.Count + 1, note) };
                }
                else if (note.What == FastNoteFrame.Fence)
                {
                    _told = _told with { Fences = _told.Fences + 1 };
                }

                _note = note;
                _noteCount++;
                break;
            case DamagedFramePacket:
                _fastDamaged++;
                _recentFast.Enqueue((now, 0, true));
                break;
        }
    }

    /// <summary>The frames of ten bytes that so many records take: 16 bytes each until 3.2.0, 24 from 3.3.0 on (the gyro's three rates, and what was asked of the wheels).</summary>
    private static int BoxFramesOf(int records, int bytes) => ((records * bytes) + 9) / 10;

    private static readonly HomeStatus NoHome = new(null, null, null, null, 0, 0, 0);

    /// <summary>A new run begins: its home is a new one. How often the robot said "home" is kept: it counts for the connection.</summary>
    public void ForgetHome()
    {
        lock (_gate)
        {
            _home = _home is { Arrivals: > 0 } had ? NoHome with { Arrivals = had.Arrivals } : null;
        }
    }

    /// <summary>A new run has ended: what is known of the black box's slots was the last run's.</summary>
    public void ForgetBox()
    {
        lock (_gate)
        {
            (_boxWhole, _boxSlot) = (0, null);
        }
    }

    public TelemetrySnapshot Snapshot()
    {
        lock (_gate)
        {
            var now = _time.GetTimestamp();
            double? battery = null;
            if (_tags.TryGetValue(_profile.BatteryTag, out var raw)
                && double.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out var volts))
            {
                battery = volts;
            }

            var age = _lastFast is { } last ? _time.GetElapsedTime(last, now) : TimeSpan.MaxValue;

            return new TelemetrySnapshot
            {
                Roll = _roll,
                Gyro = _gyro,
                Wheel = _wheel,
                Pitch = _pitch,
                WheelB = _wheelB,
                Battery = battery,
                BatteryRaw = raw,
                BatteryState = _battery?.State,
                Tuning = TuningSnapshot.From(_profile.TuningTags, _tags),
                Tags = new Dictionary<string, string>(_tags, StringComparer.Ordinal),
                Age = age,
                IsLive = age < _profile.Rules.TelemetryMaxAge,
                Posture = _profile.Classify(_roll, _pitch, _firmware is { IsReworked: true } f ? new BalanceZeros(f.ZeroRoll, f.ZeroPitch) : null),
                Profile = _profile,
                Firmware = _firmware,
                RateHz = RateLocked(now),
                FastCount = _fastCount,
                SlowCount = _slowCount,
                MalformedCount = _malformedCount,
                LastMalformedHex = _lastMalformed,
                Heading = FastDataOnLocked(now) ? _heading : null,
                FastData = _fastFrames == 0 && _fastState is null ? null
                    : new FastDataStatus(FastDataOnLocked(now) ? _fastPerSecond : 0, FastRateLocked(now), _fastFrames, _fastLost, _fastDamaged, _fastState),
                Box = _boxFrames == 0 ? null : new BlackBoxStatus(_boxFrames, _boxFetches, _boxRecords) { Whole = _boxWhole, Ends = _boxEnds },
                Note = _note,
                NoteCount = _noteCount,
                Home = _home,
                Told = _told,
                HeardAge = _lastHeard is { } heard ? _time.GetElapsedTime(heard, now) : TimeSpan.MaxValue,
                LastFrame = FastDataOnLocked(now) ? _lastFrame : null,
            };
        }
    }

    /// <summary>Garbled packets received within the last <paramref name="window"/>.</summary>
    public int RecentMalformed(TimeSpan window)
    {
        lock (_gate)
        {
            var now = _time.GetTimestamp();
            while (_recentMalformed.Count > 0 && _time.GetElapsedTime(_recentMalformed.Peek(), now) > window)
            {
                _recentMalformed.Dequeue();
            }

            return _recentMalformed.Count;
        }
    }

    /// <summary>
    /// Of the fast data within the last <paramref name="window"/> (at most ten seconds): frames that arrived, frames that went missing
    /// between them, and frames whose checksum was wrong.
    /// </summary>
    public (int Arrived, int Lost, int Damaged) RecentFastData(TimeSpan window)
    {
        lock (_gate)
        {
            var now = _time.GetTimestamp();
            TrimFastLocked(now);
            var (arrived, lost, damaged) = (0, 0, 0);
            foreach (var (at, missing, bad) in _recentFast)
            {
                if (_time.GetElapsedTime(at, now) <= window)
                {
                    arrived += bad ? 0 : 1;
                    lost += missing;
                    damaged += bad ? 1 : 0;
                }
            }

            return (arrived, lost, damaged);
        }
    }

    private bool FastDataOnLocked(long now) => _lastFastData is { } last && _time.GetElapsedTime(last, now) < FastDataMaxAge;

    private void TrimFastLocked(long now)
    {
        while (_recentFast.Count > 0 && _time.GetElapsedTime(_recentFast.Peek().At, now) > FastDataWindow)
        {
            _recentFast.Dequeue();
        }
    }

    /// <summary>Frames a second that arrived over the last two seconds.</summary>
    private double FastRateLocked(long now)
    {
        TrimFastLocked(now);
        var n = 0;
        foreach (var (at, _, bad) in _recentFast)
        {
            n += !bad && _time.GetElapsedTime(at, now) <= TimeSpan.FromSeconds(2) ? 1 : 0;
        }

        return n / 2.0;
    }

    /// <summary>Samples newer than <paramref name="window"/>, oldest first.</summary>
    public IReadOnlyList<TelemetrySample> History(TimeSpan window)
    {
        lock (_gate)
        {
            var cutoff = _time.GetElapsedTime(_start).TotalSeconds - window.TotalSeconds;
            var result = new List<TelemetrySample>(Math.Min(_count, 4096));
            for (var i = 0; i < _count; i++)
            {
                var sample = _history[(_head - _count + i + _history.Length) % _history.Length];
                if (sample.Time >= cutoff)
                {
                    result.Add(sample);
                }
            }

            return result;
        }
    }

    private double RateLocked(long now)
    {
        const double window = 2.0;
        var cutoff = _time.GetElapsedTime(_start, now).TotalSeconds - window;
        var n = 0;
        for (var i = _count - 1; i >= 0; i--)
        {
            var sample = _history[(_head - _count + i + _history.Length) % _history.Length];
            if (sample.Time < cutoff)
            {
                break;
            }

            n++;
        }

        return n / window;
    }
}
