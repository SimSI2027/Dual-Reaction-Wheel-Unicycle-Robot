using System.Globalization;
using BalanceControl.Core.Link;

namespace BalanceControl.App.Services;

public enum ConnectStepState
{
    Waiting,
    Now,
    Done,
    Failed,
}

/// <summary>One step from "found" to "I see its numbers".</summary>
public sealed record ConnectStep(string Text, ConnectStepState State)
{
    public override string ToString() => $"{Text}: {State switch
    {
        ConnectStepState.Done => "done",
        ConnectStepState.Now => "under way",
        ConnectStepState.Failed => "failed",
        _ => "not yet",
    }}";
}

/// <summary>
/// The steps of connecting as they happen, from what the app sees. It only reads: the connection manager connects, and the
/// safety controller reads the robot's program as it always did.
/// </summary>
/// <param name="Line">The state in one sentence, with what to do if it stays so. It changes once a step, so it is spoken once a step.</param>
public sealed record ConnectSteps(IReadOnlyList<ConnectStep> Steps, string Line)
{
    public static ConnectSteps None { get; } = new([], string.Empty);

    /// <param name="found">A robot was found; a search that failed has none.</param>
    /// <param name="readings">A first status line came in this connection.</param>
    /// <param name="program">Which program it runs: null for a robot that does not say, false while it is not read.</param>
    public static ConnectSteps From(ConnectionPhase phase, bool found, bool readings, bool? program)
    {
        var (reached, failed) = phase switch
        {
            ConnectionPhase.Connecting => (1, false),
            ConnectionPhase.Failed when found => (1, true),
            ConnectionPhase.Connected when !readings => (2, false),
            ConnectionPhase.Connected when program == false => (3, false),
            _ => (0, false),
        };
        if (reached == 0)
        {
            return None;
        }

        string[] names = program is null ? ["Found", "Connected", "First readings"] : ["Found", "Connected", "First readings", "Its program read"];
        var steps = names.Select((name, i) => new ConnectStep(name,
            i < reached ? ConnectStepState.Done : i > reached ? ConnectStepState.Waiting : failed ? ConnectStepState.Failed : ConnectStepState.Now)).ToList();
        return new ConnectSteps(steps, (reached, failed) switch
        {
            (1, true) => "It was found, but the connection did not come about.",
            (1, _) => "Found. Connecting: this takes up to 15 seconds.",
            (2, _) => "Connected. Waiting for its first readings. If none come, switch the robot off and on again.",
            _ => "Its readings are here. Its program is read while it lies still.",
        });
    }

    public bool SameAs(ConnectSteps other) => Line == other.Line && Steps.SequenceEqual(other.Steps);
}

/// <summary>The robot connected last, to offer it first. Its name and type only: an address is never stored.</summary>
public sealed record LastRobot(string ProfileId, string Name, DateTime Used)
{
    /// <summary>"last used yesterday".</summary>
    public string UsedText(DateTime now) => (now.Date - Used.Date).Days switch
    {
        <= 0 => "last used today",
        1 => "last used yesterday",
        < 30 and var days => string.Create(CultureInfo.CurrentCulture, $"last used {days} days ago"),
        _ => string.Create(CultureInfo.CurrentCulture, $"last used on {Used:d}"),
    };

    /// <summary>The one robot in range that it can be; null when there is none or more than one, and the owner picks.</summary>
    public DiscoveredBike? In(IEnumerable<DiscoveredBike> found)
    {
        var same = found.Where(d => d.Profile.Id == ProfileId && d.Name == Name).Take(2).ToList();
        return same.Count == 1 ? same[0] : null;
    }
}
