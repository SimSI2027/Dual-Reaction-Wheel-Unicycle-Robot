using System.Globalization;
using BalanceControl.App.Controls;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Services;

/// <summary>
/// What the robot's own program said about itself, in the owner's words: which firmware, whether it stops by
/// itself, which balance zeros it uses and where they come from, and why it last refused or stopped. Read from
/// the robot in this connection, never assumed: before that it says "Not read yet" and promises nothing.
/// </summary>
public sealed record FirmwareView
{
    public string Name { get; init; } = "Not read yet";

    public Tone Tone { get; init; }

    public string Detail { get; init; } = string.Empty;

    /// <summary>"Balance zeros 3.0° sideways, 1.0° front to back"; empty for a robot without.</summary>
    public string Zeros { get; init; } = string.Empty;

    public string ZerosInUse { get; init; } = string.Empty;

    public string DeadMan { get; init; } = string.Empty;

    public Tone DeadManTone { get; init; }

    public string LastStop { get; init; } = string.Empty;

    public Tone LastStopTone { get; init; }

    public string Flags { get; init; } = string.Empty;

    /// <summary>The firmware has the two zero commands.</summary>
    public bool HasZeroCommands { get; init; }

    public static FirmwareView From(SafetyStatus status, TelemetrySnapshot snapshot)
    {
        var culture = CultureInfo.CurrentCulture;
        var firmware = status.Firmware;
        var inUse = snapshot.ZerosInUse;
        var zeros = inUse is null ? string.Empty
            : firmware is { IsReworked: true }
                ? string.Create(culture, $"Balance zeros {inUse.Roll:0.00}° sideways, {inUse.Pitch:0.00}° front to back")
                : string.Create(culture, $"Balance zeros {inUse.Roll:0.0}° sideways, {inUse.Pitch:0.0}° front to back");
        if (firmware is null)
        {
            return new FirmwareView
            {
                Detail = status.IsConnected
                    ? "It is read together with the calm settings, while the robot lies still."
                    : "Connect to read it.",
                Zeros = zeros,
                ZerosInUse = zeros.Length > 0 ? $"{zeros} (assumed until it is read)." : string.Empty,
                DeadMan = "No dead-man is assumed: after a lost link it keeps its last command.",
                DeadManTone = Tone.Caution,
            };
        }

        var origin = !firmware.IsReworked ? "fixed in its program"
            : firmware.ZeroCalibrated ? "calibrated, not saved: gone at switch-off"
            : (firmware.Flags & 1) != 0 ? "from its saved settings"
            : "factory";
        var (lastStop, lastStopTone) = !firmware.IsReworked ? (string.Empty, Tone.Neutral)
            : status.FirmwareNote is { } note ? (note, Tone.Caution)
            : firmware.ReasonText is { } reason ? ($"Its last report: {reason}.", Tone.Caution)
            : ("Its last report: nothing. No refused start, no stop by itself.", Tone.Neutral);
        return new FirmwareView
        {
            Name = firmware.Name,
            Tone = firmware.IsReworked ? Tone.Safe : Tone.Neutral,
            Detail = !firmware.IsReworked ? "The program the robot came with. It checks nothing before a start and has no time-out: the app does both."
                : firmware.StartChecks ? "It checks a start itself, limits its wheels and has a time-out. The app keeps all its own checks."
                : firmware.IsOpen && !status.OpenFirmwareSupport ? "The project's open firmware. Start, stop and driving work. For everything else switch its support on (Settings, Experimental)."
                : "Newer than this app knows: its zeros are used, its extra commands are not.",
            Zeros = zeros,
            ZerosInUse = $"{zeros} ({origin}).",
            DeadMan = firmware.DeadMan is { } after
                ? string.Create(culture, $"Dead-man: it stops by itself after {after.TotalSeconds:0} s without a command.")
                : firmware.IsReworked ? "No dead-man is relied on for this version. After a lost link, switch it off."
                : "No dead-man: after a lost link it keeps its last command. Switch it off.",
            DeadManTone = firmware.DeadMan is null ? Tone.Caution : Tone.Safe,
            LastStop = lastStop,
            LastStopTone = lastStopTone,
            Flags = firmware.FlagTexts.Count > 0 ? $"Flags: {string.Join("; ", firmware.FlagTexts)}." : string.Empty,
            HasZeroCommands = firmware.CanCalibrate,
        };
    }
}
