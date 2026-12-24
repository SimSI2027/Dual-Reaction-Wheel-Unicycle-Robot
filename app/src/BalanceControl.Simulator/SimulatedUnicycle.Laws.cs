using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Simulator;

/// <summary>
/// What the open firmware has from 2.3.0 and 2.4.0 on, as far as the app can see it (docs/firmware/CONTROL.md): laws to choose from, notes in the fast
/// data, a drive that ends by itself at a wall or with its reaction wheels used up, a start that waits for its moment, and a black box that is
/// kept until it is fetched. So that a whole flight can be tried in demo mode. It is a stand-in for the talk between the two, not a model of the
/// robot: its speeds and times are those of flight 1 and of the plan, rounded.
/// </summary>
public sealed partial class SimulatedUnicycle
{
    /// <summary>A start that is not taken after this long is refused (SF-13 of 2.4.0).</summary>
    private static readonly TimeSpan StartWaits = TimeSpan.FromSeconds(10);

    private const int FlagBox = 8192; // page 5: a black box waits to be fetched
    private const double MetresPerCount = 0.0140; // the drive wheel's reading to metres a second: 21.5 counts are 0.30
    private const double WheelsSpentAt = 80; // a drive gives up when its reaction wheels wound up this far

    /// <summary>The floor it drives on, from where it was let go: 4 m ahead, 1.5 m to each side, a cushion all round.</summary>
    private const double Ahead = 4.0, Behind = 0.6, Aside = 1.5;

    private readonly Queue<byte[]> _notes = new();
    private readonly Queue<byte[]> _box = new();
    private int _laws; // the turning law times 16 plus the driving law
    private bool _bumped; // a drive ended by itself; until the stick is released
    private double _rollBack; // seconds it still rolls back from a wall, and which way
    private int _rollBackWay;
    private double _startWaiting; // seconds a start has waited so far; 0: none does
    private double _x, _y; // metres from where the run began
    private bool _boxThere; // a run was recorded
    private int _boxRun;

    private bool HasLaws => _version >= UnicycleFirmware.FirstWithLaws;

    private bool WaitsToStart => _version >= UnicycleFirmware.FirstThatWaits;

    /// <summary>For tests and a rough day in demo mode: the next fetch of a slot breaks off after this many frames; 0: none does.</summary>
    public int BoxBreaksAfter { get; set; }

    /// <summary>The laws it uses: the turning law times 16 plus the driving law.</summary>
    public int Laws
    {
        get
        {
            lock (_gate)
            {
                return _laws;
            }
        }
    }

    /// <summary>A start was asked for and waits for its moment.</summary>
    public bool StartIsWaiting
    {
        get
        {
            lock (_gate)
            {
                return _startWaiting > 0;
            }
        }
    }

    /// <summary>A black box that nobody has said to hold.</summary>
    public bool HasBox
    {
        get
        {
            lock (_gate)
            {
                return _boxThere;
            }
        }
    }

    private void TellLocked(int what)
    {
        if (_fast != 0)
        {
            _notes.Enqueue(UnicycleFastData.Note(_tick, what, _laws >> 4, _laws & 15, 0, 0));
        }
    }

    /// <summary>Command 63: only while it stands between moves.</summary>
    private void ChooseLawsLocked(int laws)
    {
        _refused = !HasLaws || !_started || _stick != 510 || _turnLeft != 0 || laws is < 0 or > 0x33 || (laws & 15) > 3;
        if (!_refused)
        {
            _laws = laws;
            TellLocked(FastNoteFrame.LawsChosen);
        }
    }

    /// <summary>Command 62: all of the black box (FF), one slot of it (0 to 5), or "I hold it" (FD; both from 2.4.0 on). Motors off only.</summary>
    private void FetchLocked(int what)
    {
        _refused = !HasLaws || _started || (what != 0xFF && !WaitsToStart) || (what is not 0xFF and not 0xFD && what > 5);
        if (_refused)
        {
            return;
        }

        _box.Clear();
        if (what == 0xFD)
        {
            _boxThere = false;
            return;
        }

        var made = 0;
        for (var slot = 0; slot < 6; slot++)
        {
            if (what != 0xFF && slot != what)
            {
                continue;
            }

            var records = !_boxThere ? 0 : slot == 0 ? 500 : slot == 1 ? 300 : 200; // the end, the start, four moves
            var bytes = new byte[records * 16];
            _random.NextBytes(bytes);
            var frames = new List<byte[]> { UnicycleFastData.BoxHead(slot, records == 0 ? 0 : slot + 1, 0, records, _tick, 0, _reason, _boxRun, _laws >> 4, _laws & 15) };
            frames.AddRange(bytes.Chunk(10).Select((ten, i) => UnicycleFastData.BoxBytes(i, ten)));
            frames.Add(UnicycleFastData.BoxTail(slot, slot == 5 || what != 0xFF, frames.Count - 1, UnicycleFastData.Crc16(bytes), bytes.Length));
            foreach (var frame in frames)
            {
                if (BoxBreaksAfter == 0 || made++ < BoxBreaksAfter)
                {
                    _box.Enqueue(frame);
                }
            }
        }

        BoxBreaksAfter = 0;
    }

    /// <summary>What goes out of the black box and of the notes in this step of 20 ms: one frame is what 9600 baud leave beside the status lines.</summary>
    private void AddLawFramesLocked(List<byte> bytes)
    {
        if (_fastAge >= 3)
        {
            _box.Clear(); // nobody has written for 3 s: the fetch ends
        }

        if (_box.TryDequeue(out var frame))
        {
            bytes.AddRange(frame);
        }

        while (_fast != 0 && _notes.TryDequeue(out var note))
        {
            bytes.AddRange(note);
        }
    }

    /// <summary>Key 1 from 2.4.0 on: it is not refused for how it is held, it waits.</summary>
    private void WaitToStartLocked() => _startWaiting = _started ? 0 : 0.001;

    /// <summary>Within 5° both ways, every wheel below 8, and not whirled about (a simulated hand never is): then it catches itself.</summary>
    private void StepStartLocked(double dt)
    {
        if (_startWaiting <= 0)
        {
            return;
        }

        _startWaiting += dt;
        _frameAge += dt;
        var still = Math.Abs(_lean) + Math.Abs(_turn) < 8 && Math.Abs(_drive) < 8;
        var near = Math.Abs(_roll - _zeroRoll) <= 5 && Math.Abs(_pitch - StoredZeroPitch) <= 5;
        if (_frameAge >= UnicycleFirmware.DeadManOf(_version).TotalSeconds)
        {
            (_startWaiting, _reason) = (0, 7);
        }
        else if (near && still)
        {
            _startWaiting = 0;
            BeginLocked();
        }
        else if (_startWaiting >= StartWaits.TotalSeconds)
        {
            (_startWaiting, _reason) = (0, near ? 22 : 20);
        }
    }

    /// <summary>Its motors come on: a new run, a new black box, the laws of the standard.</summary>
    private void BeginLocked()
    {
        _started = true;
        _fastSeconds = 0;
        if (HasLaws)
        {
            (_laws, _bumped, _rollBack, _x, _y, _heading) = (0, false, 0, 0, 0, 0);
            (_boxThere, _boxRun) = (true, _boxRun + 1);
            _box.Clear();
        }
    }

    /// <summary>How fast a turn by angle goes, in degrees a second: flight 1's kept turn, and the soft one at half of it.</summary>
    private double TurnRateLocked() => !WaitsToStart ? 6 : (_laws >> 4) >= 2 ? 30 : 65;

    /// <summary>The speed a drive goes for, in counts: the walk, and the three fast ones.</summary>
    private double DriveSpeedLocked() => !WaitsToStart ? 12 : (_laws & 15) == 0 ? 9 : 21.5;

    /// <summary>From 2.3.0 on: where it is, a wall felt, reaction wheels wound up by rolling (7.4 a second, flight 1), a drive that ends by itself.</summary>
    private (double Drive, double Turn) DriveLocked(double drive, double turn, double dt)
    {
        if (!HasLaws)
        {
            return (drive, turn);
        }

        if (_stick == 510)
        {
            _bumped = false;
        }

        if (_rollBack > 0)
        {
            _rollBack -= dt;
            if (_rollBack <= 0)
            {
                TellLocked(FastNoteFrame.RolledBack);
            }

            return (6 * _rollBackWay, 0);
        }

        var way = _drive * MetresPerCount * dt;
        _x += way * Math.Cos(_heading * Math.PI / 180);
        _y += way * Math.Sin(_heading * Math.PI / 180);
        if (drive == 0 || _bumped)
        {
            return (0, _bumped ? 0 : turn);
        }

        if (_x > Ahead || _x < -Behind || Math.Abs(_y) > Aside)
        {
            (_x, _y) = (Math.Clamp(_x, -Behind + 0.1, Ahead - 0.1), Math.Clamp(_y, -Aside + 0.1, Aside - 0.1));
            (_bumped, _rollBack, _rollBackWay) = (true, 0.8, -Math.Sign(drive));
            TellLocked(FastNoteFrame.WallFelt);
            return (0, 0);
        }

        if (Math.Abs(_turn) > WheelsSpentAt)
        {
            _bumped = true;
            TellLocked(FastNoteFrame.WheelsSpent);
            return (0, 0);
        }

        if ((_laws & 15) != 0 && turn != 0)
        {
            _heading += -Math.Sign(turn) * 9 * dt; // a curve: the firmware looks after its reaction wheels itself
            turn = 0;
        }

        _turn += Math.Sign(drive) * 7.4 * dt;
        return (Math.Sign(drive) * DriveSpeedLocked(), turn);
    }
}
