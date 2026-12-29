namespace BalanceControl.Core.Safety;

/// <summary>What the PC plays so that someone a few metres away knows a run is ending, or has been ended.</summary>
public enum EndCue
{
    None,

    /// <summary>Five seconds to the planned end.</summary>
    Five,

    Four,

    Three,

    Two,

    One,

    /// <summary>The planned end itself: the run's time was over, or the test pattern was played.</summary>
    End,

    /// <summary>Anything else ended the run: a limit, the link, the battery, the firmware, a stop key.</summary>
    Stopped,
}

/// <summary>
/// Decides which sound is due, from two things it is told: how long until the run's planned end, looked at often, and the end of a run.
/// It only tells: it has no way to end a run, to send, or to change when either happens. A run that is stopped early gets no further
/// countdown: with the run over nothing is counted, and its end plays the stop sound, never the end tone.
/// </summary>
public sealed class RunEndSignal
{
    /// <summary>The countdown's first second.</summary>
    public const int From = 5;

    /// <summary>
    /// What a pattern's last step has at least (<see cref="TestPattern.Steps"/>): the countdown, and a second for it to be seen coming. The time to a
    /// pattern's end is known only once its last step runs; with a shorter one the first beeps were already past (flights 1 to 8: one beep, then the end).
    /// </summary>
    public static readonly TimeSpan LastStand = TimeSpan.FromSeconds(From + 1);

    /// <summary>A beep that could not be played within this time of its second is left out: a late beep would count wrongly.</summary>
    public static readonly TimeSpan Late = TimeSpan.FromSeconds(0.5);

    private readonly object _gate = new();
    private bool _watching;
    private int _next; // the next second to beep at: 5, 4, 3, 2, 1; 0: none left
    private TimeSpan _last;

    /// <summary>
    /// Looked at often during a run (every 25 ms or so). <paramref name="plannedIn"/> is the time to the planned end, null outside a run.
    /// Returns the beep that is due now, once.
    /// </summary>
    public EndCue Look(TimeSpan? plannedIn)
    {
        lock (_gate)
        {
            if (plannedIn is not { } left)
            {
                _watching = false;
                return EndCue.None;
            }

            // A new run, or the end moved away (a direction key took the test pattern over): count again from the top. A second that is
            // already here or past when the counting begins is not beeped: a run of 3 s beeps at 2 and 1.
            if (!_watching || left > _last + Late)
            {
                _watching = true;
                _next = left > TimeSpan.Zero ? Math.Min(From, (int)Math.Ceiling(left.TotalSeconds) - 1) : 0;
            }

            _last = left;
            var cue = EndCue.None;
            while (_next > 0 && left <= TimeSpan.FromSeconds(_next))
            {
                cue = left > TimeSpan.FromSeconds(_next) - Late ? Of(_next) : EndCue.None;
                _next--;
            }

            return cue;
        }
    }

    /// <summary>Told by the run's end, at once. <paramref name="planned"/>: its time was over or its pattern was played.</summary>
    public EndCue Ended(bool planned)
    {
        lock (_gate)
        {
            _watching = false;
            _next = 0;
            return planned ? EndCue.End : EndCue.Stopped;
        }
    }

    private static EndCue Of(int second) => second switch
    {
        5 => EndCue.Five,
        4 => EndCue.Four,
        3 => EndCue.Three,
        2 => EndCue.Two,
        _ => EndCue.One,
    };
}
