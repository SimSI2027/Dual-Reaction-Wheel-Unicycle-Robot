using System.Globalization;
using System.Text;
using BalanceControl.Core.Protocol;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>One frame the app may send to the unicycle.</summary>
public sealed record UnicycleFrame(string Name, DriveCommand Command, IReadOnlyList<byte> Bytes);

/// <summary>
/// Every frame the app can send to the unicycle, byte for byte: keys 1 (start) and 2 (stop), the
/// released joystick and eight joystick directions; for the step after switching on also key 8 (next
/// page) and the three pages of approved settings; for a reworked firmware also its two zero commands; for the
/// open firmware 2.x its pages 5 and 6 and six fixed turns, from 2.3.0 on the fetch of its black box and the sixteen choices of its laws
/// (owner's approval, F7, 2026-12-23), from 2.5.0 on "come home" (the owner's order F9, 2026-12-24), and from 2.7.0 on the drive by distance, 1 to 40
/// quarter turns of the drive wheel either way, and half and full turns, both for a flight pattern only (the owner's order F11, 2026-12-25). One kind of
/// frame is computed: one value of the drive belt, within the firmware's own bounds. No other key, angle or parameter frame can come out of here
/// (docs/devices/unicycle/protocol.md).
/// <para>
/// The joystick frame carries an angle as the sum of two bytes: 270 forward, 90 back, 180 left,
/// 0 (sent as 1) right, 510 released. The firmware has fixed speeds and no magnitude.
/// </para>
/// </summary>
public static class UnicycleFrameCodec
{
    /// <summary>Full deflection: the stick is on or off.</summary>
    internal const int On = 100;

    /// <summary>One fixed deflection. Declared before <see cref="Frames"/>, which needs it.</summary>
    internal static DeviceCaps Caps { get; } = new(
        MaxSpeed: On, MaxSteering: On, VerifiedSpeed: On, MinSelectableSpeed: On, SpeedStep: 25, SteeringAmount: On);

    private const string ParameterFrame = "only the three approved pages of balance settings and the drive belt's two values may be written (AA AF)";

    /// <summary>
    /// The turns by angle the app offers, in tenths of a degree, positive = left. Larger ones do not fit in a run of
    /// 30 seconds (a turn of 360° takes about a minute).
    /// </summary>
    public static IReadOnlyList<int> Turns { get; } = [150, 450, 900, -150, -450, -900];

    /// <summary>Half and full turns, in tenths of a degree: only a flight pattern asks for them (the owner's order F11, 2026-12-25).</summary>
    public static IReadOnlyList<int> PatternTurns { get; } = [1800, 3600, -1800, -3600];

    /// <summary>The radii of an arc the app may ask for, in cm (open firmware 3.1.0, command 67 02 RR): 0 for the turning law's own, and the ladder's six.</summary>
    public static IReadOnlyList<int> ArcRadii { get; } = [0, 60, 45, 30, 20, 15, 12];

    /// <summary>
    /// The ring's radii in cm (open firmware 3.9.1; the owner's order F32, 2027-01-01: "Radii 45 or what the map allows, 40, 35, 30, 25, 20, 15 cm"), largest first.
    /// Three of them are new to command 67 02 RR: 40, 35 and 25 (<see cref="RingRadiiMore"/>); the firmware has taken any radius from 12 to 60 cm since 3.1.0.
    /// </summary>
    public static IReadOnlyList<int> RingRadii { get; } = [45, 40, 35, 30, 25, 20, 15];

    /// <inheritdoc cref="RingRadii"/>
    public static IReadOnlyList<int> RingRadiiMore { get; } = [40, 35, 25];

    /// <summary>
    /// What one press of the left or right arrow key turns it by after ten spins, in tenths of a degree: only in that step of a flight pattern
    /// (the owner's order F19, 2026-12-28: "I turn it with the arrow keys until it faces as at the start").
    /// </summary>
    public static IReadOnlyList<int> AlignTurns { get; } = [50, -50];

    /// <summary>The longest drive by distance, in quarter turns of the drive wheel (the firmware's own bound, PR-25).</summary>
    public const int MostQuarters = 40;

    /// <summary>What the drive wheel rolls in a quarter turn, in metres.</summary>
    public const double MetresPerQuarter = 0.052;

    /// <summary>All of them, with the names used in protocol/devices/unicycle.yaml.</summary>
    public static IReadOnlyList<UnicycleFrame> Frames { get; } =
    [
        new("stop", DriveCommand.Stop, [0x79, 0x62, 0x02, 0x0A, 0x0D]),
        new("neutral", DriveCommand.Neutral, [0x79, 0x64, 0xFF, 0xFF, 0x0A, 0x0D]),
        new("start", DriveCommand.Start, [0x79, 0x62, 0x01, 0x0A, 0x0D]),
        new("forward", Direction(On, 0), [0x79, 0x64, 0xFF, 0x0F, 0x0A, 0x0D]),
        new("back", Direction(-On, 0), [0x79, 0x64, 0x5A, 0x00, 0x0A, 0x0D]),
        new("spin_left", Direction(0, On), [0x79, 0x64, 0xB4, 0x00, 0x0A, 0x0D]),
        new("spin_right", Direction(0, -On), [0x79, 0x64, 0x01, 0x00, 0x0A, 0x0D]),
        new("forward_left", Direction(On, On), [0x79, 0x64, 0xDF, 0x00, 0x0A, 0x0D]),
        new("forward_right", Direction(On, -On), [0x79, 0x64, 0xFF, 0x3B, 0x0A, 0x0D]),
        new("back_left", Direction(-On, On), [0x79, 0x64, 0x86, 0x00, 0x0A, 0x0D]),
        new("back_right", Direction(-On, -On), [0x79, 0x64, 0x2B, 0x00, 0x0A, 0x0D]),

        // RAM only, gone at power-off. AA AF, five lengths, the five values in ASCII digits.
        new("next_page", DriveCommand.NextPage, [0x79, 0x62, 0x08, 0x0A, 0x0D]),
        new("gains_1", DriveCommand.Gains(1), [0xAA, 0xAF, 0x03, 0x01, 0x02, 0x01, 0x02, 0x37, 0x30, 0x30, 0x33, 0x33, 0x33, 0x35, 0x31, 0x33, 0x0A, 0x0D]), // 700 3 33 5 13
        new("gains_2", DriveCommand.Gains(2), [0xAA, 0xAF, 0x02, 0x01, 0x01, 0x04, 0x01, 0x33, 0x32, 0x39, 0x33, 0x31, 0x34, 0x30, 0x30, 0x33, 0x0A, 0x0D]), // 32 9 3 1400 3
        new("gains_3", DriveCommand.Gains(3), [0xAA, 0xAF, 0x02, 0x03, 0x02, 0x02, 0x02, 0x34, 0x30, 0x33, 0x39, 0x30, 0x36, 0x34, 0x32, 0x35, 0x33, 0x30, 0x0A, 0x0D]), // 40 390 64 25 30

        // For a reworked firmware only, and only once it was recognised in this connection (owner's work order
        // 2026-12-13). The carrier is the slider frame, which the stock program stores and never reads.
        new("calibrate_zero", DriveCommand.Calibrate, [0x79, 0x76, 0xC1, 0x0A, 0x0D]),
        new("factory_zero", DriveCommand.FactoryZero, [0x79, 0x76, 0xC2, 0x0A, 0x0D]),

        // For the open firmware 2.x only, recognised in this connection and with its support switched on (owner's work
        // order 2026-12-16). 79 78, command, argument high and low byte, CRC-8 of those three, 0A 0D.
        new("show_flags", DriveCommand.ShowFlags, [0x79, 0x78, 0x60, 0x00, 0x00, 0xC5, 0x0A, 0x0D]),
        new("show_belt", DriveCommand.ShowBelt, [0x79, 0x78, 0x61, 0x00, 0x00, 0xAE, 0x0A, 0x0D]),
        new("turn_left_15", DriveCommand.TurnBy(150), [0x79, 0x78, 0x10, 0x00, 0x96, 0x49, 0x0A, 0x0D]),
        new("turn_left_45", DriveCommand.TurnBy(450), [0x79, 0x78, 0x10, 0x01, 0xC2, 0xF7, 0x0A, 0x0D]),
        new("turn_left_90", DriveCommand.TurnBy(900), [0x79, 0x78, 0x10, 0x03, 0x84, 0x08, 0x0A, 0x0D]),
        new("turn_right_15", DriveCommand.TurnBy(-150), [0x79, 0x78, 0x10, 0xFF, 0x6A, 0x64, 0x0A, 0x0D]),
        new("turn_right_45", DriveCommand.TurnBy(-450), [0x79, 0x78, 0x10, 0xFE, 0x3E, 0xDA, 0x0A, 0x0D]),
        new("turn_right_90", DriveCommand.TurnBy(-900), [0x79, 0x78, 0x10, 0xFC, 0x7C, 0x39, 0x0A, 0x0D]),
        new("end_turn", DriveCommand.EndTurn, [0x79, 0x78, 0x11, 0x00, 0x00, 0xC9, 0x0A, 0x0D]),

        // Open firmware 2.3.0 on (owner's approval, F7, 2026-12-23). 62 with 00 FF: send every slot of the black box; it reads only. 63: the turning
        // law (high four bits) and the driving law (low four), each 0 to 3, in RAM. The checksum is the CRC-8 of the three bytes before it.
        new("fetch_box", DriveCommand.FetchBox, [0x79, 0x78, 0x62, 0x00, 0xFF, 0xE0, 0x0A, 0x0D]),

        // Open firmware 2.4.0 on (the owner's order F8, 2026-12-24): 62 with 00 00 to 00 05 sends one slot of the black box, so that a fetch that
        // broke off goes on where it stopped; 62 with 00 FD says "I hold it". Both read only: nothing moves, nothing is stored on the robot.
        .. Enumerable.Range(0, BoxSlots).Select(slot => Box(string.Create(CultureInfo.InvariantCulture, $"fetch_box_{slot}"), DriveCommand.FetchSlot(slot))),
        Box("box_fetched", DriveCommand.BoxFetched),
        .. Laws(),

        // Open firmware 2.5.0 on (the owner's order F9, 2026-12-24): 64 with 00 00, "come home". The firmware holds the place and the direction.
        new("come_home", DriveCommand.ComeHome, [0x79, 0x78, 0x64, 0x00, 0x00, UnicycleFastData.Crc8([0x64, 0x00, 0x00]), 0x0A, 0x0D]),

        // The owner's order F11 (2026-12-25), for a flight pattern only: half and full turns (10), and from 2.7.0 on the drive by distance (65), whose
        // argument is signed quarter turns of the drive wheel, 1 to 40 either way. Never 65 with 0 or beyond 40.
        .. PatternTurns.Select(tenths => Command(string.Create(CultureInfo.InvariantCulture, $"turn_{(tenths > 0 ? "left" : "right")}_{Math.Abs(tenths) / 10}"), DriveCommand.TurnBy(tenths), 0x10)),
        .. AlignTurns.Select(tenths => Command(string.Create(CultureInfo.InvariantCulture, $"turn_{(tenths > 0 ? "left" : "right")}_{Math.Abs(tenths) / 10}"), DriveCommand.TurnBy(tenths), 0x10)), // F19: after ten spins, an arrow key
        .. Enumerable.Range(1, MostQuarters).Select(q => Command(string.Create(CultureInfo.InvariantCulture, $"forward_by_{q}"), DriveCommand.Distance(q), 0x65)),
        .. Enumerable.Range(1, MostQuarters).Select(q => Command(string.Create(CultureInfo.InvariantCulture, $"back_by_{q}"), DriveCommand.Distance(-q), 0x65)),

        // The owner's approval F20 (2026-12-28), for a lab pattern only, from 3.1.0 on: the lab (67). 00 PP its program 1 to 4 and 0 to end it, 01 SS the
        // set of the standing wheel's hold, 02 RR the radius of the arcs to come. RAM only. Never 67 with another argument.
        .. Enumerable.Range(0, LabPrograms + 1).Select(p => Command(string.Create(CultureInfo.InvariantCulture, $"lab_{p}"), DriveCommand.LabProgram(p), 0x67)),
        .. Enumerable.Range(0, HoldSets).Select(s => Command(string.Create(CultureInfo.InvariantCulture, $"hold_set_{s}"), DriveCommand.HoldSet(s), 0x67)),
        .. ArcRadii.Select(cm => Command(string.Create(CultureInfo.InvariantCulture, $"arc_radius_{cm}"), DriveCommand.ArcRadius(cm), 0x67)),
        .. RingRadiiMore.Select(cm => Command(string.Create(CultureInfo.InvariantCulture, $"arc_radius_{cm}"), DriveCommand.ArcRadius(cm), 0x67)), // F32: the ring's

        // The owner's approval F28 (2026-12-30), from 3.7.0 on: the drive's PWM at 10 or 20 kHz (6B), "a frame that switches 10 and 20 for a comparison by ear".
        PwmFrame(10), PwmFrame(20),
    ];

    private static UnicycleFrame PwmFrame(int kHz)
    {
        byte[] body = [0x6B, 0x00, (byte)kHz];
        return new UnicycleFrame(string.Create(CultureInfo.InvariantCulture, $"pwm_{kHz}"), DriveCommand.Pwm(kHz), [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
    }

    /// <summary>The lab's programs (firmware-spec PR-27): 1 the sets and the pushes, 2 the pushes and the random orders, 3 the sets, 4 the random orders.</summary>
    public const int LabPrograms = 4;

    /// <summary>The sets of the standing wheel's hold that the firmware has (CT-40).</summary>
    public const int HoldSets = 12;

    /// <summary>The limit run's bounds (firmware-spec PR-33), as the firmware holds them: the planned lean front to back and into an arc in degrees, a tip on the spot in tenths.</summary>
    public const int LimitPitchLeast = 8;

    /// <inheritdoc cref="LimitPitchLeast"/>
    public const int LimitPitchMost = 26;

    /// <inheritdoc cref="LimitPitchLeast"/>
    public const int LimitRollLeast = 8;

    /// <inheritdoc cref="LimitPitchLeast"/>
    public const int LimitRollMost = 22;

    /// <inheritdoc cref="LimitPitchLeast"/>
    public const int LimitTipLeast = 5;

    /// <inheritdoc cref="LimitPitchLeast"/>
    public const int LimitTipMost = 100;

    /// <summary>The true place's bounds (firmware-spec PR-34): cm from home either way, and tenths of a degree.</summary>
    public const int TruthFar = 1000;

    /// <inheritdoc cref="TruthFar"/>
    public const int TruthTurn = 1800;

    /// <summary>
    /// Command 69 (open firmware 3.7.0 on; the owner's approval F28, 2026-12-30): "LIMIT RUNS only, told by one new frame, RAM only, over at the end of the run".
    /// 00 00 ends it; 01 the planned lean front to back; 02 the lean into an arc; 03 a tip on the spot. Null for anything outside the firmware's own bounds.
    /// </summary>
    private static UnicycleFrame? LimitFrame(DriveCommand command)
    {
        if (command.Kind != CommandKind.Lab || (command.Argument >> 16) != 2)
        {
            return null;
        }

        var (what, value) = ((command.Argument >> 8) & 0xFF, command.Argument & 0xFF);
        var allowed = what switch
        {
            0 => value == 0,
            1 => value is >= LimitPitchLeast and <= LimitPitchMost,
            2 => value is >= LimitRollLeast and <= LimitRollMost,
            3 => value is >= LimitTipLeast and <= LimitTipMost,
            _ => false,
        };
        if (!allowed)
        {
            return null;
        }

        byte[] body = [0x69, (byte)what, (byte)value];
        return new UnicycleFrame("limit", command, [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
    }

    /// <summary>Exactly a frame of <see cref="LimitFrame"/>: built again from what it says and compared.</summary>
    private static bool IsLimitFrame(ReadOnlySpan<byte> frame) =>
        frame.Length == 8 && frame[2] == 0x69 && LimitFrame(DriveCommand.Limit(frame[3], frame[4])) is { } expected && frame.SequenceEqual(expected.Bytes.ToArray());

    /// <summary>
    /// The dials' bounds (firmware-spec PR-36), as the firmware holds them: the twelve rules (0 as a value: as built), then the landing's four sides in steps of
    /// 5 cm: ahead, behind, to the left, to the right. The wheels' dial (4) takes 10 or 20 only.
    /// </summary>
    public static IReadOnlyList<(int Least, int Most)> DialRanges { get; } =
        [(2, 60), (4, 40), (10, 20), (60, 70), (10, 20), (90, 115), (1, 7), (8, 50), (46, 60), (12, 30), (20, 40), (8, 16), (20, 200), (4, 100), (4, 100), (4, 100)];

    /// <summary>The first dial that is a side of the landing: such a dial is never told 0 (a landing that was told is not taken away).</summary>
    public const int DialAhead = 12;

    /// <summary>
    /// Command 6C (open firmware 3.8.0 on; the owner's approval F29, 2026-12-31): "RULES AS DIALS, the first ten: one frame, RAM only, bounded as in F28-LOG
    /// section 18, back to normal at power-off", and the landing the fence keeps the robot in. FF FF: every rule as built. Null for anything outside the bounds.
    /// </summary>
    private static UnicycleFrame? DialFrame(DriveCommand command)
    {
        if (command.Kind != CommandKind.Lab || (command.Argument >> 16) != 5)
        {
            return null;
        }

        var (which, value) = ((command.Argument >> 8) & 0xFF, command.Argument & 0xFF);
        var allowed = (which == 0xFF && value == 0xFF)
            || (which < DialRanges.Count && ((value == 0 && which < DialAhead) || (value >= DialRanges[which].Least && value <= DialRanges[which].Most && (which != 4 || value % 10 == 0))));
        if (!allowed)
        {
            return null;
        }

        byte[] body = [0x6C, (byte)which, (byte)value];
        return new UnicycleFrame("dial", command, [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
    }

    /// <summary>Exactly a frame of <see cref="DialFrame"/>: built again from what it says and compared.</summary>
    private static bool IsDialFrame(ReadOnlySpan<byte> frame) =>
        frame.Length == 8 && frame[2] == 0x6C && DialFrame(DriveCommand.Dial(frame[3], frame[4])) is { } expected && frame.SequenceEqual(expected.Bytes.ToArray());

    /// <summary>The fourteen signed bits of a part of the true place, as a number.</summary>
    private static int TruthValue(int argument) => ((argument & 0x3FFF) ^ 0x2000) - 0x2000;

    /// <summary>
    /// Command 6A (open firmware 3.7.0 on; the owner's approval F28): "One new frame that tells the robot its true place and heading: RAM only, bounded".
    /// The top two bits say which part, the other fourteen its value. Null for a fourth part, a place beyond 10 m or a heading beyond 180°.
    /// </summary>
    private static UnicycleFrame? TruthFrame(DriveCommand command)
    {
        if (command.Kind != CommandKind.Lab || (command.Argument >> 16) != 3)
        {
            return null;
        }

        var (which, value) = ((command.Argument >> 14) & 3, TruthValue(command.Argument));
        if (which > 2 || Math.Abs(value) > (which == 2 ? TruthTurn : TruthFar))
        {
            return null;
        }

        var argument = (which << 14) | (value & 0x3FFF);
        byte[] body = [0x6A, (byte)(argument >> 8), (byte)argument];
        return new UnicycleFrame("truth", command, [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
    }

    /// <summary>Exactly a frame of <see cref="TruthFrame"/>: built again from what it says and compared.</summary>
    private static bool IsTruthFrame(ReadOnlySpan<byte> frame) =>
        frame.Length == 8 && frame[2] == 0x6A && TruthFrame(DriveCommand.Truth(frame[3] >> 6, TruthValue((frame[3] << 8) | frame[4]))) is { } expected
        && frame.SequenceEqual(expected.Bytes.ToArray());

    /// <summary>The algorithm's numbers that command 68 names (firmware-spec PR-28): the answer to lean and tipping front to back, to the wheel's speed and place, to lean and tipping sideways, the hum's size.</summary>
    public const int AlgorithmNumbers = 4;

    /// <summary>Per cent of the computed value a number may be at: the owner's bound of 30 % (F23), which the firmware holds too.</summary>
    public const int NumberLeast = 70;

    /// <inheritdoc cref="NumberLeast"/>
    public const int NumberMost = 130;

    /// <summary>
    /// Command 68 (open firmware 3.2.0 on; the owner's approval F23, 2026-12-28): one of the algorithm's numbers, 0 to 3, at 70 to 130 per cent of
    /// the computed value. RAM only. Null for anything else: the firmware refuses it too.
    /// </summary>
    private static UnicycleFrame? NumberFrame(DriveCommand command)
    {
        if (command.Kind != CommandKind.Lab || (command.Argument >> 16) != 1)
        {
            return null;
        }

        var (which, perCent) = ((command.Argument >> 8) & 0xFF, command.Argument & 0xFF);
        if (which >= AlgorithmNumbers || perCent is < NumberLeast or > NumberMost)
        {
            return null;
        }

        byte[] body = [0x68, (byte)which, (byte)perCent];
        return new UnicycleFrame("number", command, [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
    }

    /// <summary>Exactly a frame of <see cref="NumberFrame"/>: built again from what it says and compared.</summary>
    private static bool IsNumberFrame(ReadOnlySpan<byte> frame) =>
        frame.Length == 8 && frame[2] == 0x68 && NumberFrame(DriveCommand.Number(frame[3], frame[4])) is { } expected && frame.SequenceEqual(expected.Bytes.ToArray());

    /// <summary>A command of the open firmware with its argument, high byte first, and its checksum.</summary>
    private static UnicycleFrame Command(string name, DriveCommand command, byte code)
    {
        byte[] body = [code, (byte)(command.Argument >> 8), (byte)command.Argument];
        return new UnicycleFrame(name, command, [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
    }

    /// <summary>The slots of the black box: the end of the run, its start, four moments.</summary>
    public const int BoxSlots = 6;

    private static UnicycleFrame Box(string name, DriveCommand command)
    {
        byte[] body = [0x62, 0x00, (byte)command.Argument];
        return new UnicycleFrame(name, command, [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
    }

    /// <summary>How many turning laws and driving laws the firmware carries (2.3.0).</summary>
    public const int LawsEach = 4;

    private static IEnumerable<UnicycleFrame> Laws()
    {
        for (var turns = 0; turns < LawsEach; turns++)
        {
            for (var drives = 0; drives < LawsEach; drives++)
            {
                byte[] body = [0x63, 0x00, (byte)((turns << 4) | drives)];
                yield return new UnicycleFrame(string.Create(CultureInfo.InvariantCulture, $"law_{turns}{drives}"), DriveCommand.Law(turns, drives),
                    [0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]);
            }
        }
    }

    /// <summary>
    /// A settings frame for page 6 with one value; the other four slots have length 0, which leaves them alone. Null for a
    /// value outside the firmware's bounds.
    /// </summary>
    private static byte[]? BeltBytes(BeltValue which, int value)
    {
        if (!BeltSettings.Allowed(which, value))
        {
            return null;
        }

        var digits = Encoding.ASCII.GetBytes(value.ToString(CultureInfo.InvariantCulture));
        var length = (byte)digits.Length;
        byte[] head = which == BeltValue.Slack ? [0xAA, 0xAF, length, 0, 0, 0, 0] : [0xAA, 0xAF, 0, length, 0, 0, 0];
        return [.. head, .. digits, 0x0A, 0x0D];
    }

    private static UnicycleFrame? BeltFrame(DriveCommand command) =>
        command.Kind == CommandKind.SetBelt && BeltBytes((BeltValue)command.Speed, command.Argument) is { } bytes
            ? new UnicycleFrame((BeltValue)command.Speed == BeltValue.Slack ? "belt_slack" : "belt_change", command, bytes)
            : null;

    /// <summary>Exactly a frame of <see cref="BeltBytes"/>: built again from what it says and compared.</summary>
    private static bool IsBeltFrame(ReadOnlySpan<byte> frame)
    {
        if (frame.Length < 10 || frame[0] != 0xAA || frame[1] != 0xAF)
        {
            return false;
        }

        var which = frame[2] > 0 ? BeltValue.Slack : BeltValue.MaxChange;
        return int.TryParse(frame[7..^2], NumberStyles.None, CultureInfo.InvariantCulture, out var value)
            && BeltBytes(which, value) is { } expected && frame.SequenceEqual(expected);
    }

    /// <summary>
    /// Command 66 (open firmware 2.9.3 on; the owner's order F17, 2026-12-27): the gyro's scale, two signed bytes in steps of 1/4000. Null for a
    /// value outside -127 to 127: -128 is refused by the firmware too.
    /// </summary>
    private static UnicycleFrame? ScaleFrame(GyroScale scale) =>
        scale.Allowed ? Command("gyro_scale", DriveCommand.Scale(scale), 0x66) : null;

    /// <summary>Exactly a frame of <see cref="ScaleFrame"/>: built again from what it says and compared.</summary>
    private static bool IsScaleFrame(ReadOnlySpan<byte> frame) =>
        frame.Length == 8 && frame[2] == 0x66 && ScaleFrame(new GyroScale((sbyte)frame[3], (sbyte)frame[4])) is { } expected && frame.SequenceEqual(expected.Bytes.ToArray());

    public static UnicycleFrame Find(DriveCommand command) =>
        Frames.FirstOrDefault(f => f.Command == command) ?? BeltFrame(command)
        ?? (command.Kind == CommandKind.GyroScale ? ScaleFrame(new GyroScale(command.Argument >> 8, (sbyte)command.Argument)) : null)
        ?? NumberFrame(command) ?? LimitFrame(command) ?? TruthFrame(command) ?? DialFrame(command)
        ?? throw new InvalidOperationException($"The unicycle has no frame for {command}.");

    /// <summary>Null only for the exact bytes of one of <see cref="Frames"/>.</summary>
    public static string? ForbiddenReason(ReadOnlySpan<byte> frame)
    {
        foreach (var known in Frames)
        {
            if (frame.SequenceEqual(known.Bytes.ToArray()))
            {
                return null;
            }
        }

        if (frame.Length > 0 && frame[0] == 0xAA)
        {
            return IsBeltFrame(frame) ? null : ParameterFrame;
        }

        if (frame.Length > 1 && frame[0] == 0x79 && frame[1] == 0x78 && (IsScaleFrame(frame) || IsNumberFrame(frame) || IsLimitFrame(frame) || IsTruthFrame(frame) || IsDialFrame(frame)))
        {
            return null;
        }

        if (frame.Length < 5 || frame[0] != 0x79 || frame[^2] != 0x0A || frame[^1] != 0x0D)
        {
            return "a cut or malformed frame can lock the robot's parser until it is switched off";
        }

        return (frame[1], frame[2]) switch
        {
            (0x62, 9) => "key 9 saves all settings to the EEPROM",
            (0x62, 6 or 7) => "keys 6 and 7 change the target heading",
            (0x62, 3) => "key 3 switches the heading mode, which ignores the joystick release",
            (0x62, _) => "only keys 1, 2 and 8 are allowed",
            (0x64, _) => "only the eight joystick directions and released are allowed",
            (0x78, _) => "only pages 5 and 6, the fixed turns and their end, the fetch of the black box, the choice of a law, \"come home\", the drive by distance of 1 to 40 quarter turns, the gyro's scale of -127 to 127 and the lab's nineteen frames are allowed of the open firmware's commands",
            (0x76, _) => "only the two zero commands of the reworked firmware are allowed on the slider frame",
            _ => "not a frame the app may send",
        };
    }

    private static DriveCommand Direction(int drive, int turn) => DriveCommand.Create(drive, turn, Caps);
}
