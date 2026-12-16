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
