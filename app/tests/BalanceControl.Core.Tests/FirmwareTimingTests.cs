using System.Text;
using BalanceControl.Core.Recording;

namespace BalanceControl.Core.Tests;

/// <summary>The firmware's longest control step and its last soft start, out of a recording over USB.</summary>
public sealed class FirmwareTimingTests
{
    private static FirmwareTiming Read(params string[] lines) => FirmwareTiming.From(RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(
        """{"k":"recording","t":0,"format":1,"source":"usb","robot":"dual-reaction-wheel-unicycle"}""" + "\n" + string.Join('\n', lines)))));

    private static string State(int mode, int ticks, int longest = 1200) =>
        $$"""{"k":"f2","t":1,"layout":2,"mode":{{mode}},"ticks":{{ticks}},"tick_us_max":{{longest}}}""";

    private static string Event(int which, int tick) => $$"""{"k":"f3","t":1,"event":{{which}},"tick":{{tick}},"args":[0,0,0]}""";

    [Fact]
    public void The_last_start_and_the_longest_step_count()
    {
        var timing = Read(
            State(0, 100), Event(1, 1000), State(1, 1010, 1500), State(2, 1200, 1450), Event(3, 4000), State(0, 4010),
            Event(1, 9000), State(1, 9010), State(1, 9090), State(2, 9134, 1710), State(2, 9300, 1710));
        Assert.Equal(1.71, timing.LongestStep!.Value.TotalMilliseconds, 3);
        Assert.Equal(0.62, timing.SoftStart!.Value.TotalSeconds, 3); // 134 ticks, less the 10 of the state frame's delay
        Assert.Equal("1.71 ms since it was switched on", timing.StepText.Replace(',', '.'));
        Assert.Equal("about 0.62 s", timing.SoftStartText.Replace(',', '.'));
    }

    [Fact]
    public void What_was_not_reported_is_said_so()
    {
        Assert.Equal(("not reported", "not reported"), (Read().StepText, Read().SoftStartText));
        var noStart = Read(State(0, 100), State(0, 300));
        Assert.Equal((true, "not reported"), (noStart.LongestStep is not null, noStart.SoftStartText));
    }

    [Fact]
    public void A_start_that_ended_before_it_was_over_has_no_length()
    {
        var timing = Read(Event(1, 1000), State(1, 1010), State(3, 1100));
        Assert.Null(timing.SoftStart);
        Assert.True(timing.SoftStartCut);
    }
}
