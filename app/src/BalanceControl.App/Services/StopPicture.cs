using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Services;

/// <summary>
/// Keeps the reading a run ended with, for "where it was when it stopped". The robot falls at once after a stop, so the live picture no
/// longer shows it. The reading that trips a limit ends the run, so it is the first one seen after the run, not the last one in it;
/// when no reading came with the stop (a lost link), the last one in the run stands in, and the words say so.
/// </summary>
public sealed class StopPicture
{
    private AxesFrame? _inRun;
    private bool _wasRunning;
    private bool _seen; // a reading came with the stop; without one nobody knows where it was

    /// <summary>The reading the last run ended with; null before the first and while one runs.</summary>
    public AxesFrame? At { get; private set; }

    /// <summary>The same in words, for those who do not see the picture.</summary>
    public string Text => At is { } at
        ? $"{(_seen ? "Where it was when it stopped" : "The last reading that arrived before it stopped")}: sideways {at.Roll.LeanText}, front to back {at.Pitch.LeanText}."
        : string.Empty;

    /// <param name="linkLost">The run ended with the link: the reading at hand is an old one, however fresh it looks.</param>
    public void Update(bool running, AxesFrame? now, bool linkLost = false)
    {
        if (running)
        {
            if (!_wasRunning)
            {
                (At, _inRun) = (null, null);
            }

            _inRun = now is { Live: true } ? now : _inRun;
        }
        else if (_wasRunning)
        {
            _seen = now is { Live: true } && !linkLost;
            At = _seen ? now : _inRun;
        }

        _wasRunning = running;
    }
}
