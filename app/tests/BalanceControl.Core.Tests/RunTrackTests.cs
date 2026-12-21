using System.Text;
using BalanceControl.Core.Recording;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>A recording as numbers over time: what the Robot page's replay draws. The runs are the real ones of the data pack.</summary>
public sealed class RunTrackTests
{
    private static readonly string Pack = Path.Combine(TestVectors.RepoRoot(), "docs", "research", "data-pack", "incoming");
    private static readonly string LongRun = Path.Combine(Pack, "2026-12-20-h", "runs", "2026-12-20-h-01.csv.gz");

    private static RunTrack Of(string text) => RunTrack.Read(new MemoryStream(Encoding.UTF8.GetBytes(text)));

    [Fact]
    public void The_120_s_run_of_20_December_is_read_whole()
    {
        var track = RunTrack.Read(LongRun);
        Assert.InRange(track.RowsPerSecond, 195, 205);
        var run = track.Runs.MaxBy(r => r.Seconds)!;
        Assert.InRange(run.Seconds, 115, 121);
        Assert.NotNull(track.Heading);

        // While it stands it leans less than the app's limit, and the wheels turn.
        var middle = track.At((run.Start + run.End) / 2);
        Assert.InRange(Math.Abs(middle.Axes.Roll.Lean!.Value), 0, 8);
        Assert.InRange(Math.Abs(middle.Axes.Pitch.Lean!.Value), 0, 8);
        Assert.Equal(middle.WheelA - middle.WheelB, middle.Axes.Roll.Speed!.Value, 9);
        Assert.Equal(middle.WheelA + middle.WheelB, middle.Axes.Yaw.Speed!.Value, 9);
        Assert.Null(middle.Axes.Yaw.Lean); // a heading is no lean
    }

    /// <summary>Real speed: a second later the wheel has turned as far as its speed says, whatever the pace of the pictures.</summary>
    [Fact]
    public void A_wheel_turns_as_far_as_its_speed_says()
    {
        var text = new StringBuilder("t,roll,pitch,yaw,gyro_roll,gyro_pitch,gyro_yaw,fly_a,fly_b,drive,pwm_a,pwm_b,pwm_c\n");
        for (var i = 0; i <= 400; i++)
        {
            text.AppendLine(FormattableString.Invariant($"{i * 0.005:0.000},3.8,1.0,0,0,0,0,40.96,-20.48,31.17,1,1,1"));
        }

        var track = Of(text.ToString());
        var (one, two) = (track.At(0.5), track.At(1.5));
        Assert.Equal(40, two.Turns.A - one.Turns.A, 6); // 40.96 units: 20 x 200 x 40.96 counts a second, 4096 a turn
        Assert.Equal(-20, two.Turns.B - one.Turns.B, 6);
        Assert.Equal(2, two.Turns.Drive - one.Turns.Drive, 6); // 31.17 counts in 5 ms, 3117 a turn
        Assert.Equal((40, -20, 2), (Math.Round(one.Rates.A, 6), Math.Round(one.Rates.B, 6), Math.Round(one.Rates.Drive, 6)));
        Assert.Equal(0, one.Axes.Roll.Push!.Value, 6); // nothing changes: nothing pushes
    }

    [Fact]
    public void Between_two_readings_it_goes_straight_and_outside_it_stays()
    {
        var track = Of("t,roll,pitch,yaw,fly_a,fly_b,drive\n0,5,1,170,0,0,0\n0.2,7,1,-170,10,0,0\n0.4,7,1,-150,10,0,0\n");
        Assert.Equal(1, track.At(0.1).Axes.Roll.Lean!.Value - track.At(0).Axes.Roll.Lean!.Value, 9);
        Assert.Equal(5, track.At(0.1).WheelA, 9);
        Assert.Equal(20, track.At(0.2).Heading!.Value, 9); // past 180 it goes on
        Assert.Equal(40, track.At(9).Heading!.Value, 9);
        Assert.Equal(0.4, track.At(9).T, 9);
        Assert.Equal(0, track.At(-3).T, 9);
        Assert.Equal(25, track.At(0.4).Axes.Roll.Push!.Value, 6); // 10 in 0.4 s
    }

    /// <summary>Both kinds of session file, over Bluetooth and over USB, of the same run: the same leans, less often.</summary>
    [Fact]
    public void The_sessions_of_the_app_and_of_the_toolkit_show_the_same_run()
    {
        var app = RunTrack.Read(Path.Combine(Pack, "2026-12-20-d", "recording.jsonl.gz"));
        var usb = RunTrack.Read(Path.Combine(Pack, "2026-12-20-d", "usb.jsonl.gz"));
        Assert.InRange(app.RowsPerSecond, 3, 6);
        Assert.InRange(usb.RowsPerSecond, 150, 205);
        Assert.Null(app.Heading);
        Assert.NotNull(usb.Heading);
        var (a, b) = (app.Runs.MaxBy(r => r.Seconds)!, usb.Runs.MaxBy(r => r.Seconds)!);
        Assert.InRange(a.Seconds - b.Seconds, -1.5, 1.5);

        static double Mean(RunTrack track, TrackRun run, Func<TrackMoment, double> of) =>
            Enumerable.Range(1, 40).Average(i => of(track.At(run.Start + 2 + (i * (run.Seconds - 4) / 41))));
        Assert.Equal(Mean(app, a, m => m.Axes.Roll.Lean!.Value), Mean(usb, b, m => m.Axes.Roll.Lean!.Value), 0.5);
        Assert.Equal(Mean(app, a, m => m.Axes.Pitch.Lean!.Value), Mean(usb, b, m => m.Axes.Pitch.Lean!.Value), 0.5);
        Assert.Equal(Mean(app, a, m => Math.Abs(m.WheelA - m.WheelB)), Mean(usb, b, m => Math.Abs(m.WheelA - m.WheelB)), 8.0);
    }

    [Theory]
    [InlineData("a,b\n1,2\n", "no recording")]
    [InlineData("t,roll,pitch,fly_a,fly_b,drive\n", "no readings")]
    [InlineData("{\"k\":\"recording\",\"t\":0,\"format\":1,\"source\":\"app\",\"program\":\"x\",\"robot\":\"stm32-bike\",\"demo\":false,\"start_utc\":\"2026-12-16T12:00:00Z\"}\n", "another one")]
    [InlineData("{\"k\":\"recording\",\"t\":0,\"format\":1,\"source\":\"app\",\"program\":\"x\",\"robot\":\"dual-reaction-wheel-unicycle\",\"demo\":false,\"start_utc\":\"2026-12-16T12:00:00Z\"}\n", "no readings")]
    public void What_cannot_be_drawn_says_why(string text, string why) =>
        Assert.Contains(why, Assert.Throws<RecordingException>(() => Of(text)).Message, StringComparison.Ordinal);

    [Fact]
    public void The_clock_goes_on_at_its_pace_waits_and_stops_at_the_end()
    {
        var time = new FakeTimeProvider();
        var clock = new TrackClock(time);
        clock.Show(10, 14);
        Assert.Equal((10, false), (clock.Position, clock.IsPlaying));
        clock.Play();
        time.Advance(TimeSpan.FromSeconds(1));
        Assert.Equal(11, clock.Position, 6);
        clock.SetPace(0.1);
        time.Advance(TimeSpan.FromSeconds(1));
        Assert.Equal(11.1, clock.Position, 6);
        clock.Pause();
        time.Advance(TimeSpan.FromSeconds(5));
        Assert.Equal(11.1, clock.Position, 6);
        clock.Seek(99);
        Assert.Equal((14, true), (clock.Position, clock.IsOver));
        clock.SetPace(1);
        clock.Play(); // it was over: from the beginning
        Assert.Equal(10, clock.Position, 6);
        clock.Seek(12);
        time.Advance(TimeSpan.FromSeconds(1));
        Assert.Equal(13, clock.Position, 6);
        time.Advance(TimeSpan.FromSeconds(60));
        Assert.Equal((14, true), (clock.Position, clock.IsOver));
    }
}
