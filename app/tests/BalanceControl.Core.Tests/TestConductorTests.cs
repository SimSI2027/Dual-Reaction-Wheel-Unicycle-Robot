using System.Reflection;
using System.Text.RegularExpressions;
using BalanceControl.Core.Conductor;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The test conductor: one instruction at a time, words only above the confidence threshold, "stop" always, and no way from a
/// word to an armed or started robot.
/// </summary>
public sealed partial class TestConductorTests : IDisposable
{
    internal sealed class FakeVoice : IVoice
    {
        public bool CanSpeak => true;

        public bool CanHear => true;

        public string? Problem => null;

        public List<string> Said { get; } = [];

        public bool Listening { get; private set; }

        public event EventHandler<VoiceHeard>? Heard;

        public event EventHandler<int>? Loudness;

        public void Level(int level) => Loudness?.Invoke(this, level);

        public void Say(string text) => Said.Add(text);

        public void Listen(bool on) => Listening = on;

        public void Quiet()
        {
        }

        public void Hear(VoiceCommand command, double confidence = 0.9, bool duringSpeech = false) =>
            Heard?.Invoke(this, new VoiceHeard(command, confidence, duringSpeech));
    }

    private static readonly TestScript Script = new()
    {
        Id = "t", Title = "A test", Source = "here", About = "x", Needs = "y",
        Steps =
        [
            new TestStep { Id = "1", Say = "First thing." },
            new TestStep { Id = "2", Say = "Lay it down.", Check = StepCheck.Lying },
            new TestStep { Id = "3", Say = "Let it run.", Check = StepCheck.Running, Auto = true },
            new TestStep { Id = "4", Say = "Hold it still.", Check = StepCheck.RecordPoint },
        ],
    };

    private readonly FakeVoice _voice = new();
    private readonly FakeTimeProvider _time = new();
    private readonly EventJournal _journal;
    private readonly TestConductor _conductor;
    private readonly List<string> _stops = [];
    private readonly List<TestMark> _marks = [];
    private readonly List<VoiceEvent> _used = [];
    private SafetyStatus _status = new() { IsConnected = true };
    private TelemetrySnapshot _now = new() { IsLive = true, Posture = Posture.Upright, Roll = 3.1, Pitch = -0.4, Wheel = -12, WheelB = 7, Gyro = 0, Battery = 24.56 };
    private string? _point;

    public TestConductorTests()
    {
        _journal = new EventJournal(_time);
        _conductor = new TestConductor(_voice, () => _status, () => _now, _stops.Add, () => _point, _journal, _time);
        _conductor.Marked += (_, m) => _marks.Add(m);
        _conductor.VoiceUsed += (_, v) => _used.Add(v);
    }

    public void Dispose() => _conductor.Dispose();

    private void Tick() => _time.Advance(TimeSpan.FromMilliseconds(300));

    // ---- steps -----------------------------------------------------------------------------------------

    [Fact]
    public void It_speaks_one_step_at_a_time_and_moves_on_words()
    {
        Assert.False(_voice.Listening); // the microphone is closed until a script runs
        _conductor.Begin(Script);
        Assert.True(_voice.Listening);
        Assert.Equal(["First thing."], _voice.Said);
        Assert.Equal(("First thing.", "Step 1 of 4"), (_conductor.View.Text, _conductor.View.Progress));

        _voice.Hear(VoiceCommand.Repeat);
        Assert.Equal("First thing.", _voice.Said[^1]);
        _voice.Hear(VoiceCommand.Ready);
        Assert.Equal("2", _conductor.View.Step!.Id);
        _voice.Hear(VoiceCommand.Back);
        Assert.Equal("1", _conductor.View.Step!.Id);
        _voice.Hear(VoiceCommand.Back); // already at the first
        Assert.Equal("1", _conductor.View.Step!.Id);
        _voice.Hear(VoiceCommand.Skip);
        _voice.Hear(VoiceCommand.Skip);
        _voice.Hear(VoiceCommand.Skip);
        Assert.Equal("4", _conductor.View.Step!.Id);
        _voice.Hear(VoiceCommand.Done);
        Assert.False(_conductor.View.Active);
        Assert.False(_voice.Listening);
        Assert.Equal(["begin", "repeat", "done", "back", "skip", "skip", "skip", "done", "end"], _marks.Select(m => m.What));
        Assert.Equal(("t", "2"), (_marks[3].Script, _marks[3].Step));
    }

    [Fact]
    public void A_step_is_done_only_when_the_robot_shows_it()
    {
        _conductor.Begin(Script);
        _voice.Hear(VoiceCommand.Done);
        _voice.Hear(VoiceCommand.Done); // it stands
        Assert.Equal("2", _conductor.View.Step!.Id);
        Assert.Contains("lying down", _voice.Said[^1], StringComparison.Ordinal);
        Assert.Equal("note", _marks[^1].What);
        _now = _now with { Posture = Posture.Side };
        _voice.Hear(VoiceCommand.Done);
        Assert.Equal("3", _conductor.View.Step!.Id);

        Tick();
        Assert.Equal("3", _conductor.View.Step!.Id); // it does not run yet
        _status = _status with { IsRunning = true };
        Tick();
        Assert.Equal("4", _conductor.View.Step!.Id); // seen by the app: no word needed

        _point = "It moved too much.";
        _voice.Hear(VoiceCommand.Done);
        Assert.Equal(("4", "It moved too much."), (_conductor.View.Step!.Id, _conductor.View.Note));
        _point = null;
        _voice.Hear(VoiceCommand.Done);
        Assert.Null(_conductor.View.Step);
    }

    [Fact]
    public void It_keeps_what_was_done_and_what_was_left_out()
    {
        _conductor.Begin(Script);
        Assert.All(_conductor.View.Outcomes, o => Assert.Equal(StepOutcome.Open, o));
        _voice.Hear(VoiceCommand.Done);
        _voice.Hear(VoiceCommand.Skip);
        Assert.Equal([StepOutcome.Done, StepOutcome.Skipped, StepOutcome.Open, StepOutcome.Open], _conductor.View.Outcomes);
        _voice.Hear(VoiceCommand.Back); // it is done again: what it was no longer counts
        Assert.Equal([StepOutcome.Done, StepOutcome.Open, StepOutcome.Open, StepOutcome.Open], _conductor.View.Outcomes);
        Assert.Null(_conductor.View.Finished);
        _voice.Hear(VoiceCommand.Skip);
        _status = _status with { IsRunning = true };
        Tick(); // the step that goes on by itself
        _voice.Hear(VoiceCommand.Done);

        var result = _conductor.View.Finished!;
        Assert.Equal((3, "2"), (result.Done, Assert.Single(result.Skipped).Id));
        _conductor.End("closed");
        Assert.Null(_conductor.View.Finished);

        _conductor.Begin(Script);
        _conductor.End("ended by the operator"); // not led to its end: nothing is summed up
        Assert.Null(_conductor.View.Finished);
    }

    [Fact]
    public void It_says_what_it_did_with_a_word()
    {
        string? Effect(VoiceCommand word, double confidence = 0.9, bool duringSpeech = false)
        {
            _used.Clear();
            _voice.Hear(word, confidence, duringSpeech);
            Assert.Equal("heard", _used[0].Direction); // the word first, then what the app says to it
            return _used[0].Effect;
        }

        _conductor.Begin(Script);
        Assert.Equal("said again", Effect(VoiceCommand.Repeat));
        Assert.Equal("next step", Effect(VoiceCommand.Done));
        Assert.Equal("not yet", Effect(VoiceCommand.Done)); // it does not lie down
        Assert.Equal("read aloud", Effect(VoiceCommand.Angle));
        Assert.Equal("not used, the app was speaking", Effect(VoiceCommand.Skip, duringSpeech: true));
        Assert.Null(Effect(VoiceCommand.Skip, 0.2)); // noise
        Assert.Equal("one step back", Effect(VoiceCommand.Back));
        Assert.Equal("step left out", Effect(VoiceCommand.Skip));

        var ticked = new List<(int, bool)>();
        _conductor.ReadChecklist(["One.", "Two."], (i, on) => ticked.Add((i, on)), () => null);
        Assert.Equal("point 1 confirmed", Effect(VoiceCommand.Ready));
        Assert.Equal("not possible here", Effect(VoiceCommand.Skip));
        Assert.Equal("point 1 taken back", Effect(VoiceCommand.Back));
        Assert.Equal([(0, true), (0, false)], ticked);
    }

    /// <summary>The bar that fills is only a picture, but it must not promise a hold that is then refused, nor forget one that counts.</summary>
    [Fact]
    public void The_hold_fills_while_it_is_held_and_is_full_when_it_counts()
    {
        using var rig = new UniRig();
        rig.Connect();
        Assert.Equal(0, rig.Point.Held()); // it lies
        rig.Upright();
        rig.Advance(4000);
        Assert.InRange(rig.Point.Held(), 0.3, 0.45);
        Assert.NotNull(rig.Point.Record());
        rig.Advance(6500);
        Assert.Equal(1, rig.Point.Held());
        Assert.Null(rig.Point.Record());
        Assert.InRange(rig.Point.Held(), 0, 0.1); // the next hold begins anew
        rig.Advance(4000);
        rig.Upright(roll: 9.5); // moved too much
        rig.Advance(600);
        Assert.InRange(rig.Point.Held(), 0, 0.1);
    }

    // ---- words -----------------------------------------------------------------------------------------

    [Fact]
    public void A_word_needs_the_threshold_and_must_not_be_the_apps_own_voice()
    {
        _conductor.Begin(Script);
        _voice.Hear(VoiceCommand.Done, 0.69);
        Assert.Equal("1", _conductor.View.Step!.Id);
        Assert.Equal("Say that again, please.", _voice.Said[^1]);
        var said = _voice.Said.Count;
        _voice.Hear(VoiceCommand.Done, 0.6);
        Assert.Equal(said, _voice.Said.Count); // asks again only after a while
        _voice.Hear(VoiceCommand.Done, 0.2);
        _voice.Hear(VoiceCommand.Done, 0.99, duringSpeech: true);
        Assert.Equal("1", _conductor.View.Step!.Id);

        _conductor.Threshold = 0.55;
        _voice.Hear(VoiceCommand.Done, 0.6);
        Assert.Equal("2", _conductor.View.Step!.Id);
        _conductor.Threshold = 0.1;
        Assert.Equal(TestConductor.MinThreshold, _conductor.Threshold);
        _conductor.Threshold = double.NaN;
        Assert.Equal(TestConductor.DefaultThreshold, _conductor.Threshold);
    }

    [Fact]
    public void Stop_always_stops_first_whatever_is_going_on()
    {
        _voice.Hear(VoiceCommand.Stop, 0.9); // no script at all
        Assert.Single(_stops);
        Assert.StartsWith("voice", _stops[0], StringComparison.Ordinal);

        _conductor.Threshold = TestConductor.MaxThreshold; // the threshold of the other words does not matter
        _conductor.Begin(Script);
        _voice.Hear(VoiceCommand.Stop, 0.5, duringSpeech: true);
        Assert.Equal(2, _stops.Count);
        _conductor.ReadChecklist(["a"], (_, _) => { }, () => null);
        _voice.Hear(VoiceCommand.Stop, 0.6);
        Assert.Equal(3, _stops.Count);

        _voice.Hear(VoiceCommand.Stop, 0.49);
        Assert.Equal(3, _stops.Count);
        Assert.Contains("press Space", _conductor.View.Note, StringComparison.Ordinal);
        _conductor.Do(VoiceCommand.Stop, "button");
        Assert.Equal("button", _stops[^1]);
        Assert.Equal(3, _used.Count(v => v is { Direction: "heard", Text: "stop", Taken: true }));
    }

    [Fact]
    public void Values_are_read_aloud_on_request()
    {
        _conductor.Begin(Script);
        _voice.Hear(VoiceCommand.Angle);
        Assert.Equal("Sideways 3.1, front to back minus 0.4.", _voice.Said[^1]);
        _voice.Hear(VoiceCommand.Wheels);
        Assert.Equal("Wheel A minus 12, wheel B 7, drive 0.", _voice.Said[^1]);
        _voice.Hear(VoiceCommand.Status);
        Assert.Equal("Connected, disarmed, battery 24.6 volts. Step 1 of 4.", _voice.Said[^1]);
        _now = _now with { IsLive = false };
        _voice.Hear(VoiceCommand.Angle);
        Assert.Equal("No live readings.", _voice.Said[^1]);
        Assert.Equal("1", _conductor.View.Step!.Id);
    }

    // ---- the checklist: confirmed by voice, armed by a key ---------------------------------------------------

    [Fact]
    public void Each_point_of_the_checklist_is_confirmed_by_itself_and_arming_is_left_to_the_key()
    {
        _conductor.Begin(Script);
        var ticks = new bool[3];
        string? blocked = null;
        _conductor.ReadChecklist(["Switch in reach.", "Mat.", "Glasses."], (i, on) => ticks[i] = on, () => blocked);
        Assert.Equal("Say ready after each point. Switch in reach.", _voice.Said[^1]);
        _voice.Hear(VoiceCommand.Ready, 0.5); // not sure enough: nothing is confirmed
        Assert.Equal([false, false, false], ticks);
        _voice.Hear(VoiceCommand.Ready);
        Assert.Equal([true, false, false], ticks); // one word, one point
        _voice.Hear(VoiceCommand.Skip);
        Assert.Equal([true, false, false], ticks);
        _voice.Hear(VoiceCommand.Done);
        _voice.Hear(VoiceCommand.Back);
        Assert.Equal([true, false, false], ticks); // taken back
        _voice.Hear(VoiceCommand.Done);
        blocked = "Battery too low.";
        _voice.Hear(VoiceCommand.Done);
        Assert.Equal([true, true, true], ticks);
        Assert.Contains("Battery too low.", _voice.Said[^1], StringComparison.Ordinal);
        blocked = null;
        _voice.Hear(VoiceCommand.Repeat);
        Assert.Equal("All confirmed. Press Enter to arm.", _voice.Said[^1]);
        _voice.Hear(VoiceCommand.Ready); // says the same again, and nothing else
        Assert.Equal("All confirmed. Press Enter to arm.", _voice.Said[^1]);

        var confirmed = _journal.Snapshot().Where(e => e.Message == "Checklist point confirmed at the robot").ToList();
        Assert.Equal(4, confirmed.Count); // the second one twice
        Assert.Contains("1 of 3: Switch in reach. (voice, confidence 0.90)", confirmed[0].Detail, StringComparison.Ordinal);

        _conductor.CloseChecklist();
        Assert.Equal("1", _conductor.View.Step!.Id);
        Assert.False(_conductor.View.Confirming);
        Assert.Empty(_stops);
    }

    /// <summary>The conductor gets functions, not the safety controller: there is nothing on it that could arm or start.</summary>
    [Fact]
    public void It_has_no_way_to_arm_or_start()
    {
        foreach (var type in typeof(TestConductor).Assembly.GetTypes().Where(t => t.Namespace == "BalanceControl.Core.Conductor"))
        {
            var members = type.GetFields(BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic).Select(f => f.FieldType)
                .Concat(type.GetConstructors().SelectMany(c => c.GetParameters()).Select(p => p.ParameterType));
            Assert.DoesNotContain(typeof(SafetyController), members);
        }

        foreach (var file in Directory.EnumerateFiles(Path.Combine(TestVectors.RepoRoot(), "app", "src", "BalanceControl.Core", "Conductor"), "*.cs"))
        {
            var text = File.ReadAllText(file);
            Assert.DoesNotMatch(@"RequestStart|BeginCountdown|SetCountdown|CountdownPress|\.Arm\(|SetSupervised|SetAutoStart|RequestTurn|RequestBelt|RequestCalibration|ReportInput|IBikeLink|DriveFrame", text);
        }
    }

    // ---- the scripts -------------------------------------------------------------------------------------------

    public static TheoryData<string> ScriptIds => [.. TestScript.All.Select(s => s.Id)];

    [Theory]
    [MemberData(nameof(ScriptIds))]
    public void Scripts_are_short_clear_and_never_say_the_stop_word(string id)
    {
        var script = TestScript.All.Single(s => s.Id == id);
        Assert.All([script.Title, script.Source, script.About, script.Needs], t => Assert.False(string.IsNullOrWhiteSpace(t)));
        Assert.Equal(script.Steps.Count, script.Steps.Select(s => s.Id).Distinct().Count());
        Assert.All(script.Steps, step =>
        {
            Assert.InRange(step.Say.Length, 5, 140);
            Assert.True(Words(step.Say) <= 12, $"{id} {step.Id}: {Words(step.Say)} words"); // heard once, with the robot in both hands
            Assert.DoesNotMatch(StopInAnyForm(), step.Say); // the microphone would hear the app say it
            Assert.False(step.Auto && step.Check == StepCheck.None, $"{step.Id} would go on at once");
        });
        Assert.Matches("switch", string.Join(' ', script.Steps.TakeLast(2).Select(s => s.Say)).ToLowerInvariant()); // it ends switched off
    }

    private static int Words(string text) => text.Split(' ', StringSplitOptions.RemoveEmptyEntries).Length;

    [Fact]
    public void The_countdowns_own_instruction_is_as_short() => Assert.InRange(Words(TestConductor.PressForCountdown), 1, 12);

    [Fact]
    public void Every_standing_test_is_there_except_the_one_that_needs_longer_runs()
    {
        Assert.Equal(["bench-b", "bench-c", "bench-e", "bench-f", "lying", "u1", "u2", "u3", "u4", "u5", "u6", "u7", "u8"], TestScript.All.Select(s => s.Id));
        Assert.Equal(3, TestScript.All.Single(s => s.Id == "u1").Steps.Count(s => s.Check == StepCheck.Armed));
        Assert.All(TestScript.All.Where(s => s.Id.StartsWith('u')), s =>
        {
            // Supervised, then armed by hand, then held, in this order, before anything can run.
            var checks = s.Steps.Select(x => x.Check).ToList();
            Assert.True(checks.IndexOf(StepCheck.Supervised) < checks.IndexOf(StepCheck.Armed));
            Assert.True(checks.IndexOf(StepCheck.Armed) < checks.IndexOf(StepCheck.Running));
        });
    }

    [Fact]
    public void The_app_says_halt_when_a_text_has_the_stop_word()
    {
        Assert.Equal("The robot halted by itself. halt, halts, halting.", TestConductor.Speakable("The robot stopped by itself. Stop, stops, stopping."));
        _conductor.Begin(Script with { Steps = [new TestStep { Id = "1", Say = "Press stop." }] });
        Assert.Equal("Press halt.", _voice.Said[^1]);
    }

    // ---- the sound check ---------------------------------------------------------------------------------

    private void SoundTime(int milliseconds)
    {
        for (var t = 0; t < milliseconds; t += 10)
        {
            _time.Advance(TimeSpan.FromMilliseconds(10));
        }
    }

    [Fact]
    public void Before_the_first_count_the_owner_must_have_heard_the_app()
    {
        Assert.Contains("sound check", _conductor.CountdownBlocked(), StringComparison.Ordinal);
        _conductor.BeginSoundCheck();
        Assert.Contains("sound check", _conductor.CountdownBlocked(), StringComparison.Ordinal);
        SoundTime(1500);
        Assert.Equal([TestConductor.SoundWord], _voice.Said);
        SoundTime(10000);
        Assert.Equal(3, _voice.Said.Count); // again and again, until it is answered
        _conductor.AnswerSoundCheck(heard: false);
        Assert.NotNull(_conductor.CountdownBlocked());
        _conductor.BeginSoundCheck();
        _conductor.AnswerSoundCheck(heard: true);
        Assert.Null(_conductor.CountdownBlocked());
        Assert.True(_conductor.Sound.Passed);
        Assert.Null(_conductor.Sound.Result!.Delay); // no microphone heard it: nothing is claimed
        Assert.Empty(_stops);
    }

    [Fact]
    public void The_word_to_its_sound_is_measured_against_the_room()
    {
        var results = new List<SoundCheckResult>();
        _conductor.SoundChecked += (_, r) => results.Add(r);
        _conductor.BeginSoundCheck();
        _voice.Level(20); // the room
        SoundTime(1000);
        for (var word = 0; word < 3; word++)
        {
            Assert.Equal(word + 1, _voice.Said.Count);
            SoundTime(100);
            _voice.Level(25); // still the room
            SoundTime(80 + (word * 40));
            _voice.Level(60); // the word
            _voice.Level(70);
            SoundTime(5000 - 180 - (word * 40));
        }

        _voice.Hear(VoiceCommand.Ready);
        var result = Assert.Single(results);
        Assert.True(result.Heard);
        Assert.InRange(result.Delay!.Value.TotalMilliseconds, 200, 240); // the middle of 180, 220 and 260
        Assert.Contains(_journal.Snapshot(), e => e.Message == "Sound check: heard at the robot" && e.Detail!.Contains("ms from the word", StringComparison.Ordinal));
    }

    [Fact]
    public void A_sound_long_after_the_word_is_not_the_word()
    {
        _conductor.BeginSoundCheck();
        SoundTime(1100);
        SoundTime(2500);
        _voice.Level(90);
        _conductor.AnswerSoundCheck(heard: true);
        Assert.Null(_conductor.Sound.Result!.Delay);
    }

    [Theory]
    [InlineData(0.5, false)]
    [InlineData(0.95, true)]
    public void A_weak_word_or_the_app_s_own_voice_does_not_answer_it(double confidence, bool duringSpeech)
    {
        _conductor.BeginSoundCheck();
        SoundTime(1500);
        _voice.Hear(VoiceCommand.Ready, confidence, duringSpeech);
        Assert.True(_conductor.Sound.Asking);
        Assert.NotNull(_conductor.CountdownBlocked());
        _voice.Hear(VoiceCommand.Stop); // "stop" is a stop here too
        Assert.Single(_stops);
    }

    [Fact]
    public void Without_an_answer_it_ends_and_the_microphone_closes()
    {
        _conductor.BeginSoundCheck();
        SoundTime(500);
        Assert.True(_voice.Listening);
        SoundTime(70000);
        Assert.False(_conductor.Sound.Asking);
        Assert.False(_conductor.Sound.Passed);
        Assert.False(_voice.Listening);
        Assert.Equal(TestConductor.SoundTimes, _voice.Said.Count);
    }

    [Fact]
    public void The_word_is_never_said_into_a_run_or_a_count()
    {
        _status = _status with { IsArmed = true, IsRunning = true };
        _conductor.BeginSoundCheck();
        Assert.False(_conductor.Sound.Asking);
        _status = _status with { IsArmed = false, IsRunning = false };
        _conductor.BeginSoundCheck();
        SoundTime(1500);
        _status = _status with { IsArmed = true, IsRunning = true };
        SoundTime(10000);
        Assert.False(_conductor.Sound.Asking);
        Assert.Single(_voice.Said);
        Assert.NotNull(_conductor.CountdownBlocked());
    }

    [GeneratedRegex(@"\bstop", RegexOptions.IgnoreCase)]
    private static partial Regex StopInAnyForm();
}
