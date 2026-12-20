using System.Text;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Recording;

namespace BalanceControl.Core.Tests;

/// <summary>What a recording says about its runs, checked against the two public sessions with the real robot.</summary>
public sealed class RecordingStoryTests
{
    private static string Public(string session) =>
        Path.Combine(TestVectors.RepoRoot(), "docs", "research", "data-pack", "incoming", session, "recording.jsonl.gz");

    private static RecordingStory Story(string json) => RecordingStory.From(RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(
        """{"k":"recording","t":0,"format":1,"source":"app","program":"x","robot":"dual-reaction-wheel-unicycle","demo":false}""" + "\n" + json))));

    [Fact]
    public void Each_run_of_the_public_sessions_gets_a_true_line()
    {
        var first = RecordingStory.From(RecordingReader.Read(Public("2026-12-16-a"), RecordingStory.NotNeeded));
        Assert.Equal([0.7, 30.0, 30.0], first.Runs.Select(r => Math.Round(r.Seconds, 1)));
        Assert.Equal(["Reaction wheel too fast", "time limit", "time limit"], first.Runs.Select(r => r.Ended));
        Assert.StartsWith("3 runs: ", first.Line, StringComparison.Ordinal);
        Assert.EndsWith(" s · the last: time limit", first.Line, StringComparison.Ordinal);

        var second = RecordingStory.From(RecordingReader.Read(Public("2026-12-19-a"), RecordingStory.NotNeeded));
        Assert.Equal([3.0, 3.0, 10.0, 30.0], second.Runs.Select(r => Math.Round(r.Seconds, 1)));
        Assert.All(second.Runs, r => Assert.Equal("time limit", r.Ended));
    }

    [Fact]
    public void Passing_over_lines_changes_nothing_in_the_story()
    {
        var all = RecordingStory.From(RecordingReader.Read(Public("2026-12-16-a")));
        var quick = RecordingStory.From(RecordingReader.Read(Public("2026-12-16-a"), RecordingStory.NotNeeded));
        Assert.Equal(all.Runs, quick.Runs);
        Assert.Equal(all.Moves, quick.Moves);
        Assert.DoesNotContain(RecordingReader.Read(Public("2026-12-16-a"), RecordingStory.NotNeeded), l => l.Kind is "rx" or "s");
    }

    [Fact]
    public void A_run_without_a_stop_frame_is_not_given_a_reason()
    {
        var story = Story("""
            {"k":"tx","t":10,"n":1,"name":"start","why":"x"}
            {"k":"state","t":10.01,"armed":true,"running":true}
            {"k":"state","t":12.5,"armed":false,"running":false}
            """);
        Assert.Equal(RecordingStory.ByItself, Assert.Single(story.Runs).Ended);
        Assert.Equal(2.5, story.Runs[0].Seconds, 6);
    }

    [Fact]
    public void The_firmwares_reason_is_told_only_when_it_is_new()
    {
        const string Run = """
            {"k":"state","t":10,"armed":true,"running":true}
            {"k":"state","t":12,"armed":false,"running":false}
            {"k":"tx","t":12.1,"n":2,"name":"stop","why":"safety"}
            {"k":"fw","t":15,"version":100,"reason":3,"flags":1}
            """;
        Assert.Equal("safety; its firmware reported: a reaction wheel ran too fast", Story("""{"k":"fw","t":1,"version":100,"reason":0,"flags":1}""" + "\n" + Run).Runs[0].Ended);
        Assert.Equal("safety", Story("""{"k":"fw","t":1,"version":100,"reason":3,"flags":1}""" + "\n" + Run).Runs[0].Ended);
    }

    [Fact]
    public void A_session_without_a_run_says_whether_anything_was_driven()
    {
        Assert.Equal("No run: only watched", Story("""{"k":"tx","t":1,"n":1,"name":"stop","why":"x"}""").Line);
        Assert.Equal("Driven: 1 movement command sent", Story("""{"k":"tx","t":1,"n":1,"name":"steer_left","why":"x"}""").Line);
        Assert.Equal("No run: only watched", Story(string.Empty).Line);
    }

    [Fact]
    public void The_timeline_holds_the_leans_from_the_zeros_in_use_and_the_moments_in_order()
    {
        var line = RecordingTimeline.From(RecordingReader.Read(Public("2026-12-19-a")), UnicycleProfile.Instance);
        Assert.Equal(line.T.Count, line.Sideways.Count);
        Assert.Equal(line.T.Count, line.FrontToBack.Count);
        Assert.Equal(4, line.Marks.Count(m => m.Kind == TimelineMarkKind.Start));
        Assert.Equal(4, line.Marks.Count(m => m.Kind == TimelineMarkKind.Stop));
        Assert.Equal(line.Marks.Select(m => m.T).Order(), line.Marks.Select(m => m.T));

        // In the middle of the 30 s run it stood: both leans small. Lying at the start: not.
        var run = line.Story.Runs[3];
        var standing = Enumerable.Range(0, line.T.Count).Where(i => line.T[i] > run.Start + 5 && line.T[i] < run.End - 1).ToList();
        Assert.True(standing.Count > 100);
        Assert.All(standing, i => Assert.True(Math.Abs(line.Sideways[i]) < 3 && Math.Abs(line.FrontToBack[i]) < 4, $"{line.T[i]}"));
        Assert.InRange(standing.Max(i => Math.Abs(line.Wheels[i])), 1, 80);
        Assert.StartsWith("937 seconds. ", line.Spoken, StringComparison.Ordinal);
    }
}
