using BalanceControl.Core.Protocol;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>One frame the app may send to the unicycle.</summary>
public sealed record UnicycleFrame(string Name, DriveCommand Command, IReadOnlyList<byte> Bytes);

/// <summary>
/// Every frame the app can send to the unicycle, byte for byte: keys 1 (start) and 2 (stop), the
/// released joystick and eight joystick directions; for the step after switching on also key 8 (next
/// page) and the three pages of approved settings; for a reworked firmware also its two zero commands.
/// Nothing is computed, so no other key, angle or parameter frame can come out of here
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

    private const string ParameterFrame = "only the three approved pages of balance settings may be written (AA AF)";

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
    ];

    public static UnicycleFrame Find(DriveCommand command) =>
        Frames.FirstOrDefault(f => f.Command == command)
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
            return ParameterFrame;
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
            (0x76, _) => "only the two zero commands of the reworked firmware are allowed on the slider frame",
            _ => "not a frame the app may send",
        };
    }

    private static DriveCommand Direction(int drive, int turn) => DriveCommand.Create(drive, turn, Caps);
}
