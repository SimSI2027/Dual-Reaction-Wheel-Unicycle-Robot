using BalanceControl.Core.Recording;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>What the wheel drawing is fed: how far each wheel turned and how hard its motor pushes, from the data alone.</summary>
public sealed class WheelMotionTests
{
    private const double A = RunTrack.ReactionTurnsPerUnit;
    private const double D = RunTrack.DriveTurnsPerUnit;

    [Fact]
    public void Status_lines_add_up_to_each_wheels_way_at_its_real_speed()
    {
        var time = new FakeTimeProvider();
        var motion = new WheelMotion(time);
        Assert.Null(motion.Now);
        for (var i = 0; i < 6; i++)
        {
            motion.Feed(Line(3, -2, 12, pitch: 1.5));
            time.Advance(TimeSpan.FromMilliseconds(200));
        }

        var now = motion.Now!;
        Assert.False(now.Fast);
        Assert.False(now.Commanded);
        Assert.Equal(new PerWheel(3, -2, 12), now.Speed);
        Assert.Equal(1.5, now.Pitch);
        Assert.Equal(0.2, now.Interval, 2);

        // Five gaps of 0.2 s lie between six lines: one second at each wheel's speed.
        Assert.Equal(3 * A, now.Turns.A, 6);
        Assert.Equal(-2 * A, now.Turns.B, 6);
        Assert.Equal(12 * D, now.Turns.Drive, 6);
        Assert.Equal(0.2, motion.Since(now), 6);
    }

    [Fact]
    public void A_picture_goes_on_at_the_last_speed_for_a_while_and_then_has_nothing()
    {
        var time = new FakeTimeProvider();
        var motion = new WheelMotion(time);
        motion.Feed(Line(10, 10, 0));
        time.Advance(TimeSpan.FromMilliseconds(200));
        motion.Feed(Line(10, 10, 0));
        var now = motion.Now!;
        Assert.Equal(now.Turns.A + (10 * A * 0.1), now.TurnsAfter(0.1).A, 9);
        Assert.Equal(now.TurnsAfter(now.Hold), now.TurnsAfter(30)); // no further than the data reaches
        Assert.Equal(new PerWheel(10, 10, 0), now.SpeedAfter(now.Hold));
        Assert.Equal(default, now.SpeedAfter(now.Hold + 0.01));
        Assert.InRange(now.Hold, 0.4, 0.6);
    }

    [Fact]
    public void The_fast_data_gives_the_small_corrections_and_the_motors_commands()
    {
        var time = new FakeTimeProvider();
        var motion = new WheelMotion(time);
        for (var i = 0; i < 50; i++)
        {
            motion.Feed(Frame(flyA: 0.25, flyB: -0.5, drive: 0.25, pwmA: 1750, pwmB: -350, pwmC: 3000, pitch: 0.37));
            time.Advance(TimeSpan.FromMilliseconds(20));
        }

        var now = motion.Now!;
        Assert.True(now.Fast);
        Assert.True(now.Commanded);
        Assert.Equal(0.02, now.Interval, 6);
        Assert.Equal(0.37, now.Pitch);
        Assert.Equal(new PerWheel(0.25, -0.5, 0.25), now.Speed); // a quarter of a unit: a status line would say 0
        Assert.Equal(0.25 * A, now.Turns.A, 6); // one second of fifty frames
        Assert.Equal(-0.5 * A, now.Turns.B, 6);
        Assert.Equal(0.25 * D, now.Turns.Drive, 6);
        Assert.Equal(0.5, now.Push.A, 6);
        Assert.Equal(-0.1, now.Push.B, 6);
        Assert.Equal(-0.5, now.Push.Drive, 6); // a positive drive command makes the reading fall: it pushes backward
        Assert.InRange(now.Hold, 0.09, 0.11);
    }

    [Fact]
    public void A_lost_frame_counts_at_the_speed_of_the_frame_after_it()
    {
        var motion = new WheelMotion(new FakeTimeProvider());
        motion.Feed(Frame(flyA: 4) with { Lost = 2 });
        Assert.Equal(4 * A * 0.06, motion.Now!.Turns.A, 9);
    }

    [Fact]
    public void While_the_fast_data_runs_the_status_lines_add_nothing_and_afterwards_they_do_again()
    {
        var time = new FakeTimeProvider();
        var motion = new WheelMotion(time);
        motion.Feed(Frame(flyA: 2.5));
        var withFrames = motion.Now!;
        time.Advance(TimeSpan.FromMilliseconds(10));
        motion.Feed(Line(3, 0, 0));
        Assert.Same(withFrames, motion.Now);

        time.Advance(WheelMotion.FastDataFor);
        motion.Feed(Line(3, 0, 0));
        var first = motion.Now!;
        Assert.False(first.Fast);
        Assert.Equal(withFrames.Turns, first.Turns); // nothing is known of the pause
        Assert.Equal(default, first.Push);
        time.Advance(TimeSpan.FromMilliseconds(200));
        motion.Feed(Line(3, 0, 0));
        Assert.Equal(first.Turns.A + (3 * A * 0.2), motion.Now!.Turns.A, 9);
    }

    [Fact]
    public void Without_commands_the_push_is_how_fast_the_speed_changes()
    {
        var time = new FakeTimeProvider();
        var motion = new WheelMotion(time);
        for (var i = 0; i <= 10; i++)
        {
            motion.Feed(Line(i * 8, -i * 8, i)); // 40 units a second, and 5 for the drive wheel
            time.Advance(TimeSpan.FromMilliseconds(200));
        }

        var rising = motion.Now!.Push;
        Assert.InRange(rising.A, 0.15, 40 / WheelMotion.FullPush);
        Assert.Equal(-rising.A, rising.B, 9);
        Assert.InRange(rising.Drive, 0.05, 5 / WheelMotion.DriveFullPush);

        for (var i = 0; i < 20; i++)
        {
            motion.Feed(Line(80, -80, 10)); // a steady speed needs no push
            time.Advance(TimeSpan.FromMilliseconds(200));
        }

        Assert.InRange(Math.Abs(motion.Now!.Push.A), 0, 0.01);
    }

    [Fact]
    public void A_long_pause_adds_no_way_and_a_new_connection_starts_again()
    {
        var time = new FakeTimeProvider();
        var motion = new WheelMotion(time);
        motion.Feed(Line(50, 50, 10));
        time.Advance(TimeSpan.FromSeconds(5));
        motion.Feed(Line(50, 50, 10));
        Assert.Equal(default, motion.Now!.Turns);

        motion.Forget();
        Assert.Null(motion.Now);
    }

    [Fact]
    public void A_robot_without_two_reaction_wheels_feeds_nothing()
    {
        var motion = new WheelMotion(new FakeTimeProvider());
        motion.Feed(new FastPacket(1.0, 3, 4));
        motion.Feed(new SlowPacket("K", "1", 1));
        Assert.Null(motion.Now);
    }

    [Fact]
    public void A_drawn_wheel_follows_the_data_evenly_and_never_turns_back_or_runs_ahead()
    {
        var glide = new WheelGlide();
        double target = 0, last = 0;
        for (var picture = 0; picture < 240; picture++)
        {
            // The data comes five times a second, the pictures sixty times: the wheel is where the last line had it plus what it went on by.
            target = 3.0 * (picture / 60.0);
            glide.Follow(target, 3, 1 / 60.0, 0.15);
            Assert.True(glide.Turns >= last);
            Assert.True(glide.Turns <= target);
            last = glide.Turns;
        }

        Assert.Equal(3.0, glide.Rate, 2); // as fast as the wheel itself
        Assert.Equal(3.0, glide.Speed, 2);
        Assert.True(glide.Moving);

        for (var picture = 0; picture < 240; picture++)
        {
            glide.Follow(target, 0, 1 / 60.0, 0.15); // the data stands: so does the wheel, where the data left it
        }

        Assert.Equal(target, glide.Turns, 2);
        Assert.False(glide.Moving);

        glide.Jump(7, 0);
        Assert.Equal((7, 0, false), (glide.Turns, glide.Rate, glide.Moving));
    }

    private static FastPacket Line(int a, int b, int drive, double pitch = 0) => new(0, drive, a) { Pitch = pitch, WheelB = b };

    private static FastDataFrame Frame(double flyA = 0, double flyB = 0, double drive = 0, int pwmA = 0, int pwmB = 0, int pwmC = 0, double pitch = 0) =>
        new(4, 0, 0, pitch, 0, flyA, flyB, drive, pwmA, pwmB, pwmC);
}
