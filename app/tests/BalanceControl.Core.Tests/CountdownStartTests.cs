using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The start by itself, counted in: the same gates as without the count, only later. The zeros of the robot are 3.0 sideways
/// and 1.0 front to back.
/// </summary>
public sealed class CountdownStartTests
{
    private static (UniRig Rig, List<(DateTimeOffset Time, string Text)> Said) Counting()
    {
        var rig = new UniRig();
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.False(rig.Safety.SetCountdown(true)); // not without the start by itself
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetAutoStart(true));
        Assert.True(rig.Safety.SetCountdown(true));
        var said = new List<(DateTimeOffset, string)>();
        rig.Safety.CountdownCue += (_, e) => said.Add((rig.Time.GetUtcNow(), e.Text));
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(500);
        return (rig, said);
    }

    [Fact]
    public void It_counts_three_two_one_and_starts_on_go()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Idle(5000);
        Assert.Empty(said); // lying: silent
        rig.Upright(roll: 3.0, pitch: 1.0);
        rig.Idle(3000);
        Assert.Empty(rig.Frames);
        Assert.True(rig.Safety.Status.CountingDown);
        rig.Idle(1000);
        Assert.Equal(["Three.", "Two.", "One.", "Go!"], said.Select(s => s.Text).SkipWhile(t => t != "Three."));
        var start = Assert.Single(rig.Frames, f => f.Name == UniRig.Start);
        Assert.InRange((start.Time - said[^1].Time).TotalMilliseconds, -50, 50);
        Assert.InRange((said[^1].Time - said[^4].Time).TotalMilliseconds, 2400, 2500);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.CountingDown);
        rig.Idle(10000); // the limit ends the run; no second count, no second start
        Assert.Single(rig.Frames, f => f.Name == UniRig.Start);
        Assert.Equal("Go!", said[^1].Text);
    }

    [Fact]
    public void Leaving_the_window_ends_the_count_and_it_starts_again_from_three()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Upright(roll: 3.0, pitch: 1.0);
        rig.Idle(2600); // "two" was said
        Assert.Equal("Two.", said[^1].Text);
        rig.Upright(roll: 3.0, pitch: 3.5);
        rig.Idle(600);
        Assert.Equal("Wait.", said[^1].Text);
        Assert.False(rig.Safety.Status.CountingDown);
        Assert.Empty(rig.Frames);
        said.Clear();
        rig.Upright(roll: 3.0, pitch: 1.0);
        rig.Idle(3000);
        Assert.Empty(rig.Frames);
        rig.Idle(1000);
        Assert.Equal(["Three.", "Two.", "One.", "Go!"], said.Select(s => s.Text));
        Assert.Single(rig.Frames, f => f.Name == UniRig.Start);
    }

    /// <summary>The window is the app's own: what the start by itself refuses, the count refuses.</summary>
    [Fact]
    public void Outside_the_window_it_says_which_way_and_never_counts()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Upright(roll: 3.0, pitch: 4.0);
        rig.Idle(10000);
        Assert.Contains(said, s => s.Text == "A little further back.");
        Assert.DoesNotContain(said, s => s.Text == "Three.");
        Assert.Empty(rig.Frames);
        Assert.All(said.Zip(said.Skip(1)), p => Assert.True((p.Second.Time - p.First.Time).TotalSeconds >= 1.9)); // no chatter
    }

    [Fact]
    public void Stop_silence_and_the_links_end_stop_the_count()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Upright(roll: 3.0, pitch: 1.0);
        rig.Idle(2600);
        Assert.True(rig.Safety.Status.CountingDown);
        rig.Safety.EmergencyStop("test");
        rig.Idle(5000);
        Assert.False(rig.Safety.Status.CountingDown);
        Assert.DoesNotContain(UniRig.Start, rig.Names);
        Assert.DoesNotContain(said, s => s.Text == "Go!");
        rig.Link.Drop();
        rig.Advance(3000);
        Assert.False(rig.Safety.Status.Countdown);
    }

    [Fact]
    public void It_goes_off_with_the_start_by_itself()
    {
        var (rig, _) = Counting();
        using var __ = rig;
        Assert.True(rig.Safety.SetAutoStart(false));
        Assert.False(rig.Safety.Status.Countdown);
        Assert.True(rig.Safety.SetAutoStart(true));
        Assert.False(rig.Safety.Status.Countdown); // asked for again each time
    }

    [Theory]
    [InlineData(0.5, 3.0, "A little further back.")]
    [InlineData(0.5, -3.0, "A little further forward.")]
    [InlineData(3.0, 0.5, "A little to the right.")] // plus leans to the left
    [InlineData(-3.0, 0.5, "A little to the left.")]
    [InlineData(1.0, -1.0, "Hold it still there.")]
    public void It_names_the_side_that_is_further_off(double roll, double pitch, string expected) =>
        Assert.Equal(expected, CountdownStart.Hint(roll, pitch, 2.0));
}
