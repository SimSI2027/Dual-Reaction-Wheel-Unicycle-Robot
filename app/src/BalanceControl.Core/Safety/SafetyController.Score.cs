using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// The score of a run: orders done right out of 100 (the owner's order F24; <see cref="OrderScore"/> has the rules). It is counted for every order the robot was
/// sent in a run of a firmware from 3.3.0 on while its fast data arrives, written to the journal at the run's end with what went wrong, shown with the
/// flight and said after a run of it. No rule of the app acts on it.
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>A turn that sets the robot straight after the spins (5 degrees) is no order to be scored.</summary>
    private const int ScoredTurn = 150;

    /// <summary>The drive wheel's reading to metres a second.</summary>
    private const double ScoredCount = 0.0133;

    private OrderScore? _score;
    private long _scoreDrives; // the robot's words about ended drives that were seen
    private string? _scoreText; // the last run's

    private bool ScoresLocked => _running && _firmware is { Version: >= UnicycleFirmware.FirstThatAnswers };

    /// <summary>A frame was taken by the link.</summary>
    private void ScoreSentLocked(DriveCommand sent)
    {
        if (!ScoresLocked || sent.Kind is not (CommandKind.TurnBy or CommandKind.Distance) || (sent.Kind == CommandKind.TurnBy && Math.Abs(sent.Argument) < ScoredTurn))
        {
            return;
        }

        var snapshot = _telemetry.Snapshot();
        if (snapshot is not { LastFrame: not null, Heading: { } heading })
        {
            return;
        }

        if (_score is null)
        {
            (_score, _scoreDrives) = (new OrderScore(), snapshot.Told.Drives);
        }

        var turn = sent.Kind == CommandKind.TurnBy;
        _score.Ordered(turn, turn ? sent.Argument / 10.0 : sent.Argument * UnicycleFrameCodec.MetresPerQuarter, ScoreTimeLocked(), heading);
    }

    /// <summary>At every look in a run.</summary>
    private void WatchScoreLocked(TelemetrySnapshot snapshot)
    {
        if (_score is null || !_running)
        {
            return;
        }

        var at = ScoreTimeLocked();
        if (snapshot.Told.Drives > _scoreDrives && snapshot.Told.Drive is { } gone)
        {
            _scoreDrives = snapshot.Told.Drives;
            _score.Rolled(gone.A / 1000.0, at);
        }

        if (snapshot is { LastFrame: { } frame, Heading: { } heading, Tuning: { } shown } && _link?.Profile.ReadAllFlags(shown) is { } flags)
        {
            _score.Look(at, frame.Drive * ScoredCount, heading, (flags & UnicycleFirmware.FlagHoming) != 0, (flags & UnicycleFirmware.FlagTurning) != 0);
        }
    }

    /// <summary>At the end of a run, before the flight says how it went.</summary>
    private void EndScoreLocked(bool planned)
    {
        _scoreText = null;
        if (_score is not { } score)
        {
            return;
        }

        _score = null;
        score.End(ScoreTimeLocked(), planned);
        if (score.OutOf100 is not { } points)
        {
            return;
        }

        _scoreText = string.Create(CultureInfo.InvariantCulture, $"Score {points} of 100");
        _journal.Add(EventCategory.State, EventSeverity.Info, _scoreText,
            string.Create(CultureInfo.InvariantCulture, $"{score.Right} of {score.Asked} orders done right{(score.Wrong.Count == 0 ? string.Empty : ": " + string.Join("; ", score.Wrong))}"));
    }

    private double ScoreTimeLocked() => _time.GetElapsedTime(_runStartedAt).TotalSeconds;
}
