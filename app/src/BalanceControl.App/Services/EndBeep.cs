using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// The beeps of a run's end, for someone who stands a few metres from the PC: 3, 2, 1 before a planned end (the run's time limit, the end
/// of the test pattern), one long tone at that end, and a short buzz when anything else stops the run. <see cref="RunEndSignal"/> decides
/// which; this plays it, on its own clock, away from the screen's thread and from the thread that sends. It is given a reading and is told
/// of a run's end. It cannot end a run or send anything, and it follows the sound setting like every other sound.
/// </summary>
public sealed class EndBeep : IDisposable
{
    /// <summary>How often the time to the planned end is looked at: a beep is at most this late.</summary>
    internal static readonly TimeSpan Every = TimeSpan.FromMilliseconds(25);

    private readonly CueSound _sound;
    private readonly ILogger<EndBeep> _logger;
    private readonly RunEndSignal _signal = new();
    private Func<TimeSpan?>? _plannedIn;
    private Timer? _timer;
    private int _looking;

    public EndBeep(CueSound sound, ILogger<EndBeep> logger)
    {
        _sound = sound;
        _logger = logger;
    }

    /// <summary>Begins to look at the time to the planned end (null outside a run).</summary>
    public void Watch(Func<TimeSpan?> plannedIn)
    {
        _plannedIn = plannedIn;
        _timer ??= new Timer(_ => Look(), null, Every, Every);
    }

    /// <summary>A run ended. Returns at once: the sound starts on another thread, so that nothing waits for the loudspeaker.</summary>
    public void RunEnded(bool planned)
    {
        var cue = _signal.Ended(planned);
        ThreadPool.QueueUserWorkItem(_ => Play(cue));
    }

    /// <summary>For the check before a day's first run: the countdown, the end tone, then the stop sound, as they come in a run.</summary>
    public async Task PlayAllAsync(CancellationToken cancel = default)
    {
        foreach (var cue in new[] { EndCue.Three, EndCue.Two, EndCue.One, EndCue.End })
        {
            Play(cue);
            await Task.Delay(TimeSpan.FromSeconds(1), cancel).ConfigureAwait(false);
        }

        await Task.Delay(TimeSpan.FromSeconds(1), cancel).ConfigureAwait(false);
        Play(EndCue.Stopped);
    }

    public void Dispose() => _timer?.Dispose();

    private void Look()
    {
        // One look at a time: a look that is still busy when the next is due is not queued behind it.
        if (Interlocked.Exchange(ref _looking, 1) == 1)
        {
            return;
        }

        try
        {
            Play(_signal.Look(_plannedIn?.Invoke()));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "The end beep failed");
        }
        finally
        {
            Volatile.Write(ref _looking, 0);
        }
    }

    private void Play(EndCue cue)
    {
        switch (cue)
        {
            case EndCue.Three or EndCue.Two or EndCue.One:
                _sound.PlayCount();
                break;
            case EndCue.End:
                _sound.PlayEnd();
                break;
            case EndCue.Stopped:
                _sound.PlayStopped();
                break;
            default:
                return;
        }

        _logger.LogInformation("End beep: {Cue}{Muted}", cue, _sound.Enabled ? string.Empty : " (sound off)");
    }
}
