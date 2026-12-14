namespace BalanceControl.Core.Devices.BalanceBike;

/// <summary>
/// Hard limits of the self-balancing bicycle (docs/guides/safety.md, CLAUDE.md). Speeds and steering in
/// hundredths (600 = 6.00). protocol/test-vectors.json repeats them; tests check that both agree.
/// </summary>
public static class BikeLimits
{
    /// <summary>Speed cap 7.00 (owner approved, 2026-12-11).</summary>
    public const int MaxSpeed = 700;

    /// <summary>Steering cap 3.00 (owner approved, 2026-12-12; 2.00 before).</summary>
    public const int MaxSteering = 300;

    /// <summary>The only speed verified on the bike (5.00 and below only hiss).</summary>
    public const int VerifiedSpeed = 600;

    /// <summary>Lowest speed offered when unverified speeds are allowed.</summary>
    public const int MinSelectableSpeed = 525;

    public const int SpeedStep = 25;

    /// <summary>Steering is centred or this amount (direction verified at 2.00, left and right).</summary>
    public const int SteeringAmount = 300;

    /// <summary>Battery reading (volts per cell, scale unconfirmed) below which nothing may move.</summary>
    public const double MinBattery = 3.7;

    public static readonly TimeSpan TelemetryMaxAge = TimeSpan.FromMilliseconds(300);

    /// <summary>The firmware ends a frame after 20 ms of silence; 50 ms keeps frames apart.</summary>
    public static readonly TimeSpan MinFrameGap = TimeSpan.FromMilliseconds(50);

    /// <summary>Roll band (degrees) in which the bike counts as upright (Phase 1 interquartile range).</summary>
    public const double UprightMin = 78.0;
    public const double UprightMax = 98.0;

    /// <summary>Roll range seen while held upright and tilting; outside it the bike is lying down.</summary>
    public const double HeldMin = 50.0;
    public const double HeldMax = 130.0;

    /// <summary>On its side the reaction-wheel value reads exactly 0; above this something is wrong.</summary>
    public const int SideWheelLimit = 10;

    /// <summary>Degrees the roll may move while lying on its side before the watchdog trips.</summary>
    public const double SideRollDrift = 20.0;
}
