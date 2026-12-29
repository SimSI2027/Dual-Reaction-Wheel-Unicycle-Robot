using System.Diagnostics;
using BalanceControl.App.Services;
using BalanceControl.Core.Telemetry;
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
        var count = CueSound.Wave(CueSound.CountNotes(5), CueSound.EndLevel, CueSound.Bright);
        var last = CueSound.Wave(CueSound.CountNotes(1), CueSound.EndLevel, CueSound.Bright);
        var end = CueSound.Wave(CueSound.EndNotes, CueSound.EndLevel, CueSound.Bright);
        var stopped = CueSound.Wave(CueSound.StoppedNotes, CueSound.EndLevel, CueSound.Buzz);

        // By length: the beeps grow, the end tone is longer than any of them, the stop sound short again.
        Assert.True(Seconds(end) > Seconds(last));
        Assert.InRange(Seconds(stopped), 0.1, 0.3);

        // By pitch: one note each. The beep is above both notes of "release now", the end tone a fifth above the beep, and the stop
        // sound below both notes of the warning (440 and 330).
        var beepHz = Assert.Single(CueSound.CountNotes(5)).Hz;
        var endHz = Assert.Single(CueSound.EndNotes).Hz;
        var stopHz = CueSound.StoppedNotes.Where(n => n.Hz > 0).Select(n => n.Hz).Distinct().Single();
        Assert.True(beepHz > 990);
        Assert.InRange(endHz / beepHz, 1.4, 1.6);
        Assert.True(stopHz < 330);
        Assert.True(At(count, beepHz) > 0.3 && At(count, endHz) < 0.05, $"{At(count, beepHz):0.00} {At(count, endHz):0.00}");
        Assert.True(At(end, endHz) > 0.3 && At(end, beepHz) < 0.05, $"{At(end, endHz):0.00} {At(end, beepHz):0.00}");

        // By loudness: made for someone across the room, more than twice the level of the start cue.
        foreach (var wave in new[] { count, last, end, stopped })
        {
            Assert.True(Peak(wave) >= 2 * Peak(release), $"{Peak(wave):0.00} against {Peak(release):0.00}");
            Assert.True(Peak(wave) <= 0.9); // and never clipped
        }
    }

    /// <summary>The owner's order, 2026-12-29: the nearer the end, the longer the beep. All of one note, and each over before the next: only one sound plays at a time.</summary>
    [Fact]
    public void The_five_beeps_get_longer_towards_the_end()
    {
        var seconds = new[] { 5, 4, 3, 2, 1 }.Select(s => Seconds(CueSound.Wave(CueSound.CountNotes(s)))).ToList();
        foreach (var (wanted, made) in new[] { 0.10, 0.20, 0.35, 0.55, 0.80 }.Zip(seconds))
        {
            Assert.InRange(made, wanted - 0.001, wanted + 0.001);
        }

        Assert.All(seconds, s => Assert.True(s < 0.9));
        Assert.Single(new[] { 5, 4, 3, 2, 1 }.Select(s => CueSound.CountNotes(s)[0].Hz).Distinct());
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

    /// <summary>F6: the tone that leads his hands to the start. One beep per step's own time, a new step at once, silence when there is nothing to say.</summary>
    [Fact]
    public void The_start_tone_beeps_sooner_the_nearer_it_is_and_follows_the_sound_setting()
    {
        var path = Path.Combine(Path.GetTempPath(), $"bc-tone-{Guid.NewGuid():N}.json");
        try
        {
            var settings = new SettingsStore(NullLogger<SettingsStore>.Instance, path);
            using var sound = new CueSound(settings, new StartupOptions(false, null));
            settings.Update(s => s with { CueSound = false }); // nothing is played in a test; it is counted all the same
            long now = 100_000;
            int Beeps(int? step, int milliseconds)
            {
                var before = sound.ApproachCount;
                for (var t = 0; t < milliseconds; t += 50, now += 50)
                {
                    sound.PlayApproach(step, now); // asked at every refresh of the screen
                }

                return sound.ApproachCount - before;
            }

            Assert.Equal(0, Beeps(null, 3000));
            var far = Beeps(0, 6000);
            var near = Beeps(StartTone.Inside - 1, 6000);
            Assert.InRange(far, 9, 11); // every 600 ms
            Assert.InRange(near, 19, 21); // every 300 ms
            Assert.Equal(0, Beeps(null, 1000));
            Assert.Equal(1, Beeps(3, 50)); // heard at once when it comes back
            now += 200;
            Assert.Equal(1, Beeps(4, 50)); // and a new step does not wait for the old one's time
            Assert.Equal(0, sound.ReleaseCount);
            sound.PlayRelease(clear: true);
            Assert.Equal(1, sound.ReleaseCount);
            sound.PlayArmed();
            Assert.Equal(1, sound.ArmedCount);
        }
        finally
        {
            File.Delete(path);
        }
    }

    [Fact]
    public void Let_go_is_longer_and_louder_than_release_now_and_armed_again_sounds_like_nothing_else()
    {
        var release = CueSound.Wave([(660, 0.09), (0, 0.03), (990, 0.20)]);
        var letGo = CueSound.Wave(CueSound.LetGoNotes, CueSound.EndLevel, CueSound.Bright);
        Assert.True(letGo.Length > release.Length);
        Assert.Equal([660.0, 990.0], CueSound.LetGoNotes.Where(n => n.Hz > 0).Select(n => n.Hz)); // the same two rising notes
        Assert.Equal(3, CueSound.ArmedNotes.Count(n => n.Hz > 0));
        Assert.DoesNotContain(CueSound.ArmedNotes, n => n.Hz is 660 or 990 or 1047 or 1568 or 233);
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

    /// <summary>The app's own clock, in real time: a run's last 5.4 s, then its end.</summary>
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
            beep.Watch(() => Volatile.Read(ref running) ? TimeSpan.FromSeconds(Math.Max(0, 5.4 - clock.Elapsed.TotalSeconds)) : null);
            while (clock.Elapsed < TimeSpan.FromSeconds(5.45))
            {
                if (sound.CountCount != last)
                {
                    last = sound.CountCount;
                    beeps.Add(clock.Elapsed.TotalSeconds);
                }

                Thread.Sleep(2);
            }

            Assert.Equal(5, beeps.Count);
            for (var i = 0; i < 5; i++)
            {
                Assert.InRange(beeps[i], 0.4 + i, 0.75 + i); // 5 s before the end and on, as late as a busy test machine may make it
            }

            Volatile.Write(ref running, false);
            var call = Stopwatch.StartNew();
            beep.RunEnded(planned: true);
            Assert.True(call.Elapsed < TimeSpan.FromMilliseconds(20), $"the end waited {call.Elapsed.TotalMilliseconds:0.0} ms for the sound");
            SpinWait.SpinUntil(() => sound.EndCount == 1, TimeSpan.FromSeconds(5));
            Assert.Equal((5, 1, 0), (sound.CountCount, sound.EndCount, sound.StoppedCount));
            Thread.Sleep(200);
            Assert.Equal(5, sound.CountCount); // and nothing after the end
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
