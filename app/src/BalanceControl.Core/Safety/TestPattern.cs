using System.Globalization;

namespace BalanceControl.Core.Safety;

/// <summary>What one step of a test pattern does.</summary>
public enum PatternAction
{
    /// <summary>Balances on the spot for the step's time.</summary>
    Stand,

    /// <summary>The stick forward (+1) or back (-1) for the step's time, then released.</summary>
    Drive,

    /// <summary>A turn by an angle in 0.1° (positive = left); the step is over when the firmware says so.</summary>
    Turn,
}

/// <summary>One step of a test pattern.</summary>
public sealed record PatternStep(PatternAction Action, TimeSpan For = default, int Amount = 0)
{
    public string Text => Action switch
    {
        PatternAction.Stand => string.Create(CultureInfo.CurrentCulture, $"stand {For.TotalSeconds:0} s"),
        PatternAction.Drive => string.Create(CultureInfo.CurrentCulture, $"{(Amount > 0 ? "forward" : "back")} {For.TotalSeconds:0} s"),
        _ => string.Create(CultureInfo.CurrentCulture, $"{Math.Abs(Amount) / 10}° {(Amount > 0 ? "left" : "right")}"),
    };
}

/// <summary>
/// A run that the app plays by itself after one hand release (owner's approval, 2026-12-21: movement frames with no key held). It holds
/// no frame of its own: every step is a direction or a turn by angle that the safety controller already has, sent through the same gates.
/// </summary>
public sealed record TestPattern(string Name, TimeSpan RunLimit, int Runs, IReadOnlyList<PatternStep> Steps)
{
    /// <summary>
    /// docs/firmware/history/BENCH-DAY-6.md: stand 10 s, forward 1 s, back 1 s, 90° left, 90° right, 360° left as four quarter turns, stand 60 s.
    /// Three times, one hand release each. The run length it was approved for is 420 s.
    /// </summary>
    public static TestPattern BenchDay6 { get; } = new("Bench day 6", TimeSpan.FromSeconds(420), 3,
    [
        new(PatternAction.Stand, TimeSpan.FromSeconds(10)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Stand, TimeSpan.FromSeconds(60)),
    ]);
}
