using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The true place and heading from the camera tool (the owner's order F28; open firmware 3.7.0, the frames <c>79 78 6A hi lo</c>): told in threes, only
/// while the robot stands in a supervised run, only to a firmware that takes them, and never without a reading that is fresh and good.
/// </summary>
public sealed class TruthTests(ITestOutputHelper output)
{
    private sealed class Camera(FlightDayRig rig) : ITruthSource
    {
        public double Ahead { get; set; } = 123.4;

        public double Left { get; set; } = -7.2;

        public double Heading { get; set; } = 12.34;

        public int Quality { get; set; } = 90;

        /// <summary>How old each reading is when it is asked for, in milliseconds.</summary>
        public int Age { get; set; }

        public bool On { get; set; } = true;

        public TruthReading? Latest => On ? new TruthReading(Ahead, Left, Heading, Quality, rig.Time.GetTimestamp() - (long)(Age / 1000.0 * rig.Time.TimestampFrequency)) : null;
    }

    private static List<(double At, string Hex)> Fixes(FlightDayRig rig) => rig.Frames.Where(f => f.Hex.StartsWith("79786A", StringComparison.Ordinal)).ToList();

    private static void Fly(FlightDayRig rig, double seconds)
    {
        rig.Begin();
        rig.Until(() => rig.Safety.Status.IsRunning, 60);
        for (var end = rig.Seconds + seconds; rig.Seconds < end;)
        {
            rig.Look();
        }
    }

    [Fact]
    public void AStandingRobotIsToldItsTruePlaceInThreeFramesAtMostEveryThreeSeconds()
    {
        using var rig = new FlightDayRig(output, 370, TestPattern.Flight12Day);
        var camera = new Camera(rig);
        rig.Safety.UseTruth(camera);
        Fly(rig, 40);
        var fixes = Fixes(rig);
        Assert.True(fixes.Count >= 3, $"{fixes.Count} frames of the true place");
        Assert.Equal(fixes.Count / 3, rig.Safety.TruthFixes);
        for (var k = 0; k + 2 < fixes.Count; k += 3)
        {
            // 123 cm ahead, 7 cm to the right, 12.3 deg to the left: part 0, part 1, part 2, each with its value in 14 bits
            Assert.StartsWith("79786A007B", fixes[k].Hex, StringComparison.Ordinal);
            Assert.StartsWith("79786A7FF9", fixes[k + 1].Hex, StringComparison.Ordinal);
            Assert.StartsWith("79786A807B", fixes[k + 2].Hex, StringComparison.Ordinal);
            Assert.True(fixes[k + 2].At - fixes[k].At <= 0.9, "a fix is whole within 0.9 s");
            if (k >= 3)
            {
                Assert.True(fixes[k].At - fixes[k - 1].At >= 3.0, "one fix every three seconds at most");
            }
        }

        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "The true place" && e.Detail is { } said && said.Contains("123 cm ahead", StringComparison.Ordinal));
    }

    [Theory]
    [InlineData("stale")]
    [InlineData("poor")]
    [InlineData("far")]
    [InlineData("none")]
    [InlineData("no source")]
    public void NothingIsToldWithoutAFreshGoodReading(string what)
    {
        using var rig = new FlightDayRig(output, 370, TestPattern.Flight12Day);
        var camera = new Camera(rig);
        switch (what)
        {
            case "stale": camera.Age = 400; break;
            case "poor": camera.Quality = 59; break;
            case "far": camera.Ahead = 1001; break;
            case "none": camera.On = false; break;
        }

        rig.Safety.UseTruth(what == "no source" ? null : camera);
        Fly(rig, 25);
        Assert.Empty(Fixes(rig));
        Assert.Equal(0, rig.Safety.TruthFixes);
    }

    [Fact]
    public void AnOlderFirmwareIsNeverTold()
    {
        using var rig = new FlightDayRig(output, 360, TestPattern.Flight11Day);
        rig.Safety.UseTruth(new Camera(rig));
        Fly(rig, 25);
        Assert.Empty(Fixes(rig));
    }

    [Fact]
    public void NothingIsToldWhileTheWheelRolls()
    {
        using var rig = new FlightDayRig(output, 370, TestPattern.Flight12Day);
        rig.Safety.UseTruth(new Camera(rig));
        var rolling = 0;
        rig.Robot.FrameReceived += hex =>
        {
            if (hex.Replace(" ", string.Empty, StringComparison.Ordinal).StartsWith("79786A", StringComparison.OrdinalIgnoreCase) && Math.Abs(rig.Robot.State.Drive) > 6)
            {
                rolling++;
            }
        };
        Fly(rig, 60);
        Assert.NotEmpty(Fixes(rig));
        Assert.Equal(0, rolling);
    }

    [Theory]
    [InlineData("DRWT1 5 1234 123.4 -7.1 -913 88", 123.4, -7.1, -91.3, 88)]
    [InlineData("DRWT1 1 0 0.0 0.0 0 100\n", 0.0, 0.0, 0.0, 100)]
    public void TheCameraToolsLineIsRead(string line, double ahead, double left, double heading, int quality)
    {
        var read = TruthLine.Parse(line, 42);
        Assert.Equal(new TruthReading(ahead, left, heading, quality, 42), read);
    }

    [Theory]
    [InlineData("")]
    [InlineData("junk")]
    [InlineData("DRWT2 5 1234 123.4 -7.1 -913 88")]
    [InlineData("DRWT1 5 1234 123.4 -7.1 -913")]
    [InlineData("DRWT1 5 1234 abc -7.1 -913 88")]
    [InlineData("DRWT1 5 1234 123.4 -7.1 -913 101")]
    [InlineData("DRWT1 5 1234 123.4 -7.1 -3601 88")]
    [InlineData("DRWT1 5 1234 1e3 -7.1 -913 88")]
    public void AnythingElseIsNotALine(string line) => Assert.Null(TruthLine.Parse(line, 42));
}
