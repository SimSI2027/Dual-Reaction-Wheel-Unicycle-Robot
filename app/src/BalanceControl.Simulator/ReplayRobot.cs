using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Simulator;

/// <summary>
/// Plays a recording: sends the bytes the robot sent, at the pace it sent them, so every page shows the session again. It takes no
/// commands: what happened is over.
/// </summary>
public sealed class ReplayRobot : ISimulatedDevice
{
    public const string DeviceName = "REPLAY";

    private readonly object _gate = new();
    private readonly TimeProvider _time;
    private readonly List<(double T, byte[] Data)> _packets;
    private readonly ITimer _timer;
    private int _next;
    private double _from;
    private long _since;
    private bool _playing;
    private bool _disposed;

    /// <param name="lines">The recording, without its first line.</param>
    public ReplayRobot(TimeProvider time, RecordingHeader header, IEnumerable<RecordedLine> lines)
    {
        _time = time;
        var profile = DeviceProfiles.Find(header.ProfileId) ?? throw new RecordingException("This app does not know the robot of this recording.");
        Profile = new ReplayProfile(profile);
        _packets = [];
        var story = new List<RecordedLine>();
        foreach (var line in lines)
        {
            if (line.Kind == "rx" && line.Bytes("hex") is { } data)
            {
                _packets.Add((line.T, data));
            }
            else if (line.Kind is "tx" or "event" or "mark" or "voice" or "state")
            {
                story.Add(line);
            }

            Length = Math.Max(Length, line.T);
        }

        if (_packets.Count == 0)
        {
            throw new RecordingException("This recording holds nothing that can be played: a recording over USB has no Bluetooth data.");
        }

        Story = story;
        _timer = time.CreateTimer(_ => Play(), null, TimeSpan.FromMilliseconds(20), TimeSpan.FromMilliseconds(20));
    }

    public string Name => DeviceName;

    public ulong Address => 0x0A5E00000BEE;

    public bool InRange => !_disposed;

    public IDeviceProfile Profile { get; }

    /// <summary>Seconds from the first line to the last.</summary>
    public double Length { get; }

    /// <summary>What was sent, said and done, for the page to show beside the telemetry.</summary>
    public IReadOnlyList<RecordedLine> Story { get; }

    /// <summary>Where it is now, in seconds since the recording began.</summary>
    public double Position
    {
        get
        {
            lock (_gate)
            {
                return PositionLocked();
            }
        }
    }

    public bool IsPlaying
    {
        get
        {
            lock (_gate)
            {
                return _playing;
            }
        }
    }

    public event Action<byte[]>? PacketProduced;

    public event Action? LinkDropped
    {
        add { } // a replay never loses its link: it ends
        remove { }
    }

    /// <summary>The last packet was played. From the timer's thread.</summary>
    public event Action? Ended;

    /// <summary>Plays from this second on.</summary>
    public void PlayFrom(double seconds)
    {
        lock (_gate)
        {
            _from = Math.Clamp(seconds, 0, Length);
            _next = _packets.FindIndex(p => p.T >= _from);
            _next = _next < 0 ? _packets.Count : _next;
            _since = _time.GetTimestamp();
            _playing = true;
        }
    }

    public void Pause()
    {
        lock (_gate)
        {
            _from = PositionLocked();
            _playing = false;
        }
    }

    /// <summary>Nothing reaches a recording. The profile is monitor only, so nothing is sent either.</summary>
    public void Receive(ReadOnlySpan<byte> data)
    {
    }

    public void Dispose()
    {
        _disposed = true;
        _timer.Dispose();
    }

    private double PositionLocked() => _playing ? Math.Min(Length, _from + _time.GetElapsedTime(_since).TotalSeconds) : _from;

    private void Play()
    {
        while (true)
        {
            byte[] data;
            lock (_gate)
            {
                if (!_playing)
                {
                    return;
                }

                var now = PositionLocked();
                if (_next >= _packets.Count)
                {
                    if (now < Length)
                    {
                        return;
                    }

                    _from = Length;
                    _playing = false;
                    break;
                }

                if (_packets[_next].T > now)
                {
                    return;
                }

                data = _packets[_next++].Data;
            }

            PacketProduced?.Invoke(data);
        }

        Ended?.Invoke();
    }
}

/// <summary>The robot's own profile, but monitor only: there is no transmit path to a recording.</summary>
internal sealed class ReplayProfile(IDeviceProfile robot) : IDeviceProfile
{
    public string Id => robot.Id;

    public string DisplayName => robot.DisplayName + " (recording)";

    public string ShortName => robot.ShortName;

    public string Summary => "A recorded session, played again.";

    public CommandSupport Commands => CommandSupport.MonitorOnly;

    public string? CommandNote => "A recording: nothing can be sent.";

    public BalanceHealthOptions? Health => robot.Health;

    public StartupRules? Startup => null;

    public TransportKind Transport => robot.Transport;

    public BleLayout? Ble => null;

    public DeviceCaps Caps { get; } = new(MaxSpeed: 0, MaxSteering: 0, VerifiedSpeed: 0, MinSelectableSpeed: 0, SpeedStep: 25, SteeringAmount: 0);

    public DeviceSafetyRules Rules => robot.Rules;

    public TelemetryLabels Labels => robot.Labels;

    public IReadOnlyList<ModeInfo> Modes => [];

    public IReadOnlyList<string> TuningTags => robot.TuningTags;

    public TuningSnapshot? RecordedTuning => robot.RecordedTuning;

    public string BatteryTag => robot.BatteryTag;

    public BalanceRules? Balance => robot.Balance;

    public bool HasStartGuide => false;

    public string TurnVerb => robot.TurnVerb;

    public bool MonitorsHealth => robot.MonitorsHealth;

    public bool Matches(DeviceAdvertisement advertisement) => false;

    public TelemetryPacket ParseTelemetry(ReadOnlySpan<byte> packet) => robot.ParseTelemetry(packet);

    public ITelemetryDecoder CreateDecoder() => robot.CreateDecoder();

    public Posture Classify(double? attitude, double? second, BalanceZeros? zeros = null) => robot.Classify(attitude, second, zeros);

    public FirmwareInfo? ReadFirmware(TuningSnapshot page) => robot.ReadFirmware(page);

    public int? ReadAllFlags(TuningSnapshot page) => robot.ReadAllFlags(page);

    public IReadOnlyList<string> DescribeFlags(int flags) => robot.DescribeFlags(flags);

    public BeltSettings? ReadBelt(TuningSnapshot page) => robot.ReadBelt(page);

    public int? PageNumber(TuningSnapshot page) => robot.PageNumber(page);

    public bool SameTuning(TuningSnapshot before, TuningSnapshot now) => true; // the recording is what it is: no lockout

    public bool IsRecordedTuning(TuningSnapshot tuning) => robot.IsRecordedTuning(tuning);

    public IHealthRules? CreateHealthRules(TimeProvider time) => robot.CreateHealthRules(time);

    public string FormatFrame(DriveCommand command) => "(recording)";

    public byte[] BuildFrame(DriveCommand command) => throw new InvalidOperationException("A recording takes no commands.");

    public string? ForbiddenReason(ReadOnlySpan<byte> frame) => "a recording: nothing may be sent";

    public string DescribeTag(string tag) => robot.DescribeTag(tag);

    public int BatteryPercent(double reading) => robot.BatteryPercent(reading);
}
