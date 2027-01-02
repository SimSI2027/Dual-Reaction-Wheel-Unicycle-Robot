using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Simulator;

/// <summary>
/// What the open firmware has from 2.3.0, 2.4.0 and 2.5.0 on, as far as the app can see it (docs/firmware/CONTROL.md): laws to choose from, notes in the fast
/// data, a place held without a link (2.9.1), a drive that ends by itself at a wall or with its reaction wheels used up, a start that waits for its moment, a black box that is
/// kept until it is fetched, and a home it tells its place from and comes back to. So that a whole flight can be tried in demo mode. It is a stand-in for the talk between the two, not a model of the
/// robot: its speeds and times are those of flight 1 and of the plan, rounded.
/// </summary>
public sealed partial class SimulatedUnicycle
{
    /// <summary>A start that is not taken after this long is refused (SF-13 of 2.4.0).</summary>
    private static readonly TimeSpan StartWaits = TimeSpan.FromSeconds(10);

    private const int FlagBox = 8192; // page 5: a black box waits to be fetched
    private const double MetresPerCount = 0.0140; // the drive wheel's reading to metres a second: 21.5 counts are 0.30
    private const double WheelsSpentAt = 80; // a drive gives up when its reaction wheels wound up this far

    /// <summary>The floor it drives on, from where it was let go: 4 m ahead, 1.5 m to each side, a cushion all round. From 2.7.0 on the wall of flight 4 is 1.3 m ahead.
    /// From 3.1.0 on it is flight 8's, the owner's landing (F21): 3.3 m ahead, 1.0 m to the left, 0.35 m to the right and behind.
    /// From 3.6.0 on it is flight 11's: begun in the middle of the landing's width, 0.65 m to each side, 0.5 m behind, 3.15 m ahead.</summary>
    private double Left => Room?.Left ?? (HasRoom ? 0.65 : HasLab ? 1.0 : 1.5);

    private double Right => Room?.Right ?? (HasRoom ? 0.65 : HasLab ? 0.35 : 1.5);

    private double Behind => Room?.Behind ?? (HasRoom ? 0.5 : HasLab ? 0.35 : 0.6);

    private double Ahead => Room?.Ahead ?? (HasRoom ? 3.15 : HasLab ? 3.3 : DrivesByDistance ? 1.3 : 4.0);

    private bool HasRoom => _version >= UnicycleFirmware.FirstWithRoom;

    /// <summary>Another floor than the firmware's version has, metres from where it was let go: for a test that needs a wall.</summary>
    public (double Ahead, double Behind, double Left, double Right)? Room { get; set; }

    private bool HasLab => _version >= UnicycleFirmware.FirstWithLab;

    /// <summary>The order of the lab's sets, as control_lab.c has it (3.1.1).</summary>
    private static readonly int[] LabOrder = [0, 3, 5, 1, 4, 6, 2, 2, 6, 4, 1, 5, 3, 0];

    /// <summary>... and of the lab's eight pairs (3.2.0): the old law's set 1 against the algorithm's sets 2 and 3 in turn; new, old, old, new.</summary>
    private static readonly int[] PairOrder = [2, 1, 1, 3, 1, 2, 3, 1, 2, 1, 1, 3, 1, 2, 3, 1];

    /// <summary>... 3.3.0: set 4, the one that always answers, in place of set 3.</summary>
    private static readonly int[] AnswerOrder = [2, 1, 1, 4, 1, 2, 4, 1, 2, 1, 1, 4, 1, 2, 4, 1];

    /// <summary>The small pushes of a drive, in turn: axis and size.</summary>
    private static readonly (int Axis, int Size)[] SmallPushes = [(1, 700), (2, 500), (3, 400), (1, -700), (2, -500), (3, -400)];

    private int _pushed;
    private int _goWay; // the way the drive by distance was ordered

    private bool HasAnswers => _version >= UnicycleFirmware.FirstThatAnswers;

    /// <summary>Set 4: an order in the middle of a move takes the move's place.</summary>
    private bool Answers => HasAnswers && _holdSet >= 4;

    private int[] PairsHere => HasAnswers ? AnswerOrder : PairOrder;

    private bool HasAlgorithm => _version >= UnicycleFirmware.FirstWithAlgorithm;

    /// <summary>The sets of the standing wheel's hold this firmware has: seven until 3.1.2, four in 3.2.0, five from 3.3.0 on.</summary>
    private int HoldSetsHere => _version >= UnicycleFirmware.FirstWithMap ? 12 : _version >= UnicycleFirmware.FirstWithSilk ? 11 : _version >= UnicycleFirmware.FirstWithFence ? 10 : _version >= UnicycleFirmware.FirstWithLean ? 9 : _version >= UnicycleFirmware.FirstWithRoom ? 8 : _version >= UnicycleFirmware.FirstWithArcLaw ? 7 : _version >= UnicycleFirmware.FirstThatRides ? 6 : HasAnswers ? 5 : HasAlgorithm ? 4 : 7;

    private double _lab; // seconds the lab still takes; 0: none is under way
    private double _labWhole; // ... and took when it began
    private int _labSlot; // slots of its sets that have begun
    private int _labProgram;
    private int _holdSet; // the set of the standing wheel's hold: RAM, as the radius
    private readonly int[] _numbers = [100, 100, 100, 100]; // the algorithm's numbers, per cent of the computed value: RAM

    /// <summary>The algorithm's four numbers as the robot has them, per cent of the computed value (command 68; 100 after switch-on).</summary>
    public IReadOnlyList<int> Numbers
    {
        get
        {
            lock (_gate)
            {
                return [.. _numbers];
            }
        }
    }
    private int _arcCm; // the radius asked for; 0: the turning law's own
    private bool _arcWhole = true; // the last arc went round whole: a tighter radius may be taken
    private double _arcLeft; // degrees of an arc still to go round, positive = left
    private int _eightAsked; // 3.9.0: full circles asked in turn while this drive rolls (3: the endless eight; 4: its second circle)
    private int _eightWay; // ... and the side of the first
    private int _ringAsked; // 3.9.1: full circles asked the same way, one after the other, while this drive rolls (3: the ring)
    private int _ringWay;
    private int _ringRounds; // the rounds this robot flies of a ring; 0: no ring
    private int _ringTold;
    private readonly int[] _truth = new int[3]; // 3.9.1: the parts of a true place (command 6A)
    private int _truthGot;

    /// <summary>The rounds this robot flies of a ring before it ends it by itself.</summary>
    public int RingRounds { get; set; } = 6;

    /// <summary>
    /// 3.9.1, set 11 (command 6A; the owner's word at home): one part of where it truly is, from home. With the third the robot takes all three: where it
    /// stands is that place, and it says by how much home moved (note 31). Standing, the stick released, nothing under way.
    /// </summary>
    private void TruthLocked(int argument)
    {
        var (which, value) = ((argument >> 14) & 3, (short)((argument & 0x3FFF) << 2) >> 2);
        _refused = _holdSet < 11 || !_started || _stick != 510 || _turnLeft != 0 || _going != 0 || _homing != 0 || which > 2;
        if (_refused)
        {
            _truthGot = 0;
            return;
        }

        _truth[which] = value;
        _truthGot = which == 0 ? 1 : _truthGot | (1 << which);
        if (which == 2 && _truthGot == 7)
        {
            // as the firmware: 20 cm ahead, 20 cm to the side and 15 degrees of a fix are taken; one that a bound cut says so with a negative
            var (x, y, faces) = (_truth[0] / 100.0, _truth[1] / 100.0, _truth[2] / 10.0);
            var (dx, dy, turn) = (Math.Clamp(x - _x, -0.20, 0.20), Math.Clamp(y - _y, -0.20, 0.20), Math.Clamp(Wrapped(faces - _heading), -15.0, 15.0));
            var cut = Math.Abs(dx - (x - _x)) > 0.01 || Math.Abs(dy - (y - _y)) > 0.01 || Math.Abs(turn - Wrapped(faces - _heading)) > 0.5;
            var mm = (int)Math.Round((Math.Abs(dx) + Math.Abs(dy)) * 1000);
            (_x, _y, _heading, _truthGot) = (_x + dx, _y + dy, _heading + turn, 0);
            TellLocked(FastNoteFrame.TruthTaken, cut ? -mm - 1 : mm, (int)Math.Round(-turn * 10));
        }
    }

    /// <summary>The lab is under way (command 67 00 PP, 3.1.0).</summary>
    public bool IsInLab
    {
        get
        {
            lock (_gate)
            {
                return _lab > 0;
            }
        }
    }

    /// <summary>The set of its standing wheel's hold, and the radius of its arcs in cm (3.1.0).</summary>
    public (int HoldSet, int ArcCm) LabSettings
    {
        get
        {
            lock (_gate)
            {
                return (_holdSet, ArcCmLocked());
            }
        }
    }

    /// <summary>The lab takes a tenth of its time: for the day on the screen, which is flown in real time.</summary>
    public bool QuickLab { get; set; }

    private int ArcCmLocked() => _arcCm != 0 ? _arcCm : (_laws >> 4) switch { 3 => 15, 2 => 30, _ => 60 };

    /// <summary>
    /// Command 67 (3.1.0, PR-27): 00 PP the lab's program (0 ends it), 01 SS the hold's set, 02 RR the radius of the arcs to come. The lab here only
    /// takes its time, tells its sets as they begin and keeps set 2: a stand-in for the talk, as everything in this file.
    /// </summary>
    private void LimitLocked(int argument)
    {
        var (what, value) = ((argument >> 8) & 0xFF, argument & 0xFF);
        var stands = _started && _stick == 510 && _turnLeft == 0 && _arcLeft == 0 && _homing == 0 && _going == 0 && _lab <= 0;
        if (LimitDeaf > 0 && what != 0)
        {
            LimitDeaf--; // (for the tests: the frame is lost on its way)
            return;
        }

        _refused = _version < UnicycleFirmware.FirstWithLean || (what, value) switch
        {
            (0, 0) => false,
            (1, >= UnicycleFrameCodec.LimitPitchLeast and <= UnicycleFrameCodec.LimitPitchMost) => !stands,
            (2, >= UnicycleFrameCodec.LimitRollLeast and <= UnicycleFrameCodec.LimitRollMost) => !stands,
            (3, >= UnicycleFrameCodec.LimitTipLeast and <= UnicycleFrameCodec.LimitTipMost) => !stands,
            _ => true,
        };
        if (!_refused)
        {
            Limit = (what, value);
            Limits.Add((what, value));
            if (LimitNotes)
            {
                TellLocked(FastNoteFrame.LimitTold, what, value);
            }
        }
    }

    /// <summary>For the tests: so many frames 69 with a limit are lost on their way to it; and whether it says what it took (note 30), as 3.7.0 does.</summary>
    public int LimitDeaf { get; set; }

    public bool LimitNotes { get; set; } = true;

    /// <summary>3.7.0: the limit run that was told last (command 69): what and its value; (0, 0): none.</summary>
    public (int What, int Value) Limit { get; private set; }

    /// <summary>... and every one that was taken, in its order.</summary>
    public List<(int What, int Value)> Limits { get; } = [];

    /// <summary>3.7.0: the drive's PWM in kHz (command 6B).</summary>
    public int Pwm { get; private set; } = 20;

    private void LabLocked(int argument)
    {
        var (what, value) = ((argument >> 8) & 0xFF, argument & 0xFF);
        var stands = _started && _stick == 510 && _turnLeft == 0 && !_bumped && _rollBack <= 0 && _homing == 0 && _going == 0 && _lab <= 0;
        switch (what)
        {
            case 0 when value == 0:
                _refused = !HasLab;
                _lab = 0;
                break;
            case 0 when HasAnswers && value == 2 && _going == 1 && _lab <= 0:
                _refused = false; // one push in the middle of a drive
                var (axis, size) = SmallPushes[_pushed++ % SmallPushes.Length];
                TellLocked(FastNoteFrame.Push, axis, size);
                break;
            case 0:
                _refused = !HasLab || value > UnicycleFrameCodec.LabPrograms || !stands;
                if (!_refused)
                {
                    _labSlot = 0;
                    (_lab, _labProgram) = (value switch { 1 => HasAlgorithm ? 215 : 350, 2 => 105, 3 => 245, _ => 60 } / (QuickLab ? 10.0 : 1.0), value);
                    _labWhole = _lab;
                }

                break;
            case 1:
                _refused = !HasLab || value >= HoldSetsHere || (_started && !stands);
                if (!_refused && _holdSet != value)
                {
                    _holdSet = value;
                    TellLocked(FastNoteFrame.HoldSet, value);
                }

                break;
            case 2:
                _refused = !HasLab || !stands || (value != 0 && value is < 12 or > 60);
                if (!_refused)
                {
                    var taken = value == 0 || value >= ArcCmLocked() || _arcWhole || (value >= 45 && _version >= UnicycleFirmware.FirstWithSimpleLaws); // a tighter one only after the one before held; 3.1.1: the ladder begins at 45
                    if (taken)
                    {
                        _arcWhole = value == 0 || value >= ArcCmLocked();
                        _arcCm = value;
                    }

                    TellLocked(FastNoteFrame.ArcRadius, (10 * ArcCmLocked()) + (taken ? 1 : 0));
                }

                break;
            default:
                _refused = true;
                break;
        }
    }

    /// <summary>Command 68 (3.2.0, firmware-spec PR-28): one of the algorithm's numbers, 0 to 3, at 70 to 130 per cent; motors off or standing between two moves, not in the lab.</summary>
    private void NumberLocked(int argument)
    {
        var (which, perCent) = ((argument >> 8) & 0xFF, argument & 0xFF);
        var stands = _started && _stick == 510 && _turnLeft == 0 && !_bumped && _rollBack <= 0 && _homing == 0 && _going == 0 && _lab <= 0;
        _refused = !HasAlgorithm || which >= UnicycleFrameCodec.AlgorithmNumbers || perCent is < UnicycleFrameCodec.NumberLeast or > UnicycleFrameCodec.NumberMost || (_started && !stands);
        if (!_refused)
        {
            _numbers[which] = perCent;
            TellLocked(FastNoteFrame.Tuned, which, perCent);
        }
    }

    /// <summary>In every step of a run: the lab takes its time; a direction ends it.</summary>
    private void StepLabLocked(double dt)
    {
        if (_lab <= 0)
        {
            return;
        }

        if (!_started || _stick != 510)
        {
            _lab = 0;
            return;
        }

        var sets = 245 / (QuickLab ? 10.0 : 1.0);
        var order = HasAlgorithm ? PairsHere : LabOrder;
        var slots = HasAlgorithm ? _labProgram == 3 : _labProgram is 1 or 3; // 3.2.0: program 3 is the duel in pairs, program 1 tunes the winner and says no set
        if (slots && _labSlot < order.Length && _labWhole - _lab >= _labSlot * sets / order.Length)
        {
            _holdSet = order[_labSlot++];
            TellLocked(FastNoteFrame.HoldSet, _holdSet, _labSlot);
        }

        if ((_lab -= dt) <= 0)
        {
            _lab = 0;
            if (HasAlgorithm && _labProgram == 3)
            {
                _holdSet = HasAnswers ? 4 : 3;
                TellLocked(FastNoteFrame.LabBest, _holdSet, 40); // made-up numbers of the right size: the last new set won, over 4 pairs,
                TellLocked(FastNoteFrame.LabSure, 21, 31); // by 2.1 points, 3.1 times its scatter
            }
            else if (HasAlgorithm && _labProgram == 1)
            {
                _numbers[0] = 115;
                TellLocked(FastNoteFrame.Tuned, 0, 115);
                TellLocked(FastNoteFrame.LabBest, _holdSet, 0);
            }
            else if (_labProgram is 1 or 3)
            {
                _holdSet = 2;
                TellLocked(FastNoteFrame.LabBest, 2, 118); // made-up numbers of the right size
            }
        }
    }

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

    private bool ComesHome => _version >= UnicycleFirmware.FirstThatComesHome;

    private bool DrivesByDistance => _version >= UnicycleFirmware.FirstThatDrivesByDistance;

    private bool HoldsWithoutLink => _version >= UnicycleFirmware.FirstThatHolds;

    private bool _linkHeld; // 2.9.1 (SF-6): no frame for a second in a run, every order ended, it holds its place
    private double _heldTold; // seconds its flag stays up after the link is back
    private int _heldEnded; // what was ended then: the bits of note 12

    /// <summary>It is without a link in a run and holds its place (2.9.1).</summary>
    public bool IsHoldingWithoutLink
    {
        get
        {
            lock (_gate)
            {
                return _linkHeld;
            }
        }
    }

    /// <summary>In every step of a run: a second without a frame ends every order; the run goes on where that leaves it.</summary>
    private void HoldWithoutLinkLocked(double dt)
    {
        _heldTold = Math.Max(0, _heldTold - dt);
        if (!HoldsWithoutLink || _linkHeld || _frameAge < UnicycleFirmware.ShortDeadMan.TotalSeconds)
        {
            return;
        }

        _linkHeld = true;
        _heldEnded = (_turnLeft != 0 && _homing == 0 ? FastNoteFrame.EndedTurn : 0) + (_going != 0 ? FastNoteFrame.EndedDrive : 0)
            + (_homing != 0 ? FastNoteFrame.EndedWayHome : 0) + (_stick != 510 ? FastNoteFrame.EndedDirection : 0);
        (_turnLeft, _calibrating, _going, _homing, _stick) = (0, 0, 0, 0, 510);
        (_lab, _arcLeft) = (0, 0);
    }

    /// <summary>With every frame that is understood, before its age is forgotten.</summary>
    private void LinkBackLocked()
    {
        if (_linkHeld)
        {
            _linkHeld = false;
            _heldTold = 5;
            TellLocked(FastNoteFrame.LinkBack, (int)Math.Round(_frameAge * 10), _heldEnded);
        }
    }

    private int _going; // a drive by distance: 0 none, 1 drives, 2 rolls back from a wall
    private double _goLeft, _gone; // metres still to go and gone, signed
    private double _goLine; // the heading of its line
    private double _goX, _goY; // where it began
    private double _learnsIn; // seconds until it tells what its filter learnt (2.8.0)

    /// <summary>It drives by distance (command 65).</summary>
    public bool IsDrivingByDistance
    {
        get
        {
            lock (_gate)
            {
                return _going != 0;
            }
        }
    }

    /// <summary>Command 65: signed quarter turns of the drive wheel, 1 to 40 either way; only while it runs and stands between two moves.</summary>
    private void GoLocked(int quarters)
    {
        if (Answers && _started && _stick == 510 && !_bumped && _rollBack <= 0 && _lab <= 0)
        {
            (_going, _turnLeft, _homing) = (0, 0, 0); // the newest order wins
        }

        _refused = !DrivesByDistance || quarters == 0 || Math.Abs(quarters) > UnicycleFrameCodec.MostQuarters || !_started || _stick != 510
            || _turnLeft != 0 || _bumped || _rollBack > 0 || _homing != 0 || _going != 0 || _lab > 0;
        if (!_refused)
        {
            _goWay = Math.Sign(quarters); // it may still roll the other way: then it turns round first
            (_going, _goLeft, _gone, _goLine, _goX, _goY, _arcLeft, _eightAsked) = (1, quarters * UnicycleFrameCodec.MetresPerQuarter, 0, _heading, _x, _y, 0, 0);
            (_ringAsked, _ringRounds, _ringTold) = (0, 0, 0);
        }
    }

    /// <summary>The drive by distance in this step: the speed it asks for, or null without one. It slows towards its end; a wall ends it.</summary>
    private double? GoesLocked(double way)
    {
        if (_going == 0)
        {
            return null;
        }

        if (_stick != 510)
        {
            _going = 0; // he drives: it is his
            return null;
        }

        if (_going == 2)
        {
            _going = 0; // it has rolled back from the wall and stands
            return 0;
        }

        var arc = _arcLeft != 0;
        if (arc)
        {
            // 3.1.0: an arc. It goes round its circle at the speed it rolls with, and the drive's distance waits until the arc is over.
            var round = Math.Min(Math.Abs(_arcLeft), Math.Abs(way) / (ArcCmLocked() / 100.0) * 180 / Math.PI);
            (_heading, _arcLeft) = (_heading + (Math.Sign(_arcLeft) * round), _arcLeft - (Math.Sign(_arcLeft) * round));
            for (var flown = _ringRounds - (int)Math.Ceiling((Math.Abs(_arcLeft) / 360.0) - 1e-9); _ringRounds > 0 && _ringTold < flown;)
            {
                // 3.9.1, set 11: a round of the ring is over: so many flown, what it took of the reaction wheels, how round it was (notes 40 and 41)
                _ringTold++;
                TellLocked(FastNoteFrame.Ring, _ringWay * _ringTold, 350);
                TellLocked(FastNoteFrame.RingRound, 14, 35);
            }

            if (_ringRounds > 0 && Math.Abs(_arcLeft) < 0.01)
            {
                (_goLeft, _ringRounds, _ringAsked) = (0, 0, 0); // the ring ends the drive it is part of
            }
            if (Math.Abs(_arcLeft) < 0.01)
            {
                (_arcLeft, _arcWhole) = (0, true);
                if (_eightAsked >= 3)
                {
                    // 3.9.0, set 10: three full circles asked in turn are the endless eight. This robot flies one lap of it (a circle each way) and says so; the
                    // figure ends the drive it is part of.
                    _eightAsked = _eightAsked == 3 ? 4 : 0;
                    if (_eightAsked == 4)
                    {
                        _arcLeft = -Math.Sign(_eightWay) * 360.0;
                    }
                    else
                    {
                        _goLeft = 0;
                        TellLocked(FastNoteFrame.Eight, -(100 + 9));
                    }
                }
            }
        }
        else
        {
            (_goLeft, _gone) = (_goLeft - way, _gone + way);
        }

        if (_x > Ahead || _x < -Behind || _y > Left || _y < -Right)
        {
            (_x, _y) = (Math.Clamp(_x, -Behind + 0.1, Ahead - 0.1), Math.Clamp(_y, -Right + 0.1, Left - 0.1));
            (_going, _rollBack, _rollBackWay, _arcLeft) = (2, 0.8, -Math.Sign(_goLeft), 0);
            TellLocked(FastNoteFrame.WallFelt);
            return 0;
        }

        if (arc)
        {
            return DriveSpeedLocked();
        }

        if (Math.Abs(_goLeft) < 0.01 || Math.Sign(_goLeft) != _goWay)
        {
            _going = 0;
            var beside = (-(_x - _goX) * Math.Sin(_goLine * Math.PI / 180)) + ((_y - _goY) * Math.Cos(_goLine * Math.PI / 180));
            TellLocked(FastNoteFrame.Gone, (int)Math.Round(_gone * 1000), (int)Math.Round(beside * 1000));
            if (_version >= UnicycleFirmware.FirstThatFindsItsBalance)
            {
                TellLocked(FastNoteFrame.Pull, PullTenths, PullTenths); // 3.1.2: how rolling pulled it
            }

            return 0;
        }

        return Math.Sign(_goLeft) * Math.Clamp(Math.Abs(_goLeft) * 60, 1.5, DriveSpeedLocked());
    }

    private int _homing; // 0 not; 1 turns towards home, 2 drives there, 3 turns to its first direction, 4 settles
    private double _homeStill;
    private double _homeTold; // seconds since it last told its place or its direction
    private bool _homeToldPlace;

    /// <summary>It is on its way home (command 64).</summary>
    public bool IsComingHome
    {
        get
        {
            lock (_gate)
            {
                return _homing != 0;
            }
        }
    }

    /// <summary>Where it stands from where the run began, in metres ahead and to the left, and how it faces, in degrees to the left.</summary>
    public (double Ahead, double Left, double Faces) Place
    {
        get
        {
            lock (_gate)
            {
                return (_x, _y, Wrapped(_heading));
            }
        }
    }

    private static double Wrapped(double degrees) => degrees - (360 * Math.Round(degrees / 360));

    /// <summary>Command 64: only while it runs and stands between two moves.</summary>
    private void ComeHomeLocked(int argument)
    {
        _refused = !ComesHome || argument != 0 || !_started || _stick != 510 || _turnLeft != 0 || _bumped || _rollBack > 0 || _homing != 0 || _going != 0;
        if (!_refused)
        {
            (_homing, _homeStill) = (1, 0);
            Limit = (0, 0); // 3.7.0: the way home ends a limit run
            var far = Math.Sqrt((_x * _x) + (_y * _y));
            if (far < 0.04)
            {
                _homing = 3;
                _turnLeft = -Wrapped(_heading);
            }
            else
            {
                _turnLeft = Wrapped((Math.Atan2(-_y, -_x) * 180 / Math.PI) - _heading);
            }
        }
    }

    /// <summary>What it tells of its home, and its way there: a turn, a drive that slows towards its end, a turn, the last moment. The drive it asks for, or null.</summary>
    private double? HomeLocked(double dt)
    {
        if (!ComesHome)
        {
            return null;
        }

        _homeTold += dt;
        if (_homeTold >= 0.5)
        {
            (_homeTold, _homeToldPlace) = (0, !_homeToldPlace);
            if (_homeToldPlace)
            {
                TellLocked(FastNoteFrame.Place, (int)Math.Round(_x * 100), (int)Math.Round(_y * 100) + SaysFurtherLeft);
            }
            else
            {
                TellLocked(FastNoteFrame.Faces, (int)Math.Round(Wrapped(_heading) * 10), (int)Math.Round(Wrapped(_heading) * 10));
            }
        }

        if (_homing != 0 && _stick != 510)
        {
            _homing = 0; // he drives: it is his
        }

        var far = Math.Sqrt((_x * _x) + (_y * _y));
        switch (_homing)
        {
            case 1 when _turnLeft == 0:
                _homing = 2;
                return 0;
            case 2:
                var towards = (-_x * Math.Cos(_heading * Math.PI / 180)) + (-_y * Math.Sin(_heading * Math.PI / 180));
                if (far < 0.02 || towards <= 0)
                {
                    _homing = 3;
                    _turnLeft = -Wrapped(_heading);
                    return 0;
                }

                return Math.Clamp(far * 60, 1.5, 9);
            case 3 when _turnLeft == 0:
                _homing = 4;
                return 0;
            case 4:
                _homeStill += dt;
                if (_homeStill >= 0.5)
                {
                    _homing = 0;
                    TellLocked(FastNoteFrame.HomeReached, (int)Math.Round(far * 1000), (int)Math.Round(Wrapped(_heading) * 10));
                }

                return 0;
            default:
                return _homing != 0 ? 0 : null;
        }
    }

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

    /// <summary>What note 24 says after a drive: 0.1 units/s², positive = left (the real robot's was 81 on flight 8).</summary>
    public int PullTenths { get; set; } = 81;

    private void TellLocked(int what, int a = 0, int b = 0)
    {
        if (_fast != 0)
        {
            _notes.Enqueue(UnicycleFastData.Note(_tick, what, _laws >> 4, _laws & 15, a, b));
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

            var records = !_boxThere ? 0 : HasAnswers ? (slot == 0 ? 316 : 230) : slot == 0 ? 500 : slot == 1 ? 300 : 200; // the end, the start, four moves; 3.3.0: the end, five moments
            var bytes = new byte[records * (HasAnswers ? 24 : 16)];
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
        if (_frameAge >= (HoldsWithoutLink ? UnicycleFirmware.ShortDeadMan : UnicycleFirmware.DeadManOf(_version)).TotalSeconds)
        {
            (_startWaiting, _reason) = (0, HoldsWithoutLink ? 26 : 7); // a start that waits ends with its link in every version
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
            (_laws, _bumped, _rollBack, _x, _y, _heading, _homing, _going, _learnsIn) = (0, false, 0, 0, 0, 0, 0, 0, 2);
            (_lab, _arcLeft, _arcWhole) = (0, 0, true);
            _trulyMore = 0;
            (_boxThere, _boxRun) = (true, _boxRun + 1);
            _box.Clear();
            if (_scale is { } told)
            {
                TellLocked(FastNoteFrame.Scale, told.Left, told.Right); // 2.9.3: what it flies with
            }
        }
    }

    /// <summary>How fast a turn by angle goes, in degrees a second: flight 1's kept turn, and the soft one at half of it.</summary>
    private double TurnRateLocked() => !WaitsToStart ? 6 : HasLab && (_laws >> 4) == 3 ? 130 : (_laws >> 4) >= 2 ? 30 : 65; // 3.1.0: turning law 3 sweeps at 260 °/s

    /// <summary>The speed a drive goes for, in counts: the walk, and the three fast ones.</summary>
    private double DriveSpeedLocked() => !WaitsToStart ? 12 : (_laws & 15) == 0 ? 9 : HasLab && (_laws & 15) == 3 ? 38 : 21.5; // 3.1.0: the sprint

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

        if (_learnsIn > 0 && (_learnsIn -= dt) <= 0 && _version >= 280)
        {
            TellLocked(FastNoteFrame.Learnt, 81, -23); // made-up numbers of the right size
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
        if (HomeLocked(dt) is { } home)
        {
            return (home, 0); // the way home is its own: a walk, with no rolling counted against its reaction wheels here
        }

        if (GoesLocked(way) is { } goes)
        {
            return (goes, 0); // so is a drive by distance
        }

        if (drive == 0 || _bumped)
        {
            return (0, _bumped ? 0 : turn);
        }

        if (_x > Ahead || _x < -Behind || _y > Left || _y < -Right)
        {
            (_x, _y) = (Math.Clamp(_x, -Behind + 0.1, Ahead - 0.1), Math.Clamp(_y, -Right + 0.1, Left - 0.1));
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
