using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Link;

namespace BalanceControl.Core.Safety;

/// <summary>A side of the safe zone, as the robot sees it from home: ahead, behind, to its left, to its right.</summary>
public enum ZoneSide
{
    Ahead,
    Behind,
    Left,
    Right,
}

/// <summary>
/// The safe zone (the owner's order F32 and its change, 2027-01-01: "THE ROBOT MAPS ITS OWN SAFE ZONE; I do not teach it with the keyboard"): the rectangle the
/// wheel may stand in, in centimetres from home (the rear centre, where the owner puts the robot), in the robot's own frame there. It is what the firmware's
/// fence is told (command 6C, in steps of 5 cm), what the safe zone run walks the edge of, and what every block of a flight is fitted into.
/// <list type="bullet">
/// <item>It begins as what the day's blocks need, inside the owner's landing (3.65 by 1.30 m, cardboard on both sides: 315 cm ahead of home, 45 behind,
/// 60 to either side).</item>
/// <item>"Too close" (one large key, the word "close", or a touch the robot felt) pulls a side in by 10 cm, for good.</item>
/// <item>A zone that was walked without a press is confirmed; it is kept with the robot and used every day ("the space never changes").</item>
/// </list>
/// </summary>
public sealed record SafeZone(int Ahead, int Behind, int Left, int Right)
{
    /// <summary>The owner's landing as the fence has been told it since flight 13: 3.65 by 1.30 m, home half a metre in front of the wall behind, 5 cm off for cardboard.</summary>
    public static SafeZone Landing { get; } = new(315, 45, 60, 60);

    /// <summary>"Pulls that side in by 10 cm, for good."</summary>
    public const int PullCm = 10;

    /// <summary>The least a side may become: a zone smaller than this holds no block, and the firmware's fence takes nothing nearer (command 6C: 20 steps ahead, 4 elsewhere).</summary>
    public const int AheadLeast = 100, BehindLeast = 20, SideLeast = 25;

    /// <summary>
    /// The safe zone run walks so far inside the zone's sides, and so far inside its far side, towards the stairs (algorithm/live/walk.py: nearer, the drift of
    /// its own gyro touches a cardboard on a third of the simulated robots, and the firmware's fence ends the walk at the far corners).
    /// </summary>
    public const int WalkInset = 25, FarInset = 40;

    /// <summary>The last cm before the far line are driven slowest, and the long sides end so far short of it: "the far side is approached slowest and last".</summary>
    public const int FarShort = 40;

    /// <summary>
    /// While it walks, the fence's two sides are told so much wider than the zone: the fence's own doubt of the heading (4° and more) is what the walk settles, and
    /// at the far end it is wider than the room beside the line. The far side is never told wider: the stairs are there.
    /// </summary>
    public const int WalkWider = 60;

    /// <summary>The sprint's dial (counts a tick) of the walk and of its far side: 0.2 and 0.16 m/s.</summary>
    public const int WalkSpeed = 15, FarSpeed = 12;

    /// <summary>
    /// Half the robot's own width, for the space it says it needs. The clean room has no drawing of the robot: 5 cm is what the owner's own fence counts on
    /// (F29: the wheel may come to 60 cm from the middle, with cardboard at 65). The zone's sides are where the wheel may be; the space is that much wider.
    /// </summary>
    public const int HalfWidth = 5;

    /// <summary>It was walked to its end without a press.</summary>
    public bool Confirmed { get; init; }

    public int Of(ZoneSide side) => side switch { ZoneSide.Ahead => Ahead, ZoneSide.Behind => Behind, ZoneSide.Left => Left, _ => Right };

    /// <summary>The same zone with one side pulled in by <see cref="PullCm"/>, no further than the least; no longer confirmed.</summary>
    public SafeZone Pulled(ZoneSide side) => side switch
    {
        ZoneSide.Ahead => this with { Ahead = Math.Max(AheadLeast, Ahead - PullCm), Confirmed = false },
        ZoneSide.Behind => this with { Behind = Math.Max(BehindLeast, Behind - PullCm), Confirmed = false },
        ZoneSide.Left => this with { Left = Math.Max(SideLeast, Left - PullCm), Confirmed = false },
        _ => this with { Right = Math.Max(SideLeast, Right - PullCm), Confirmed = false },
    };

    /// <summary>No side further out than the other zone's.</summary>
    public SafeZone Within(SafeZone other) =>
        this with { Ahead = Math.Min(Ahead, other.Ahead), Behind = Math.Min(Behind, other.Behind), Left = Math.Min(Left, other.Left), Right = Math.Min(Right, other.Right) };

    /// <summary>What command 6C tells the fence for this side: steps of 5 cm, rounded inwards.</summary>
    public int Dial(ZoneSide side) => Of(side) / 5;

    /// <summary>cm its middle line lies to the left of home: a figure that needs both sides alike is centred there.</summary>
    public double Middle => (Left - Right) / 2.0;

    /// <summary>The space in metres, with the robot's own width: "2.6 by 1.1 metres".</summary>
    public string Words => string.Create(CultureInfo.InvariantCulture, $"{(Ahead + Behind + (2 * HalfWidth)) / 100.0:0.0} by {(Left + Right + (2 * HalfWidth)) / 100.0:0.0} metres");

    public string Sides => string.Create(CultureInfo.InvariantCulture, $"{Ahead} cm ahead, {Behind} behind, {Left} left, {Right} right");

    /// <summary>
    /// The legs of the safe zone run (algorithm/live/walk.py walks the same): first a small rectangle, to the right and round to the left; then the full one, up the
    /// left side, across and back down the right side, and last, slowest, the far side. Each leg ends on a line of the zone as it is then: a side that was pulled
    /// in moves the legs that follow.
    /// </summary>
    public static IReadOnlyList<WalkLeg> Legs { get; } =
    [
        new("The small rectangle. To the right.", -90, z => (0, -(z.Right - WalkInset) / 2.0), -90, ZoneSide.Right, Small: true),
        new("Ahead.", 90, z => (z.SmallAhead, -(z.Right - WalkInset) / 2.0), 0, ZoneSide.Ahead, Small: true),
        new("To the left.", 90, z => (z.SmallAhead, (z.Left - WalkInset) / 2.0), 90, ZoneSide.Left, Small: true),
        new("Back.", 90, z => (0, (z.Left - WalkInset) / 2.0), 180, ZoneSide.Left, Small: true),
        new("To the middle.", 90, z => (0, 0), -90, ZoneSide.Behind, Small: true, TurnAfter: 90, AskAfter: true),
        new("The full rectangle. To the left side.", 90, z => (0, z.Left - WalkInset), 90, ZoneSide.Left),
        new("Along the left side.", -90, z => (z.Ahead - FarInset - FarShort, z.Left - WalkInset), 0, ZoneSide.Left),
        new("Across to the right side.", -90, z => (z.Ahead - FarInset - FarShort, -(z.Right - WalkInset)), -90, ZoneSide.Right),
        new("Back along the right side.", -90, z => (0, -(z.Right - WalkInset)), 180, ZoneSide.Right),
        new("The near side.", -90, z => (0, 0), 90, ZoneSide.Behind, TurnAfter: -90, AskAfter: true),
        new("Up the middle.", 0, z => (z.Ahead - FarInset - FarShort, 0), 0, ZoneSide.Ahead),
        new("The far side, slowly.", 0, z => (z.Ahead - FarInset, 0), 0, ZoneSide.Ahead, Slow: true),
        new("Along the far side, to the left.", 90, z => (z.Ahead - FarInset, z.Left - WalkInset), 90, ZoneSide.Ahead, Slow: true),
        new("Along the far side, to the right.", 0, z => (z.Ahead - FarInset, -(z.Right - WalkInset)), 90, ZoneSide.Ahead, Slow: true),
        new("To its middle.", 0, z => (z.Ahead - FarInset, 0), 90, ZoneSide.Ahead, Slow: true, TurnAfter: -90),
    ];

    /// <summary>How far ahead the small rectangle goes.</summary>
    public double SmallAhead => Math.Min(100.0, (Ahead - FarInset) / 3.0);

    public static string Name(ZoneSide side) => side switch { ZoneSide.Ahead => "the far side", ZoneSide.Behind => "the near side", ZoneSide.Left => "the left side", _ => "the right side" };
}

/// <summary>
/// One leg of the safe zone run: what the app says as it begins, the turn before it (degrees, positive = left), where it ends (cm ahead of home and to its
/// left, by the zone), the direction the robot faces on it (degrees from home's; it may drive it backwards), the side that "too close" pulls in on it.
/// </summary>
/// <param name="AskAfter">The leg ends at home: after it the question "Am I home and straight?", before the robot goes further out (its gyro is cold on the walk, and drifts).</param>
public sealed record WalkLeg(string Says, int TurnBefore, Func<SafeZone, (double Ahead, double Left)> End, int Faces, ZoneSide Side, bool Slow = false, bool Small = false, int TurnAfter = 0,
    bool AskAfter = false);

/// <summary>Keeps the safe zone with the robot it was walked by: "The zone is saved and used every day, since the space never changes."</summary>
public interface ISafeZoneStore
{
    /// <summary>The zone kept for this robot, or null. Must return at once.</summary>
    SafeZone? Read(DiscoveredBike robot);

    void Keep(DiscoveredBike robot, SafeZone zone);
}

/// <summary>For as long as the app runs: the simulated robot, and tests.</summary>
public sealed class SafeZoneMemory : ISafeZoneStore
{
    private readonly Dictionary<ulong, SafeZone> _kept = [];

    public SafeZone? Read(DiscoveredBike robot) => _kept.TryGetValue(robot.Address, out var zone) ? zone : null;

    public void Keep(DiscoveredBike robot, SafeZone zone) => _kept[robot.Address] = zone;
}

/// <summary>
/// Where the wheel goes in a list of steps, by the steps alone (the owner's order F32: "Before every block the app checks the whole path, with its doubt, against
/// the map: what does not fit is not flown"): turns, drives by distance, arcs of the told radius, the ring as its whole disc, "come home". Each place counts with
/// the doubt the firmware's fence has of it at the beginning of a block, and a little more: 5 cm, a tenth of its distance from home to the sides (the heading),
/// three hundredths along (the way).
/// </summary>
public readonly record struct PathBox(double Ahead, double Behind, double Left, double Right)
{
    /// <summary>The heading's doubt at a block's beginning, as a slope: the fence's own 4° (0.07) and what turning and time add before the figure begins.</summary>
    public const double Slope = 0.10;

    /// <summary>... the way's, and the fence's ground.</summary>
    public const double Way = 0.03, Ground = 5;

    /// <summary>cm the ring's circle lies ahead of where it was asked for, and what the fence counts on beyond its radius (firmware: RING_LEAD, RING_REACH).</summary>
    public const double RingLead = 30, RingReach = 3;

    /// <summary>cm beyond its own end that the firmware's fence judges a drive by distance (FENCE_GO_OVER): that much more must be inside too.</summary>
    public const double RunsOn = 10;

    /// <summary>cm more for a drive at the sprint's speed: it stands 2 to 5 cm beyond its end by its own count, and as it says that it is there it still rolls,
    /// with a stopping way the fence judges in full (simulated: told 235 cm, the long leg of 208 was ended at its end in 88 of 96).</summary>
    public const double Overshoots = 15;

    /// <summary>m/s an arc is begun at, for what a drive rolls before its first arc.</summary>
    private const double Rolls = 0.35;

    public bool Fits(SafeZone zone) => Ahead <= zone.Ahead && Behind <= zone.Behind && Left <= zone.Left && Right <= zone.Right;

    /// <summary>The zone that just holds it, in whole steps of 5 cm outwards.</summary>
    public SafeZone Zone => new(Up(Ahead), Up(Behind), Up(Left), Up(Right));

    public PathBox With(PathBox other) => new(Math.Max(Ahead, other.Ahead), Math.Max(Behind, other.Behind), Math.Max(Left, other.Left), Math.Max(Right, other.Right));

    private static int Up(double cm) => (int)Math.Ceiling(cm / 5) * 5;

    /// <summary>
    /// The box of these steps, begun at home facing ahead, as they are flown in <paramref name="zone"/> (a step that centres a figure goes by the zone's middle
    /// line). Steps of the safe zone run are inside the zone by themselves and count nothing.
    /// </summary>
    public static PathBox Of(IEnumerable<PatternStep> steps, SafeZone? zone = null)
    {
        zone ??= SafeZone.Landing;
        var box = default(PathBox);
        double x = 0, y = 0, faces = 0, radius = 30, rolls = 0;
        var (same, way) = (0, 0);
        void At(double px, double py, double reach = 0)
        {
            var (ax, ay) = (Math.Abs(px), Math.Abs(py));
            var (end, side) = (Ground + reach + (Way * ax) + (Slope * ay), Ground + reach + (Slope * ax));
            box = box.With(new PathBox(px + end, end - px, py + side, side - py));
        }

        void Go(double cm, bool drive = false, bool fast = false)
        {
            var (sine, cosine) = Math.SinCos(faces * Math.PI / 180);
            (x, y) = (x + (cm * cosine), y + (cm * sine));
            At(x, y);
            if (drive && cm != 0)
            {
                // a drive by distance is judged as far as its end and a little more (simulated: the long leg of 208 cm was ended by a fence told 220)
                var on = Math.Sign(cm) * (RunsOn + (fast ? Overshoots : 0));
                At(x + (on * cosine), y + (on * sine));
            }
        }

        At(0, 0);
        foreach (var step in steps)
        {
            switch (step.Action)
            {
                case PatternAction.Turn:
                    faces += step.Amount / 10.0;
                    break;

                case PatternAction.Distance:
                    Go(step.QuartersIn(zone) * UnicycleFrameCodec.MetresPerQuarter * 100, drive: true);
                    break;

                case PatternAction.Radius:
                    radius = step.Amount == 0 ? 30 : step.Amount;
                    break;

                case PatternAction.Roll:
                    rolls = step.Amount * UnicycleFrameCodec.MetresPerQuarter * 100;
                    var first = Math.Sign(rolls) * Math.Min(Math.Abs(rolls), Rolls * 100 * step.For.TotalSeconds);
                    Go(first);
                    rolls -= first;
                    (same, way) = (0, 0);
                    break;

                case PatternAction.Arc:
                    var turns = Math.Sign(step.Amount);
                    (same, way) = turns == way ? (same + 1, way) : (1, turns);
                    if (same == 3 && Math.Abs(step.Amount) == 3600)
                    {
                        // The ring: its circle lies RingLead ahead of here and one radius to its turning side; the whole disc counts, and where it ends is on it.
                        var (sine, cosine) = Math.SinCos(faces * Math.PI / 180);
                        var (cx, cy) = (x + (RingLead * cosine) - (turns * radius * sine), y + (RingLead * sine) + (turns * radius * cosine));
                        for (var at = 0; at < 360; at += 15)
                        {
                            var (s, c) = Math.SinCos(at * Math.PI / 180);
                            At(cx + (radius * c), cy + (radius * s), RingReach);
                        }

                        (x, y, rolls) = (cx, cy, 0);
                        break;
                    }

                    var sweep = Math.Abs(step.Amount) / 10.0;
                    for (var gone = 0.0; gone < sweep && gone < 720; gone += 15)
                    {
                        var by = Math.Min(15, sweep - gone);
                        var chord = 2 * radius * Math.Sin(by * Math.PI / 360);
                        faces += turns * by / 2;
                        Go(chord);
                        faces += turns * by / 2;
                        rolls -= Math.Sign(rolls) * Math.Min(Math.Abs(rolls), radius * by * Math.PI / 180);
                    }

                    break;

                case PatternAction.Rolled:
                    Go(rolls, drive: true, fast: true);
                    rolls = 0;
                    break;

                case PatternAction.Home:
                    (x, y, faces, rolls) = (0, 0, 0, 0);
                    break;
            }
        }

        return box;
    }
}
