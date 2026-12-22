using System.Diagnostics;
using BalanceControl.App.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

/// <summary>
/// The end beep in the app (S28): its sounds can be told apart, it follows the sound setting, it runs on its own clock, and it cannot send.
/// Which cue is due when is tested on the clock in the Core tests (EndBeepTests there).
/// </summary>
public sealed class EndBeepTests
{
    private const int SampleRate = 44100;

    private static short[] Samples(byte[] wave) =>
        [.. Enumerable.Range(0, (wave.Length - 44) / 2).Select(i => BitConverter.ToInt16(wave, 44 + (i * 2)))];

    private static double Seconds(byte[] wave) => Samples(wave).Length / (double)SampleRate;

    private static double Peak(byte[] wave) => Samples(wave).Max(s => Math.Abs((int)s)) / (double)short.MaxValue;

    /// <summary>How much of the sound is at this frequency (Goertzel), 0 to about 1.</summary>
    private static double At(byte[] wave, double hz)
    {
        var samples = Samples(wave);
        var w = 2 * Math.PI * hz / SampleRate;
        double re = 0, im = 0;
        for (var i = 0; i < samples.Length; i++)
        {
            re += samples[i] * Math.Cos(w * i);
            im += samples[i] * Math.Sin(w * i);
        }

        return 2 * Math.Sqrt((re * re) + (im * im)) / samples.Length / short.MaxValue;
    }

    [Fact]
    public void The_three_end_sounds_are_told_from_the_two_older_ones_and_from_each_other()
    {
        var release = CueSound.Wave([(660, 0.09), (0, 0.03), (990, 0.20)]);
        var count = CueSound.Wave(CueSound.CountNotes, CueSound.EndLevel, CueSound.Bright);
        var end = CueSound.Wave(CueSound.EndNotes, CueSound.EndLevel, CueSound.Bright);
        var stopped = CueSound.Wave(CueSound.StoppedNotes, CueSound.EndLevel, CueSound.Buzz);

        // By length: a beep is short, the end tone many times longer, the stop sound short again.
        Assert.InRange(Seconds(count), 0.08, 0.2);
        Assert.True(Seconds(end) >= 5 * Seconds(count));
        Assert.InRange(Seconds(stopped), 0.1, 0.3);

        // By pitch: one note each. The beep is above both notes of "release now", the end tone a fifth above the beep, and the stop
        // sound below both notes of the warning (440 and 330).
        var beepHz = Assert.Single(CueSound.CountNotes).Hz;
        var endHz = Assert.Single(CueSound.EndNotes).Hz;
        var stopHz = CueSound.StoppedNotes.Where(n => n.Hz > 0).Select(n => n.Hz).Distinct().Single();
        Assert.True(beepHz > 990);
        Assert.InRange(endHz / beepHz, 1.4, 1.6);
        Assert.True(stopHz < 330);
        Assert.True(At(count, beepHz) > 0.3 && At(count, endHz) < 0.05, $"{At(count, beepHz):0.00} {At(count, endHz):0.00}");
        Assert.True(At(end, endHz) > 0.3 && At(end, beepHz) < 0.05, $"{At(end, endHz):0.00} {At(end, beepHz):0.00}");

        // By loudness: made for someone across the room, more than twice the level of the start cue.
        foreach (var wave in new[] { count, end, stopped })
        {
            Assert.True(Peak(wave) >= 2 * Peak(release), $"{Peak(wave):0.00} against {Peak(release):0.00}");
            Assert.True(Peak(wave) <= 0.9); // and never clipped
        }
    }

    [Fact]
    public void The_stop_sound_is_a_buzz_that_a_small_loudspeaker_can_play()
    {
        // Its note is low; what carries it is its harmonics, which reach up to where a laptop's loudspeaker works.
        var notes = CueSound.StoppedNotes;
        var hz = notes[0].Hz;
        var plain = CueSound.Wave(notes, CueSound.EndLevel);
        var buzz = CueSound.Wave(notes, CueSound.EndLevel, CueSound.Buzz);
        foreach (var harmonic in new[] { 3, 5, 8 })
        {
            Assert.True(At(plain, hz * harmonic) < 0.01); // a plain note has none
            Assert.True(At(buzz, hz * harmonic) > 0.02, $"harmonic {harmonic}: {At(buzz, hz * harmonic):0.000}");
        }

        Assert.True(hz * 8 > 1500);
    }

    [Fact]
    public void It_follows_the_sound_setting()
    {
        var path = Path.Combine(Path.GetTempPath(), $"bc-endbeep-{Guid.NewGuid():N}.json");
        try
        {
            var settings = new SettingsStore(NullLogger<SettingsStore>.Instance, path);
            using var sound = new CueSound(settings, new StartupOptions(false, null));
            Assert.True(sound.Enabled); // on by default, like the start cue
            settings.Update(s => s with { CueSound = false });
            Assert.False(sound.Enabled);

            // Asked for all the same: nothing is played, and it is counted.
            using var beep = new EndBeep(sound, NullLogger<EndBeep>.Instance);
            beep.RunEnded(planned: true);
            beep.RunEnded(planned: false);
            SpinWait.SpinUntil(() => sound is { EndCount: 1, StoppedCount: 1 }, TimeSpan.FromSeconds(5));
            Assert.Equal((1, 1, 0), (sound.EndCount, sound.StoppedCount, sound.CountCount));
        }
        finally
        {
            File.Delete(path);
        }
    }

    /// <summary>The app's own clock, in real time: a run's last 3.4 s, then its end.</summary>
    [Fact]
    public void It_counts_on_its_own_clock_and_the_end_returns_at_once()
    {
        using var sound = Muted(out var path);
        try
        {
            using var beep = new EndBeep(sound, NullLogger<EndBeep>.Instance);
            var clock = Stopwatch.StartNew();
            var running = true;
            var beeps = new List<double>();
            var last = 0;
            beep.Watch(() => Volatile.Read(ref running) ? TimeSpan.FromSeconds(Math.Max(0, 3.4 - clock.Elapsed.TotalSeconds)) : null);
            while (clock.Elapsed < TimeSpan.FromSeconds(3.45))
            {
                if (sound.CountCount != last)
                {
                    last = sound.CountCount;
                    beeps.Add(clock.Elapsed.TotalSeconds);
                }

                Thread.Sleep(2);
            }

            Assert.Equal(3, beeps.Count);
            Assert.InRange(beeps[0], 0.4, 0.75); // 3 s before the end, as late as a busy test machine may make it
            Assert.InRange(beeps[1], 1.4, 1.75);
            Assert.InRange(beeps[2], 2.4, 2.75);

            Volatile.Write(ref running, false);
            var call = Stopwatch.StartNew();
            beep.RunEnded(planned: true);
            Assert.True(call.Elapsed < TimeSpan.FromMilliseconds(20), $"the end waited {call.Elapsed.TotalMilliseconds:0.0} ms for the sound");
            SpinWait.SpinUntil(() => sound.EndCount == 1, TimeSpan.FromSeconds(5));
            Assert.Equal((3, 1, 0), (sound.CountCount, sound.EndCount, sound.StoppedCount));
            Thread.Sleep(200);
            Assert.Equal(3, sound.CountCount); // and nothing after the end
        }
        finally
        {
            File.Delete(path);
        }
    }

    /// <summary>It is given a reading and told of an end; it holds nothing that can send or end a run.</summary>
    [Theory]
    [InlineData("Services/EndBeep.cs")]
    [InlineData("Services/CueSound.cs")]
    public void It_cannot_transmit_or_stop(string file)
    {
        var text = Sources.Read(file);
        foreach (var word in new[] { "SafetyController", "IBikeLink", "WriteFrame", "EmergencyStop", "Disarm", "ConnectionManager" })
        {
            Assert.DoesNotContain(word, text, StringComparison.Ordinal);
        }
    }

    [Fact]
    public void The_app_gives_it_the_time_to_the_planned_end_and_tells_it_of_every_end()
    {
        var text = Sources.Read("App.xaml.cs");
        Assert.Contains("safety.RunEnded += (_, e) => beep.RunEnded(e.Planned);", text, StringComparison.Ordinal);
        Assert.Contains("beep.Watch(() => safety.PlannedEndIn);", text, StringComparison.Ordinal);
    }

    /// <summary>As while screenshots are taken: everything is counted, nothing is heard.</summary>
    private static CueSound Muted(out string path)
    {
        path = Path.Combine(Path.GetTempPath(), $"bc-endbeep-{Guid.NewGuid():N}.json");
        return new CueSound(new SettingsStore(NullLogger<SettingsStore>.Instance, path), new StartupOptions(false, "shots"));
    }
}
