using System.Text;
using System.Text.Json;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The open firmware's fast data over Bluetooth (docs/firmware-spec/02-protocol.md, PR-19; firmware 2.0.4 on): runs are made without
/// the USB cable, so the heading, the wheel speeds and the motor commands come between the status lines. The app asks for them with a
/// frame it already had, and nothing about the status line or the stop rules changes.
/// </summary>
public sealed class FastDataTests
{
    private const string Line = "  A:3.1B:1.0C:24.60VD:12E:-12F:0G5H2I0J0K0; ";

    private static JsonElement Vectors => TestVectors.Unicycle.GetProperty("fast_data");

    // ---- the frames -------------------------------------------------------------------------------

    [Fact]
    public void The_shared_frames_are_read_with_their_values_and_built_again_byte_for_byte()
    {
        var (count, laws) = (0, 0);
        foreach (var vector in Vectors.GetProperty("frames").EnumerateArray())
        {
            var bytes = Convert.FromHexString(vector.GetProperty("hex").GetString()!);
            double N(string name) => vector.GetProperty(name).GetDouble();
            count++;
            if (vector.GetProperty("kind").GetString() == "state")
            {
                var state = Assert.IsType<FastStateFrame>(UnicycleFastData.Decode(bytes));
                Assert.Equal((N("tick"), N("mode"), N("reason"), N("battery_v"), N("heading"), N("est_roll"), N("est_pitch"), N("late")),
                    (state.Tick, state.Mode, state.Reason, state.Battery, state.Heading, state.BalanceRoll, state.BalancePitch, state.Late));
                Assert.Equal(bytes, UnicycleFastData.State(state.Tick, state.Mode, state.Reason, state.Battery, state.Heading, state.BalanceRoll, state.BalancePitch, state.Late));
            }
            else if (vector.GetProperty("kind").GetString() == "law")
            {
                var law = Assert.IsType<FastLawFrame>(UnicycleFastData.Decode(bytes));
                Assert.Equal((N("phase"), N("asked"), N("phase_s"), N("sweeps"), N("to_go"), N("plan_common"), N("plan_speed")),
                    (law.Phase, law.Asked, law.PhaseSeconds, law.Sweeps, law.ToGo, law.PlanCommon, law.PlanSpeed));
                Assert.Equal(N("grip"), law.Grip, 6);
                Assert.Equal(N("creep"), law.Creep, 6);
                Assert.Equal(N("stop_cost"), law.StopCost, 6);
                Assert.Equal(N("gentle"), law.Gentle, 6);
                Assert.Equal(N("strength"), law.Strength, 6);
                Assert.Equal((N("steering"), N("tyre")), (law.Steering, law.Tyre));
                Assert.Equal(bytes, UnicycleFastData.Law(law));
                laws++;
            }
            else
            {
                var wide = Vectors.GetProperty("wide").GetBoolean(); // 3.7.0: the leans in steps of 0.02°
                var data = Assert.IsType<FastDataFrame>(UnicycleFastData.Decode(bytes, wide));
                Assert.Equal((N("every"), N("count"), N("roll"), N("pitch"), N("heading_part"), N("fly_a"), N("fly_b"), N("drive"), N("pwm_a"), N("pwm_b"), N("pwm_c")),
                    (data.Every, data.Count, data.Roll, data.Pitch, data.HeadingPart, data.FlyA, data.FlyB, data.Drive, data.PwmA, data.PwmB, data.PwmC));
                Assert.Equal(bytes, UnicycleFastData.Data(data.Every, data.Count, data.Roll, data.Pitch, data.HeadingPart, data.FlyA, data.FlyB, data.Drive, data.PwmA, data.PwmB, data.PwmC, wide));
                Assert.Equal(data.Roll / 2, Assert.IsType<FastDataFrame>(UnicycleFastData.Decode(bytes)).Roll, 6); // read as an older firmware's: half
                Assert.Equal(200 / data.Every, data.PerSecond);
            }
        }

        Assert.True(count >= 8);
        Assert.True(laws >= 2); // the law frame of 2.1.1, once as the law tells it and once with every field at its end
        Assert.Equal(UnicycleFastData.Size, Vectors.GetProperty("size").GetInt32());
        Assert.All(Vectors.GetProperty("damaged").EnumerateArray(), bad => Assert.Null(UnicycleFastData.Decode(Convert.FromHexString(bad.GetString()!))));
    }

    /// <summary>3.7.0: the decoder takes the leans in steps of 0.02° once a status line showed that version on the fourth page, and in 0.01° again after an older one.</summary>
    [Fact]
    public void The_leans_are_read_by_the_firmware_s_version()
    {
        var decoder = new UnicycleStatusDecoder();
        var frame = UnicycleFastData.Data(4, 250, 24.0, -18.5, 0, 0, 0, 0, 0, 0, 0, wide: true);
        static byte[] Page(int version) => Encoding.ASCII.GetBytes(string.Create(System.Globalization.CultureInfo.InvariantCulture, $"  A:3.1B:1.0C:24.60VD:0E:0F:0G310H100I{version}J0K2; "));
        var old = Assert.Single(Feed(decoder, [.. Page(360), .. frame]).OfType<FastDataFrame>());
        Assert.Equal((12.0, -9.25), (old.Roll, old.Pitch));
        var lean = Assert.Single(Feed(decoder, [.. Page(370), .. frame]).OfType<FastDataFrame>());
        Assert.Equal((24.0, -18.5), (lean.Roll, lean.Pitch));
        var gains = Assert.Single(Feed(decoder, [.. Encoding.ASCII.GetBytes("  A:3.1B:1.0C:24.60VD:0E:0F:0G40H390I64J25K30; "), .. frame]).OfType<FastDataFrame>());
        Assert.Equal(24.0, gains.Roll); // another page says nothing of the version
    }

    [Fact]
    public void What_does_not_fit_a_field_is_held_at_its_end_as_the_firmware_does()
    {
        var lying = Assert.IsType<FastDataFrame>(UnicycleFastData.Decode(UnicycleFastData.Data(4, 7, 1.7, -95.0, 400.0, 300, -300, 100, 9000, -9000, 9000)));
        Assert.Equal((1.7, -20.47, 127.75, -127.75, 63.75, 3528, -3528, 6048), (lying.Roll, lying.Pitch, lying.FlyA, lying.FlyB, lying.Drive, lying.PwmA, lying.PwmB, lying.PwmC));
        Assert.Equal(400.0 - (2 * UnicycleFastData.HeadingRound), lying.HeadingPart, 2);
        var far = Assert.IsType<FastDataFrame>(UnicycleFastData.Decode(UnicycleFastData.Data(4, 7, 28.3, -95.0, 0, 0, 0, 0, 0, 0, 0, wide: true), wide: true));
        Assert.Equal((28.3, -40.94), (far.Roll, far.Pitch)); // 3.7.0: a limit run's 30° fit
        var back = Assert.IsType<FastDataFrame>(UnicycleFastData.Decode(UnicycleFastData.Data(8, 33, 0, 0, -10.0, 0, 0, 0, 0, 0, 0)));
        Assert.Equal((8, 1, UnicycleFastData.HeadingRound - 10.0), (back.Every, back.Count, back.HeadingPart));
    }

    // ---- in the stream ----------------------------------------------------------------------------

    private static List<TelemetryPacket> Feed(UnicycleStatusDecoder decoder, byte[] stream, int piece = 20)
    {
        var packets = new List<TelemetryPacket>();
        foreach (var part in stream.Chunk(piece))
        {
            packets.AddRange(decoder.Decode(part));
        }

        return packets;
    }

    private static byte[] Bytes(params object[] parts) =>
        [.. parts.SelectMany(p => p as byte[] ?? Encoding.ASCII.GetBytes((string)p))];

    [Theory]
    [InlineData(20)]
    [InlineData(1)]
    [InlineData(7)]
    [InlineData(64)]
    public void Frames_between_the_lines_are_taken_out_and_the_lines_stay_whole(int piece)
    {
        var decoder = new UnicycleStatusDecoder();
        var stream = Bytes(Line,
            UnicycleFastData.State(1000, 2, 0, 24.6, 400.0, 3.4, 1.1, 0),
            UnicycleFastData.Data(4, 250, 3.12, 1.05, 400.1, 12.25, -12.5, 0.5, 560, -560, 96), Line,
            UnicycleFastData.Data(4, 251, 3.14, 1.04, 400.3, 12, -12, 0, 560, -560, 96),
            UnicycleFastData.Data(4, 253, 3.13, 1.03, 410.0, 12, -12, 0, 560, -560, 96), Line);
        var packets = Feed(decoder, stream, piece);

        Assert.Equal(3, packets.OfType<FastPacket>().Count());
        Assert.All(packets.OfType<FastPacket>(), line => Assert.Equal((3.1, 1.0, 12, -12), (line.Roll, line.Pitch, line.Wheel, line.WheelB)));
        Assert.Empty(packets.OfType<MalformedPacket>());
        Assert.Empty(packets.OfType<DamagedFramePacket>());
        var state = Assert.Single(packets.OfType<FastStateFrame>());
        Assert.Equal((1000, 2, 24.6, 400.0, 3.4, 1.1), (state.Tick, state.Mode, state.Battery, state.Heading, state.BalanceRoll, state.BalancePitch));
        var data = packets.OfType<FastDataFrame>().ToList();
        Assert.Equal([1000, 1004, 1012], data.Select(d => d.Tick!.Value));           // the robot's own count of control steps
        Assert.Equal([400.1, 400.3, 410.0], data.Select(d => d.Heading!.Value));       // in full: the frame has it modulo 163.84
        Assert.Equal([0, 0, 1], data.Select(d => d.Lost));                             // frame 252 is missing
        Assert.Equal((3.12, 1.05, 12.25, -12.5, 0.5, 560, -560, 96), (data[0].Roll, data[0].Pitch, data[0].FlyA, data[0].FlyB, data[0].Drive, data[0].PwmA, data[0].PwmB, data[0].PwmC));
    }

    /// <summary>The law frame of 2.1.1 takes a state frame's place: it is read, placed at the data frame before it, and is no damage and no line.</summary>
    [Fact]
    public void A_law_frame_is_read_and_placed_at_the_data_frame_before_it()
    {
        var decoder = new UnicycleStatusDecoder();
        var told = new FastLawFrame(6, 8, 0.7, 1, -42.5, -118, 0, 1.2125, 0.9, 1.29, 1, 0.87, 6.1, 1.3);
        var packets = Feed(decoder, Bytes(Line,
            UnicycleFastData.State(1000, 2, 0, 24.6, 400.0, 3.4, 1.1, 0),
            UnicycleFastData.Data(4, 250, 3.12, 1.05, 400.1, 12.25, -12.5, 0.5, 560, -560, 96),
            UnicycleFastData.Law(told), Line,
            UnicycleFastData.Data(4, 251, 3.14, 1.04, 400.3, 12, -12, 0, 560, -560, 96), Line), 7);

        var law = Assert.Single(packets.OfType<FastLawFrame>());
        Assert.Equal(told with { Tick = 1000 }, law);
        Assert.Equal([1000, 1004], packets.OfType<FastDataFrame>().Select(d => d.Tick!.Value)); // the steps go on as if it were not there
        Assert.Equal([0, 0], packets.OfType<FastDataFrame>().Select(d => d.Lost));
        Assert.Empty(packets.OfType<MalformedPacket>());
        Assert.Empty(packets.OfType<DamagedFramePacket>());
        Assert.Equal(3, packets.OfType<FastPacket>().Count());

        // Before any data frame was placed it has no step, and it is still read.
        Assert.Null(Assert.Single(Feed(new UnicycleStatusDecoder(), UnicycleFastData.Law(told), 13).OfType<FastLawFrame>()).Tick);
    }

    [Fact]
    public void The_heading_is_put_together_through_many_turns_and_the_steps_through_the_seconds()
    {
        var decoder = new UnicycleStatusDecoder();
        var stream = new List<byte>();
        var expected = new List<(int Tick, double Heading)>();
        for (var tick = 4000; tick <= 4000 + (200 * 30); tick += 4)
        {
            var heading = Math.Round(-700 + ((tick - 4000) * 0.3), 2); // 60° a second, through 1800°
            if (tick % 200 == 0)
            {
                stream.AddRange(UnicycleFastData.State(tick, 2, 0, 24.6, heading, 3.4, 1.1, 0));
                stream.AddRange(Encoding.ASCII.GetBytes(Line));
            }

            stream.AddRange(UnicycleFastData.Data(4, tick / 4, 3.0, 1.0, heading, 0, 0, 0, 0, 0, 0));
            expected.Add((tick, heading));
        }

        var data = Feed(decoder, [.. stream]).OfType<FastDataFrame>().ToList();
        Assert.Equal(expected.Count, data.Count);
        Assert.Equal(expected.Select(e => e.Tick), data.Select(d => d.Tick!.Value));
        Assert.All(expected.Zip(data), pair => Assert.Equal(pair.First.Heading, pair.Second.Heading!.Value, 2));
        Assert.Equal(0, data.Sum(d => d.Lost));
    }

    [Fact]
    public void A_damaged_frame_costs_that_frame_and_no_line()
    {
        var decoder = new UnicycleStatusDecoder();
        var bad = UnicycleFastData.Data(4, 251, 3.14, 1.04, 400.3, 12, -12, 0, 560, -560, 96);
        bad[5] ^= 0x10;
        var packets = Feed(decoder, Bytes(Line, UnicycleFastData.State(1000, 2, 0, 24.6, 400.0, 3.4, 1.1, 0),
            UnicycleFastData.Data(4, 250, 3.12, 1.05, 400.1, 12, -12, 0, 560, -560, 96), bad, Line,
            UnicycleFastData.Data(4, 252, 3.12, 1.05, 400.4, 12, -12, 0, 560, -560, 96), Line));
        Assert.Equal(3, packets.OfType<FastPacket>().Count());
        Assert.Empty(packets.OfType<MalformedPacket>()); // a damaged frame is not a garbled status line: the stop rules do not count it
        Assert.NotEmpty(packets.OfType<DamagedFramePacket>());
        var data = packets.OfType<FastDataFrame>().ToList();
        Assert.Equal([1000, 1008], data.Select(d => d.Tick!.Value));
        Assert.Equal(1, data[1].Lost);
    }

    /// <summary>
    /// Flight 4, 2026-12-26, 15:54:59: the radio was silent for 0.32 s, and the robot's module, overrun, sent frames 150 to 155, half a frame, then 145
    /// to 155 again. Seven frames were lost (138 to 144); the app counted 33 lost and 10 damaged, and went down to 25 a second.
    /// </summary>
    [Fact]
    public void A_module_that_overran_and_sends_a_piece_twice_is_not_counted_as_thirty_lost_frames()
    {
        static byte[] Frame(int step) => UnicycleFastData.Data(4, step, 3.1, 1.0, 100 + (step * 0.1), -66, -62, 0, 560, -560, 96);
        var stream = new List<byte>(UnicycleFastData.State(480, 2, 0, 24.6, 112.0, 3.4, 1.1, 0));
        foreach (var step in Enumerable.Range(120, 18).Concat(Enumerable.Range(150, 6)))
        {
            stream.AddRange(Frame(step));
        }

        stream.AddRange(Frame(156)[..5]);
        foreach (var step in Enumerable.Range(145, 15))
        {
            stream.AddRange(Frame(step));
        }

        var packets = Feed(new UnicycleStatusDecoder(), [.. stream]);
        var data = packets.OfType<FastDataFrame>().ToList();
        Assert.Equal(12, data.Sum(d => d.Lost));
        Assert.Single(packets.OfType<DamagedFramePacket>());
        Assert.Equal(159 * 4, data[^1].Tick);
        Assert.Equal(115.9, data[^1].Heading!.Value, 2);
        Assert.Equal(Enumerable.Range(145, 5).Concat(Enumerable.Range(150, 10)), data.TakeLast(15).Select(d => d.Tick!.Value / 4));
    }

    [Fact]
    public void Without_fast_data_a_stray_byte_is_as_garbled_as_it_always_was()
    {
        // A robot that never sent a frame: a byte with its top bit set is line noise, and the app says so.
        var decoder = new UnicycleStatusDecoder();
        var packets = Feed(decoder, Bytes(Line, Line[..10], new byte[] { 0x9C }, Line[10..], Line, Line));
        Assert.NotEmpty(packets.OfType<MalformedPacket>());
        Assert.Empty(packets.OfType<DamagedFramePacket>());
        Assert.True(packets.OfType<FastPacket>().Count() >= 3); // the lines round it are still read

        // And plain lines are read exactly as before.
        var plain = Feed(new UnicycleStatusDecoder(), Bytes(Line, Line, Line));
        Assert.Equal(3, plain.OfType<FastPacket>().Count());
        Assert.Equal(21, plain.Count); // five settings, the battery and the reading, each
        Assert.Empty(Feed(new UnicycleStatusDecoder(), Bytes(Line[20..], Line)).OfType<MalformedPacket>()); // the first line of a connection is cut: no fault
    }

    [Fact]
    public void The_monitor_shows_the_heading_only_while_the_frames_arrive_and_counts_what_is_missing()
    {
        var time = new FakeTimeProvider();
        var monitor = new TelemetryMonitor(time);
        monitor.Reset(UnicycleProfile.Instance);
        monitor.Feed(Encoding.ASCII.GetBytes(Line));
        Assert.Null(monitor.Snapshot().FastData);
        Assert.Null(monitor.Snapshot().Heading);

        monitor.Feed(UnicycleFastData.State(1000, 2, 0, 24.6, -90.0, 3.4, 1.1, 0));
        for (var i = 0; i < 100; i++)
        {
            time.Advance(TimeSpan.FromMilliseconds(20));
            if (i % 10 != 3)
            {
                monitor.Feed(UnicycleFastData.Data(4, 250 + i, 3.1, 1.0, -90.0 - (i * 0.5), 12, -12, 0, 560, -560, 96));
            }

            if (i % 10 == 9)
            {
                monitor.Feed(Encoding.ASCII.GetBytes(Line));
            }
        }

        var s = monitor.Snapshot();
        Assert.Equal(-139.5, s.Heading);
        Assert.Equal((50, 90L, 10L, 0L), (s.FastData!.PerSecond, s.FastData.Frames, s.FastData.Lost, s.FastData.Damaged));
        Assert.Equal(45, s.FastData.RateHz);
        Assert.Equal((90, 10, 0), monitor.RecentFastData(TimeSpan.FromSeconds(5)));
        Assert.Equal(3.4, s.FastData.State!.BalanceRoll);
        Assert.True(s.IsLive);
        Assert.Equal(11, s.FastCount); // status lines: the fast data never counts as one

        time.Advance(TimeSpan.FromMilliseconds(700));
        s = monitor.Snapshot();
        Assert.Equal(0, s.FastData!.PerSecond);
        Assert.Null(s.Heading);
        Assert.False(s.IsLive); // and it does not keep the telemetry alive either
    }

    /// <summary>
    /// Found in the rehearsal for flight 2: between two runs the fast data is off while the robot's clock runs on. The pause was counted as 1555
    /// missing frames, so the app switched the fast data off "because the link does not carry it", and with it the answers about the laws.
    /// </summary>
    [Fact]
    public void A_pause_between_two_runs_is_not_counted_as_missing_frames()
    {
        var time = new FakeTimeProvider();
        var monitor = new TelemetryMonitor(time);
        monitor.Reset(UnicycleProfile.Instance);
        monitor.Feed(UnicycleFastData.State(0, 2, 0, 24.6, 10, 3.4, 1.1, 0));
        monitor.Feed(UnicycleFastData.Data(8, 0, 3.1, 1.0, 10, 0, 0, 0, 0, 0, 0));
        time.Advance(TimeSpan.FromSeconds(60));
        monitor.Feed(UnicycleFastData.State(12000, 2, 0, 24.6, 10, 3.4, 1.1, 0));
        monitor.Feed(UnicycleFastData.Data(8, 1500, 3.1, 1.0, 10, 0, 0, 0, 0, 0, 0));
        time.Advance(TimeSpan.FromMilliseconds(80));
        monitor.Feed(UnicycleFastData.Data(8, 1502, 3.1, 1.0, 10, 0, 0, 0, 0, 0, 0));
        Assert.Equal((2, 1, 0), monitor.RecentFastData(TimeSpan.FromSeconds(4))); // one is missing while it runs: that still counts
    }

    // ---- asking for it ----------------------------------------------------------------------------

    /// <summary><paramref name="most"/>: what the app is set to ask for; 50 here, as on the data day, where a test does not say otherwise.</summary>
    private static UniRig Ready(int version = 204, bool fast = true, bool support = true, int most = 50)
    {
        var rig = new UniRig();
        rig.Open(version, support: support);
        (rig.Pages[0], rig.Pages[1], rig.Pages[2]) = ([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25]);
        Assert.True(rig.Safety.SetFastData(fast));
        Assert.True(rig.Safety.SetFastDataMost(most));
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
        rig.OpenFrames.Clear();
        rig.Frames.Clear();
        return rig;
    }

    private static void Arm(UniRig rig)
    {
        rig.Upright();
        rig.Advance(400);
        var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
    }

    /// <summary>The start frame goes out within a quarter of a second (its own frame for the fast data may be on the way), and it balances.</summary>
    private static void Start(UniRig rig)
    {
        rig.Safety.RequestStart("test");
        for (var i = 0; i < 10 && !rig.Safety.Status.IsRunning; i++)
        {
            rig.Idle(25);
        }

        Assert.True(rig.Safety.Status.IsRunning, rig.Safety.Status.PauseNote);
        (rig.WheelA, rig.WheelB) = (12, -12);
    }

    private static List<DateTimeOffset> Asked(UniRig rig) => [.. rig.OpenFrames.Where(f => f.Name == "show_flags").Select(f => f.Time)];

    /// <summary>
    /// F6: unless told otherwise the app asks for 25 a second, which leaves half the robot's link free. A 2.2.0 gives that with the first pair
    /// and never sends 50; the firmware before it gives 50 first, for the second and a half until the app's next pair.
    /// </summary>
    [Theory]
    [InlineData(220, 2)]
    [InlineData(211, 4)]
    public void Unless_told_otherwise_it_asks_for_25_a_second(int version, int commands)
    {
        using var rig = Ready(version, most: SafetyController.FastDefault);
        var most = 0;
        rig.Telemetry.PacketDecoded += (_, _) => most = Math.Max(most, rig.FastRate);
        Arm(rig);
        rig.Idle(12_000);

        Assert.Equal(25, SafetyController.FastDefault);
        Assert.Equal(commands, Asked(rig).Count);
        Assert.Equal(25, rig.FastRate);
        Assert.Equal(version >= 220 ? 25 : 50, most);
        var s = rig.Telemetry.Snapshot();
        Assert.Equal(25, s.FastData!.PerSecond);
        Assert.Equal(0, s.FastData.Lost);
        Assert.Null(rig.Safety.Status.Alert);

        Start(rig);
        rig.Idle(5000);
        Assert.True(rig.Safety.Status.IsRunning);
        Assert.Equal(commands, Asked(rig).Count);
        Assert.Equal(25, rig.Telemetry.Snapshot().FastData!.PerSecond);
    }

    [Fact]
    public void The_rate_is_25_or_50_and_changes_only_while_disarmed()
    {
        using var rig = Ready(220, most: 25);
        Assert.False(rig.Safety.SetFastDataMost(100));
        Assert.False(rig.Safety.SetFastDataMost(0));
        Assert.True(rig.Safety.SetFastDataMost(50));
        Arm(rig);
        Assert.False(rig.Safety.SetFastDataMost(25)); // refused while armed
        Assert.True(rig.Safety.SetFastDataMost(50)); // no change: fine
        rig.Idle(8000);
        Assert.Equal(50, rig.FastRate); // a 2.2.0: 25 first, then 50
        Assert.Equal(4, Asked(rig).Count);
    }

    [Fact]
    public void Armed_it_asks_with_one_pair_and_keeps_the_frames_coming_until_the_start()
    {
        using var rig = Ready();
        Assert.Equal(0, rig.FastRate);
        Assert.Empty(Asked(rig)); // disarmed: nothing is asked
        Arm(rig);
        rig.Idle(12_000);

        var asked = Asked(rig);
        Assert.Equal(2, asked.Count);
        Assert.InRange((asked[1] - asked[0]).TotalMilliseconds, 200, 700);
        Assert.Equal(50, rig.FastRate);
        var s = rig.Telemetry.Snapshot();
        Assert.Equal(50, s.FastData!.PerSecond);
        Assert.InRange(s.FastData.RateHz, 48, 51);
        Assert.Equal(0, s.FastData.Lost);
        Assert.Equal(rig.Heading, s.Heading);

        // Not started, the app was silent; now the released stick goes out about once a second, and nothing else.
        Assert.All(rig.Names, name => Assert.Equal(UniRig.Neutral, name));
        Assert.InRange(rig.Frames.Count, 9, 13);
        Assert.All(rig.Frames.Zip(rig.Frames.Skip(1)), pair => Assert.InRange((pair.Second.Time - pair.First.Time).TotalSeconds, 0.9, 1.3));
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Fast data arrives");
        Assert.Null(rig.Safety.Status.Alert);
        Assert.True(rig.Safety.Status.IsArmed);

        // The start goes out as ever, through its gate, and the frames go on in the run.
        Start(rig);
        Assert.Contains(UniRig.Start, rig.Names);
        rig.Idle(5000);
        Assert.True(rig.Safety.Status.IsRunning, $"{rig.Safety.Status.LastRun} | {rig.Safety.Status.Alert} | {string.Join("; ", rig.Journal.Snapshot().TakeLast(6).Select(e => e.Message + ": " + e.Detail))}");
        Assert.Equal(2, Asked(rig).Count);
        Assert.Equal(50, rig.Telemetry.Snapshot().FastData!.PerSecond);
    }

    [Theory]
    [InlineData(203, true, true)]  // a firmware that does not know it: two commands 60 would be harmless there, but none is sent
    [InlineData(204, false, true)] // the switch is off
    [InlineData(204, true, false)] // the support for the open firmware is off
    public void It_is_never_asked_of_another_firmware_or_with_a_switch_off(int version, bool fast, bool support)
    {
        using var rig = Ready(version, fast, support);
        Arm(rig);
        rig.Idle(8000);
        Assert.Empty(Asked(rig));
        Assert.Empty(rig.Frames); // armed and not started: silent, as before
        Assert.Equal(0, rig.FastRate);
        Assert.Null(rig.Telemetry.Snapshot().FastData);
    }

    [Fact]
    public void The_switch_stays_as_it_is_while_armed()
    {
        using var rig = Ready();
        Arm(rig);
        Assert.False(rig.Safety.SetFastData(false));
        Assert.True(rig.Safety.SetFastData(true));
    }

    [Fact]
    public void A_start_pressed_while_its_own_frame_is_on_the_way_is_sent_after_it_not_refused()
    {
        using var rig = Ready();
        Arm(rig);
        rig.Idle(3000);
        Assert.Equal(50, rig.FastRate);
        for (var tries = 0; tries < 40; tries++)
        {
            // Press Start at every phase of the app's own frame, also in the very look that sends it.
            using var one = Ready();
            Arm(one);
            one.Idle(3000 + (tries * 25));
            one.Safety.RequestStart("test");
            one.Idle(500);
            Assert.True(one.Safety.Status.IsRunning, $"after {3000 + (tries * 25)} ms: {one.Safety.Status.PauseNote}");
            Assert.Single(one.Names, UniRig.Start);
        }
    }

    [Fact]
    public void A_link_that_loses_frames_gets_25_a_second_and_no_less()
    {
        using var rig = Ready();
        rig.FastDropEvery = 5; // one frame in five does not arrive
        Arm(rig);
        rig.Idle(7000);
        Assert.Equal(50, rig.FastRate); // one bad stretch may be a gap
        rig.Idle(4000);
        Assert.Equal(25, rig.FastRate);
        Assert.Equal(4, Asked(rig).Count);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Fast data: down to 25 a second");
        Assert.Equal("Fast data", rig.Safety.Status.Alert!.Title);

        rig.FastDropEvery = 3;
        rig.Idle(40_000); // 25 a second lose a third: there is no second step (the owner, 2026-12-27), what arrives is kept
        Assert.Equal(25, rig.FastRate);
        Assert.Equal(4, Asked(rig).Count);
        Assert.Single(rig.Journal.Snapshot(), e => e.Message == "Fast data: gaps at 25 a second, it goes on");
        Assert.True(rig.Safety.Status.IsArmed); // none of this stops or disarms
    }

    /// <summary>One gap in a run at 50 a second is waited out; a second within a minute is a link that does not carry it.</summary>
    [Theory]
    [InlineData(20, 25)]
    [InlineData(90, 50)]
    public void One_gap_at_50_a_second_is_waited_out(int secondsToTheNext, int rate)
    {
        using var rig = Ready(290);
        Arm(rig);
        rig.Idle(8000);
        Gap();
        Assert.Equal(50, rig.FastRate);
        Assert.Single(rig.Journal.Snapshot(), e => e.Message == "Fast data: a gap at 50 a second, it goes on");
        rig.Idle(secondsToTheNext * 1000);
        Assert.Equal(50, rig.FastRate);
        Gap();
        Assert.Equal(rate, rig.FastRate);

        void Gap()
        {
            rig.FastDropEvery = 2;
            rig.Idle(700);
            rig.FastDropEvery = 0;
            rig.Idle(7000);
        }
    }

    /// <summary>Flight 2, 2026-12-24: 4 of 93 frames missing switched the fast data off in a run, and no law was confirmed from then on.</summary>
    [Fact]
    public void At_25_a_second_a_few_missing_frames_do_not_switch_it_off()
    {
        using var rig = Ready(220, most: SafetyController.FastDefault);
        rig.FastDropEvery = 12;
        Arm(rig);
        rig.Idle(30_000);
        Assert.Equal(25, rig.FastRate);
        Assert.InRange(rig.Telemetry.Snapshot().FastData!.Lost, 20, 90);
        Assert.Null(rig.Safety.Status.Alert);

    }

    [Fact]
    public void A_good_link_at_25_is_kept_after_50_failed()
    {
        using var rig = Ready();
        rig.FastDropEvery = 4;
        Arm(rig);
        for (var i = 0; i < 90 && rig.FastRate != 25; i++)
        {
            rig.Idle(100);
        }

        Assert.Equal(25, rig.FastRate);
        rig.FastDropEvery = 0;
        rig.Idle(30_000);
        Assert.Equal(25, rig.FastRate);
        Assert.Equal(25, rig.Telemetry.Snapshot().FastData!.PerSecond);
        Assert.Equal(4, Asked(rig).Count);
    }

    [Fact]
    public void Frames_that_never_arrive_are_asked_for_a_few_times_and_then_left()
    {
        using var rig = Ready();
        rig.FastUnheard = true;
        Arm(rig);
        rig.Idle(40_000);
        Assert.Equal(2 * SafetyController.FastPairsMost, Asked(rig).Count);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Fast data: given up for this arming");
        Assert.True(rig.Safety.Status.IsArmed);
        Assert.Null(rig.Safety.Status.Alert);
    }

    [Fact]
    public void Single_commands_60_stay_far_enough_apart_that_only_a_pair_steps_the_rate()
    {
        using var rig = Ready();
        Arm(rig);
        rig.Idle(3000);
        Start(rig);
        rig.Idle(3000);
        Assert.True(rig.Safety.Status.IsRunning, $"{rig.Safety.Status.LastRun} | {rig.Safety.Status.Alert} | {string.Join("; ", rig.Journal.Snapshot().TakeLast(6).Select(e => e.Message + ": " + e.Detail))}");
        Assert.Equal(50, rig.FastRate);

        // A turn by angle shows page 5 first; with the fast data on it is shown already, so no 60 is sent and the rate stays.
        var turn = rig.Safety.RequestTurn(900, "test");
        Assert.True(turn.Success, turn.Message);
        rig.Idle(1500);
        Assert.Contains("turn_left_90", rig.OpenFrames.Select(f => f.Name));
        Assert.Equal(2, Asked(rig).Count);
        Assert.Equal(50, rig.FastRate);
        rig.OpenFlags &= ~UnicycleFirmware.FlagTurning;
        rig.Idle(1000);

        // Every 60 the app ever sent in this session: either one of a pair, or at least FlagsApart from the next.
        var all = Asked(rig);
        for (var i = 1; i < all.Count; i++)
        {
            var gap = all[i] - all[i - 1];
            Assert.True(gap < TimeSpan.FromSeconds(0.8) || gap >= SafetyController.FlagsApart, $"{gap.TotalMilliseconds} ms between two commands 60");
        }
    }

    [Fact]
    public void After_the_run_the_pages_are_turned_and_the_next_arming_asks_again()
    {
        using var rig = Ready();
        Arm(rig);
        rig.Idle(3000);
        Start(rig);
        rig.Idle(3000);
        Assert.True(rig.Safety.Status.IsRunning, $"{rig.Safety.Status.LastRun} | {rig.Safety.Status.Alert} | {string.Join("; ", rig.Journal.Snapshot().TakeLast(6).Select(e => e.Message + ": " + e.Detail))}");
        rig.Safety.EmergencyStop("Space key");
        (rig.Roll, rig.Pitch, rig.WheelA, rig.WheelB) = (1.7, -95.0, 0, 0);
        rig.Advance(9000);
        rig.WaitForSettings();
        Assert.Equal(0, rig.FastRate); // the next page ended it
        Assert.False(rig.Safety.Status.IsArmed);

        var before = Asked(rig).Count;
        Arm(rig);
        rig.Idle(4000);
        Assert.Equal(50, rig.FastRate);
        Assert.Equal(2, Asked(rig).Count(t => t > rig.Time.GetUtcNow() - TimeSpan.FromSeconds(4.5)));
        Assert.True(Asked(rig).Count >= before + 2);
    }

    // ---- recorded and exported --------------------------------------------------------------------

    [Fact]
    public void The_notifications_of_a_session_keep_their_frames_in_an_export_only_when_the_checksum_proves_them()
    {
        var frame = UnicycleFastData.Data(4, 250, 3.12, 1.05, 400.1, 12, -12, 0, 560, -560, 96);
        var stream = Bytes(Line, frame, Line, frame, Line);
        var parts = stream.Chunk(20).ToList();
        var marks = RecordingExport.FrameBytes(parts);
        Assert.Equal(parts.Select(p => p.Length), marks.Select(m => m.Length));
        Assert.Equal(2 * UnicycleFastData.Size, marks.Sum(m => m.Count(x => x)));
        var flat = marks.SelectMany(m => m).ToList();
        Assert.All(Enumerable.Range(0, stream.Length).Where(i => stream[i] >= 0x80), i => Assert.True(flat[i])); // no byte with its top bit set is left outside a frame

        // A name hidden in bytes that look like a frame without its checksum is no frame.
        var fake = Bytes(new byte[] { 0x9C }, "JoDoe-PC-123");
        Assert.All(RecordingExport.FrameBytes([fake]), m => Assert.DoesNotContain(true, m));
    }
}
