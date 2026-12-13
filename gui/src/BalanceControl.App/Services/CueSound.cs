using System.IO;
using System.Media;

namespace BalanceControl.App.Services;

/// <summary>
/// The two sounds of the start guide and balance health: a rising two-note "release now" and a
/// falling two-note warning. Generated here (no sound files), loaded once, so playing starts at
/// once. Off when the owner turns the setting off, and always off while screenshots are taken.
/// </summary>
public sealed class CueSound : IDisposable
{
    private const int SampleRate = 44100;
    private readonly SettingsStore _settings;
    private readonly bool _muted;
    private readonly SoundPlayer _release;
    private readonly SoundPlayer _warning;

    public CueSound(SettingsStore settings, StartupOptions options)
    {
        _settings = settings;
        _muted = options.ScreenshotFolder is not null;
        _release = Load([(660, 0.09), (0, 0.03), (990, 0.20)]);
        _warning = Load([(440, 0.14), (0, 0.04), (330, 0.24)]);
    }

    /// <summary>How many times each sound was asked for (also counted when muted).</summary>
    public int ReleaseCount { get; private set; }

    public int WarningCount { get; private set; }

    public bool Enabled => !_muted && _settings.Current.CueSound;

    /// <summary>"Release now". Safe to call from any thread.</summary>
    public void PlayRelease()
    {
        ReleaseCount++;
        Play(_release);
    }

    /// <summary>The reaction wheel is running away: act now.</summary>
    public void PlayWarning()
    {
        WarningCount++;
        Play(_warning);
    }

    public void Dispose()
    {
        _release.Dispose();
        _warning.Dispose();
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

    private static SoundPlayer Load((double Hz, double Seconds)[] notes)
    {
        var player = new SoundPlayer(new MemoryStream(Wave(notes)));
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

    /// <summary>16-bit mono PCM with a short fade at both ends of each note (no clicks).</summary>
    internal static byte[] Wave((double Hz, double Seconds)[] notes)
    {
        var samples = new List<short>();
        foreach (var (hz, seconds) in notes)
        {
            var count = (int)(seconds * SampleRate);
            var fade = Math.Min(count / 2, SampleRate / 200);
            for (var i = 0; i < count; i++)
            {
                var envelope = Math.Min(1.0, Math.Min(i, count - 1 - i) / (double)Math.Max(1, fade));
                var value = hz <= 0 ? 0 : Math.Sin(2 * Math.PI * hz * i / SampleRate) * envelope * 0.35;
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
