using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>The battery judged by its calm voltage (the owner's order F31), and what it would have said on flights 11, 12 and 13.</summary>
public sealed class BatteryWatchTests(ITestOutputHelper output)
{
    private static readonly Devices.BalanceRules Rules = UnicycleProfile.Instance.Balance!;

    private sealed class Bench
    {
        public FakeTimeProvider Time { get; } = new();
        public BatteryWatch Watch { get; }
        public Bench() => Watch = new BatteryWatch(Rules, Time);

        public void Lines(double volts, double seconds, int drive = 0, int swing = 0)
        {
            for (var i = 0; i < seconds * 5; i++)
            {
                Time.Advance(TimeSpan.FromMilliseconds(200));
                Watch.OnLine(Time.GetTimestamp(), volts, i % 2 * swing, 0, drive);
            }
        }
    }

    [Fact]
    public void The_steps_end_shortly_before_the_robots_own_stop() => Assert.Equal([23.0, 22.7, 22.4], new Bench().Watch.Steps);

    [Fact]
    public void Dips_under_load_warn_of_nothing_and_are_counted()
    {
        var b = new Bench();
        b.Lines(23.8, 10);
        for (var i = 0; i < 20; i++)
        {
            b.Lines(21.9, 0.4, drive: 30, swing: 40);
            b.Lines(23.8, 2);
        }

        Assert.Equal((23.8, 21.9, 0, 20L), (b.Watch.State.Calm, b.Watch.State.UnderLoad, b.Watch.State.Step, b.Watch.State.Dips));
        Assert.Equal((21.9, 0.4), (b.Watch.State.LastDip!.Lowest, Math.Round(b.Watch.State.LastDip.Lasted.TotalSeconds, 1)));
    }

    [Fact]
    public void Each_step_is_due_once_also_when_the_voltage_hovers_or_the_link_drops()
    {
        var b = new Bench();
        b.Lines(23.1, 10);
        Assert.Equal(0, b.Watch.State.Step);
        foreach (var volts in new[] { 22.95, 23.05, 22.95, 23.2, 22.9 }) // it hovers, and rests between two runs
        {
            b.Lines(volts, 12);
            Assert.Equal(1, b.Watch.State.Step);
        }

        b.Watch.OnLinkReset();
        Assert.Equal((null, 1), (b.Watch.State.Calm, b.Watch.State.Step));
        b.Lines(22.65, 12);
        Assert.Equal((2, false), (b.Watch.State.Step, b.Watch.State.AlmostEmpty));
        b.Lines(22.35, 12);
        Assert.Equal((3, true), (b.Watch.State.Step, b.Watch.State.AlmostEmpty));
        b.Lines(24.9, 12); // another battery
        Assert.Equal(0, b.Watch.State.Step);
    }

    [Fact]
    public void Below_the_robots_own_stop_for_two_seconds_is_the_last_step_whatever_the_load()
    {
        var b = new Bench();
        b.Lines(23.4, 10);
        b.Lines(22.1, 1.6, drive: 30, swing: 40);
        Assert.Equal(0, b.Watch.State.Step);
        b.Lines(22.1, 0.8, drive: 30, swing: 40);
        Assert.True(b.Watch.State.AlmostEmpty); // the robot stops itself after 5 s
    }

    [Fact]
    public void Usb_alone_is_no_empty_battery()
    {
        var b = new Bench();
        b.Lines(4.9, 12);
        Assert.Equal(0, b.Watch.State.Step);
    }

    /// <summary>
    /// Before: the words "Battery low." (from the recording) and the warning tone, which the health panel played each time a reading fell below 23.0 V. After: the
    /// words at each step, and the tone with the last step.
    /// </summary>
    [Theory]
    [InlineData("flight 11", 6, 100, 1, "2026-12-30-b")]
    [InlineData("flight 12", 3, 10, 0, "2026-12-31-a", "2026-12-31-b")]
    [InlineData("flight 13", 14, 100, 1, "2027-01-01-a", "2027-01-01-b")]
    public void The_flights_replayed(string flight, int wordsBefore, int tonesBefore, int warnings, params string[] sessions)
    {
        var b = new Bench();
        var (words, tones, step, low, before, dips) = (0, 0, 0, false, 0.0, 0L);
        var steps = new List<string>();
        foreach (var session in sessions)
        {
            b.Watch.OnLinkReset();
            before = 0;
            foreach (var line in RecordingReader.Read(Path.Combine(TestVectors.RepoRoot(), "docs", "research", "data-pack", "incoming", session, "recording.jsonl.gz"),
                new HashSet<string> { "rx", "fd", "tx", "ack", "bb" }))
            {
                if (line.Kind == "voice" && line.Text("text") == "Battery low.")
                {
                    words++;
                }

                if (line.Kind != "s" || line.Number("battery") is not { } volts)
                {
                    continue;
                }

                b.Time.Advance(TimeSpan.FromSeconds(Math.Max(0, line.T - before)));
                before = line.T;
                b.Watch.OnLine(b.Time.GetTimestamp(), volts, (int)line.Number("fly_a")!, (int)line.Number("fly_b")!, (int)line.Number("drive")!);
                tones += volts is > 0 and < 23.0 && !low ? 1 : 0;
                low = volts is > 0 and < 23.0;
                if (b.Watch.State.Step > step)
                {
                    steps.Add(FormattableString.Invariant($"{session} {line.T:0} s: {b.Watch.State.Calm:0.00} V calm, {b.Watch.State.UnderLoad:0.00} under load"));
                }

                step = b.Watch.State.Step;
                dips = b.Watch.State.Dips;
            }
        }

        output.WriteLine($"{flight}: before {words} words and {tones} tones; after {steps.Count} ({string.Join("; ", steps)}); {dips} dips written down");
        Assert.Equal(wordsBefore, words);
        Assert.True(tones >= tonesBefore);
        Assert.Equal(warnings, steps.Count); // the goal: at most 2 a flight
        Assert.True(dips > 0);
    }
}
