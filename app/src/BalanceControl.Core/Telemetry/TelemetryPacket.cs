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

/// <summary>Thirteen bytes that began like a frame of fast data and whose checksum is wrong. Not a garbled status line.</summary>
public sealed record DamagedFramePacket(string Hex) : TelemetryPacket;
