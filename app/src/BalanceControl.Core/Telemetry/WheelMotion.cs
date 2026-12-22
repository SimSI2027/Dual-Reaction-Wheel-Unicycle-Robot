using BalanceControl.Core.Recording;

namespace BalanceControl.Core.Telemetry;

/// <summary>Three numbers, one for each wheel: reaction wheel A, reaction wheel B, the drive wheel.</summary>
public readonly record struct PerWheel(double A, double B, double Drive)
{
    public double this[int wheel] => wheel switch
    {
        0 => A,
        1 => B,
        _ => Drive,
    };
}

/// <summary>
/// What the wheels did up to one moment, as the robot's data says it: nothing here is guessed.
/// <see cref="Speed"/> is in the status line's units. <see cref="Turns"/> is how far each wheel has turned since the feed began,
/// the sum of every reading times the time it stood for. <see cref="Push"/> is the motor's share of its full push, −1 to 1, in the
/// direction of a positive reading: its command when the fast data carries one (<see cref="Commanded"/>), otherwise how fast the
/// speed changed between two status lines.
/// </summary>
public sealed record WheelMoment(long At, bool Fast, double Interval, PerWheel Speed, PerWheel Turns, PerWheel Push, bool Commanded, double? Pitch)
{
    /// <summary>A picture may go on at these speeds for this long after <see cref="At"/>; then it has no data and the wheels stand.</summary>
    public double Hold => Fast ? Math.Max(0.1, 2.5 * Interval) : Math.Max(0.45, 2.5 * Interval);

    /// <summary>Where each wheel is taken to be this long after <see cref="At"/>, in turns: on at its last speed, and no further than <see cref="Hold"/>.</summary>
    public PerWheel TurnsAfter(double seconds)
    {
        var on = Math.Clamp(seconds, 0, Hold);
        return new(
            Turns.A + (Speed.A * RunTrack.ReactionTurnsPerUnit * on),
            Turns.B + (Speed.B * RunTrack.ReactionTurnsPerUnit * on),
            Turns.Drive + (Speed.Drive * RunTrack.DriveTurnsPerUnit * on));
    }

    /// <summary>The speeds a picture shows this long after <see cref="At"/>: the last ones while the data is fresh, then nothing.</summary>
    public PerWheel SpeedAfter(double seconds) => seconds <= Hold ? Speed : default;
}

/// <summary>
/// Feeds the wheel drawing. It listens to what the telemetry decodes: the fast data when the robot sends it (50 or 25 times a second,
/// with the motors' commands), the status lines otherwise (about 5 a second). From either it keeps how fast each wheel turns, how far
/// it has turned and how hard its motor pushes, and hands the drawing one finished <see cref="WheelMoment"/> at a time, without a lock.
/// It only reads; it has no link and no way to send.
/// </summary>
public sealed class WheelMotion(TimeProvider time)
{
    /// <summary>A reaction wheel's command at its full push (the firmware's limit, HW-4), and the drive wheel's (HW-5).</summary>
    public const double FlywheelCommandFull = 3500;
    public const double DriveCommandFull = 6000;

    /// <summary>Without commands: a reaction wheel that gains this many units a second pushes fully (as <see cref="AxesMonitor.FullPush"/>).</summary>
    public const double FullPush = AxesMonitor.FullPush;

    /// <summary>The drive wheel's readings are smaller: 12 is its usual speed, reached in about a fifth of a second.</summary>
    public const double DriveFullPush = 60;

    /// <summary>While fast data came within this time, the status lines add nothing: the frames carry the same wheels, finer.</summary>
    public static readonly TimeSpan FastDataFor = TimeSpan.FromMilliseconds(300);

    /// <summary>After a pause this long between two status lines nothing is known of the time between them.</summary>
    public static readonly TimeSpan LongestStep = TimeSpan.FromSeconds(1);

    private static readonly double UsualLine = 0.2;

    private readonly object _gate = new();
    private WheelMoment? _now;
    private long? _fastAt;
    private long? _lineAt;
    private long? _pushAt;
    private PerWheel _pushFrom;
    private PerWheel _push;
    private PerWheel _turns;
    private PerWheel _speed;
    private double _lineEvery = UsualLine;
    private double _zeroPitch;

    /// <summary>The latest moment; null before the first reading and after <see cref="Forget"/>.</summary>
    public WheelMoment? Now => Volatile.Read(ref _now);

    /// <summary>The front-to-back reading at which the robot stands at its balance point: the drawing leans by the difference.</summary>
    public double ZeroPitch
    {
        get => Volatile.Read(ref _zeroPitch);
        set => Volatile.Write(ref _zeroPitch, value);
    }

    /// <summary>Seconds since <paramref name="moment"/> arrived.</summary>
    public double Since(WheelMoment moment) => time.GetElapsedTime(moment.At).TotalSeconds;

    /// <summary>A new connection, or another robot: the wheels start again from where they stand.</summary>
    public void Forget()
    {
        lock (_gate)
        {
            _fastAt = _lineAt = _pushAt = null;
            _push = _turns = _speed = default;
            _lineEvery = UsualLine;
            Volatile.Write(ref _now, null);
        }
    }

    /// <summary>One decoded packet, on the thread that decoded it. Anything but a status line of a robot with two reaction wheels or a frame of fast data is ignored.</summary>
    public void Feed(TelemetryPacket packet)
    {
        switch (packet)
        {
            case FastDataFrame frame:
                Frame(frame);
                break;
            case FastPacket { WheelB: { } b } line:
                Line(line, b);
                break;
        }
    }

    private void Frame(FastDataFrame frame)
    {
        lock (_gate)
        {
            var now = time.GetTimestamp();
            var every = frame.Every * 0.005;
            var stood = every * (1 + Math.Max(0, frame.Lost)); // a lost frame's way is taken at this frame's speed
            _speed = new(frame.FlyA, frame.FlyB, frame.Drive);
            Turn(_speed, stood);
            _push = new(
                Math.Clamp(frame.PwmA / FlywheelCommandFull, -1, 1),
                Math.Clamp(frame.PwmB / FlywheelCommandFull, -1, 1),
                Math.Clamp(-frame.PwmC / DriveCommandFull, -1, 1)); // a positive drive command makes the reading fall (HW-5)
            _fastAt = now;
            _lineAt = _pushAt = null;
            Volatile.Write(ref _now, new WheelMoment(now, Fast: true, every, _speed, _turns, _push, Commanded: true, frame.Pitch));
        }
    }

    private void Line(FastPacket line, int wheelB)
    {
        lock (_gate)
        {
            var now = time.GetTimestamp();
            if (_fastAt is { } fast && time.GetElapsedTime(fast, now) < FastDataFor)
            {
                return;
            }

            var speed = new PerWheel(line.Wheel, wheelB, line.Gyro);
            if (_fastAt is not null)
            {
                _fastAt = null; // the fast data ended: the push starts again from the lines
                _push = default;
            }

            if (_lineAt is { } before && time.GetElapsedTime(before, now) is var step && step <= LongestStep)
            {
                // The way since the line before is that line's speed: what the drawing went on at meanwhile, so nothing jumps.
                Turn(_speed, step.TotalSeconds);
                _lineEvery += (Math.Clamp(step.TotalSeconds, 0.05, 1) - _lineEvery) * 0.2;
            }

            if (_pushAt is { } from && time.GetElapsedTime(from, now) is var since && since <= LongestStep)
            {
                if (since >= AxesMonitor.ShortestStep)
                {
                    var blend = 1 - Math.Exp(-since.TotalSeconds / AxesMonitor.PushEase);
                    double Eased(double was, double change, double full) => was + ((Math.Clamp(change / since.TotalSeconds / full, -1, 1) - was) * blend);
                    _push = new(
                        Eased(_push.A, speed.A - _pushFrom.A, FullPush),
                        Eased(_push.B, speed.B - _pushFrom.B, FullPush),
                        Eased(_push.Drive, speed.Drive - _pushFrom.Drive, DriveFullPush));
                    (_pushAt, _pushFrom) = (now, speed);
                }
            }
            else
            {
                _push = default;
                (_pushAt, _pushFrom) = (now, speed);
            }

            _speed = speed;
            _lineAt = now;
            Volatile.Write(ref _now, new WheelMoment(now, Fast: false, _lineEvery, _speed, _turns, _push, Commanded: false, line.Pitch));
        }
    }

    private void Turn(PerWheel speed, double seconds) => _turns = new(
        _turns.A + (speed.A * RunTrack.ReactionTurnsPerUnit * seconds),
        _turns.B + (speed.B * RunTrack.ReactionTurnsPerUnit * seconds),
        _turns.Drive + (speed.Drive * RunTrack.DriveTurnsPerUnit * seconds));
}

/// <summary>
/// One drawn wheel between two pieces of data: it follows where the data says the wheel is, so the picture never runs ahead of the robot
/// or away from it, and it does so smoothly, so sixty pictures a second show one even turn where the data comes five or fifty times.
/// </summary>
public sealed class WheelGlide
{
    private const double Settled = 0.0005;

    /// <summary>Where the wheel is drawn, in turns since the feed began; not cut at one turn.</summary>
    public double Turns { get; private set; }

    /// <summary>How fast it is drawn turning, in turns a second, with its sign.</summary>
    public double Rate { get; private set; }

    /// <summary>The speed it is shown at, in the status line's units, eased the same way.</summary>
    public double Speed { get; private set; }

    /// <summary>False once it stands where the data has it: the drawing's clock may stop.</summary>
    public bool Moving { get; private set; }

    /// <summary>One picture later: towards <paramref name="turns"/> and <paramref name="speed"/> with the time constant <paramref name="ease"/>.</summary>
    public void Follow(double turns, double speed, double seconds, double ease)
    {
        if (seconds <= 0)
        {
            return;
        }

        var blend = 1 - Math.Exp(-seconds / ease);
        var step = (turns - Turns) * blend;
        Turns += step;
        Rate = step / seconds;
        Speed += (speed - Speed) * blend;
        if (Math.Abs(speed - Speed) < 0.01)
        {
            Speed = speed;
        }

        Moving = Math.Abs(turns - Turns) > Settled || Math.Abs(Speed) > 0.01 || Math.Abs(speed) > 0.01;
    }

    /// <summary>At once where the data has it, standing: the first picture, and reduced motion.</summary>
    public void Jump(double turns, double speed)
    {
        (Turns, Rate, Speed, Moving) = (turns, 0, speed, false);
    }
}
