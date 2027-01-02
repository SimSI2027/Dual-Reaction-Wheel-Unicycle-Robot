using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// To one side (the owner's order F22, 2026-12-28; open firmware 3.1.2 on). The robot pulls to the left as it rolls, and a weight on its left side may mend it.
/// <list type="bullet">
/// <item>After each drive the robot tells its pull (note 24); the app shows it and writes it down, says it when it is news (F31), and after the sprint with the weight it says which was less.</item>
/// <item>The weight moves the balance point sideways, by up to 4° from the stored zero. The firmware finds it; the app's own limits for the lean go by the
/// same point, as the readings show it. Its size is not changed: 8°, 14° where a pattern leans.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>The furthest from the stored zero the firmware looks for its balance point (its BALANCE_REACH_CD).</summary>
    internal const double BalanceReach = 4.5;

    /// <summary>The balance point follows the readings with this time constant: a fall is over in a tenth of it.</summary>
    private static readonly TimeSpan BalanceFollows = TimeSpan.FromSeconds(2);

    private double _balanceSide;   // degrees from the stored zero sideways, positive = left; 0 until a run has shown another
    private long? _balanceSeen;
    private readonly Dictionary<TestPattern, (double Sum, int Drives)> _pulls = [];
    private string? _pullText;     // the last drive's
    private double? _pullSaid;     // the last one said aloud in this run

    /// <summary>A pull that differs by less than this from the last one said is no news: flight 11 said "pull left" 103 times, between 5.7 and 13.0.</summary>
    private const double PullNews = 2.0;

    private void PullToldLocked(FastNoteFrame note)
    {
        var pull = note.A / 10.0;
        _pullText = FastNoteFrame.PullWords(pull);
        if (_pullSaid is { } said && Math.Abs(pull - said) < PullNews && _pattern != TestPattern.Flight9Sprint && _pattern != TestPattern.Flight9SprintWeight) // (those two weigh every drive)
        {
            _journal.Add(EventCategory.State, EventSeverity.Info, "The pull", _pullText);
        }
        else
        {
            _pullSaid = pull;
            SayLocked($"{_pullText}.");
        }

        if (_pattern is { } pattern && _patternStep is not null)
        {
            var (sum, drives) = _pulls.GetValueOrDefault(pattern);
            _pulls[pattern] = (sum + pull, drives + 1);
        }
    }

    private double? PullOfLocked(TestPattern pattern) => _pulls.TryGetValue(pattern, out var had) && had.Drives > 0 ? had.Sum / had.Drives : null;

    /// <summary>After the sprint with the weight: which of the two pulled less. Null: nothing to compare.</summary>
    private string? WeightSaysLocked(TestPattern flown)
    {
        if (flown != TestPattern.Flight9SprintWeight || PullOfLocked(TestPattern.Flight9Sprint) is not { } without || PullOfLocked(flown) is not { } with)
        {
            return null;
        }

        var keep = Math.Abs(with) < Math.Abs(without);
        var said = $"{FastNoteFrame.PullWords(without)} without the weight, {FastNoteFrame.PullWords(with).ToLowerInvariant()} with it. {(keep ? "Keep it on." : "Take it off: switch off first.")}";
        _journal.Add(EventCategory.State, EventSeverity.Info, "The weight", said);
        return said;
    }

    /// <summary>Degrees from where it balances, in the worse direction: sideways from where the firmware has found that to be.</summary>
    private double LeanLocked(BalanceRules rules, double roll, double pitch, BalanceZeros zero, long now)
    {
        var side = BalanceRules.AngleChange(roll, zero.Roll);
        if (_running && _firmware is { FindsBalance: true })
        {
            if (_balanceSeen is not { } seen)
            {
                _balanceSide = Math.Clamp((side + _balanceSide) / 2, -BalanceReach, BalanceReach); // in his hands: between where it stood last and where he holds it
            }
            else if (_patternStep is null || _pattern is not { Leans: true }) // a curve's lean is no balance point
            {
                var part = 1 - Math.Exp(-_time.GetElapsedTime(seen, now) / BalanceFollows);
                _balanceSide = Math.Clamp(_balanceSide + (part * (side - _balanceSide)), -BalanceReach, BalanceReach);
            }

            _balanceSeen = now;
        }

        var front = Math.Abs(BalanceRules.AngleChange(pitch, zero.Pitch));
        return Math.Max(Math.Abs(side - _balanceSide), RidesLocked ? Math.Max(0, front - FrontToBackMore) : front);
    }

    /// <summary>
    /// Open firmware 3.4.0 (the owner's approval F25, 2026-12-29: "The app's lean stop no longer cuts in before the robot's own front to back while it brakes"):
    /// the robot's own stop front to back is 20° while it brakes and 15° otherwise, and it acts within 30 ms. In a pattern made for 3.4.0 the app's stop front
    /// to back is this much further out than sideways (14° there: 21°), so the robot's own always comes first. Sideways nothing changes.
    /// </summary>
    public const double FrontToBackMore = 7.0;

    private bool RidesLocked => _patternStep is not null && _pattern is { FirstVersion: >= Devices.Unicycle.UnicycleFirmware.FirstThatRides } && _firmware is { Version: >= Devices.Unicycle.UnicycleFirmware.FirstThatRides };

    /// <summary>With another link the robot may have been switched off: its firmware begins again at the stored zero.</summary>
    private void ForgetSideLocked() => (_balanceSide, _balanceSeen, _pullText) = (0, null, null);
}
