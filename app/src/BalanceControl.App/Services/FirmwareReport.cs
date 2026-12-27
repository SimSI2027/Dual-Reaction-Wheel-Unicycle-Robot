using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Safety;

namespace BalanceControl.App.Services;

/// <summary>What is known about one safety rule of the robot's own program.</summary>
public enum RuleState
{
    /// <summary>The program has it.</summary>
    Has,

    /// <summary>The program is known not to have it.</summary>
    HasNot,

    /// <summary>Nothing is known. Never shown as a tick.</summary>
    NotSaid,
}

/// <summary>One rule as a sentence with its number.</summary>
public sealed record FirmwareRule(string Text, RuleState State)
{
    /// <summary>For a screen reader, and beside the mark: never the mark alone.</summary>
    public string StateText => State switch
    {
        RuleState.Has => "Yes",
        RuleState.HasNot => "No",
        _ => "Not reported",
    };

    public override string ToString() => $"{Text}: {StateText.ToLower(CultureInfo.CurrentCulture)}";
}

/// <summary>One place for a program in the robot: which program, where, its checksum. What the robot does not say stays null.</summary>
public sealed record FirmwareSlot(string Title, string? Program, string? Place, string? Checksum, string Note)
{
    public const string NotSaid = "This firmware does not say";

    public string ProgramText => Program ?? NotSaid;

    public string PlaceText => Place ?? NotSaid;

    public string ChecksumText => Checksum ?? NotSaid;
}

/// <summary>
/// The Firmware page's content, from what the robot said in this connection. It reads; it asks nothing and sends
/// nothing. The rules are those the app knows for the version that was reported, and the page says so: no firmware
/// lists them itself, and none reports its slots or a checksum yet.
/// </summary>
public sealed record FirmwareReport(FirmwareSlot Running, FirmwareSlot Other, IReadOnlyList<FirmwareRule> Rules, string RulesNote)
{
    public bool SameAs(FirmwareReport other) =>
        Running == other.Running && Other == other.Other && RulesNote == other.RulesNote && Rules.SequenceEqual(other.Rules);

    private const string UnreadRules = "They are listed once the robot has said which program it runs.";

    public static FirmwareReport From(SafetyStatus status)
    {
        var firmware = status.IsConnected ? status.Firmware : null;
        if (firmware is null)
        {
            var wait = status.IsConnected ? "Not read yet. It is read while the robot lies still." : "Connect to a robot to read it.";
            return new FirmwareReport(new FirmwareSlot("Running now", "Not read yet", null, null, wait), Unsaid(), [], UnreadRules);
        }

        var running = new FirmwareSlot("Running now", firmware.Name, null, null, !firmware.IsReworked
            ? "The program the robot came with. It reports nothing about itself."
            : firmware.OnTrial switch
            {
                true => "On trial: it is not the robot's program yet.",
                false => "Confirmed: it is the robot's program.",
                null => "The version it reported in this connection.",
            });
        return new FirmwareReport(running, Unsaid(), RulesOf(firmware, status.Profile.Balance?.CutoffLean), NoteOf(firmware));
    }

    private static FirmwareSlot Unsaid() =>
        new("The other slot", null, null, null, "No firmware reports this yet. After an update, compare the checksum on paper, as the bench plan says.");

    private static string NoteOf(FirmwareInfo firmware) => !firmware.IsReworked
        ? "Known from reading the program the robot came with. The app keeps its own checks all the same."
        : firmware.StartChecks
            ? "The app knows these from the version the robot reported; the robot does not list them itself. The app keeps all its own checks."
            : "This app does not know the rules of this version, or its support is off (Settings, Experimental). The app keeps all its own checks.";

    private static List<FirmwareRule> RulesOf(FirmwareInfo firmware, double? cutoff)
    {
        // A version the app does not know, or whose support is off, carries none of its rules: nothing is claimed for it.
        var unknown = firmware is { IsReworked: true, StartChecks: false };
        RuleState When(bool has) => unknown ? RuleState.NotSaid : has ? RuleState.Has : RuleState.HasNot;
        var c = CultureInfo.CurrentCulture;
        List<FirmwareRule> rules =
        [
            new(cutoff is { } lean && !unknown ? string.Create(c, $"Stops at {lean:0}° of lean") : "Stops when it leans too far", When(cutoff is not null)),
            new(firmware is { HoldsWithoutLink: true, DeadMan: { } off } ? string.Create(c, $"Holds its place when the link is lost, and stops after {off.TotalSeconds:0} s")
                : firmware.DeadMan is { } after ? string.Create(c, $"Stops {after.TotalSeconds:0} s after the last command, if the link is lost") : "Stops by itself when the link is lost", When(firmware.DeadMan is not null)),
            new(Limits("Stops a reaction wheel", firmware.WheelLimits), When(firmware.WheelLimits.Count > 0)),
            new(Limits("Stops the drive wheel", firmware.DriveLimits), When(firmware.DriveLimits.Count > 0)),
            new("Refuses a start unless it is upright and still", When(firmware.StartChecks)),
        ];
        if (firmware.IsOpen)
        {
            // Only the open firmware has a trial at all.
            rules.Add(new("Takes no start while it is on trial", firmware.OnTrial is not null ? RuleState.Has : RuleState.NotSaid));
        }

        return rules;
    }

    private static string Limits(string what, IReadOnlyList<FirmwareLimit> limits) => limits.Count == 0
        ? what + " that runs too fast"
        : $"{what} at {string.Join(", ", limits.Select(l => string.Create(CultureInfo.CurrentCulture, $"{l.Speed} {l.For}")))}";
}
