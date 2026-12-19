using BalanceControl.Core.Conductor;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The start by itself, counted in: the same gates as without the count, only later, and only after a key or a click. The zeros of the
/// robot are 3.0 sideways and 1.0 front to back.
/// </summary>
public sealed class CountdownStartTests
{
    private static readonly string[] Count = ["Three.", "Two.", "One.", "Go!"];

    /// <summary>Armed, lying, countdown start on; nobody pressed anything yet.</summary>
    private static (UniRig Rig, List<(DateTimeOffset Time, string Text)> Said) Armed(bool countdown = true)
    {
        var rig = new UniRig();
        Assert.True(rig.Safety.SetCountdown(countdown)); // the app's setting, before there is a robot
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetAutoStart(true));
        var said = new List<(DateTimeOffset, string)>();
        rig.Safety.CountdownCue += (_, e) => said.Add((rig.Time.GetUtcNow(), e.Text));
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(500);
        return (rig, said);
    }

    private static (UniRig Rig, List<(DateTimeOffset Time, string Text)> Said) Counting()
    {
        var (rig, said) = Armed();
        Press(rig);
        Assert.Equal("Countdown. Lift it slowly.", Assert.Single(said).Text);
        return (rig, said);
    }

    private static void Press(UniRig rig)
    {
        var result = rig.Safety.BeginCountdown(CountdownPress.EnterKey);
        Assert.True(result.Success, result.Message);
        Assert.True(rig.Safety.Status.CountdownAsked);
    }

    private static int Starts(UniRig rig) => rig.Names.Count(n => n == UniRig.Start);

    // ---- only a key or a click ------------------------------------------------------------------------

    [Fact]
    public void Without_a_key_or_a_click_nothing_counts_and_nothing_starts()
    {
        var (rig, said) = Armed();
        using var _ = rig;
        rig.Upright();
        rig.Idle(30000); // held perfectly: without the countdown it would have started after a second
        Assert.Empty(said);
        Assert.Empty(rig.Frames);
        Assert.False(rig.Safety.Status.CountdownAsked);
        Assert.False(rig.Safety.Status.CountingDown);

        Assert.Equal([CountdownPress.EnterKey, CountdownPress.StartButton], Enum.GetValues<CountdownPress>()); // a voice has no value here
        Assert.False(rig.Safety.BeginCountdown((CountdownPress)7).Success);
        Assert.False(rig.Safety.Status.CountdownAsked);
    }

    /// <summary>The controller's A button, or any other way to ask for a start: never past the count.</summary>
    [Fact]
    public void A_plain_start_is_refused_while_the_countdown_is_on()
    {
        var (rig, _) = Armed();
        using var __ = rig;
        rig.Upright();
        rig.Idle(3000);
        rig.Safety.RequestStart("controller A button");
        rig.Idle(1000);
        Press(rig);
        rig.Idle(1000);
        rig.Safety.RequestStart("controller A button"); // nor during it
        rig.Idle(100);
        Assert.Empty(rig.Frames);
        Assert.Equal(2, rig.Journal.Snapshot().Count(e => e.Message == "Start refused"));
    }

    [Fact]
    public void It_is_refused_disarmed_twice_or_while_it_runs()
    {
        using var lying = new UniRig();
        lying.Safety.SetCountdown(true);
        lying.Connect();
        Assert.False(lying.Safety.BeginCountdown(CountdownPress.EnterKey).Success);
        Assert.False(lying.Safety.IsArmed);

        var (rig, said) = Counting();
        using var _ = rig;
        Assert.False(rig.Safety.BeginCountdown(CountdownPress.StartButton).Success); // no second one on top
        rig.Upright();
        rig.Idle(4500);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.BeginCountdown(CountdownPress.EnterKey).Success);
        rig.Idle(10000); // the limit ends the run; no second count, no second start
        Assert.Equal(1, Starts(rig));
        Assert.Equal("Go!", said[^1].Text);
    }

    [Fact]
    public void It_is_off_at_first_and_cannot_be_switched_while_armed()
    {
        using var fresh = new UniRig();
        Assert.False(fresh.Safety.Status.CountdownOn);

        var (rig, _) = Armed();
        using var __ = rig;
        Assert.False(rig.Safety.SetCountdown(false));
        Assert.True(rig.Safety.Status.Countdown);
        rig.Safety.Disarm();
        rig.Idle(1000);
        Assert.True(rig.Safety.SetCountdown(false));
        Assert.False(rig.Safety.Status.Countdown);
    }

    // ---- the count -----------------------------------------------------------------------------------

    [Fact]
    public void It_counts_three_two_one_and_starts_on_go()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Idle(5000);
        Assert.Single(said); // lying: silent
        rig.Upright();
        rig.Idle(3000);
        Assert.Empty(rig.Frames);
        Assert.True(rig.Safety.Status.CountingDown);
        rig.Idle(1000);
        Assert.Equal(Count, said.Select(s => s.Text).SkipWhile(t => t != "Three."));
        var start = Assert.Single(rig.Frames, f => f.Name == UniRig.Start);
        Assert.InRange((start.Time - said[^1].Time).TotalMilliseconds, -50, 50);
        Assert.InRange((said[^1].Time - said[^4].Time).TotalMilliseconds, 2400, 2500);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.CountingDown);
        Assert.False(rig.Safety.Status.CountdownAsked);
    }

    /// <summary>Pressed while it stands on the table: it still has to be seen lying since arming.</summary>
    [Fact]
    public void It_must_have_been_seen_lying_since_arming()
    {
        using var rig = new UniRig();
        rig.Safety.SetCountdown(true);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetAutoStart(true));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(500);
        var said = new List<string>();
        rig.Safety.CountdownCue += (_, e) => said.Add(e.Text);
        Press(rig);
        rig.Idle(10000);
        Assert.Equal(["Countdown. Lay it down first, then lift it slowly."], said);
        Assert.Empty(rig.Frames);
    }

    /// <summary>The app's sound check stands before it. It is asked at the press only, and its yes begins nothing.</summary>
    [Fact]
    public void A_sound_check_that_is_not_done_refuses_the_press()
    {
        var (rig, said) = Armed();
        using var _ = rig;
        string? blocked = "First the sound check.";
        rig.Safety.CountdownBlocked = () => blocked;
        var result = rig.Safety.BeginCountdown(CountdownPress.EnterKey);
        Assert.Equal((false, blocked), (result.Success, result.Message));
        Assert.Equal(blocked, rig.Safety.Status.PauseNote); // said where it was pressed
        rig.Upright();
        rig.Idle(8000);
        blocked = null;
        rig.Idle(8000); // the check is done now: still nobody pressed
        Assert.Empty(said);
        Assert.Empty(rig.Frames);
        rig.Upright(1.7, -95);
        Press(rig);
    }

    // ---- the balance window ------------------------------------------------------------------------------

    public static TheoryData<string> WaysOut => ["pitch", "roll", "not level", "jolt", "key", "wheel", "input"];

    [Theory]
    [MemberData(nameof(WaysOut))]
    public void Leaving_the_window_ends_the_count_and_it_starts_again_from_three(string way)
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Upright();
        rig.Idle(2600);
        Assert.Equal("Two.", said[^1].Text);
        switch (way)
        {
            case "pitch":
                rig.Upright(pitch: 3.5);
                break;
            case "not level":
                rig.Upright(roll: 3.6); // inside the window, 0.6 off sideways
                break;
            case "roll":
                rig.Upright(roll: 0.5);
                break;
            case "jolt":
                rig.Upright(roll: 3.4, pitch: 0.1); // still inside and level, but it was moved
                break;
            case "key":
                rig.Hold(new DriveIntent(1, 0), 100);
                break;
            case "wheel":
                rig.WheelA = 4; // turning, but not as fast as after its own start button
                break;
            case "input":
                rig.Advance(400); // the window stopped reporting for a moment
                break;
        }

        rig.Idle(600);
        Assert.Contains(said, s => s.Text == "Wait.");
        Assert.Empty(rig.Frames);
        Assert.True(rig.Safety.Status.CountdownAsked); // no new key needed
        rig.WheelA = 0;
        rig.Upright();
        rig.Idle(6000);
        var again = said.Select(s => s.Text).ToList();
        Assert.Equal(Count, again.Skip(again.LastIndexOf("Wait.") + 1).Where(t => Count.Contains(t))); // all of it once more
        Assert.Equal(1, Starts(rig));
    }

    /// <summary>What the start by itself refuses without the countdown it refuses with it. The count also wants the robot level.</summary>
    [Theory]
    [InlineData(0, 0)]
    [InlineData(0.4, 0)]
    [InlineData(0.5, -1.0)]
    [InlineData(0.6, 0)]
    [InlineData(-0.6, 0)]
    [InlineData(0, 1.1)]
    [InlineData(1.9, 0)]
    [InlineData(0, -1.9)]
    [InlineData(2.0, 2.0)]
    [InlineData(2.1, 0)]
    [InlineData(0, 2.1)]
    [InlineData(-2.1, 0)]
    [InlineData(0, -3)]
    public void The_window_is_the_one_without_the_countdown(double roll, double pitch)
    {
        bool StartsWith(bool countdown)
        {
            var (rig, _) = Armed(countdown);
            using var __ = rig;
            if (countdown)
            {
                Press(rig);
            }

            rig.Upright(3.0 + roll, 1.0 + pitch);
            rig.Idle(5000);
            return Starts(rig) == 1;
        }

        var plain = StartsWith(countdown: false);
        Assert.Equal(Math.Max(Math.Abs(roll), Math.Abs(pitch)) <= 2.0, plain);
        Assert.Equal(plain && Math.Abs(roll) <= 0.5 && Math.Abs(pitch) <= 1.0, StartsWith(countdown: true));
    }

    [Fact]
    public void The_limits_of_the_start_are_unchanged()
    {
        var rules = Core.Devices.Unicycle.UnicycleProfile.Instance.Balance!;
        Assert.Equal((2.0, 1.0, 2.0), (rules.AutoStartTolerance, rules.AutoStartHold.TotalSeconds, rules.AutoStartWindow.TotalMinutes));
        Assert.Equal((1.0, 1.5, 0.6), (rules.StartTolerance, rules.StartHold.TotalSeconds, rules.StartStep));
    }

    [Fact]
    public void Outside_the_window_it_says_which_way_and_never_counts()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Upright(pitch: 4.0);
        rig.Idle(10000);
        Assert.Contains(said, s => s.Text == "A little further back.");
        Assert.DoesNotContain(said, s => s.Text == "Three.");
        Assert.Empty(rig.Frames);
        Assert.All(said.Skip(1).Zip(said.Skip(2)), p => Assert.True((p.Second.Time - p.First.Time).TotalSeconds >= 1.9)); // no chatter
    }

    /// <summary>The hands are led to the point that was measured today, not to the firmware's zeros.</summary>
    [Fact]
    public void Level_is_against_the_measured_balance_point()
    {
        using var rig = new UniRig();
        Assert.True(rig.Safety.SetCountdown(true));
        rig.Connect();
        rig.MeasureBalancePoint(roll: 3.9, pitch: 1.5);
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetAutoStart(true));
        var said = new List<string>();
        rig.Safety.CountdownCue += (_, e) => said.Add(e.Text);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(500);
        Press(rig);
        rig.Upright(); // the zeros: 0.9 off sideways
        rig.Idle(9000);
        Assert.Null(rig.Safety.Status.StartGate); // the window of the start is open
        Assert.Contains("A little to the left.", said);
        Assert.DoesNotContain("Three.", said);
        Assert.Empty(rig.Frames);
        rig.Upright(3.9, 1.5);
        rig.Idle(6000);
        Assert.Equal("Go!", said[^1]);
        Assert.Equal(1, Starts(rig));
    }

    [Fact]
    public void Level_needs_readings_and_says_what_it_is_measured_against()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Upright(3.4, 0.2);
        rig.Advance(400);
        var level = LevelReading.From(rig.Telemetry.Snapshot(), rig.Point.Evaluate())!;
        Assert.Equal((0.4, -0.8, false, true), (Math.Round(level.Roll, 3), Math.Round(level.Pitch, 3), level.Measured, level.IsLevel));
        Assert.False(new LevelReading(double.NaN, 0, true).IsLevel);
        rig.Silent = true;
        rig.Advance(2000);
        Assert.Null(LevelReading.From(rig.Telemetry.Snapshot(), null));
    }

    [Theory]
    [InlineData(0.5, 3.0, "A little further back.")]
    [InlineData(0.5, -3.0, "A little further forward.")]
    [InlineData(3.0, 0.5, "A little to the right.")] // plus leans to the left
    [InlineData(-3.0, 0.5, "A little to the left.")]
    [InlineData(1.0, -1.0, "A little to the right.")] // twice its limit, the other only at it
    [InlineData(0.5, -1.0, "Hold it still there.")]
    public void It_names_the_side_that_is_further_off(double roll, double pitch, string expected) =>
        Assert.Equal(expected, CountdownStart.Hint(new LevelReading(roll, pitch, true)));

    // ---- what ends it ------------------------------------------------------------------------------------

    /// <summary>At every moment of the countdown, up to the last one before "go".</summary>
    [Theory]
    [InlineData(0)]
    [InlineData(500)]
    [InlineData(1100)]
    [InlineData(1900)]
    [InlineData(2700)]
    [InlineData(3300)]
    public void An_emergency_stop_ends_it_at_any_moment(int milliseconds)
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Upright();
        rig.Idle(milliseconds);
        Assert.Empty(rig.Frames);
        rig.Safety.EmergencyStop("test");
        Assert.False(rig.Safety.IsArmed);
        Assert.False(rig.Safety.Status.CountdownAsked);
        rig.Idle(10000); // still held in the window
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names);
        Assert.Equal("The countdown is off.", said[^1].Text);
        Assert.False(rig.Safety.BeginCountdown(CountdownPress.EnterKey).Success); // armed anew first
    }

    [Fact]
    public void A_lost_focus_ends_it_and_it_needs_another_key()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Upright();
        rig.Idle(2600);
        rig.Safety.OnFocusLost();
        Assert.False(rig.Safety.Status.CountdownAsked);
        Assert.Contains("focus", said[^1].Text, StringComparison.Ordinal);
        rig.Idle(10000);
        Assert.Empty(rig.Frames);
        Press(rig);
        rig.Idle(5000);
        Assert.Equal(1, Starts(rig));
    }

    [Fact]
    public void It_ends_with_the_two_minutes_after_arming()
    {
        var (rig, said) = Counting();
        using var _ = rig;
        rig.Idle(120_000);
        Assert.False(rig.Safety.Status.CountdownAsked);
        Assert.Equal("Time is up. Lay it down and arm again.", said[^1].Text);
        Assert.False(rig.Safety.BeginCountdown(CountdownPress.EnterKey).Success);
        rig.Upright();
        rig.Idle(5000);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void Switching_the_start_by_itself_off_or_losing_the_link_ends_it()
    {
        var (rig, _) = Counting();
        using var __ = rig;
        Assert.True(rig.Safety.SetAutoStart(false));
        Assert.False(rig.Safety.Status.CountdownAsked);
        Assert.False(rig.Safety.Status.Countdown);
        Assert.True(rig.Safety.SetAutoStart(true));
        Assert.False(rig.Safety.Status.CountdownAsked);

        Press(rig);
        rig.Link.Drop();
        rig.Advance(3000);
        Assert.False(rig.Safety.Status.CountdownAsked);
        Assert.False(rig.Safety.Status.Countdown); // the start by itself is asked for in every session
        Assert.True(rig.Safety.Status.CountdownOn); // the setting stays
        Assert.Empty(rig.Frames);
    }

    // ---- the voice ------------------------------------------------------------------------------------------

    private static (TestConductor Conductor, TestConductorTests.FakeVoice Voice) Voice(UniRig rig)
    {
        var voice = new TestConductorTests.FakeVoice();
        var conductor = new TestConductor(voice, () => rig.Safety.Status, rig.Telemetry.Snapshot, rig.Safety.EmergencyStop, rig.Point.Record, rig.Journal, rig.Time);
        rig.Safety.CountdownCue += (_, e) => conductor.Cue(e.Text); // as in App.xaml.cs
        return (conductor, voice);
    }

    private static readonly TestScript Script = new()
    {
        Id = "t", Title = "A test", Source = "here", About = "x", Needs = "y",
        Steps = [new TestStep { Id = "1", Say = "Let go at the tone.", Check = StepCheck.Running, Auto = true }, new TestStep { Id = "2", Say = "Hands off it." }],
    };

    /// <summary>Every word, as sure as it gets, with and without a test under way: none begins the countdown, arms or starts.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void No_word_begins_it_or_arms(bool script)
    {
        var (rig, _) = Armed();
        using var __ = rig;
        var (conductor, voice) = Voice(rig);
        using var ___ = conductor;
        if (script)
        {
            conductor.Begin(Script);
            Assert.Contains("press Enter", voice.Said[^1], StringComparison.Ordinal); // the script names the key
        }

        rig.Upright();
        foreach (var word in Enum.GetValues<VoiceCommand>().Where(w => w != VoiceCommand.Stop))
        {
            voice.Hear(word, 1.0);
            rig.Idle(2000);
            Assert.False(rig.Safety.Status.CountdownAsked, word.ToString());
        }

        Assert.Empty(rig.Frames);
        voice.Hear(VoiceCommand.Stop, 1.0);
        Assert.False(rig.Safety.IsArmed);
        foreach (var word in Enum.GetValues<VoiceCommand>())
        {
            voice.Hear(word, 1.0);
            rig.Idle(500);
        }

        Assert.False(rig.Safety.IsArmed);
        Assert.DoesNotContain(UniRig.Start, rig.Names);
    }

    /// <summary>The app speaks nearly all the time then: "stop" counts all the same, and from 50 % on.</summary>
    [Theory]
    [InlineData(300)]
    [InlineData(1300)]
    [InlineData(3300)]
    public void The_spoken_stop_ends_it_at_any_moment(int milliseconds)
    {
        var (rig, _) = Armed();
        using var __ = rig;
        var (conductor, voice) = Voice(rig);
        using var ___ = conductor;
        Assert.False(voice.Listening);
        Press(rig);
        Assert.True(voice.Listening); // open without a test as well
        rig.Upright();
        rig.Idle(milliseconds);
        voice.Hear(VoiceCommand.Stop, 0.5, duringSpeech: true);
        Assert.False(rig.Safety.IsArmed);
        Assert.StartsWith("Motors off.", voice.Said[^1], StringComparison.Ordinal);
        rig.Idle(10000);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names);
        Assert.Null(conductor.View.Countdown);
        Assert.False(voice.Listening);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void It_is_said_and_shown_and_nothing_talks_into_it(bool script)
    {
        var (rig, said) = Armed();
        using var _ = rig;
        var (conductor, voice) = Voice(rig);
        using var __ = conductor;
        if (script)
        {
            conductor.Begin(Script);
        }

        voice.Said.Clear();
        Press(rig);
        Assert.Equal("Countdown. Lift it slowly.", conductor.View.Countdown);
        rig.Upright(pitch: 4.0);
        rig.Idle(7000);
        rig.Upright();
        rig.Idle(1600);
        Assert.Equal("Three.", conductor.View.Countdown);
        voice.Hear(VoiceCommand.Angle); // would be read aloud, right into the count
        voice.Hear(VoiceCommand.Ready, 0.4);
        rig.Idle(2500);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Equal(said.Select(s => s.Text), voice.Said); // cue by cue, no more
        Assert.Equal(Count, voice.Said.TakeLast(4));
        Assert.Equal("Go!", conductor.View.Countdown);

        rig.Idle(2000);
        Assert.Equal("Hands off.", conductor.View.Countdown);
        Assert.Equal(script ? "Hands off it." : "Go!", voice.Said[^1]); // the script goes on once "go" was heard
        Assert.True(voice.Listening);
        rig.Idle(10000); // the run is over
        Assert.Null(conductor.View.Countdown);
        Assert.Equal(script, voice.Listening);
        Assert.All(voice.Said, text => Assert.Equal(text, TestConductor.Speakable(text))); // never the word the microphone waits for
    }
}
