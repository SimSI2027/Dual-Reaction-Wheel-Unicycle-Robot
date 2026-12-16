using System.Text;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>The unicycle's frames and status line, against the vectors shared with the toolkit.</summary>
public sealed class UnicycleProtocolTests
{
    private static readonly UnicycleProfile Uni = UnicycleProfile.Instance;

    public static TheoryData<string> Supervised => TestVectors.Names(TestVectors.Unicycle.GetProperty("frames").GetProperty("supervised"), "name");

    public static TheoryData<string> Forbidden => TestVectors.Names(TestVectors.Unicycle.GetProperty("frames").GetProperty("forbidden"), "why");

    [Fact]
    public void The_codec_holds_exactly_the_shared_frames()
    {
        var frames = TestVectors.Unicycle.GetProperty("frames");
        var expected = frames.GetProperty("always").EnumerateArray().Concat(frames.GetProperty("supervised").EnumerateArray())
            .Concat(frames.GetProperty("setup").EnumerateArray()).Concat(frames.GetProperty("firmware").EnumerateArray())
            .Concat(frames.GetProperty("open_firmware").GetProperty("commands").EnumerateArray())
            .ToDictionary(v => v.GetProperty("name").GetString()!, v => Convert.ToHexString(TestVectors.Bytes(v)));
        Assert.Equal(expected, UnicycleFrameCodec.Frames.ToDictionary(f => f.Name, f => Convert.ToHexString([.. f.Bytes])));
    }

    [Fact]
    public void Stop_and_released_need_no_supervision()
    {
        Assert.Equal("7962020A0D", Convert.ToHexString(FrameEncoder.Encode(Uni, DriveCommand.Stop).Bytes.Span));
        Assert.Equal("7964FFFF0A0D", Convert.ToHexString(FrameEncoder.Encode(Uni, DriveCommand.Neutral).Bytes.Span));
        Assert.Equal([DriveCommand.Stop, DriveCommand.Neutral], Uni.StopSequence);
    }

    [Theory]
    [MemberData(nameof(Supervised))]
    public void Start_and_movement_are_refused_without_supervision(string name)
    {
        var known = UnicycleFrameCodec.Frames.Single(f => f.Name == name);
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, known.Command));
        Assert.Equal(known.Bytes, FrameEncoder.Encode(Uni, known.Command, supervised: true).Bytes.ToArray());
    }

    [Fact]
    public void Directions_map_to_the_shared_frames_and_angles()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("supervised").EnumerateArray())
        {
            if (!v.TryGetProperty("angle", out var angle))
            {
                continue;
            }

            var intent = new DriveIntent(v.GetProperty("drive").GetInt32(), v.GetProperty("turn").GetInt32());
            var frame = FrameEncoder.Encode(Uni, DrivePolicy.Default.CommandFor(intent, Uni.Caps), supervised: true);
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Equal(angle.GetInt32(), frame.Bytes.Span[2] + frame.Bytes.Span[3]);
        }
    }

    [Theory]
    [MemberData(nameof(Forbidden))]
    public void Everything_else_is_forbidden(string why)
    {
        var v = TestVectors.Unicycle.GetProperty("frames").GetProperty("forbidden").EnumerateArray().First(f => f.GetProperty("why").GetString() == why);
        Assert.NotNull(Uni.ForbiddenReason(TestVectors.Bytes(v)));
    }

    [Fact]
    public void Every_key_and_every_angle_but_ours_is_forbidden()
    {
        var allowed = UnicycleFrameCodec.Frames.Where(f => f.Command.Kind != CommandKind.Gains && f.Command is { NeedsReworkedFirmware: false, NeedsOpenFirmware: false }).Select(f => Convert.ToHexString([.. f.Bytes])).ToHashSet();
        var passed = 0;
        for (var a = 0; a < 256; a++)
        {
            byte[] key = [0x79, 0x62, (byte)a, 0x0A, 0x0D];
            Assert.Equal(allowed.Contains(Convert.ToHexString(key)), Uni.ForbiddenReason(key) is null);
            passed += Uni.ForbiddenReason(key) is null ? 1 : 0;
            for (var b = 0; b < 256; b++)
            {
                byte[] stick = [0x79, 0x64, (byte)a, (byte)b, 0x0A, 0x0D];
                passed += Uni.ForbiddenReason(stick) is null ? 1 : 0;
            }
        }

        Assert.Equal(allowed.Count, passed);
    }

    [Fact]
    public void The_settings_frames_are_the_shared_ones_and_need_the_settings_step()
    {
        var shared = TestVectors.Unicycle.GetProperty("frames").GetProperty("setup").EnumerateArray().ToList();
        var ours = UnicycleFrameCodec.Frames.Where(f => f.Command.IsSetup).ToList();
        Assert.Equal(shared.Select(v => v.GetProperty("name").GetString()), ours.Select(f => f.Name));
        foreach (var (v, frame) in shared.Zip(ours))
        {
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Null(Uni.ForbiddenReason(TestVectors.Bytes(v)));
            Assert.False(frame.Command.IsAction);
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, frame.Command, supervised: true));
            Assert.Equal(frame.Bytes, FrameEncoder.Encode(Uni, frame.Command, setup: true).Bytes.ToArray());
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(BalanceBikeProfile.Instance, frame.Command, setup: true));
        }

        Assert.Equal(
            shared.Skip(1).Select(v => string.Join(' ', v.GetProperty("gains").EnumerateArray())),
            UnicycleProfile.CalmGains.Select(g => g.Good.ToString()));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Start, supervised: true, setup: true));
    }

    [Fact]
    public void The_bike_cannot_be_sent_start_or_released()
    {
        var bike = BalanceBikeProfile.Instance;
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(bike, DriveCommand.Start, supervised: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(bike, DriveCommand.Neutral, supervised: true));
    }

    [Fact]
    public void Status_lines_decode_whatever_the_cuts()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("telemetry").EnumerateArray())
        {
            var bytes = Encoding.ASCII.GetBytes(v.GetProperty("text").GetString()!);
            for (var size = 1; size <= bytes.Length; size++)
            {
                var decoder = Uni.CreateDecoder();
                var packets = bytes.Chunk(size).SelectMany(piece => decoder.Decode(piece)).ToList();
                var fast = Assert.Single(packets.OfType<FastPacket>());
                Assert.Equal(v.GetProperty("roll").GetDouble(), fast.Roll);
                Assert.Equal(v.GetProperty("pitch").GetDouble(), fast.Pitch);
                Assert.Equal(v.GetProperty("flywheel_a").GetInt32(), fast.Wheel);
                Assert.Equal(v.GetProperty("flywheel_b").GetInt32(), fast.WheelB);
                Assert.Equal(v.GetProperty("drive").GetInt32(), fast.Gyro);
                var slow = packets.OfType<SlowPacket>().ToDictionary(p => p.Tag, p => p.Value);
                Assert.Equal(v.GetProperty("volts").GetDouble(), slow["C"]);
                Assert.Equal(v.GetProperty("gains").EnumerateArray().Select(g => (double?)g.GetDouble()), Uni.TuningTags.Select(t => slow[t]));
                Assert.Empty(packets.OfType<MalformedPacket>());
            }
        }
    }

    [Fact]
    public void A_first_half_line_is_ignored_and_a_damaged_one_is_reported()
    {
        const string good = "  A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25; ";
        var decoder = Uni.CreateDecoder();
        Assert.Empty(decoder.Decode(Encoding.ASCII.GetBytes(good[20..])));
        Assert.Single(decoder.Decode(Encoding.ASCII.GetBytes(good)).OfType<FastPacket>());

        // The second notification of a line got lost: nothing is read from what is left of it.
        var cut = decoder.Decode(Encoding.ASCII.GetBytes(good[..20] + good[40..]));
        Assert.IsType<MalformedPacket>(Assert.Single(cut));

        // The end of a line got lost, so two lines run together: only the whole one counts.
        var joined = decoder.Decode(Encoding.ASCII.GetBytes(good[..30] + good));
        Assert.Single(joined.OfType<MalformedPacket>());
        Assert.Equal(-99.0, Assert.Single(joined.OfType<FastPacket>()).Pitch);
    }

    [Fact]
    public void Limits_match_the_shared_vectors()
    {
        var l = TestVectors.Unicycle.GetProperty("limits");
        var b = Uni.Balance;
        double Number(string name) => l.GetProperty(name).GetDouble();
        Assert.Equal(Number("zero_roll"), b.ZeroRoll);
        Assert.Equal(Number("zero_pitch"), b.ZeroPitch);
        Assert.Equal(Number("start_tolerance"), b.StartTolerance);
        Assert.Equal(Number("start_hold_s"), b.StartHold.TotalSeconds);
        Assert.Equal(Number("start_step"), b.StartStep);
        Assert.Equal(Number("auto_start_tolerance"), b.AutoStartTolerance);
        Assert.Equal(Number("auto_start_hold_s"), b.AutoStartHold.TotalSeconds);
        Assert.Equal(Number("stop_lean"), b.StopLean);
        Assert.Equal(Number("cutoff_lean"), b.CutoffLean);
        Assert.Equal(Number("stop_wheel"), b.StopWheel);
        Assert.Equal(Number("turn_stop_wheel"), b.TurnStopWheel);
        Assert.Equal(Number("turn_release_wheel"), b.TurnReleaseWheel);
        Assert.Equal(Number("turn_max_hold_s"), b.TurnMaxHold.TotalSeconds);
        Assert.Equal(Number("restart_wheel"), b.RestartWheel);
        Assert.Equal(Number("still_wheel"), b.StillWheel);
        Assert.Equal(Number("started_wheel"), b.StartedWheel);
        Assert.Equal(Number("lying_lean"), b.LyingLean);
        Assert.Equal(Number("settled_for_s"), b.SettledFor.TotalSeconds);
        Assert.Equal(Number("settled_change"), b.SettledChange);
        Assert.Equal(Core.Safety.SafetyLimits.MalformedTripCount, Number("malformed_trip_count"));
        Assert.Equal(
            l.GetProperty("calm_pages").EnumerateArray().Select(p => string.Join(' ', p.EnumerateArray())),
            UnicycleProfile.CalmGains.Select(g => string.Join(' ', Uni.TuningTags.Select(t => g.Good.Items.Single(i => i.Key == t).Value))));
        Assert.Equal(Number("run_battery"), b.RunMinBattery);
        Assert.Equal(Number("cutoff_battery"), b.CutoffBattery);
        Assert.Equal(Number("settle_before_move_s"), b.SettleBeforeMove.TotalSeconds);
        Assert.Equal(Number("arm_battery"), Uni.Rules.MinBattery);
        Assert.Equal(Number("telemetry_max_age_s"), Uni.Rules.TelemetryMaxAge.TotalSeconds);
        Assert.Equal(Number("min_frame_gap_s"), Uni.Rules.MinFrameGap.TotalSeconds);
        Assert.Equal(l.GetProperty("run_limits_s").EnumerateArray().Select(v => v.GetDouble()), b.RunLimits.Select(t => t.TotalSeconds));
        Assert.Equal(
            TestVectors.Unicycle.GetProperty("gain_pages").EnumerateArray().Select(p => string.Join(' ', p.EnumerateArray())),
            UnicycleProfile.GainPages.Select(p => string.Join(' ', Uni.TuningTags.Select(t => p.Items.Single(i => i.Key == t).Value))));
    }

    [Fact]
    public void It_is_found_by_the_module_name_only()
    {
        var gatt = TestVectors.Unicycle.GetProperty("gatt");
        Assert.Equal(gatt.GetProperty("service").GetGuid(), Uni.Ble!.Service);
        Assert.Equal(gatt.GetProperty("data").GetGuid(), Uni.Ble.Telemetry);
        Assert.Equal(gatt.GetProperty("data").GetGuid(), Uni.Ble.Command);
        Assert.Same(Uni, DeviceProfiles.Detect(new DeviceAdvertisement(TransportKind.BluetoothLe, "JDY-31-SPP", [UnicycleGatt.Service])));
        Assert.Null(DeviceProfiles.Detect(new DeviceAdvertisement(TransportKind.BluetoothLe, "HC-08", [UnicycleGatt.Service])));
        Assert.Null(DeviceProfiles.Detect(new DeviceAdvertisement(TransportKind.BluetoothLe, null, [UnicycleGatt.Service])));
    }

    [Fact]
    public void Posture_needs_both_angles()
    {
        Assert.Equal(Posture.Unknown, Uni.Classify(3.0, null));
        Assert.Equal(Posture.Upright, Uni.Classify(3.0, 1.0));
        Assert.Equal(Posture.Tilted, Uni.Classify(3.0, 12.0));
        Assert.Equal(Posture.Side, Uni.Classify(1.7, -95.0)); // on its front, sideways angle near its zero
        Assert.Equal(Posture.Side, Uni.Classify(1.7, 179.0));
    }

    [Fact]
    public void Turning_the_gain_page_is_not_a_change_of_settings()
    {
        var pages = UnicycleProfile.GainPages;
        Assert.True(Uni.SameTuning(pages[0], pages[2]));
        Assert.All(pages, p => Assert.True(Uni.IsRecordedTuning(p)));
        var other = new TuningSnapshot([new("G", "700"), new("H", "3"), new("I", "34"), new("J", "5"), new("K", "25")]);
        Assert.False(Uni.SameTuning(pages[0], other));
        Assert.False(Uni.SameTuning(UnicycleProfile.CalmGains[0].Good, pages[0])); // factory values again: it restarted
        Assert.False(Uni.IsRecordedTuning(other));
    }

    [Fact]
    public void The_battery_is_six_cells()
    {
        Assert.Equal(LipoEstimate.Percent(4.1), Uni.BatteryPercent(24.6));
        Assert.Equal(100, Uni.BatteryPercent(25.2));
    }

    [Fact]
    public void A_new_connection_does_not_join_half_a_line_from_the_old_one()
    {
        var monitor = new TelemetryMonitor(new FakeTimeProvider());
        monitor.Reset(Uni);
        Assert.Null(monitor.Feed("  A:1.7B:-99.0C:24"u8));
        monitor.Reset(Uni);
        monitor.Feed(".60VD:0E:0F:0G700H3I33J5K25; "u8);
        Assert.Null(monitor.Snapshot().Roll);
        monitor.Feed("  A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25; "u8);
        var s = monitor.Snapshot();
        Assert.Equal((1.7, -99.0, 24.6), (s.Roll!.Value, s.Pitch!.Value, s.Battery!.Value));
        Assert.Equal(100.0, s.Lean);
        Assert.Equal(0, s.MalformedCount);
    }
}
