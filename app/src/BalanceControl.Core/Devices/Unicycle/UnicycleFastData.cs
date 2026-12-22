using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>
/// The frames of the open firmware's fast data, bit by bit (docs/firmware-spec/02-protocol.md, PR-19; the same as
/// docs/research/data-pack/prep/fast_frames.py, and both are tested against protocol/test-vectors.json). Thirteen bytes: a start byte
/// with its top bit set (no byte of a status line has it), 88 bits of values packed first value first and highest bit first, and the
/// CRC-8 (polynomial 0x07) of the twelve bytes before it. Receive only; <see cref="Data"/> and <see cref="State"/> build frames for
/// the simulator and the tests.
/// </summary>
public static class UnicycleFastData
{
    public const int Size = 13;

    /// <summary>What the heading of a data frame is counted modulo, in degrees.</summary>
    public const double HeadingRound = 163.84;

    private static readonly (int Bits, bool Signed)[] DataFields =
        [(12, true), (12, true), (14, false), (10, true), (10, true), (9, true), (7, true), (7, true), (7, true)];

    private static readonly (int Bits, bool Signed)[] StateFields =
        [(24, false), (3, false), (6, false), (12, false), (18, true), (11, true), (11, true), (3, false)];

    /// <summary>True for the first byte of a frame: the top bit is set. A status line has ASCII only.</summary>
    public static bool IsStart(byte value) => value >= 0x80;

    public static byte Crc8(ReadOnlySpan<byte> data)
    {
        byte crc = 0;
        foreach (var b in data)
        {
            crc ^= b;
            for (var i = 0; i < 8; i++)
            {
                crc = (byte)((crc & 0x80) != 0 ? (crc << 1) ^ 0x07 : crc << 1);
            }
        }

        return crc;
    }

    /// <summary>The frame, or null if these thirteen bytes are none (length, start byte, kind or checksum).</summary>
    public static FastFramePacket? Decode(ReadOnlySpan<byte> frame)
    {
        if (frame.Length != Size || !IsStart(frame[0]) || Crc8(frame[..^1]) != frame[^1])
        {
            return null;
        }

        var kind = (frame[0] >> 5) & 3;
        if (kind > 2)
        {
            return null;
        }

        Span<int> v = stackalloc int[9];
        var fields = kind == 2 ? StateFields : DataFields;
        var at = 8;
        for (var i = 0; i < fields.Length; i++)
        {
            var (bits, signed) = fields[i];
            var value = 0;
            for (var b = 0; b < bits; b++, at++)
            {
                value = (value << 1) | ((frame[at / 8] >> (7 - (at % 8))) & 1);
            }

            v[i] = signed && (value >> (bits - 1)) != 0 ? value - (1 << bits) : value;
        }

        return kind == 2
            ? new FastStateFrame(v[0], v[1], v[2], v[3] / 100.0, v[4] / 10.0, v[5] / 100.0, v[6] / 100.0, v[7])
            : new FastDataFrame(kind == 0 ? 4 : 8, frame[0] & 31, v[0] / 100.0, v[1] / 100.0, v[2] / 100.0, v[3] / 4.0, v[4] / 4.0, v[5] / 4.0, v[6] * 56, v[7] * 56, v[8] * 96);
    }

    /// <summary>A data frame as the firmware builds it; values outside a field's range are held at its end, as there.</summary>
    public static byte[] Data(
        int every, int count, double roll, double pitch, double heading, double flyA, double flyB, double drive, double pwmA, double pwmB, double pwmC)
    {
        var part = (long)Math.Round(heading * 100) % 16384;
        return Pack((byte)(0x80 | (every == 4 ? 0 : 0x20) | (count & 31)), DataFields,
        [
            Round(roll * 100), Round(pitch * 100), part < 0 ? part + 16384 : part, Round(flyA * 4), Round(flyB * 4), Round(drive * 4),
            Round(pwmA / 56), Round(pwmB / 56), Round(pwmC / 96),
        ]);
    }

    /// <summary>A state frame as the firmware builds it.</summary>
    public static byte[] State(int tick, int mode, int reason, double battery, double heading, double balanceRoll, double balancePitch, int late) =>
        Pack(0xC0, StateFields,
        [
            tick & 0xFFFFFF, mode, reason, Round(battery * 100), Round(heading * 10), Round(balanceRoll * 100), Round(balancePitch * 100), late,
        ]);

    private static long Round(double value) => (long)Math.Round(value, MidpointRounding.AwayFromZero);

    private static byte[] Pack(byte start, (int Bits, bool Signed)[] fields, long[] values)
    {
        var frame = new byte[Size];
        frame[0] = start;
        var at = 8;
        for (var i = 0; i < fields.Length; i++)
        {
            var (bits, signed) = fields[i];
            var (low, high) = signed ? (1 - (1L << (bits - 1)), (1L << (bits - 1)) - 1) : (0L, (1L << bits) - 1); // the firmware holds both signs at the same size
            var value = Math.Clamp(values[i], low, high) & ((1L << bits) - 1);
            for (var b = bits - 1; b >= 0; b--, at++)
            {
                frame[at / 8] |= (byte)(((value >> b) & 1) << (7 - (at % 8)));
            }
        }

        frame[^1] = Crc8(frame.AsSpan(0, Size - 1));
        return frame;
    }
}
