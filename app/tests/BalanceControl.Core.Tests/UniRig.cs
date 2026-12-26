using System.Globalization;
using System.Text;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The real controller against a scripted unicycle: the test sets the readings, a status line goes
/// out every 200 ms in pieces of 20 bytes, and every frame is checked as it arrives.
/// </summary>
internal sealed class UniRig : IDisposable
{
    public const string Stop = "stop";
    public const string Neutral = "neutral";
    public const string Start = "start";

    private readonly ITimer _timer;
    private FakeLink? _hooked;

    public UniRig(int devices = 1, bool real = false, IStopMarker? marker = null)
    {
        Time = new FakeTimeProvider(new DateTimeOffset(2026, 12, 13, 1, 0, 0, TimeSpan.Zero));
        Devices = [.. Enumerable.Range(0, devices).Select(i => new DiscoveredBike($"JDY-31-T{i}", 0x0B0000000000UL + (ulong)i, -60, !real, UnicycleProfile.Instance))];
        Transport = new FakeTransport(Devices);
        Telemetry = new TelemetryMonitor(Time);
        Journal = new EventJournal(Time);
        Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time);
        Point = new BalancePointCheck(Telemetry, Journal);
        Safety = new SafetyController(Connection, Telemetry, Journal, new RecordingKeepAwake(), Time, balancePoint: Point, marker: marker);
        Health = new BalanceHealthMonitor(Telemetry, Time, Journal);
        Coach = new StartupCoach(Telemetry, Connection, Time, Journal);
        Safety.RunStarted += (_, _) => Coach.NoteStarted();
        Safety.RunEnded += (_, e) => Coach.NoteStopped(e.Ran, e.Fault);
        _timer = Time.CreateTimer(_ => SendLine(), null, TimeSpan.FromMilliseconds(200), TimeSpan.FromMilliseconds(200));
        _fastTimer = Time.CreateTimer(_ => SendFastData(), null, TimeSpan.FromMilliseconds(20), TimeSpan.FromMilliseconds(20));
    }

    // ---- the fast data of an open firmware from 2.0.4 on (firmware-spec PR-19) ----

    private readonly ITimer _fastTimer;
    private DateTimeOffset? _flagsAsked;
    private DateTimeOffset _lastWrite;
    private int _tick;
    private int _fastMade;
    private bool _fastStateTold;

    /// <summary>The version it shows on page 4.</summary>
    public int Version { get; private set; }

    /// <summary>Frames of fast data a second it sends: 0, 25 or 50. Stepped by two commands 60 within a second, as the firmware does.</summary>
    public int FastRate { get; private set; }

    /// <summary>Every so-manyth data frame is lost on the way; 0: none.</summary>
    public int FastDropEvery { get; set; }

    /// <summary>The frames never arrive, whatever is asked.</summary>
    public bool FastUnheard { get; set; }

    /// <summary>Which way it points, in degrees.</summary>
    public double Heading { get; set; }

    private void StepFastData()
    {
        var now = Time.GetUtcNow();
        if (Version >= UnicycleFirmware.FirstWithFastData && Page == 4 && _flagsAsked is { } before && now - before < TimeSpan.FromSeconds(1))
        {
            FastRate = Version >= UnicycleFirmware.FirstWithShortDeadMan
                ? FastRate switch { 0 => 25, 25 => 50, _ => 0 } // 2.2.0: the rate that leaves half the link free comes first
                : FastRate switch { 0 => 50, 50 => 25, _ => 0 };
            _fastStateTold = false;
        }

        _flagsAsked = now;
    }

    // ---- open firmware 2.3.0: the black box, the choice of laws, a drive that ends by itself (firmware-spec PR-22, PR-23) ----

    private readonly Queue<byte[]> _box = new();
    private readonly Queue<byte[]> _notes = new();

    /// <summary>Records in the first slot of its black box; the second holds half as many, the other four none.</summary>
    public int BoxRecords { get; set; } = 60;

    /// <summary>It does not answer a fetch.</summary>
    public bool BoxUnheard { get; set; }

    /// <summary>The next fetch breaks off after this many frames; 0: none does.</summary>
    public int BoxBreaksAfter { get; set; }

    /// <summary>It refuses a choice of laws, as the firmware does during a move.</summary>
    public bool RefusesLaws { get; set; }

    /// <summary>The laws it uses: the turning law times 16 plus the driving law.</summary>
    public int Laws { get; private set; }

    /// <summary>Whether a black box is on its way.</summary>
    public bool BoxUnderWay => _box.Count > 0;

    /// <summary>What the law tells by itself, as the firmware does: in its fast data, so only while that is on.</summary>
    public void Tell(int what, int a = 0, int b = 0)
    {
        if (FastRate != 0)
        {
            _notes.Enqueue(UnicycleFastData.Note(_tick, what, Laws >> 4, Laws & 15, a, b));
        }
    }

    /// <summary>The app has said that it holds the black box (2.4.0, command 62 with 00 FD).</summary>
    public bool BoxHeld { get; private set; }

    /// <summary>The slots asked for one by one (2.4.0), in the order they were asked.</summary>
    public List<int> SlotsAsked { get; } = [];

    private void FillBox(int only = -1)
    {
        _box.Clear();
        var sent = 0;
        for (var slot = 0; slot < 6; slot++)
        {
            if (only >= 0 && slot != only)
            {
                continue;
            }

            var records = slot == 0 ? BoxRecords : slot == 1 ? BoxRecords / 2 : 0;
            var bytes = Enumerable.Range(0, records * 16).Select(i => (byte)((i * 7) + slot)).ToArray();
            var frames = new List<byte[]> { UnicycleFastData.BoxHead(slot, records == 0 ? 0 : slot + 1, 0, records, _tick, 0, 7, 1, Laws >> 4, Laws & 15) };
            frames.AddRange(bytes.Chunk(10).Select((ten, i) => UnicycleFastData.BoxBytes(i, ten)));
            frames.Add(UnicycleFastData.BoxTail(slot, slot == 5 || only >= 0, frames.Count - 1, UnicycleFastData.Crc16(bytes), bytes.Length));
            foreach (var frame in frames)
            {
                if (BoxBreaksAfter == 0 || sent++ < BoxBreaksAfter)
                {
                    _box.Enqueue(frame);
                }
            }
        }

        BoxBreaksAfter = 0;
    }

    private void SendFastData()
    {
        _tick += 4;
        if (Time.GetUtcNow() - _lastWrite >= TimeSpan.FromSeconds(3))
        {
            FastRate = 0; // nobody there
        }

        if (!Silent && Transport.Links.Count > 0)
        {
            // Two frames in 20 ms: a little faster than the real link, which carries 960 bytes a second.
            for (var i = 0; i < 2 && _box.Count > 0 && FastRate == 0; i++)
            {
                Link.Feed(_box.Dequeue());
            }

            while (_notes.Count > 0 && FastRate != 0 && !FastUnheard)
            {
                Link.Feed(_notes.Dequeue());
            }
        }

        if (FastRate == 0 || Silent || FastUnheard || Transport.Links.Count == 0)
        {
            return;
        }

        var law = Version >= UnicycleFirmware.FirstWithLawFrame && _tick % 400 == 200; // from 2.1.1 the slow frame of an odd second is the law's
        if (!_fastStateTold || (_tick % 200 == 0 && !law))
        {
            _fastStateTold = true;
            Link.Feed(UnicycleFastData.State(_tick, Safety.Status.IsRunning ? 2 : 0, 0, Volts, Heading, 3.0, 1.0, 0));
        }
        else if (law)
        {
            Link.Feed(UnicycleFastData.Law(new FastLawFrame(0, 0, 0.5, 0, 0, 0, 0, 1, 1, 1.29, 1, 1, 6, 1)));
        }

        var every = FastRate == 50 ? 4 : 8;
        if (_tick % every == 0 && (FastDropEvery == 0 || ++_fastMade % FastDropEvery != 0))
        {
            var on = Safety.Status.IsRunning;
            Link.Feed(UnicycleFastData.Data(every, _tick / every, Roll, Pitch, Heading, WheelA, WheelB, Drive, on ? 560 : 0, on ? -560 : 0, on ? 96 : 0));
        }
    }

    public FakeTimeProvider Time { get; }

    public DiscoveredBike[] Devices { get; }

    public FakeTransport Transport { get; }

    public TelemetryMonitor Telemetry { get; }

    public EventJournal Journal { get; }

    public ConnectionManager Connection { get; }

    public BalancePointCheck Point { get; }

    public SafetyController Safety { get; }

    public BalanceHealthMonitor Health { get; }

    public StartupCoach Coach { get; }

    // What the robot reports.
    public double Roll { get; set; } = 1.7;

    public double Pitch { get; set; } = -95.0;

    public double Volts { get; set; } = 24.9;

    public int WheelA { get; set; }

    public int WheelB { get; set; }

    public int Drive { get; set; }

    /// <summary>The page it shows.</summary>
    public int[] Gains
    {
        get => Page switch { 4 => [5, OpenFlags, 0, 0, 0], 5 => [Belt.Slack, Belt.Change, 0, 0, 6], _ => Pages[Page] };
        set => Pages[Page] = value;
    }

    public int[][] Pages { get; } = [[700, 3, 33, 5, 25], [40, 8, 3, 1550, 3], [50, 390, 100, 25, 30], [300, 100, 0, 0, 0]];

    /// <summary>A reworked firmware 1.0.0: its version on page 4 and the calm settings from the start.</summary>
    public void Reworked(int version = 100, int reason = 0, int flags = 0)
    {
        (Pages[0], Pages[1], Pages[2], Pages[3]) = ([700, 3, 33, 5, 13], [32, 9, 3, 1400, 3], [40, 390, 64, 25, 30], [300, 100, version, reason, flags]);
        IsReworked = true;
    }

    /// <summary>
    /// A reworked firmware that was already calibrated to the owner's measured balance point in this power cycle
    /// (3.50 and 1.00): the app then has no calibration of its own to do.
    /// </summary>
    public void ReworkedAtTarget()
    {
        Reworked(flags: 4);
        (Pages[3][0], Pages[3][1]) = (350, 100);
    }

    /// <summary>The open firmware 2.0.0: its own gains, and pages 5 and 6.</summary>
    public void Open(int version = 200, int flags = 2, bool support = true)
    {
        (Pages[0], Pages[1], Pages[2], Pages[3]) = ([400, 500, 350, 300, 30], [602, 910, 375, 1500, 560], [60, 20, 10, 45, 15], [300, 100, version, 0, flags & 31]);
        OpenFlags = flags;
        Version = version;
        IsReworked = IsOpen = true;
        Assert.True(Safety.SetOpenFirmware(support));
    }

    public bool IsOpen { get; private set; }

    /// <summary>What page 5 shows.</summary>
    public int OpenFlags { get; set; }

    /// <summary>What page 6 shows.</summary>
    public (int Slack, int Change) Belt { get; set; } = (85, 380);

    /// <summary>The frames only an open firmware understands, apart from <see cref="Frames"/>.</summary>
    public List<(DateTimeOffset Time, string Name)> OpenFrames { get; } = [];

    public bool IsReworked { get; private set; }

    /// <summary>A reworked firmware refuses the start: no wheel moves, and this is the reason it then reports.</summary>
    public int? RefuseStart { get; set; }

    /// <summary>The zeros a calibration ends with; null: not taken.</summary>
    public (int Roll, int Pitch)? CalibratesTo { get; set; }

    /// <summary>The calibrate frame never reaches the firmware: nothing changes, and nothing is refused.</summary>
    public bool CalibrationLost { get; set; }

    /// <summary>The frames only a reworked firmware understands, apart from <see cref="Frames"/>.</summary>
    public List<(DateTimeOffset Time, string Name)> Firmware { get; } = [];

    public int Page { get; set; }

    /// <summary>Settings frames and page keys arrive but change nothing.</summary>
    public bool Deaf { get; set; }

    /// <summary>The frames of the settings step, apart from <see cref="Frames"/>.</summary>
    public List<(DateTimeOffset Time, string Name)> Setup { get; } = [];

    public bool Silent { get; set; }

    /// <summary>Null acknowledges every write.</summary>
    public Func<DriveFrame, Task>? OnWrite { get; set; }

    /// <summary>Every frame written, by its name in the codec, with the time.</summary>
    public List<(DateTimeOffset Time, string Name)> Frames { get; } = [];

    public IEnumerable<string> Names => Frames.Select(f => f.Name);

    public FakeLink Link => Transport.Last;

    public void Advance(int milliseconds)
    {
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 5)
        {
            Time.Advance(TimeSpan.FromMilliseconds(Math.Min(5, milliseconds - elapsed)));
        }
    }

    public void Hold(DriveIntent intent, int milliseconds)
    {
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 25)
        {
            Safety.ReportInput(intent);
            Advance(25);
        }
    }

    public void Idle(int milliseconds) => Hold(DriveIntent.None, milliseconds);

    public void Connect(int device = 0, bool settings = true)
    {
        Assert.True(Connection.ConnectAsync(Devices[device]).GetAwaiter().GetResult());
        Hook();
        Advance(1000);
        if (settings)
        {
            WaitForSettings();
        }
    }

    /// <summary>Lying still, the app puts in the approved settings by itself.</summary>
    public void WaitForSettings()
    {
        for (var i = 0; i < 200 && Pitch < -45 && Safety.Status.Gains is GainsState.Waiting or GainsState.Working; i++)
        {
            Advance(50);
        }

        Advance(3500); // and its angles stand still long enough to arm
    }

    /// <summary>The link made by a reconnect needs the recorder as well.</summary>
    public void Hook()
    {
        if (ReferenceEquals(_hooked, Link))
        {
            return;
        }

        _hooked = Link;
        Link.OnWrite = frame =>
        {
            _lastWrite = Time.GetUtcNow();
            Assert.Null(UnicycleFrameCodec.ForbiddenReason(frame.Bytes.Span));
            var name = UnicycleFrameCodec.Find(frame.Command).Name;
            (frame.Command.NeedsOpenFirmware ? OpenFrames : frame.Command.IsSetup ? Setup : frame.Command.NeedsReworkedFirmware ? Firmware : Frames).Add((Time.GetUtcNow(), name));
            if (frame.Command.NeedsOpenFirmware)
            {
                Assert.True(IsOpen, $"{name} was sent to another firmware.");
                if (!Deaf)
                {
                    OnOpenFrame(frame);
                }
            }
            else if (frame.Command.NeedsReworkedFirmware)
            {
                Assert.True(IsReworked, $"{name} was sent to the stock firmware.");
                OnFirmwareFrame(frame.Command.Kind);
            }
            else if (IsReworked && frame.Command.Kind == CommandKind.Start && RefuseStart is { } why)
            {
                Pages[3][3] = why;
            }
            else if (IsReworked && !IsOpen && frame.Command.Kind == CommandKind.Start) // 2.x keeps the last reason
            {
                Pages[3][3] = 0;
            }

            if (frame.Command.IsSetup && !Deaf)
            {
                var gains = UnicycleProfile.CalmGains.FirstOrDefault(g => g.Command == frame.Command);
                if (gains is null)
                {
                    Page = Page >= Pages.Length ? 0 : (Page + 1) % Pages.Length;
                    FastRate = 0; // the next page ends the fast data
                }
                else
                {
                    Gains = [.. gains.Good.Items.Select(i => int.Parse(i.Value, CultureInfo.InvariantCulture))];
                }
            }

            return OnWrite?.Invoke(frame) ?? Task.CompletedTask;
        };
    }

    /// <summary>Read from the bytes, as the robot does: a settings frame changes the page that is shown.</summary>
    private void OnOpenFrame(DriveFrame frame)
    {
        var bytes = frame.Bytes.ToArray();
        if (bytes[0] == 0xAA)
        {
            Assert.Equal(5, Page); // anywhere else it would change a page of gains
            var value = int.Parse(Encoding.ASCII.GetString(bytes[7..^2]), CultureInfo.InvariantCulture);
            Belt = bytes[2] > 0 ? (value, Belt.Change) : (Belt.Slack, value);
            return;
        }

        switch (bytes[2])
        {
            case 0x60:
                StepFastData();
                Page = 4;
                break;
            case 0x61:
                Page = 5;
                FastRate = 0;
                break;
            case 0x10:
                OpenFlags = RefusesTurn ? OpenFlags | 128 : (OpenFlags | 32) & ~128;
                break;
            case 0x11:
                OpenFlags &= ~32;
                break;
            case 0x65:
                Assert.True(Version >= UnicycleFirmware.FirstThatDrivesByDistance, "A drive by distance was sent to a firmware that has none.");
                Assert.True(Safety.Status is { IsRunning: true, PatternPlaying: true }, "A drive by distance was sent outside a pattern.");
                if (DistancesUnheard > 0)
                {
                    DistancesUnheard--;
                    break;
                }

                Distances.Add((short)((bytes[3] << 8) | bytes[4]));
                OpenFlags = (OpenFlags | UnicycleFirmware.FlagHoming) & ~128;
                break;
            case 0x62:
                Assert.True(Version >= UnicycleFirmware.FirstWithLaws, "The black box was asked of a firmware that has none.");
                Assert.False(Safety.Status.IsRunning || Safety.Status.IsArmed, "The black box was asked for while armed.");
                Assert.True(Pitch < -60, "The black box was asked of a robot that does not lie.");
                Assert.Equal(0x00, bytes[3]);
                if (bytes[4] == 0xFD)
                {
                    Assert.True(Version >= UnicycleFirmware.FirstThatWaits, "\"I hold the box\" was told to a firmware that does not know it.");
                    BoxHeld = true;
                    break;
                }

                if (bytes[4] != 0xFF)
                {
                    Assert.True(Version >= UnicycleFirmware.FirstThatWaits && bytes[4] < 6, "One slot was asked of a firmware that gives none, or a slot that is none.");
                    SlotsAsked.Add(bytes[4]);
                }

                if (!BoxUnheard)
                {
                    FillBox(bytes[4] == 0xFF ? -1 : bytes[4]);
                }

                break;
            case 0x63:
                Assert.True(Version >= UnicycleFirmware.FirstWithLaws, "A law was chosen on a firmware that has none.");
                Assert.True(Safety.Status.IsRunning, "A law was chosen outside a run.");
                Assert.Equal(0, bytes[3]);
                if (RefusesLaws || (OpenFlags & UnicycleFirmware.FlagTurning) != 0)
                {
                    OpenFlags |= 128;
                }
                else
                {
                    Laws = bytes[4];
                    OpenFlags &= ~128;
                    Tell(FastNoteFrame.LawsChosen);
                }

                break;
        }
    }

    public bool RefusesTurn { get; set; }

    /// <summary>The drives by distance it took, in quarter turns (2.7.0), and how many of these frames it does not hear.</summary>
    public List<int> Distances { get; } = [];

    public int DistancesUnheard { get; set; }

    /// <summary>The status line does not arrive; the fast data does.</summary>
    public bool LineUnheard { get; set; }

    private void OnFirmwareFrame(CommandKind kind)
    {
        if (kind == CommandKind.FactoryZero)
        {
            (Pages[3][0], Pages[3][1]) = (300, 100);
            Pages[3][4] &= ~4;
        }
        else if (CalibratesTo is { } zero)
        {
            // The real one averages five seconds first; the page is only read after the run anyway.
            (Pages[3][0], Pages[3][1]) = (zero.Roll, zero.Pitch);
            Pages[3][4] = (Pages[3][4] | 4) & ~16;
        }
        else if (!CalibrationLost)
        {
            Pages[3][4] |= 16; // refused or cancelled: the firmware says so itself
        }
    }

    public bool TryConnect() => Connection.ConnectAsync(Devices[0]).GetAwaiter().GetResult();

    public bool Disconnect() => Safety.DisconnectAsync().GetAwaiter().GetResult();

    /// <summary>The link is gone for <paramref name="seconds"/>, then comes back: switched off and on.</summary>
    public void PowerCycle(int seconds = 7)
    {
        Transport.Reachable = false;
        Link.Drop();
        Advance(seconds * 1000);
        var volts = Volts;
        Volts = 0; // what it reports until its first average
        (Pages[0], Pages[1], Pages[2], Page) = ([700, 3, 33, 5, 25], [40, 8, 3, 1550, 3], [50, 390, 100, 25, 30], 0);
        if (IsReworked)
        {
            Reworked(Pages[3][2]); // its own defaults again; a calibrated zero and the reason are gone
        }

        Transport.Reachable = true;
        for (var i = 0; i < 2000 && !Connection.IsConnected; i++)
        {
            Advance(5);
        }

        if (!Connection.IsConnected)
        {
            Assert.True(Connection.ConnectAsync(Devices[0]).GetAwaiter().GetResult());
        }

        Hook();
        Advance(600);
        Volts = volts;
        Advance(400);
    }

    public void Upright(double roll = 3.0, double pitch = 1.0)
    {
        Roll = roll;
        Pitch = pitch;
    }

    public void MeasureBalancePoint(double roll = 3.0, double pitch = 1.0)
    {
        var (r, p) = (Roll, Pitch);
        Upright(roll, pitch);
        for (var i = 0; i < BalancePointCheck.Needed; i++)
        {
            Advance(10500);
            Assert.Null(Point.Record());
        }

        (Roll, Pitch) = (r, p);
        Advance(1000);
    }

    /// <summary>Connected, measured, supervised, armed, held at the zeros: Start would be sent.</summary>
    public void ReadyToStart()
    {
        Connect();
        MeasureBalancePoint();
        Assert.True(Safety.SetSupervised(true, confirmed: true).Success);
        Upright();
        Advance(400);
        var armed = Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        Idle(1800);
        Assert.Null(Safety.Status.StartGate);
    }

    public void StartRun()
    {
        ReadyToStart();
        Safety.RequestStart("test");
        Idle(25);
        Assert.Equal(Start, Assert.Single(Names));
        Assert.True(Safety.Status.IsRunning);
    }

    public void AssertGaps()
    {
        for (var i = 1; i < Frames.Count; i++)
        {
            var gap = Frames[i].Time - Frames[i - 1].Time;
            Assert.True(gap >= TimeSpan.FromMilliseconds(200), $"frames {i - 1} and {i}: {gap.TotalMilliseconds} ms apart");
        }
    }

    public string Line() => string.Create(CultureInfo.InvariantCulture,
        $"  A:{Roll:0.0}B:{Pitch:0.0}C:{Volts:0.00}VD:{WheelA}E:{WheelB}F:{Drive}G{Gains[0]}H{Gains[1]}I{Gains[2]}J{Gains[3]}K{Gains[4]}; ");

    private void SendLine()
    {
        if (Silent || LineUnheard || Transport.Links.Count == 0)
        {
            return;
        }

        foreach (var piece in Encoding.ASCII.GetBytes(Line()).Chunk(20))
        {
            Link.Feed(piece);
        }
    }

    public void Dispose()
    {
        _timer.Dispose();
        _fastTimer.Dispose();
        Safety.Dispose();
        Coach.Dispose();
        Health.Dispose();
    }

    private sealed class Provider(IBikeTransport transport) : ITransportProvider
    {
        public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
    }
}
