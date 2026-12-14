using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Keys, pad and stick before they reach the safety controller: no chatter, one direction for a diagonal, a pause
/// before the opposite direction, and a sentence when a press does nothing. Shaping only delays or leaves out.
/// </summary>
public sealed class InputShapingTests
{
    private static readonly DriveIntent Ahead = new(1, 0);
    private static readonly DriveIntent Back = new(-1, 0);
    private static readonly DriveIntent AheadLeft = new(1, 1);

    // ---- the stick ----------------------------------------------------------------------------------

    [Theory]
    [InlineData(0.0, 0)]
    [InlineData(0.59, 0)]
    [InlineData(0.61, 1)]
    [InlineData(1.0, 1)]
    [InlineData(-0.61, -1)]
    [InlineData(double.NaN, 0)]
    public void An_axis_switches_on_beyond_its_threshold(double value, int expected) =>
        Assert.Equal(expected, new AxisLatch().Update(value));

    [Fact]
    public void An_axis_held_near_the_threshold_does_not_chatter()
    {
        var latch = new AxisLatch();
        Assert.Equal(1, latch.Update(0.65));
        foreach (var jitter in new[] { 0.58, 0.62, 0.55, 0.45, 0.61, 0.41 })
        {
            Assert.Equal(1, latch.Update(jitter)); // stays on down to 0.4
        }

        Assert.Equal(0, latch.Update(0.39));
        foreach (var jitter in new[] { 0.45, 0.55, 0.59 })
        {
            Assert.Equal(0, latch.Update(jitter)); // and stays off up to 0.6
        }

        Assert.Equal(1, latch.Update(0.7));
        Assert.Equal(-1, latch.Update(-0.7)); // straight across still follows the stick; the pause is the shaper's
    }

    [Fact]
    public void A_stick_gives_the_same_direction_for_the_same_position()
    {
        var stick = new StickShaper();
        Assert.Equal(DriveIntent.None, stick.Update(0.1, 0.2)); // dead zone
        Assert.Equal(Ahead, stick.Update(0, 1));
        Assert.Equal(new DriveIntent(1, -1), stick.Update(0.7, 0.7)); // forward and right
        Assert.Equal(new DriveIntent(1, -1), stick.Update(0.45, 0.45)); // held by the hysteresis
        Assert.Equal(DriveIntent.None, stick.Update(0.1, 0.1));
        Assert.Equal(DriveIntent.None, stick.Update(0.45, 0.45)); // not from rest
        Assert.Equal(new DriveIntent(0, 1), stick.Update(-1, 0)); // left is a positive turn
        Assert.Equal(DriveIntent.None, stick.Update(double.NaN, 1));
    }

    [Fact]
    public void Inside_the_dead_zone_a_stick_is_released_whatever_it_was()
    {
        var stick = new StickShaper();
        Assert.Equal(Ahead, stick.Update(0, 0.9));
        Assert.Equal(DriveIntent.None, stick.Update(0, StickShaper.DeadZone - 0.01));
        Assert.True(StickShaper.DeadZone < AxisLatch.Off && AxisLatch.Off < AxisLatch.On);
    }

    // ---- press, release, diagonal, reversal -------------------------------------------------------------

    [Fact]
    public void A_press_counts_once_it_was_held_for_a_moment_and_a_release_at_once()
    {
        var time = new FakeTimeProvider();
        var shaper = new IntentShaper(time);
        Assert.Equal(DriveIntent.None, shaper.Update(Ahead));
        time.Advance(TimeSpan.FromMilliseconds(25));
        Assert.Equal(DriveIntent.None, shaper.Update(Ahead));
        time.Advance(TimeSpan.FromMilliseconds(25));
        Assert.Equal(Ahead, shaper.Update(Ahead)); // 50 ms: two polls
        time.Advance(TimeSpan.FromSeconds(5));
        Assert.Equal(Ahead, shaper.Update(Ahead)); // held: one press, however long
        Assert.Equal(DriveIntent.None, shaper.Update(DriveIntent.None)); // at once
    }

    [Fact]
    public void A_tap_shorter_than_the_settle_time_moves_nothing()
    {
        var time = new FakeTimeProvider();
        var shaper = new IntentShaper(time);
        shaper.Update(Ahead);
        time.Advance(TimeSpan.FromMilliseconds(25));
        Assert.Equal(DriveIntent.None, shaper.Update(DriveIntent.None));
        time.Advance(TimeSpan.FromSeconds(1));
        Assert.Equal(DriveIntent.None, shaper.Update(DriveIntent.None));
    }

    /// <summary>The two keys of a diagonal arrive a poll apart: the first frame must not be the straight direction.</summary>
    [Fact]
    public void A_diagonal_arrives_as_one_direction()
    {
        var time = new FakeTimeProvider();
        var shaper = new IntentShaper(time);
        var seen = new List<DriveIntent> { shaper.Update(Ahead) };
        time.Advance(TimeSpan.FromMilliseconds(25));
        seen.Add(shaper.Update(AheadLeft)); // the second key, 25 ms later
        time.Advance(TimeSpan.FromMilliseconds(25));
        seen.Add(shaper.Update(AheadLeft));
        time.Advance(TimeSpan.FromMilliseconds(25));
        seen.Add(shaper.Update(AheadLeft));
        Assert.DoesNotContain(new DriveIntent(0, 1), seen);
        Assert.Equal(AheadLeft, seen[^1]);

        // Each axis on its own: letting go of the turn keeps the drive, at once.
        Assert.Equal(Ahead, shaper.Update(Ahead));
    }

    [Fact]
    public void The_opposite_direction_waits_for_a_pause_and_passes_through_released()
    {
        var time = new FakeTimeProvider();
        var shaper = new IntentShaper(time);
        shaper.Update(Ahead);
        time.Advance(TimeSpan.FromMilliseconds(100));
        Assert.Equal(Ahead, shaper.Update(Ahead));

        Assert.Equal(DriveIntent.None, shaper.Update(Back)); // released at once
        Assert.True(shaper.Reversing);
        time.Advance(TimeSpan.FromMilliseconds(100));
        Assert.Equal(DriveIntent.None, shaper.Update(Back));
        Assert.True(shaper.Reversing);
        time.Advance(TimeSpan.FromMilliseconds(60));
        Assert.Equal(Back, shaper.Update(Back)); // 160 ms after forward was let go
        Assert.False(shaper.Reversing);

        // The same direction again needs no pause, only the settle time.
        shaper.Update(DriveIntent.None);
        time.Advance(TimeSpan.FromMilliseconds(10));
        shaper.Update(Back);
        time.Advance(TimeSpan.FromMilliseconds(45));
        Assert.Equal(Back, shaper.Update(Back));
    }

    [Fact]
    public void Reset_releases_everything_at_once()
    {
        var time = new FakeTimeProvider();
        var shaper = new IntentShaper(time);
        shaper.Update(AheadLeft);
        time.Advance(TimeSpan.FromMilliseconds(50));
        Assert.Equal(AheadLeft, shaper.Update(AheadLeft));
        shaper.Reset();
        Assert.Equal(DriveIntent.None, shaper.Shaped);
        Assert.Equal(DriveIntent.None, shaper.Update(AheadLeft)); // a new press settles again
    }

    /// <summary>Whatever the keys do, the shaped direction is never one that is not pressed at that moment.</summary>
    [Fact]
    public void Shaping_never_adds_a_movement()
    {
        var time = new FakeTimeProvider();
        var shaper = new IntentShaper(time);
        var random = new Random(20261213);
        for (var i = 0; i < 20_000; i++)
        {
            var raw = new DriveIntent(random.Next(-1, 2), random.Next(-1, 2));
            if (random.Next(4) > 0 && i > 0)
            {
                raw = shaper.Shaped.IsNeutral && random.Next(2) == 0 ? raw : Last(raw, random, shaper);
            }

            var shaped = shaper.Update(raw);
            Assert.True(shaped.Drive == 0 || shaped.Drive == raw.Drive, $"step {i}: {raw} gave {shaped}");
            Assert.True(shaped.Turn == 0 || shaped.Turn == raw.Turn, $"step {i}: {raw} gave {shaped}");
            time.Advance(TimeSpan.FromMilliseconds(random.Next(1, 60)));
        }

        static DriveIntent Last(DriveIntent raw, Random random, IntentShaper shaper) =>
            random.Next(3) == 0 ? raw : new DriveIntent(raw.Drive, shaper.Shaped.Turn);
    }

    // ---- why a press does nothing -------------------------------------------------------------------------

    [Fact]
    public void A_pressed_direction_that_does_nothing_gets_a_reason()
    {
        var uni = UnicycleProfile.Instance;
        var connected = new SafetyStatus { IsConnected = true, Profile = uni };
        var armed = connected with { IsArmed = true };
        var running = armed with { IsRunning = true, RunElapsed = TimeSpan.FromSeconds(5) };

        Assert.Null(InputFeedback.WhyIgnored(running, DriveIntent.None, opposite: false, reversing: false, onDrivePage: true));
        Assert.Null(InputFeedback.WhyIgnored(running, Ahead, false, false, onDrivePage: true)); // on its way
        Assert.Null(InputFeedback.WhyIgnored(connected, Ahead, false, false, onDrivePage: false)); // other pages: arrows are not directions

        Assert.StartsWith("Not connected", InputFeedback.WhyIgnored(new SafetyStatus { Profile = uni }, Ahead, false, false, true), StringComparison.Ordinal);
        Assert.StartsWith("Not armed", InputFeedback.WhyIgnored(connected, Ahead, false, false, true), StringComparison.Ordinal);
        Assert.StartsWith("Not started", InputFeedback.WhyIgnored(armed, Ahead, false, false, true), StringComparison.Ordinal);
        Assert.StartsWith("Directions wait 1.5 s", InputFeedback.WhyIgnored(running with { RunElapsed = TimeSpan.FromSeconds(0.5) }, Ahead, false, false, true), StringComparison.Ordinal);
        Assert.StartsWith("Opposite directions", InputFeedback.WhyIgnored(running, DriveIntent.None, opposite: true, false, true), StringComparison.Ordinal);
        Assert.StartsWith("Input stopped when the window lost focus", InputFeedback.WhyIgnored(running with { FocusLost = true }, Ahead, false, false, true), StringComparison.Ordinal);
        Assert.StartsWith("Let go of every direction", InputFeedback.WhyIgnored(running with { InputLocked = true }, Ahead, false, false, true), StringComparison.Ordinal);
        Assert.Equal("Turning paused: the wheels are fast.", InputFeedback.WhyIgnored(running with { PauseNote = "Turning paused: the wheels are fast." }, Ahead, false, false, true));
        Assert.StartsWith("Changing direction", InputFeedback.WhyIgnored(running, Back, false, reversing: true, true), StringComparison.Ordinal);

        // A robot without a start (the bike) drives as soon as it is armed.
        var bike = new SafetyStatus { IsConnected = true, IsArmed = true, Profile = BalanceBikeProfile.Instance };
        Assert.Null(InputFeedback.WhyIgnored(bike, Ahead, false, false, true));
    }

    [Theory]
    [InlineData(0.24, "0.2 s ago")]
    [InlineData(9.94, "9.9 s ago")]
    [InlineData(14.4, "14 s ago")]
    [InlineData(200, "3 min ago")]
    [InlineData(-1, "now")]
    public void The_age_of_the_last_accepted_frame_is_short_to_read(double seconds, string expected)
    {
        var before = System.Globalization.CultureInfo.CurrentCulture;
        try
        {
            System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
            Assert.Equal(expected, InputFeedback.Ago(TimeSpan.FromSeconds(seconds)));
        }
        finally
        {
            System.Globalization.CultureInfo.CurrentCulture = before;
        }
    }

    /// <summary>The run time and the last accepted frame reach the status, so the page can show them.</summary>
    [Fact]
    public void The_status_says_how_long_the_run_has_lasted_and_when_a_frame_was_last_accepted()
    {
        using var rig = new UniRig();
        Assert.Null(rig.Safety.Status.RunElapsed);
        rig.StartRun();
        var started = rig.Safety.Status;
        Assert.True(started.IsRunning);
        Assert.NotNull(started.LastAccepted);
        rig.Idle(2000);
        var later = rig.Safety.Status;
        Assert.InRange(later.RunElapsed!.Value.TotalSeconds, 1.9, 2.6);
        Assert.Equal(later.RunLimit.TotalSeconds, (later.RunElapsed.Value + later.RunRemaining!.Value).TotalSeconds, 1);
        Assert.True(later.LastAccepted >= started.LastAccepted);
    }
}
