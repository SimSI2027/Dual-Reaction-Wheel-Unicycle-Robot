using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>
/// What the open firmware 2.3.0 added (owner's order F7, 2026-12-23): the black box is fetched after a run with one command that only
/// reads, a pattern chooses the laws, drives curves and roams. Every stop holds as before.
/// </summary>
public sealed class LawsTests
{
    private static readonly IDeviceProfile Uni = UnicycleProfile.Instance;
    private const string Sentence = "I approve the flight day for 2026-12-13"; // the rig's day

    private static UniRig Ready(int version = 230, bool fast = true, TestPattern? pattern = null)
    {
        var rig = new UniRig();
        rig.Open(version);
        (rig.Pages[0], rig.Pages[1], rig.Pages[2]) = ([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25]);
        Assert.True(rig.Safety.SetFastData(fast));
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
        if (pattern is not null)
        {
            Assert.True(rig.Safety.ApprovePattern(pattern, Sentence).Success);
            var on = rig.Safety.SetPattern(pattern);
            Assert.True(on.Success, on.Message);
        }

        rig.OpenFrames.Clear();
        rig.Frames.Clear();
        return rig;
    }

    private static void Start(UniRig rig)
    {
        rig.Upright();
        rig.Advance(400);
        var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        rig.Idle(2500);
        rig.Safety.RequestStart("test");
        for (var i = 0; i < 20 && !rig.Safety.Status.IsRunning; i++)
        {
            rig.Idle(25);
        }

        (rig.WheelA, rig.WheelB) = (12, -12); // it balances
        Assert.True(rig.Safety.Status.IsRunning);
    }

    private static void Down(UniRig rig, int milliseconds = 9000)
    {
        (rig.Roll, rig.Pitch, rig.WheelA, rig.WheelB) = (1.7, -95.0, 0, 0);
        rig.Advance(milliseconds);
    }

    /// <summary>
    /// Hands off the keys. A turn is over two seconds after it began; a wall, if there is one, is felt after <paramref name="wall"/> ms of
    /// one leg forward, and the firmware's flag stays until the stick is released.
    /// </summary>
    private static void Play(UniRig rig, int milliseconds, Func<bool>? until = null, int wall = 0)
    {
        var (turning, forward, seen) = (0, 0, 0);
        for (var t = 0; t < milliseconds && until?.Invoke() != true; t += 25)
        {
            rig.Safety.ReportInput(DriveIntent.None);
            rig.Advance(25);
            turning = (rig.OpenFlags & UnicycleFirmware.FlagTurning) != 0 ? turning + 25 : 0;
            if (turning >= 2000)
            {
                rig.OpenFlags &= ~UnicycleFirmware.FlagTurning;
            }

            var last = rig.Frames.Count > seen ? rig.Frames[^1].Name : null;
            seen = rig.Frames.Count;
            if (last == UniRig.Neutral)
            {
                forward = 0;
                rig.OpenFlags &= ~UnicycleFirmware.FlagBumped;
            }
            else if (last == "forward" || (last is null && forward > 0))
            {
                forward += 25;
                if (wall > 0 && forward >= wall && (rig.OpenFlags & UnicycleFirmware.FlagBumped) == 0)
                {
                    rig.OpenFlags |= UnicycleFirmware.FlagBumped;
                    rig.Tell(FastNoteFrame.WallFelt);
                }
            }
        }
    }

    private static List<string> Order(UniRig rig) =>
        [.. rig.Frames.Concat(rig.OpenFrames).OrderBy(f => f.Time).Select(f => f.Name)
            .Where(n => n is not (UniRig.Neutral or UniRig.Start or UniRig.Stop or "show_flags"))
            .Aggregate(new List<string>(), (list, name) =>
            {
                if (list.Count == 0 || list[^1] != name || name.StartsWith("turn_", StringComparison.Ordinal))
                {
                    list.Add(name);
                }

                return list;
            })];

    // ---- frames ---------------------------------------------------------------------------------------

    [Fact]
    public void The_fetch_reads_only_and_the_laws_are_sixteen_fixed_frames()
    {
        Assert.Equal("7978" + "6200FF" + "E0" + "0A0D", Convert.ToHexString([.. UnicycleFrameCodec.Find(DriveCommand.FetchBox).Bytes]));
        Assert.Equal(16, UnicycleFrameCodec.Frames.Count(f => f.Command.Kind == CommandKind.Law));
        Assert.Equal("7978" + "630012" + Convert.ToHexString([UnicycleFastData.Crc8([0x63, 0x00, 0x12])]) + "0A0D", Convert.ToHexString([.. UnicycleFrameCodec.Find(DriveCommand.Law(1, 2)).Bytes]));
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Law(4, 0)));
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Law(0, 4)));

        // The black box: only to a robot that lies still (the step that reads its pages), only to a recognised open firmware.
        Assert.NotNull(FrameEncoder.Encode(Uni, DriveCommand.FetchBox, setup: true, open: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.FetchBox, open: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.FetchBox, setup: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.FetchBox, supervised: true, open: true));

        // A law: only in a supervised run, only to a recognised open firmware.
        Assert.NotNull(FrameEncoder.Encode(Uni, DriveCommand.Law(3, 3), supervised: true, open: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Law(3, 3), open: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Law(3, 3), supervised: true));
        Assert.False(DriveCommand.FetchBox.IsAction);
        Assert.False(DriveCommand.Law(1, 1).IsAction);

        // 2.4.0 (the owner's order F8): one slot at a time, 0 to 5, and "I hold it"; they read only, as the whole fetch does.
        for (var slot = 0; slot < UnicycleFrameCodec.BoxSlots; slot++)
        {
            byte[] one = [0x62, 0x00, (byte)slot];
            Assert.Equal(Convert.ToHexString([0x79, 0x78, .. one, UnicycleFastData.Crc8(one), 0x0A, 0x0D]), Convert.ToHexString([.. UnicycleFrameCodec.Find(DriveCommand.FetchSlot(slot)).Bytes]));
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.FetchSlot(slot), supervised: true, open: true));
            Assert.False(DriveCommand.FetchSlot(slot).IsAction);
        }

        Assert.Equal("7978" + "6200FD" + Convert.ToHexString([UnicycleFastData.Crc8([0x62, 0x00, 0xFD])]) + "0A0D", Convert.ToHexString([.. UnicycleFrameCodec.Find(DriveCommand.BoxFetched).Bytes]));
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.FetchSlot(6)));
        Assert.Equal(8, UnicycleFrameCodec.Frames.Count(f => f.Command.Kind == CommandKind.FetchBox));

        // Every other argument of the two commands stays forbidden: a slot that is none, the end of a fetch, a law that does not exist.
        foreach (var (command, argument) in new[] { (0x62, 0x0006), (0x62, 0x00FE), (0x62, 0x0100), (0x63, 0x0004), (0x63, 0x0040), (0x63, 0x0100), (0x63, 0x00FF) })
        {
            byte[] body = [(byte)command, (byte)(argument >> 8), (byte)argument];
            Assert.NotNull(Uni.ForbiddenReason([0x79, 0x78, .. body, UnicycleFastData.Crc8(body), 0x0A, 0x0D]));
        }
    }

    [Fact]
    public void The_frames_of_the_black_box_and_the_notes_read_as_the_shared_vectors_say()
    {
        var vectors = TestVectors.Unicycle.GetProperty("fast_data");
        foreach (var v in vectors.GetProperty("box").EnumerateArray())
        {
            var frame = Assert.IsType<FastBoxFrame>(UnicycleFastData.Decode(Convert.FromHexString(v.GetProperty("hex").GetString()!)));
            Assert.Equal(v.GetProperty("part").GetInt32(), frame.Part);
            Assert.Equal(v.GetProperty("hex").GetString(), frame.Hex);
            Assert.Equal(v.TryGetProperty("slot", out var slot) ? slot.GetInt32() : -1, frame.Slot);
            Assert.Equal(v.TryGetProperty("records", out var records) ? records.GetInt32() : 0, frame.Records);
            Assert.Equal(v.TryGetProperty("last", out var last) && last.GetInt32() != 0, frame.Last);
        }

        var head = vectors.GetProperty("box")[0];
        int N(System.Text.Json.JsonElement v, string name) => v.GetProperty(name).GetInt32();
        Assert.Equal(head.GetProperty("hex").GetString(), Convert.ToHexString(UnicycleFastData.BoxHead(
            N(head, "slot"), N(head, "box_kind"), N(head, "variant"), N(head, "records"), N(head, "last_tick"), N(head, "before"), N(head, "reason"), N(head, "run"), N(head, "turn_law"), N(head, "drive_law"))));
        var end = vectors.GetProperty("box")[2];
        Assert.Equal(end.GetProperty("hex").GetString(), Convert.ToHexString(UnicycleFastData.BoxTail(N(end, "slot"), N(end, "last") != 0, N(end, "frames"), N(end, "crc"), N(end, "bytes"))));
        Assert.Equal(0x29B1, UnicycleFastData.Crc16("123456789"u8)); // CRC-16/CCITT-FALSE

        foreach (var v in vectors.GetProperty("note_frames").EnumerateArray())
        {
            var note = Assert.IsType<FastNoteFrame>(UnicycleFastData.Decode(Convert.FromHexString(v.GetProperty("hex").GetString()!)));
            Assert.Equal((N(v, "tick"), N(v, "what"), N(v, "turn_law"), N(v, "drive_law"), N(v, "a"), N(v, "b")), (note.Tick, note.What, note.TurnLaw, note.DriveLaw, note.A, note.B));
            Assert.Equal(v.GetProperty("hex").GetString(), Convert.ToHexString(UnicycleFastData.Note(note.Tick, note.What, note.TurnLaw, note.DriveLaw, note.A, note.B)));
        }

        foreach (var v in vectors.GetProperty("unknown").EnumerateArray())
        {
            Assert.Null(UnicycleFastData.Decode(Convert.FromHexString(v.GetString()!)));
        }
    }

    // ---- the black box -------------------------------------------------------------------------------

    [Fact]
    public void After_a_run_the_black_box_is_fetched_once_and_counted()
    {
        using var rig = Ready();
        Start(rig);
        rig.Idle(3000);
        Assert.DoesNotContain(rig.OpenFrames, f => f.Name == "fetch_box"); // never in a run
        rig.Safety.EmergencyStop("test");
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Advance(500);
        Assert.Contains("fetched once the robot lies still", rig.Safety.Status.BlackBoxNote, StringComparison.Ordinal);
        rig.Advance(4000); // it still stands in his hands: nothing is asked
        Assert.DoesNotContain(rig.OpenFrames, f => f.Name == "fetch_box");

        Down(rig, 12_000);
        Assert.Single(rig.OpenFrames, f => f.Name == "fetch_box");
        var box = rig.Telemetry.Snapshot().Box!;
        Assert.Equal(1, box.Fetches);
        Assert.Equal(90, box.Records); // 60 and 30
        Assert.Equal(12 + 96 + 48, box.Frames); // six heads and ends, and ten bytes of 16 in every frame of data
        Assert.Contains("Black box stored with the recording: 90 records", rig.Safety.Status.BlackBoxNote, StringComparison.Ordinal);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Black box stored with the recording");
        Assert.Null(rig.Safety.Status.Alert);
        Assert.Equal(0, rig.Telemetry.Snapshot().MalformedCount);
        rig.Advance(20_000);
        Assert.Single(rig.OpenFrames, f => f.Name == "fetch_box"); // once a run
        rig.AssertGaps();
    }

    [Theory]
    [InlineData(220, true)]
    [InlineData(230, false)]
    public void An_older_firmware_or_one_without_its_support_is_never_asked(int version, bool support)
    {
        using var rig = Ready(version);
        Start(rig);
        rig.Idle(2000);
        rig.Safety.EmergencyStop("test");
        if (!support)
        {
            rig.Advance(1000);
            rig.Safety.Disarm("test");
            Assert.True(rig.Safety.SetOpenFirmware(false));
        }

        Down(rig, 15_000);
        Assert.DoesNotContain(rig.OpenFrames, f => f.Name == "fetch_box");
        Assert.Null(rig.Telemetry.Snapshot().Box);
    }

    [Fact]
    public void A_black_box_that_does_not_come_is_asked_for_once_more_and_then_left()
    {
        using var rig = Ready();
        rig.BoxUnheard = true;
        Start(rig);
        rig.Idle(2000);
        rig.Safety.EmergencyStop("test");
        Down(rig, 25_000);
        Assert.Equal(SafetyController.BoxAsksMost, rig.OpenFrames.Count(f => f.Name == "fetch_box"));
        Assert.Contains("did not send its black box", rig.Safety.Status.BlackBoxNote, StringComparison.Ordinal);
        Assert.Null(rig.Safety.Status.Lockout); // it blocks nothing
        Assert.True(rig.Safety.Status.StopConfirmed);
    }

    [Fact]
    public void A_fetch_that_breaks_off_is_asked_for_again_and_what_came_is_kept()
    {
        using var rig = Ready();
        rig.BoxBreaksAfter = 40;
        Start(rig);
        rig.Idle(2000);
        rig.Safety.EmergencyStop("test");
        Down(rig, 27_000);
        Assert.Equal(2, rig.OpenFrames.Count(f => f.Name == "fetch_box"));
        Assert.Equal(1, rig.Telemetry.Snapshot().Box!.Fetches);
        Assert.Equal(40 + 156, rig.Telemetry.Snapshot().Box!.Frames);
        Assert.Contains("stored with the recording", rig.Safety.Status.BlackBoxNote, StringComparison.Ordinal);
    }

    [Fact]
    public void While_a_black_box_arrives_the_released_stick_keeps_the_link_and_a_stop_goes_first()
    {
        // Flight 1 (2026-12-24): the robot ends a fetch 3 s after the last frame it got, and every box broke off there.
        using var rig = Ready();
        rig.BoxUnheard = true; // the fetch stays open
        Start(rig);
        rig.Idle(2000);
        rig.Safety.EmergencyStop("test");
        for (var i = 0; i < 300 && !rig.OpenFrames.Any(f => f.Name == "fetch_box"); i++)
        {
            Down(rig, 100);
        }

        var asked = rig.OpenFrames.Single(f => f.Name == "fetch_box").Time;
        Down(rig, 2500);
        var kept = Assert.Single(rig.Frames, f => f.Time > asked); // one every 2 s, and nothing but the released stick
        Assert.Equal("neutral", kept.Name);
        Assert.InRange((kept.Time - asked).TotalSeconds, SafetyController.BoxKeep.TotalSeconds, 2.5);

        var pressed = rig.Time.GetUtcNow();
        rig.Safety.EmergencyStop("test");
        Down(rig, 600);
        Assert.Equal("stop", rig.Frames.Concat(rig.OpenFrames).Where(f => f.Time >= pressed).OrderBy(f => f.Time).First().Name);
        rig.AssertGaps();
    }

    // ---- the laws, in a pattern ---------------------------------------------------------------------

    [Fact]
    public void A_flight_pattern_needs_2_3_0_and_one_typed_sentence_covers_the_day()
    {
        using var old = Ready(220);
        Assert.True(old.Safety.ApprovePattern(TestPattern.FlightTurns, Sentence).Success);
        var refused = old.Safety.SetPattern(TestPattern.FlightTurns);
        Assert.False(refused.Success);
        Assert.Contains("2.3.0", refused.Message, StringComparison.Ordinal);

        using var rig = Ready();
        foreach (var pattern in TestPattern.Flight)
        {
            Assert.True(pattern.NeedsLaws);
            Assert.Equal(pattern.UsesZone ? TestPattern.DayRunLimit : pattern.HasBlocks ? TestPattern.LongRunLimit : TimeSpan.FromSeconds(420), pattern.RunLimit); // 12 minutes for runs in blocks only (the owner's approval F25); 45 for the one run that has a safe zone (F32)
            Assert.False(rig.Safety.IsPatternApproved(pattern));
            Assert.False(rig.Safety.SetPattern(pattern).Success);
        }

        Assert.False(rig.Safety.ApprovePattern(TestPattern.FlightRoam, "I approve the flight day for 2026-12-12").Success); // another day
        Assert.True(rig.Safety.ApprovePattern(TestPattern.FlightTurns, Sentence + ".").Success);
        Assert.All(TestPattern.Flight, p => Assert.True(rig.Safety.IsPatternApproved(p)));
        Assert.False(rig.Safety.IsPatternApproved(TestPattern.DataDay)); // its own sentence
        Assert.True(rig.Safety.SetPattern(TestPattern.FlightRoamFast).Success);
        Assert.False(TestPattern.BenchDay6.NeedsLaws || TestPattern.DataDay.NeedsLaws);

        // No step of a flight pattern is anything but: stand, a direction, a fixed turn, a law that exists, roam, come home, a distance of at most 2.1 m.
        foreach (var step in TestPattern.Flight.SelectMany(p => p.Steps))
        {
            Assert.True(step.Action switch
            {
                PatternAction.Turn => UnicycleFrameCodec.Turns.Contains(step.Amount) || UnicycleFrameCodec.PatternTurns.Contains(step.Amount),
                PatternAction.Distance => Math.Abs(step.Amount) is >= 1 and <= UnicycleFrameCodec.MostQuarters && step.For == TimeSpan.Zero,
                PatternAction.Law => (step.Amount >> 4) < 4 && (step.Amount & 15) < 4,
                PatternAction.Drive => Math.Abs(step.Amount) == 1 && Math.Abs(step.Side) <= 1 && step.For <= TimeSpan.FromSeconds(14),
                PatternAction.Home => step.For == TimeSpan.Zero && step.Amount == 0,
                PatternAction.Lab => step.Amount is >= 1 and <= UnicycleFrameCodec.LabPrograms, // 3.1.0, the owner's approval F20: the lab, the hold it kept, arcs and their radius
                PatternAction.Kept => step.Amount == 0 && step.For == TimeSpan.Zero,
                PatternAction.Rolled => step.Amount == 0 && step.For <= TimeSpan.FromSeconds(240), // (3.8.0, F29: an arc in rounds takes minutes)
                // 3.8.0, the owner's approval F29: a rule as a dial within its bounds, a side of the landing, or every rule as built
                // (3.9.1, F32: a side of the landing told with 0 is the safe zone's own side, which is never wider than the landing: SafetyController.Lab.cs)
                PatternAction.Dial when (step.Amount >> 8) is >= 12 and <= 15 && (step.Amount & 0xFF) == 0 => step.For == TimeSpan.Zero && step.Wider is 0 or SafeZone.WalkWider,
                PatternAction.Walk => step.For == TimeSpan.Zero && step.Amount >= -1 && step.Amount < SafeZone.Legs.Count, // 3.9.1, the owner's order F32: the safe zone run, leg by leg
                PatternAction.AskHome => step.For == TimeSpan.FromSeconds(5), // ... and "Am I home and straight?"
                PatternAction.Dial => step.For == TimeSpan.Zero
                    && UnicycleFrameCodec.ForbiddenReason(UnicycleFrameCodec.Find(BalanceControl.Core.Protocol.DriveCommand.Dial(step.Amount >> 8, step.Amount & 0xFF)).Bytes.ToArray()) is null,
                PatternAction.Radius => UnicycleFrameCodec.ArcRadii.Contains(step.Amount) || UnicycleFrameCodec.RingRadii.Contains(step.Amount), // (3.9.1, F32: the ring of 45 cm down to 15)
                PatternAction.Roll => Math.Abs(step.Amount) is >= 1 and <= UnicycleFrameCodec.MostQuarters && step.For <= TimeSpan.FromSeconds(3), // 3.3.0 (F24): back as well, and as a new order in the middle of a drive
                PatternAction.Hold => step.Amount is 2 or 4 or 5 or 6 or 7 or 8 or 9 or 10 or 11, // (3.9.1, F32: the map and the ring) (3.9.0, F30: silk) (3.8.0, F29: the fence's ride) (3.4.0, F25: the set that rides; 3.5.0, F26: its arcs under the law; 3.6.0, F27: room to catch itself; 3.7.0, F28: the set that leans)
                // 3.7.0, the owner's approval F28: a limit run's lean (front to back 8 to 26 deg, into an arc 8 to 22, a tip of 0.5 to 10 deg), its end, or 80 % of what a ladder held
                PatternAction.Limit => step.For == TimeSpan.Zero && (step.OfLadder is not null ? step.Amount is 0x100 or 0x200 : step.Amount == 0
                    || UnicycleFrameCodec.ForbiddenReason(UnicycleFrameCodec.Find(BalanceControl.Core.Protocol.DriveCommand.Limit(step.Amount >> 8, step.Amount & 0xFF)).Bytes.ToArray()) is null),
                PatternAction.Pwm => step.Amount is 10 or 20 or 0 && step.For == TimeSpan.Zero, // 0: as the rest of the flight has it, 10 or 20 (SafetyController.ChooseRestPwm takes nothing else); "for a comparison by ear"
                PatternAction.Push => step.Amount == 0 && step.For <= TimeSpan.FromSeconds(1),
                PatternAction.Arc => UnicycleFrameCodec.Turns.Contains(step.Amount) || UnicycleFrameCodec.PatternTurns.Contains(step.Amount),
                _ => step.For > TimeSpan.Zero,
            }, step.Text);
        }
    }

    [Fact]
    public void The_turns_pattern_tries_each_turning_law_on_the_same_six_turns()
    {
        using var rig = Ready(pattern: TestPattern.FlightTurns);
        Assert.Equal(TimeSpan.FromSeconds(420), rig.Safety.Status.RunLimit);
        Start(rig);
        Play(rig, 420_000, () => !rig.Safety.Status.IsRunning);
        string[] six = ["turn_left_90", "turn_right_90", "turn_left_45", "turn_right_45", "turn_left_90", "turn_right_90"];
        Assert.Equal(["law_00", .. six, "law_10", .. six, "law_20", .. six, "law_30", .. six, "law_11"], Order(rig));
        Assert.Equal(0x11, rig.Laws);
        Assert.Equal("turns brisk, drives dash", rig.Safety.Status.Laws); // the names of 2.5.0
        Assert.Contains("run 1 of 3", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        Assert.Equal(StoppedBy.App, rig.Safety.Status.LastRun!.By);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Fast data stays at 25 a second"); // flight 1: at 50 the link lost answers
        Assert.Equal(5, rig.Journal.Snapshot().Count(e => e.Message == "Laws chosen")); // each confirmed by the robot, sent once
        Assert.Equal(5, rig.OpenFrames.Count(f => f.Name.StartsWith("law_", StringComparison.Ordinal)));
        rig.AssertGaps();
    }

    [Fact]
    public void A_law_the_robot_does_not_confirm_is_sent_three_times_and_the_pattern_goes_on()
    {
        using var rig = Ready(fast: false, pattern: TestPattern.FlightTurns); // without the fast data it cannot tell
        Start(rig);
        Play(rig, 30_000);
        Assert.Equal(SafetyController.LawSendsMost, rig.OpenFrames.Count(f => f.Name == "law_00"));
        Assert.Contains(rig.OpenFrames, f => f.Name == "turn_left_90");
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Laws chosen: not confirmed");
        Assert.True(rig.Safety.Status.IsRunning);
    }

    [Fact]
    public void Space_ends_a_flight_pattern_at_once_and_nothing_more_of_it_is_sent()
    {
        using var rig = Ready(pattern: TestPattern.FlightDrives);
        Start(rig);
        Play(rig, 12_000);
        Assert.Contains(rig.Frames, f => f.Name == "forward");
        rig.Safety.EmergencyStop("Space");
        var at = rig.Time.GetUtcNow();
        Play(rig, 20_000);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.DoesNotContain(rig.Frames.Concat(rig.OpenFrames), f => f.Time > at && f.Name is not (UniRig.Stop or UniRig.Neutral or "show_flags"));
        Assert.Equal(UniRig.Stop, rig.Frames.First(f => f.Time >= at).Name);
    }

    [Fact]
    public void A_drive_that_the_robot_ends_by_itself_is_released_at_once()
    {
        using var rig = Ready(pattern: TestPattern.FlightDrives);
        Start(rig);
        Play(rig, 40_000, () => rig.Frames.Count(f => f.Name == "back") > 0, wall: 3000);
        var first = rig.Frames.First(f => f.Name == "forward").Time;
        var last = rig.Frames.Last(f => f.Name == "forward").Time;
        Assert.InRange((last - first).TotalSeconds, 2.5, 3.3); // not its 8 s: the wall came after 3
        var released = rig.Frames.First(f => f.Name == UniRig.Neutral && f.Time > last);
        Assert.InRange((released.Time - first).TotalSeconds, 3.0, 3.6);
        Assert.True(rig.Safety.Status.IsRunning);
    }

    [Fact]
    public void A_drive_of_a_flight_pattern_waits_for_calm_reaction_wheels_but_not_for_ever()
    {
        using var rig = Ready(pattern: TestPattern.FlightDrives);
        Start(rig);
        (rig.WheelA, rig.WheelB) = (55, 48); // wound up, as a drive before leaves them
        Play(rig, 14_000, () => rig.Frames.Any(f => f.Name == "forward"));
        Assert.DoesNotContain(rig.Frames, f => f.Name == "forward"); // 8 s of standing, the law, and not yet 10 s of waiting
        (rig.WheelA, rig.WheelB) = (20, 12);
        Play(rig, 3000, () => rig.Frames.Any(f => f.Name == "forward"));
        var first = rig.Frames.First(f => f.Name == "forward").Time;
        (rig.WheelA, rig.WheelB) = (60, 55); // the drive winds them up: it goes on all the same
        Play(rig, 26_000, () => rig.Frames.Any(f => f.Name == "back"));
        var last = rig.Frames.Last(f => f.Name == "forward").Time;
        Assert.InRange((last - first).TotalSeconds, 7.0, 8.2);
        var back = rig.Frames.First(f => f.Name == "back").Time; // 4 s of standing, then at most 10 s for wheels that stay fast
        Assert.InRange((back - last).TotalSeconds, 13.0, 15.5);
        Assert.True(rig.Safety.Status.IsRunning);
    }

    [Fact]
    public void A_curve_is_held_for_its_whole_time()
    {
        using var rig = Ready(pattern: TestPattern.FlightCurves);
        Start(rig);
        (rig.WheelA, rig.WheelB) = (12, -12);
        Play(rig, 30_000, () => rig.Frames.Any(f => f.Name == "forward_right"));
        var held = rig.Frames.Where(f => f.Name == "forward_left").ToList();
        Assert.InRange((held[^1].Time - held[0].Time).TotalSeconds, 4.3, 5.1); // 2.2.0 and the app's own rule would have let go after 0.6 s
        Assert.DoesNotContain(rig.Journal.Snapshot(), e => e.Message == "Turn released by the app");
        Assert.Equal(0x11, rig.Laws);
    }

    [Fact]
    public void With_the_first_driving_law_a_held_turn_is_still_released_by_the_app()
    {
        using var rig = Ready();
        Start(rig);
        rig.Idle(3000);
        rig.Hold(new DriveIntent(1, 1), 1500);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Turn released by the app");
    }

    // ---- roam ------------------------------------------------------------------------------------------

    [Fact]
    public void Roam_drives_long_and_short_legs_with_a_quarter_turn_left_between_them()
    {
        using var rig = Ready(pattern: TestPattern.FlightRoam);
        Start(rig);
        Play(rig, 420_000, () => !rig.Safety.Status.IsRunning);
        var order = Order(rig);
        Assert.Equal("law_31", order[0]); // turns that keep their wheels, the stride
        Assert.Equal("law_11", order[^1]); // and as it was, at the end
        Assert.True(order.Count > 20, string.Join(' ', order));
        for (var i = 1; i < order.Count - 1; i++)
        {
            Assert.Equal(i % 2 == 1 ? "forward" : "turn_left_90", order[i]); // nothing else: no other direction, angle or command
        }

        // The legs: 8 s along the floor, 2.5 s across it, in turn.
        var legs = new List<double>();
        DateTimeOffset? from = null, to = null;
        foreach (var f in rig.Frames.OrderBy(f => f.Time))
        {
            if (f.Name == "forward")
            {
                (from, to) = (from ?? f.Time, f.Time);
            }
            else if (from is not null && f.Name == UniRig.Neutral)
            {
                legs.Add((f.Time - from.Value).TotalSeconds);
                from = null;
            }
        }

        Assert.All(legs.Where((_, i) => i % 2 == 0), s => Assert.InRange(s, 4.9, 5.4));
        Assert.All(legs.Where((_, i) => i % 2 == 1), s => Assert.InRange(s, 2.4, 2.9));
        Assert.Equal(StoppedBy.App, rig.Safety.Status.LastRun!.By);
        Assert.Contains("run 1 of 3", rig.Safety.Status.PatternText, StringComparison.Ordinal);
        rig.AssertGaps();
    }

    [Fact]
    public void Roam_lets_go_at_a_wall_waits_and_turns()
    {
        using var rig = Ready(pattern: TestPattern.FlightRoam);
        Start(rig);
        Play(rig, 60_000, () => rig.OpenFrames.Any(f => f.Name == "turn_left_90"), wall: 2000);
        var first = rig.Frames.First(f => f.Name == "forward").Time;
        var last = rig.Frames.Last(f => f.Name == "forward").Time;
        var turn = rig.OpenFrames.First(f => f.Name == "turn_left_90").Time;
        Assert.InRange((last - first).TotalSeconds, 1.6, 2.3); // the wall, not the leg's 8 s
        Assert.InRange((turn - last).TotalSeconds, 2.5, 4.5); // the robot rolls back and stands first
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Roam: leg 1 ended" && e.Detail!.Contains("by itself", StringComparison.Ordinal));
    }

    [Fact]
    public void Roam_gives_up_when_the_robot_refuses_its_turns()
    {
        using var rig = Ready(pattern: TestPattern.FlightRoam);
        rig.RefusesTurn = true;
        Start(rig);
        Play(rig, 120_000, () => !rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Equal(SafetyController.RoamTriesMost, rig.OpenFrames.Count(f => f.Name == "turn_left_90"));
        Assert.Contains("were not made", rig.Safety.Status.PatternText, StringComparison.Ordinal);
    }
}
