using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Flight 14 on the screen (docs/firmware/FLIGHT-14.md; the owner's order F32, 2027-01-01, "THE MAP AND THE RING", and his change to its part 1: "THE ROBOT
/// MAPS ITS OWN SAFE ZONE; I do not teach it with the keyboard"): open firmware 3.9.1 and its set 11. One pattern, one start: the safe zone run, the question
/// at home, the ring from large to small. The robot here is the app's simulated one: it shows what the app says and sends, not how the real one flies.
/// </summary>
public sealed class Flight14MapTests(ITestOutputHelper output)
{
    private const int Version = UnicycleFirmware.FirstWithMap;

    private static readonly TestPattern Run = TestPattern.Flight14Map;

    private FlightDayRig Day(int version = Version, ISafeZoneStore? zones = null)
    {
        var day = new FlightDayRig(output, version, TestPattern.Flight14MapDay);
        day.Safety.UseZones(zones);
        return day;
    }

    private static string[] Of(FlightDayRig day, string command) => [.. day.Frames.Where(f => f.Hex.StartsWith(command, StringComparison.Ordinal)).Select(f => f.Hex[6..10])];

    private static void Flown(FlightDayRig day)
    {
        day.Begin();
        day.Until(() => day.Safety.Status is { IsRunning: true } s && s.RunElapsed?.TotalSeconds > 1, 400);
    }

    private static void Press(FlightDayRig day, DriveIntent key, int milliseconds = 100)
    {
        for (var t = 0; t < milliseconds; t += 25)
        {
            day.Safety.ReportInput(key);
            day.Pass(25);
        }
    }

    [Fact]
    public void The_day_is_one_run_in_a_zone_it_works_out_itself()
    {
        Assert.Equal(391, Version);
        Assert.Same(TestPattern.Flight14MapDay, TestPattern.FlightDay);
        Assert.Equal(["Flight 14: the map and the ring"], TestPattern.FlightDay.Select(p => p.Name));
        Assert.True(Run is { Runs: 1, HasBlocks: true, UsesZone: true, FirstVersion: Version, EndsOnBattery: 22.7 });
        Assert.Equal(TimeSpan.FromMinutes(45), Run.RunLimit); // the owner's approval: "one run up to 45 minutes"
        Assert.Equal(TimeSpan.FromMinutes(45), TestPattern.DayRunLimit);
        Assert.All(TestPattern.FlightDayAgain, p => Assert.Same(Run, p));

        // No limit run, no push, no lab, no other PWM rate: nothing falls on purpose. Every block is under set 11, names its question, tells the zone's four
        // sides (value 0: the zone's own side, as it is when the frame is sent) and ends with the question at home.
        var steps = Run.Steps.ToList();
        Assert.DoesNotContain(steps, s => s.Action is PatternAction.Limit or PatternAction.Push or PatternAction.Lab or PatternAction.Pwm);
        foreach (var at in Enumerable.Range(0, steps.Count).Where(k => steps[k].Block is not null))
        {
            var block = Run.BlockSteps(at).ToList();
            Assert.False(string.IsNullOrWhiteSpace(steps[at].Question), steps[at].Block);
            Assert.Equal(11, block.Single(s => s.Action == PatternAction.Hold).Amount);
            Assert.Equal([0x0C00, 0x0D00, 0x0E00, 0x0F00, 0xFFFF], block.Where(s => s.Action == PatternAction.Dial && (s.Amount >> 8) != 7).Select(s => s.Amount).Take(5));
            Assert.Contains(block, s => s.Action == PatternAction.AskHome);
        }

        // What the blocks need, with the robot's own width: said before the walk. The ring of 45 cm does not fit a landing 1.30 m wide; 40 cm does.
        var (zone, leftOut) = Run.Needs(SafeZone.Landing);
        output.WriteLine($"{zone.Words}: {zone.Sides}; left out: {string.Join(", ", leftOut)}");
        Assert.Equal(new SafeZone(245, 45, 60, 60), zone);
        Assert.Equal("3.0 by 1.3 metres", zone.Words);
        Assert.All(leftOut, name => Assert.Contains("45 centimetres", name, StringComparison.Ordinal));
        Assert.Equal(2, leftOut.Count);

        // The ring is asked by frames the app had: the radius, the sprint's dial, a drive by distance and three full circles the same way.
        var ring = Run.BlockSteps(steps.FindIndex(s => s.Block == "the ring, 40 centimetres, left first")).ToList();
        Assert.Equal([3600, 3600, 3600], ring.Where(s => s.Action == PatternAction.Arc).Select(s => s.Amount));
        Assert.Equal(40, ring.Last(s => s.Action == PatternAction.Radius).Amount);
        var mirrored = Run.BlockSteps(steps.FindIndex(s => s.Block == "the ring, 40 centimetres, right first")).ToList();
        Assert.Equal([-3600, -3600, -3600], mirrored.Where(s => s.Action == PatternAction.Arc).Select(s => s.Amount));
        Assert.Equal([45, 40, 35, 30, 25, 20, 15], UnicycleFrameCodec.RingRadii);

        // A tight ring begins with its wheels wound: one radius to the side it will turn to, 104 cm ahead, half round on the spot against its way; it then
        // faces home, and its circle lies towards home with its centre on the middle line.
        var tight = Run.BlockSteps(steps.FindIndex(s => s.Block == "the tight ring, 20 centimetres, to the left")).ToList();
        Assert.Equal([900, -900, -1800], tight.Where(s => s.Action == PatternAction.Turn).Select(s => s.Amount));
        Assert.Equal([3600, 3600, 3600], tight.Where(s => s.Action == PatternAction.Arc).Select(s => s.Amount));
        Assert.Equal([4, 20], tight.Where(s => s.Action == PatternAction.Distance).Select(s => s.Amount));
        var box = PathBox.Of(tight);
        Assert.InRange(box.Left, 30, 45);  // the step of 21 cm to the left, and the disc of 20 cm round the middle line, with their doubt
        Assert.InRange(box.Right, 30, 45);
        Assert.InRange(box.Ahead, 120, 140); // where it turns round, 104 cm ahead, and 10 cm a drive may run on
        Assert.True(box.Fits(SafeZone.Landing));
        var other = Run.BlockSteps(steps.FindIndex(s => s.Block == "the tight ring, 20 centimetres, to the right")).ToList();
        Assert.Equal([-900, 900, 1800], other.Where(s => s.Action == PatternAction.Turn).Select(s => s.Amount));
        // ... and in a zone whose left side came in by 10 cm the step is 5 cm shorter for the ring to the left, 5 cm longer for the one to the right.
        var pulled = SafeZone.Landing.Pulled(ZoneSide.Left);
        Assert.Equal(3, tight.First(s => s.Action == PatternAction.Distance).QuartersIn(pulled));
        Assert.Equal(5, other.First(s => s.Action == PatternAction.Distance).QuartersIn(pulled));
    }

    [Fact]
    public void The_path_of_a_block_is_held_against_the_zone_with_its_doubt()
    {
        // A drive of 2 m out: 208 cm, and 5 cm of ground, 3 in 100 along, a tenth of the way to either side.
        var leg = PathBox.Of([new PatternStep(PatternAction.Distance, Amount: 40)]);
        Assert.InRange(leg.Ahead, 225, 235);
        Assert.InRange(leg.Left, 20, 30);
        Assert.InRange(leg.Right, 20, 30);
        Assert.True(leg.Fits(SafeZone.Landing));
        Assert.False(leg.Fits(SafeZone.Landing with { Ahead = 200 }));

        // A side that was pulled in stays in, for good, and never below the least; a zone is never wider than the landing.
        var zone = SafeZone.Landing.Pulled(ZoneSide.Left);
        Assert.Equal(50, zone.Left);
        Assert.Equal(SafeZone.SideLeast, zone.Pulled(ZoneSide.Left).Pulled(ZoneSide.Left).Pulled(ZoneSide.Left).Pulled(ZoneSide.Left).Left);
        Assert.Equal(SafeZone.Landing, new SafeZone(400, 100, 90, 90).Within(SafeZone.Landing));
        Assert.Equal(12, SafeZone.Landing.Dial(ZoneSide.Left));
        Assert.Equal(63, SafeZone.Landing.Dial(ZoneSide.Ahead));

        // The walk: five legs of the small rectangle, then ten of the full one; the far side is the last one approached and the only slow one; it is walked
        // 40 cm inside, the sides 25 cm inside.
        Assert.Equal(15, SafeZone.Legs.Count);
        Assert.Equal(5, SafeZone.Legs.Count(l => l.Small));
        var full = SafeZone.Legs.Where(l => !l.Small).ToList();
        Assert.True(full.FindIndex(l => l.Slow) > full.FindLastIndex(l => l.Side is ZoneSide.Left or ZoneSide.Right && !l.Slow));
        var day = new SafeZone(245, 45, 60, 60);
        Assert.All(SafeZone.Legs, l => Assert.True(l.End(day).Ahead <= day.Ahead - SafeZone.FarInset && Math.Abs(l.End(day).Left) <= day.Left - SafeZone.WalkInset, l.Says));
        Assert.Equal(205, full.First(l => l.Slow).End(day).Ahead);
    }

    /// <summary>The run, whole: it says what it needs, walks the small rectangle and the full one, says each side, confirms the zone, asks at home and flies the rings.</summary>
    [Fact]
    public void The_run_is_flown_from_the_walk_to_the_rings()
    {
        var zones = new SafeZoneMemory();
        using var day = Day(zones: zones);
        Flown(day);
        var began = day.Seconds;
        day.Until(() => !day.Safety.Status.IsRunning, 2800);
        output.WriteLine($"{day.Seconds - began:0} s; zone {day.Safety.Zone}");
        day.Until(() => !day.Safety.Status.FlightOn, 200);
        Assert.Contains("1 of 1 runs whole", day.Safety.Status.FlightText, StringComparison.Ordinal);

        // What it needs is said with the walk, and that Enter means "too close" there.
        Assert.Contains("the safe zone run, the small rectangle. I need 3.0 by 1.3 metres. 2 blocks do not fit and are left out. Enter means too close.", day.Said);
        string[] sides =
        [
            "The small rectangle. To the right.", "Ahead.", "To the left.", "Back.", "To the middle.", "The full rectangle. To the left side.", "Along the left side.",
            "Across to the right side.", "Back along the right side.", "The near side.", "Up the middle.", "The far side, slowly.", "Along the far side, to the left.",
            "Along the far side, to the right.", "To its middle.",
        ];
        Assert.Equal(sides, day.Said.Where(sides.Contains));
        Assert.Contains("The zone is confirmed: 3.0 by 1.3 metres.", day.Said);
        Assert.Equal(new SafeZone(245, 45, 60, 60) with { Confirmed = true }, day.Safety.Zone);
        Assert.Equal(day.Safety.Zone, zones.Read(day.Connection.Bike!));

        // Only frames the app may send; set 11 and no other; no limit run, no PWM rate. Nobody pressed a key at home: nothing was told of the place (silence is not a word).
        Assert.All(day.Frames, f => Assert.Null(UnicycleFrameCodec.ForbiddenReason(Convert.FromHexString(f.Hex))));
        Assert.All(day.Frames.Where(f => f.Hex.StartsWith("79786701", StringComparison.Ordinal)), f => Assert.StartsWith("797867010B", f.Hex, StringComparison.Ordinal));
        Assert.Empty(Of(day, "797869"));
        Assert.Empty(Of(day, "79786B"));
        Assert.Empty(Of(day, "79786A"));
        Assert.True(day.Said.Count(s => s == "Am I home and straight?") >= 10);

        // The fence: the far side as the zone has it (245 cm: 49 steps), behind 45 (9); while it walks the two sides 60 cm wider (24 steps), afterwards its own (12).
        var dials = Of(day, "79786C");
        Assert.Contains("0C31", dials);
        Assert.Contains("0D09", dials);
        Assert.Equal(2, dials.Count(d => d == "0E18"));
        Assert.Equal(2, dials.Count(d => d == "0F18"));
        Assert.True(dials.Count(d => d == "0E0C") >= 10);
        Assert.DoesNotContain(dials, d => d.StartsWith("0C", StringComparison.Ordinal) && d != "0C31"); // the far side is never told wider
        Assert.Equal(["070F", "070F", "070C", "070F"], dials.Where(d => d is "070F" or "070C").Take(4)); // the walks at 0.2 m/s, the far side at 0.16, home at 0.2

        // The rings: radii of 40 cm down to 15, never 45 (it does not fit); three full circles the same way for each; the rounds the robot says are said.
        var radii = Of(day, "79786702").Where(r => r != "0200").Distinct().ToArray();
        Assert.Equal(["0228", "0223", "021E", "0219", "0214", "020F"], radii);
        Assert.Contains("Round 5.", day.Said);
        Assert.DoesNotContain(day.Said, s => s.Contains("45 centimetres", StringComparison.Ordinal));
        var (ahead, side, faces) = day.Robot.Place;
        Assert.True(Math.Abs(ahead) < 0.06 && Math.Abs(side) < 0.06 && Math.Abs(Math.IEEERemainder(faces, 360)) < 3, $"{day.Robot.Place}");

        // The next day: the zone is kept, so only the one walk is made, and a question whose answer is sure is not flown again in this app.
        Assert.True(day.Safety.SureOf("A ring of 40 cm: 5 rounds on end, round within 3 cm, the change of direction through its middle?") >= 1);
    }

    /// <summary>"Later days need only the one walk at the start": with a confirmed zone kept, the small rectangle is left out.</summary>
    [Fact]
    public void A_confirmed_zone_needs_only_the_one_walk()
    {
        var zones = new SafeZoneMemory();
        using var day = Day(zones: zones);
        zones.Keep(day.Connection.Bike!, new SafeZone(245, 45, 50, 60) with { Confirmed = true });
        Flown(day);
        day.Until(() => day.Said.Contains("The calm.") || day.Said.Contains("the calm."), 600);
        Assert.DoesNotContain(day.Said, s => s.Contains("small rectangle", StringComparison.OrdinalIgnoreCase));
        Assert.Contains("the safe zone run. I need 3.0 by 1.2 metres. 6 blocks do not fit and are left out. Enter means too close.", day.Said); // the rings of 45 and 40 cm, each way, and 40 cm faster
        Assert.Contains("The full rectangle. To the left side.", day.Said);
        Assert.Contains("The zone is confirmed: 3.0 by 1.2 metres.", day.Said);
        Assert.Contains("0E0A", Of(day, "79786C")); // the fence is told the left side as it was pulled in: 50 cm

        // The ring of 35 cm still fits, on the zone's middle line, 5 cm to the right of home: its step to the right is 40 cm (8 quarter turns), not 35 (7).
        day.Until(() => day.Said.Contains("the ring, 35 centimetres, left first."), 300);
        var before = Of(day, "797865").Length;
        day.Until(() => Of(day, "797865").Length > before, 30);
        Assert.Equal("0008", Of(day, "797865")[before]);
        Assert.DoesNotContain(day.Said, s => s.Contains("40 centimetres", StringComparison.Ordinal));
        day.Safety.EmergencyStop("test");
    }

    /// <summary>
    /// "One large key, or the word 'close', means TOO CLOSE: it stops, steps back inwards, pulls that side in by 10 cm, for good, and goes on." Twice on one
    /// leg means it may stand askew: that leg's pull is given back, it comes home and asks to be turned straight.
    /// </summary>
    [Fact]
    public void Too_close_pulls_that_side_in_for_good()
    {
        var zones = new SafeZoneMemory();
        using var day = Day(zones: zones);
        Assert.False(day.Safety.TooClose("Enter key")); // nothing walks: the key means nothing
        Flown(day);
        Assert.False(day.Safety.TakesEnter);
        day.Until(() => day.Said.Contains("Along the left side."), 600);
        var frames = day.Frames.Count;
        day.Until(() => day.Frames.Skip(frames).Any(f => f.Hex.StartsWith("79786500", StringComparison.Ordinal)), 10); // it drives along the side
        day.Idle(500);
        Assert.True(day.Safety.TakesEnter);
        frames = day.Frames.Count;
        Assert.True(day.Safety.TooClose("Enter key"));
        day.Until(() => day.Said.Contains("Too close. The left side comes in, to 50 centimetres."), 1);
        Assert.Equal(50, day.Safety.Zone.Left);
        Assert.Equal(50, zones.Read(day.Connection.Bike!)!.Left); // kept at once: for good
        Assert.False(zones.Read(day.Connection.Bike!)!.Confirmed);
        day.Until(() => day.Frames.Skip(frames).Any(f => f.Hex.StartsWith("797865", StringComparison.Ordinal)), 0.3); // at once, not after the pause between two moves
        Assert.StartsWith("797865FFFF", day.Frames.Skip(frames).First(f => f.Hex.StartsWith("797865", StringComparison.Ordinal)).Hex, StringComparison.Ordinal); // it stops: one quarter turn the other way, and the newest order wins
        Assert.True(day.Safety.Status.IsRunning); // and goes on

        day.Until(() => day.Said.Contains("The zone is kept as it is now: 3.0 by 1.2 metres."), 600);
        Assert.Equal(new SafeZone(245, 45, 50, 60) with { Confirmed = true }, day.Safety.Zone);
        Assert.DoesNotContain(day.Said, s => s.Contains("askew", StringComparison.Ordinal));
        day.Safety.EmergencyStop("test");
        Assert.False(day.Safety.TooClose("Backspace key"));
    }

    [Fact]
    public void Twice_on_one_leg_means_it_may_stand_askew()
    {
        var zones = new SafeZoneMemory();
        using var day = Day(zones: zones);
        Flown(day);
        day.Until(() => day.Said.Contains("Along the left side."), 600);
        day.Idle(1500);
        Assert.True(day.Safety.TooClose("the word \"close\", confidence 0.80"));
        day.Until(() => day.Said.Contains("Too close. The left side comes in, to 50 centimetres."), 10);
        day.Idle(2500);
        Assert.True(day.Safety.TooClose("Backspace key"));
        day.Until(() => day.Said.Contains("Twice on one leg. I may stand askew. I come home."), 10);
        Assert.Equal(60, day.Safety.Zone.Left); // that leg's pull is given back: the zone was not the matter
        day.Until(() => day.Said.Contains("Turn me straight with the arrow keys, then Enter."), 120);

        // He taps the left arrow twice (5 degrees each) and presses Enter: three frames of zeros say "this is home, and straight", and the walk begins again.
        Press(day, new DriveIntent(0, 1));
        day.Until(() => Of(day, "797810").Count(a => a == "0032") == 1, 5);
        day.Idle(3000);
        Press(day, new DriveIntent(0, 1));
        day.Until(() => Of(day, "797810").Count(a => a == "0032") == 2, 5);
        day.Idle(3000);
        Assert.True(day.Safety.ConfirmHome("Enter key"));
        day.Until(() => Of(day, "79786A").Length == 3, 5);
        Assert.Equal(["0000", "4000", "8000"], Of(day, "79786A"));
        day.Until(() => day.Said.Any(s => s.StartsWith("Taken. Home moves", StringComparison.Ordinal) && s.EndsWith("and turns 10 degrees.", StringComparison.Ordinal)), 5);
        day.Until(() => day.Said.Count(s => s == "The full rectangle. To the left side." || s == "The small rectangle. To the right.") >= 2, 120);
        Assert.True(day.Safety.Status.IsRunning);
        day.Safety.EmergencyStop("test");
    }

    /// <summary>The firmware takes 20 cm and 15° of a fix at most and says so (note 31, negative); its doubt stays. The app tells the fix again, three times in all.</summary>
    [Fact]
    public void A_fix_that_a_bound_cut_is_told_again()
    {
        using var day = Day();
        Flown(day);
        day.Until(() => day.Said.Count(s => s == "Am I home and straight?") == 4, 1100);
        var quarters = Of(day, "797810").Count(a => a == "0384");
        Press(day, new DriveIntent(1, 1)); // a quarter turn to the left, and no turn back: "straight" is then 90 degrees from what the robot counts
        day.Until(() => Of(day, "797810").Count(a => a == "0384") == quarters + 1, 5);
        day.Idle(4000);
        Assert.True(day.Safety.ConfirmHome("Enter key"));
        day.Until(() => day.Said.Contains("Taken in part. Say it again at the next question."), 15);
        Assert.Equal(9, Of(day, "79786A").Length); // three frames, three times
        Assert.DoesNotContain(day.Said, s => s.StartsWith("Taken. Home moves", StringComparison.Ordinal));
        Assert.True(day.Safety.Status.IsRunning);
        day.Safety.EmergencyStop("test");
    }

    /// <summary>"Am I home and straight?": arrow keys move or turn it by small steps, Enter takes it as true; five seconds of nothing, and it goes on with nothing told.</summary>
    [Fact]
    public void At_home_the_arrows_move_it_and_enter_tells_the_robot()
    {
        using var day = Day();
        Flown(day);
        day.Until(() => day.Said.Contains("the calm."), 900);
        Assert.Empty(Of(day, "79786A")); // three questions so far, no key: nothing told
        day.Until(() => day.Said.Count(s => s == "Am I home and straight?") == 4, 120);
        Assert.True(day.Safety.TakesEnter);
        var drives = Of(day, "797865").Length;
        Press(day, new DriveIntent(1, 0)); // the up arrow: one quarter turn of the wheel ahead, 5 cm
        day.Until(() => Of(day, "797865").Length == drives + 1, 5);
        Assert.Equal("0001", Of(day, "797865")[^1]);
        day.Idle(3000);
        Press(day, new DriveIntent(-1, 0));
        day.Until(() => Of(day, "797865").Length == drives + 2, 5);
        Assert.Equal("FFFF", Of(day, "797865")[^1]);
        day.Idle(3000);
        Press(day, new DriveIntent(0, -1)); // the right arrow: 5 degrees to the right
        day.Until(() => Of(day, "797810").Contains("FFCE"), 5);
        day.Idle(3000);
        var quarters = Of(day, "797810").Count(a => a == "0384");
        Press(day, new DriveIntent(1, 1)); // up and left together: a quarter turn to the left, the way to step sideways (a quarter turn, steps, a quarter turn back)
        day.Until(() => Of(day, "797810").Count(a => a == "0384") == quarters + 1, 5);
        Assert.Equal(drives + 2, Of(day, "797865").Length); // ... and no step ahead with it
        day.Idle(4000);
        var back = Of(day, "797810").Count(a => a == "FC7C");
        Press(day, new DriveIntent(-1, -1)); // down and right together: the quarter turn back
        day.Until(() => Of(day, "797810").Count(a => a == "FC7C") == back + 1, 5);
        day.Idle(4000);
        Assert.True(day.Safety.Status.IsRunning); // a direction key ends no run here
        Assert.True(day.Safety.ConfirmHome("Enter key"));
        Assert.False(day.Safety.TooClose("Enter key")); // not in the walk: Enter is "true" here, nothing else
        day.Until(() => Of(day, "79786A").Length == 3, 5);
        Assert.Equal(["0000", "4000", "8000"], Of(day, "79786A"));
        day.Until(() => day.Said.Any(s => s.StartsWith("Taken. Home moves", StringComparison.Ordinal)), 5);
        day.Until(() => day.Said.Contains("the ring, 40 centimetres, left first."), 30);
        Assert.False(day.Safety.ConfirmHome("Enter key")); // no question is asked now
        day.Safety.EmergencyStop("test");
    }

    /// <summary>3.9.0 has no set 11 and refuses 6A: the pattern is made for 3.9.1 and is not flown on it.</summary>
    [Fact]
    public void An_older_firmware_is_not_flown()
    {
        using var day = Day(UnicycleFirmware.FirstWithSilk);
        var refused = Assert.ThrowsAny<Exception>(() => day.Begin());
        Assert.Contains("is made for 3.9.1 or later", refused.Message, StringComparison.Ordinal);
        Assert.False(day.Safety.Status.FlightOn);
        Assert.DoesNotContain(day.Frames, f => f.Hex.StartsWith("797867010B", StringComparison.Ordinal));
        Assert.Equal([0, 1, 8, 9, 10, 11], UnicycleFirmware.SetsOfMap);
        Assert.Equal(11, UnicycleFirmware.SetFor(Version, 11));
        Assert.Equal(10, UnicycleFirmware.SetFor(Version, 10));
    }
}
