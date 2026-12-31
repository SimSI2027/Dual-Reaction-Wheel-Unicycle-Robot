using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>
/// The frames of the open firmware's fast data, bit by bit (docs/firmware-spec/02-protocol.md, PR-19; the same as
/// docs/research/data-pack/prep/fast_frames.py, and both are tested against protocol/test-vectors.json). Thirteen bytes: a start byte
/// with its top bit set (no byte of a status line has it), 88 bits of values packed first value first and highest bit first, and the
/// CRC-8 (polynomial 0x07) of the twelve bytes before it. Receive only; <see cref="Data"/>, <see cref="State"/> and <see cref="Law"/>
/// build frames for the simulator and the tests.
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

    // The law frame of 2.1.1: phase, asked, time in the phase, sweeps, heading to go, A + B planned, speed planned, grip, creep, cost of a
    // stop, gentle, drive motor's strength, steering, tyre.
    private static readonly (int Bits, bool Signed)[] LawFields =
        [(4, false), (4, false), (6, false), (3, false), (12, true), (8, true), (8, true), (8, false), (7, false), (6, false), (4, false), (6, false), (7, false), (5, false)];

    /// <summary>The start bytes of 2.3.0's other frames of this size (PR-22, PR-23): a slot of the black box, its data, its end; a note of the law.</summary>
    public const byte BoxSlot = 0xC1;
    public const byte BoxData = 0xC2;
    public const byte BoxEnd = 0xC3;
    public const byte NoteStart = 0xC4;

    private static int Bits(ReadOnlySpan<byte> frame, int from, int count)
    {
        var value = 0;
        for (var at = from; at < from + count; at++)
        {
            value = (value << 1) | ((frame[at / 8] >> (7 - (at % 8))) & 1);
        }

        return value;
    }

    /// <summary>A note as the firmware builds it.</summary>
    public static byte[] Note(int tick, int what, int turnLaw, int driveLaw, int a, int b) =>
        Pack(NoteStart, [(24, false), (4, false), (4, false), (4, false), (16, false), (16, false), (4, false)], [tick & 0xFFFFFF, what & 15, turnLaw, driveLaw, a & 0xFFFF, b & 0xFFFF, what >> 4]);

    /// <summary>The head of a slot of the black box as the firmware builds it.</summary>
    public static byte[] BoxHead(int slot, int kind, int sub, int records, int lastTick, int trigger, int reason, int run, int turnLaw, int driveLaw) =>
        Pack(BoxSlot, [(4, false), (4, false), (4, false), (12, false), (24, false), (12, false), (6, false), (8, false), (4, false), (4, false)],
            [slot, kind, sub, records, lastTick & 0xFFFFFF, trigger, reason, run, turnLaw, driveLaw]);

    /// <summary>Ten bytes of a slot's records.</summary>
    public static byte[] BoxBytes(int count, ReadOnlySpan<byte> ten)
    {
        var frame = new byte[Size];
        frame[0] = BoxData;
        frame[1] = (byte)count;
        ten[..Math.Min(10, ten.Length)].CopyTo(frame.AsSpan(2));
        frame[^1] = Crc8(frame.AsSpan(0, Size - 1));
        return frame;
    }

    /// <summary>The end of a slot: how many data frames, the CRC-16 (CCITT, begun with FFFF) of its records, how many bytes they are.</summary>
    public static byte[] BoxTail(int slot, bool last, int frames, int crc, int bytes) =>
        Pack(BoxEnd, [(4, false), (4, false), (16, false), (16, false), (16, false)], [slot, last ? 1 : 0, frames, crc, bytes]);

    /// <summary>The CRC-16 that closes a slot of the black box.</summary>
    public static int Crc16(ReadOnlySpan<byte> data)
    {
        var crc = 0xFFFF;
        foreach (var b in data)
        {
            crc ^= b << 8;
            for (var i = 0; i < 8; i++)
            {
                crc = ((crc & 0x8000) != 0 ? (crc << 1) ^ 0x1021 : crc << 1) & 0xFFFF;
            }
        }

        return crc;
    }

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

    /// <summary>
    /// The frame, or null if these thirteen bytes are none (length, start byte, kind or checksum). <paramref name="wide"/>: the frame is from a firmware
    /// 3.7.0 or later, whose data frames have the two leans in steps of 0.02° (to ±40.94°, so that a limit run's 30° fit; 0.01° and ±20.47° before).
    /// </summary>
    public static FastFramePacket? Decode(ReadOnlySpan<byte> frame, bool wide = false)
    {
        var lean = wide ? 50.0 : 100.0;
        if (frame.Length != Size || !IsStart(frame[0]) || Crc8(frame[..^1]) != frame[^1])
        {
            return null;
        }

        if (frame[0] is >= BoxSlot and <= NoteStart)
        {
            return frame[0] switch
            {
                BoxSlot => new FastBoxFrame(1, Bits(frame, 8, 4), Bits(frame, 20, 12), false, Convert.ToHexString(frame)),
                BoxData => new FastBoxFrame(2, -1, 0, false, Convert.ToHexString(frame)),
                BoxEnd => new FastBoxFrame(3, Bits(frame, 8, 4), 0, Bits(frame, 12, 4) != 0, Convert.ToHexString(frame)),
                _ => new FastNoteFrame(Bits(frame, 8, 24), Bits(frame, 32, 4) | (Bits(frame, 76, 4) << 4), Bits(frame, 36, 4), Bits(frame, 40, 4), (short)Bits(frame, 44, 16), (short)Bits(frame, 60, 16)),
            };
        }

        var kind = (frame[0] >> 5) & 3;
        if (kind == 2 && frame[0] != 0xC0)
        {
            return null; // a state frame has no count: nothing this app knows
        }

        Span<int> v = stackalloc int[14];
        var fields = kind == 3 ? LawFields : kind == 2 ? StateFields : DataFields;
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

        if (kind == 3)
        {
            return new FastLawFrame(v[0], v[1], v[2] / 10.0, v[3], v[4] / 10.0, v[5], v[6] / 10.0, Math.Round(v[7] / 80.0, 4), Math.Round(v[8] / 40.0, 4),
                Math.Round(v[9] * 0.03, 4), Math.Round(v[10] / 15.0, 4), Math.Round(0.5 + (v[11] * 0.01), 2), v[12] / 10.0, v[13] / 10.0);
        }

        return kind == 2
            ? new FastStateFrame(v[0], v[1], v[2], v[3] / 100.0, v[4] / 10.0, v[5] / 100.0, v[6] / 100.0, v[7])
            : new FastDataFrame(kind == 0 ? 4 : 8, frame[0] & 31, v[0] / lean, v[1] / lean, v[2] / 100.0, v[3] / 4.0, v[4] / 4.0, v[5] / 4.0, v[6] * 56, v[7] * 56, v[8] * 96);
    }

    /// <summary>A data frame as the firmware builds it; values outside a field's range are held at its end, as there. <paramref name="wide"/>: as 3.7.0 does, the leans in steps of 0.02°.</summary>
    public static byte[] Data(
        int every, int count, double roll, double pitch, double heading, double flyA, double flyB, double drive, double pwmA, double pwmB, double pwmC, bool wide = false)
    {
        var part = (long)Math.Round(heading * 100) % 16384;
        var lean = wide ? 50 : 100;
        return Pack((byte)(0x80 | (every == 4 ? 0 : 0x20) | (count & 31)), DataFields,
        [
            Round(roll * lean), Round(pitch * lean), part < 0 ? part + 16384 : part, Round(flyA * 4), Round(flyB * 4), Round(drive * 4),
            Round(pwmA / 56), Round(pwmB / 56), Round(pwmC / 96),
        ]);
    }

    /// <summary>A state frame as the firmware builds it.</summary>
    public static byte[] State(int tick, int mode, int reason, double battery, double heading, double balanceRoll, double balancePitch, int late) =>
        Pack(0xC0, StateFields,
        [
            tick & 0xFFFFFF, mode, reason, Round(battery * 100), Round(heading * 10), Round(balanceRoll * 100), Round(balancePitch * 100), late,
        ]);

    /// <summary>A law frame as the firmware builds it (2.1.1).</summary>
    public static byte[] Law(FastLawFrame law) =>
        Pack(0xE0, LawFields,
        [
            law.Phase, law.Asked, Round(law.PhaseSeconds * 10), law.Sweeps, Round(law.ToGo * 10), law.PlanCommon, Round(law.PlanSpeed * 10), Round(law.Grip * 80),
            Round(law.Creep * 40), Round(law.StopCost / 0.03), Round(law.Gentle * 15), Round((law.Strength - 0.5) * 100), Round(law.Steering * 10), Round(law.Tyre * 10),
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
