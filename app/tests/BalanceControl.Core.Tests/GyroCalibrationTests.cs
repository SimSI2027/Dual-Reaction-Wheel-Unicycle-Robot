using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>The sums and the words of the calibration at a wall, by themselves: a robot's direction, made up frame by frame at 25 a second.</summary>
public sealed class GyroCalibrationTests
{
    private const double Misses = 0.014;

    private sealed class Wall(GyroScale inForce = default)
    {
        private readonly Random _hand = new(5);
        private int _tick = 4000;

        public GyroCalibration Gyro { get; } = new(inForce, 3, 1);

        public List<string> Said { get; } = [];

        public double Heading { get; set; } = 512.3;

        public double Creep { get; init; } = 0.02;

        public double Shakes { get; init; } = 0.03;

        /// <summary>So long, turning so fast in truth, with a gyro that misses so much of it.</summary>
        public void Pass(double seconds, double rate = 0, double misses = Misses, double roll = 3, double pitch = 1)
        {
            var told = 1 + ((rate >= 0 ? inForce.Left : inForce.Right) / 4000.0);
            for (var i = 0; i < (int)Math.Round(seconds * 25); i++)
            {
                _tick += 8;
                Heading += ((rate * (1 - misses) * told) + Creep) * 0.04;
                var shown = Math.Round(Heading + ((_hand.NextDouble() - 0.5) * 2 * Shakes), 2);
                if (Gyro.Take(new FastDataFrame(8, 0, roll, pitch, 0, 0, 0, 0, 0, 0, 0) { Tick = _tick, Heading = shown }) is { } say)
                {
                    Said.Add(say);
                }
            }
        }

        public void Turns(double turns, double seconds = 15, double misses = Misses) => Pass(seconds, turns * 360 / seconds, misses);
    }

    [Fact]
    public void It_finds_what_the_gyro_misses_through_the_creep_and_the_hands()
    {
        var wall = new Wall();
        wall.Pass(3);
        wall.Turns(3);
        wall.Pass(3);
        wall.Turns(-3, 20);
        wall.Pass(3);
        Assert.Equal([GyroCalibration.ToTheLeft, GyroCalibration.ToTheRight, "Done. The gyro reads 1.4 per cent too little."], wall.Said);
        var result = wall.Gyro.Result!;
        Assert.True(result.Averaged);
        Assert.InRange(GyroScale.Percent(result.Scale.Left), 1.37, 1.47); // 1 / (1 - 0.014) - 1 = 1.42 %
        Assert.Equal(result.Scale.Left, result.Scale.Right);
        Assert.InRange(result.Creep, 0, 0.04);
    }

    /// <summary>The second calibration of a day is measured with the first one's scale in force, and finds the same.</summary>
    [Fact]
    public void What_was_told_before_is_counted_in()
    {
        var wall = new Wall(new GyroScale(40, 40));
        wall.Pass(3);
        wall.Turns(3);
        wall.Pass(3);
        wall.Turns(-3);
        wall.Pass(3);
        Assert.InRange(GyroScale.Percent(wall.Gyro.Result!.Scale.Left), 1.37, 1.47);
    }

    [Fact]
    public void Sides_that_differ_by_more_than_a_third_of_a_per_cent_are_told_each_their_own()
    {
        var wall = new Wall { Creep = 0, Shakes = 0 };
        wall.Pass(3);
        wall.Turns(3, misses: 0.019);
        wall.Pass(3);
        wall.Turns(-3, misses: -0.01);
        wall.Pass(3);
        var result = wall.Gyro.Result!;
        Assert.False(result.Averaged);
        Assert.InRange(GyroScale.Percent(result.Scale.Left), 1.85, 2.0);
        Assert.InRange(GyroScale.Percent(result.Scale.Right), -1.07, -0.9);
        Assert.Equal("Done. To the left the gyro reads 1.9 per cent too little, to the right 1.0 per cent too much.", wall.Said[^1]);
    }

    [Theory]
    [InlineData(2, "That was 2 turns, not three. Again. Hold it upright, one side flat against the wall.")]
    [InlineData(-3, "That was to the right. Again. Hold it upright, one side flat against the wall.")]
    public void A_half_that_is_not_three_turns_is_asked_for_again(double turns, string said)
    {
        var wall = new Wall();
        wall.Pass(3);
        wall.Turns(turns);
        wall.Pass(6);
        Assert.Equal(said, wall.Said[1]);
        Assert.Equal(GyroCalibration.ToTheLeft, wall.Said[2]);
        wall.Turns(3);
        wall.Pass(3);
        wall.Turns(-3);
        wall.Pass(3);
        Assert.InRange(GyroScale.Percent(wall.Gyro.Result!.Scale.Left), 1.35, 1.5);
    }

    [Fact]
    public void A_right_half_that_is_refused_leaves_the_left_one_as_it_was()
    {
        var wall = new Wall();
        wall.Pass(3);
        wall.Turns(3);
        wall.Pass(3);
        wall.Turns(-2);
        wall.Pass(6);
        Assert.Equal(GyroCalibration.ToTheRight, wall.Said[^1]);
        wall.Turns(-3);
        wall.Pass(3);
        Assert.InRange(GyroScale.Percent(wall.Gyro.Result!.Scale.Left), 1.35, 1.5);
    }

    [Fact]
    public void Leaning_and_slowness_are_refused_and_the_third_refusal_ends_it()
    {
        var wall = new Wall();
        wall.Pass(5, roll: 20); // not upright: no stand
        Assert.Empty(wall.Said);
        wall.Pass(3);
        wall.Pass(5, 72);
        wall.Pass(1, 72, roll: 14.5);
        wall.Pass(9, 72);
        wall.Pass(3);
        Assert.StartsWith("It leaned more than ten degrees. Again.", wall.Said[1], StringComparison.Ordinal);
        wall.Pass(3);
        wall.Turns(3, 70);
        Assert.StartsWith("That took longer than a minute. Again.", wall.Said[3], StringComparison.Ordinal);
        wall.Pass(3);
        wall.Turns(1.5);
        wall.Pass(6);
        Assert.Equal("The gyro is not calibrated: that was 1.5 turns, not three. It was asked for 3 times.", wall.Said[^1]);
        Assert.True(wall.Gyro.Over);
        Assert.Null(wall.Gyro.Result);
    }

    [Fact]
    public void A_result_beyond_three_per_cent_is_not_believed()
    {
        var wall = new Wall();
        wall.Pass(3);
        wall.Turns(3, misses: 0.04);
        wall.Pass(3);
        wall.Turns(-3, misses: 0.04);
        wall.Pass(3);
        Assert.Null(wall.Gyro.Result);
        Assert.Contains("more than 3 is not believed", wall.Said[^1], StringComparison.Ordinal);
    }

    /// <summary>A new grip in the middle of a half, standing for a moment: not judged at once.</summary>
    [Fact]
    public void A_short_rest_on_the_way_is_not_the_end_of_a_half()
    {
        var wall = new Wall();
        wall.Pass(3);
        wall.Turns(1.5, 8);
        wall.Pass(2.5);
        wall.Turns(1.5, 8);
        wall.Pass(3);
        Assert.Equal(GyroCalibration.ToTheRight, wall.Said[^1]);
    }
}
