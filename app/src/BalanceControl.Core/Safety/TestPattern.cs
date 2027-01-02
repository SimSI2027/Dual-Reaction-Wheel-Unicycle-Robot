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

    /// <summary>
    /// Open firmware 2.5.0: "come home". The robot turns towards the place its hands let it go in, drives there and turns to the direction it
    /// began in; the step is over when the robot says so.
    /// </summary>
    Home,

    /// <summary>
    /// Open firmware 2.7.0: so many quarter turns of the drive wheel, forward or back (5.2 cm each). The robot stops there by itself; the step is
    /// over when it stands, at its end, at a wall or where something held it.
    /// </summary>
    Distance,

    /// <summary>
    /// Flight 7 (the owner's order F19, 2026-12-28): after so many full turns (the amount, positive = left) the robot stands, and the owner turns it with
    /// the left and right arrow keys, a few degrees a press, until it faces as at the start; then he presses the up arrow, and from what the gyro counted
    /// the app has its scale for that side. Nothing drives in this step. The step's time without a key, and it goes on without a scale.
    /// </summary>
    Align,

    /// <summary>
    /// Open firmware 3.1.0 (the owner's approval F20, 2026-12-28): the lab. The amount is its program: 1 the sets and the pushes, 2 the pushes and the
    /// random orders, 3 the sets, 4 the random orders. The robot goes through it by itself and says when it is over; every stop holds.
    /// </summary>
    Lab,

    /// <summary>Open firmware 3.1.0: tells the robot the set of its hold that a lab kept earlier in this session of the app; nothing without one.</summary>
    Kept,

    /// <summary>Open firmware 3.1.0: the radius of the arcs to come in cm (the amount); 0: the turning law's own. A tighter one is taken only after the one before held.</summary>
    Radius,

    /// <summary>Open firmware 3.1.0: a drive by distance (the amount, quarter turns of the drive wheel) that the pattern does not wait for: after the step's time the next step is taken, while it rolls.</summary>
    Roll,

    /// <summary>
    /// Open firmware 3.1.0: a turn by the amount (0.1°, positive = left) asked for while a drive by distance rolls: an arc. The robot leans and goes
    /// round; the step is over when the arc is, or at once if more of it follows (<see cref="PatternStep.More"/>). Without a drive under way nothing is asked.
    /// </summary>
    Arc,

    /// <summary>Open firmware 3.1.0: waits until the drive by distance of a <see cref="Roll"/> is over.</summary>
    Rolled,

    /// <summary>Open firmware 3.3.0's day: the set of the hold by its number (the amount), whatever a lab kept.</summary>
    Hold,

    /// <summary>Open firmware 3.3.0: one small push of the lab's own while a drive by distance rolls; the step's time after it the next step is taken. Nothing without a drive.</summary>
    Push,

    /// <summary>
    /// Open firmware 3.7.0 (the owner's approval F28, 2026-12-30: "LIMIT RUNS only, told by one new frame, RAM only, over at the end of the run"): the frame
    /// <c>69 KK VV</c>. <see cref="PatternStep.Amount"/> is KK * 256 + VV: 0 ends the limit run, 1 the planned lean front to back in degrees, 2 the lean into
    /// an arc in degrees, 3 a tip sideways on the spot in tenths of a degree.
    /// </summary>
    Limit,

    /// <summary>Open firmware 3.7.0 (the owner's approval F28): the drive's PWM at 10 or 20 kHz (<c>6B 00 0A</c> or <c>6B 00 14</c>), "for a comparison by ear".</summary>
    Pwm,

    /// <summary>
    /// Open firmware 3.8.0 (the owner's approval F29, 2026-12-31: "RULES AS DIALS, the first ten: one frame, RAM only, bounded"): the frame <c>6C DD VV</c>.
    /// <see cref="PatternStep.Amount"/> is DD * 256 + VV: a rule (0 to 11; the value 0: as built), a side of the landing in steps of 5 cm (12 ahead, 13 behind,
    /// 14 to the left, 15 to the right), or FF FF: every rule as built. Told standing, between two moves. From 3.9.1 on a side with the value 0 is the safe
    /// zone's own, as it is then (<see cref="SafeZone"/>), <see cref="PatternStep.Wider"/> cm wider.
    /// </summary>
    Dial,

    /// <summary>
    /// The safe zone run (the owner's order F32 and its change, 2027-01-01: "THE ROBOT MAPS ITS OWN SAFE ZONE"): one leg of it, <see cref="SafeZone.Legs"/> by
    /// the amount. The robot drives by distance to the leg's end, by its own count of its place; "too close" (a large key, the word "close", a touch it felt)
    /// stops it, pulls that side of the zone in by 10 cm for good and lets it step inwards. Only frames the app had: drives by distance and turns by 90°.
    /// The amount -1 ends the walk: a zone that no press changed is confirmed, and it is kept with the robot.
    /// </summary>
    Walk,

    /// <summary>
    /// "Am I home and straight?" (the same order), said aloud at home: the left and right arrows turn it by 5° a press, the up and down arrows drive it one
    /// quarter turn of the wheel, and Enter takes it as true: the robot is told that where it stands is home, and straight (command 6A with three zeros,
    /// open firmware 3.9.1). The step's time without a key, and it goes on with nothing told.
    /// </summary>
    AskHome,
}

/// <summary>One step of a test pattern.</summary>
public sealed record PatternStep(PatternAction Action, TimeSpan For = default, int Amount = 0)
{
    /// <summary>A drive with the stick to the side as well, 1 left or -1 right: a curve (open firmware 2.3.0, driving laws 1 to 3).</summary>
    public int Side { get; init; }

    /// <summary>
    /// Flight 5's run "The link": in this step the app closes its own Bluetooth link once and stays away for so long, sending nothing. In a stand at
    /// its beginning, in a drive by distance in its middle, in a turn as it is asked for, on the way home while it is on its way. Only with a
    /// firmware that holds its place without a link (2.9.1 on).
    /// </summary>
    public TimeSpan LinkAway { get; init; }

    /// <summary>An arc that more of the same follows: the next one is asked for at once, and the robot adds them up (ten circles as one arc).</summary>
    public bool More { get; init; }

    /// <summary>
    /// Flight 10 (the owner's order F25, 2026-12-29: "three runs of 8 to 12 minutes, one start each, blocks following each other"): this stand begins a block
    /// of this name. The app says it aloud; a run that a fall or a stop ended goes on at the next block once the robot is stood up again.
    /// </summary>
    public string? Block { get; init; }

    /// <summary>
    /// Flight 12 (the owner's order F28, 2026-12-30: "a ladder for each ...: harder step by step until it fails twice, then the next"): this block is a rung of the
    /// ladder of this name. Once two of a ladder's rungs broke off, the rest of the ladder is left out of the run.
    /// </summary>
    public string? Ladder { get; init; }

    /// <summary>... and what this rung tries, in degrees: the highest one that was flown whole is what its ladder held.</summary>
    public int Rung { get; init; }

    /// <summary>
    /// A limit (command 69) whose value is <see cref="TestPattern.ShareOfHeld"/> per cent of what the ladder of this name held (the owner: "Run C: free ride, leaning at
    /// 80 % of what B held"). Not told at all if that ladder held nothing, or less than the frame can say.
    /// </summary>
    public string? OfLadder { get; init; }

    /// <summary>... and of this one as well: the lower of the two counts (run C's lean front to back: the hard stop and the long lean).</summary>
    public string? AlsoLadder { get; init; }

    /// <summary>Said aloud as the step begins (the safe zone run: "It says which side it is going to next").</summary>
    public string? Says { get; init; }

    /// <summary>
    /// Flight 14 (the owner's order F32: "Each block names its question, its number and when the answer is sure, and is skipped once it is"): the question of
    /// the block this stand begins. Blocks with the same question count together.
    /// </summary>
    public string? Question { get; init; }

    /// <summary>... how many flights of it that count make the answer sure; 0: it is flown every time.</summary>
    public int Sure { get; init; }

    /// <summary>... and how many rounds on end the robot must say (note 40) for a flight of a ring to count; 0: flown whole is enough.</summary>
    public int Rounds { get; init; }

    /// <summary>A side of the landing told as the safe zone's own (a dial 12 to 15 with the value 0): so many cm wider than the zone, for the walk.</summary>
    public int Wider { get; init; }

    /// <summary>
    /// A drive by distance to the side that puts a figure's centre on the zone's middle line ("All blocks are then fitted into the zone that is left"): it is
    /// shorter by where that line lies to the left of home (+1: the step drives to the right), or longer (-1: it drives to the left). 0: as written.
    /// </summary>
    public int Centres { get; init; }

    /// <summary>The quarter turns a drive by distance asks for in this zone.</summary>
    public int QuartersIn(SafeZone zone) =>
        Centres == 0 ? Amount : Math.Max(1, (int)Math.Round(((Amount * Devices.Unicycle.UnicycleFrameCodec.MetresPerQuarter * 100) - (Centres * zone.Middle)) / (Devices.Unicycle.UnicycleFrameCodec.MetresPerQuarter * 100)));

    /// <summary>A block that is flown only while the safe zone is not confirmed: the walk's small rectangle.</summary>
    public bool OnlyUnconfirmed { get; init; }

    public string Text => LinkAway > TimeSpan.Zero
        ? string.Create(CultureInfo.CurrentCulture, $"{Moves} (the app drops its link for {LinkAway.TotalSeconds:0} s)")
        : Block is null ? Moves : $"block \"{Block}\": {Moves}";

    private string Moves => Action switch
    {
        PatternAction.Stand => string.Create(CultureInfo.CurrentCulture, $"stand {For.TotalSeconds:0} s"),
        PatternAction.Drive => string.Create(CultureInfo.CurrentCulture, $"{(Amount > 0 ? "forward" : "back")}{(Side > 0 ? " left" : Side < 0 ? " right" : string.Empty)} {For.TotalSeconds:0} s"),
        PatternAction.Law => $"laws: {SafetyController.LawText(Amount)}",
        PatternAction.Roam => string.Create(CultureInfo.CurrentCulture, $"roam {For.TotalSeconds:0} s"),
        PatternAction.Home => "come home",
        PatternAction.Lab => Amount switch { 1 => "the lab: its sets, then its pushes", 2 => "the lab: its pushes, then its random orders", 3 => "the lab: its sets", _ => "the lab: its random orders" },
        PatternAction.Kept => "the hold the lab kept",
        PatternAction.Radius => Amount == 0 ? "arcs of the turning law's own radius" : string.Create(CultureInfo.CurrentCulture, $"arcs of {Amount} cm"),
        PatternAction.Roll => string.Create(CultureInfo.CurrentCulture, $"roll {Math.Abs(Amount) * Devices.Unicycle.UnicycleFrameCodec.MetresPerQuarter * 100:0} cm"),
        PatternAction.Arc => string.Create(CultureInfo.CurrentCulture, $"an arc of {Math.Abs(Amount) / 10}° {(Amount > 0 ? "left" : "right")}"),
        PatternAction.Rolled => "until it stands",
        PatternAction.Hold => $"the hold's set {Amount}",
        PatternAction.Push => "a small push as it rolls",
        PatternAction.Limit when OfLadder is not null => string.Create(CultureInfo.CurrentCulture, $"limit run: {TestPattern.ShareOfHeld} % of what {OfLadder} held"),
        PatternAction.Limit => (Amount >> 8) switch
        {
            1 => string.Create(CultureInfo.CurrentCulture, $"limit run: lean {Amount & 0xFF}° front to back"),
            2 => string.Create(CultureInfo.CurrentCulture, $"limit run: lean {Amount & 0xFF}° into the arc"),
            3 => string.Create(CultureInfo.CurrentCulture, $"limit run: a tip of {(Amount & 0xFF) / 10.0:0.0}° sideways"),
            _ => "the limit run ends",
        },
        PatternAction.Pwm when Amount == 0 => "the drive's PWM of the rest of the flight",
        PatternAction.Pwm => string.Create(CultureInfo.CurrentCulture, $"the drive's PWM at {Amount} kHz"),
        PatternAction.Dial when Amount == 0xFFFF => "every rule as built",
        PatternAction.Dial when Amount >> 8 >= Devices.Unicycle.UnicycleFrameCodec.DialAhead && (Amount & 0xFF) == 0 =>
            string.Create(CultureInfo.CurrentCulture, $"the safe zone's {(Amount >> 8) switch { 12 => "far side", 13 => "near side", 14 => "left side", _ => "right side" }}{(Wider > 0 ? $", {Wider} cm wider" : string.Empty)}"),
        PatternAction.Walk when Amount < 0 => "the walk is over: the zone is kept",
        PatternAction.Walk => $"walk: {SafeZone.Legs[Amount].Says.TrimEnd('.').ToLowerInvariant()}",
        PatternAction.AskHome => string.Create(CultureInfo.CurrentCulture, $"\"Am I home and straight?\": arrows, then Enter ({For.TotalSeconds:0} s)"),
        PatternAction.Dial when Amount >> 8 >= Devices.Unicycle.UnicycleFrameCodec.DialAhead =>
            string.Create(CultureInfo.CurrentCulture, $"the landing: {(Amount & 0xFF) * 5} cm {(Amount >> 8) switch { 12 => "ahead", 13 => "behind", 14 => "to the left", _ => "to the right" }}"),
        PatternAction.Dial => string.Create(CultureInfo.CurrentCulture, $"dial {Amount >> 8} at {Amount & 0xFF}"),
        PatternAction.Align => string.Create(CultureInfo.CurrentCulture, $"left and right arrow until it faces as at the start, then up ({For.TotalSeconds:0} s)"),
        PatternAction.Distance => string.Create(CultureInfo.CurrentCulture, $"{(Amount > 0 ? "forward" : "back")} {Math.Abs(Amount) * Devices.Unicycle.UnicycleFrameCodec.MetresPerQuarter * 100:0} cm"),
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
    /// What it plays. **Every pattern ends with one step of at least six seconds of standing**, whatever is written below: the stands at its end become one,
    /// made longer if need be, and a pattern that ends with anything else gets one. The countdown to its end (<see cref="RunEndSignal"/>) runs in that step.
    /// </summary>
    public IReadOnlyList<PatternStep> Steps { get; } = WithLastStand(Steps);

    private static IReadOnlyList<PatternStep> WithLastStand(IReadOnlyList<PatternStep> steps)
    {
        var kept = steps.Count;
        var stands = TimeSpan.Zero;
        while (kept > 0 && steps[kept - 1] is { Action: PatternAction.Stand } step && step.LinkAway == TimeSpan.Zero)
        {
            stands += step.For;
            kept--;
        }

        return [.. steps.Take(kept), new(PatternAction.Stand, stands > RunEndSignal.LastStand ? stands : RunEndSignal.LastStand)];
    }

    /// <summary>
    /// Null: approved for good. Otherwise the pattern can be switched on only after the owner typed this sentence and the day's date, on that
    /// day (<see cref="ApprovalFor"/>). It holds until the day is over; the window keeps a flight day's sentence as typed until midnight (F8), the data day's is never saved.
    /// </summary>
    public string? Approval { get; init; }

    /// <summary>It uses what only the open firmware 2.3.0 has: a choice of laws, a curve, or roam.</summary>
    public bool NeedsLaws => HasLab || Steps.Any(s => s.Action is PatternAction.Law or PatternAction.Roam or PatternAction.Home or PatternAction.Distance || s.Side != 0);

    /// <summary>The longest run of a pattern in blocks (the owner's approval F25, 2026-12-29: "One run may last up to 12 minutes"). Every other run length is the robot's own list.</summary>
    public static readonly TimeSpan LongRunLimit = TimeSpan.FromSeconds(720);

    /// <summary>
    /// The longest run of flight 14's one pattern (the owner's approval F32, 2027-01-01: "one run up to 45 minutes"): only a pattern in blocks made for open
    /// firmware 3.9.1 that walks its safe zone first.
    /// </summary>
    public static readonly TimeSpan DayRunLimit = TimeSpan.FromSeconds(2700);

    /// <summary>It is made of blocks (flight 10): it may last <see cref="LongRunLimit"/>, and broken off it goes on at its next block.</summary>
    public bool HasBlocks => Steps.Any(s => s.Block is not null);

    /// <summary>It has the safe zone run or the question at home: only open firmware 3.9.1 (the owner's order F32), and its blocks are fitted into the zone.</summary>
    public bool UsesZone => Steps.Any(s => s.Action is PatternAction.Walk or PatternAction.AskHome);

    /// <summary>The steps of the block that begins at <paramref name="step"/>, to the one before the next block.</summary>
    public IEnumerable<PatternStep> BlockSteps(int step) => Steps.Skip(step).Take((NextBlock(step) ?? Steps.Count) - step);

    /// <summary>
    /// What its blocks need of the landing, with the robot's own doubt (<see cref="PathBox"/>): the smallest zone that holds every block which fits into
    /// <paramref name="within"/> at all, and the blocks that do not ("What does not fit is made smaller or left out").
    /// </summary>
    public (SafeZone Zone, IReadOnlyList<string> LeftOut) Needs(SafeZone within)
    {
        var (box, out_) = (default(PathBox), new List<string>());
        for (int? at = Steps[0].Block is null ? NextBlock(0) : 0; at is { } s; at = NextBlock(s))
        {
            var needs = PathBox.Of(BlockSteps(s), within);
            if (needs.Fits(within))
            {
                box = box.With(needs);
            }
            else if (!out_.Contains(Steps[s].Block!))
            {
                out_.Add(Steps[s].Block!);
            }
        }

        // Behind home nothing is needed by a block, but the robot stands up, sways and comes home there: that side stays as the landing has it.
        return (box.Zone.Within(within) with { Behind = within.Behind }, out_);
    }

    /// <summary>The step with which the block that holds this step begins; null before the first block.</summary>
    public int? BlockStart(int step)
    {
        for (var at = Math.Min(step, Steps.Count - 1); at >= 0; at--)
        {
            if (Steps[at].Block is not null)
            {
                return at;
            }
        }

        return null;
    }

    /// <summary>The step with which the block after this step begins; null after the last block, and in a pattern without blocks.</summary>
    public int? NextBlock(int step)
    {
        for (var at = step + 1; at < Steps.Count; at++)
        {
            if (Steps[at].Block is not null)
            {
                return at;
            }
        }

        return null;
    }

    /// <summary>The name of the block this step belongs to; null before the first block, and in a pattern without blocks.</summary>
    public string? BlockAt(int step) => Steps.Take(step + 1).LastOrDefault(s => s.Block is not null)?.Block;

    /// <summary>What a break in this step is counted under: its block's ladder, or else its block's name.</summary>
    public string? BrokeAt(int step) => Steps.Take(step + 1).LastOrDefault(s => s.Block is not null) is { } first ? first.Ladder ?? first.Block : null;

    /// <summary>Flight 12 (the owner: "at most 12 falls"): after so many blocks that broke off this run is over; 0: as many as it has.</summary>
    public int FallsMost { get; init; }

    /// <summary>Per cent of what a ladder held that a later run leans by (<see cref="PatternStep.OfLadder"/>).</summary>
    public const int ShareOfHeld = 80;

    /// <summary>
    /// The most a later run leans front to back by what a ladder held, in degrees (the gate after part 4, F28: simulated, a free ride that plans 14° ends at the
    /// wheel-speed stop in half the runs, one that plans 12° in 1 of 16).
    /// </summary>
    public const int RideLeanMost = 12;

    /// <summary>It has a step that only the open firmware 3.1.0 has: the lab, the hold's set, an arc or its radius (the owner's approval F20).</summary>
    public bool HasLab => Steps.Any(s => s.Action is PatternAction.Lab or PatternAction.Kept or PatternAction.Radius or PatternAction.Roll or PatternAction.Arc or PatternAction.Rolled
        or PatternAction.Hold or PatternAction.Push or PatternAction.Limit or PatternAction.Pwm or PatternAction.Dial or PatternAction.Walk or PatternAction.AskHome);

    /// <summary>
    /// A limit run (the owner's approval F28, 2026-12-30): "the robot's lean stop at 30 degrees front to back and 25 sideways, the app's stop behind it ...
    /// Falls are the purpose there." Only with open firmware 3.7.0 or later.
    /// </summary>
    public bool LimitRun => Steps.Any(s => s is { Action: PatternAction.Limit, Amount: not 0 } or { Action: PatternAction.Limit, OfLadder: not null });

    /// <summary>The limits at the beginning and again after every "come home" but the last: the way home ends a limit run (3.7.0).</summary>
    private static PatternStep[] Told(PatternStep[] limits, PatternStep[] steps)
    {
        var last = Array.FindLastIndex(steps, s => s.Action == PatternAction.Home);
        return [.. limits, .. steps.SelectMany((s, k) => s.Action == PatternAction.Home && k != last ? (PatternStep[])[s, .. limits] : [s])];
    }

    /// <summary>A curve, a circle or a lab run: it may lean up to 12°, and the app's stop for the lean is at 14° while it plays (the owner's approval F20). The robot's own stop at 15° stays.</summary>
    public bool Leans => Steps.Any(s => s.Action is PatternAction.Lab or PatternAction.Arc or PatternAction.Limit);

    /// <summary>It drives by distance, or makes half and full turns: only open firmware 2.7.0 (the owner's order F11). Every pattern of flight 4 is flown with nothing older.</summary>
    public bool NeedsDistance => OfFlight4s || Steps.Any(s => s.Action is PatternAction.Distance or PatternAction.Align or PatternAction.Walk or PatternAction.AskHome || (s.Action is PatternAction.Turn && Math.Abs(s.Amount) > 900));

    /// <summary>One of the patterns of flight 4 or later: flown with open firmware 2.7.0 or later also where its own steps would not need it.</summary>
    public bool OfFlight4s { get; init; }

    /// <summary>A flight with this run in it begins and ends with a calibration of the gyro at a wall, and so needs a firmware from 2.9.3 on (flight 6).</summary>
    public bool CalibratesGyro { get; init; }

    /// <summary>
    /// Volts of the calm battery below which the run ends at the beginning of its next block, as played whole (flight 14, the owner's order F32: "ONE START,
    /// UNTIL THE BATTERY IS LOW"); 0: the battery ends no run.
    /// </summary>
    public double EndsOnBattery { get; init; }

    /// <summary>Where on the landing it begins (the owner's order F22): "in the middle", or "back right" where it needs more room on the left; null: not said.</summary>
    public string? Place { get; init; }

    /// <summary>What he does before it, with the robot switched off (the weight, F22): the flight waits until the robot was off and is back.</summary>
    public string? Before { get; init; }

    /// <summary>"Start in the middle.", as it is said and shown.</summary>
    public string Where => Place is null ? string.Empty : $"Start {Place}.{(FirstVersion >= Devices.Unicycle.UnicycleFirmware.FirstWithFence ? " Set it down straight." : string.Empty)}";

    /// <summary>The run as the voice calls it, with its place.</summary>
    public string Called => Place is null ? $"{Name}." : $"{Name}. {Where}";

    /// <summary>The oldest firmware it is flown with, as its version number; 0: what its steps need. Flight 7's are for 3.0.0, which was made for them.</summary>
    public int FirstVersion { get; init; }

    /// <summary>It has a step in which the owner sets it straight with the arrow keys: the gyro's scale comes from it (open firmware 2.9.3 on).</summary>
    public bool Aligns => Steps.Any(s => s.Action is PatternAction.Align);

    /// <summary>The app drops its own link in it: only a firmware that holds its place without one (2.9.1 on), and only on a day whose sentence was typed.</summary>
    public bool DropsLink => Steps.Any(s => s.LinkAway > TimeSpan.Zero);

    /// <summary>It comes home: only the open firmware 2.5.0 holds its home.</summary>
    public bool NeedsHome => Steps.Any(s => s.Action is PatternAction.Home);

    /// <summary>The sentence the owner types on this day, or null for a pattern that needs none.</summary>
    public string? ApprovalFor(DateOnly day) => Approval is null ? null : string.Create(CultureInfo.InvariantCulture, $"{Approval} {day:yyyy-MM-dd}");

    /// <summary>
    /// docs/firmware/history/BENCH-DAY-8.md, the data day (F5, 2026-12-23): what the model assumes and no recording shows. Stand 20 s; 90° left and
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
    /// docs/firmware/history/FLIGHT-1.md, run "turns": each of the four turning laws of 2.3.0 makes the same six turns, 90° left and right, 45° left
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
    /// docs/firmware/history/FLIGHT-1.md, run "drives": each of the four driving laws goes forward and back for 8 s along the long floor; then the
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
    /// docs/firmware/history/FLIGHT-1.md, run "curves": with each of the three new driving laws a curve to the left and one to the right, forward,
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
    /// docs/firmware/history/FLIGHT-1.md, run "roam": turns that keep their wheels (law 3: a quarter turn to the left leaves them wound as a leg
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

    private static PatternStep[] ThereAndBack(double seconds, double rest = 3) => [Go(seconds, 1), Stand(rest), Go(seconds, -1), Stand(rest)];

    /// <summary>A leg, round to the left in two quarter turns (a leg forward leaves the reaction wheels wound for them), the leg back, round again.</summary>
    private static PatternStep[] LegAndRound(double seconds) => [Go(seconds, 1), Stand(2), Turn(90), Turn(90), Go(seconds, 1), Stand(2), Turn(90), Turn(90)];

    private static PatternStep Roam(double seconds) => new(PatternAction.Roam, TimeSpan.FromSeconds(seconds));

    /// <summary>
    /// docs/firmware/history/FLIGHT-2.md, run 1 (the owner's order F8, 2026-12-24: joined patterns, each run uses its 420 s). Each of the four turning laws
    /// of 2.4.0 makes the same six turns (90° left and right, 45° left and right, 90° left and right); then each driving law goes forward and
    /// back for 8 s, the dash, the two runs and the walk. About 240 s.
    /// </summary>
    public static TestPattern FlightTurnsAndDrives { get; } = new("Flight: turns and drives", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6),
        .. Enumerable.Range(0, UnicycleLaws).SelectMany(law => new[] { Laws(law, 1), Turn(90), Turn(-90), Turn(45), Turn(-45), Turn(90), Turn(-90), Stand(3) }),
        .. new[] { 1, 2, 3, 0 }.SelectMany(law => (PatternStep[])[Laws(0, law), .. ThereAndBack(8)]),
        Laws(0, 0), Stand(2),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// Run 2: the long floor. The dash and the two runs go 12 s out and 12 s back (3.4 m; flight 1 flew 8 s); each then drives a leg of 10 s,
    /// turns round, drives back and turns round again; the walk goes 10 s out and back; a last leg and round with the soft turn. About 300 s.
    /// A drive that the firmware ends by itself (a wall felt, its wheels used up) ends its step.
    /// </summary>
    public static TestPattern FlightLongDrives { get; } = new("Flight: long drives", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6),
        .. new[] { 1, 2, 3 }.SelectMany(law => (PatternStep[])[Laws(0, law), .. ThereAndBack(12)]),
        .. new[] { 1, 2, 3 }.SelectMany(law => (PatternStep[])[Laws(0, law), .. LegAndRound(10)]),
        Laws(0, 0), .. ThereAndBack(10), Laws(2, 1), .. LegAndRound(8), Laws(0, 0), Stand(2),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// Run 3: curves, then roam. With the dash and the two runs a curve forward to the left and one to the right, 5 s each; with the dash a curve
    /// back to each side and a long one forward; then it roams for four minutes with the dash and the kept turn. About 335 s.
    /// </summary>
    public static TestPattern FlightCurvesAndRoam { get; } = new("Flight: curves and roam", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6),
        .. new[] { 1, 2, 3 }.SelectMany(law => new[] { Laws(0, law), Go(5, 1, 1), Stand(4), Go(5, 1, -1), Stand(4) }),
        Laws(0, 1), Go(4, -1, 1), Stand(4), Go(4, -1, -1), Stand(4), Go(12, 1, 1), Stand(4),
        Roam(240), Stand(4), Laws(0, 0), Stand(2),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// Run 4: the wall. A cushion against the wall, the robot a metre in front of it and facing it. It roams with the run that holds its line
    /// and the kept turn, then with the run that keeps its speed and the soft turn: feels the cushion, lets go, rolls back, turns left, goes on.
    /// About 340 s.
    /// </summary>
    public static TestPattern FlightWall { get; } = new("Flight: the wall", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6), Laws(0, 2), Roam(170), Stand(4), Laws(2, 3), Roam(150), Stand(4), Laws(0, 0), Stand(2),
    ])
    {
        Approval = FlightApproval,
    };

    private static readonly PatternStep ComeHome = new(PatternAction.Home);

    private static PatternStep[] Turns(params int[] degrees) => [.. degrees.Select(Turn)];

    /// <summary>
    /// docs/firmware/history/FLIGHT-3.md, run 1 (the owner's order F9, 2026-12-24; open firmware 2.5.0): the 24 turns of flight 2's run 1, six with each
    /// turning law in turn (soft, brisk, soft, brisk): 90° left and right, 45° left and right, 90° left and right. Then it comes home.
    /// </summary>
    public static TestPattern Flight3Turns { get; } = new("Flight 3: turns", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6),
        .. new[] { 0, 1, 0, 1 }.SelectMany(law => (PatternStep[])[Laws(law, 1), .. Turns(90, -90, 45, -45, 90, -90), Stand(3)]),
        ComeHome, Stand(4),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// Run 2: there and back along the floor (4 s of the dash, a good metre), a quarter turn, there and back across it, the quarter turn back;
    /// then a leg with the run that holds its line, round in two quarter turns, the leg back. Then it comes home. The run is never backed.
    /// </summary>
    public static TestPattern Flight3ThereAndBack { get; } = new("Flight 3: there and back", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6), Laws(0, 1), .. ThereAndBack(4), Turn(90), .. ThereAndBack(4), Turn(-90), Laws(0, 2), Go(4, 1), Stand(1),
        Turn(90), Turn(90), Go(4, 1), Stand(2), ComeHome, Stand(4),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>Run 3: a square of four legs and four quarter turns to the left, then 45° left and a leg away from it. Then it comes home.</summary>
    public static TestPattern Flight3Square { get; } = new("Flight 3: the square", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6), Laws(0, 1),
        .. Enumerable.Range(0, 4).SelectMany(_ => new[] { Go(4, 1), Stand(1), Turn(90), Stand(1) }),
        Turn(45), Stand(1), Go(4, 1), Stand(2), ComeHome, Stand(4),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// Run 4: the wall, on purpose. It faces the wall 1.5 m ahead and drives at it with the run that holds its line (it slows to a walk where
    /// it has come far); it feels the wall, lets go, rolls back and stands; turns round, roams for 45 s (legs of 5 and 2.5 s, quarter turns to
    /// the left). Then it comes home.
    /// </summary>
    public static TestPattern Flight3RoamAndWall { get; } = new("Flight 3: roam and the wall", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6), Laws(0, 2), Go(14, 1), Stand(3), Turn(90), Turn(90), Roam(45), Stand(3), ComeHome, Stand(4),
    ])
    {
        Approval = FlightApproval,
    };

    /// <summary>
    /// The owner's order on flight 3 (2026-12-25), for a narrow floor: brisk turns right after a drive, only along the floor's long side. Three
    /// times out and back with the dash (3 s, about 0.8 m), round to the left in two quarter turns at each end; then it comes home. About 75 s.
    /// </summary>
    public static TestPattern Flight3BriskAfterDrives { get; } = new("Flight 3: brisk after drives", TimeSpan.FromSeconds(420), 3,
    [
        Stand(6), Laws(1, 1),
        .. Enumerable.Range(0, 6).SelectMany(_ => new[] { Go(3, 1), Stand(1), Turn(90), Turn(90) }),
        ComeHome, Stand(4),
    ])
    {
        Approval = FlightApproval,
    };

    // ---- flight 4: one run tests one thing, many times over (docs/firmware/history/FLIGHT-4.md; the owner's order F11, 2026-12-25) ----
    // The same steps as motion.FLIGHT4, which the runs were foretold with. Each begins with 6 s of standing and ends with "come home" and 6 s.

    /// <summary>A lap: 83 cm out, round, back, round. Way +1: to the left first and back to the right; -1 the other way. The laps of a run take turns, so that a gyro that is a little off does not put them all to one side.</summary>
    private static PatternStep[] Lap(int way, double? rest) => rest is { } s
        ? [Way(LapQuarters), Stand(s), Turn(180 * way), Way(LapQuarters), Stand(s), Turn(-180 * way)]
        : [Way(LapQuarters), Turn(180 * way), Way(LapQuarters), Turn(-180 * way)];

    private static PatternStep Way(int quarters) => new(PatternAction.Distance, Amount: quarters);

    /// <summary>A leg of a lap: 16 quarter turns of the drive wheel, 83 cm.</summary>
    private const int LapQuarters = 16;

    /// <summary>At the wall: 1.66 m, further than the wall is.</summary>
    private const int WallQuarters = 32;

    private static TestPattern OfFlight4(string name, params PatternStep[] steps) => OfFlight(4, name, steps);

    private static TestPattern OfFlight(int flight, string name, IReadOnlyList<PatternStep> steps) =>
        new($"Flight {flight}: {name}", TimeSpan.FromSeconds(420), 3, steps) { Approval = FlightApproval, OfFlight4s = true };

    /// <summary>Run 1: six laps out and back, 2 s of standing before each half turn.</summary>
    public static TestPattern Flight4OutAndBack { get; } = OfFlight4("out and back",
        [Stand(6), Laws(1, 1), .. Enumerable.Range(0, 6).SelectMany(i => Lap(i % 2 == 0 ? 1 : -1, 2)), ComeHome, Stand(5)]);

    /// <summary>Run 2: eight quarter turns to the left, eight to the right: what each second turn does after the first.</summary>
    public static TestPattern Flight4TurnsTheSameWay { get; } = OfFlight4("turns the same way",
        [Stand(6), Laws(1, 1), .. Turns([.. Enumerable.Repeat(90, 8), .. Enumerable.Repeat(-90, 8)]), ComeHome, Stand(5)]);

    /// <summary>Run 3: out and back fast, with the law that holds its line and no rest between the moves. Six laps (the owner's decision for the day; eight were foretold).</summary>
    public static TestPattern Flight4OutAndBackFast { get; } = OfFlight4("out and back, fast",
        [Stand(6), Laws(1, 2), .. Enumerable.Range(0, 6).SelectMany(i => Lap(i % 2 == 0 ? 1 : -1, null)), ComeHome, Stand(5)]);

    /// <summary>Run 4: a half turn left and right, a full turn left and right, twice.</summary>
    public static TestPattern Flight4HalfAndFullTurns { get; } = OfFlight4("half and full turns",
        [Stand(6), Laws(1, 1), .. Turns(180, -180, 360, -360, 180, -180, 360, -360), ComeHome, Stand(5)]);

    /// <summary>Run 5: four times into the hard wall ahead and home again.</summary>
    public static TestPattern Flight4Wall { get; } = OfFlight4("the wall",
        [Stand(6), Laws(1, 1), .. Enumerable.Range(0, 4).SelectMany(_ => new[] { Way(WallQuarters), Stand(1), ComeHome, Stand(2) }), Stand(3)]);

    /// <summary>What flight 4 flew, in its order (docs/firmware/history/FLIGHT-4.md): five runs, each ends at home. Still there to be chosen.</summary>
    public static IReadOnlyList<TestPattern> Flight4Day { get; } = [Flight4OutAndBack, Flight4TurnsTheSameWay, Flight4OutAndBackFast, Flight4HalfAndFullTurns, Flight4Wall];

    /// <summary>Flown after <see cref="Flight4Day"/> with more than <see cref="AgainFrom"/> in the battery: run 2, because second turns are what is trusted least (the owner, flight 4).</summary>
    public static IReadOnlyList<TestPattern> Flight4DayAgain { get; } = [Flight4TurnsTheSameWay];

    // ---- flight 5: is the shake gone, and does it stand without a link (docs/firmware/history/FLIGHT-5.md; open firmware 2.9.1) ----

    /// <summary>Runs 1 and 4: flight 4's run 2, step for step.</summary>
    public static TestPattern Flight5TurnsTheSameWay { get; } = OfFlight(5, "turns the same way", Flight4TurnsTheSameWay.Steps);

    /// <summary>
    /// Run 2: the app closes its own Bluetooth link four times, for 5 to 8 s, and sends nothing meanwhile: standing, in the middle of a drive of 83 cm, as
    /// a quarter turn is asked for, and on the way home. The robot holds its place each time, and the run goes on from its step. While the link is down
    /// a stop is kept and sent first when it is back; the power switch is the stop in those seconds.
    /// </summary>
    public static TestPattern Flight5TheLink { get; } = OfFlight(5, "the link",
    [
        Stand(10), Laws(1, 1), Stand(4) with { LinkAway = TimeSpan.FromSeconds(5) }, Way(LapQuarters) with { LinkAway = TimeSpan.FromSeconds(8) }, Stand(2),
        Turn(90) with { LinkAway = TimeSpan.FromSeconds(5) }, Stand(2), ComeHome with { LinkAway = TimeSpan.FromSeconds(5) }, Stand(5),
    ]);

    /// <summary>Run 3: flight 4's run 1, six laps out and back.</summary>
    public static TestPattern Flight5OutAndBack { get; } = OfFlight(5, "out and back", Flight4OutAndBack.Steps);

    /// <summary>Run 4: run 1 once more; flight 4's second one shook in 45 % of its seconds, its first in 3 %.</summary>
    public static TestPattern Flight5TurnsOnceMore { get; } = OfFlight(5, "turns the same way, once more", Flight4TurnsTheSameWay.Steps);

    /// <summary>What flight 5 flew, in its order (docs/firmware/history/FLIGHT-5.md): four runs, each ends at home. Still there to be chosen.</summary>
    public static IReadOnlyList<TestPattern> Flight5Day { get; } = [Flight5TurnsTheSameWay, Flight5TheLink, Flight5OutAndBack, Flight5TurnsOnceMore];

    /// <summary>After flight 5's four, above <see cref="AgainFrom"/>: run 3 once more (the owner's order, 2026-12-27: half turns with the faster wheels are what is known least).</summary>
    public static IReadOnlyList<TestPattern> Flight5DayAgain { get; } = [Flight5OutAndBack];

    // ---- flight 6: the gyro measured at a wall, drives that set out at once, turns in one movement (docs/firmware/history/FLIGHT-6.md; open firmware 2.9.3 on) ----

    private static TestPattern OfFlight6(string name, IReadOnlyList<PatternStep> steps) => OfFlight(6, name, steps) with { CalibratesGyro = true };

    /// <summary>Run 1: flight 5's run 1, step for step, so that the two can be compared.</summary>
    public static TestPattern Flight6TurnsTheSameWay { get; } = OfFlight6("turns the same way", Flight4TurnsTheSameWay.Steps);

    /// <summary>Run 2: flight 5's run 3, six laps out and back.</summary>
    public static TestPattern Flight6OutAndBack { get; } = OfFlight6("out and back", Flight4OutAndBack.Steps);

    /// <summary>Run 3, new: eight eighth turns to the left, eight to the right, and home. Turns by 45° only, which the app has.</summary>
    public static TestPattern Flight6EighthTurns { get; } = OfFlight6("eighth turns",
        [Stand(6), Laws(1, 1), .. Turns([.. Enumerable.Repeat(45, 8), .. Enumerable.Repeat(-45, 8)]), ComeHome, Stand(5)]);

    /// <summary>Run 4: flight 4's run 4, step for step.</summary>
    public static TestPattern Flight6HalfAndFullTurns { get; } = OfFlight6("half and full turns", Flight4HalfAndFullTurns.Steps);

    /// <summary>What flight 6 flew (docs/firmware/history/FLIGHT-6.md): four runs, each ends at home, a calibration at a wall before them and after them. Still there to be chosen.</summary>
    public static IReadOnlyList<TestPattern> Flight6Day { get; } = [Flight6TurnsTheSameWay, Flight6OutAndBack, Flight6EighthTurns, Flight6HalfAndFullTurns];

    // ---- flight 7: the firmware that learns by itself, faster, and the shows (docs/firmware/history/FLIGHT-7.md; open firmware 3.0.0; the owner's order F19, 2026-12-28) ----
    // The same steps as motion.FLIGHT7, which the runs were foretold with. No calibration at a wall: the spins give the gyro's scale.

    private static TestPattern OfFlight7(string name, IReadOnlyList<PatternStep> steps) => OfFlight(7, name, steps) with { FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstThatLearns };

    private static TestPattern Show(string name, IReadOnlyList<PatternStep> steps) =>
        new($"Show: {name}", TimeSpan.FromSeconds(420), 3, steps) { Approval = FlightApproval, OfFlight4s = true, FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstThatLearns };

    /// <summary>How long the owner has for the arrow keys after ten spins; each key begins it again.</summary>
    public const double AlignSeconds = 20;

    private static PatternStep Align(int turns) => new(PatternAction.Align, TimeSpan.FromSeconds(AlignSeconds), turns);

    /// <summary>A bow: 10 cm forward and back.</summary>
    private static readonly PatternStep[] Bow = [Way(2), Way(-2)];

    /// <summary>Run 1: ten full turns to the left, one after the other; then the arrow keys, and the gyro's scale to the left. (Both tens in one run took 342 s in simulation, too near the 420.)</summary>
    public static TestPattern Flight7TenSpinsLeft { get; } = OfFlight7("ten spins left",
        [Stand(6), Laws(1, 1), .. Turns([.. Enumerable.Repeat(360, 10)]), Align(10), ComeHome, Stand(5)]);

    /// <summary>Run 2: the same to the right.</summary>
    public static TestPattern Flight7TenSpinsRight { get; } = OfFlight7("ten spins right",
        [Stand(6), Laws(1, 1), .. Turns([.. Enumerable.Repeat(-360, 10)]), Align(-10), ComeHome, Stand(5)]);

    /// <summary>Run 3: flight 4's six laps of 83 cm without rests, at the new dash of 0.33 m/s.</summary>
    public static TestPattern Flight7OutAndBackFaster { get; } = OfFlight7("out and back, faster",
        [Stand(6), Laws(1, 1), .. Enumerable.Range(0, 6).SelectMany(i => Lap(i % 2 == 0 ? 1 : -1, null)), ComeHome, Stand(5)]);

    /// <summary>Run 4: flight 4's run 2, step for step: eight quarter turns to the left, eight to the right.</summary>
    public static TestPattern Flight7TurnsTheSameWay { get; } = OfFlight7("turns the same way", Flight4TurnsTheSameWay.Steps);

    /// <summary>52 cm out, a quarter turn back and a pirouette, the same the other way, a bow, round and back, home. About 75 s.
    /// The quarter turn the other way leaves the reaction wheels turning the way that pays for the pirouette (simulated: it then waits 1.7 s, not 3.1).</summary>
    public static TestPattern ShowPirouette { get; } = Show("the pirouette",
        [Stand(3), Laws(1, 1), Way(10), Turn(-90), Turn(360), Turn(90), Turn(-360), .. Bow, Turn(180), Way(10), ComeHome, Stand(3)]);

    /// <summary>A figure of eight of two squares of 26 cm, the left one first; the way home is the right one's last side. About 90 s.</summary>
    public static TestPattern ShowEight { get; } = Show("the eight",
    [
        Stand(3), Laws(1, 1), .. Enumerable.Range(0, 4).SelectMany(_ => new[] { Way(5), Turn(90) }),
        Way(5), Turn(-90), Way(5), Turn(-90), Way(5), Turn(-90), ComeHome, Stand(3),
    ]);

    /// <summary>A dance: a step forward and back, a quarter turn, four times round; then a pirouette and a bow. About 90 s.</summary>
    public static TestPattern ShowDance { get; } = Show("the dance",
        [Stand(3), Laws(1, 1), .. Enumerable.Range(0, 4).SelectMany(_ => new[] { Way(4), Way(-4), Turn(90) }), Turn(-360), .. Bow, ComeHome, Stand(3)]);

    // ---- flight 8: the lab, the sprint, curves, circles, spins (docs/firmware/history/FLIGHT-8.md; open firmware 3.1.1; the owner's orders F20 and F21, 2026-12-28) ----
    // F21: his landing is 3.65 by 1.3 m. Every run has to fit into 3.3 m ahead and 1.0 m to the left of its start, near the right-hand wall at one end.
    // The same steps as the patterns of firmware/scripts/f20.py, which showed that each works at all. The robot decides.

    private static TestPattern OfFlight8(string name, IReadOnlyList<PatternStep> steps) => OfFlight(8, name, steps) with { FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithSimpleLaws };

    private static PatternStep Lab(int program) => new(PatternAction.Lab, Amount: program);

    private static readonly PatternStep Kept = new(PatternAction.Kept);

    private static PatternStep Radius(int cm) => new(PatternAction.Radius, Amount: cm);

    private static PatternStep Roll(int quarters) => new(PatternAction.Roll, TimeSpan.FromSeconds(0.3), quarters);

    private static PatternStep Arc(int degrees, bool more = false) => new(PatternAction.Arc, Amount: degrees * 10) { More = more };

    private static readonly PatternStep Rolled = new(PatternAction.Rolled);

    /// <summary>The steps every run after the lab begins with: stand, the laws, the hold the lab kept, the turning law's own radius.</summary>
    private static PatternStep[] Begin8(int turns, int drives) => [Stand(4), Laws(turns, drives), Kept, Radius(0)];

    /// <summary>One arc, or several one after the other, in a drive of so many quarter turns; then home.</summary>
    private static PatternStep[] InADrive(int quarters, params PatternStep[] arcs) => [Roll(quarters), .. arcs, Rolled, Stand(2), ComeHome, Stand(2)];

    /// <summary>Run 1: the lab's sets. Each of the seven sets of the standing wheel's hold twice, standing, turning and driving; the app says each one's number as it begins, and the robot keeps the best. About 4 minutes.</summary>
    public static TestPattern Flight8LabSets { get; } = OfFlight8("the lab, which hold", [Stand(4), Laws(1, 1), Lab(3), Stand(2), ComeHome, Stand(3)]);

    /// <summary>Run 10: twelve small pushes of its own on three axes, then six rounds of random orders for lean, speed and turn with 5 s of calm after each. About 2 minutes.</summary>
    public static TestPattern Flight8LabPushes { get; } = OfFlight8("the lab, pushes and random orders", [Stand(4), Laws(1, 1), Kept, Lab(2), Stand(2), ComeHome, Stand(3)]);

    /// <summary>Run 2: four legs of 156 cm under the sprint (0.5 m/s), a half turn after each.</summary>
    public static TestPattern Flight8Sprint { get; } = OfFlight8("the sprint",
        [.. Begin8(1, 3), Way(30), Turn(180), Way(30), Turn(-180), Way(30), Turn(180), Way(30), Turn(-180), ComeHome, Stand(3)]);

    /// <summary>Run 3: a quarter curve of 45, 30 and 15 cm to the left, at the dash's 0.33 m/s; home after each.</summary>
    public static TestPattern Flight8Curves { get; } = OfFlight8("curves",
        [Stand(4), Laws(1, 1), Kept, Radius(45), .. InADrive(7, Arc(90)), Laws(2, 1), Radius(0), .. InADrive(7, Arc(90)), Laws(3, 1), .. InADrive(7, Arc(90)), Stand(1)]);

    /// <summary>Run 4: the ones of 30 and 15 cm under the sprint. (The one of 45 cm needs more than 1.0 m to the left there, with what it rolls until it stands.)</summary>
    public static TestPattern Flight8FastCurves { get; } = OfFlight8("fast curves",
        [.. Begin8(2, 3), .. InADrive(7, Arc(90)), Laws(3, 3), .. InADrive(7, Arc(90)), Stand(1)]);

    /// <summary>Run 7: a short slalom of 30 cm at the dash: half a quarter left, a quarter right, a quarter left, half a quarter right.</summary>
    public static TestPattern Flight8Slalom { get; } = OfFlight8("the slalom", [.. Begin8(2, 1), .. InADrive(8, Arc(45), Arc(-90), Arc(90), Arc(-45)), Stand(1)]);

    /// <summary>
    /// Run 5: circles of 45, 30, 20, 15 and 12 cm under the sprint, each a full one to the left, home after each. The robot takes a tighter radius only
    /// after the circle before went round whole; otherwise it flies the one it has again. Below 30 cm nobody has shown it.
    /// </summary>
    public static TestPattern Flight8Circles { get; } = OfFlight8("circles, tighter and tighter",
    [
        Stand(4), Laws(1, 3), Kept,
        .. Devices.Unicycle.UnicycleFrameCodec.ArcRadii.Where(cm => cm is > 0 and <= 45).SelectMany(cm => new[] { Radius(cm), Roll(10), Arc(360), Rolled, Stand(1), ComeHome, Stand(2) }),
        Radius(0),
    ]);

    /// <summary>Run 8: a figure of eight of two circles of 30 cm without a stop, under the sprint; first 31 cm away from the right-hand wall, for its second circle.</summary>
    public static TestPattern Flight8Eight { get; } = OfFlight8("the fast eight", [.. Begin8(2, 3), Turn(90), Way(6), Turn(-90), .. InADrive(8, Arc(360), Arc(-360)), Stand(1)]);

    /// <summary>Run 6: on the spot at up to 260 °/s (turning law 3): a full turn each way, then two to the left and two to the right; the turn before winds the wheels up for the next.</summary>
    public static TestPattern Flight8FastTurns { get; } = OfFlight8("fast turns on the spot",
        [.. Begin8(3, 1), .. Turns(360, -360, 360, 360, -360, -360), ComeHome, Stand(3)]);

    /// <summary>
    /// Run 9: ten circles of 15 cm to the left asked for as one arc, under the sprint, after a full turn to the right on the spot that winds the wheels up
    /// for it. It makes as many as its reaction wheels pay for and goes straight on; the robot says how many.
    /// </summary>
    public static TestPattern Flight8TenSpins { get; } = OfFlight8("ten spins in a tiny circle",
        [.. Begin8(3, 3), Turn(-360), .. InADrive(12, [.. Enumerable.Repeat(Arc(360, more: true), 9), Arc(360)]), Stand(1)]);

    /// <summary>What flight 8 flies, in this order (docs/firmware/history/FLIGHT-8.md): the lab first, then speed, curves, circles, turns, the slalom, the eight and the spins, and last the lab's pushes (the owner's order F21). Each ends at home.</summary>
    public static IReadOnlyList<TestPattern> Flight8Day { get; } =
        [Flight8LabSets, Flight8Sprint, Flight8Curves, Flight8FastCurves, Flight8Circles, Flight8FastTurns, Flight8Slalom, Flight8Eight, Flight8TenSpins, Flight8LabPushes];

    /// <summary>The wild ones, which go round after flight 8's ten until the battery no longer arms.</summary>
    public static IReadOnlyList<TestPattern> Flight8Wild { get; } = [Flight8Circles, Flight8Eight, Flight8TenSpins, Flight8Sprint];

    /// <summary>
    /// Flown after flight 8's ten (the owner's order of the day, 2026-12-28): the lab once more above <see cref="LabAgainFrom"/> (does the same set win again?), then the
    /// wild ones, round after round; more rounds than one battery has. One that broke off twice is left out.
    /// </summary>
    public static IReadOnlyList<TestPattern> Flight8DayAgain { get; } = [Flight8LabSets, .. Enumerable.Repeat(Flight8Wild, 15).SelectMany(wild => wild)];

    // ---- flight 9: the algorithm (docs/firmware/history/FLIGHT-9.md; open firmware 3.2.0; the owner's orders F22 and F23, 2026-12-28) ----

    private const string Middle = "in the middle";

    /// <summary>More room on the left: at the back end of the landing, a hand's width from the right-hand wall.</summary>
    private const string BackRight = "back right, a hand from the wall";

    /// <summary>The circles, the eight and the spins also pass the start by 25 to 40 cm on the right (simulated, 3.2.0): a foot from the right-hand wall leaves a metre on the left.</summary>
    private const string BackRightClear = "back right, a foot from the wall";

    private static TestPattern OfFlight9(string name, string place, IReadOnlyList<PatternStep> steps) =>
        OfFlight(9, name, steps) with { FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithAlgorithm, Place = place };

    /// <summary>Run 1: the lab's duel. Eight pairs, each the old law's set 1 against the algorithm's set 2 or 3 (new, old, old, new); a bad one is dropped early; the robot keeps the winner and says how sure it is. About 4 minutes.</summary>
    public static TestPattern Flight9LabPairs { get; } = OfFlight9("the lab, the pairs", Middle, [Stand(4), Laws(1, 1), Lab(3), Stand(2), ComeHome, Stand(3)]);

    /// <summary>Run 2: the lab tunes the winner: each of its three or four numbers 15 % larger and smaller, in pairs, within 30 % of the computed value. About 4 minutes; nothing to do if the old law won.</summary>
    public static TestPattern Flight9LabNumbers { get; } = OfFlight9("the lab, the winner's numbers", Middle, [Stand(4), Laws(1, 1), Kept, Lab(1), Stand(2), ComeHome, Stand(3)]);

    /// <summary>Run 3: flight 8's sprint, four legs of 156 cm, without the weight.</summary>
    public static TestPattern Flight9Sprint { get; } = OfFlight9("the sprint, without the weight", Middle, Flight8Sprint.Steps);

    /// <summary>Run 4: the same with the weight on its left side. After it the app says which pulled less.</summary>
    public static TestPattern Flight9SprintWeight { get; } =
        OfFlight9("the sprint, with the weight", Middle, Flight8Sprint.Steps) with { Before = "Switch off, put the weight on its left side, switch on." };

    /// <summary>Runs 5 to 7: flight 8's curves, circles and slalom, step for step (the fast curves are no longer in the day).</summary>
    public static TestPattern Flight9Curves { get; } = OfFlight9("curves", BackRight, Flight8Curves.Steps);

    public static TestPattern Flight9FastCurves { get; } = OfFlight9("fast curves", BackRight, Flight8FastCurves.Steps);

    public static TestPattern Flight9Circles { get; } = OfFlight9("circles, from 45 centimetres", BackRightClear, Flight8Circles.Steps);

    public static TestPattern Flight9Slalom { get; } = OfFlight9("the slalom", BackRight, Flight8Slalom.Steps);

    /// <summary>Run 8: the eight, of two circles of 15 cm (flight 8's 30 came out at 46 and met the wall: two of those need more than the landing's 1.3 m), first 26 cm to the left.</summary>
    public static TestPattern Flight9Eight { get; } = OfFlight9("the fast eight", BackRightClear, [.. Begin8(3, 3), Turn(90), Way(5), Turn(-90), .. InADrive(8, Arc(360), Arc(-360)), Stand(1)]);

    /// <summary>Run 9: flight 8's spins in a tiny circle (the fast turns on the spot are no longer in the day).</summary>
    public static TestPattern Flight9FastTurns { get; } = OfFlight9("fast turns on the spot", Middle, Flight8FastTurns.Steps);

    public static TestPattern Flight9Spins { get; } = OfFlight9("spins in a tiny circle", BackRightClear, Flight8TenSpins.Steps);

    /// <summary>What flight 9 was to fly with 3.2.0 (F23). Not flown; still there to be chosen, one after the other from the chosen one on.</summary>
    public static IReadOnlyList<TestPattern> Flight9Earlier { get; } =
        [Flight9LabPairs, Flight9LabNumbers, Flight9Sprint, Flight9SprintWeight, Flight9Curves, Flight9Circles, Flight9Slalom, Flight9Eight, Flight9Spins];

    // ---- flight 9 as it is flown: open firmware 3.3.0 (the owner's order F24, 2026-12-29): both algorithms, then speed, curves, hard stops, leans and small pushes ----

    /// <summary>Flight 9's fast runs (F24) also roll back past their start: up to 40 cm, and up to 80 in the hard stops (simulated, 3.3.0).</summary>
    private const string MiddleHalf = "in the middle, half a metre in front of the wall behind";

    private const string MiddleMetre = "in the middle, one metre in front of the wall behind";

    private const string RightHalf = "back right, a hand from the wall, half a metre in front of the wall behind";

    private const string RightClearHalf = "back right, a foot from the wall, half a metre in front of the wall behind";

    private static TestPattern OfFlight9Fast(string name, string place, IReadOnlyList<PatternStep> steps) =>
        OfFlight9(name, place, steps) with { FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstThatAnswers };

    /// <summary>A drive by distance the pattern does not wait for, with the time until the next order. Given while another rolls, it is a new order in the middle of the old one.</summary>
    private static PatternStep Roll(int quarters, double seconds) => new(PatternAction.Roll, TimeSpan.FromSeconds(seconds), quarters);

    private static readonly PatternStep Push = new(PatternAction.Push, TimeSpan.FromSeconds(0.5));

    /// <summary>Stand, the laws, the set by its number, the turning law's own radius.</summary>
    private static PatternStep[] Begin9(int turns, int drives, int set) => [Stand(4), Laws(turns, drives), new(PatternAction.Hold, Amount: set), Radius(0)];

    private static readonly PatternStep[] End9 = [Rolled, Stand(1), ComeHome, Stand(1)];

    /// <summary>The same orders for both algorithms: forward, back and forward again without a stop between, turns, drives by distance, an arc as it rolls; then home.</summary>
    private static PatternStep[] Orders9(int set) =>
    [
        .. Begin9(3, 3, set), Stand(2), Roll(12, 0.6), Roll(-12, 1.0), Roll(12, 1.0), Rolled, Turn(90), Turn(-180), Turn(90), Way(10), Way(-10), Roll(14, 0.8), Arc(45), Rolled,
        Turn(-45), Way(-8), Turn(-90), Turn(90), ComeHome, Stand(2),
    ];

    /// <summary>Runs 2 and 3: the same orders, first with the algorithm of 3.2.0 (set 2), then with the one that always answers (set 4). The score says which did more of them right.</summary>
    public static TestPattern Flight9OrdersFirst { get; } = OfFlight9Fast("orders, the first algorithm", RightHalf, Orders9(2));

    public static TestPattern Flight9OrdersAnswers { get; } = OfFlight9Fast("orders, the one that answers", RightHalf, Orders9(4));

    /// <summary>Run 4: six times 146 cm forward and back at the sprint's 0.5 m/s, with two small pushes on each leg. Going back unwinds what going forward wound up, so it needs no pause.</summary>
    public static TestPattern Flight9ToAndFro { get; } = OfFlight9Fast("to and fro", MiddleHalf,
        [.. Begin9(1, 3, 4), .. Enumerable.Repeat(new[] { Roll(28, 1.6), Push, Push, Rolled, Roll(-28, 1.6), Push, Push, Rolled }, 6).SelectMany(s => s), .. End9]);

    /// <summary>Run 5: five times at full speed, longer each time, then the order to go back: the wheel has to turn round as fast as it can. A push on the way back.</summary>
    public static TestPattern Flight9Stops { get; } = OfFlight9Fast("hard stops", MiddleMetre,
        [.. Begin9(1, 3, 4), .. new[] { 1.4, 1.8, 2.2, 2.6, 2.6 }.SelectMany(t => new[] { Roll(40, t), Roll(-20, 2.0), Push }.Concat(End9))]);

    /// <summary>Run 6: the slalom at speed, three times, a push in the middle of each and one on the way back, which it rolls backwards.</summary>
    public static TestPattern Flight9SpeedSlalom { get; } = OfFlight9Fast("the slalom at speed", RightClearHalf,
        [.. Begin9(2, 3, 4), .. Enumerable.Repeat(new[] { Radius(30), Roll(20, 0.6), Arc(45), Arc(-90), Push, Arc(90), Arc(-45), Roll(-40, 2.2), Push }.Concat(End9), 3).SelectMany(s => s), Radius(0)]);

    /// <summary>Run 7: quarter curves of 20, 20, 15 and 15 cm at speed, a push in each.</summary>
    public static TestPattern Flight9SpeedCurves { get; } = OfFlight9Fast("curves at speed", RightHalf,
        [.. Begin9(2, 3, 4), .. new[] { 20, 20, 15, 15 }.SelectMany(cm => new[] { Radius(cm), Roll(12, 1.1), Arc(90), Push }.Concat(End9)), Radius(0)]);

    /// <summary>Run 8: the eight at speed, three times, each time first 42 cm to the left. It leans 7° in it, the most of the day.</summary>
    public static TestPattern Flight9SpeedEight { get; } = OfFlight9Fast("the eight at speed", RightClearHalf,
        [.. Begin9(3, 3, 4), .. Enumerable.Repeat(new[] { Turn(90), Way(8), Turn(-90), Roll(8), Arc(360), Arc(-360) }.Concat(End9), 3).SelectMany(s => s)]);

    /// <summary>
    /// What flight 9 flies (the owner's order F24; the same steps as algorithm/live/day.py): the lab in pairs, the same orders with both algorithms, then to and fro at
    /// full speed, hard stops, the slalom, curves and the eight, all with the one that answers.
    /// </summary>
    public static IReadOnlyList<TestPattern> Flight9Day { get; } =
        [Flight9LabPairs, Flight9OrdersFirst, Flight9OrdersAnswers, Flight9ToAndFro, Flight9Stops, Flight9SpeedSlalom, Flight9SpeedCurves, Flight9SpeedEight];

    /// <summary>Flown after them until the battery no longer arms: the fast ones, round after round.</summary>
    public static IReadOnlyList<TestPattern> Flight9Wild { get; } = [Flight9ToAndFro, Flight9SpeedSlalom, Flight9SpeedEight, Flight9Stops, Flight9SpeedCurves];

    public static IReadOnlyList<TestPattern> Flight9DayAgain { get; } = [.. Enumerable.Repeat(Flight9Wild, 15).SelectMany(wild => wild)];

    // ---- flight 10: open firmware 3.5.0 (the owner's orders F25, 2026-12-29, and F26, 2026-12-30): three long runs, one start each, in blocks (docs/firmware/history/FLIGHT-10.md; the same steps as algorithm/live/day.py, FLIGHT10) ----

    private const string RightMetre = "back right, 40 centimetres from the wall, half a metre in front of the wall behind";

    private static TestPattern OfFlight10(string name, string place, IReadOnlyList<PatternStep> steps) =>
        new($"Flight 10: {name}", LongRunLimit, 3, steps) { Approval = FlightApproval, OfFlight4s = true, FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithArcLaw, Place = place };

    /// <summary>A block: its name is said, it stands 2 s, tells its laws and its set, makes its moves and comes home, so that the place is put right before the next one.</summary>
    private static PatternStep[] Block10(string name, int turns, int drives, int set, params PatternStep[] moves) =>
        [new(PatternAction.Stand, TimeSpan.FromSeconds(2)) { Block = name }, Laws(turns, drives), new(PatternAction.Hold, Amount: set), Radius(0), .. moves, Rolled, ComeHome];

    private static readonly PatternStep[] Home10 = [Rolled, ComeHome];

    /// <summary>Full speed for longer each time, then the order to go back: the wheel turns round as hard as it can. A push on the way back, then home.</summary>
    private static readonly PatternStep[] Stops10 = [.. new[] { 1.4, 1.8, 2.2, 2.6 }.SelectMany(t => new[] { Roll(40, t), Roll(-10, 1.0), Push }.Concat(Home10))];

    private static readonly PatternStep[] Laps10 = [.. Enumerable.Repeat(new[] { Roll(28, 1.6), Push, Push, Rolled, Roll(-28, 1.6), Push, Push, Rolled }, 3).SelectMany(s => s)];

    /// <summary>A step to the left, three laps, home, and the same again: three laps drift 40 to 50 cm to the right (simulated), and the wall is a foot away.</summary>
    private static readonly PatternStep[] ToAndFro10 = [Turn(90), Way(8), Turn(-90), .. Laps10, .. Home10, Turn(90), Way(8), Turn(-90), .. Laps10];

    private static readonly PatternStep[] Slalom10 = [Radius(30), Roll(12, 0.6), Arc(45), Arc(-90), Arc(90), Arc(-45), Push, .. Home10]; // (no push between two arcs: it twists the body, and the arc after it is scored from there; back by "come home", not 2 m backwards along a heading that a cut arc left off)

    private static readonly PatternStep[] Curves10 = [.. new[] { 20, 15 }.SelectMany(cm => new[] { Radius(cm), Roll(8, 0.7), Arc(90), Push }.Concat(Home10))]; // (after 42 cm: after 62 it ended 1.0 to 1.2 m to the left, simulated)

    private static readonly PatternStep[] Eight10 = [Turn(90), Way(7), Turn(-90), Roll(8), Arc(360), Arc(-360), .. Home10];

    /// <summary>Run B's eight (F26): a shorter step to the left and a shorter drive. Under set 6 a full circle is cut before it begins to what its wheels can pay, the drive rolls out where that leaves it, and with run A's eight the block was 114 cm wide to the left in 9 of 10 simulated robots (the landing has 100).</summary>
    private static readonly PatternStep[] Eight10B = [Turn(90), Way(5), Turn(-90), Roll(6), Arc(360), Arc(-360), .. Home10];

    private static readonly PatternStep[] Circles10 = [.. new[] { 20, 15 }.SelectMany(cm => new[] { Radius(cm), Turn(90), Way(6), Turn(-90), Roll(10), Arc(360) }.Concat(Home10))]; // (a step to the left first: a circle that its wheels cut short rolls out to the right)

    /// <summary>Calm for the drive's motor between two fast blocks.</summary>
    private static readonly PatternStep[] Spot10 = Turns(90, -180, 90, 360, -360);

    /// <summary>The tricks in one: a leg there and back, the slalom, a full turn on the spot, a tight curve, a hard stop.</summary>
    private static readonly PatternStep[] Ride10 =
    [
        Roll(28, 1.6), Push, Rolled, Roll(-28, 1.6), .. Home10, .. Slalom10, Turn(360), Radius(20), Roll(8, 0.7), Arc(90), .. Home10,
        Roll(40, 2.2), Roll(-10, 1.0), Push, .. Home10, // (without the eight: with it the ride was 1.4 m wide in 9 of 10 simulated robots, and the landing is 1.3)
    ];

    /// <summary>Run A, at speed: hard stops, to and fro, the slalom, tight curves, the eight and circles, with turns on the spot between the fast ones. About 9.5 minutes.</summary>
    public static TestPattern Flight10AtSpeed { get; } = OfFlight10("run A, at speed", RightMetre,
    [
        Stand(2), .. Block10("hard stops", 1, 3, 5, Stops10), .. Block10("turns on the spot", 3, 1, 5, Spot10), .. Block10("to and fro", 1, 3, 5, ToAndFro10),
        .. Block10("the slalom", 2, 3, 5, [.. Slalom10, .. Slalom10, .. Slalom10]), .. Block10("tight curves", 2, 3, 5, [.. Curves10, .. Curves10]), .. Block10("turns on the spot", 3, 1, 5, Spot10),
        .. Block10("the eight", 3, 3, 5, [.. Eight10, .. Eight10]), .. Block10("circles", 1, 3, 5, Circles10), Stand(1),
    ]);

    /// <summary>
    /// Run B, old and new in mixed pairs (the owner's order F26: "run B flies set 5 and set 6 in pairs (5, 6, 6, 5) on the slalom, tight curves and the eight"): the same
    /// slalom, curves and eight under set 5, whose arcs are steered by rules, and under 3.5.0's set 6, whose arcs are under the law. About 10 minutes.
    /// (Until F26: the orders and the turning under set 5 and 3.3.0's set 4.)
    /// </summary>
    public static TestPattern Flight10OldAndNew { get; } = OfFlight10("run B, old and new", RightMetre,
    [
        Stand(2),
        .. new[] { 5, 6, 6, 5 }.SelectMany(set => (PatternStep[])
        [
            .. Block10(string.Create(System.Globalization.CultureInfo.InvariantCulture, $"the slalom, set {set}"), 2, 3, set, [.. Slalom10, .. Slalom10]),
            .. Block10(string.Create(System.Globalization.CultureInfo.InvariantCulture, $"tight curves, set {set}"), 2, 3, set, Curves10),
            .. Block10(string.Create(System.Globalization.CultureInfo.InvariantCulture, $"the eight, set {set}"), 3, 3, set, Eight10B),
        ]),
        Stand(1),
    ]);

    /// <summary>Run C, the free ride: every trick four times over, turns on the spot between. About 10 minutes; flown again and again until the battery is low.</summary>
    public static TestPattern Flight10FreeRide { get; } = OfFlight10("run C, the free ride", RightMetre,
    [
        Stand(2), .. Enumerable.Range(0, 5).SelectMany(k => k < 4 ? [.. Block10("the ride", 2, 3, 5, Ride10), .. Block10("turns on the spot", 3, 1, 5, Spot10)] : Block10("the ride", 2, 3, 5, Ride10)), Stand(1),
    ]);

    /// <summary>What flight 10 flies (the owner's order F25): three runs of about ten minutes, one start each.</summary>
    public static IReadOnlyList<TestPattern> Flight10Day { get; } = [Flight10AtSpeed, Flight10OldAndNew, Flight10FreeRide];

    /// <summary>Flown after them until the battery no longer arms: the free ride, again and again.</summary>
    public static IReadOnlyList<TestPattern> Flight10DayAgain { get; } = [.. Enumerable.Repeat(Flight10FreeRide, 8)];

    // ---- flight 11: open firmware 3.6.0 (the owner's order F27, 2026-12-30): three long runs under set 7; the slalom also under set 5, in pairs (docs/firmware/history/FLIGHT-11.md; the same steps as algorithm/live/day.py, FLIGHT11) ----

    private const string MiddleBack = "back, in the middle, 65 centimetres from either side wall, half a metre in front of the wall behind";

    private static TestPattern OfFlight11(string name, IReadOnlyList<PatternStep> steps) =>
        new($"Flight 11: {name}", LongRunLimit, 3, steps) { Approval = FlightApproval, OfFlight4s = true, FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithRoom, Place = MiddleBack };

    /// <summary>The same figure to the other side: every turn and every arc the other way round.</summary>
    private static PatternStep[] Mirror(PatternStep[] steps) =>
        [.. steps.Select(s => s.Action is PatternAction.Turn or PatternAction.Arc ? s with { Amount = -s.Amount } : s.Centres != 0 ? s with { Centres = -s.Centres } : s)];

    /// <summary>Left and right by itself: 135° each way. No push between two arcs.</summary>
    private static readonly PatternStep[] Slalom11 = [Radius(30), Roll(12, 0.6), Arc(45), Arc(-90), Arc(90), Arc(-45), .. Home10];

    private static readonly PatternStep[] Curves11 = [.. new[] { 20, 15 }.SelectMany(cm => new[] { Radius(cm), Roll(6, 0.5), Arc(90) }.Concat(Home10))]; // (31 cm, not 42: what is left after the arc rolls out sideways, and the landing is 130 wide)

    /// <summary>10 cm to the right first: its first circle lies to the left.</summary>
    private static readonly PatternStep[] Eight11 = [Turn(-90), Way(2), Turn(90), Radius(15), Roll(6), Arc(360), Arc(-360), .. Home10];

    private static readonly PatternStep[] Circle11 = [Radius(20), Roll(10), Arc(360), .. Home10];

    /// <summary>Legs of 1.66 m, not flight 10's 2.08: the wall ahead is 3.15 m away.</summary>
    private static readonly PatternStep[] Stops11 = [.. new[] { 1.4, 1.8, 2.2 }.SelectMany(t => new[] { Roll(32, t), Roll(-10, 1.0) }.Concat(Home10))];

    private static readonly PatternStep[] Laps11 = [.. Enumerable.Repeat(new[] { Roll(28, 1.6), Push, Rolled, Roll(-28, 1.6), Push, Rolled }, 2).SelectMany(s => s)];

    private static readonly PatternStep[] Ride11 =
    [
        Roll(28, 1.6), Rolled, Roll(-28, 1.6), .. Home10, .. Slalom11, Turn(360), Radius(20), Roll(6, 0.5), Arc(90), .. Home10, Roll(32, 2.2), Roll(-10, 1.0), .. Home10,
    ];

    /// <summary>Run A, arcs and room: turns on the spot, the slalom three times, tight curves to both sides, to and fro, hard stops, the eight, a circle each way. About 7 minutes.</summary>
    public static TestPattern Flight11ArcsAndRoom { get; } = OfFlight11("run A, arcs and room",
    [
        Stand(2), .. Block10("turns on the spot", 3, 1, 7, Spot10), .. Block10("the slalom", 2, 3, 7, [.. Slalom11, .. Slalom11, .. Slalom11]),
        .. Block10("tight curves", 2, 3, 7, [.. Curves11, .. Mirror(Curves11)]), .. Block10("to and fro", 1, 3, 7, [.. Laps11, .. Home10, .. Laps11]),
        .. Block10("hard stops", 1, 3, 7, Stops11), .. Block10("the eight", 3, 3, 7, Eight11), .. Block10("circles", 1, 3, 7, [.. Circle11, .. Mirror(Circle11)]), Stand(1),
    ]);

    /// <summary>
    /// Run B, set 7 and set 5 in mixed pairs (the owner's order F27: "the slalom also with set 5 in pairs"): the slalom twice under each of 7, 5, 5 and 7, then turns on
    /// the spot and the tight curves under set 7. About 6.5 minutes. (Simulated with flight 10's numbers, set 5 falls in about one slalom in thirty: such a block breaks
    /// off, and the run goes on at the next one.)
    /// </summary>
    public static TestPattern Flight11SevenAndFive { get; } = OfFlight11("run B, set 7 and set 5",
    [
        Stand(2),
        .. new[] { 7, 5, 5, 7 }.SelectMany(set => Block10(string.Create(System.Globalization.CultureInfo.InvariantCulture, $"the slalom, set {set}"), 2, 3, set, [.. Slalom11, .. Slalom11])),
        .. Block10("turns on the spot", 3, 1, 7, Spot10), .. Block10("tight curves", 2, 3, 7, [.. Curves11, .. Mirror(Curves11)]), Stand(1),
    ]);

    /// <summary>Run C, the free ride: every trick four times over, to the left and to the right in turn, turns on the spot between. About 8 minutes; flown again until the battery is low.</summary>
    public static TestPattern Flight11FreeRide { get; } = OfFlight11("run C, the free ride",
    [
        Stand(2),
        .. Enumerable.Range(0, 4).SelectMany(k => (PatternStep[])[.. Block10("the ride", 2, 3, 7, k % 2 == 0 ? Ride11 : Mirror(Ride11)), .. (k < 3 ? Block10("turns on the spot", 3, 1, 7, Spot10) : [])]),
        Stand(1),
    ]);

    /// <summary>What flight 11 flies (the owner's order F27): three long runs, one start each, set 7 throughout but for run B's pairs.</summary>
    public static IReadOnlyList<TestPattern> Flight11Day { get; } = [Flight11ArcsAndRoom, Flight11SevenAndFive, Flight11FreeRide];

    /// <summary>Flown after them until the battery no longer arms: the free ride, again and again.</summary>
    public static IReadOnlyList<TestPattern> Flight11DayAgain { get; } = [.. Enumerable.Repeat(Flight11FreeRide, 8)];

    // ---- flight 12, the breaking point: open firmware 3.7.0 (the owner's order F28, 2026-12-30; docs/firmware/history/FLIGHT-12.md; the same steps as algorithm/live/day.py, flight12 and LADDERS).
    // Every run begins at the rear centre. Run A: the best of set 8 at speed, begun with the drive's sound at 20 and at 10 kHz. Run B, the limit run: five ladders, each rung a block that
    // tells its limit (command 69), does its trick, ends the limit and comes home. Run C: the free ride, leaning at 80 % of what B held. ----

    /// <summary>The hold's set that leans (3.7.0).</summary>
    private const int Lean = 8;

    private static TestPattern OfFlight12(string name, IReadOnlyList<PatternStep> steps, int fallsMost = 0) =>
        new($"Flight 12: {name}", LongRunLimit, 3, steps)
        {
            Approval = FlightApproval, OfFlight4s = true, FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithLean, Place = MiddleBack, FallsMost = fallsMost,
        };

    private static PatternStep Limit(int what, int value) => new(PatternAction.Limit, Amount: (what << 8) | value);

    private static readonly PatternStep NoLimit = Limit(0, 0);

    private static PatternStep LimitOf(int what, string ladder, string? also = null) => new(PatternAction.Limit, Amount: what << 8) { OfLadder = ladder, AlsoLadder = also };

    private static PatternStep Pwm(int kHz) => new(PatternAction.Pwm, Amount: kHz);

    /// <summary>The drive's PWM as the rest of the flight has it: 20 kHz, or 10 once the owner's order for flight 12 asks for it (<see cref="SafetyController.RestPwm"/>). Told only if the robot has another.</summary>
    private static readonly PatternStep RestPwm = Pwm(0);

    private static string Words(FormattableString text) => text.ToString(CultureInfo.InvariantCulture);

    /// <summary>The ladders of run B, by the names the app says and counts them under (the hard stop has two: from full speed and from a slow roll).</summary>
    public const string LadderStop = "the hard stop", LadderSlow = "the slow stop", LadderLong = "the long lean", LadderSpeed = "the circle at speed", LadderTight = "the tightest circle", LadderCatch = "the catch";

    /// <summary>A rung: its name is said, it stands 2 s, tells its laws and set 8, then its limit and its trick; the limit ends before it comes home.</summary>
    private static PatternStep[] Rung12(string ladder, string name, int rung, int drives, params PatternStep[] moves) =>
    [
        new(PatternAction.Stand, TimeSpan.FromSeconds(2)) { Block = $"{ladder}, {name}", Ladder = ladder, Rung = rung }, Laws(1, drives), new(PatternAction.Hold, Amount: Lean), Radius(0), RestPwm,
        .. moves, Rolled, NoLimit, ComeHome,
    ];

    /// <summary>Full speed, then the order to go back.</summary>
    private static readonly PatternStep[] Stop12 = [Roll(32, 1.6), Roll(-10, 1.0)];

    /// <summary>Out, back at full speed, and in the middle of that the order forward: one long lean.</summary>
    private static readonly PatternStep[] Long12 = [Roll(32, 2.4), Rolled, Roll(-28, 1.5), Roll(14, 1.6)];

    /// <summary>31 cm ahead first: the wall behind is 50 cm away.</summary>
    private static readonly PatternStep Ahead12 = Way(6);

    private static readonly PatternStep[] Circle12 = [Roll(6), Arc(360)];

    /// <summary>
    /// F28, part D: the wheels' purse is planned before a circle begins. A full circle to the left takes A + B down by 60 to 150 units and one to the right takes it up
    /// by 130 to 200, and the wheels have 160 to 170 either way: begun from where the move before left them, 14 and 15 of 64 simulated circles came round whole. A half
    /// turn on the spot the other way first winds A + B about 100 units to the far side: 41 and 48 of 64. So a circle to the left is begun 83 cm ahead, with a half
    /// turn to the right: the robot then faces the start, and comes round towards it. <see cref="Mirror"/> makes it a circle to the right.
    /// </summary>
    private static PatternStep[] Wound(params PatternStep[] moves) => [Way(16), Turn(-180), .. moves];

    /// <summary>
    /// The gate after part 4: a stop that fails ends at the wheel-speed stop rolling backwards at 0.7 to 0.86 m/s, 60 to 84 cm behind where it began (simulated), and
    /// the wall behind the start is 50 cm away. So a stop begins 62 cm ahead (the ride's; a ladder's: below), and its limit is told there, standing.
    /// </summary>
    private static readonly PatternStep Back12 = Way(12);

    /// <summary>
    /// The owner, 2026-12-31: in a limit run the robot's wheel-speed stop is at 95 and 70 counts a tick, not 70 and 52. A stop that fails now rolls back faster and
    /// further before something ends it (0.95 to 0.99 m/s; begun 62 cm ahead it came 58 to 60 cm behind the start, simulated). So a ladder's stop begins 125 cm ahead.
    /// </summary>
    private static readonly PatternStep BackB12 = Way(24);

    /// <summary>
    /// To lean back the wheel first runs ahead, by about 2.5 counts a tick for each degree (simulated). Until the owner's decision of 2026-12-31 the wheel-speed stop
    /// ended most rungs; with a limit run's own (SF-5 at 70 and 95) the body does, or the motor at its end, and the hard stop has a rung of 20 degrees. The stop is
    /// also flown from a slow roll (driving law 2, 0.33 m/s), where the wheel has room for more lean.
    /// </summary>
    private static readonly PatternStep[] Ladders12 =
    [
        .. new[] { 12, 14, 16, 18, 20 }.SelectMany(v => Rung12(LadderStop, Words($"{v} degrees"), v, 3, [BackB12, Limit(1, v), .. Stop12])),
        .. new[] { 14, 17, 20, 23 }.SelectMany(v => Rung12(LadderSlow, Words($"{v} degrees"), v, 2, [BackB12, Limit(1, v), .. Stop12])), // (26: as 23, simulated; the run has twelve minutes)
        .. new[] { 12, 14, 16, 18, 20 }.SelectMany(v => Rung12(LadderLong, Words($"{v} degrees"), v, 3, [Limit(1, v), .. Long12])),
        .. new[] { 8, 10, 11 }.SelectMany(v => Rung12(LadderSpeed, Words($"{v} degrees"), v, 3, Wound([Radius(20), Limit(2, v), .. Circle12]))),
        .. new[] { (Cm: 15, Lean: 14), (Cm: 12, Lean: 18) }.SelectMany(x =>
            Rung12(LadderTight, Words($"{x.Cm} centimetres"), x.Lean, 3, Mirror(Wound([Radius(x.Cm), Limit(2, x.Lean), .. Circle12])))), // (to the right: the ladder before it turns left)
        .. new[] { 30, 40, 50, 60, 70, 80, 100 }.SelectMany(v => Rung12(LadderCatch, Words($"{v / 10} degrees"), v / 10, 1, [Limit(3, v), Stand(3), Limit(3, v), Stand(3)])),
    ];

    /// <summary>Ten seconds of standing first (the owner, 2026-12-31: "if 20 kHz makes the robot stand rougher than 10, fly the rest at 10"): the two are compared on it.</summary>
    private static readonly PatternStep[] Sound12 = [Stand(10), Roll(16, 1.4), Rolled, Roll(-16, 1.4), Rolled];

    /// <summary>A curve of 90° at 0.5 m/s rolls out 60 to 70 cm to its side (simulated), and the landing has 65: a step of 21 cm to the other side first.</summary>
    private static readonly PatternStep[] Curves12 = [.. new[] { 20, 15 }.SelectMany(cm => new[] { Turn(-90), Way(4), Turn(90), Radius(cm), Roll(6, 0.5), Arc(90) }.Concat(Home10))];

    private static readonly PatternStep[] Circles12 = [.. new[] { 20, 15 }.SelectMany(cm => Wound([Radius(cm), .. Circle12]).Concat(Home10))];

    private static readonly PatternStep[] Circles12Right = Mirror(Circles12);

    /// <summary>Two circles as one arc: it gets faster round them, and leans more. Its wheels wound first, as a circle's.</summary>
    private static readonly PatternStep[] Spiral12 = [.. Wound([Radius(20), Roll(8), Arc(360, more: true), Arc(360)]), .. Home10];

    /// <summary>The ride: its full turn on the spot winds the wheels for a circle the other way (part D), 31 cm ahead; its stop begins 62 cm ahead (the gate).</summary>
    private static readonly PatternStep[] Ride12 =
    [
        Roll(28, 1.6), Rolled, Roll(-28, 1.6), .. Home10, .. Slalom11, Ahead12, Turn(360), .. Mirror([Radius(20), .. Circle12]), .. Home10,
        Back12, .. Stop12, .. Home10, .. Long12, .. Home10,
    ];

    /// <summary>What a ride leans by: front to back by the lower of the hard stop's and the long lean's ladders, into an arc by the circle at speed's.</summary>
    private static readonly PatternStep[] RideLimits12 = [LimitOf(1, LadderStop, LadderLong), LimitOf(2, LadderSpeed)];

    /// <summary>
    /// Run A, the best of set 8 at speed: the drive's sound at 20 and at 10 kHz (the owner: "a frame that switches 10 and 20 for a comparison by ear"), hard stops, the long
    /// lean, the slalom, tight curves, turns on the spot, circles each way, the spiral. About 8 minutes. Three blocks that broke off end it, and run B follows (the
    /// owner, 2026-12-31: "if run A breaks off three blocks, go on to run B all the same: run B is the purpose of the day").
    /// </summary>
    public static TestPattern Flight12Best { get; } = OfFlight12("run A, the best of set 8",
    [
        Stand(2), .. Block10("the sound at 20 kilohertz", 1, 3, Lean, [Pwm(20), .. Sound12]), .. Block10("the sound at 10 kilohertz", 1, 3, Lean, [Pwm(10), .. Sound12]),
        .. Block10("hard stops", 1, 3, Lean, [RestPwm, .. Stop12, .. Home10, .. Stop12, .. Home10, .. Stop12, .. Home10]), .. Block10("the long lean", 1, 3, Lean, [RestPwm, .. Long12, .. Home10, .. Long12]),
        .. Block10("the slalom", 2, 3, Lean, [RestPwm, .. Slalom11, .. Slalom11]), .. Block10("tight curves", 2, 3, Lean, [RestPwm, .. Curves12, .. Mirror(Curves12)]), .. Block10("turns on the spot", 3, 1, Lean, [RestPwm, .. Spot10]),
        .. Block10("circles to the left", 1, 3, Lean, [RestPwm, .. Circles12]), .. Block10("circles to the right", 1, 3, Lean, [RestPwm, .. Circles12Right]),
        .. Block10("the spiral", 1, 3, Lean, [RestPwm, Turn(90), Way(4), Turn(-90), .. Spiral12, Turn(-90), Way(4), Turn(90), .. Mirror(Spiral12)]), Stand(1), // (each reaches 70 to 100 cm to its side, simulated: a step of 21 cm the other way first)
    ], fallsMost: 3);

    /// <summary>
    /// Run B, the limit run (the owner's approval F28: "LIMIT RUNS only ...: the robot's lean stop at 30 degrees front to back and 25 sideways ... Falls are the purpose
    /// there"; "a ladder for each of hard stop, long lean, circle at growing speed, tightest circle, sideways catch on the spot: harder step by step until it fails twice,
    /// then the next; at most 12 falls"). 26 rungs in six ladders, the first of each where set 8 leans by itself; 11.5 minutes if none fails, which the simulation expects of no
    /// ladder front to back. (The owner, 2026-12-31: in a limit run the robot's wheel-speed stop is at 95 and 70 counts a tick; the hard stop goes to 20 degrees, the slow
    /// stop to 23, and both begin 125 cm ahead.)
    /// </summary>
    public static TestPattern Flight12Limits { get; } = OfFlight12("run B, the limit run", [Stand(2), .. Ladders12, Stand(1)], fallsMost: 12);

    /// <summary>
    /// Run C, the free ride, "leaning at 80 % of what B held": each ride tells the lean front to back by the hard stop's and the long lean's ladders (the lower one, and
    /// <see cref="RideLeanMost"/> degrees at most) and the lean into an arc by the circle at speed's, at its beginning and again after every "come home", which ends a limit
    /// run. What a ladder held counts here only below its first rung that broke. About 5 minutes; flown again until the battery is low.
    /// </summary>
    public static TestPattern Flight12FreeRide { get; } = OfFlight12("run C, the free ride",
    [
        Stand(2),
        .. Block10("the ride", 2, 3, Lean, [RestPwm, .. Told(RideLimits12, Ride12)]), .. Block10("turns on the spot", 3, 1, Lean, [RestPwm, .. Spot10]),
        .. Block10("the ride", 2, 3, Lean, [RestPwm, .. Told(RideLimits12, Mirror(Ride12))]), Stand(1),
    ]);

    /// <summary>What flight 12 flies (the owner's order F28): the best of set 8, the limit run, the free ride.</summary>
    public static IReadOnlyList<TestPattern> Flight12Day { get; } = [Flight12Best, Flight12Limits, Flight12FreeRide];

    /// <summary>Flown after them until the battery no longer arms: the free ride, again and again.</summary>
    public static IReadOnlyList<TestPattern> Flight12DayAgain { get; } = [.. Enumerable.Repeat(Flight12FreeRide, 12)];

    // ---- flight 13, lean and spin: open firmware 3.8.0 (the owner's order F29, 2026-12-31; docs/firmware/history/FLIGHT-13.md). Every run begins at the rear centre, and every
    // block tells the landing again: the fence is the firmware's, and it must also stand after a power cycle in mid-flight. Run A: standing and a leg at 20, 10, 10 and
    // 20 kHz, then the largest lean by the speed it is asked from. Run B: circles at growing lean, each way, and circles on end. Run C: the catch, spins on the spot at
    // growing rate, dials moved in pairs, and what flight 12's run A never flew. Run D: the free ride. ----

    /// <summary>The hold's set of 3.8.0: the fence's ride.</summary>
    private const int Rides9 = 9;

    private static PatternStep Dial(int which, int value) => new(PatternAction.Dial, Amount: (which << 8) | value);

    /// <summary>Every rule as built again (<c>6C FF FF</c>): what a block before it moved, or a block that broke off left. The landing stays.</summary>
    private static readonly PatternStep AsBuilt = Dial(255, 255);

    /// <summary>
    /// The landing, from the rear centre (the owner: 3.65 by 1.3 m; "There is cardboard along both sides now: count 5 cm less on each"): 315 cm ahead, 45 cm behind
    /// (the wall is at 50), 60 cm to either side, in steps of 5 cm.
    /// </summary>
    private static readonly PatternStep[] Landing13 = [Dial(12, 63), Dial(13, 9), Dial(14, 12), Dial(15, 12)];

    private static TestPattern OfFlight13(string name, IReadOnlyList<PatternStep> steps, int fallsMost = 0) =>
        new($"Flight 13: {name}", LongRunLimit, 3, steps)
        {
            Approval = FlightApproval, OfFlight4s = true, FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithFence, Place = MiddleBack, FallsMost = fallsMost,
        };

    /// <summary>A block of flight 13: its name is said, it stands 2 s, tells its laws, its set, the landing and "every rule as built", does its moves and comes home.</summary>
    private static PatternStep[] Block13(string name, int turns, int drives, int set, params PatternStep[] moves) =>
        [new(PatternAction.Stand, TimeSpan.FromSeconds(2)) { Block = name }, Laws(turns, drives), new(PatternAction.Hold, Amount: set), Radius(0), .. Landing13, AsBuilt, .. moves, Rolled, ComeHome];

    /// <summary>A rung of flight 13, under set 9: as a block, with its limit ended before it comes home.</summary>
    private static PatternStep[] Rung13(string ladder, string name, int rung, int turns, int drives, params PatternStep[] moves) =>
    [
        new(PatternAction.Stand, TimeSpan.FromSeconds(2)) { Block = $"{ladder}, {name}", Ladder = ladder, Rung = rung }, Laws(turns, drives), new(PatternAction.Hold, Amount: Rides9), Radius(0),
        RestPwm, .. Landing13, AsBuilt, .. moves, Rolled, NoLimit, ComeHome,
    ];

    /// <summary>The ladders of flight 13, by the names the app says and counts them under.</summary>
    public const string LadderLean0 = "the lean from standing", LadderLean15 = "the lean from 0.15", LadderLean25 = "the lean from 0.25", LadderLean35 = "the lean from 0.35",
        LadderLean50 = "the lean from 0.5", LadderLeft = "the circle to the left", LadderRight = "the circle to the right";

    /// <summary>
    /// A rung of "the largest lean from ..." as algorithm/live/ladder.py flies it: the sprint's speed by its dial (counts a tick: 11, 19, 26, 38 are 0.15, 0.25, 0.35
    /// and 0.5 m/s), the lean told, 2 s forward, then the order back: the lean is the one that turns it round. From standing: the lean told, and a leg is ordered.
    /// The dial goes back with the next block's "every rule as built": a dial is told standing.
    /// </summary>
    private static PatternStep[] LeanRung13(string ladder, int counts, int lean) =>
        Rung13(ladder, Words($"{lean} degrees"), lean, 1, 3, counts == 0 ? [Limit(1, lean), Roll(16, 1.2)] : [Dial(7, counts), Limit(1, lean), Roll(40, 2.0), Roll(-10, 1.0)]);

    private static readonly PatternStep[] Leans13 =
    [
        .. new[] { 8, 12 }.SelectMany(v => LeanRung13(LadderLean0, 0, v)),
        .. new[] { 12, 16 }.SelectMany(v => LeanRung13(LadderLean15, 11, v)),
        .. new[] { 14, 18 }.SelectMany(v => LeanRung13(LadderLean25, 19, v)),
        .. new[] { 16, 20 }.SelectMany(v => LeanRung13(LadderLean35, 26, v)),
        .. new[] { 16, 20 }.SelectMany(v => LeanRung13(LadderLean50, 38, v)),
    ];

    /// <summary>Twenty seconds of standing, then a leg there and back: the drive at one PWM rate (the owner: "20, 10, 10, 20 kHz standing and driving").</summary>
    private static PatternStep[] Rate13(int kHz) =>
        Block13(Words($"standing and a leg at {kHz} kilohertz"), 1, 3, Rides9, [Pwm(kHz), Stand(20), Roll(16, 1.4), Rolled, Roll(-16, 1.4)]);

    /// <summary>
    /// A circle's beginning on a landing 1.2 m wide (flight 13's plan, simulated: the fence, which counts in how unsure the place is, ended circles begun on the
    /// middle line): a step of 16 cm to the side first, so that the circle's middle is on the landing's; then 125 cm ahead and the half turn on the spot the other
    /// way that winds the reaction wheels, as on flight 12. It goes round towards home, and what it rolls on after it has room there.
    /// </summary>
    private static PatternStep[] Wound13(params PatternStep[] moves) => [Turn(90), Way(3), Turn(-90), Way(24), Turn(-180), .. moves];

    /// <summary>
    /// Circles at growing speed: under set 9 the lean told is what the circle makes (the radius told is the widest; it goes round tighter while it is slow and gets
    /// faster until its own radius leans so).
    /// </summary>
    private static readonly PatternStep[] Circles13 =
    [
        .. new[] { 8, 10, 12, 14 }.SelectMany(v => Rung13(LadderLeft, Words($"{v} degrees"), v, 1, 3, Wound13([Radius(15), Limit(2, v), .. Circle12]))),
        .. new[] { 8, 10, 12, 14 }.SelectMany(v => Rung13(LadderRight, Words($"{v} degrees"), v, 1, 3, Mirror(Wound13([Radius(15), Limit(2, v), .. Circle12])))),
    ];

    /// <summary>Until the drive is over, for four minutes at most: an arc in rounds takes that long (the firmware gives it five).</summary>
    private static readonly PatternStep RolledLong = new(PatternAction.Rolled, TimeSpan.FromSeconds(240));

    /// <summary>
    /// As many circles on end as it can: ten full turns to the left ordered at once, 2.6 s into a drive. Set 9 flies them as half rounds at speed with a straight at a
    /// crawl after each, until the tyre's pull has brought A + B back (CT-66): a track about 1.4 m long and 0.3 m wide. A step of 16 cm to the right and 62 cm ahead
    /// first, so that the track lies on the landing's middle and its near end in front of home. The firmware ends it by its wheels, by its fence or after ten.
    /// </summary>
    private static readonly PatternStep[] Rounds13 = [Turn(-90), Way(3), Turn(90), Way(12), Radius(15), Roll(40, 2.6), .. Enumerable.Repeat(Arc(360, more: true), 9), Arc(360), RolledLong];

    /// <summary>
    /// The slalom as one path: its four turns are sent at once, and set 9 begins each as the one before ends (CT-65). With a radius of 20 cm it is over 1.4 m
    /// ahead and a hand's width to the left, where the fence still has room to either side (with 30 cm it ended 2 m ahead, 30 cm to the left: simulated).
    /// </summary>
    private static readonly PatternStep[] Slalom13 = [Radius(20), Roll(22, 0.6), Arc(45, more: true), Arc(-90, more: true), Arc(90, more: true), Arc(-45), .. Home10];

    /// <summary>To and fro at full speed, then a hard stop begun 62 cm ahead: what a pair of dials is flown on.</summary>
    private static readonly PatternStep[] Pair13 = [Roll(28, 1.6), Rolled, Roll(-28, 1.6), .. Home10, Back12, .. Stop12];

    private static readonly PatternStep[] Ride13 =
    [
        Roll(28, 1.6), Rolled, Roll(-28, 1.6), .. Home10, .. Slalom13, .. Wound13([Radius(15), .. Circle12]), .. Home10,
        Back12, .. Stop12, .. Home10, .. Long12, .. Home10,
    ];

    /// <summary>What a ride leans by: 14 degrees front to back and 10 into an arc, told at its beginning and again after every "come home", which ends a limit run.</summary>
    private static readonly PatternStep[] RideLimits13 = [Limit(1, 14), Limit(2, 10)];

    /// <summary>Run A, the drive and the lean: standing and a leg at 20, 10, 10 and 20 kHz, then ten rungs of "the largest lean" from standing and from four speeds. About 8 minutes.</summary>
    public static TestPattern Flight13Lean { get; } = OfFlight13("run A, the drive and the lean",
        [Stand(2), .. Rate13(20), .. Rate13(10), .. Rate13(10), .. Rate13(20), .. Leans13, Stand(1)], fallsMost: 10);

    /// <summary>Run B, circles: four rungs of lean each way (to the right: what flight 12's run A never flew), two circles as one arc each way (flight 12's spiral), then as many circles on end as it can. About 10 minutes.</summary>
    public static TestPattern Flight13Circles { get; } = OfFlight13("run B, circles",
    [
        Stand(2), .. Circles13,
        .. Block13("two circles as one, to the left", 1, 3, Rides9, Wound13([Radius(20), Roll(8), Arc(360, more: true), Arc(360)])),
        .. Block13("two circles as one, to the right", 1, 3, Rides9, Mirror(Wound13([Radius(20), Roll(8), Arc(360, more: true), Arc(360)]))),
        .. Block13("circles on end", 1, 3, Rides9, Rounds13), Stand(1),
    ], fallsMost: 8);

    /// <summary>
    /// Run C: the catch with the higher wheel stop (tips of 6 to 10 degrees), spins on the spot at growing rate (the three turning laws), dials moved in pairs (as
    /// built, moved, moved, as built: the planned lean and the room kept on to and fro and a hard stop, then how quickly an arc gets fast on the slalom, which
    /// flight 12's run A never flew). About 8 minutes.
    /// </summary>
    public static TestPattern Flight13Rest { get; } = OfFlight13("run C, the catch, spins and dials",
    [
        Stand(2),
        .. new[] { 60, 70, 80, 100 }.SelectMany(v => Rung13(LadderCatch, Words($"{v / 10} degrees"), v / 10, 1, 1, [Limit(3, v), Stand(3), Limit(3, v), Stand(3)])),
        .. Block13("spins on the spot, slow", 1, 1, Rides9, Turns(360, -360)), .. Block13("spins on the spot, brisk", 2, 1, Rides9, Turns(360, -360)),
        .. Block13("spins on the spot, fast", 3, 1, Rides9, Turns(360, -360, 360, -360)),
        .. Block13("to and fro and a stop, as built", 1, 3, Rides9, Pair13), .. Block13("the same, leaning 14 degrees", 1, 3, Rides9, [Dial(11, 14), Dial(6, 3), .. Pair13]),
        .. Block13("the same, leaning 14 degrees", 1, 3, Rides9, [Dial(11, 14), Dial(6, 3), .. Pair13]), .. Block13("to and fro and a stop, as built", 1, 3, Rides9, Pair13),
        .. Block13("the slalom, as built", 2, 3, Rides9, [.. Slalom13, .. Slalom13]), .. Block13("the slalom, quicker into the arc", 2, 3, Rides9, [Dial(9, 24), Dial(8, 56), .. Slalom13, .. Slalom13]),
        .. Block13("the slalom, quicker into the arc", 2, 3, Rides9, [Dial(9, 24), Dial(8, 56), .. Slalom13, .. Slalom13]), .. Block13("the slalom, as built", 2, 3, Rides9, [.. Slalom13, .. Slalom13]),
        Stand(1),
    ], fallsMost: 8);

    /// <summary>Run D, the free ride with everything: to and fro, the slalom as one path, a full turn and a circle, a hard stop, the long lean; turns on the spot under the fast law; the ride mirrored. Flown again until the battery is low.</summary>
    public static TestPattern Flight13FreeRide { get; } = OfFlight13("run D, the free ride",
    [
        Stand(2),
        .. Block13("the ride", 3, 3, Rides9, [RestPwm, .. Told(RideLimits13, Ride13)]), .. Block13("turns on the spot", 3, 1, Rides9, Spot10),
        .. Block13("the ride", 3, 3, Rides9, [RestPwm, .. Told(RideLimits13, Mirror(Ride13))]), Stand(1),
    ]);

    // On the day (2027-01-01) the fence ended 7 of run B's 8 circles and both of its spirals before they began: its doubt of the heading grows with the time and with
    // all that was turned (4 degrees at the start, near 20 after four circles), and the plan's simulation had begun every block fresh. So run B's blocks are flown
    // again one to a start: the same steps, the same frames, the same stops.
    private static TestPattern Short13(string name, params PatternStep[] block) => OfFlight13($"short, {name}", [Stand(2), .. block, Stand(1)]);

    private static TestPattern ShortCircle13(bool right, int lean)
    {
        PatternStep[] moves = Wound13([Radius(15), Limit(2, lean), .. Circle12]);
        return Short13($"the circle {(right ? "right" : "left")} {lean}", Rung13(right ? LadderRight : LadderLeft, Words($"{lean} degrees"), lean, 1, 3, right ? Mirror(moves) : moves));
    }

    /// <summary>Run B again, one block to a start, what is asked for most first: circles at 12 degrees, circles on end, then the other leans and two circles as one.</summary>
    public static IReadOnlyList<TestPattern> Flight13Short { get; } =
    [
        ShortCircle13(false, 12), ShortCircle13(true, 12), Short13("circles on end", Block13("circles on end", 1, 3, Rides9, Rounds13)),
        ShortCircle13(false, 14), ShortCircle13(true, 10), ShortCircle13(false, 10), ShortCircle13(true, 14),
        Short13("two circles left", Block13("two circles as one, to the left", 1, 3, Rides9, Wound13([Radius(20), Roll(8), Arc(360, more: true), Arc(360)]))),
        Short13("two circles right", Block13("two circles as one, to the right", 1, 3, Rides9, Mirror(Wound13([Radius(20), Roll(8), Arc(360, more: true), Arc(360)])))),
        ShortCircle13(true, 8),
    ];

    /// <summary>What flight 13 flies (the owner's order F29): the drive and the lean, circles, the catch with spins and dials, the free ride.</summary>
    public static IReadOnlyList<TestPattern> Flight13Day { get; } = [Flight13Lean, Flight13Circles, Flight13Rest, Flight13FreeRide];

    /// <summary>Flown after them until the battery no longer arms: the free ride, again and again.</summary>
    public static IReadOnlyList<TestPattern> Flight13DayAgain { get; } = [.. Enumerable.Repeat(Flight13FreeRide, 12)];

    // ---- flight 14, silk and long runs: open firmware 3.9.0 (the owner's order F30, 2027-01-01; docs/firmware/history/FLIGHT-14-F30.md; algorithm/live/flight14.py flies the same
    // blocks whole). One start a run, twelve minutes a run, every block with its question; standing between the moves gathers data too. No block is a limit run:
    // nothing here falls on purpose. No frame is new but set 10's own; every block tells the landing, as on flight 13. ----

    /// <summary>The hold's set of 3.9.0: silk.</summary>
    private const int Silk10 = 10;

    private static TestPattern OfFlight14(string name, IReadOnlyList<PatternStep> steps) =>
        new($"Flight 14: {name}", LongRunLimit, 3, steps)
        {
            Approval = FlightApproval, OfFlight4s = true, FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithSilk, Place = MiddleBack,
        };

    /// <summary>Forty seconds of standing at the beginning of a run: the calm, and the gyro's zero while the sensor is cold.</summary>
    private static readonly PatternStep[] Calm14 = Block13("the calm", 1, 3, Silk10, Stand(40));

    /// <summary>
    /// The endless eight (3.9.0, set 10, CT-69), by frames the app had: 31 cm ahead, half round on the spot against the first circle (that winds the reaction wheels
    /// the way the circle unwinds them), a radius of 15 cm, a drive by distance, and three full circles asked in turn while it rolls: the third says "on and on".
    /// The robot flies circle after circle through one crossing, a little more lean each lap, says each lap (note 36) and ends the figure and the drive by itself
    /// when its wheels have no room for the next circle; "come home" ends it too. Then twenty seconds of standing.
    /// </summary>
    private static PatternStep[] Eight14(bool right)
    {
        PatternStep[] moves = [Way(6), Turn(-180), Stand(2), Radius(15), Roll(40, 0.3), Arc(360, more: true), Arc(-360, more: true), Arc(360, more: true), RolledLong, Stand(20)];
        return Block13(right ? "the eight, right first" : "the eight, left first", 2, 3, Silk10, right ? Mirror(moves) : moves);
    }

    /// <summary>Four drives to a mark, each with fifteen seconds of standing on it, under one set: the calm after a drive is where 3.8.0 pushed (set 9), and where set 10 stays.</summary>
    private static PatternStep[] Marks14(int set) => Block13(Words($"to a mark and stand, set {set}"), 1, 3, set,
        [Roll(12, 1.0), Rolled, Stand(15), Roll(-6, 0.8), Rolled, Stand(15), Roll(10, 0.9), Rolled, Stand(15), Roll(-16, 1.2), Rolled, Stand(15)]);

    /// <summary>A tight circle each way, 42 cm ahead: does a circle of 15 cm end on its target, is the fence silent near home?</summary>
    private static readonly PatternStep[] Circles14 = Block13("a tight circle each way", 2, 3, Silk10,
        [Way(8), Radius(15), Roll(6), Arc(360), Rolled, Stand(10), Roll(-6), Rolled, Roll(6), Arc(-360), Rolled, Stand(10)]);

    /// <summary>
    /// An S of two arcs as one path. (Flight 13's slalom of four arcs is not in the day: simulated, 3.9.0's fence, which judges where an arc would roll on to also
    /// while another waits, ended it every time, mostly falsely. The S is flown once, to see that on the floor.)
    /// </summary>
    private static readonly PatternStep[] S14 = Block13("an S of two arcs", 2, 3, Silk10, [Radius(20), Roll(16, 0.6), Arc(45, more: true), Arc(-45), Rolled, Stand(10)]);

    /// <summary>Two metres out and back, with ten seconds of standing at each end: is the doubt of the heading right late in a run?</summary>
    private static readonly PatternStep[] Leg14 = Block13("the long leg", 1, 3, Silk10, [Roll(40, 2.6), Rolled, Stand(10), Roll(-40, 2.6), Rolled, Stand(10)]);

    /// <summary>A full turn each way on the spot.</summary>
    private static readonly PatternStep[] Spins14 = Block13("spins on the spot", 2, 1, Silk10, [Turn(360), Stand(5), Turn(-360), Stand(5)]);

    /// <summary>Run A, the eight first (the cold run: the doubt of the heading grows all run, so the eights come while the fence has room): the calm, four eights, a tight circle each way, spins, drives to a mark under sets 10 and 9, the long leg. About 10 minutes.</summary>
    public static TestPattern Flight14Eights { get; } = OfFlight14("run A, the eight first",
        [Stand(2), .. Calm14, .. Eight14(false), .. Eight14(true), .. Eight14(false), .. Eight14(true), .. Circles14, .. Spins14, .. Marks14(Silk10), .. Marks14(Rides9), .. Leg14, Stand(1)]);

    /// <summary>Run B, silk: the calm, two eights, drives to a mark under sets 10, 9, 9 and 10 (the same battery and warmth for both), a tight circle each way, the long leg. About 10 minutes.</summary>
    public static TestPattern Flight14Silk { get; } = OfFlight14("run B, silk",
        [Stand(2), .. Calm14, .. Eight14(false), .. Eight14(true), .. Marks14(Silk10), .. Marks14(Rides9), .. Marks14(Rides9), .. Marks14(Silk10), .. Circles14, .. Leg14, Stand(1)]);

    /// <summary>Run C, the ride: the calm, two eights, the long leg, a tight circle each way, an S, two eights, spins, drives to a mark, the long leg. Flown again until the battery no longer arms.</summary>
    public static TestPattern Flight14Ride { get; } = OfFlight14("run C, the ride",
        [Stand(2), .. Calm14, .. Eight14(false), .. Eight14(true), .. Leg14, .. Circles14, .. S14, .. Eight14(false), .. Eight14(true), .. Spins14, .. Marks14(Silk10), .. Leg14, Stand(1)]);

    /// <summary>What flight 14 flies (the owner's order F30): the eight first, silk, the ride.</summary>
    public static IReadOnlyList<TestPattern> Flight14Day { get; } = [Flight14Eights, Flight14Silk, Flight14Ride];

    /// <summary>Flown after them until the battery no longer arms: the ride, again and again.</summary>
    public static IReadOnlyList<TestPattern> Flight14DayAgain { get; } = [.. Enumerable.Repeat(Flight14Ride, 12)];

    // ---- flight 14 anew, the map and the ring: open firmware 3.9.1 (the owner's order F32 and its change, 2027-01-01; docs/firmware/FLIGHT-14.md;
    // algorithm/live/flight14.py flies the same blocks whole, walk.py the walk). ONE start: the safe zone run, the calm, the ring from large to small, drives to a
    // mark, the ring told faster, then the best of it again; home and the question between the blocks. Each block has its question, its number and when the
    // answer is sure, and is left out once it is. One run may last 45 minutes. No block is a limit run: nothing here falls on purpose. The frames: the set's
    // own (67 01 0B), three radii (67 02 28, 23, 19), and 6A with three zeros when the owner says "home, and straight". ----

    /// <summary>The hold's set of 3.9.1: the map and the ring.</summary>
    private const int Map11 = 11;

    /// <summary>The fence's four sides as the safe zone has them when the step is sent; for the walk the two sides wider.</summary>
    private static readonly PatternStep[] Zone14 = [Dial(12, 0), Dial(13, 0), Dial(14, 0), Dial(15, 0)];

    private static readonly PatternStep[] ZoneWider14 = [Dial(12, 0), Dial(13, 0), Dial(14, 0) with { Wider = SafeZone.WalkWider }, Dial(15, 0) with { Wider = SafeZone.WalkWider }];

    /// <summary>"Am I home and straight?": five seconds for a key.</summary>
    private static readonly PatternStep AskHome = new(PatternAction.AskHome, TimeSpan.FromSeconds(5));

    /// <summary>A block of flight 14: its name is said, it stands 2 s, tells its laws, set 11, the zone's four sides and "every rule as built", does its moves, comes home and asks.</summary>
    private static PatternStep[] Block14(string name, string question, int sure, int turns, int drives, PatternStep[] moves, int rounds = 0) =>
    [
        new(PatternAction.Stand, TimeSpan.FromSeconds(2)) { Block = name, Question = question, Sure = sure, Rounds = rounds }, Laws(turns, drives), new(PatternAction.Hold, Amount: Map11), Radius(0),
        .. Zone14, AsBuilt, .. moves, Rolled, ComeHome, AskHome,
    ];

    /// <summary>
    /// The safe zone run: the legs of <see cref="SafeZone.Legs"/>, each with its turn before it and its side said; turning law 1, the sprint's law at 0.2 m/s,
    /// the far side at 0.16. The small rectangle is walked only while the zone is not confirmed; the full one at the start of every run, and it ends at home,
    /// with the zone kept and the question.
    /// </summary>
    private static PatternStep[] Walk14(bool small)
    {
        var legs = SafeZone.Legs.Select((leg, k) => (leg, k)).Where(x => x.leg.Small == small).ToArray();
        var slow = legs.FirstOrDefault(x => x.leg.Slow).k;
        return
        [
            new(PatternAction.Stand, TimeSpan.FromSeconds(2))
            {
                Block = small ? "the safe zone run, the small rectangle" : "the safe zone run",
                Question = "Is the zone free, and does the robot's own count hold along its edge?", OnlyUnconfirmed = small,
            },
            Laws(1, 3), new(PatternAction.Hold, Amount: Map11), Radius(0), .. ZoneWider14, AsBuilt, Dial(7, SafeZone.WalkSpeed),
            .. legs.SelectMany(x => (PatternStep[])
            [
                .. x.leg.TurnBefore != 0 ? (PatternStep[])[Turn(x.leg.TurnBefore) with { Says = x.leg.Says }] : [],
                .. x.leg.Slow && x.k == slow ? (PatternStep[])[Dial(7, SafeZone.FarSpeed)] : [],
                new(PatternAction.Walk, Amount: x.k) { Says = x.leg.TurnBefore == 0 ? x.leg.Says : null },
                .. x.leg.TurnAfter != 0 ? (PatternStep[])[Turn(x.leg.TurnAfter)] : [],
                .. x.leg.AskAfter ? (PatternStep[])[AskHome] : [],
            ]),
            .. small ? (PatternStep[])[] : [Dial(7, SafeZone.WalkSpeed), ComeHome, new(PatternAction.Walk, Amount: -1), .. Zone14, AskHome],
        ];
    }

    private static PatternStep RolledFor(int seconds) => new(PatternAction.Rolled, TimeSpan.FromSeconds(seconds));

    /// <summary>
    /// The ring (3.9.1, set 11, CT-73), by frames the app had, as algorithm/live/ring.py flies it: one radius to the side it will not turn to, so that the
    /// circle's centre lies on the middle line (driven at 0.2 m/s: simulated, at the sprint's speed a step of 42 cm overshot by 3 cm and the fence ended it); 52 cm ahead; the radius and the speed told (the sprint's dial: 38 is 0.5 m/s, 45 is 0.6); a drive by distance and
    /// three full circles the same way while it rolls: the third says "rounds on this circle". From 30 cm on the robot changes direction through the middle by
    /// itself when its reaction wheels ask for it; a tighter ring goes one way until they are spent and ends by itself. "Come home" ends it after its time.
    /// The middle line is the zone's: a side that was pulled in moves the ring with it.
    /// <para>A tight ring (below 30 cm) begins with its wheels wound, as the full circles of flights 12 and 13 did (F28: a half turn on the spot the other way
    /// winds A + B about 100 units to the far side): one radius to the side it WILL turn to, 104 cm ahead, half round on the spot against its way; it then
    /// faces home and its circle lies towards home, centred on the middle line. Simulated: 3, 2 and 2 rounds in the middle at 25, 20 and 15 cm, for 1.</para>
    /// </summary>
    private static PatternStep[] Ring14(int cm, bool right, int dial = 38, int seconds = 100, int sure = 2)
    {
        var tight = cm < 30;
        PatternStep[] moves = tight
            ?
            [
                Dial(7, 15), Turn(90), Way((int)Math.Round(cm / 5.2)) with { Centres = -1 }, Turn(-90), Way(20), Turn(-180), Radius(cm), Dial(7, dial), Roll(40, 0.1),
                Arc(360, more: true), Arc(360, more: true), Arc(360, more: true), RolledFor(76),
            ]
            :
            [
                Dial(7, 15), Turn(-90), Way((int)Math.Round(cm / 5.2)) with { Centres = 1 }, Turn(90), Way(10), Radius(cm), Dial(7, dial), Roll(40, 0.1),
                Arc(360, more: true), Arc(360, more: true), Arc(360, more: true), RolledFor(seconds),
            ];
        var name = Words($"the {(tight ? "tight " : string.Empty)}ring, {cm} centimetres{(dial != 38 ? ", faster" : string.Empty)}, {(tight ? right ? "to the right" : "to the left" : right ? "right first" : "left first")}");
        var question = tight
            ? Words($"A ring of {cm} cm to the {(right ? "right" : "left")}: how many rounds before its reaction wheels are spent, and how round?")
            : Words($"A ring of {cm} cm{(dial != 38 ? " told 0.6 m/s" : string.Empty)}: 5 rounds on end, round within 3 cm, the change of direction through its middle?");
        return Block14(name, question, sure, 2, 3, right ? Mirror(moves) : moves, rounds: tight ? 1 : 5);
    }

    /// <summary>Forty seconds of standing: how still is it, and the gyro's zero after the walk.</summary>
    private static readonly PatternStep[] CalmMap14 = Block14("the calm", "How still does it stand, and where is its gyro's zero?", 1, 1, 3, [Stand(40)]);

    /// <summary>Four drives to a mark, fifteen seconds of standing on each.</summary>
    private static readonly PatternStep[] MarksMap14 = Block14("to a mark and stand", "Does it stop on its mark and stay there?", 2, 1, 3,
        [Roll(12, 1.0), Rolled, Stand(15), Roll(-6, 0.8), Rolled, Stand(15), Roll(10, 0.9), Rolled, Stand(15), Roll(-16, 1.2), Rolled, Stand(15)]);

    /// <summary>Two metres out and back, ten seconds of standing at each end.</summary>
    private static readonly PatternStep[] LegMap14 = Block14("the long leg", "Is the robot's own count right two metres out, and the fence silent?", 2, 1, 3,
        [Roll(40, 2.6), Rolled, Stand(10), Roll(-40, 2.6), Rolled, Stand(10)]);

    /// <summary>The ring from large to small, first to one side, then the tight ones each way.</summary>
    private static PatternStep[] Rings14(bool right) =>
    [
        .. Ring14(45, right), .. Ring14(40, right), .. Ring14(35, right), .. Ring14(30, right),
        .. Ring14(25, right), .. Ring14(25, !right), .. Ring14(20, right), .. Ring14(20, !right), .. Ring14(15, right), .. Ring14(15, !right),
    ];

    /// <summary>"Then the best of it again": flown every time, whatever is sure: the large ring, a tight one each way (he loves the tight circles), the long leg.</summary>
    private static PatternStep[] Best14(bool right) =>
        [.. Ring14(40, right, sure: 0), .. Ring14(20, right, sure: 0), .. Ring14(20, !right, sure: 0), .. LegMap14.Select(s => s.Block is null ? s : s with { Sure = 0 })];

    /// <summary>
    /// Flight 14, the map and the ring: one start. The safe zone run (the small rectangle only until the zone is confirmed), the calm, the ring from 45 cm down
    /// to 15, drives to a mark, the ring told 0.6 m/s, the long leg; then the same questions again, the other way round, each left out once its answer is sure,
    /// and the best of it. About 45 minutes if nothing is sure early; the run ends at a block's beginning once the battery is low.
    /// </summary>
    public static TestPattern Flight14Map { get; } = new("Flight 14: the map and the ring", DayRunLimit, 1,
    [
        Stand(2), .. Walk14(true), .. Walk14(false), .. CalmMap14,
        .. Rings14(false), .. MarksMap14, .. Ring14(40, false, dial: 45), .. Ring14(30, false, dial: 45), .. LegMap14,
        .. Rings14(true), .. MarksMap14, .. Ring14(40, true, dial: 45), .. Ring14(30, true, dial: 45), .. LegMap14, .. Best14(false),
        .. Rings14(false), .. Ring14(40, false, dial: 45), .. Best14(true), .. Best14(false), .. Best14(true), Stand(1),
    ])
    {
        Approval = FlightApproval, OfFlight4s = true, FirstVersion = Devices.Unicycle.UnicycleFirmware.FirstWithMap, Place = MiddleBack, EndsOnBattery = 22.7,
    };

    /// <summary>What flight 14 flies now (the owner's order F32): its one pattern.</summary>
    public static IReadOnlyList<TestPattern> Flight14MapDay { get; } = [Flight14Map];

    /// <summary>Flown after it while the battery is good: the same again. What is sure is left out, the walk is the full rectangle only.</summary>
    public static IReadOnlyList<TestPattern> Flight14MapDayAgain { get; } = [.. Enumerable.Repeat(Flight14Map, 4)];

    /// <summary>The shows, one click each: chosen, "Fly the day" flies that one alone.</summary>
    public static IReadOnlyList<TestPattern> Shows { get; } = [ShowPirouette, ShowEight, ShowDance];

    /// <summary>What flight 7 flew, in its order (docs/firmware/history/FLIGHT-7.md): the spins, out and back faster, the turns, the three shows. Still there to be chosen.</summary>
    public static IReadOnlyList<TestPattern> Flight7Day { get; } = [Flight7TenSpinsLeft, Flight7TenSpinsRight, Flight7OutAndBackFaster, Flight7TurnsTheSameWay, .. Shows];

    /// <summary>Flown after flight 7's until the battery no longer arms (the owner's order for flight 7, 2026-12-28): the shows, round after round; more rounds than one battery has.</summary>
    public static IReadOnlyList<TestPattern> Flight7DayAgain { get; } = [.. Enumerable.Repeat(Shows, 15).SelectMany(shows => shows)];

    /// <summary>What a flight that runs itself flies: flight 14's one pattern, the map and the ring (F32; the three runs made for 3.9.0 stay in the list).</summary>
    public static IReadOnlyList<TestPattern> FlightDay => Flight14MapDay;

    /// <summary>Flown after it while the battery is good.</summary>
    public static IReadOnlyList<TestPattern> FlightDayAgain => Flight14MapDayAgain;

    /// <summary>
    /// What "Fly the day" flies from the chosen pattern on, and what after it if the battery is good: the day's list, flight 5's, flight 4's, or flight 3's
    /// brisk run twice (the owner's order, 2026-12-25). A flight that was stopped goes on where it was, not from its first run again (flight 2).
    /// </summary>
    public static (IReadOnlyList<TestPattern> List, IReadOnlyList<TestPattern> Again) FlightFrom(string chosen)
    {
        if (chosen == Flight3BriskAfterDrives.Name)
        {
            return ([Flight3BriskAfterDrives, Flight3BriskAfterDrives], []);
        }

        var four = Flight4Day.SkipWhile(p => p.Name != chosen).ToList();
        if (four.Count > 0)
        {
            return (four, Flight4DayAgain);
        }

        var five = Flight5Day.SkipWhile(p => p.Name != chosen).ToList();
        if (five.Count > 0)
        {
            return (five, Flight5DayAgain);
        }

        var six = Flight6Day.SkipWhile(p => p.Name != chosen).ToList();
        if (six.Count > 0)
        {
            return (six, []);
        }

        if (Shows.FirstOrDefault(p => p.Name == chosen) is { } show)
        {
            return ([show], []); // one click, one show
        }

        var seven = Flight7Day.SkipWhile(p => p.Name != chosen).ToList();
        if (seven.Count > 0)
        {
            return (seven, Flight7DayAgain);
        }

        var eight = Flight8Day.SkipWhile(p => p.Name != chosen).ToList();
        if (eight.Count > 0)
        {
            return (eight, Flight8DayAgain);
        }

        if (!Flight9Day.Any(p => p.Name == chosen) && Flight9Earlier.SkipWhile(p => p.Name != chosen).ToList() is { Count: > 0 } earlier)
        {
            return (earlier, []);
        }

        var nine = Flight9Day.SkipWhile(p => p.Name != chosen).ToList();
        if (nine.Count > 0)
        {
            return (nine, Flight9DayAgain);
        }

        var ten = Flight10Day.SkipWhile(p => p.Name != chosen).ToList();
        if (ten.Count > 0)
        {
            return (ten, Flight10DayAgain);
        }

        var eleven = Flight11Day.SkipWhile(p => p.Name != chosen).ToList();
        if (eleven.Count > 0)
        {
            return (eleven, Flight11DayAgain);
        }

        var twelve = Flight12Day.SkipWhile(p => p.Name != chosen).ToList();
        if (twelve.Count > 0)
        {
            return (twelve, Flight12DayAgain);
        }

        var brief = Flight13Short.SkipWhile(p => p.Name != chosen).ToList();
        if (brief.Count > 0)
        {
            return (brief, Flight13DayAgain);
        }

        var thirteen = Flight13Day.SkipWhile(p => p.Name != chosen).ToList();
        if (thirteen.Count > 0)
        {
            return (thirteen, Flight13DayAgain);
        }

        var silk = Flight14Day.SkipWhile(p => p.Name != chosen).ToList();
        if (silk.Count > 0)
        {
            return (silk, Flight14DayAgain); // F30's three runs, not flown: still there by their names
        }

        var rest = FlightDay.SkipWhile(p => p.Name != chosen).ToList();
        return (rest.Count > 0 ? rest : FlightDay, FlightDayAgain);
    }

    /// <summary>Volts at rest above which a flight flies the runs after its list. The shows and flight 8's wild ones ask only for a battery that arms.</summary>
    public const double AgainFrom = 23.8;

    /// <summary>The same for flight 8's lab, once more; below it the lab is left out and the wild ones follow.</summary>
    public const double LabAgainFrom = 23.6;

    /// <summary>The volts at rest a run after the list needs, apart from those it takes to arm.</summary>
    public static double AgainAbove(TestPattern pattern) =>
        pattern == Flight8LabSets ? LabAgainFrom : Shows.Contains(pattern) || Flight8Wild.Contains(pattern) || Flight9Wild.Contains(pattern) || pattern == Flight10FreeRide || pattern == Flight11FreeRide || pattern == Flight12FreeRide || pattern == Flight13FreeRide || pattern == Flight14Ride || pattern == Flight14Map ? 0 : AgainFrom;

    /// <summary>The patterns of a flight day, for one run by hand: those of the flight that runs itself, then flight 5's four, flight 4's five, flight 3's, flight 2's four and the single ones of flight 1.</summary>
    public static IReadOnlyList<TestPattern> Flight { get; } =
        [.. FlightDay, .. Flight14Day, .. Flight13Day, .. Flight13Short, .. Flight12Day, .. Flight11Day, .. Flight10Day, .. Flight9Day, .. Flight9Earlier.Where(p => !Flight9Day.Contains(p)), .. Flight8Day, .. Flight7Day, .. Flight6Day, .. Flight5Day, .. Flight4Day, Flight3Turns, Flight3ThereAndBack, Flight3Square, Flight3RoamAndWall, Flight3BriskAfterDrives, FlightTurnsAndDrives, FlightLongDrives, FlightCurvesAndRoam, FlightWall, FlightTurns, FlightDrives, FlightCurves, FlightRoam, FlightRoamFast];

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
