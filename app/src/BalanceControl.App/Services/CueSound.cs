using System.IO;
using System.Media;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Services;

/// <summary>
/// The app's sounds. Two of the start guide and balance health: a rising two-note "release now" and a
/// falling two-note warning. Three of a run's end, made to be told from those two and from each other
/// a few metres away: a high beep at 5, 4, 3, 2 and 1 s before the planned end, each longer than the last, one long higher tone
/// at the end itself, and a low double buzz when anything stops a run early. Generated here (no sound
/// files), loaded once, so playing starts at once. Off when the owner turns the setting off, and
/// always off while screenshots are taken.
/// </summary>
public sealed class CueSound : IDisposable
{
    private const int SampleRate = 44100;
    private readonly SettingsStore _settings;
    private readonly bool _muted;
    private readonly SoundPlayer _release;
    private readonly SoundPlayer _warning;
    private readonly SoundPlayer[] _count; // the beep at 1 s first
    private readonly SoundPlayer _end;
    private readonly SoundPlayer _stopped;
    private readonly SoundPlayer _letGo;
    private readonly SoundPlayer _armed;
    private readonly SoundPlayer[] _approach;
    private int _approachStep = -1;
    private long _approachAt;

    public CueSound(SettingsStore settings, StartupOptions options)
    {
        _settings = settings;
        _muted = options.ScreenshotFolder is not null;
        _release = Load([(660, 0.09), (0, 0.03), (990, 0.20)]);
        _warning = Load([(440, 0.14), (0, 0.04), (330, 0.24)]);
        _count = [.. Enumerable.Range(1, CountSeconds.Length).Select(second => Load(CountNotes(second), EndLevel, Bright))];
        _end = Load(EndNotes, EndLevel, Bright);
        _stopped = Load(StoppedNotes, EndLevel, Buzz);
        _letGo = Load(LetGoNotes, EndLevel, Bright);
        _armed = Load(ArmedNotes, EndLevel, Bright);
        _approach = [.. Enumerable.Range(0, StartTone.Inside + 1).Select(step => Load([(StartTone.Hertz(step), ApproachSeconds)], EndLevel, Bright))];
    }

    /// <summary>
    /// "Let go" of the wide start (F6): the two rising notes of "release now", the second held longer, at the level of the end sounds. He is
    /// bent over the robot with its wheels humming.
    /// </summary>
    internal static (double Hz, double Seconds)[] LetGoNotes { get; } = [(660, 0.09), (0, 0.03), (990, 0.45)];

    /// <summary>Armed again with Enter: three quick notes, the last one a fifth up. Nothing else sounds like it.</summary>
    internal static (double Hz, double Seconds)[] ArmedNotes { get; } = [(523, 0.07), (0, 0.04), (523, 0.07), (0, 0.04), (784, 0.16)];

    /// <summary>One beep of the tone that leads his hands to the start window; its note is <see cref="StartTone.Hertz"/>.</summary>
    internal const double ApproachSeconds = 0.06;

    /// <summary>A new step of that tone is heard at once, but never sooner than this after the last beep.</summary>
    internal static readonly TimeSpan ApproachApart = TimeSpan.FromMilliseconds(150);

    /// <summary>
    /// How long the countdown's beeps are, at 1, 2, 3, 4 and 5 s to the planned end (the owner's order, 2026-12-29): the nearer the end, the longer, so
    /// that one beep alone tells how near it is. Each is over before the next begins: Windows plays one of these sounds at a time.
    /// </summary>
    internal static double[] CountSeconds { get; } = [0.80, 0.55, 0.35, 0.20, 0.10];

    /// <summary>The beep at so many seconds to the planned end: a single note, well above both notes of "release now".</summary>
    internal static (double Hz, double Seconds)[] CountNotes(int second) => [(1047, CountSeconds[second - 1])];

    /// <summary>The planned end: one note, a fifth above the countdown's.</summary>
    internal static (double Hz, double Seconds)[] EndNotes { get; } = [(1568, 0.90)];

    /// <summary>A run stopped early: two short low buzzes. Below the warning's notes, and rough where every other sound is smooth.</summary>
    internal static (double Hz, double Seconds)[] StoppedNotes { get; } = [(233, 0.09), (0, 0.05), (233, 0.09)];

    /// <summary>The run's end sounds are for someone across the room: more than twice the level of the two older sounds.</summary>
    internal const double EndLevel = 0.85;

    /// <summary>A little of the second and third harmonic: it carries on a small loudspeaker.</summary>
    internal static readonly double[] Bright = [1, 0.35, 0.2];

    /// <summary>Many harmonics, falling off slowly: a buzz, which a small loudspeaker plays although the note is low.</summary>
    internal static readonly double[] Buzz = [1, 0.5, 0.33, 0.25, 0.2, 0.17, 0.14, 0.12, 0.11, 0.1];

    /// <summary>How many times each sound was asked for (also counted when muted).</summary>
    public int ReleaseCount { get; private set; }

    public int WarningCount { get; private set; }

    public int CountCount { get; private set; }

    public int EndCount { get; private set; }

    public int StoppedCount { get; private set; }

    public int ApproachCount { get; private set; }

    public int ArmedCount { get; private set; }

    public bool Enabled => !_muted && _settings.Current.CueSound;

    /// <summary>"Release now". Safe to call from any thread. <paramref name="clear"/>: the louder, longer "let go" of the wide start.</summary>
    public void PlayRelease(bool clear = false)
    {
        ReleaseCount++;
        _approachStep = -1;
        Play(clear ? _letGo : _release);
    }

    /// <summary>
    /// The tone that leads his hands to the start (F6): asked at every refresh with how near the robot is (<see cref="StartTone.Step"/>; null:
    /// silent). One short beep, higher and sooner again the nearer it is. It follows the sound setting, as every sound here.
    /// </summary>
    public void PlayApproach(int? step) => PlayApproach(step, Environment.TickCount64);

    internal void PlayApproach(int? step, long nowMs)
    {
        if (step is not { } s)
        {
            _approachStep = -1;
            return;
        }

        s = Math.Clamp(s, 0, StartTone.Inside);
        var since = nowMs - _approachAt;
        if (since < (s == _approachStep ? StartTone.Every(s) : ApproachApart).TotalMilliseconds)
        {
            return;
        }

        _approachStep = s;
        _approachAt = nowMs;
        ApproachCount++;
        Play(_approach[s]);
    }

    /// <summary>Enter armed it again.</summary>
    public void PlayArmed()
    {
        ArmedCount++;
        Play(_armed);
    }

    /// <summary>The reaction wheel is running away: act now.</summary>
    public void PlayWarning()
    {
        WarningCount++;
        Play(_warning);
    }

    /// <summary>5, 4, 3, 2 or 1 s to the planned end of a run.</summary>
    public void PlayCount(int second)
    {
        CountCount++;
        Play(_count[second - 1]);
    }

    /// <summary>The run came to its planned end.</summary>
    public void PlayEnd()
    {
        EndCount++;
        Play(_end);
    }

    /// <summary>Something stopped the run early.</summary>
    public void PlayStopped()
    {
        StoppedCount++;
        Play(_stopped);
    }

    public void Dispose()
    {
        _release.Dispose();
        _warning.Dispose();
        _end.Dispose();
        _stopped.Dispose();
        _letGo.Dispose();
        _armed.Dispose();
        foreach (var beep in _approach.Concat(_count))
        {
            beep.Dispose();
        }
    }

    private void Play(SoundPlayer player)
    {
        if (!Enabled)
        {
            return;
        }

        try
        {
            player.Play(); // asynchronous: returns at once
        }
        catch (Exception ex) when (ex is InvalidOperationException or IOException or TimeoutException)
        {
            // No audio device: the visual cue stands on its own.
        }
    }

    private static SoundPlayer Load((double Hz, double Seconds)[] notes, double level = 0.35, double[]? harmonics = null)
    {
        var player = new SoundPlayer(new MemoryStream(Wave(notes, level, harmonics)));
        try
        {
            player.Load();
        }
        catch (Exception ex) when (ex is InvalidOperationException or IOException or TimeoutException)
        {
            // Played (and failing quietly) later.
        }

        return player;
    }

    /// <summary>
    /// 16-bit mono PCM with a short fade at both ends of each note (no clicks). <paramref name="level"/> is the peak, of full scale;
    /// <paramref name="harmonics"/> the strength of the note itself and of its multiples (null: the note alone).
    /// </summary>
    internal static byte[] Wave((double Hz, double Seconds)[] notes, double level = 0.35, double[]? harmonics = null)
    {
        harmonics ??= [1];
        var samples = new List<short>();
        foreach (var (hz, seconds) in notes)
        {
            var count = (int)(seconds * SampleRate);
            var fade = Math.Min(count / 2, SampleRate / 200);
            var shape = new double[count];
            var peak = 0.0;
            for (var i = 0; i < count && hz > 0; i++)
            {
                for (var k = 0; k < harmonics.Length; k++)
                {
                    shape[i] += harmonics[k] * Math.Sin(2 * Math.PI * hz * (k + 1) * i / SampleRate);
                }

                peak = Math.Max(peak, Math.Abs(shape[i]));
            }

            for (var i = 0; i < count; i++)
            {
                var envelope = Math.Min(1.0, Math.Min(i, count - 1 - i) / (double)Math.Max(1, fade));
                var value = peak <= 0 ? 0 : shape[i] / peak * envelope * level;
                samples.Add((short)(value * short.MaxValue));
            }
        }

        using var stream = new MemoryStream();
        using (var writer = new BinaryWriter(stream, System.Text.Encoding.ASCII, leaveOpen: true))
        {
            var dataBytes = samples.Count * 2;
            writer.Write("RIFF"u8);
            writer.Write(36 + dataBytes);
            writer.Write("WAVEfmt "u8);
            writer.Write(16);
            writer.Write((short)1); // PCM
            writer.Write((short)1); // mono
            writer.Write(SampleRate);
            writer.Write(SampleRate * 2);
            writer.Write((short)2);
            writer.Write((short)16);
            writer.Write("data"u8);
            writer.Write(dataBytes);
            foreach (var sample in samples)
            {
                writer.Write(sample);
            }
        }

        return stream.ToArray();
    }
}
