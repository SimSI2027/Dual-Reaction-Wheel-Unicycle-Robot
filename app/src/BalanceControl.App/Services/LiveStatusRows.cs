using BalanceControl.App.Controls;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Services;

public sealed record TuningRow(string Name, string Tag, string Value, string? Recorded, bool Matches)
{
    /// <summary>The automation name of the row (a record's own ToString lists every field).</summary>
    public override string ToString() => $"{Name} {Value}";
}

public sealed record NumberedStep(int Number, string Text)
{
    public override string ToString() => $"{Number}. {Text}";
}

/// <summary>One balance health finding as the UI shows it: what, why, and what to do, in order.</summary>
public sealed record HealthCard(
    HealthIssue Issue, string Title, string Why, IReadOnlyList<NumberedStep> Steps, Tone Tone, bool CanAcknowledge, bool OffersStartGuide)
{
    /// <summary>What a screen reader announces for the card.</summary>
    public string Spoken => $"{Title}. {string.Join(' ', Steps.Select(s => s.Text))}";

    public override string ToString() => Spoken;

    /// <summary>Compared instead of the record itself (lists have no value equality).</summary>
    public string Signature => $"{Issue}|{Title}|{Why}|{Tone}|{CanAcknowledge}|{OffersStartGuide}|{string.Join('|', Steps.Select(s => s.Text))}";
}

/// <summary>One of the four steps of the start guide, for the step strip.</summary>
public sealed record GuideStepRow(int Number, string Label, bool IsDone, bool IsCurrent)
{
    public string Spoken => $"Step {Number}, {Label}{(IsDone ? ", done" : IsCurrent ? ", now" : string.Empty)}";

    public override string ToString() => Spoken;
}
