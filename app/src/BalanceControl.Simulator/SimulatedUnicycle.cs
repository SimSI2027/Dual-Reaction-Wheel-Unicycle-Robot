using System.Globalization;
using System.Text;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Simulator;

/// <summary>What the transport needs from a simulated robot.</summary>
public interface ISimulatedDevice : IDisposable
{
    string Name { get; }

    ulong Address { get; }

    bool InRange { get; }

    IDeviceProfile Profile { get; }

    event Action<byte[]>? PacketProduced;

    event Action? LinkDropped;

    void Receive(ReadOnlySpan<byte> data);
}

/// <summary>Where the simulated unicycle is.</summary>
public enum UnicyclePosture
{
    /// <summary>On its back on the floor, as the real one rests (sideways 1.7°, front to back about -95°).</summary>
    Lying,

    /// <summary>In the owner's hands.</summary>
    Held,

    /// <summary>On its wheel, nobody touching it.</summary>
    Free,

    Falling,
}

/// <summary>The simulated unicycle's inside view, for the demo page and tests.</summary>
public sealed record SimulatedUnicycleState(
    UnicyclePosture Posture,
    double Roll,
    double Pitch,
    double Volts,
    double FlywheelA,
    double FlywheelB,
    double Drive,
    bool Started,
    int StickAngle,
    bool ParserLocked,
    bool ZeroMoved,
    double MismatchRoll,
    double MismatchPitch,
    string? LastFrame,
    TimeSpan? SinceLastFrame,
    bool Powered,
    bool InRange,
    bool TelemetryPaused,
    bool Garbling);

/// <summary>
/// A simulated dual-reaction-wheel unicycle that follows what its firmware is known to do
/// (docs/devices/unicycle/protocol.md): the status line five times a second in pieces of 20 bytes,
/// keys 1 and 2, the joystick angle as A + B with no timeout, the 15° cut-off, motors off below
/// 22.2 V after 5 s, a start lying down that cancels itself, reaction wheels that run away when it is
/// held or when its stored zero is not its balance point, a spin that stops itself above 160, a
/// cut key frame that locks the parser, and a zero that rewrites itself after a fast run.
/// The forces are simple and only shaped like the real ones; nothing here has been compared with a
/// running robot.
/// </summary>
public sealed partial class SimulatedUnicycle : ISimulatedDevice
{
    public static readonly TimeSpan Period = TimeSpan.FromMilliseconds(20);
    public static readonly TimeSpan LinkReadyTime = TimeSpan.FromSeconds(1);

    private const int StatusEvery = 10; // 200 ms
    private const int Piece = 20;
    private const double LyingRoll = 1.7;
    private const double LyingPitch = -95.0;
    private const double StoredZeroRoll = 3.0;
    private const double StoredZeroPitch = 1.0;
    private const double Cutoff = 15.0;
    private const double CutoffVolts = 22.2;
    private const double FlywheelLimit = 180;
    private const double SpinLimit = 160;

    /// <summary>The reaction wheels can hold a zero that is this far off; beyond it they run away.</summary>
    private const double HoldableMismatch = 2.5;

    /// <summary>For the tests: it never says that it took a side of the landing (3.8.0, note 35).</summary>
    public bool IgnoresLanding { get; set; }

    /// <summary>For the tests: so many centimetres are added to the place it says it stands at, to its left.</summary>
    public int SaysFurtherLeft { get; set; }

    private readonly object _gate = new();
    private readonly TimeProvider _time;
    private readonly bool _quiet;
    private readonly Random _random;
    private readonly ITimer _timer;
    private readonly object _order = new();
    private readonly List<string> _received = [];

    private UnicyclePosture _posture = UnicyclePosture.Lying;
    private double _roll = LyingRoll;
    private double _pitch = LyingPitch;
    private double _volts;
    private double _lean; // reaction wheel speed that answers a sideways pull: A and B turn against each other
    private double _turn; // reaction wheel speed that turns it: both the same way
    private double _drive;
    private bool _started;
    private int _stick = 510;
    private bool _spinBlocked;
    private int _page;
    private int[][] _pages = FactoryPages();
    private int _version; // 0: the program the robot came with; 202: the open firmware 2.0.2

    /// <summary>From 2.2.0 the open firmware takes a start within 4 degrees sideways and 5 front to back (SF-13, F6).</summary>
    private bool WideStart => _version >= UnicycleFirmware.FirstWithShortDeadMan;
    private int _extraPage; // 5 or 6 while such a page is shown
    private int _reason;
    private bool _refused;
    private bool _calibrated;
    private bool _calibrationRefused;
    private (int Slack, int Change) _belt = (BeltSettings.BuiltIn.Slack, BeltSettings.BuiltIn.MaxChange);
    private bool _trial; // the open firmware has not confirmed itself yet
    private double _sinceStart; // seconds since the board started
    private bool _framesSeen;
    private double _frameAge; // seconds since the last frame that was understood
    private double _stickAge;
    private double _turnLeft; // degrees still to turn, positive = left

    // The fast data of the open firmware from 2.0.4 on (firmware-spec PR-19): frames between the status lines.
    private int _fast; // 0 off, 1 = 50 a second, 2 = 25 a second
    private bool _flagsAsked;
    private double _sinceFlags; // seconds since the last command 60
    private double _fastAge; // seconds since the last frame that was understood, motors on or off
    private int _tick; // control steps of 5 ms since it was switched on
    private double _heading; // degrees, positive = turned left
    private bool _fastStateTold;
    private int _fastModeTold;
    private int _fastSent;
    private double _calibrating; // seconds of a calibration so far
    private bool _locked;
    private double _zeroRoll = StoredZeroRoll;
    private bool _zeroMoved;
    private double _fastSeconds;
    private double _lowSeconds;
    private double _saturatedSeconds;
    private double _fallSeconds;
    private double _fallFromRoll;
    private double _fallFromPitch;
    private double _mismatchRoll;
    private double _mismatchPitch;
    private double _settle; // how far the angles are still off after switching on
    private double _fastA; // the wheels as the last frame of fast data had them: the change is what the motors push for
    private double _fastB;
    private double _fastDrive;
    private bool _fastTold;
    private bool _powered = true;
    private long _linkReadyAt;
    private bool _away;
    private long _outOfRangeUntil;
    private long _pausedUntil;
    private long _garbleUntil;
    private string? _lastFrame;
    private long _lastFrameAt;
    private int _step;
    private bool _disposed;

    public SimulatedUnicycle(TimeProvider time, double volts = 24.9, bool quiet = false, int seed = 31, ulong address = 0x0A5E00000C31)
    {
        _time = time;
        _volts = volts;
        _quiet = quiet;
        _random = new Random(seed);
        Address = address;
        _timer = time.CreateTimer(_ => Step(), null, Period, Period);
    }

    public event Action<byte[]>? PacketProduced;

    public event Action? LinkDropped;

    /// <summary>A write arrived, in hex, after it was applied.</summary>
    public event Action<string>? FrameReceived;

    public string Name => "JDY-31-SPP";

    /// <summary>0: the program the robot came with. 202: the open firmware 2.0.2. From 204 on it sends its fast data when asked.</summary>
    public int FirmwareVersion
    {
        get
        {
            lock (_gate)
            {
                return _version;
            }
        }
    }

    /// <summary>For tests of a link that does not carry the fast data: every so-manyth data frame is lost on the way; 0: none.</summary>
    public int FastDataDropEvery { get; set; }

    /// <summary>Frames of fast data a second it sends now: 0, 25 or 50.</summary>
    public int FastDataRate
    {
        get
        {
            lock (_gate)
            {
                return _fast == 1 ? 50 : _fast == 2 ? 25 : 0;
            }
        }
    }

    /// <summary>The open firmware is on trial: it refuses every start, and confirms itself after <see cref="TrialTime"/>.</summary>
    public bool OnTrial
    {
        get
        {
            lock (_gate)
            {
                return _trial;
            }
        }
    }

    /// <summary>On trial: motors off, lying, one frame heard, and this long since it started.</summary>
    public TimeSpan TrialTime { get; set; } = TimeSpan.FromSeconds(30);

    public ulong Address { get; }

    public IDeviceProfile Profile => UnicycleProfile.Instance;

    public bool InRange
    {
        get
        {
            lock (_gate)
            {
                return InRangeLocked(_time.GetTimestamp());
            }
        }
    }

    /// <summary>Every write, in hex (tests).</summary>
    public IReadOnlyList<string> ReceivedFrames
    {
        get
        {
            lock (_gate)
            {
                return [.. _received];
            }
        }
    }

    public SimulatedUnicycleState State
    {
        get
        {
            lock (_gate)
            {
                var now = _time.GetTimestamp();
                return new(_posture, _roll, _pitch, _volts, _turn + _lean, _turn - _lean, _drive, _started, _stick, _locked, _zeroMoved,
                    _mismatchRoll, _mismatchPitch, _lastFrame, _lastFrame is null ? null : _time.GetElapsedTime(_lastFrameAt, now),
                    _powered, InRangeLocked(now), now < _pausedUntil, now < _garbleUntil);
            }
        }
    }

    // ---- commands, as the firmware parses them ------------------------------------------------

    public void Receive(ReadOnlySpan<byte> data)
    {
        var hex = string.Join(' ', data.ToArray().Select(b => b.ToString("X2", CultureInfo.InvariantCulture)));
        lock (_gate)
        {
            if (!_powered)
            {
                return;
            }

            _received.Add(hex);
            _lastFrame = hex;
            _lastFrameAt = _time.GetTimestamp();
            if (_locked)
            {
                return; // nothing is understood until it is switched off
            }

            LinkBackLocked();
            _frameAge = 0;
            _fastAge = 0;
            _framesSeen = true;
            if (data.Length == 5 && data[0] == 0x79 && data[1] == 0x62 && data[3] == 0x0A && data[4] == 0x0D)
            {
                KeyLocked(data[2]);
            }
            else if (_version > 0 && data.Length == 8 && data[0] == 0x79 && data[1] == 0x78)
            {
                CommandLocked(data[2], (short)((data[3] << 8) | data[4]));
            }
            else if (_version > 0 && data.Length == 5 && data[0] == 0x79 && data[1] == 0x76)
            {
                ZeroLocked(data[2]);
            }
            else if (data.Length == 6 && data[0] == 0x79 && data[1] == 0x64 && data[4] == 0x0A && data[5] == 0x0D)
            {
                _stick = data[2] + data[3];
                _stickAge = 0;
                _spinBlocked = false;
                if (_stick != 510)
                {
                    _turnLeft = _calibrating = 0;
                }
            }
            else if (data.Length >= 9 && data[0] == 0xAA && data[1] == 0xAF && data[^2] == 0x0A && data[^1] == 0x0D)
            {
                ParametersLocked(data);
            }
            else if (data.Length >= 2 && data[0] == 0x79 && data[1] == 0x62)
            {
                _locked = true; // a cut key frame
            }
        }

        FrameReceived?.Invoke(hex);
    }

    private void KeyLocked(byte key)
    {
        switch (key)
        {
            case 1 when _trial:
                _reason = UnicycleFirmware.ReasonNotConfirmed;
                break;
            case 1 when WaitsToStart:
                WaitToStartLocked();
                break;
            case 1 when _version > 0 && (Math.Abs(_roll - _zeroRoll) > (WideStart ? 4 : 2) || Math.Abs(_pitch - StoredZeroPitch) > (WideStart ? 5 : 3)):
                _reason = 20; // the open firmware refuses a start that is not near its zeros
                break;
            case 1:
                // Lying down the tilt check cancels it on the next control tick, within 5 ms.
                _started = LeanLocked() <= Cutoff;
                _fastSeconds = 0;
                if (_started && HasLaws)
                {
                    BeginLocked();
                }

                break;
            case 2:
                _started = false;
                _homing = _going = 0;
                _startWaiting = _rollBack = 0;
                _turnLeft = _calibrating = 0;
                break;
            case 8 when _extraPage > 0:
                _extraPage = _page = 0;
                _fast = 0;
                break;
            case 8:
                _page = (_page + 1) % _pages.Length;
                _fast = 0;
                break;
        }
    }

    /// <summary>The command frames of the open firmware that the app has: pages 5 and 6, a turn by angle, its end.</summary>
    private void CommandLocked(byte command, int argument)
    {
        switch (command)
        {
            case 0x60:
                // Again within a second while page 5 is shown: the next rate of the fast data. One by itself only shows the page.
                // From 2.2.0: off, 25, 50, off; before it the 50 came first. (_fast: 1 is 50 a second, 2 is 25.)
                if (_version >= UnicycleFirmware.FirstWithFastData && argument == 0 && _extraPage == 5 && _flagsAsked && _sinceFlags < 1)
                {
                    _fast = _version >= UnicycleFirmware.FirstWithShortDeadMan ? _fast switch { 0 => 2, 2 => 1, _ => 0 } : (_fast + 1) % 3;
                    _fastStateTold = _fastTold = false;
                }

                (_flagsAsked, _sinceFlags) = (true, 0);
                _extraPage = 5;
                break;
            case 0x61:
                _extraPage = 6;
                _fast = 0;
                break;
            case 0x10 when HasLab && _going == 1 && _goLeft > 0 && _stick == 510 && (_laws >> 4) != 0 && (_laws & 15) != 0:
                _ringAsked = Math.Abs((short)argument) == 3600 && (_ringAsked == 0 || Math.Sign((short)argument) == _ringWay) ? _ringAsked + 1 : 0;
                _ringWay = Math.Sign((short)argument);
                if (_version >= UnicycleFirmware.FirstWithMap && _holdSet >= 11 && _ringAsked == 3 && _ringRounds == 0)
                {
                    // 3.9.1, set 11: the third full circle the same way says "rounds on this circle". This robot flies so many and ends the drive.
                    (_refused, _ringRounds, _ringTold, _eightAsked, _arcLeft) = (false, RingRounds, 0, 0, _ringWay * 360.0 * RingRounds);
                    break;
                }

                if (_version >= UnicycleFirmware.FirstWithSilk && _holdSet >= 10 && Math.Abs((short)argument) == 3600
                    && (_eightAsked == 0 ? _arcLeft == 0 : _eightAsked < 3 && Math.Sign((short)argument) == (_eightAsked == 1 ? -_eightWay : _eightWay)))
                {
                    // 3.9.0, set 10: full circles asked in turn. The first goes round; the second waits; the third says "on and on" (Laws.cs).
                    _refused = false;
                    if (_eightAsked++ == 0)
                    {
                        (_eightWay, _arcLeft) = (Math.Sign((short)argument), (short)argument / 10.0);
                    }

                    break;
                }

                (_refused, _arcLeft, _eightAsked) = (false, _arcLeft + ((short)argument / 10.0), 0); // 3.1.0: a turn asked for while it rolls is an arc, and arcs add up
                break;
            case 0x10:
                _refused = !_started || _stick != 510 || _calibrating > 0 || _going != 0 || _rollBack > 0 || _lab > 0;
                _turnLeft = _refused ? _turnLeft : WayRoundLocked(argument / 10.0);
                break;
            case 0x11:
                _refused = _turnLeft == 0 && _arcLeft == 0;
                (_turnLeft, _arcLeft) = (0, 0);
                break;
            case 0x62:
                FetchLocked(argument);
                break;
            case 0x63:
                ChooseLawsLocked(argument);
                break;
            case 0x64:
                ComeHomeLocked(argument);
                break;
            case 0x65:
                GoLocked((short)argument);
                break;
            case 0x66:
                TakeScaleLocked((sbyte)(argument >> 8), (sbyte)argument);
                break;
            case 0x67:
                LabLocked(argument);
                break;
            case 0x68:
                NumberLocked(argument);
                break;
            case 0x69:
                LimitLocked(argument);
                break;
            case 0x6A when _version >= UnicycleFirmware.FirstWithMap:
                TruthLocked(argument);
                break;
            case 0x6A:
                _refused = _version is < UnicycleFirmware.FirstWithLean or >= UnicycleFirmware.FirstWithFence; // the true place and heading: taken; nothing moves for it here (3.8.0 has no such frame)
                break;
            case 0x6C:
                _refused = _version < UnicycleFirmware.FirstWithFence; // 3.8.0: a dial, or a side of the landing: taken and said (note 35); this robot has no fence
                if (!_refused && !IgnoresLanding)
                {
                    TellLocked(FastNoteFrame.DialSet, argument >> 8, argument & 0xFF);
                }

                break;
            case 0x6B:
                _refused = _version < UnicycleFirmware.FirstWithLean || argument is not (10 or 20);
                if (!_refused)
                {
                    TellLocked(FastNoteFrame.PwmChosen, argument, Pwm == argument ? 0 : 1);
                }

                Pwm = _refused ? Pwm : argument;
                break;
            default:
                _refused = true;
                break;
        }
    }

    private void ZeroLocked(byte which)
    {
        if (which == 0xC1)
        {
            _calibrationRefused = !_started || _stick != 510;
            _calibrating = _calibrationRefused ? 0 : 0.001;
        }
        else if (which == 0xC2 && !_started)
        {
            _zeroRoll = StoredZeroRoll;
            _calibrated = _calibrationRefused = false;
        }
    }

    private int FlagsLocked() => 2 + (_calibrated || _belt != (BeltSettings.BuiltInOf(_version).Slack, BeltSettings.BuiltInOf(_version).MaxChange) ? 4 : 0) + (_calibrationRefused ? 16 : 0)
        + (_turnLeft != 0 || (_arcLeft != 0 && _going == 1) ? 32 : 0) + (_calibrating > 0 ? 64 : 0) + (_refused ? 128 : 0)
        + (_trial ? UnicycleFirmware.FlagTrial : 0) + (_bumped ? UnicycleFirmware.FlagBumped : 0) + (_boxThere && !_started && WaitsToStart ? FlagBox : 0)
        + ((_homing != 0 || _going != 0 || _lab > 0) && _started ? UnicycleFirmware.FlagHoming : 0)
        + ((_linkHeld || _heldTold > 0) && _started ? UnicycleFirmware.FlagLinkHeld : 0);

    /// <summary>The five numbers of the page that is shown.</summary>
    private int[] ShownLocked() => _extraPage switch
    {
        5 => [5, FlagsLocked(), 0, 0, 0],
        6 => [_belt.Slack, _belt.Change, 0, 0, 6],
        _ when _version > 0 && _page == 3 => [Whole(_zeroRoll * 100), Whole(StoredZeroPitch * 100), _version, _reason, FlagsLocked() & 31],
        _ => _pages[_page],
    };

    /// <summary>On page 6: a length of 0 leaves a value alone.</summary>
    private void BeltLocked(ReadOnlySpan<byte> data)
    {
        var next = _belt;
        var at = 7;
        _refused = true;
        for (var i = 0; i < 5; i++)
        {
            int length = data[2 + i];
            if (length == 0)
            {
                continue;
            }

            if (i > 1 || at + length > data.Length - 2 || !int.TryParse(data.Slice(at, length), NumberStyles.None, CultureInfo.InvariantCulture, out var value)
                || !BeltSettings.Allowed(i == 0 ? BeltValue.Slack : BeltValue.MaxChange, value))
            {
                return;
            }

            next = i == 0 ? (value, next.Change) : (next.Slack, value);
            at += length;
        }

        if (!_started && !IgnoresSettings)
        {
            _belt = next;
            _refused = false;
        }
    }

    /// <summary>Five lengths, then five values in digits: they replace the page shown, except the zeros.</summary>
    private void ParametersLocked(ReadOnlySpan<byte> data)
    {
        if (_extraPage == 6)
        {
            BeltLocked(data);
            return;
        }

        var values = new int[5];
        var at = 7;
        for (var i = 0; i < values.Length; i++)
        {
            int length = data[2 + i];
            if (at + length > data.Length - 2 || !int.TryParse(data.Slice(at, length), NumberStyles.None, CultureInfo.InvariantCulture, out values[i]))
            {
                return;
            }

            at += length;
        }

        if (_page < 3 && _extraPage == 0 && !IgnoresSettings)
        {
            _pages[_page] = values;
        }
    }

    /// <summary>The robot's own user button starts it like key 1, and the app sees no frame for it.</summary>
    public void PressStartButton()
    {
        lock (_gate)
        {
            if (_powered)
            {
                KeyLocked(1);
            }
        }
    }

    /// <summary>A fault for tests: settings frames arrive but are not taken.</summary>
    public bool IgnoresSettings { get; set; }

    /// <summary>Settings as <c>stm32bc uni tune</c> would have left them; page 1 to 3 (tests).</summary>
    public void SetPage(int page, params int[] values)
    {
        lock (_gate)
        {
            _pages[page - 1] = values;
        }
    }

    private static int[][] FactoryPages() =>
        [.. UnicycleProfile.GainPages.Select(p => p.Items.Select(i => int.Parse(i.Value, CultureInfo.InvariantCulture)).ToArray())];

    private static int[][] OpenPages(int version) =>
        [.. UnicycleProfile.OpenPages(version).Select(p => p.Items.Select(i => int.Parse(i.Value, CultureInfo.InvariantCulture)).ToArray()), [0, 0, 0, 0, 0]];

    private string GainsLocked() =>
        string.Concat(UnicycleStatusDecoder.GainTags.Zip(ShownLocked(), (tag, v) => tag + v.ToString(CultureInfo.InvariantCulture)));

    // ---- the owner --------------------------------------------------------------------------------

    /// <summary>Another program on the board (0 or 200): as after an update, the robot has been switched off and on again.</summary>
    /// <param name="trial">The open firmware has only just been written and has not confirmed itself.</param>
    public void SetFirmware(int version, bool trial = false)
    {
        PowerOff();
        lock (_gate)
        {
            _version = version;
            _trial = trial && version > 0;
            _pages = version > 0 ? OpenPages(version) : FactoryPages();
        }

        PowerOn();
    }

    public void PowerOff()
    {
        lock (_gate)
        {
            _powered = false;
            ForgetLocked();
        }

        LinkDropped?.Invoke();
    }

    /// <summary>Everything in its RAM is gone.</summary>
    private void ForgetLocked()
    {
        _started = false;
        _locked = false;
        _stick = 510;
        _zeroRoll = StoredZeroRoll; // the zeros come from the memory again
        _zeroMoved = false;
        _pages = _version > 0 ? OpenPages(_version) : FactoryPages(); // RAM only
        _page = _extraPage = _reason = 0;
        _refused = _calibrated = _calibrationRefused = false;
        _belt = (BeltSettings.BuiltInOf(_version).Slack, BeltSettings.BuiltInOf(_version).MaxChange);
        _turnLeft = _calibrating = 0;
        _sinceStart = 0;
        _framesSeen = false;
        (_fast, _flagsAsked, _tick, _heading, _fastStateTold, _trulyMore) = (0, false, 0, 0, false, 0);
        (_laws, _bumped, _rollBack, _startWaiting, _boxThere) = (0, false, 0, 0, false);
        (_scale, _byHand) = (null, 0);
        Array.Fill(_numbers, 100); // the algorithm's numbers are the computed ones again
        _notes.Clear();
        _box.Clear();
    }

    public void PowerOn()
    {
        lock (_gate)
        {
            if (_powered)
            {
                return;
            }

            _powered = true;
            _linkReadyAt = Later(LinkReadyTime);
            _settle = _quiet ? 0 : 2.0;
            _lowSeconds = 0;
        }
    }

    public void LayDown()
    {
        lock (_gate)
        {
            _posture = UnicyclePosture.Lying;
            _roll = LyingRoll;
            _pitch = LyingPitch;
            _byHand = 0;
        }
    }

    /// <summary>Holds it at the angles the firmware balances to.</summary>
    public void HoldAtZeros() => Hold(StoredZeroRoll, StoredZeroPitch);

    /// <summary>Holds it where it feels weightless: its real balance point.</summary>
    public void HoldAtBalancePoint()
    {
        lock (_gate)
        {
            HoldLocked(StoredZeroRoll + _mismatchRoll, StoredZeroPitch + _mismatchPitch);
        }
    }

    public void Hold(double roll, double pitch)
    {
        lock (_gate)
        {
            HoldLocked(roll, pitch);
        }
    }

    public void Release()
    {
        lock (_gate)
        {
            if (_posture == UnicyclePosture.Held)
            {
                _posture = UnicyclePosture.Free;
                _lean *= 0.3; // most of the speed from being held is used up as it catches itself
            }
        }
    }

    // ---- faults ------------------------------------------------------------------------------------

    /// <summary>The real balance point is this far from the stored zeros.</summary>
    public void SetMismatch(double roll, double pitch)
    {
        lock (_gate)
        {
            _mismatchRoll = roll;
            _mismatchPitch = pitch;
        }
    }

    public void SetBattery(double volts)
    {
        lock (_gate)
        {
            _volts = volts;
        }
    }

    /// <summary>Pushed over.</summary>
    public void TipOver()
    {
        lock (_gate)
        {
            if (_posture is UnicyclePosture.Free or UnicyclePosture.Held)
            {
                FallLocked();
            }
        }
    }

    public void DropConnection(TimeSpan outage)
    {
        lock (_gate)
        {
            _outOfRangeUntil = Later(outage);
        }

        LinkDropped?.Invoke();
    }

    public void SetInRange(bool inRange)
    {
        lock (_gate)
        {
            _away = !inRange;
        }

        if (!inRange)
        {
            LinkDropped?.Invoke();
        }
    }

    public void PauseTelemetry(TimeSpan duration)
    {
        lock (_gate)
        {
            _pausedUntil = Later(duration);
        }
    }

    public void GarbleTelemetry(TimeSpan duration)
    {
        lock (_gate)
        {
            _garbleUntil = Later(duration);
        }
    }

    // ---- simulation --------------------------------------------------------------------------------

    private void Step()
    {
        // One step at a time, from making its bytes to handing them on. On a busy PC two timer callbacks can run at once; the bytes of the
        // later step then overtook the earlier one's, and the app counted frames in the wrong order as 31 lost (seen in S28).
        lock (_order)
        {
            StepInOrder();
        }
    }

    private void StepInOrder()
    {
        List<byte[]>? pieces = null;
        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }

            StepLocked(Period.TotalSeconds);
            _step = (_step + 1) % StatusEvery;
            var now = _time.GetTimestamp();
            var sending = _powered && now >= _linkReadyAt && now >= _pausedUntil;
            byte[] bytes = _step == 0 && sending ? Encoding.ASCII.GetBytes(LineLocked()) : [];
            if (sending)
            {
                bytes = [.. bytes, .. FastFramesLocked()]; // a line that is due goes first, whole; the frames follow it
            }

            if (bytes.Length > 0)
            {
                pieces = [.. bytes.Chunk(Piece)];
                if (now < _garbleUntil && _step == 0)
                {
                    pieces.RemoveAt(1); // a notification lost on the way
                }
            }
        }

        foreach (var piece in pieces ?? [])
        {
            PacketProduced?.Invoke(piece);
        }
    }

    /// <summary>The frames of fast data that this step of 20 ms makes: the state once a second and when the mode changes, data every step or every other.</summary>
    private byte[] FastFramesLocked()
    {
        var frames = new List<byte>();
        AddLawFramesLocked(frames);
        if (_fast == 0)
        {
            return [.. frames];
        }

        var mode = _started ? 2 : 0;
        var law = _version >= UnicycleFirmware.FirstWithLawFrame && _tick % 400 == 200; // from 2.1.1: the slow frame of an odd second is the law's
        if (!_fastStateTold || (_tick % 200 == 0 && !law) || mode != _fastModeTold)
        {
            frames.AddRange(UnicycleFastData.State(_tick, mode, _reason, _volts, _heading, _zeroRoll, StoredZeroPitch, 0));
            (_fastStateTold, _fastModeTold) = (true, mode);
        }
        else if (law)
        {
            // What a real one would tell while it stands or turns: nothing learned yet, a sweep while a turn by angle is under way.
            frames.AddRange(UnicycleFastData.Law(new FastLawFrame(
                Math.Abs(_turn) > 20 ? 6 : 0, Math.Abs(_turn) > 20 ? 8 : 0, 0.5, Math.Abs(_turn) > 20 ? 1 : 0, 0, (int)Math.Round(Math.Clamp(2 * _turn, -127, 127)),
                Math.Clamp(_drive, -12.7, 12.7), 1, 1, 1.29, 1, 1, 6, 1)));
        }

        var every = _fast == 1 ? 4 : 8;
        if (_tick % every == 0 && (FastDataDropEvery == 0 || ++_fastSent % FastDataDropEvery != 0))
        {
            // A robot that stands is never quite still: its reaction wheels make small corrections, a fraction of a unit, which only the
            // fast data is fine enough to show. Here they are two slow waves, the same in every run, and none while it does not balance.
            var seconds = _tick * 0.005;
            var unrest = _quiet || !_started ? 0 : (0.6 * Math.Sin(2 * Math.PI * 0.9 * seconds)) + (0.35 * Math.Sin((2 * Math.PI * 2.3 * seconds) + 1));
            var (a, b) = (_turn + _lean + unrest, _turn - _lean - unrest);

            // The commands as the real motors need them (docs/firmware-spec/01-hardware.md): a reaction wheel's holds its speed (about 4.8 a unit
            // plus 145) and adds what speeds it up; the drive motor's has the other sign, a positive command makes the reading fall (HW-5).
            var span = every * 0.005;
            var (gainA, gainB, gainDrive) = _fastTold ? ((a - _fastA) / span, (b - _fastB) / span, (_drive - _fastDrive) / span) : (0, 0, 0);
            (_fastA, _fastB, _fastDrive, _fastTold) = (a, b, _drive, true);
            // A balancing motor is never commanded exactly nothing: a wheel at rest is held with the 145, A's one way and B's the other,
            // and a command that passes through nothing on its way to the other side is sent as one step of the frame (56).
            double Flywheel(double speed, double gain, int rest)
            {
                if (!_started)
                {
                    return 0;
                }

                var command = Math.Clamp((4.8 * speed) + (145 * (Math.Abs(speed) < 0.05 ? rest : Math.Sign(speed))) + (12 * gain), -3500, 3500);
                return Math.Abs(command) >= 56 ? command : 56 * (command < 0 ? -1 : command > 0 ? 1 : rest);
            }

            var driveCommand = _started ? -Math.Clamp((96 * _drive) + (60 * gainDrive), -6000, 6000) : 0;
            frames.AddRange(UnicycleFastData.Data(every, _tick / every, _roll + _settle, _pitch - _settle, _heading, a, b, _drive,
                Flywheel(a, gainA, 1), Flywheel(b, gainB, -1), driveCommand, wide: _version >= Core.Devices.Unicycle.UnicycleFirmware.FirstWithLean));
        }

        return [.. frames];
    }

    private void StepLocked(double dt)
    {
        _sinceStart += dt;
        _tick += 4;
        _sinceFlags += dt;
        _fastAge += dt;
        if (_fastAge >= 3)
        {
            _fast = 0; // no frame for 3 s: whoever asked is gone
        }

        if (_trial && _powered && _framesSeen && !_started && _posture == UnicyclePosture.Lying && _sinceStart >= TrialTime.TotalSeconds)
        {
            // It confirms itself and restarts once. Its Bluetooth module stays on, so the link holds.
            _trial = false;
            ForgetLocked();
            _pausedUntil = Later(TimeSpan.FromSeconds(0.6));
        }

        if (!_started)
        {
            (_linkHeld, _heldTold) = (false, 0);
        }

        _settle *= 1 - (dt / 4);
        StepHandsLocked(dt);
        StepStartLocked(dt);
        var motors = _powered && _started;
        if (motors)
        {
            _volts = Math.Max(20, _volts - (0.002 * dt));
            _lowSeconds = _volts < CutoffVolts ? _lowSeconds + dt : 0;
            if (_lowSeconds >= 5)
            {
                _started = motors = false;
            }
        }

        if (motors && LeanLocked() > Cutoff)
        {
            _started = motors = false;
            _reason = 1;
        }

        if (motors && _version > 0)
        {
            motors = StepOpenLocked(dt);
        }

        if (!motors)
        {
            // Coasting: bare reaction wheels take seconds to stand still, the drive wheel does not.
            _lean = Coast(_lean, 1.2, dt);
            _turn = Coast(_turn, 1.2, dt);
            _drive = Coast(_drive, 0.15, dt);
            if (_posture == UnicyclePosture.Free)
            {
                FallLocked();
            }
        }
        else
        {
            StepMotorsLocked(dt);
        }

        switch (_posture)
        {
            case UnicyclePosture.Free:
                var sway = _quiet ? 0 : 0.25;
                _roll = _zeroRoll + (_version >= UnicycleFirmware.FirstThatFindsItsBalance ? _mismatchRoll : 0) + (Gaussian() * sway);
                _pitch = StoredZeroPitch + (Gaussian() * sway);
                break;
            case UnicyclePosture.Falling:
                _fallSeconds += dt;
                var t = Math.Min(1, _fallSeconds / 0.7);
                _roll = _fallFromRoll + ((LyingRoll - _fallFromRoll) * t * t);
                _pitch = _fallFromPitch + ((LyingPitch - _fallFromPitch) * t * t);
                if (t >= 1)
                {
                    _posture = UnicyclePosture.Lying;
                }

                break;
        }
    }

    /// <summary>What the open firmware adds: a time-out, directions that lapse, turns by angle and a calibration that waits.</summary>
    private bool StepOpenLocked(double dt)
    {
        _frameAge += dt;
        _stickAge += dt;
        if (_frameAge >= UnicycleFirmware.DeadManOf(_version).TotalSeconds)
        {
            _started = false;
            _reason = 7;
            _turnLeft = _calibrating = 0;
            return false;
        }

        HoldWithoutLinkLocked(dt);
        StepLabLocked(dt);

        if (_stickAge >= 0.6)
        {
            _stick = 510;
        }

        if (_turnLeft != 0)
        {
            var step = TurnRateLocked() * dt; // 360° in a minute up to 2.3.0
            var before = _turnLeft;
            _turnLeft = Math.Abs(_turnLeft) <= step ? 0 : _turnLeft - (Math.Sign(_turnLeft) * step);
            _heading += before - _turnLeft;
            TurnedInRunLocked(before - _turnLeft);
        }

        if (_calibrating > 0 && (_calibrating += dt) >= 5)
        {
            _calibrating = 0;
            _calibrated = true;
            _zeroRoll = StoredZeroRoll + Math.Clamp(_mismatchRoll, -2, 2);
        }

        return true;
    }

    private void StepMotorsLocked(double dt)
    {
        var held = _posture == UnicyclePosture.Held;
        var finds = !held && _version >= UnicycleFirmware.FirstThatFindsItsBalance && Math.Abs(_mismatchRoll) <= 4.5; // 3.1.2 finds it as it is let go
        var pull = finds ? 0 : _mismatchRoll - (_zeroRoll - StoredZeroRoll);
        if (held)
        {
            // Held: the speed feedback winds the reaction wheels up, whichever way the hand leans.
            _lean += (pull >= 0 ? 1 : -1) * 110 * dt;
            _lean = WaitsToStart ? Math.Clamp(_lean, -11, 11) : _lean; // the gentle start in the hands (flight 1's black boxes)
        }
        else if (Math.Abs(pull) > HoldableMismatch)
        {
            _lean += pull * 22 * dt; // runs away until it falls
        }
        else
        {
            _lean += ((pull * 14) - _lean) * dt / 0.5;
        }

        var (drive, turn) = StickLocked();
        (drive, turn) = DriveLocked(drive, turn, dt);
        if (_turnLeft != 0)
        {
            turn = Math.Sign(_turnLeft) * 35;
        }

        if (_version > 0 && Math.Abs(_turn) >= 40 && turn != 0)
        {
            turn = 0.001 * Math.Sign(turn); // it holds that wheel speed while it turns
        }

        if (_spinBlocked)
        {
            turn = 0;
        }

        // A left turn drives both negative. From 2.4.0 on a turn keeps its wheels: quickly up, and slowly down after it;
        // what rolling wound up stays until it stands again.
        _turn += turn != 0 ? -turn * (WaitsToStart ? 4 : 1) * dt : WaitsToStart && drive != 0 ? 0 : -_turn * dt / (WaitsToStart ? 3 : 0.6);
        if (Math.Abs(_turn + _lean) > SpinLimit && turn != 0)
        {
            _spinBlocked = true;
        }

        var target = drive + (_mismatchPitch * 3) + (Math.Abs(_mismatchPitch) > HoldableMismatch ? _mismatchPitch * 12 : 0);
        _drive += (target - _drive) * dt / 0.4;
        _lean = Math.Clamp(_lean, -FlywheelLimit, FlywheelLimit);
        _turn = Math.Clamp(_turn, -FlywheelLimit, FlywheelLimit);

        var peak = Math.Abs(_lean) + Math.Abs(_turn);
        _saturatedSeconds = !held && peak >= FlywheelLimit ? _saturatedSeconds + dt : 0;
        if (_saturatedSeconds > 0.4 || (!held && Math.Abs(_mismatchPitch) > HoldableMismatch && Math.Abs(_drive) > 25))
        {
            FallLocked(); // nothing left to push with
        }

        _fastSeconds = _version == 0 && peak > 100 && _stick == 510 ? _fastSeconds + dt : 0;
        if (_fastSeconds >= 5)
        {
            _zeroRoll = _roll;
            _zeroMoved = true;
            _fastSeconds = 0;
        }
    }

    /// <summary>The firmware's drive target and turning, from the joystick angle.</summary>
    private (double Drive, double Turn) StickLocked() => _stick switch
    {
        510 => (0, 0),
        < 20 or (>= 340 and < 360) => (0, -35),
        < 70 => (-10, -28),
        < 110 => (-12, 0),
        < 160 => (-10, 28),
        < 200 => (0, 35),
        < 250 => (10, 28),
        < 290 => (12, 0),
        < 340 => (10, -28),
        _ => (0, 0),
    };

    private void FallLocked()
    {
        _posture = UnicyclePosture.Falling;
        _fallSeconds = 0;
        _fallFromRoll = _roll;
        _fallFromPitch = _pitch;
        _saturatedSeconds = 0;
    }

    private void HoldLocked(double roll, double pitch)
    {
        _posture = UnicyclePosture.Held;
        _roll = roll;
        _pitch = pitch;
    }

    private double LeanLocked() => Math.Max(Math.Abs(_roll - _zeroRoll), Math.Abs(_pitch - StoredZeroPitch));

    private string LineLocked()
    {
        var sag = _started ? 0.15 + (Math.Abs(_lean) * 0.002) : 0;
        var tremble = _quiet || _posture == UnicyclePosture.Lying ? 0 : Gaussian() * 0.1;
        var buzz = _quiet || !_started ? 0 : Gaussian() * 2;
        return string.Create(CultureInfo.InvariantCulture,
            $"  A:{_roll + _settle + tremble:0.0}B:{_pitch - _settle + tremble:0.0}C:{_volts - sag:0.00}VD:{Whole(_turn + _lean + buzz)}E:{Whole(_turn - _lean - buzz)}F:{Whole(_drive)}{GainsLocked()}; ");
    }

    private static int Whole(double value) => (int)Math.Round(value);

    private static double Coast(double speed, double tau, double dt) => Math.Abs(speed) < 0.5 ? 0 : speed * (1 - (dt / tau));

    private bool InRangeLocked(long now) => _powered && !_away && now >= _linkReadyAt && now >= _outOfRangeUntil;

    private long Later(TimeSpan span) => _time.GetTimestamp() + (long)(span.TotalSeconds * _time.TimestampFrequency);

    private double Gaussian()
    {
        var u1 = 1.0 - _random.NextDouble();
        var u2 = _random.NextDouble();
        return Math.Sqrt(-2.0 * Math.Log(u1)) * Math.Cos(2.0 * Math.PI * u2);
    }

    public void Dispose()
    {
        lock (_gate)
        {
            _disposed = true;
        }

        _timer.Dispose();
    }
}
