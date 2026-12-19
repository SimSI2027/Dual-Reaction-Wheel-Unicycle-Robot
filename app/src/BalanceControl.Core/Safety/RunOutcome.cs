using System.Globalization;

namespace BalanceControl.Core.Safety;

/// <summary>Who ended a run.</summary>
public enum StoppedBy
{
    /// <summary>The operator: a key, a button, the controller, a word, or leaving.</summary>
    Owner,

    /// <summary>A rule of the app, the run's time limit among them.</summary>
    App,

    /// <summary>The robot's own program, before the app's stop reached it.</summary>
    Firmware,

    /// <summary>The link was gone: no stop of the app's reached it then.</summary>
    Link,

    /// <summary>The firmware refused the start: there was no run.</summary>
    Refused,
}

/// <summary>
/// The last run's end, kept until the next arming: who ended it, why in words with the number and its limit, how long it ran, and what the
/// firmware said about it afterwards. It only tells.
/// </summary>
/// <param name="By">Who ended it.</param>
/// <param name="Why">A sentence; with a number that tripped and its limit where there is one.</param>
/// <param name="Ran">From the start to the stop.</param>
public sealed record RunOutcome(StoppedBy By, string Why, TimeSpan Ran)
{
    /// <summary>
    /// The firmware's own reason, read once the robot lies still after the run. Null: not read (yet). Empty: it stopped for no reason
    /// of its own, so it took the app's stop.
    /// </summary>
    public string? Firmware { get; init; }

    public string Title
    {
        get
        {
            var ran = string.Create(CultureInfo.CurrentCulture, $"{Ran.TotalSeconds:0.0} s");
            return By switch
            {
                StoppedBy.Owner => $"You stopped it after {ran}",
                StoppedBy.App => $"The app stopped it after {ran}",
                StoppedBy.Firmware => $"Its firmware stopped it, within {ran}",
                StoppedBy.Link => $"The link was lost after {ran}",
                _ => "Not started: its firmware refused",
            };
        }
    }

    /// <summary>What the page read after the run adds.</summary>
    /// <param name="reason">Null: none.</param>
    /// <param name="refusal">It refused the start.</param>
    /// <param name="old">It showed the same reason before this run: it keeps one through later runs, so this says nothing about who stopped this one.</param>
    internal RunOutcome With(string? reason, bool refusal, bool old) => reason switch
    {
        null => this with { Firmware = string.Empty },
        _ when old => this with { Firmware = $"{reason}. It said the same before this run, so that may be the old one" },
        _ when By == StoppedBy.Link => this with { Firmware = reason }, // its dead-man, as a rule: the link came first
        _ when refusal => this with { By = StoppedBy.Refused, Why = "No motor ran.", Firmware = reason },
        _ => this with { By = StoppedBy.Firmware, Why = By == StoppedBy.Firmware ? Why : $"The app's side: {Why}", Firmware = reason },
    };
}
