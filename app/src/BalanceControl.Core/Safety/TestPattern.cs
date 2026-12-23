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
    /// Null: approved for good. Otherwise the pattern can be switched on only after the owner typed this sentence and the day's date, on that
    /// day (<see cref="ApprovalFor"/>). The app never saves that: it holds until the app is closed or the day is over.
    /// </summary>
    public string? Approval { get; init; }

    /// <summary>The sentence the owner types on this day, or null for a pattern that needs none.</summary>
    public string? ApprovalFor(DateOnly day) => Approval is null ? null : string.Create(CultureInfo.InvariantCulture, $"{Approval} {day:yyyy-MM-dd}");

    /// <summary>
    /// docs/firmware/BENCH-DAY-8.md, the data day (F5, 2026-12-23): what the model assumes and no recording shows. Stand 20 s; 90° left and
    /// right; forward and back 2 s; 45° and 15° left and right; forward and back 1 s; 90° left twice and right twice; forward and back 2 s;
    /// stand 60 s. One hand release, at most 420 s. Only commands the app has anyway, through the same gates and with the same stops as
    /// <see cref="BenchDay6"/>. **Not approved for good**: usable only on a day on which the owner typed its approval.
    /// </summary>
    public static TestPattern DataDay { get; } = new("Data day", TimeSpan.FromSeconds(420), 3,
    [
        new(PatternAction.Stand, TimeSpan.FromSeconds(20)),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Turn, Amount: 450),
        new(PatternAction.Turn, Amount: -450),
        new(PatternAction.Turn, Amount: 150),
        new(PatternAction.Turn, Amount: -150),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(1), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: 900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Turn, Amount: -900),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), 1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(5)),
        new(PatternAction.Drive, TimeSpan.FromSeconds(2), -1),
        new(PatternAction.Stand, TimeSpan.FromSeconds(60)),
    ])
    {
        Approval = "I approve the data day pattern for",
    };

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
