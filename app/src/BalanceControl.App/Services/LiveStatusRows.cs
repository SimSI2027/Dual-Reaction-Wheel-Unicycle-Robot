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

/// <summary>One wheel beside the drawing: its name, speed, band in words, peak and the last ten seconds.</summary>
public sealed partial class WheelRow : CommunityToolkit.Mvvm.ComponentModel.ObservableObject
{
    /// <summary>The drive wheel works front to back, the two reaction wheels sideways: each trend takes that axis' colour.</summary>
    public bool IsDrive { get; init; }

    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial string Name { get; set; } = string.Empty;

    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial string SpeedText { get; set; } = "—";

    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial string BandText { get; set; } = string.Empty;

    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial Tone Tone { get; set; }

    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial string PeakText { get; set; } = string.Empty;

    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial double[] History { get; set; } = [];

    /// <summary>The end of the dial: the trend uses the same scale.</summary>
    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial double Range { get; set; }

    /// <summary>The stop limit in force, drawn into the trend; 0 for none.</summary>
    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial double Limit { get; set; }

    /// <summary>What a screen reader says for the row.</summary>
    [CommunityToolkit.Mvvm.ComponentModel.ObservableProperty] public partial string Spoken { get; set; } = string.Empty;

    public override string ToString() => Spoken;

    public void Show(WheelReading reading, bool live)
    {
        Name = reading.Name;
        SpeedText = live ? reading.SpeedText : "—";
        BandText = live ? reading.BandText : "no reading";
        Tone = !live ? Tone.Neutral : reading.Band switch
        {
            WheelBand.Limit => Tone.Critical,
            WheelBand.Warning => Tone.Caution,
            _ => Tone.Neutral,
        };
        PeakText = reading.PeakText;
        Range = reading.Scale.FullScale;
        Limit = reading.Scale.Stop ?? 0;
        Spoken = live ? reading.Spoken : $"{reading.Name}: no reading";
    }
}
