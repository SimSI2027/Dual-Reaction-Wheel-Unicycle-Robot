using System.Globalization;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The score of a run (the owner's order F24, 2026-12-29: "orders done right out of 100 (reacts at once, right distance or angle, no fall)").
/// An order is a drive by distance or a turn by angle that reached the robot. It is done right if
/// <list type="bullet">
/// <item>it reacts at once: within <see cref="AtOnce"/> of its frame the wheel rolls at 0.08 m/s the way it was told, or the body has turned by 3°. (The robot's own
/// share is a tenth of a second; the rest is the link's and the readings'.)</item>
/// <item>it ends where it was told: within 6 cm of the distance or 6° of the angle. One that the next order cut off is judged by its start alone, and so is a drive in
/// which an arc was made;</item>
/// <item>the robot does not fall or stop in it.</item>
/// </list>
/// The robot itself says how far a drive rolled (note 9); the turn is read from the heading of the fast data. Without the fast data nothing is judged.
/// The same rules judge the simulated runs (<c>algorithm/live/day.py</c>), so that the two can be laid side by side.
/// </summary>
public sealed class OrderScore
{
    /// <summary>Seconds.</summary>
    public const double AtOnce = 1.0;

    public const double MovesAt = 0.08; // m/s
    public const double TurnsAt = 3.0; // °
    public const double OffWay = 0.06; // m
    public const double OffAngle = 6.0; // °

    /// <summary>Seconds after the order before a word about a drive is taken for this one's; and how long after its end that word is waited for.</summary>
    private const double RolledFrom = 0.6;
    private const double SaysWithin = 1.0;

    private readonly List<string> _wrong = [];
    private readonly List<Order> _open = [];

    /// <summary>Orders judged so far.</summary>
    public int Asked { get; private set; }

    public int Right { get; private set; }

    /// <summary>What was wrong, an order a line.</summary>
    public IReadOnlyList<string> Wrong => _wrong;

    /// <summary>Out of 100; null before the first order was judged.</summary>
    public int? OutOf100 => Asked == 0 ? null : (int)Math.Round(100.0 * Right / Asked, MidpointRounding.AwayFromZero);

    /// <summary>An order went out: metres or degrees, signed. The one before it that is still under way is cut off, but an arc leaves its drive as it is.</summary>
    public void Ordered(bool turn, double amount, double at, double heading)
    {
        if (_open.Find(o => !o.Turn) is { } drive && turn && !drive.Over)
        {
            drive.HasArc = true;
            foreach (var before in _open.Where(o => o.Turn).ToList())
            {
                Judge(before, at, before.EndedOff);
            }

            _open.Add(new Order(turn, amount, at, heading) { IsArc = true });
            return;
        }

        foreach (var before in _open.ToList())
        {
            Judge(before, at, before.EndedOff);
        }

        _open.Add(new Order(turn, amount, at, heading));
    }

    /// <summary>The robot said that a drive by distance ended as it was ordered, and how far it rolled, in metres.</summary>
    public void Rolled(double way, double at)
    {
        if (_open.Find(o => !o.Turn && at > o.At + RolledFrom) is { } drive)
        {
            Judge(drive, at, Math.Abs(way - drive.Amount));
        }
    }

    /// <summary>A reading: the speed in m/s, the heading in degrees, and what the robot says it is about.</summary>
    public void Look(double at, double speed, double heading, bool drives, bool turns)
    {
        foreach (var order in _open.ToList())
        {
            var sign = Math.Sign(order.Amount);
            if (order.Moved is null && at > order.At && (order.Turn ? sign * (heading - order.Heading) >= TurnsAt : sign * speed >= MovesAt))
            {
                order.Moved = at - order.At;
            }

            var under = order.Turn ? turns : drives;
            order.Began |= under && at > order.At + 0.05;
            if (order.Began && !under && order.Turn)
            {
                // What an arc's wheels could not pay for is made on the spot once its drive is over: it is judged where the robot stands then, if no newer order comes first.
                var off = Math.Abs(heading - order.Heading - order.Amount);
                if (order.IsArc && drives)
                {
                    order.EndedOff ??= off;
                }
                else
                {
                    Judge(order, at, off);
                }
            }
            else if (order.Began && !under)
            {
                order.OverAt ??= at;
                if (at > order.OverAt + SaysWithin)
                {
                    Judge(order, at, order.HasArc ? null : double.PositiveInfinity); // it says so when a drive ended as ordered: this one did not
                }
            }
        }
    }

    /// <summary>The run is over. <paramref name="whole"/>: it was ended as planned; otherwise what was under way is an order in which it fell or stopped.</summary>
    public void End(double at, bool whole)
    {
        foreach (var order in _open.ToList())
        {
            if (whole)
            {
                Judge(order, at, order.EndedOff);
            }
            else
            {
                Close(order, "it fell or stopped");
            }
        }
    }

    private void Judge(Order order, double at, double? off)
    {
        if (order.Moved is null && off is null && at - order.At < AtOnce)
        {
            _open.Remove(order); // cut off before its second was over: it says nothing
            return;
        }

        var late = order.Moved is not { } moved ? "it never moved" : moved > AtOnce ? string.Create(CultureInfo.InvariantCulture, $"it moved after {moved:0.0} s") : null;
        var missed = off is { } by && !order.HasArc && by > (order.Turn ? OffAngle : OffWay)
            ? double.IsInfinity(by) ? "it did not end as ordered" : string.Create(CultureInfo.InvariantCulture, $"it ended {(order.Turn ? by : by * 100):0} {(order.Turn ? "degrees" : "cm")} off") : null;
        Close(order, late is null ? missed : missed is null ? late : $"{late}, {missed}");
    }

    private void Close(Order order, string? why)
    {
        _open.Remove(order);
        Asked++;
        if (why is null)
        {
            Right++;
            return;
        }

        _wrong.Add(string.Create(CultureInfo.InvariantCulture, $"{(order.Turn ? $"{order.Amount:0} degrees" : $"{order.Amount * 100:0} cm")}: {why}"));
    }

    private sealed class Order(bool turn, double amount, double at, double heading)
    {
        public bool Turn { get; } = turn;

        public double Amount { get; } = amount;

        public double At { get; } = at;

        public double Heading { get; } = heading;

        public double? Moved { get; set; }

        public bool Began { get; set; }

        public double? OverAt { get; set; }

        public bool Over => OverAt is not null;

        public bool HasArc { get; set; }

        /// <summary>A turn that was ordered as the robot rolled.</summary>
        public bool IsArc { get; init; }

        /// <summary>How far off an arc was when it first ended, in degrees.</summary>
        public double? EndedOff { get; set; }
    }
}
