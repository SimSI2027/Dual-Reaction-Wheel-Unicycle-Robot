using System.Globalization;

namespace BalanceControl.Core.Devices;

/// <summary>A speed at which a robot's own firmware switches its motors off, and for how long it must last.</summary>
public sealed record FirmwareLimit(int Speed, string For);

/// <summary>
/// What a robot's firmware says about itself, read from its status text and never asked for: nothing
/// is sent to find out. A robot that reports no version runs the program it came with
/// (<see cref="IsReworked"/> false), and everything then works as it did before versions existed.
/// </summary>
public sealed record FirmwareInfo
{
    /// <summary>Major * 100 + minor * 10 + patch; 0 for the program the robot came with.</summary>
    public int Version { get; init; }

    public bool IsReworked => Version > 0;

    /// <summary>"1.0.0".</summary>
    public string VersionText => string.Create(CultureInfo.InvariantCulture, $"{Version / 100}.{Version / 10 % 10}.{Version % 10}");

    /// <summary>"Stock firmware" or "Reworked firmware 1.0.0".</summary>
    public string Name => IsReworked ? $"Reworked firmware {VersionText}" : "Stock firmware";

    /// <summary>Why the firmware last refused a start or stopped by itself; 0 for no such event since it was switched on.</summary>
    public int Reason { get; init; }

    /// <summary>The same in words; null when <see cref="Reason"/> is 0.</summary>
    public string? ReasonText { get; init; }

    /// <summary>The last event was a refused start, not a stop during a run.</summary>
    public bool ReasonIsRefusal { get; init; }

    public int Flags { get; init; }

    /// <summary>Each flag that is set, in words.</summary>
    public IReadOnlyList<string> FlagTexts { get; init; } = [];

    /// <summary>The balance zeros the firmware uses now, in degrees.</summary>
    public required double ZeroRoll { get; init; }

    public required double ZeroPitch { get; init; }

    /// <summary>The zeros were calibrated in this power cycle and are not saved.</summary>
    public bool ZeroCalibrated { get; init; }

    /// <summary>The firmware refused or cancelled its last calibration; cleared by the next one it takes.</summary>
    public bool CalibrationRefused { get; init; }

    /// <summary>The firmware switches its motors off after this long without a command; null: never.</summary>
    public TimeSpan? DeadMan { get; init; }

    /// <summary>The firmware refuses a start unless the robot is upright and still.</summary>
    public bool StartChecks { get; init; }

    /// <summary>The firmware understands the two zero commands (calibrate, factory zeros).</summary>
    public bool CanCalibrate { get; init; }

    /// <summary>Reaction wheel speeds at which the firmware itself stops, lowest first; empty: it has none.</summary>
    public IReadOnlyList<FirmwareLimit> WheelLimits { get; init; } = [];

    /// <summary>The same for the drive wheel.</summary>
    public IReadOnlyList<FirmwareLimit> DriveLimits { get; init; } = [];

    /// <summary>"3.21° sideways, 0.94° front to back".</summary>
    public string ZerosText => string.Create(CultureInfo.CurrentCulture, $"{ZeroRoll:0.00}° sideways, {ZeroPitch:0.00}° front to back");

    /// <summary>
    /// The same firmware in the same state. <see cref="FlagTexts"/> and the limits follow from the
    /// numbers, so they are left out: lists compare by reference.
    /// </summary>
    public bool Equals(FirmwareInfo? other) =>
        other is not null && Version == other.Version && Reason == other.Reason && Flags == other.Flags
        && ZeroRoll.Equals(other.ZeroRoll) && ZeroPitch.Equals(other.ZeroPitch);

    public override int GetHashCode() => HashCode.Combine(Version, Reason, Flags, ZeroRoll, ZeroPitch);
}
