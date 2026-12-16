using System.Globalization;
using System.Text;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;

namespace BalanceControl.Simulator;

/// <summary>Where the simulated bike is.</summary>
public enum SimulatedPosture
{
    /// <summary>Lying on its side (roll about -17.8°, reaction wheel 0).</summary>
    OnSide,

    /// <summary>Standing on the floor, balancing on its reaction wheel (roll about 88°).</summary>
    Balancing,

    /// <summary>Moving between the two (falling, being stood up or laid down).</summary>
    Moving,
}

public sealed class SimulatorOptions
{
    public int Seed { get; set; } = 7;
    public bool BikeInRange { get; set; } = true;
    public SimulatedPosture StartPosture { get; set; } = SimulatedPosture.OnSide;
    public double StartBattery { get; set; } = 3.92;
    public TimeSpan ScanDelay { get; set; } = TimeSpan.FromSeconds(1.2);
    public TimeSpan ConnectDelay { get; set; } = TimeSpan.FromSeconds(0.8);
    public TimeSpan WriteLatency { get; set; } = TimeSpan.FromMilliseconds(8);

    /// <summary>No noise and no random kicks: for tests that need exact values.</summary>
    public bool Quiet { get; set; }

    /// <summary>Demo mode: a second, monitor-only robot is in range as well (see SimulatedMonitorProfile).</summary>
    public bool SecondRobot { get; set; }

    /// <summary>Demo mode: the simulated dual-reaction-wheel unicycle is in range as well.</summary>
    public bool Unicycle { get; set; }
}

/// <summary>What the simulated actuators are doing, for the demo view.</summary>
public sealed record SimulatedBikeState(
    SimulatedPosture Posture,
    double Roll,
    double Battery,
    int SpeedHundredths,
    int SteeringHundredths,
    double RearDuty,
    bool RearTurning,
    double ServoPulseMs,
    string? LastFrame,
    TimeSpan? SinceLastFrame,
    bool TelemetryPaused,
    bool Garbling,
    bool InRange,
    bool WheelRunaway = false,
    int GyroOffset = 0,
    double BatterySag = 0,
    bool Powered = true,
    bool Booting = false,
    bool Held = false,
    bool WoundUp = false);

/// <summary>
/// A simulated bike that behaves like the real one: telemetry at 25 Hz (fast) and a slow tag every
/// 40 ms in a 21-step cycle (each tag about every 0.84 s); drive frames parsed like the firmware
/// (fixed offsets, values / 8, no timeout: the last command holds, also after a link drop, and the
/// rear wheel keeps turning when the bike falls over). Failure injection for tests and the demo.
/// </summary>
public sealed class SimulatedBike : ISimulatedDevice
{
    public static readonly TimeSpan Period = TimeSpan.FromMilliseconds(40);

    /// <summary>Power-on to the first telemetry packet (the firmware's start-up messages and delays).</summary>
    public static readonly TimeSpan BootTime = TimeSpan.FromSeconds(3.5);

    /// <summary>Power-on to the Bluetooth module accepting a connection.</summary>
    public static readonly TimeSpan LinkReadyTime = TimeSpan.FromSeconds(1.0);

    /// <summary>A bike held upright with the loop running: the wheel gains this much per second (0 to 100 in 0.8 s).</summary>
    private const double HeldWheelRate = 127;

    /// <summary>The firmware's angle filter (time constant 0.16 s) per 40 ms packet.</summary>
    private const double FilterGain = 0.221;
    private const double SetPoint = 88.0;
    private const double SideRoll = -17.8;
    private const double StallDuty = 0.58;
    private static readonly string[] SlowCycle = ["bpx", "bix", "bdx", "spx", "six", "sdx", "bat"];

    private readonly object _gate = new();
    private readonly TimeProvider _time;
    private readonly SimulatorOptions _options;
    private readonly Random _random;
    private readonly ITimer _timer;
    private readonly List<string> _received = [];
    private readonly Dictionary<string, double> _pid = new(StringComparer.Ordinal)
    {
        ["bpx"] = 375.0, ["bix"] = 0.0, ["bdx"] = -2.2, ["spx"] = 65.0, ["six"] = 0.05, ["sdx"] = 0.0,
    };

    private SimulatedPosture _posture;
    private double _roll;
    private double _sideRoll = SideRoll;
    private double _lean;
    private double _leanRate;
    private double _gyro;
    private int _wheel;
    private double _battery;
    private int _speedCounts;
    private int _steerCounts;
    private int _speedHundredths;
    private int _steerHundredths;
    private string? _lastFrame;
    private long _lastFrameAt;
    private int _slowStep;
    private long _pausedUntil;
    private long _garbleUntil;
    private double _transitionFrom;
    private double _transitionTo;
    private double _transitionT;
    private double _transitionSeconds;
    private SimulatedPosture _transitionEnd;
    private bool _falling;
    private long _outOfRangeUntil;
    private int _runaway;
    private int _gyroOffset;
    private double _batterySag;
    private bool _disposed;
    private bool _powered = true;
    private bool _held;
    private bool _woundUp;
    private double _heldWheel;
    private double? _estimate;
    private long _bootUntil;
    private bool _loopRan = true;
    private long _linkReadyAt;
    private long _fallAt;

    public SimulatedBike(TimeProvider time, SimulatorOptions? options = null, string name = "@1B2C3D4E5F", ulong address = 0x0A1B2C3D4E5F,
        IDeviceProfile? profile = null)
    {
        Profile = profile ?? DeviceProfiles.Detect(new DeviceAdvertisement(TransportKind.BluetoothLe, name, [BikeGatt.Service])) ?? BalanceBikeProfile.Instance;
        Name = name;
        Address = address;
        _time = time;
        _options = options ?? new SimulatorOptions();
        _random = new Random(_options.Seed);
        _battery = _options.StartBattery;
        _posture = _options.StartPosture == SimulatedPosture.Balancing ? SimulatedPosture.Balancing : SimulatedPosture.OnSide;
        _roll = _posture == SimulatedPosture.Balancing ? SetPoint : SideRoll;
        _timer = time.CreateTimer(_ => Step(), null, Period, Period);
    }

    /// <summary>One notification, as the bike would send it on FFF1.</summary>
    public event Action<byte[]>? PacketProduced;

    /// <summary>The bike went out of range: any connected link must drop.</summary>
    public event Action? LinkDropped;

    /// <summary>A frame arrived on FFF2 (text), after it was applied.</summary>
    public event Action<string>? FrameReceived;

    public string Name { get; }

    public ulong Address { get; }

    /// <summary>The bike advertises like the real one and is matched by the same detection rule.</summary>
    public IDeviceProfile Profile { get; }

    public SimulatorOptions Options => _options;

    public bool InRange
    {
        get
        {
            lock (_gate)
            {
                var now = _time.GetTimestamp();
                return _options.BikeInRange && now >= _outOfRangeUntil && _powered && now >= _linkReadyAt;
            }
        }
    }

    /// <summary>Every frame written to the bike, as text (tests).</summary>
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

    public SimulatedBikeState State
    {
        get
        {
            lock (_gate)
            {
                var duty = Math.Abs(_speedCounts * 60) / 7200.0;
                var now = _time.GetTimestamp();
                return new SimulatedBikeState(
                    _posture,
                    _roll,
                    Math.Round(_battery, 3),
                    _speedHundredths,
                    _steerHundredths,
                    duty,
                    duty >= StallDuty,
                    (125 - (_steerCounts / 2)) * 0.01, // integer maths, as in the firmware
                    _lastFrame,
                    _lastFrame is null ? null : _time.GetElapsedTime(_lastFrameAt, now),
                    now < _pausedUntil,
                    now < _garbleUntil,
                    _options.BikeInRange && now >= _outOfRangeUntil && _powered && now >= _linkReadyAt,
                    _runaway != 0 || (_held && Math.Abs(_heldWheel) >= WheelLimit() * 0.8),
                    _gyroOffset,
                    _batterySag,
                    _powered,
                    _powered && now < _bootUntil,
                    _held,
                    _woundUp);
            }
        }
    }

    // ---- commands (as the firmware parses them) -------------------------------------------

    /// <summary>
    /// One write to FFF2. Like the firmware: a frame without "f:" is ignored (the tuning tags are
    /// never acted on here); values are read at fixed offsets; an invalid value zeroes both.
    /// </summary>
    public void Receive(ReadOnlySpan<byte> data)
    {
        var text = Encoding.ASCII.GetString(data);
        lock (_gate)
        {
            if (!_powered)
            {
                return; // switched off: nothing listens
            }

            _received.Add(text);
            _lastFrame = text;
            _lastFrameAt = _time.GetTimestamp();
            if (!text.Contains("f:", StringComparison.Ordinal))
            {
                // Not a drive frame. The firmware would try its tuning parser; the simulator never acts on it.
            }
            else if (TryValue(data, 2, out var speed, out var length)
                && TryValue(data, 2 + length + 2, out var steering, out _))
            {
                _speedHundredths = speed;
                _steerHundredths = steering;
            }
            else
            {
                _speedHundredths = 0;
                _steerHundredths = 0;
            }

            var before = _speedCounts;
            _speedCounts = _speedHundredths / 8;
            _steerCounts = _steerHundredths / 8;
            if (_posture == SimulatedPosture.Balancing && before != _speedCounts && !_options.Quiet)
            {
                _leanRate += (_random.NextDouble() - 0.5) * 8; // a small kick when the rear wheel starts or stops
            }
        }

        FrameReceived?.Invoke(text);
    }

    private static bool TryValue(ReadOnlySpan<byte> data, int offset, out int hundredths, out int length)
    {
        hundredths = 0;
        length = 0;
        if (offset >= data.Length || data[offset] is < 0x2A or > 0x3F)
        {
            return false;
        }

        var negative = data[offset] == (byte)'-';
        var i = offset + (negative ? 1 : 0);
        if (i + 4 > data.Length || !IsDigit(data[i]) || data[i + 1] != (byte)'.' || !IsDigit(data[i + 2]) || !IsDigit(data[i + 3]))
        {
            return false;
        }

        var magnitude = ((data[i] - '0') * 100) + ((data[i + 2] - '0') * 10) + (data[i + 3] - '0');
        hundredths = negative ? -magnitude : magnitude;
        length = (negative ? 1 : 0) + 4;
        return true;
    }

    private static bool IsDigit(byte b) => b is >= (byte)'0' and <= (byte)'9';

    // ---- failure injection and scenario ---------------------------------------------------

    /// <summary>The link drops and the bike stays out of range for <paramref name="outage"/>.</summary>
    public void DropConnection(TimeSpan outage)
    {
        lock (_gate)
        {
            _outOfRangeUntil = _time.GetTimestamp() + (long)(outage.TotalSeconds * _time.TimestampFrequency);
        }

        LinkDropped?.Invoke();
    }

    /// <summary>Telemetry stops (the link stays up) for <paramref name="duration"/>.</summary>
    public void PauseTelemetry(TimeSpan duration)
    {
        lock (_gate)
        {
            _pausedUntil = _time.GetTimestamp() + (long)(duration.TotalSeconds * _time.TimestampFrequency);
        }
    }

    public void ResumeTelemetry()
    {
        lock (_gate)
        {
            _pausedUntil = 0;
        }
    }

    /// <summary>Some packets become unreadable for <paramref name="duration"/>.</summary>
    public void GarbleTelemetry(TimeSpan duration)
    {
        lock (_gate)
        {
            _garbleUntil = _time.GetTimestamp() + (long)(duration.TotalSeconds * _time.TimestampFrequency);
        }
    }

    public void SetBattery(double volts)
    {
        lock (_gate)
        {
            _battery = volts;
        }
    }

    /// <summary>As if another app changed a PID gain in the bike's RAM.</summary>
    public void ChangePid(string tag, double value)
    {
        lock (_gate)
        {
            _pid[tag] = value;
        }
    }

    public void SetInRange(bool inRange)
    {
        lock (_gate)
        {
            _options.BikeInRange = inRange;
        }

        if (!inRange)
        {
            LinkDropped?.Invoke();
        }
    }

    /// <summary>
    /// The reaction wheel runs away (as when the bike is held upright or released too late): the
    /// wheel pins at full speed while the roll stays near upright, until the bike is laid down,
    /// tips over or restarts. Only from balancing.
    /// </summary>
    public void StartWheelRunaway(int direction = -1)
    {
        lock (_gate)
        {
            if (_posture == SimulatedPosture.Balancing)
            {
                _runaway = direction < 0 ? -1 : 1;
            }
        }
    }

    /// <summary>
    /// The board reboots (a supply dip): telemetry stops for 3.5 s while the link stays up, the
    /// motors stop, a balancing bike falls over, and the firmware's state starts fresh.
    /// </summary>
    public void RestartBoard()
    {
        lock (_gate)
        {
            _pausedUntil = _time.GetTimestamp() + (long)(3.5 * _time.TimestampFrequency);
            _runaway = 0;
            _woundUp = false;
            _heldWheel = 0;
            _held = false;
            _slowStep = 0;
            if (_posture != SimulatedPosture.OnSide)
            {
                _posture = SimulatedPosture.OnSide;
                _roll = SideRoll;
                _sideRoll = SideRoll;
                _lean = 0;
                _leanRate = 0;
            }
        }
    }

    // ---- start-up (docs/devices/bike/startup-procedure.md) ---------------------------------------------------

    /// <summary>
    /// The owner switches the bike off: the link drops, the motors stop, the firmware forgets
    /// everything (including a wound-up controller). A bike that was balancing falls unless held.
    /// </summary>
    public void PowerOff()
    {
        lock (_gate)
        {
            _powered = false;
            _runaway = 0;
            _woundUp = false;
            _heldWheel = 0;
            _fallAt = 0;
            _estimate = null;
            _speedCounts = _steerCounts = _speedHundredths = _steerHundredths = 0;
            if (_posture != SimulatedPosture.OnSide && !_held)
            {
                _posture = SimulatedPosture.OnSide;
                _roll = SideRoll;
                _sideRoll = SideRoll;
                _lean = 0;
                _leanRate = 0;
            }
        }

        LinkDropped?.Invoke();
    }

    /// <summary>
    /// The owner switches the bike on: Bluetooth answers after <see cref="LinkReadyTime"/>, telemetry
    /// starts after <see cref="BootTime"/> with the angle filter at its 88.0 start value.
    /// </summary>
    public void PowerOn()
    {
        lock (_gate)
        {
            if (_powered)
            {
                return;
            }

            var now = _time.GetTimestamp();
            _powered = true;
            _bootUntil = now + (long)(BootTime.TotalSeconds * _time.TimestampFrequency);
            _loopRan = false;
            _linkReadyAt = now + (long)(LinkReadyTime.TotalSeconds * _time.TimestampFrequency);
            _estimate = SetPoint;
            _slowStep = 0;
            _heldWheel = 0;
        }
    }

    /// <summary>The owner stands the bike up and holds it at <paramref name="roll"/> degrees.</summary>
    public void HoldUpright(double roll = 88.3)
    {
        lock (_gate)
        {
            _held = true;
            _runaway = 0;
            _fallAt = 0;
            _posture = SimulatedPosture.Balancing;
            _roll = roll;
            _lean = roll - SetPoint;
            _leanRate = 0;
        }
    }

    /// <summary>
    /// The owner lets go. In time (the wheel still slow) the bike balances; too late and the wheel
    /// stays at full speed until the bike falls, as on the real bike.
    /// </summary>
    public void Release()
    {
        lock (_gate)
        {
            if (!_held)
            {
                return;
            }

            _held = false;
            if (!_powered || _time.GetTimestamp() < _bootUntil)
            {
                // Let go before the control loop runs: nothing holds it up.
                _transitionFrom = _roll;
                _transitionTo = SideRoll;
                _transitionT = 0;
                _transitionSeconds = 0.6;
                _transitionEnd = SimulatedPosture.OnSide;
                _falling = true;
                _posture = SimulatedPosture.Moving;
            }
            else if (Math.Abs(_heldWheel) >= WheelLimit() * 0.55)
            {
                _runaway = Math.Sign(_heldWheel);
                _woundUp = true;
                _fallAt = _time.GetTimestamp() + (long)(2.5 * _time.TimestampFrequency);
            }

            _heldWheel = 0;
        }
    }

    /// <summary>Adds a constant to the gyro reading (an unusual rest value).</summary>
    public void SetGyroOffset(int offset)
    {
        lock (_gate)
        {
            _gyroOffset = offset;
        }
    }

    /// <summary>Battery reading drop (V per cell) at full reaction-wheel speed.</summary>
    public void SetBatterySag(double volts)
    {
        lock (_gate)
        {
            _batterySag = volts;
        }
    }

    /// <summary>Falls over from balancing; the rear wheel keeps its command (as on the real bike).</summary>
    public void TipOver() => Transition(SideRoll, 0.6, SimulatedPosture.OnSide, onlyFrom: SimulatedPosture.Balancing, falling: true);

    /// <summary>The owner stands the bike up on the floor.</summary>
    public void StandUp() => Transition(SetPoint, 1.0, SimulatedPosture.Balancing, onlyFrom: SimulatedPosture.OnSide);

    /// <summary>The owner lays the bike on its side.</summary>
    public void LayOnSide() => Transition(SideRoll, 0.8, SimulatedPosture.OnSide, onlyFrom: SimulatedPosture.Balancing);

    /// <summary>Sets the posture at once (tests).</summary>
    public void SetPosture(SimulatedPosture posture, double? roll = null)
    {
        lock (_gate)
        {
            _posture = posture;
            _roll = roll ?? (posture == SimulatedPosture.Balancing ? SetPoint : SideRoll);
            _sideRoll = posture == SimulatedPosture.OnSide ? _roll : SideRoll;
            _lean = posture == SimulatedPosture.Balancing ? _roll - SetPoint : 0;
            _leanRate = 0;
        }
    }

    private void Transition(double to, double seconds, SimulatedPosture end, SimulatedPosture onlyFrom, bool falling = false)
    {
        lock (_gate)
        {
            if (_posture != onlyFrom)
            {
                return;
            }

            _runaway = 0;
            _held = false;
            _heldWheel = 0;
            _fallAt = 0;
            _transitionFrom = _roll;
            _transitionTo = to;
            _sideRoll = SideRoll;
            _transitionT = 0;
            _transitionSeconds = seconds;
            _transitionEnd = end;
            _falling = falling;
            _posture = SimulatedPosture.Moving;
        }
    }

    // ---- simulation -------------------------------------------------------------------------

    private void Step()
    {
        byte[]? fast;
        byte[]? slow;
        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }

            var dt = Period.TotalSeconds;
            var now = _time.GetTimestamp();
            StepPhysics(dt, now);
            if (!_powered || now < _bootUntil || now < _pausedUntil)
            {
                return;
            }

            fast = FastPacket();
            _loopRan = true; // the first packet goes out with the wheel still at 0
            slow = SlowPacket();
            if (now < _garbleUntil)
            {
                fast = Garble(fast);
            }
        }

        PacketProduced?.Invoke(fast);
        if (slow is not null)
        {
            PacketProduced?.Invoke(slow);
        }
    }

    private void StepPhysics(double dt, long now)
    {
        var noise = _options.Quiet ? 0.0 : 1.0;
        var duty = Math.Abs(_speedCounts * 60) / 7200.0;
        var running = duty >= StallDuty;
        var direction = Math.Sign(_speedCounts);

        switch (_posture)
        {
            case SimulatedPosture.OnSide:
                _roll = _sideRoll + (Gaussian() * (running ? 0.25 : 0.03) * noise);
                _gyro = 9 + _gyroOffset + (Gaussian() * (running ? 40 : 3) * noise);
                _wheel = 0;
                break;

            case SimulatedPosture.Moving:
                _transitionT = Math.Min(1, _transitionT + (dt / _transitionSeconds));
                var eased = _falling
                    ? _transitionT * _transitionT // falling accelerates
                    : 0.5 - (0.5 * Math.Cos(Math.PI * _transitionT));
                var previous = _roll;
                _roll = _transitionFrom + ((_transitionTo - _transitionFrom) * eased);
                _gyro = (_roll - previous) / dt * 16.4;
                _wheel = _roll is > 60 and < 120 ? Math.Clamp((int)Math.Round(-(_roll - SetPoint) * 20), -WheelLimit(), WheelLimit()) : 0;
                if (!_powered)
                {
                    _wheel = 0;
                }

                if (_transitionT >= 1)
                {
                    _posture = _transitionEnd;
                    _lean = 0;
                    _leanRate = 0;
                    if (_posture == SimulatedPosture.Balancing && _woundUp && _powered)
                    {
                        _runaway = -1; // stood up again without a restart: the false lean pins the wheel
                    }
                }

                break;

            case SimulatedPosture.Balancing when _held:
                // Held by hand. With the loop running the wheel speeds up on its own (the firmware's
                // speed feedback) and reaches full speed in about 1.5 s.
                _roll = SetPoint + _lean + (Gaussian() * 0.05 * noise);
                _gyro = 9 + _gyroOffset + (Gaussian() * 3 * noise);
                if (_powered && now >= _bootUntil && _loopRan)
                {
                    var limit = WheelLimit();
                    var sign = _lean > 0 ? -1 : 1;
                    _heldWheel = Math.Clamp(_heldWheel + (sign * HeldWheelRate * dt), -limit, limit);
                    _woundUp |= Math.Abs(_heldWheel) >= limit * 0.95;
                }

                _wheel = (int)Math.Round(_heldWheel);
                break;

            case SimulatedPosture.Balancing when !_powered:
                // Switched off while standing free: it falls.
                _transitionFrom = _roll;
                _transitionTo = SideRoll;
                _transitionT = 0;
                _transitionSeconds = 0.6;
                _transitionEnd = SimulatedPosture.OnSide;
                _falling = true;
                _posture = SimulatedPosture.Moving;
                _wheel = 0;
                break;

            case SimulatedPosture.Balancing:
                // A lightly damped oscillation around the set-point (the reaction wheel at work),
                // pushed by noise; turning while driving leans the bike into the turn.
                const double omega = 2 * Math.PI * 0.7;
                const double zeta = 0.25;
                var turnLean = running ? Math.Sign(_steerCounts) * 3.0 * duty * direction : 0;
                var acceleration = (-omega * omega * (_lean - turnLean)) - (2 * zeta * omega * _leanRate)
                    + (Gaussian() * 30 * noise);
                _leanRate += acceleration * dt;
                _lean += _leanRate * dt;
                _roll = SetPoint + _lean;
                _gyro = (_leanRate * 16.4) + 9 + (Gaussian() * 4 * noise);
                _wheel = Math.Clamp(
                    (int)Math.Round(-((_lean * 20) + (_leanRate * 2.5)) + (Gaussian() * 3 * noise)),
                    -WheelLimit(),
                    WheelLimit());
                if (_runaway != 0)
                {
                    // Held near upright while the wheel is pinned (the firmware cannot recover).
                    _lean = (-1.5 * _runaway) + (Gaussian() * 0.8 * noise);
                    _leanRate = 0;
                    _roll = SetPoint + _lean;
                    _gyro = 9 + _gyroOffset + (Gaussian() * 60 * noise);
                    _wheel = _runaway * WheelLimit();
                }

                if (Math.Abs(_lean) > 40 || (_fallAt != 0 && now >= _fallAt))
                {
                    _fallAt = 0;
                    _runaway = 0;
                    _transitionFrom = _roll;
                    _transitionTo = SideRoll;
                    _transitionT = 0;
                    _transitionSeconds = 0.6;
                    _transitionEnd = SimulatedPosture.OnSide;
                    _falling = true;
                    _posture = SimulatedPosture.Moving;
                }

                break;
        }

        var drain = 0.00004 + (running ? 0.0006 * duty : 0) + (Math.Abs(_wheel) * 0.000001);
        _battery = Math.Max(3.3, _battery - (drain * dt * noise));
    }

    private int WheelLimit() => (int)Math.Round(185 * _battery / 3.79);

    private byte[] FastPacket()
    {
        // After power-on the firmware's angle filter starts at 88.0 and closes in on the real angle.
        var shown = _roll;
        if (_estimate is { } estimate)
        {
            shown = estimate;
            var next = estimate + ((_roll - estimate) * FilterGain);
            _estimate = Math.Abs(next - _roll) < 0.05 ? null : next;
        }

        var roll = (int)Math.Round(Math.Clamp(shown, -99.99, 999.99) * 100);
        var gyro = (int)Math.Clamp(Math.Round(_gyro), -9999, 99999);
        var wheel = Math.Clamp(_wheel, -999, 9999);
        var text = "dx\0" + Pad(roll, 5) + Pad(gyro, 5) + Pad(wheel, 4);
        return Encoding.ASCII.GetBytes(text);
    }

    private byte[]? SlowPacket()
    {
        var step = _slowStep;
        _slowStep = (_slowStep + 1) % 21;
        if (step >= SlowCycle.Length)
        {
            return null;
        }

        var tag = SlowCycle[step];
        var running = Math.Abs(_speedCounts * 60) / 7200.0 >= StallDuty;
        var value = tag == BikeTelemetryTags.Battery
            ? _battery - (running ? 0.03 : 0) - (Math.Abs(_wheel) * 0.0001) - (_batterySag * Math.Abs(_wheel) / WheelLimit())
            : _pid[tag];
        return Encoding.ASCII.GetBytes(tag + CutFloat(value));
    }

    private byte[] Garble(byte[] packet)
    {
        if (_random.NextDouble() > 0.4)
        {
            return packet;
        }

        return _random.Next(3) switch
        {
            0 => packet[..Math.Min(10, packet.Length)],
            1 => Encoding.ASCII.GetBytes("dx\0" + "12a45" + "0x0x0" + "zz99"),
            _ => [.. Enumerable.Range(0, 17).Select(_ => (byte)_random.Next(0x21, 0x7F))],
        };
    }

    /// <summary>printf("%0Nd"): zero padded to N characters, the sign counting as one.</summary>
    public static string Pad(int value, int width)
    {
        var digits = Math.Abs((long)value).ToString(CultureInfo.InvariantCulture);
        return value < 0 ? "-" + digits.PadLeft(width - 1, '0') : digits.PadLeft(width, '0');
    }

    /// <summary>printf("%f") cut to 5 characters, as the firmware sends slow values.</summary>
    public static string CutFloat(double value)
    {
        var text = value.ToString("F6", CultureInfo.InvariantCulture);
        return text.Length > 5 ? text[..5] : text.PadRight(5, '0');
    }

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
