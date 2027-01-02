using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// After ten spins (flight 7; the owner's order F19, 2026-12-28): "it stops, and I turn it with the arrow keys until it faces as at the start, then
/// press one key: from that the app has the gyro's scale and keeps it. If I do nothing for 20 s it goes on."
/// <list type="bullet">
/// <item>Only in a step <see cref="PatternAction.Align"/> of a flight pattern, in a run. The left and right arrow keys ask for a turn by 5° each
/// press, once the key is released and no turn is under way (command 10, as every turn). The up arrow says "it faces as at the start".</item>
/// <item>Nothing drives in this step: no direction frame is sent for these keys. Space stops as ever.</item>
/// <item>The scale is sums only: the robot made so many full turns by the floor, and its gyro counted what the fast data's direction says. It is kept
/// for this robot and told with the motors off after the run (<c>79 78 66 LL RR</c>, as after a calibration at a wall); the next run says what it flies with.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>What the gyro counted may differ from the turns made by this part; more is no scale but a mistake (a turn too few, another direction).</summary>
    internal const double AlignWithin = 0.04;

    private double? _alignFrom; // the robot's own direction before the first of the spins
    private int _alignNudge; // a left or right key was seen: a turn by 5° is owed
    private bool _alignSaid; // the up key was seen
    private bool _alignOver;
    private long? _alignKeyAt; // the step is over, but his finger may still be on its keys: when one was last seen

    /// <summary>So long without a key after the step, and the direction keys drive again.</summary>
    internal static readonly TimeSpan AlignKeysRest = TimeSpan.FromSeconds(2);

    /// <summary>
    /// The up arrow that ended the step, held or pressed twice, is no order to drive (flight 7, run 1: "come home" was given up for it).
    /// </summary>
    private void ForgetAlignKeysLocked(long now)
    {
        if (_alignKeyAt is not { } last)
        {
            return;
        }

        if (_time.GetElapsedTime(last, now) >= AlignKeysRest)
        {
            _alignKeyAt = null;
        }
        else if (!_intent.IsNeutral)
        {
            (_intent, _alignKeyAt) = (DriveIntent.None, now);
        }
    }

    /// <summary>The pattern is in its step for the arrow keys.</summary>
    private bool AligningLocked => _pattern is { } pattern && _patternStep is { } at && pattern.Steps[at].Action is PatternAction.Align or PatternAction.AskHome; // (3.9.1: and in the question at home)

    private void EnterAlignLocked(int step, long now)
    {
        var steps = _pattern!.Steps;
        if (steps[step].Action == PatternAction.Turn && (step == 0 || steps[step - 1].Action != PatternAction.Turn))
        {
            _alignFrom = _telemetry.Snapshot().Heading; // it stands: the turns that follow are counted from here
        }

        if (steps[step].Action == PatternAction.Align)
        {
            (_alignNudge, _alignSaid, _alignOver) = (0, false, false);
            _patternStepAt = now;
            SayLocked(string.Create(CultureInfo.InvariantCulture,
                $"{Math.Abs(steps[step].Amount)} turns. Left and right arrow until it faces as at the start, then the up arrow."));
        }
    }

    /// <summary>Asked once per look in the step. The keys are read here and nowhere else in this step.</summary>
    private void AlignLocked(PatternStep step, long now, TelemetrySnapshot snapshot)
    {
        if (_alignOver || _inputLocked)
        {
            return;
        }

        if (!_intent.IsNeutral)
        {
            _patternStepAt = now; // he is at it: the 20 s count from his last key
            if (_intent.Drive > 0)
            {
                _alignSaid = true;
            }
            else if (_intent.Drive == 0)
            {
                _alignNudge = _intent.Turn;
            }

            return;
        }

        if (_turn is not null)
        {
            _patternStepAt = now;
            return;
        }

        if (_alignSaid)
        {
            TakeAlignLocked(step, snapshot);
            _alignOver = true;
            _alignKeyAt = now;
            return;
        }

        var tenths = _alignNudge * UnicycleFrameCodec.AlignTurns[0];
        if (_alignNudge != 0 && TurnGateLocked(tenths, now, snapshot) is null)
        {
            _alignNudge = 0;
            _patternTurnAsked = true;
            _turn = (tenths, TurnStage.Asked, now, snapshot.FastCount);
            _turnFrom = snapshot.Heading;
            _turnNote = null;
            _patternStepAt = now;
            _journal.Add(EventCategory.State, EventSeverity.Info, "Turn by angle asked for",
                string.Create(CultureInfo.InvariantCulture, $"{tenths / 10.0:0.0}° (arrow key, after the spins)"));
        }
    }

    private void TakeAlignLocked(PatternStep step, TelemetrySnapshot snapshot)
    {
        var truth = step.Amount * 360.0;
        var side = truth > 0 ? "left" : "right";
        if (_alignFrom is not { } from || snapshot.Heading is not { } heading)
        {
            NoScaleLocked("The robot's fast data is not there, so its turns were not counted.");
            return;
        }

        var counted = heading - from;
        if (Math.Sign(counted) != Math.Sign(truth) || Math.Abs(Math.Abs(counted) - Math.Abs(truth)) > Math.Abs(truth) * AlignWithin)
        {
            NoScaleLocked(string.Create(CultureInfo.InvariantCulture, $"Its gyro counted {counted:0} degrees where {truth:0} were made: more than {AlignWithin * 100:0} per cent apart."));
            return;
        }

        var inForce = _scaleTold ?? default;
        var before = truth > 0 ? inForce.Left : inForce.Right;
        var part = ((1 + ((double)before / GyroScale.StepsPerOne)) * Math.Abs(truth) / Math.Abs(counted)) - 1;
        var steps = (int)Math.Round(part * GyroScale.StepsPerOne, MidpointRounding.AwayFromZero);
        var kept = _scaleNew ?? inForce;
        var scale = truth > 0 ? kept with { Left = steps } : kept with { Right = steps };
        if (!scale.Allowed)
        {
            NoScaleLocked(string.Create(CultureInfo.InvariantCulture, $"The scale would be {GyroScale.Percent(steps):+0.0;-0.0} per cent: more than the robot takes."));
            return;
        }

        if (_link is { } link)
        {
            _scales?.Keep(link.Bike, scale);
        }

        (_scaleNew, _scaleOwed, _scaleLooked) = (scale, true, true);
        _journal.Add(EventCategory.State, EventSeverity.Warning, "The gyro's scale from the spins",
            string.Create(CultureInfo.InvariantCulture, $"to the {side}: {Math.Abs(step.Amount)} turns made, {counted:0.0} degrees counted with {before} of 4000 in force: {steps} of 4000 now; kept {scale.Left} {scale.Right}; told with the motors off"));
        SayLocked(string.Create(CultureInfo.InvariantCulture, $"Taken. To the {side} the gyro's scale is {GyroScale.Percent(steps):+0.0;-0.0;0.0} per cent."));
    }

    private void NoScaleLocked(string why)
    {
        _journal.Add(EventCategory.State, EventSeverity.Warning, "No scale from the spins", why);
        SayLocked("No scale from these spins. It goes on.");
    }
}
