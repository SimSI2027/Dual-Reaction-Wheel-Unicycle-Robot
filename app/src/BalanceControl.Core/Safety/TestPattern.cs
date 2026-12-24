using System.Globalization;

namespace BalanceControl.Core.Safety;

/// <summary>What one step of a test pattern does.</summary>
public enum PatternAction
{
    /// <summary>Balances on the spot for the step's time.</summary>
    Stand,

    /// <summary>The stick forward (+1) or back (-1) for the step's time, then released.</summary>
    Drive,

    /// <summary>A turn by an angle in 0.1° (positive = left); the step is over when the firmware says so.</summary>
    Turn,

    /// <summary>Open firmware 2.3.0: choose its laws, the turning law times 16 plus the driving law. Moves nothing.</summary>
    Law,

    /// <summary>
    /// Open firmware 2.3.0: for the step's time, forward until the firmware ends the drive by itself (a wall felt) or a leg's time is over,
    /// released, 90° left, and again; legs long and short in turn.
    /// </summary>
    Roam,
}

/// <summary>One step of a test pattern.</summary>
public sealed record PatternStep(PatternAction Action, TimeSpan For = default, int Amount = 0)
{
    /// <summary>A drive with the stick to the side as well, 1 left or -1 right: a curve (open firmware 2.3.0, driving laws 1 to 3).</summary>
    public int Side { get; init; }

    public string Text => Action switch
    {
        PatternAction.Stand => string.Create(CultureInfo.CurrentCulture, $"stand {For.TotalSeconds:0} s"),
        PatternAction.Drive => string.Create(CultureInfo.CurrentCulture, $"{(Amount > 0 ? "forward" : "back")}{(Side > 0 ? " left" : Side < 0 ? " right" : string.Empty)} {For.TotalSeconds:0} s"),
        PatternAction.Law => $"laws: {SafetyController.LawText(Amount)}",
        PatternAction.Roam => string.Create(CultureInfo.CurrentCulture, $"roam {For.TotalSeconds:0} s"),
        _ => string.Create(CultureInfo.CurrentCulture, $"{Math.Abs(Amount) / 10}° {(Amount > 0 ? "left" : "right")}"),
    };
}

/// <summary>
/// A run that the app plays by itself after one hand release (owner's approval, 2026-12-21: movement frames with no key held). It holds
/// no frame of its own: every step is a direction or a turn by angle that the safety controller already has, sent through the same gates.
/// </summary>
public sealed record TestPattern(string Name, TimeSpan RunLimit, int Runs, IReadOnlyList<PatternStep> Steps)
{
    /// <summary>
    /// Null: approved for good. Otherwise the pattern can be switched on only after the owner typed this sentence and the day's date, on that
    /// day (<see cref="ApprovalFor"/>). The app never saves that: it holds until the app is closed or the day is over.
    /// </summary>
    public string? Approval { get; init; }

    /// <summary>It uses what only the open firmware 2.3.0 has: a choice of laws, a curve, or roam.</summary>
    public bool NeedsLaws => Steps.Any(s => s.Action is PatternAction.Law or PatternAction.Roam || s.Side != 0);

    /// <summary>The sentence the owner types on this day, or null for a pattern that needs none.</summary>
    public string? ApprovalFor(DateOnly day) => Approval is null ? null : string.Create(CultureInfo.InvariantCulture, $"{Approval} {day:yyyy-MM-dd}");

    /// <summary>
    /// docs/firmware/BENCH-DAY-8.md, the data day (F5, 2026-12-23): what the model assumes and no recording shows. Stand 20 s; 90° left and
    /// right; forward and back 2 s; 45° and 15° left and right; forward and back 1 s; 90° left twice and right twice; forward and back 2 s;
    /// stand 60 s. One hand release, at most 420 s. Only commands the app has anyway, through the same gates and with the same stops as
    /// <see cref="BenchDay6"/>. **Not approved for good**: usable only on a day on which the owner typed its approval.
    /// </summary>
    public static TestPattern DataDay { get; } = new("Data day", TimeSpan.FromSeconds(420), 3,
    [
        new(PatternAction.Stand, TimeSpan.FromSeconds(20)),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Turn, Amount: 450),
        new(PatternAction.Turn, Amount: -450),
        new(PatternAction.Turn, Amount: 150),
        new(PatternAction.Turn, Amount: -150),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(60)),
    ])
    {
        Approval = "I approve the data day pattern for",
    };

    /// <summary>What every pattern of a flight day needs: one sentence, typed once on the day, covers all of them (owner's order F7, 2026-12-23).</summary>
    public const string FlightApproval = "I approve the flight day for";

    private static PatternStep Stand(double seconds) => new(PatternAction.Stand, TimeSpan.FromSeconds(seconds));

    private static PatternStep Laws(int turns, int drives) => new(PatternAction.Law, Amount: (turns << 4) | drives);

    private static PatternStep Go(double seconds, int way, int side = 0) => new(PatternAction.Drive, TimeSpan.FromSeconds(seconds), way) { Side = side };

    private static PatternStep Turn(int degrees) => new(PatternAction.Turn, Amount: degrees * 10);

    /// <summary>
    /// docs/firmware/FLIGHT-1.md, run "turns": each of the four turning laws of 2.3.0 makes the same six turns, 90° left and right, 45° left
    /// and right, 90° left and right, so that one run compares them. The driving law stays the walk.
    /// </summary>
    public static TestPattern FlightTurns { get; } = new("Flight: turns", TimeSpan.FromSeconds(420), 3,
    [
        Stand(8),
        .. Enumerable.Range(0, UnicycleLaws).SelectMany(law => new[] { Laws(law, 0), Turn(90), Turn(-90), Turn(45), Turn(-45), Turn(90), Turn(-90), Stand(4) }),
        Laws(1, 1), Stand(3),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// docs/firmware/FLIGHT-1.md, run "drives": each of the four driving laws goes forward and back for 8 s along the long floor; then the
    /// three new ones drive a leg, turn round to the left in two quarter turns (a forward leg leaves the reaction wheels wound for them),
    /// drive back and turn round again. A drive that the firmware ends by itself ends the step.
    /// </summary>
    public static TestPattern FlightDrives { get; } = new("Flight: drives", TimeSpan.FromSeconds(420), 3,
    [
        Stand(8),
        .. Enumerable.Range(0, UnicycleLaws).SelectMany(law => new[] { Laws(1, law), Go(8, 1), Stand(4), Go(8, -1), Stand(4) }),
        .. Enumerable.Range(1, UnicycleLaws - 1).SelectMany(law => new[] { Laws(1, law), Go(8, 1), Stand(3), Turn(90), Turn(90), Go(8, 1), Stand(3), Turn(90), Turn(90), Stand(3) }),
        Laws(1, 1), Stand(3),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// docs/firmware/FLIGHT-1.md, run "curves": with each of the three new driving laws a curve to the left and one to the right, forward,
    /// 5 s each; then with the stride a curve back to the left and to the right, and a long one forward, most of a circle.
    /// </summary>
    public static TestPattern FlightCurves { get; } = new("Flight: curves", TimeSpan.FromSeconds(420), 3,
    [
        Stand(8),
        .. Enumerable.Range(1, UnicycleLaws - 1).SelectMany(law => new[] { Laws(1, law), Go(5, 1, 1), Stand(5), Go(5, 1, -1), Stand(5) }),
        Laws(1, 1), Go(4, -1, 1), Stand(5), Go(4, -1, -1), Stand(5), Go(12, 1, 1), Stand(5),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// docs/firmware/FLIGHT-1.md, run "roam": turns that keep their wheels (law 3: a quarter turn to the left leaves them wound as a leg
    /// forward needs them), drives with the stride; roams for five minutes. With a wall across the long floor (first a cushion against it)
    /// it feels the wall, rolls back, turns and goes on.
    /// </summary>
    public static TestPattern FlightRoam { get; } = new("Flight: roam", TimeSpan.FromSeconds(420), 3,
    [
        Stand(8), Laws(3, 1), new(PatternAction.Roam, TimeSpan.FromSeconds(330)), Stand(5), Laws(1, 1), Stand(3),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>The same with the run that keeps its speed: 0.3 m/s, in arcs. The boldest, and the last of the flight.</summary>
    public static TestPattern FlightRoamFast { get; } = new("Flight: roam, fast", TimeSpan.FromSeconds(420), 3,
    [
        Stand(8), Laws(3, 3), new(PatternAction.Roam, TimeSpan.FromSeconds(330)), Stand(5), Laws(1, 1), Stand(3),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>The patterns of a flight day, in the order of its plan.</summary>
    public static IReadOnlyList<TestPattern> Flight { get; } = [FlightTurns, FlightDrives, FlightCurves, FlightRoam, FlightRoamFast];

    private const int UnicycleLaws = Devices.Unicycle.UnicycleFrameCodec.LawsEach;

    /// <summary>
    /// docs/firmware/history/BENCH-DAY-6.md: stand 10 s, forward 1 s, back 1 s, 90° left, 90° right, 360° left as four quarter turns, stand 60 s.
    /// Three times, one hand release each. The run length it was approved for is 420 s.
    /// </summary>
    public static TestPattern BenchDay6 { get; } = new("Bench day 6", TimeSpan.FromSeconds(420), 3,
    [
        new(PatternAction.Stand, TimeSpan.FromSeconds(10)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Stand, TimeSpan.FromSeconds(60)),
    ]);
}
