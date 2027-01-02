using System.Globalization;

namespace BalanceControl.Core.Telemetry;

/// <summary>One decoded notification from the bike (FFF1).</summary>
public abstract record TelemetryPacket;

/// <summary>Fast packet, 25 per second: roll in degrees, raw gyro rate, reaction-wheel value.</summary>
public sealed record FastPacket(double Roll, int Gyro, int Wheel) : TelemetryPacket
{
    /// <summary>The second angle, for a device that balances in two directions.</summary>
    public double? Pitch { get; init; }

    /// <summary>The second balancing actuator (reaction wheel B), when there is one.</summary>
    public int? WheelB { get; init; }
}

/// <summary>Slow packet, about every 0.84 s per tag: a PID gain or the battery reading.</summary>
public sealed record SlowPacket(string Tag, string Raw, double? Value) : TelemetryPacket;

/// <summary>Anything that is neither; kept as hex for the log.</summary>
public sealed record MalformedPacket(string Hex) : TelemetryPacket;

/// <summary>
/// One frame of the open firmware's fast data (docs/firmware-spec/02-protocol.md, PR-19; from 2.0.4), sent between the status lines
/// when the app asked for it: what the USB cable carried, at 50 or 25 a second.
/// </summary>
public abstract record FastFramePacket : TelemetryPacket;

/// <summary>
/// A data frame. Angles in degrees as they were in the frame's control step; wheel speeds and commands are the mean since the frame
/// before. <see cref="Tick"/>, <see cref="Heading"/> and <see cref="Lost"/> are put together by the decoder from the state frame
/// before it: null until one was seen.
/// </summary>
public sealed record FastDataFrame(
    int Every, int Count, double Roll, double Pitch, double HeadingPart, double FlyA, double FlyB, double Drive, int PwmA, int PwmB, int PwmC)
    : FastFramePacket
{
    /// <summary>The robot's control step this frame was made in, counted from its switch-on (5 ms each).</summary>
    public int? Tick { get; init; }

    /// <summary>The heading in full, in degrees, positive = turned left; the frame itself carries it modulo 163.84°.</summary>
    public double? Heading { get; init; }

    /// <summary>Frames that are missing just before this one.</summary>
    public int Lost { get; init; }

    /// <summary>Frames a second at this rate.</summary>
    public int PerSecond => 200 / Every;
}

/// <summary>A state frame: once a second, and at once when the robot's mode changes.</summary>
public sealed record FastStateFrame(int Tick, int Mode, int Reason, double Battery, double Heading, double BalanceRoll, double BalancePitch, int Late)
    : FastFramePacket;

/// <summary>
/// A law frame (open firmware 2.1.1 and later): what the control law has learned and what it is about, in every other state frame's
/// place, so once every two seconds. Read and recorded only: no rule of the app acts on it. <see cref="Phase"/>: 0 holding, 1 a burst,
/// 2 coasting, 3 its let-down, 4 planning, 5 winding up, 6 sweeping, 7 easing, 8 letting down, 9 the last degrees. <see cref="Asked"/>:
/// bits, 8 a turn by angle, 4 a turn by key, 2 a drive is steered, 1 the heading hold's own burst.
/// </summary>
public sealed record FastLawFrame(
    int Phase, int Asked, double PhaseSeconds, int Sweeps, double ToGo, int PlanCommon, double PlanSpeed, double Grip, double Creep, double StopCost,
    double Gentle, double Strength, double Steering, double Tyre)
    : FastFramePacket
{
    /// <summary>The control step of the data frame before it; the frame itself carries no time and was made within the 4 or 8 steps after that.</summary>
    public int? Tick { get; init; }
}

/// <summary>
/// One frame of a black box being fetched (open firmware 2.3.0 on; firmware-spec PR-22): what the robot recorded of its last run at 200 a
/// second. <see cref="Part"/>: 1 the head of a slot, 2 ten bytes of its records, 3 its end. The app does not take it apart: the thirteen
/// bytes go into the recording as they came, and docs/research/data-pack/prep/fast_frames.py puts the slots together and checks them.
/// </summary>
/// <param name="Part">1 head, 2 data, 3 end.</param>
/// <param name="Slot">Which slot, 0 to 5; -1 for a data frame, which does not say.</param>
/// <param name="Records">Head: how many records the slot holds.</param>
/// <param name="Last">End: this was the last slot of what was asked for.</param>
/// <param name="Hex">The frame.</param>
public sealed record FastBoxFrame(int Part, int Slot, int Records, bool Last, string Hex) : FastFramePacket;

/// <summary>
/// What the control law tells at once (open firmware 2.3.0 on; firmware-spec PR-23), between the fast data: 1 the laws chosen, 2 a wall
/// felt, 3 rolled back from it, 4 the heading let go to keep the speed, 5 a drive ended because the reaction wheels were used up;
/// 2.5.0 (PR-24): 6 and 7 its place and direction from home, 8 home reached; 2.7.0 (PR-25): 9 a drive by distance is over, 10 a touch from
/// the side; 2.8.0: 11 what its filter has learnt of the sensor's misfit; 2.9.1: 12 the link was lost and is back; 2.9.3: 13 the gyro's scale this run is flown with.
/// </summary>
public sealed record FastNoteFrame(int Tick, int What, int TurnLaw, int DriveLaw, int A, int B) : FastFramePacket
{
    public const int LawsChosen = 1;
    public const int WallFelt = 2;
    public const int RolledBack = 3;
    public const int HeadingLetGo = 4;
    public const int WheelsSpent = 5;

    /// <summary>2.5.0, twice a second in turn: where it stands from home, <see cref="A"/> cm ahead and <see cref="B"/> cm to the left, as home faces.</summary>
    public const int Place = 6;

    /// <summary>2.5.0: which way it faces from home's direction (<see cref="A"/>) and where its course is (<see cref="B"/>), 0.1°, positive = left.</summary>
    public const int Faces = 7;

    /// <summary>2.5.0: it has come home, or has given up: <see cref="A"/> mm from it and <see cref="B"/> 0.1° off its direction, by its own count.</summary>
    public const int HomeReached = 8;

    /// <summary>2.7.0: a drive by distance has ended as ordered: <see cref="A"/> mm rolled (back: negative), <see cref="B"/> mm beside its line.</summary>
    public const int Gone = 9;

    /// <summary>2.7.0: something held it from the side. In a sweep: 0.1° turned, 0.1° still to go; in a drive: 0, 0.1° off its heading.</summary>
    public const int Held = 10;

    /// <summary>2.8.0: what the filter has learnt of the sensor's misfit, front to back and sideways, in hundredths of a per cent of a turn.</summary>
    public const int Learnt = 11;

    /// <summary>2.9.1 (SF-6): the link was lost and is back: <see cref="A"/> tenths of a second it was lost for, <see cref="B"/> what was ended then, as bits (<see cref="EndedTurn"/> and the next three).</summary>
    public const int LinkBack = 12;

    /// <summary>2.9.3 (PR-26): a run begins with the gyro's scale told: to the left (<see cref="A"/>) and to the right (<see cref="B"/>), in steps of 1/4000.</summary>
    public const int Scale = 13;

    /// <summary>3.1.0 (PR-27): a slot of the lab is over: <see cref="A"/> 100 times the slot plus the hold's set, <see cref="B"/> 0.1 of its score (the less the better).</summary>
    public const int LabSlot = 15;

    /// <summary>3.1.0: the lab's sets are over: it keeps the set <see cref="A"/> (-1: ended before it could tell), <see cref="B"/> 0.1 of that set's score.</summary>
    public const int LabBest = 19;

    /// <summary>3.1.0: a push of the lab's own begins: the axis <see cref="A"/> (1 front to back, 2 sideways, 3 about the vertical), its size <see cref="B"/>.</summary>
    public const int Push = 20;

    /// <summary>3.1.0: the set of the standing wheel's hold was chosen: <see cref="A"/>. 3.1.1: <see cref="B"/> is the slot of the lab that begins with it, 1 to 14 (0: chosen by the app).</summary>
    public const int HoldSet = 21;

    /// <summary>3.1.0: the radius of the arcs to come was asked for: <see cref="A"/> is ten times the cm it has now, and 1 more if that is the one asked for.</summary>
    public const int ArcRadius = 22;

    /// <summary>3.1.0: a random order of the lab's begins: <see cref="A"/> 1 the lean, 2 the speed, 3 the turn (0: the round's orders are over), <see cref="B"/> its size.</summary>
    public const int Order = 23;

    /// <summary>3.1.2: a drive is over: how hard rolling pulled it to one side in it (<see cref="A"/>) and what the law now expects (<see cref="B"/>), 0.1 units/s² of A + B, positive = left.</summary>
    public const int Pull = 24;

    /// <summary>3.2.0: the old law took the robot back from the algorithm for a second: the body's smoothed rate front to back (<see cref="A"/>) and sideways (<see cref="B"/>), 0.1 °/s.</summary>
    public const int TookBack = 25;

    /// <summary>3.2.0: a pair of the lab is over: <see cref="A"/> 100 times the pair plus the new set (in the tuning: 10 plus the number), <see cref="B"/> 0.1 points the new one was better by (-990: taken back).</summary>
    public const int LabPair = 26;

    /// <summary>3.2.0: how sure the lab's winner is: its mean lead over set 1 (<see cref="A"/>, 0.1 points) and that lead over its scatter (<see cref="B"/>, 0.1).</summary>
    public const int LabSure = 27;

    /// <summary>3.2.0: one of the algorithm's numbers was set: which (<see cref="A"/>, 0 to 3) and its per cent of the computed value (<see cref="B"/>, 70 to 130).</summary>
    public const int Tuned = 28;

    /// <summary>3.4.0: it has read its own lean for an acceleration: per cent of the computed lean it plans with now (<see cref="A"/>).</summary>
    public const int Leans = 29;

    /// <summary>3.7.0: a limit run was told (command 69): what (<see cref="A"/>: 0 its end, 1 the lean front to back, 2 into an arc, 3 a tip) and its value (<see cref="B"/>; the tip in 0.1°, signed).</summary>
    public const int LimitTold = 30;

    /// <summary>3.7.0: a true place and heading was taken (command 6A): mm it moves home by (<see cref="A"/>) and 0.1° it turns home's direction (<see cref="B"/>), after the bounds.</summary>
    public const int TruthTaken = 31;

    /// <summary>3.7.0: the drive's PWM rate was told (command 6B): kHz (<see cref="A"/>), and 1 if that changed it (<see cref="B"/>).</summary>
    public const int PwmChosen = 32;

    /// <summary>3.7.0: the gyro's zero about the vertical in use (<see cref="A"/>, 0.001 °/s) and the sensor's temperature (<see cref="B"/>, 0.01 °C): 2 s after a start and every 30 s.</summary>
    public const int GyroZero = 33;

    /// <summary>3.8.0: the fence ended what was under way; the robot brakes, stands and comes home: cm ahead of home (<see cref="A"/>) and to its left (<see cref="B"/>), as it counts them.</summary>
    public const int Fence = 34;

    /// <summary>3.8.0: a dial was set (command 6C): which (<see cref="A"/>; 255: every rule as built) and its value (<see cref="B"/>; 0: as built).</summary>
    public const int DialSet = 35;

    /// <summary>
    /// 3.9.0, set 10: a lap of the endless eight is over: 100 times the laps flown plus twice the lean told for the next, in degrees (<see cref="A"/>). Negative:
    /// the body said no and the lean stays, or the purse of the reaction wheels has no room for the next circle and the figure ends here.
    /// </summary>
    public const int Eight = 36;

    /// <summary>3.9.0, set 10: at the middle of a lap of the endless eight: what the lap before took from A + B, all in all (<see cref="A"/>).</summary>
    public const int EightPurse = 37;

    /// <summary>3.9.1, set 11: what the accelerometer felt at most since the note before, in 0.01 g (<see cref="A"/>), and the thermometer's raw reading (<see cref="B"/>).</summary>
    public const int Felt = 38;

    /// <summary>3.9.1, set 11: the gyro's zero is lost, said once: 1 a knock was felt (the fence brings the robot home; the owner's word there forgives it), 2 the thermometer does not move (<see cref="A"/>).</summary>
    public const int ZeroLost = 39;

    /// <summary>3.9.1, set 11: a round of the ring is over: the rounds flown so far, negative to the right (<see cref="A"/>), and 0.1 units of A + B the round took (<see cref="B"/>).</summary>
    public const int Ring = 40;

    /// <summary>... and in the tick after: mm the wheel was off its circle at most in that round, by the robot's own count (<see cref="A"/>), and 0.1° it leant in the middle (<see cref="B"/>).</summary>
    public const int RingRound = 41;

    public const int EndedTurn = 1;
    public const int EndedDrive = 2;
    public const int EndedWayHome = 4;
    public const int EndedDirection = 8;

    /// <summary>Degrees of lean that would be read wrongly for one unit of <see cref="Learnt"/> (firmware-spec PR-23).</summary>
    public const double DegreesPerLearnt = 0.0057;

    /// <summary>What it told, with its two numbers, for the notes of 2.7.0 and 2.8.0; the others say only what happened.</summary>
    public string Words => What switch
    {
        Gone => string.Create(CultureInfo.CurrentCulture, $"Drove {Math.Abs(A) / 10.0:0.0} cm {(A < 0 ? "back" : "forward")}, stands {Math.Abs(B) / 10.0:0.0} cm beside its line."),
        Held when A == 0 => string.Create(CultureInfo.CurrentCulture, $"Touched from the side in a drive, {Math.Abs(B) / 10.0:0.0}° off its heading."),
        Held => string.Create(CultureInfo.CurrentCulture, $"Touched from the side in a turn: {Math.Abs(A) / 10.0:0}° turned, {Math.Abs(B) / 10.0:0}° to go."),
        Learnt => string.Create(CultureInfo.CurrentCulture, $"Its sensor's misfit, learnt from its own turns: {A / 100.0:0.00} % of a turn front to back ({A * DegreesPerLearnt:0.00}°), {B / 100.0:0.00} % sideways ({B * DegreesPerLearnt:0.00}°)."),
        LinkBack => string.Create(CultureInfo.CurrentCulture, $"It was without a link for {A / 10.0:0.0} s and held its place; {EndedWords(B)}."),
        Scale => $"This run flies with the gyro's scale {new Devices.Unicycle.GyroScale(A, B).Text}.",
        LabSlot => string.Create(CultureInfo.CurrentCulture, $"The lab: {(A >= 2000 ? $"the calm after round {(A / 100) - 19} of its orders" : $"slot {(A / 100) + 1}, set {A % 100}")} scores {B / 10.0:0.0}."),
        LabBest when A < 0 => "The lab ended before it could choose: it has the set it had.",
        LabBest => string.Create(CultureInfo.CurrentCulture, $"The lab keeps set {A}: its score is {B / 10.0:0.0}."),
        HoldSet when B > 0 => string.Create(CultureInfo.CurrentCulture, $"The lab: slot {B} begins, set {A}."),
        HoldSet => string.Create(CultureInfo.CurrentCulture, $"The standing wheel's hold: set {A}."),
        ArcRadius => string.Create(CultureInfo.CurrentCulture, $"{(A % 10 == 1 ? "The arcs' radius is" : "Not taken: the circle before did not hold. The arcs' radius stays")} {A / 10} cm."),
        Pull => string.Create(CultureInfo.CurrentCulture, $"{PullWords(A / 10.0)}; the law expects {PullWords(B / 10.0).ToLowerInvariant()}."),
        TookBack => string.Create(CultureInfo.CurrentCulture, $"The old law took it back from the algorithm for a second: it tipped at {A / 10.0:0.0} °/s front to back, {B / 10.0:0.0} sideways."),
        LabPair when B <= -990 => string.Create(CultureInfo.CurrentCulture, $"The lab: pair {A / 100}, {LabWhat(A % 100)}: the old law had to take it back."),
        LabPair => string.Create(CultureInfo.CurrentCulture, $"The lab: pair {A / 100}, {LabWhat(A % 100)}: {(B >= 0 ? "better" : "worse")} by {Math.Abs(B) / 10.0:0.0} points."),
        LabSure when B <= 0 => string.Create(CultureInfo.CurrentCulture, $"The lab: set 1 stays; the algorithm was {Math.Abs(A) / 10.0:0.0} points {(A <= 0 ? "behind" : "ahead")}."),
        LabSure => string.Create(CultureInfo.CurrentCulture, $"The lab: the winner leads by {A / 10.0:0.0} points, {B / 10.0:0.0} times its scatter."),
        Tuned => string.Create(CultureInfo.CurrentCulture, $"The algorithm's number {A} ({TunedName(A)}) is at {B} per cent of the computed value."),
        LimitTold when A == 0 => "The limit run is over.",
        LimitTold when A == 3 => string.Create(CultureInfo.CurrentCulture, $"Limit run: a tip of {Math.Abs(B) / 10.0:0.0}° to the {(B < 0 ? "right" : "left")}."),
        LimitTold => string.Create(CultureInfo.CurrentCulture, $"Limit run: it may lean {B}° {(A == 1 ? "front to back" : "into an arc")}."),
        TruthTaken when A < 0 => string.Create(CultureInfo.CurrentCulture, $"The true place, in part (a bound cut it): home moves by {(-A - 1) / 10.0:0.0} cm and turns by {B / 10.0:0.0}°."),
        TruthTaken => string.Create(CultureInfo.CurrentCulture, $"The true place: home moves by {A / 10.0:0.0} cm and turns by {B / 10.0:0.0}°."),
        PwmChosen => string.Create(CultureInfo.CurrentCulture, $"The drive's PWM is at {A} kHz."),
        GyroZero => string.Create(CultureInfo.CurrentCulture, $"The gyro's zero about the vertical is {A / 1000.0:0.000} °/s at {B / 100.0:0.0} °C."),
        ZeroLost => A == 1 ? "It felt a knock: its heading is no longer trusted, and it comes home." : "Its thermometer does not move: the gyro's zero is held as it is, and its doubt is the widest.",
        Ring => string.Create(CultureInfo.CurrentCulture, $"The ring: round {Math.Abs(A)} to the {(A < 0 ? "right" : "left")} took {Math.Abs(B) / 10.0:0.0} units of the reaction wheels."),
        RingRound => string.Create(CultureInfo.CurrentCulture, $"The ring: that round was round within {A / 10.0:0.0} cm by its own count, leaning {B / 10.0:0.0}°."),
        Felt => string.Create(CultureInfo.CurrentCulture, $"The accelerometer felt {A / 100.0:0.00} g at most; the thermometer reads {B}."),
        Fence => string.Create(CultureInfo.CurrentCulture, $"The fence ended what was under way, {A} cm ahead of home and {B} cm to its left: it comes home."),
        DialSet when A == 255 => "Every rule is as built again.",
        DialSet when A >= 12 => string.Create(CultureInfo.CurrentCulture, $"The landing: {B * 5} cm {(A == 12 ? "ahead" : A == 13 ? "behind" : A == 14 ? "to the left" : "to the right")}."),
        DialSet => string.Create(CultureInfo.CurrentCulture, $"Dial {A} is at {B}{(B == 0 ? " (as built)" : string.Empty)}."),
        _ => $"{char.ToUpperInvariant(Text[0])}{Text[1..]}.",
    };

    private static string LabWhat(int what) => what >= 10 ? $"number {what - 10} changed" : $"set {what}";

    private static string TunedName(int which) => which switch { 0 => "lean and tipping front to back", 1 => "the wheel's speed and place", 2 => "lean and tipping sideways", 3 => "the hum", _ => "?" };

    /// <summary>"Pull left 8.1": units/s² of the reaction wheels' sum that rolling costs just to go straight.</summary>
    public static string PullWords(double pull) =>
        Math.Abs(pull) < 0.05 ? "No pull" : string.Create(CultureInfo.InvariantCulture, $"Pull {(pull > 0 ? "left" : "right")} {Math.Abs(pull):0.0}");

    private static string EndedWords(int bits)
    {
        string[] ended =
        [
            .. new[] { (EndedTurn, "a turn"), (EndedDrive, "a drive by distance"), (EndedWayHome, "its way home"), (EndedDirection, "a direction that was held") }
                .Where(e => (bits & e.Item1) != 0).Select(e => e.Item2),
        ];
        return ended.Length == 0 ? "nothing was under way" : $"it ended {string.Join(" and ", ended)}";
    }

    public string Text => What switch
    {
        LinkBack => "the link was lost and is back",
        Scale => "the gyro's scale of this run",
        14 => "its belt as it learnt it",
        LabSlot => "the lab: a slot is over",
        16 or 17 or 18 => "the lab: what it measured",
        LabBest => "the lab: the set it keeps",
        Push => "the lab: a push",
        HoldSet => "the hold's set",
        ArcRadius => "the arcs' radius",
        Order => "the lab: a random order",
        Pull => "how it pulls as it rolls",
        TookBack => "the old law took it back",
        LabPair => "the lab: a pair is over",
        LabSure => "the lab: how sure the winner is",
        Tuned => "one of the algorithm's numbers",
        Leans => "its own lean for an acceleration",
        LimitTold => "a limit run was told",
        TruthTaken => "a true place was taken",
        PwmChosen => "the drive's PWM rate",
        GyroZero => "the gyro's zero and its temperature",
        Fence => "the fence acted",
        Felt => "what the accelerometer felt",
        ZeroLost => "the gyro's zero is lost",
        Ring => "a round of the ring",
        RingRound => "how round that round was",
        DialSet => "a dial was set",
        Gone => "drive by distance over",
        Held => "touched from the side",
        Learnt => "sensor's misfit learnt",
        LawsChosen => "laws chosen",
        WallFelt => "wall felt",
        RolledBack => "rolled back",
        HeadingLetGo => "heading let go",
        WheelsSpent => "reaction wheels used up",
        Place => "its place from home",
        Faces => "its direction from home's",
        HomeReached => "home",
        _ => "?",
    };
}

/// <summary>Thirteen bytes that began like a frame of fast data and whose checksum is wrong. Not a garbled status line.</summary>
public sealed record DamagedFramePacket(string Hex) : TelemetryPacket;
