using System.Globalization;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>
/// How much more, or less, the robot's direction turns than its gyro reads: to the left and to the right, in steps of 1/4000 (firmware-spec PR-26,
/// open firmware 2.9.3 on). It comes from a calibration at a wall and from nowhere else.
/// </summary>
public readonly record struct GyroScale(int Left, int Right)
{
    public const int StepsPerOne = 4000;

    /// <summary>What a signed byte holds, but for -128, which the firmware refuses.</summary>
    public const int Most = 127;

    public bool Allowed => Math.Abs(Left) <= Most && Math.Abs(Right) <= Most;

    /// <summary>In per cent.</summary>
    public static double Percent(int steps) => steps * 100.0 / StepsPerOne;

    /// <summary>"+1.4 %, +1.4 %": to the left, to the right.</summary>
    public string Text => string.Create(CultureInfo.CurrentCulture, $"{Percent(Left):+0.0;-0.0;0.0} %, {Percent(Right):+0.0;-0.0;0.0} %");

    /// <summary>The farther side's difference from another scale, in per cent.</summary>
    public double Apart(GyroScale other) => Percent(Math.Max(Math.Abs(Left - other.Left), Math.Abs(Right - other.Right)));

    /// <summary>For the ear: what the gyro reads when this puts it right.</summary>
    public string Spoken
    {
        get
        {
            return Math.Abs(Left - Right) < 2 ? $"The gyro reads {Side(Left)}." : $"To the left the gyro reads {Side(Left)}, to the right {Side(Right)}.";

            static string Side(int steps) => Math.Abs(Percent(steps)) < 0.05
                ? "right"
                : string.Create(CultureInfo.InvariantCulture, $"{Math.Abs(Percent(steps)):0.0} per cent too {(steps > 0 ? "little" : "much")}");
        }
    }
}

/// <summary>What a calibration measured, for the log and for the tools (docs/firmware/APP-CHANGES.md, row 21).</summary>
/// <param name="Scale">What the robot is told.</param>
/// <param name="Left">Degrees the robot's own direction changed in three turns to the left, less its creep; the truth is 1080.</param>
/// <param name="Right">The same to the right, negative.</param>
/// <param name="Creep">Degrees a second that its direction creeps while it stands.</param>
/// <param name="InForce">The scale it was measured with.</param>
/// <param name="Averaged">Both sides were told their mean: they differed by no more than <see cref="GyroCalibration.SidesApart"/>.</param>
public sealed record GyroResult(GyroScale Scale, double Left, double Right, double Creep, GyroScale InForce, bool Averaged)
{
    public string Detail => string.Create(CultureInfo.InvariantCulture,
        $"left {Left:0.00} degrees, right {Right:0.00} degrees, creep {Creep:0.0000} degrees a second, measured with {InForce.Left} {InForce.Right}, told {Scale.Left} {Scale.Right} of 4000{(Averaged ? ", the mean of both sides" : ", each side its own")}");
}

/// <summary>
/// The gyro's calibration at a wall (the owner's order F17, 2026-12-27). Motors off: the owner holds the robot upright with one side flat against a
/// wall, turns it three full turns to the left and sets it flat again, then three to the right. The wall says the truth is 1080° each time; the
/// change of the robot's own direction says what its gyro made of it.
/// <para>It only listens: it is fed the fast data and hands back what is to be said. It has no way to send anything.</para>
/// </summary>
public sealed class GyroCalibration(GyroScale inForce, double zeroRoll, double zeroPitch)
{
    /// <summary>Three whole turns.</summary>
    public const double Truth = 1080;

    /// <summary>It stands when its direction stayed within this band, in degrees, for <see cref="StillFor"/> seconds.</summary>
    public const double StillWithin = 0.2;

    public const double StillFor = 1.5;

    /// <summary>A stand with the wrong number of turns is judged only after this long: he may be taking a new grip.</summary>
    public const double WrongFor = 4;

    /// <summary>A half counts when its turn is within this part of three whole turns.</summary>
    public const double TurnsWithin = 0.05;

    /// <summary>Degrees from upright, either way.</summary>
    public const double UprightWithin = 10;

    /// <summary>The longest a half may take, in seconds.</summary>
    public const double HalfMost = 60;

    /// <summary>Sides that differ by more than this, in per cent, are told each their own; otherwise both are told the mean.</summary>
    public const double SidesApart = 0.3;

    /// <summary>A result beyond this, in per cent, is not believed.</summary>
    public const double ResultMost = 3;

    /// <summary>Two calibrations of one day agree within this, in per cent.</summary>
    public const double Agrees = 0.2;

    /// <summary>A half refused this often ends the calibration.</summary>
    public const int RefusalsMost = 3;

    public const string AtTheWall = "Hold it upright, one side flat against the wall.";
    public const string ToTheLeft = "Start: three full turns to the left, then flat against the wall again.";
    public const string ToTheRight = "And three to the right, then flat against the wall again.";

    private enum Stage
    {
        Wall,
        Left,
        Right,
        Over,
    }

    private sealed record Stand(double At, double Heading, double Creep);

    private readonly List<(double At, double Heading)> _still = [];
    private readonly List<double> _creeps = [];
    private Stage _stage = Stage.Wall;
    private Stage _next = Stage.Left; // the half that follows the wall
    private Stand? _from;
    private bool _moved; // he has left the stand the half began in
    private bool _tilted;
    private int _refusals;
    private int? _tick;
    private double? _left;
    private double _leftSeconds;
    private double _rightSeconds;

    /// <summary>What it found; null until it is over, and when it was given up.</summary>
    public GyroResult? Result { get; private set; }

    /// <summary>Why it was given up; null otherwise.</summary>
    public string? Failed { get; private set; }

    public bool Over => _stage == Stage.Over;

    /// <summary>He turns it now: nothing is said into that.</summary>
    public bool Turning => _stage is Stage.Left or Stage.Right && _moved;

    /// <summary>Where it is, for the screen.</summary>
    public string Text => _stage switch
    {
        Stage.Wall => $"Calibration of the gyro: {char.ToLowerInvariant(AtTheWall[0])}{AtTheWall[1..]}",
        Stage.Left => "Calibration of the gyro: three full turns to the left, then flat against the wall.",
        Stage.Right => "Calibration of the gyro: three full turns to the right, then flat against the wall.",
        _ => Failed ?? "Calibration of the gyro: done.",
    };

    /// <summary>What is waited for, said again when nothing happens.</summary>
    public string Again => _stage switch
    {
        Stage.Left => ToTheLeft,
        Stage.Right => ToTheRight,
        _ => AtTheWall,
    };

    /// <summary>One data frame of the fast data. Returns what is to be said now, or null.</summary>
    public string? Take(FastDataFrame frame)
    {
        ArgumentNullException.ThrowIfNull(frame);
        if (Over || frame.Tick is not { } tick || frame.Heading is not { } heading || tick == _tick)
        {
            return null;
        }

        if (tick < _tick)
        {
            BeginAnew(); // it was switched off and on: nothing measured before still counts
        }

        _tick = tick;
        var at = tick * 0.005;
        var upright = Math.Abs(frame.Roll - zeroRoll) <= UprightWithin && Math.Abs(frame.Pitch - zeroPitch) <= UprightWithin;
        return _stage == Stage.Wall ? AtWall(at, heading, upright) : Turned(at, heading, upright);
    }

    private void BeginAnew()
    {
        _still.Clear();
        _creeps.Clear();
        (_stage, _next, _from, _left) = (Stage.Wall, Stage.Left, null, null);
    }

    private string? AtWall(double at, double heading, bool upright)
    {
        if (!upright)
        {
            _still.Clear();
            return null;
        }

        if (!Stands(at, heading, StillFor))
        {
            return null;
        }

        (_stage, _from, _moved, _tilted) = (_next, Standing(), false, false);
        return _stage == Stage.Left ? ToTheLeft : ToTheRight;
    }

    private string? Turned(double at, double heading, bool upright)
    {
        var from = _from!;
        if (!_moved)
        {
            // Until he moves off, the stand goes on: the longer it lasted, the better its creep is known.
            if (Math.Abs(heading - from.Heading) <= StillWithin && upright)
            {
                _still.Add((at, heading));
                _from = Standing();
                return at - from.At > HalfMost ? Refused("Nothing moved.") : null;
            }

            _moved = true;
            _creeps.Add(from.Creep);
            _still.Clear();
        }

        _tilted |= !upright;
        if (at - from.At > HalfMost)
        {
            return Refused("That took longer than a minute.");
        }

        if (!Stands(at, heading, StillFor))
        {
            return null;
        }

        var turned = heading - from.Heading;
        var right = _stage == Stage.Right;
        if (Math.Abs(turned) < 90)
        {
            return null; // he has only just begun
        }

        if (Math.Abs(turned - (right ? -Truth : Truth)) > Truth * TurnsWithin)
        {
            if (_still[^1].At - _still[0].At < WrongFor)
            {
                return null;
            }

            var turns = Math.Round(Math.Abs(turned) / 360, 1);
            return Refused(turned > 0 == right
                ? $"That was to the {(right ? "left" : "right")}."
                : string.Create(CultureInfo.InvariantCulture, $"That was {turns:0.#} turns, not three."));
        }

        if (_tilted)
        {
            return Refused("It leaned more than ten degrees.");
        }

        var to = Standing();
        if (!right)
        {
            (_left, _leftSeconds) = (turned, to.At - from.At);
            (_stage, _from, _moved, _refusals) = (Stage.Right, to, false, 0);
            return ToTheRight;
        }

        _creeps.Add(to.Creep);
        _rightSeconds = to.At - from.At;
        return Finish(_left!.Value, turned);
    }

    private string Refused(string why)
    {
        _still.Clear();
        if (++_refusals >= RefusalsMost)
        {
            return GiveUp($"{why} It was asked for {RefusalsMost} times.");
        }

        // The half is made again from a new stand; a left half that was good stays.
        (_next, _stage, _from) = (_stage, Stage.Wall, null);
        return $"{why} Again. {AtTheWall}";
    }

    /// <summary>Ends it without a result.</summary>
    public string GiveUp(string why)
    {
        _stage = Stage.Over;
        Failed = $"The gyro is not calibrated: {char.ToLowerInvariant(why[0])}{why[1..]}";
        return Failed;
    }

    private string Finish(double left, double right)
    {
        var creep = _creeps.Average();
        var (l, r) = (left - (creep * _leftSeconds), right - (creep * _rightSeconds));
        double New(int steps, double turned) => ((1 + ((double)steps / GyroScale.StepsPerOne)) * Truth / Math.Abs(turned)) - 1;
        var (a, b) = (New(inForce.Left, l), New(inForce.Right, r));
        var averaged = Math.Abs(a - b) * 100 <= SidesApart;
        if (averaged)
        {
            a = b = (a + b) / 2;
        }

        if (Math.Max(Math.Abs(a), Math.Abs(b)) * 100 > ResultMost)
        {
            return GiveUp(string.Create(CultureInfo.InvariantCulture, $"It would be {a * 100:+0.0;-0.0} and {b * 100:+0.0;-0.0} per cent, and more than {ResultMost:0} is not believed."));
        }

        static int Steps(double part) => (int)Math.Round(part * GyroScale.StepsPerOne, MidpointRounding.AwayFromZero);
        Result = new GyroResult(new GyroScale(Steps(a), Steps(b)), l, r, creep, inForce, averaged);
        _stage = Stage.Over;
        return $"Done. {Result.Scale.Spoken}";
    }

    /// <summary>Adds a sample; true once the direction has stayed within the band for so long.</summary>
    private bool Stands(double at, double heading, double seconds)
    {
        _still.Add((at, heading));
        while (_still.Max(s => s.Heading) - _still.Min(s => s.Heading) > StillWithin)
        {
            _still.RemoveAt(0);
        }

        return _still[^1].At - _still[0].At >= seconds;
    }

    /// <summary>The stand as a line through its samples: where it was in the middle of its time, and how fast it crept.</summary>
    private Stand Standing()
    {
        var (at, heading) = (_still.Average(s => s.At), _still.Average(s => s.Heading));
        var spread = _still.Sum(s => (s.At - at) * (s.At - at));
        return new Stand(at, heading, spread > 0 ? _still.Sum(s => (s.At - at) * (s.Heading - heading)) / spread : 0);
    }
}
