using System.Globalization;
using BalanceControl.Core.Journal;

namespace BalanceControl.Core.Conductor;

/// <summary>How a sound check ended.</summary>
/// <param name="Heard">The owner heard the word at the robot.</param>
/// <param name="Delay">From the moment the app said it to the moment the microphone heard it; null without a microphone, or when that heard nothing.</param>
public sealed record SoundCheckResult(bool Heard, TimeSpan? Delay);

/// <summary>What is shown about the sound check.</summary>
public sealed record SoundCheckView
{
    /// <summary>The word is being said; the app waits for the owner.</summary>
    public bool Asking { get; init; }

    /// <summary>The last check that ended; null before the first.</summary>
    public SoundCheckResult? Result { get; init; }

    public bool Passed => Result is { Heard: true };
}

/// <summary>
/// Before the first count of a session: is the voice heard at the robot, and how late? The app says one word again and again, so that the
/// owner has the time to walk there, and the owner says "ready" or comes back and clicks. With a microphone the time from the word to its
/// sound is measured: the speaker's and the engine's delay together, so the delay of "Go". Its answer allows a countdown to be begun by hand, nothing more.
/// </summary>
public sealed partial class TestConductor
{
    /// <summary>The word. None of those the app listens for.</summary>
    public const string SoundWord = "Hello.";

    /// <summary>Said this often, with <see cref="SoundEvery"/> between: time enough to walk to the robot.</summary>
    internal const int SoundTimes = 12;

    internal static readonly TimeSpan SoundEvery = TimeSpan.FromSeconds(5);

    /// <summary>The room is listened to this long before the first word.</summary>
    private static readonly TimeSpan Quietness = TimeSpan.FromSeconds(1);

    /// <summary>Later than this it was something else.</summary>
    private static readonly TimeSpan LatestSound = TimeSpan.FromSeconds(2);

    /// <summary>This much louder than the room counts as the word.</summary>
    private const int Louder = 10;

    private SoundCheckView _sound = new();
    private int _soundSaid;
    private long _soundAt; // when the last word was said, or the check began
    private bool _soundAwaited; // the microphone has not heard the last word yet
    private int _room; // the loudest the room was before the word
    private readonly List<TimeSpan> _delays = [];

    /// <summary>The sound check ended. May come from any thread.</summary>
    public event EventHandler<SoundCheckResult>? SoundChecked;

    public SoundCheckView Sound
    {
        get
        {
            lock (_gate)
            {
                return _sound;
            }
        }
    }

    /// <summary>Why no countdown may be begun yet; null when one may. It can only refuse.</summary>
    public string? CountdownBlocked() => Sound switch
    {
        { Asking: true } => "The sound check is on: say ready at the robot, or click Yes.",
        { Passed: false } => "First the sound check: can you hear the app at the robot?",
        _ => null,
    };

    /// <summary>Begins to say the word.</summary>
    public void BeginSoundCheck() => Run(() =>
    {
        if (_counting || _status().IsRunning)
        {
            return; // nothing talks into a count or a run
        }

        _sound = new SoundCheckView { Asking = true };
        _soundSaid = 0;
        _soundAwaited = false;
        _soundAt = _time.GetTimestamp();
        _room = 0;
        _delays.Clear();
        ListenAsNeeded();
        _soundChanged = true;
    });

    /// <summary>The owner's answer, by a click. A word is the same: see <see cref="VoiceCommand.Ready"/>.</summary>
    public void AnswerSoundCheck(bool heard) => Run(() => EndSoundLocked(heard, "button"));

    private bool _soundChanged;

    private void EndSoundLocked(bool heard, string source)
    {
        if (!_sound.Asking)
        {
            return;
        }

        _delays.Sort();
        var result = new SoundCheckResult(heard, _delays.Count > 0 ? _delays[_delays.Count / 2] : null);
        _sound = new SoundCheckView { Result = result };
        _soundChanged = true;
        ListenAsNeeded();
        _journal.Add(EventCategory.State, heard ? EventSeverity.Info : EventSeverity.Warning, heard ? "Sound check: heard at the robot" : "Sound check: not heard",
            string.Create(CultureInfo.InvariantCulture, $"{source}; {(result.Delay is { } d ? $"{d.TotalMilliseconds:0} ms from the word to the microphone, {_delays.Count} measured" : "no delay measured")}"));
        _after.Add(() => SoundChecked?.Invoke(this, result));
        _after.Add(_voice.Quiet);
    }

    /// <summary>Every 250 ms: the next word is due.</summary>
    private void WatchSoundLocked()
    {
        if (!_sound.Asking)
        {
            return;
        }

        if (_counting || _status().IsRunning)
        {
            EndSoundLocked(false, "a run began");
            return;
        }

        if (_time.GetElapsedTime(_soundAt) < (_soundSaid == 0 ? Quietness : SoundEvery))
        {
            return;
        }

        if (_soundSaid == SoundTimes)
        {
            EndSoundLocked(false, "no answer");
            return;
        }

        _soundSaid++;
        VoiceLocked("said", SoundWord, null, taken: false);
        _after.Add(() =>
        {
            lock (_gate)
            {
                _soundAt = _time.GetTimestamp(); // at the same place as the cues of the count
                _soundAwaited = true;
            }

            _voice.Say(SoundWord);
        });
    }

    private void OnLoudness(object? sender, int level)
    {
        lock (_gate)
        {
            if (!_sound.Asking)
            {
                return;
            }

            var since = _time.GetElapsedTime(_soundAt);
            if (!_soundAwaited)
            {
                _room = _soundSaid == 0 ? Math.Max(_room, level) : _room;
                return;
            }

            if (since > LatestSound)
            {
                _soundAwaited = false;
            }
            else if (level >= _room + Louder)
            {
                _soundAwaited = false;
                _delays.Add(since);
            }
        }
    }
}
