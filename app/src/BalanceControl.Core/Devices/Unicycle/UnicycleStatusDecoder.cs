using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Devices.Unicycle;

/// <summary>
/// The robot's status line, about five a second, cut into notifications of up to 20 bytes:
/// <c>  A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25; </c>. A and B are the two angles, C the battery,
/// D and E the reaction wheels, F the drive wheel, G to K one page of gains. A line that lost a piece on
/// the way is reported as garbled, never guessed at.
/// <para>
/// Between the lines an open firmware from 2.0.4 on sends frames of fast data when the app asked for them
/// (<see cref="UnicycleFastData"/>): thirteen bytes that begin with one whose top bit is set, which no byte of a line has. They
/// are taken out before the lines are read. Thirteen bytes that begin so and whose checksum is wrong lose only their first byte:
/// the rest is read again, so that a stray byte costs no line.
/// </para>
/// <para>
/// A radio that is silent for a third of a second overruns the ring buffer of the robot's Bluetooth module: what it sends then jumps ahead, comes
/// back and is sent once more (flight 4, at 50 frames a second). A step back is taken as one, not as 20 frames lost, and one cut is one damaged frame.
/// </para>
/// </summary>
public sealed partial class UnicycleStatusDecoder : ITelemetryDecoder
{
    public const string BatteryTag = "C";

    public static IReadOnlyList<string> GainTags { get; } = ["G", "H", "I", "J", "K"];

    /// <summary>Longer than two lines; bytes without an end of line beyond this are dropped.</summary>
    private const int Limit = 256;

    /// <summary>Frames on from the last one, of 32: beyond this it is a step back, bytes that came late or once more. The module's buffer holds fewer.</summary>
    private const int StepsBack = 16;

    private readonly StringBuilder _buffer = new();
    private readonly List<byte> _frame = new(UnicycleFastData.Size);
    private bool _synced;

    // Fast data: where the robot's count of control steps and its heading stand (from the state frames).
    private bool _framesSeen;
    private bool _afterDamage; // what is left of a damaged frame lies before the next line: that is not the line's fault
    private int? _baseTick;
    private double? _anchor;
    private double? _heading;
    private bool _damageTold; // one cut in the stream may look like several damaged frames: it is told once
    private (int Every, int Step)? _last;
    private bool _stepFromBase;
    private volatile bool _wide; // the firmware is 3.7.0 or later: its data frames have the leans in steps of 0.02°. Never taken back in a connection (the gate, F28)

    [GeneratedRegex(@"A:(-?\d+\.\d)B:(-?\d+\.\d)C:(-?\d+\.\d{1,2})VD:(-?\d{1,5})E:(-?\d{1,5})F:(-?\d{1,5})G(-?\d{1,6})H(-?\d{1,6})I(-?\d{1,6})J(-?\d{1,6})K(-?\d{1,6})$")]
    private static partial Regex Line();

    public void Knows(FirmwareInfo? firmware)
    {
        if (firmware is { IsOpen: true, Version: >= UnicycleFirmware.FirstWithLean })
        {
            _wide = true;
        }
    }

    public IReadOnlyList<TelemetryPacket> Decode(ReadOnlySpan<byte> data)
    {
        var packets = new List<TelemetryPacket>();
        foreach (var value in data)
        {
            Take(value, packets);
        }

        if (_buffer.Length > Limit)
        {
            _buffer.Remove(0, _buffer.Length - Limit);
        }

        return packets;
    }

    private void Take(byte value, List<TelemetryPacket> packets)
    {
        if (_frame.Count == 0 && !UnicycleFastData.IsStart(value))
        {
            if (value == (byte)';')
            {
                Line(_buffer.ToString(), packets);
                _buffer.Clear();
            }
            else
            {
                _buffer.Append((char)value);
            }

            return;
        }

        _frame.Add(value);
        if (_frame.Count < UnicycleFastData.Size)
        {
            return;
        }

        var bytes = _frame.ToArray();
        _frame.Clear();
        if (UnicycleFastData.Decode(bytes, _wide) is { } frame)
        {
            (_framesSeen, _damageTold) = (true, false);
            packets.Add(Placed(frame));
            return;
        }

        // Not a frame. While none was ever seen it is a stray byte in the text, as garbled as it always was; before the first whole
        // line it is the cut beginning of a connection, which is no fault.
        var hex = Convert.ToHexString(bytes);
        if (_framesSeen)
        {
            if (!_damageTold)
            {
                packets.Add(new DamagedFramePacket(hex));
            }

            (_afterDamage, _damageTold) = (true, true);
        }
        else if (_synced)
        {
            packets.Add(new MalformedPacket(hex));
        }

        foreach (var rest in bytes.AsSpan(1))
        {
            Take(rest, packets);
        }
    }

    private void Line(string line, List<TelemetryPacket> packets)
    {
        var match = Line().Match(line);

        // The first line after connecting is usually cut in half: not a fault. Nor is what a damaged frame left before a line, or
        // between two (a frame may hold the byte that ends a line); but a line that was hit itself is garbled as ever.
        var garbled = !match.Success || line[..match.Index].Trim().Length > 0;
        if (_synced && garbled && (!_afterDamage || (!match.Success && line.Contains("A:", StringComparison.Ordinal))))
        {
            packets.Add(new MalformedPacket(Convert.ToHexString(Encoding.Latin1.GetBytes(line))));
        }

        if (match.Success)
        {
            _synced = true;
            _afterDamage = false;
            Add(packets, match);

            // The fourth page has the version as its third number. Page 2 can show 200 there (100 to 300) and once cleared this until page 4 came round again:
            // after a gap in the link that the app rides out no page is turned, and the leans of a limit run were read at half. So a line only ever raises it,
            // and the monitor says what the controller holds (Knows).
            if (int.TryParse(match.Groups[9].Value, NumberStyles.None, CultureInfo.InvariantCulture, out var third) && UnicycleFirmware.IsOpenVersion(third) && third >= UnicycleFirmware.FirstWithLean)
            {
                _wide = true;
            }
        }
    }

    /// <summary>
    /// A data frame with the control step it was made in and the heading in full. The state frame (once a second) says where both
    /// stand; a data frame carries the step divided by 4 or 8 modulo 32 and the heading modulo 163.84°.
    /// </summary>
    private FastFramePacket Placed(FastFramePacket frame)
    {
        if (frame is FastStateFrame state)
        {
            (_baseTick, _anchor, _stepFromBase) = (state.Tick, state.Heading, true);
            return frame;
        }

        if (frame is FastBoxFrame or FastNoteFrame)
        {
            return frame; // 2.3.0: they carry their own place
        }

        if (frame is FastLawFrame law)
        {
            return _last is { } placed ? law with { Tick = placed.Step * placed.Every } : law; // it follows that data frame on the link
        }

        var data = (FastDataFrame)frame;
        if (_baseTick is not { } tick)
        {
            return data; // joined in the middle: the next state frame, within a second, places what follows
        }

        int step;
        if (_stepFromBase || _last is not { } last || last.Every != data.Every)
        {
            var first = (tick + data.Every - 1) / data.Every; // the first frame that can follow that state frame
            step = first + ((((data.Count - first) % 32) + 32) % 32);
        }
        else
        {
            var ahead = (((data.Count - last.Step) % 32) + 32) % 32;
            step = last.Step + (ahead == 0 ? 32 : ahead > StepsBack ? ahead - 32 : ahead);
        }

        var lost = _last is { } before && before.Every == data.Every && step > before.Step ? step - before.Step - 1 : 0;
        (_last, _stepFromBase) = ((data.Every, step), false);
        var near = _anchor ?? _heading ?? data.HeadingPart;
        _heading = Math.Round(data.HeadingPart + (UnicycleFastData.HeadingRound * Math.Round((near - data.HeadingPart) / UnicycleFastData.HeadingRound)), 2);
        _anchor = null;
        return data with { Tick = step * data.Every, Heading = _heading, Lost = lost };
    }

    private static void Add(List<TelemetryPacket> packets, Match line)
    {
        var g = line.Groups;
        for (var i = 0; i < GainTags.Count; i++)
        {
            packets.Add(new SlowPacket(GainTags[i], g[7 + i].Value, Number(g[7 + i].Value)));
        }

        packets.Add(new SlowPacket(BatteryTag, g[3].Value, Number(g[3].Value)));
        packets.Add(new FastPacket(Number(g[1].Value), (int)Number(g[6].Value), (int)Number(g[4].Value))
        {
            Pitch = Number(g[2].Value),
            WheelB = (int)Number(g[5].Value),
        });
    }

    private static double Number(string text) => double.Parse(text, NumberStyles.Float, CultureInfo.InvariantCulture);
}
