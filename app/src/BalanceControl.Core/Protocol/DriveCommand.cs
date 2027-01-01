using System.Globalization;
using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Protocol;

/// <summary>What a command is, apart from its set-point.</summary>
public enum CommandKind
{
    /// <summary>A set-point; speed and steering 0 is the stop command.</summary>
    Drive,

    /// <summary>The stick released: a robot that balances by itself stops driving and keeps balancing.</summary>
    Neutral,

    /// <summary>Start balancing. Only for devices with <see cref="BalanceRules"/>.</summary>
    Start,

    /// <summary>Show the next page of balance settings. Moves nothing and saves nothing.</summary>
    NextPage,

    /// <summary>Set one page of the approved balance settings, in RAM only; which one is in <see cref="DriveCommand.Speed"/>.</summary>
    Gains,

    /// <summary>
    /// Reworked firmware only: take the average lean of the next seconds as the balance zero, in RAM. Sent
    /// only while it balances in a supervised run with the stick released.
    /// </summary>
    Calibrate,

    /// <summary>Reworked firmware only: the factory balance zeros again, in RAM. Sent only while it lies still, motors off.</summary>
    FactoryZero,

    /// <summary>Open firmware 2.x only: show page 5, all flags. Moves nothing and saves nothing.</summary>
    ShowFlags,

    /// <summary>Open firmware 2.x only: show page 6, the drive belt. Sent only to a robot that lies still.</summary>
    ShowBelt,

    /// <summary>
    /// Open firmware 2.x only: one value of the drive belt, in RAM; which one is in <see cref="DriveCommand.Speed"/>, the
    /// value in <see cref="DriveCommand.Argument"/>. Sent only while the robot lies still and shows page 6.
    /// </summary>
    SetBelt,

    /// <summary>Open firmware 2.x only: turn by the angle in <see cref="DriveCommand.Argument"/> (0.1°, positive = left), in a supervised run.</summary>
    TurnBy,

    /// <summary>Open firmware 2.x only: end the turn where the body is now.</summary>
    EndTurn,

    /// <summary>
    /// Open firmware 2.3.0 on: send what the black box kept of the last run (owner's approval, F7, 2026-12-23). Reads only: it moves nothing and
    /// changes nothing. Sent only to a robot that lies still with its motors off.
    /// </summary>
    FetchBox,

    /// <summary>
    /// Open firmware 2.3.0 on: which of its turning and driving laws it uses, in RAM only (owner's approval, F7, 2026-12-23); the two numbers are in
    /// <see cref="DriveCommand.Argument"/>, the turning law times 16 plus the driving law. Sent only in a supervised run, while it stands between moves.
    /// </summary>
    Law,

    /// <summary>
    /// Open firmware 2.5.0 on: come home (the owner's order F9, 2026-12-24). The firmware holds where its hands let go and which way it faced
    /// then; from wherever it stands it turns towards that place, drives there and turns to that direction. Sent only in a supervised run,
    /// while it stands with the stick released. Every stop holds; a direction or a turn asked for ends it.
    /// </summary>
    Home,

    /// <summary>
    /// Open firmware 2.7.0 on: drive by distance (the owner's order F11, 2026-12-25). <see cref="DriveCommand.Argument"/> is signed quarter turns of
    /// the drive wheel, 1 to 40 either way (5.2 cm each). The firmware drives along its course and stops by itself. Sent only as a step of a flight
    /// pattern, in a supervised run, while it stands with the stick released. Every stop holds; a direction ends it.
    /// </summary>
    Distance,

    /// <summary>
    /// Open firmware 2.9.3 on: the gyro's scale as a calibration found it (the owner's order F17, 2026-12-27). <see cref="DriveCommand.Argument"/> is
    /// two signed bytes, to the left (high) and to the right (low), in steps of 1/4000, -127 to 127 each. RAM only. Sent only with the motors off
    /// and the robot not armed; it moves nothing.
    /// </summary>
    GyroScale,

    /// <summary>
    /// Open firmware 3.1.0 on: the lab (the owner's approval F20, 2026-12-28: "one new frame for it, RAM only, bounded values, in lab patterns only").
    /// <see cref="DriveCommand.Argument"/> is two bytes: 00 PP begins the lab's program 1 to 4 (0 ends it), 01 SS chooses the set of the standing wheel's
    /// hold (0 to 6), 02 RR asks for the radius of the arcs to come (a few fixed ones, in cm; 0: the turning law's own). Sent only as a step of a
    /// flight pattern, in a supervised run, while it stands with the stick released. Every stop holds; a direction ends the lab.
    /// </summary>
    Lab,
}

/// <summary>
/// A drive set-point in hundredths: +speed = forward, +steering = left (verified on the bike).
/// <c>default</c> is the stop command. A command is checked against a device's caps when it is
/// created with <see cref="TryCreate"/>, and again, as bytes, before anything is sent.
/// </summary>
public readonly record struct DriveCommand
{
    private DriveCommand(int speed, int steering, CommandKind kind = CommandKind.Drive, int argument = 0)
    {
        Argument = argument;
        Speed = speed;
        Steering = steering;
        Kind = kind;
    }

    public static DriveCommand Stop => default;

    public static DriveCommand Neutral => new(0, 0, CommandKind.Neutral);

    public static DriveCommand Start => new(0, 0, CommandKind.Start);

    internal static DriveCommand NextPage => new(0, 0, CommandKind.NextPage);

    /// <summary>The approved settings of one page, 1 to 3. The bytes are fixed in the device's codec.</summary>
    internal static DriveCommand Gains(int page) => new(page, 0, CommandKind.Gains);

    internal static DriveCommand Calibrate => new(0, 0, CommandKind.Calibrate);

    internal static DriveCommand FactoryZero => new(0, 0, CommandKind.FactoryZero);

    internal static DriveCommand ShowFlags => new(0, 0, CommandKind.ShowFlags);

    internal static DriveCommand ShowBelt => new(0, 0, CommandKind.ShowBelt);

    internal static DriveCommand SetBelt(BeltValue which, int value) => new((int)which, 0, CommandKind.SetBelt, value);

    internal static DriveCommand TurnBy(int tenths) => new(0, 0, CommandKind.TurnBy, tenths);

    internal static DriveCommand EndTurn => new(0, 0, CommandKind.EndTurn);

    /// <summary>Every slot of the black box: the argument 00 FF. The bytes are fixed in the device's codec.</summary>
    internal static DriveCommand FetchBox => new(0, 0, CommandKind.FetchBox, 0xFF);

    /// <summary>Open firmware 2.4.0: one slot of the black box, 0 to 5. A fetch that broke off goes on with the slot it stopped in.</summary>
    internal static DriveCommand FetchSlot(int slot) => new(0, 0, CommandKind.FetchBox, slot);

    /// <summary>Open firmware 2.4.0: "I hold this run's black box" (the argument 00 FD). Reads nothing and moves nothing.</summary>
    internal static DriveCommand BoxFetched => new(0, 0, CommandKind.FetchBox, 0xFD);

    /// <summary>The turning law and the driving law, each 0 to 3. The bytes are fixed in the device's codec.</summary>
    internal static DriveCommand Law(int turns, int drives) => new(0, 0, CommandKind.Law, (turns << 4) | drives);

    /// <summary>Open firmware 2.5.0: come home. The bytes are fixed in the device's codec.</summary>
    internal static DriveCommand ComeHome => new(0, 0, CommandKind.Home);

    /// <summary>Open firmware 2.7.0: so many quarter turns of the drive wheel, forward or back. The device's codec has a frame for 1 to 40 either way only.</summary>
    internal static DriveCommand Distance(int quarters) => new(0, 0, CommandKind.Distance, quarters);

    /// <summary>Open firmware 3.1.0: the lab's program, 1 to 4; 0 ends it. The device's codec has these five frames only.</summary>
    internal static DriveCommand LabProgram(int program) => new(0, 0, CommandKind.Lab, program);

    /// <summary>Open firmware 3.1.0: the set of the standing wheel's hold, 0 to 5; 3.1.1: 0 to 6.</summary>
    internal static DriveCommand HoldSet(int set) => new(0, 0, CommandKind.Lab, 0x100 | set);

    /// <summary>Open firmware 3.1.0: the radius of the arcs to come in cm, one of the codec's fixed ones; 0: the turning law's own.</summary>
    internal static DriveCommand ArcRadius(int cm) => new(0, 0, CommandKind.Lab, 0x200 | cm);

    /// <summary>
    /// Open firmware 3.2.0 (the owner's approval F23, 2026-12-28; firmware-spec PR-28): one of the algorithm's numbers at so many per cent of the
    /// computed value. The device's codec has a frame for the numbers 0 to 3 at 70 to 130 per cent only.
    /// </summary>
    internal static DriveCommand Number(int which, int perCent) => new(0, 0, CommandKind.Lab, 0x10000 | ((which & 0xFF) << 8) | (perCent & 0xFF));

    /// <summary>
    /// Open firmware 3.7.0, command 69 KK VV (the owner's approval F28, 2026-12-30): the limit run. 00 00 ends it; 01 VV the planned lean front to back, 8 to 26°;
    /// 02 VV the lean into an arc, 8 to 22°; 03 VV a tip sideways on the spot, 0.5 to 10.0° in tenths. RAM only, over with the run.
    /// </summary>
    internal static DriveCommand Limit(int what, int value) => new(0, 0, CommandKind.Lab, 0x20000 | ((what & 0xFF) << 8) | (value & 0xFF));

    /// <summary>
    /// Open firmware 3.7.0, command 6A (the owner's approval F28): one part of the true place and heading, as a camera has it. 0: cm ahead of home, 1: cm to its
    /// left, 2: tenths of a degree from home's direction, left positive. RAM only.
    /// </summary>
    internal static DriveCommand Truth(int which, int value) => new(0, 0, CommandKind.Lab, 0x30000 | ((which & 3) << 14) | (value & 0x3FFF));

    /// <summary>Open firmware 3.7.0, command 6B (the owner's approval F28): the drive's PWM at 10 or 20 kHz, for a comparison by ear. RAM only.</summary>
    internal static DriveCommand Pwm(int kHz) => new(0, 0, CommandKind.Lab, 0x40000 | (kHz & 0xFF));

    /// <summary>Open firmware 3.8.0, command 6C (the owner's approval F29: "RULES AS DIALS, the first ten: one frame, RAM only, bounded"): a rule as a dial, or a side of the landing. RAM only.</summary>
    internal static DriveCommand Dial(int which, int value) => new(0, 0, CommandKind.Lab, 0x50000 | ((which & 0xFF) << 8) | (value & 0xFF));

    /// <summary>Open firmware 2.9.3: the gyro's scale. The device's codec has a frame for -127 to 127 either way only.</summary>
    internal static DriveCommand Scale(Devices.Unicycle.GyroScale scale) => new(0, 0, CommandKind.GyroScale, (scale.Left << 8) | (scale.Right & 0xFF));

    public CommandKind Kind { get; }

    /// <summary>Speed in hundredths (600 = 6.00), positive = forward.</summary>
    public int Speed { get; }

    /// <summary>Steering in hundredths (200 = 2.00), positive = left.</summary>
    public int Steering { get; }

    /// <summary>The number a command of the open firmware carries; 0 for every other command.</summary>
    public int Argument { get; }

    public bool IsStop => Kind == CommandKind.Drive && Speed == 0 && Steering == 0;

    public bool IsNeutral => Kind == CommandKind.Neutral;

    public bool IsStart => Kind == CommandKind.Start;

    /// <summary>Reads or sets the balance settings; only <c>SafetyController</c>'s settings step may send it.</summary>
    public bool IsSetup => Kind is CommandKind.NextPage or CommandKind.Gains;

    /// <summary>Sent only to a robot that lies still with its motors off, never while armed.</summary>
    public bool AtRestOnly => IsSetup || Kind is CommandKind.FactoryZero or CommandKind.ShowBelt or CommandKind.SetBelt or CommandKind.FetchBox;

    /// <summary>
    /// Understood only by a reworked firmware, which was recognised in this connection before anything like this is
    /// sent. The program the robot came with never gets one.
    /// </summary>
    public bool NeedsReworkedFirmware => Kind is CommandKind.Calibrate or CommandKind.FactoryZero;

    /// <summary>
    /// Understood only by the open firmware 2.x. Sent only after its version was read in this connection and while the
    /// operator has its support switched on (Settings, Experimental).
    /// </summary>
    public bool NeedsOpenFirmware => Kind is CommandKind.ShowFlags or CommandKind.ShowBelt or CommandKind.SetBelt or CommandKind.TurnBy or CommandKind.EndTurn
        or CommandKind.FetchBox or CommandKind.Law or CommandKind.Home or CommandKind.Distance or CommandKind.GyroScale or CommandKind.Lab;

    /// <summary>Sent only while the robot is not armed and its motors are off, lying or held in the hands.</summary>
    public bool MotorsOffOnly => Kind is CommandKind.GyroScale;

    /// <summary>True when the device acts on it: a direction, a turn by angle, or start. Such a command owes a stop.</summary>
    public bool IsAction => Kind is CommandKind.TurnBy or CommandKind.Home or CommandKind.Distance || (Kind == CommandKind.Lab && Argument is > 0 and < 0x100) || (!IsStop && !IsNeutral && !IsSetup && !NeedsReworkedFirmware && !NeedsOpenFirmware);

    public static bool TryCreate(int speed, int steering, DeviceCaps caps, out DriveCommand command)
    {
        if (Math.Abs(speed) > caps.MaxSpeed || Math.Abs(steering) > caps.MaxSteering)
        {
            command = Stop;
            return false;
        }

        command = new DriveCommand(speed, steering);
        return true;
    }

    public static DriveCommand Create(int speed, int steering, DeviceCaps caps) =>
        TryCreate(speed, steering, caps, out var command)
            ? command
            : throw new ArgumentOutOfRangeException(
                nameof(speed),
                $"Speed {FormatValue(speed)} or steering {FormatValue(steering)} is above the caps.");

    /// <summary>"6.00", "-2.00": two decimals, optional minus.</summary>
    public static string FormatValue(int hundredths)
    {
        var magnitude = Math.Abs(hundredths);
        var text = string.Create(CultureInfo.InvariantCulture, $"{magnitude / 100}.{magnitude % 100:00}");
        return hundredths < 0 ? "-" + text : text;
    }

    public override string ToString() => Kind != CommandKind.Drive ? Kind.ToString().ToLowerInvariant() + (Argument == 0 ? string.Empty : string.Create(CultureInfo.InvariantCulture, $" {Argument}")) : $"speed {FormatValue(Speed)}, steering {FormatValue(Steering)}";
}
