using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// The beeps of a run's end, for someone who stands a few metres from the PC: 5, 4, 3, 2, 1 before a planned end, each beep longer than the last (the run's time limit, the end
/// of the test pattern), one long tone at that end, and a short buzz when anything else stops the run. <see cref="RunEndSignal"/> decides
/// which; this plays it, on its own clock and its own thread, away from the screen's thread and from the thread that sends. It is given
/// a reading and is told of a run's end. It cannot end a run or send anything, and it follows the sound setting like every other sound.
/// Its own thread, not a timer of the shared pool: when the PC is busy that pool can keep a timer waiting for seconds (seen on the build
/// server, where a whole countdown went missing), and a beep that comes late counts wrongly.
/// </summary>
public sealed class EndBeep : IDisposable
{
    /// <summary>How often the time to the planned end is looked at: a beep is at most this late.</summary>
    internal static readonly TimeSpan Every = TimeSpan.FromMilliseconds(25);

    private readonly CueSound _sound;
    private readonly ILogger<EndBeep> _logger;
    private readonly RunEndSignal _signal = new();
    private readonly System.Collections.Concurrent.ConcurrentQueue<EndCue> _ended = new();
    private readonly AutoResetEvent _wake = new(false);
    private readonly object _gate = new();
    private volatile Func<TimeSpan?>? _plannedIn;
    private volatile bool _closed;
    private Thread? _thread;

    public EndBeep(CueSound sound, ILogger<EndBeep> logger)
    {
        _sound = sound;
        _logger = logger;
    }

    /// <summary>Begins to look at the time to the planned end (null outside a run).</summary>
    public void Watch(Func<TimeSpan?> plannedIn)
    {
        _plannedIn = plannedIn;
        Begin();
    }

    /// <summary>A run ended. Returns at once: the sound starts on another thread, so that nothing waits for the loudspeaker.</summary>
    public void RunEnded(bool planned)
    {
        _ended.Enqueue(_signal.Ended(planned));
        Begin();
        _wake.Set();
    }

    /// <summary>For the check before a day's first run: the countdown, the end tone, then the stop sound, as they come in a run.</summary>
    public async Task PlayAllAsync(CancellationToken cancel = default)
    {
        foreach (var cue in new[] { EndCue.Five, EndCue.Four, EndCue.Three, EndCue.Two, EndCue.One, EndCue.End })
        {
            Play(cue);
            await Task.Delay(TimeSpan.FromSeconds(1), cancel).ConfigureAwait(false);
        }

        await Task.Delay(TimeSpan.FromSeconds(1), cancel).ConfigureAwait(false);
        Play(EndCue.Stopped);
    }

    public void Dispose()
    {
        Thread? thread;
        lock (_gate)
        {
            if (_closed)
            {
                return;
            }

            _closed = true;
            thread = _thread;
        }

        _wake.Set();
        if (thread is not null && thread != Thread.CurrentThread)
        {
            thread.Join(TimeSpan.FromSeconds(1));
        }

        _wake.Dispose();
    }

    private void Begin()
    {
        lock (_gate)
        {
            if (_thread is not null || _closed)
            {
                return;
            }

            _thread = new Thread(Run) { IsBackground = true, Name = "End beep" };
            _thread.Start();
        }
    }

    /// <summary>The thread of the beeps: a run's end as soon as it is told, and a look at the time to the planned end every 25 ms.</summary>
    private void Run()
    {
        while (!_closed)
        {
            try
            {
                while (_ended.TryDequeue(out var cue))
                {
                    Play(cue);
                }

                Play(_signal.Look(_plannedIn?.Invoke()));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "The end beep failed");
            }

            try
            {
                _wake.WaitOne(Every);
            }
            catch (ObjectDisposedException)
            {
                return;
            }
        }
    }

    private void Play(EndCue cue)
    {
        switch (cue)
        {
            case EndCue.Five or EndCue.Four or EndCue.Three or EndCue.Two or EndCue.One:
                _sound.PlayCount(cue switch { EndCue.Five => 5, EndCue.Four => 4, EndCue.Three => 3, EndCue.Two => 2, _ => 1 });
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
