using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The open firmware 2.x: what the app sends it, that nothing of it goes out while its support is off or to any
/// other firmware, the drive belt page, turns by angle, and the held direction it needs repeated.
/// </summary>
public sealed class OpenFirmwareTests
{
    private static readonly IDeviceProfile Uni = UnicycleProfile.Instance;
    private static readonly DriveIntent Ahead = new(1, 0);

    // ---- frames ---------------------------------------------------------------------------------------

    [Fact]
    public void The_commands_are_the_shared_ones_byte_for_byte()
    {
        var shared = TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("commands").EnumerateArray().ToList();
        var ours = UnicycleFrameCodec.Frames.Where(f => f.Command.NeedsOpenFirmware).ToList();
        Assert.Equal(shared.Select(v => v.GetProperty("name").GetString()), ours.Select(f => f.Name));
        foreach (var (v, frame) in shared.Zip(ours))
        {
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Equal(v.GetProperty("argument").GetInt32(), frame.Command.Argument);
            Assert.Null(Uni.ForbiddenReason(frame.Bytes.ToArray()));
            Assert.Equal(Crc(frame.Bytes.Skip(2).Take(3)), frame.Bytes[5]);
        }
    }

    [Fact]
    public void The_gyro_s_scale_is_the_shared_one_byte_for_byte()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("scale").EnumerateArray())
        {
            var scale = new GyroScale(v.GetProperty("left").GetInt32(), v.GetProperty("right").GetInt32());
            var frame = FrameEncoder.Encode(Uni, DriveCommand.Scale(scale), open: true, motorsOff: true);
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Null(Uni.ForbiddenReason(frame.Bytes.Span));
        }
    }

    /// <summary>
    /// Command 6C (3.8.0; the owner's approval F29: "RULES AS DIALS, the first ten: one frame, RAM only, bounded"): of its 65536 arguments the app can build 745:
    /// twelve rules within their bounds or as built (272), the landing's four sides (472), and "every rule as built". A landing is never told 0.
    /// </summary>
    [Fact]
    public void The_dials_frames_are_the_shared_ones_and_stay_within_the_firmware_s_bounds()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("dial").EnumerateArray())
        {
            var frame = FrameEncoder.Encode(Uni, DriveCommand.Dial(v.GetProperty("which").GetInt32(), v.GetProperty("value").GetInt32()), supervised: true, open: true);
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Null(Uni.ForbiddenReason(frame.Bytes.Span));
        }

        (int Least, int Most)[] ranges = [(2, 60), (4, 40), (10, 20), (60, 70), (10, 20), (90, 115), (1, 7), (8, 50), (46, 60), (12, 30), (20, 40), (8, 16), (20, 200), (4, 100), (4, 100), (4, 100)];
        var taken = 0;
        for (var argument = 0; argument <= 0xFFFF; argument++)
        {
            var (which, value) = (argument >> 8, argument & 0xFF);
            byte[] body = [0x6C, (byte)which, (byte)value];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            var allowed = argument == 0xFFFF
                || (which < 16 && ((value == 0 && which < 12) || (value >= ranges[which].Least && value <= ranges[which].Most && (which != 4 || value % 10 == 0))));
            Assert.Equal(allowed, Uni.ForbiddenReason(frame) is null);
            taken += allowed ? 1 : 0;
        }

        Assert.Equal(745, taken);
    }

    /// <summary>
    /// Command 69 (3.7.0; the owner's approval F28): the limit run. Of its 65536 arguments the app can build 1 + 19 + 15 + 96: the end, a lean front to back of
    /// 8 to 26°, a lean into an arc of 8 to 22°, a tip of 0.5 to 10.0°. Only in a supervised run, only with the open firmware.
    /// </summary>
    [Fact]
    public void The_limit_run_s_frames_are_the_shared_ones_and_stay_within_the_firmware_s_bounds()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("limit").EnumerateArray())
        {
            var frame = FrameEncoder.Encode(Uni, DriveCommand.Limit(v.GetProperty("what").GetInt32(), v.GetProperty("value").GetInt32()), supervised: true, open: true);
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Null(Uni.ForbiddenReason(frame.Bytes.Span));
        }

        var taken = 0;
        for (var argument = 0; argument <= 0xFFFF; argument++)
        {
            var (what, value) = (argument >> 8, argument & 0xFF);
            byte[] body = [0x69, (byte)what, (byte)value];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            var allowed = what switch { 0 => value == 0, 1 => value is >= 8 and <= 26, 2 => value is >= 8 and <= 22, 3 => value is >= 5 and <= 100, _ => false };
            Assert.Equal(allowed, Uni.ForbiddenReason(frame) is null);
            if (allowed)
            {
                Assert.Equal(frame, UnicycleFrameCodec.Find(DriveCommand.Limit(what, value)).Bytes.ToArray());
                taken++;
            }
            else
            {
                Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Limit(what, value)));
            }
        }

        Assert.Equal(1 + 19 + 15 + 96, taken);
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Limit(1, 12), supervised: false, open: true)); // never outside a supervised run
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Limit(1, 12), supervised: true)); // never without the open firmware and its support
    }

    /// <summary>Command 6A (3.7.0; the owner's approval F28): the true place and heading, "RAM only, bounded": a place within 10 m of home, a heading within 180°.</summary>
    [Fact]
    public void The_true_place_s_frames_are_the_shared_ones_and_stay_within_their_bounds()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("truth").EnumerateArray())
        {
            var frame = FrameEncoder.Encode(Uni, DriveCommand.Truth(v.GetProperty("which").GetInt32(), v.GetProperty("value").GetInt32()), supervised: true, open: true);
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Null(Uni.ForbiddenReason(frame.Bytes.Span));
        }

        var taken = 0;
        for (var argument = 0; argument <= 0xFFFF; argument++)
        {
            var (which, value) = (argument >> 14, ((argument & 0x3FFF) ^ 0x2000) - 0x2000);
            byte[] body = [0x6A, (byte)(argument >> 8), (byte)argument];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            var allowed = which <= 2 && Math.Abs(value) <= (which == 2 ? 1800 : 1000);
            Assert.Equal(allowed, Uni.ForbiddenReason(frame) is null);
            if (allowed)
            {
                Assert.Equal(frame, UnicycleFrameCodec.Find(DriveCommand.Truth(which, value)).Bytes.ToArray());
                taken++;
            }
        }

        Assert.Equal(2001 + 2001 + 3601, taken);
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Truth(0, 1001)));
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Truth(2, -1801)));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Truth(0, 10), supervised: false, open: true)); // never outside a supervised run
        Assert.False(DriveCommand.Truth(0, 10).IsAction); // it moves nothing by itself
    }

    /// <summary>Command 6B (3.7.0; the owner's approval F28): the drive's PWM at 10 or 20 kHz, and no other rate.</summary>
    [Fact]
    public void The_drive_s_pwm_is_ten_or_twenty_kilohertz_and_nothing_else()
    {
        for (var argument = 0; argument <= 0xFFFF; argument++)
        {
            byte[] body = [0x6B, (byte)(argument >> 8), (byte)argument];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            Assert.Equal(argument is 10 or 20, Uni.ForbiddenReason(frame) is null);
        }

        Assert.Equal([0x79, 0x78, 0x6B, 0x00, 0x14, Crc([0x6B, 0x00, 0x14]), 0x0A, 0x0D], UnicycleFrameCodec.Find(DriveCommand.Pwm(20)).Bytes.ToArray());
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Pwm(15)));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Pwm(10), supervised: false, open: true));
    }

    /// <summary>Command 68 (3.2.0; the owner's approval F23): the algorithm's four numbers at 70 to 130 per cent, 244 of its 65536 arguments, and only in a supervised run.</summary>
    [Fact]
    public void The_algorithm_s_numbers_are_the_shared_ones_and_stay_within_the_owner_s_bound()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("numbers").EnumerateArray())
        {
            var frame = FrameEncoder.Encode(Uni, DriveCommand.Number(v.GetProperty("which").GetInt32(), v.GetProperty("per_cent").GetInt32()), supervised: true, open: true);
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.Null(Uni.ForbiddenReason(frame.Bytes.Span));
        }

        var taken = 0;
        for (var argument = 0; argument <= 0xFFFF; argument++)
        {
            var (which, perCent) = (argument >> 8, argument & 0xFF);
            byte[] body = [0x68, (byte)which, (byte)perCent];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            var allowed = which <= 3 && perCent is >= 70 and <= 130;
            Assert.Equal(allowed, Uni.ForbiddenReason(frame) is null);
            if (allowed)
            {
                Assert.Equal(frame, UnicycleFrameCodec.Find(DriveCommand.Number(which, perCent)).Bytes.ToArray());
                taken++;
            }
            else
            {
                Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Number(which, perCent)));
            }
        }

        Assert.Equal(244, taken);
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Number(0, 115), supervised: false, open: true)); // never outside a supervised run
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, DriveCommand.Number(0, 115), supervised: true)); // never without the open firmware and its support
        Assert.False(DriveCommand.Number(0, 115).IsAction); // it moves nothing
    }

    [Fact]
    public void Belt_frames_carry_one_value_within_the_bounds()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("belt").EnumerateArray())
        {
            var which = v.GetProperty("name").GetString() == "belt_slack" ? BeltValue.Slack : BeltValue.MaxChange;
            var frame = FrameEncoder.Encode(Uni, DriveCommand.SetBelt(which, v.GetProperty("value").GetInt32()), setup: true, open: true);
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
        }

        for (var value = -5; value <= 1100; value++)
        {
            foreach (var which in Enum.GetValues<BeltValue>())
            {
                var (min, max) = BeltSettings.Bounds(which);
                if (value >= min && value <= max)
                {
                    Assert.Null(Uni.ForbiddenReason(UnicycleFrameCodec.Find(DriveCommand.SetBelt(which, value)).Bytes.ToArray()));
                }
                else
                {
                    Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.SetBelt(which, value)));
                }
            }
        }
    }

    [Fact]
    public void Saving_updating_and_everything_else_stays_forbidden()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("frames").GetProperty("open_firmware").GetProperty("forbidden").EnumerateArray())
        {
            Assert.True(Uni.ForbiddenReason(TestVectors.Bytes(v)) is not null, v.GetProperty("why").GetString());
        }

        // Every command byte, with a correct check and the argument 0: only pages 5 and 6 and the end of a turn.
        for (var command = 0; command < 256; command++)
        {
            byte[] body = [(byte)command, 0, 0];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            Assert.Equal(command is 0x60 or 0x61 or 0x11 or 0x63 or 0x62 or 0x64 or 0x66 or 0x67 or 0x69 or 0x6A or 0x6C, Uni.ForbiddenReason(frame) is null); // 3.8.0: 6C with 0 is the first dial as built // 3.7.0: 69 with 0 ends a limit run, 6A with 0 is a true place of 0 cm ahead // 67 with 0: the lab's end (3.1.0) // 63 with 0: the first laws (2.3.0); 66 with 0: a gyro that reads right (2.9.3); 62 with 0: slot 0 of the black box (2.4.0); 64 with 0: come home (2.5.0)
        }

        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.TurnBy(2700)));

        // The drive by distance (2.7.0, the owner's order F11): 1 to 40 quarter turns either way, and nothing else of its 65536 arguments.
        for (var quarters = -32768; quarters <= 32767; quarters++)
        {
            byte[] body = [0x65, (byte)(quarters >> 8), (byte)quarters];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            Assert.Equal(Math.Abs(quarters) is >= 1 and <= 40, Uni.ForbiddenReason(frame) is null);
        }

        // The lab (3.1.0, the owner's approval F20): twenty-one of command 67's 65536 arguments (nineteen until 3.5.0; 3.6.0 has the hold's set 7, 3.7.0 the set 8).
        var lab = 0;
        for (var argument = 0; argument <= 0xFFFF; argument++)
        {
            byte[] body = [0x67, (byte)(argument >> 8), (byte)argument];
            byte[] frame = [0x79, 0x78, .. body, Crc(body), 0x0A, 0x0D];
            var allowed = (argument >> 8, argument & 0xFF) is (0, <= 4) or (1, <= 11) or (2, 0 or 12 or 15 or 20 or 25 or 30 or 35 or 40 or 45 or 60); // (3.8.0: the hold's set 9; 3.9.0: set 10; 3.9.1: set 11 and the ring's radii of 25, 35 and 40 cm)
            Assert.Equal(allowed, Uni.ForbiddenReason(frame) is null);
            lab += allowed ? 1 : 0;
        }

        Assert.Equal(27, lab);
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Distance(0)));
        Assert.Throws<InvalidOperationException>(() => UnicycleFrameCodec.Find(DriveCommand.Distance(41)));
    }

    [Fact]
    public void No_frame_is_built_without_the_firmware_and_its_support()
    {
        DriveCommand[] atRest = [DriveCommand.ShowBelt, DriveCommand.SetBelt(BeltValue.Slack, 60)];
        DriveCommand[] inRun = [DriveCommand.TurnBy(900), DriveCommand.EndTurn, DriveCommand.TurnBy(1800), DriveCommand.Distance(16)];
        foreach (var command in atRest.Concat(inRun).Append(DriveCommand.ShowFlags))
        {
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, command, supervised: true, setup: command.AtRestOnly, reworked: true));
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(BalanceBikeProfile.Instance, command, supervised: true, setup: command.AtRestOnly, reworked: true, open: true));
        }

        foreach (var command in atRest)
        {
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, command, supervised: true, reworked: true, open: true));
        }

        foreach (var command in inRun)
        {
            Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, command, reworked: true, open: true));
        }

        Assert.True(DriveCommand.TurnBy(150).IsAction && DriveCommand.Distance(-16).IsAction); // it moves: a stop is owed
        Assert.False(DriveCommand.ShowFlags.IsAction || DriveCommand.EndTurn.IsAction || DriveCommand.SetBelt(BeltValue.Slack, 1).IsAction);
    }

    // ---- pages ------------------------------------------------------------------------------------------

    [Fact]
    public void Every_page_of_every_firmware_has_its_number()
    {
        // Seen on the robot (2026-12-16): firmware 1.0.0's fourth page threw, and the recording lost its "page" line.
        Assert.Equal(4, Uni.PageNumber(UnicycleProfile.Page(300, 100, 100, 0, 2)));
        Assert.Equal([1, 2, 3, 4], UnicycleProfile.GainPages.Select(p => Uni.PageNumber(p)));
        Assert.Equal([1, 2, 3], UnicycleProfile.CalmGains.Select(g => Uni.PageNumber(g.Good)));
        Assert.Equal([1, 2, 3], UnicycleProfile.OpenGains.Last().Pages.Select(p => Uni.PageNumber(p)));
        Assert.Null(Uni.PageNumber(UnicycleProfile.Page(1, 2, 3, 4, 5)));
    }

    [Fact]
    public void Pages_five_and_six_are_told_from_every_other_page()
    {
        var pages = TestVectors.Unicycle.GetProperty("open_pages");
        foreach (var v in pages.GetProperty("flags").EnumerateArray())
        {
            var page = UnicycleProfile.Page(TestVectorsInts(v.GetProperty("page")));
            Assert.Equal(v.GetProperty("flags").GetInt32(), Uni.ReadAllFlags(page));
            Assert.Null(Uni.ReadBelt(page));
            Assert.Null(Uni.ReadFirmware(page));
        }

        foreach (var v in pages.GetProperty("belt").EnumerateArray())
        {
            var page = UnicycleProfile.Page(TestVectorsInts(v.GetProperty("page")));
            Assert.Equal(new BeltSettings(v.GetProperty("slack").GetInt32(), v.GetProperty("change").GetInt32()), Uni.ReadBelt(page));
            Assert.Null(Uni.ReadAllFlags(page));
        }

        foreach (var v in pages.GetProperty("neither").EnumerateArray())
        {
            var page = UnicycleProfile.Page(TestVectorsInts(v));
            Assert.Null(Uni.ReadAllFlags(page));
            Assert.Null(Uni.ReadBelt(page));
        }
    }

    [Fact]
    public void Version_two_is_known_with_its_reasons_flags_and_limits()
    {
        var info = Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 200, 11, 2))!;
        Assert.Equal("Open firmware 2.0.0", info.Name);
        Assert.True(info is { IsOpen: true, OpenCommands: true, StartChecks: true, CanCalibrate: true });
        Assert.Equal([60, 72, 85], info.WheelLimits.Select(l => l.Speed));
        Assert.False(info.ReasonIsRefusal);
        foreach (var reason in new[] { 11, 26, 27, 28 })
        {
            Assert.DoesNotContain("does not know", UnicycleFirmware.DescribeReason(reason), StringComparison.Ordinal);
        }

        Assert.Equal(12, UnicycleFirmware.DescribeFlags(4095).Count);
        var plain = info.WithoutCommands();
        Assert.False(plain.OpenCommands || plain.CanCalibrate || plain.StartChecks);
        Assert.Null(plain.DeadMan);
        Assert.Equal("2.0.0", plain.VersionText);
        Assert.NotEqual(info, plain);
    }

    // ---- support off: as any unknown firmware ----------------------------------------------------------

    [Fact]
    public void With_the_support_off_nothing_new_is_sent()
    {
        using var rig = new UniRig();
        rig.Open(support: false);
        rig.Connect();
        var status = rig.Safety.Status;
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.Equal("Open firmware 2.0.0", status.Firmware!.Name);
        Assert.False(status.Firmware.OpenCommands || status.Firmware.CanCalibrate);
        Assert.Empty(rig.OpenFrames);
        Assert.All(rig.Setup, f => Assert.Equal("next_page", f.Name)); // its own gains are left alone
        Assert.Contains("switched off", rig.Safety.WhyNoBelt(), StringComparison.Ordinal);
        Assert.Contains("switched off", rig.Safety.WhyNoTurn(900), StringComparison.Ordinal);
        Assert.False(rig.Safety.RequestBelt(BeltValue.Slack, 60, "test").Success);
        Run(rig);
        rig.Idle(12000);
        Assert.False(rig.Safety.RequestTurn(150, "test").Success);
        Assert.False(rig.Safety.RequestCalibration("test").Success);
        Assert.Empty(rig.OpenFrames);
        Assert.Empty(rig.Firmware);
        Assert.True(rig.Safety.Status.IsRunning);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(100)]
    [InlineData(400)]
    public void Another_firmware_gets_none_of_it_even_with_the_support_on(int version)
    {
        using var rig = new UniRig();
        if (version > 0)
        {
            rig.Reworked(version, flags: version == 100 ? 4 : 0);
        }

        Assert.True(rig.Safety.SetOpenFirmware(true));
        rig.Connect();
        Assert.False(rig.Safety.RequestBelt(BeltValue.Slack, 60, "test").Success);
        Run(rig);
        rig.Idle(3000);
        Assert.False(rig.Safety.RequestTurn(150, "test").Success);
        rig.Idle(1000);
        Assert.Empty(rig.OpenFrames);
    }

    // ---- support on --------------------------------------------------------------------------------------

    [Fact]
    public void Connecting_reads_the_flags_and_the_belt_and_ends_on_page_one()
    {
        using var rig = new UniRig();
        rig.Open(flags: 2 | 1024);
        rig.Connect();
        var status = rig.Safety.Status;
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.Equal(["show_flags", "show_belt"], rig.OpenFrames.Select(f => f.Name));
        Assert.Equal(0, rig.Page);
        Assert.Equal(1026, status.Firmware!.AllFlags);
        Assert.Contains(status.Firmware.FlagTexts, t => t.Contains("on trial", StringComparison.Ordinal));
        Assert.Equal(BeltSettings.BuiltIn, status.Firmware.Belt);
        Assert.Contains("its own balance settings", status.GainsNote, StringComparison.Ordinal);
        Assert.Null(status.Lockout);
        Assert.Null(status.Alert);
        Assert.Empty(rig.Frames);
    }

    [Fact]
    public void Gains_saved_in_the_robot_are_its_own_and_not_test_values()
    {
        using var rig = new UniRig();
        rig.Open(flags: 1);
        rig.Pages[1] = [580, 900, 360, 1400, 500];
        rig.Connect();
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Null(rig.Safety.Status.Lockout);
    }

    [Fact]
    public void A_hardware_fault_is_told()
    {
        using var rig = new UniRig();
        rig.Open(flags: 2 | 256);
        rig.Connect();
        Assert.Equal("The robot reports a hardware fault", rig.Safety.Status.Alert!.Title);
    }

    [Fact]
    public void Switching_the_support_on_or_off_reads_the_robot_again()
    {
        using var rig = new UniRig();
        rig.Open(support: false);
        rig.Connect();
        Assert.Empty(rig.OpenFrames);
        Assert.True(rig.Safety.SetOpenFirmware(true));
        rig.WaitForSettings();
        Assert.Equal(2, rig.OpenFrames.Count);
        Assert.True(rig.Safety.Status.Firmware!.OpenCommands);
        Assert.True(rig.Safety.SetOpenFirmware(false));
        Assert.False(rig.Safety.Status.Firmware!.OpenCommands);
        rig.WaitForSettings();
        Assert.Equal(2, rig.OpenFrames.Count);
    }

    [Fact]
    public void The_support_cannot_be_switched_while_armed()
    {
        using var rig = new UniRig();
        rig.Open();
        rig.ReadyToStart();
        Assert.False(rig.Safety.SetOpenFirmware(false));
        Assert.True(rig.Safety.Status.OpenFirmwareSupport);
    }

    [Theory]
    [InlineData(BeltValue.Slack, 60)]
    [InlineData(BeltValue.MaxChange, 450)]
    public void A_belt_value_is_set_on_page_six_and_read_back(BeltValue which, int value)
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        rig.OpenFrames.Clear();
        Assert.Null(rig.Safety.WhyNoBelt());
        Assert.True(rig.Safety.RequestBelt(which, value, "test").Success);
        Assert.False(rig.Safety.CheckReadiness(DriveMode.Supervised).CanArm);
        rig.WaitForSettings();
        var expected = BeltSettings.BuiltIn.With(which, value);
        Assert.Equal((expected.Slack, expected.MaxChange), rig.Belt);
        Assert.Equal(expected, rig.Safety.Status.Firmware!.Belt);
        Assert.Equal(["show_belt", which == BeltValue.Slack ? "belt_slack" : "belt_change"], rig.OpenFrames.Select(f => f.Name));
        Assert.Equal(0, rig.Page);
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Equal("Drive belt value set", rig.Safety.Status.Alert!.Title);
        Assert.Null(rig.Safety.Status.Lockout);
    }

    [Theory]
    [InlineData(BeltValue.Slack, 201)]
    [InlineData(BeltValue.Slack, -1)]
    [InlineData(BeltValue.MaxChange, 249)]
    [InlineData(BeltValue.MaxChange, 1001)]
    [InlineData(BeltValue.Slack, 85)] // in use already
    public void A_belt_value_out_of_bounds_is_refused(BeltValue which, int value)
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        rig.OpenFrames.Clear();
        Assert.False(rig.Safety.RequestBelt(which, value, "test").Success);
        rig.Advance(3000);
        Assert.Empty(rig.OpenFrames);
    }

    [Theory]
    [InlineData("upright")]
    [InlineData("armed")]
    [InlineData("wheel turning")]
    public void A_belt_value_needs_a_robot_lying_still(string what)
    {
        using var rig = new UniRig();
        rig.Open();
        if (what == "armed")
        {
            rig.ReadyToStart();
        }
        else
        {
            rig.Connect();
        }

        rig.OpenFrames.Clear();
        if (what == "upright")
        {
            rig.Upright();
        }
        else if (what == "wheel turning")
        {
            rig.Drive = 5;
        }

        rig.Advance(400);
        Assert.False(rig.Safety.RequestBelt(BeltValue.Slack, 60, "test").Success);
        rig.Idle(2000);
        Assert.Empty(rig.OpenFrames);
    }

    [Fact]
    public void A_belt_value_that_is_not_taken_ends_it_there()
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        rig.OpenFrames.Clear();
        Assert.True(rig.Safety.RequestBelt(BeltValue.Slack, 60, "test").Success);
        for (var i = 0; i < 1000 && rig.Page != 5; i++)
        {
            rig.Advance(5);
        }

        rig.Deaf = true;
        rig.Advance(6000);
        Assert.Equal(GainsState.Failed, rig.Safety.Status.Gains);
        Assert.NotNull(rig.Safety.Status.Lockout);
        Assert.Equal(["show_belt", "belt_slack"], rig.OpenFrames.Select(f => f.Name)); // once, never again
        Assert.False(rig.Safety.CheckReadiness(DriveMode.Supervised).CanArm);
    }

    // ---- runs ---------------------------------------------------------------------------------------------

    [Fact]
    public void The_app_never_calibrates_the_open_firmware_by_itself()
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        Run(rig);
        rig.Idle(28000);
        Assert.Empty(rig.Firmware);
    }

    [Fact]
    public void Its_own_calibration_gets_the_time_it_takes()
    {
        using var rig = new UniRig();
        rig.Open();
        rig.CalibratesTo = (310, 100);
        rig.Connect();
        Run(rig);
        rig.Idle(2000);
        Assert.True(rig.Safety.RequestCalibration("test").Success);
        rig.Idle(12000);
        Assert.True(rig.Safety.Status.Calibrating); // up to 10 s of waiting for calm, then 5 s
        rig.Idle(4000);
        Assert.False(rig.Safety.Status.Calibrating);
        Assert.Equal("calibrate_zero", Assert.Single(rig.Firmware).Name);
    }

    [Theory]
    [InlineData(0, 1000)]
    [InlineData(100, 400)]
    [InlineData(200, 400)]
    public void A_held_direction_is_repeated_in_time_for_the_firmware(int version, int expected)
    {
        using var rig = new UniRig();
        if (version == 200)
        {
            rig.Open(support: false); // also without the support: these are the known frames
        }
        else if (version == 100)
        {
            rig.ReworkedAtTarget();
        }

        rig.Connect();
        Run(rig);
        rig.Idle(2000);
        rig.Frames.Clear();
        rig.Hold(Ahead, 5000);
        var gaps = rig.Frames.Where(f => f.Name == "forward").Zip(rig.Frames.Where(f => f.Name == "forward").Skip(1), (a, b) => (b.Time - a.Time).TotalMilliseconds).ToList();
        Assert.All(gaps.Skip(2), g => Assert.InRange(g, expected, expected + 60));
        if (version > 0)
        {
            Assert.All(gaps, g => Assert.True(g < 600, $"{g} ms: the open firmware lets a direction go after 600 ms"));
        }

        // The release finds the line free.
        var released = rig.Time.GetUtcNow();
        rig.Idle(400);
        Assert.InRange((rig.Frames.First(f => f.Time >= released && f.Name == UniRig.Neutral).Time - released).TotalMilliseconds, 0, 260);
        rig.AssertGaps();
    }

    [Fact]
    public void A_turn_by_angle_shows_the_flags_first_and_ends_with_them()
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        Run(rig);
        rig.Idle(2000);
        rig.OpenFrames.Clear();
        Assert.Null(rig.Safety.WhyNoTurn(900));
        Assert.True(rig.Safety.RequestTurn(900, "test").Success);
        rig.Idle(1500);
        Assert.Equal(["show_flags", "turn_left_90"], rig.OpenFrames.Select(f => f.Name));
        Assert.True(rig.Safety.Status.Turning);
        (rig.WheelA, rig.WheelB) = (70, 30); // a turn may use more than a standing robot
        rig.Idle(600);
        Assert.True(rig.Safety.Status.IsRunning);
        (rig.WheelA, rig.WheelB) = (8, -8);
        rig.Idle(3000);
        rig.OpenFlags &= ~32;
        rig.Idle(600);
        Assert.False(rig.Safety.Status.Turning);
        Assert.Contains("over after", rig.Safety.Status.TurnNote, StringComparison.Ordinal);
        Assert.Null(rig.Safety.Status.Lockout); // another page is not a changed setting
        Assert.Equal(2, rig.OpenFrames.Count);

        // A second one needs no page first.
        Assert.True(rig.Safety.RequestTurn(-150, "test").Success);
        rig.Idle(500);
        Assert.Equal("turn_right_15", rig.OpenFrames[^1].Name);
        var all = rig.Frames.Concat(rig.OpenFrames).OrderBy(f => f.Time).ToList();
        Assert.All(all.Zip(all.Skip(1)), p => Assert.True(p.Second.Time - p.First.Time >= TimeSpan.FromMilliseconds(200), $"{p.First.Name} then {p.Second.Name}"));
    }

    [Fact]
    public void After_a_run_with_a_turn_the_pages_are_read_from_the_start_again()
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        Run(rig);
        rig.Idle(2000);
        Assert.True(rig.Safety.RequestTurn(150, "test").Success);
        rig.Idle(1000);
        rig.Safety.Disarm();
        rig.Advance(500);
        Assert.Equal("The run ended before the turn did.", rig.Safety.Status.TurnNote);
        Assert.False(rig.Safety.Status.Turning);
        rig.OpenFlags &= ~32;
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Equal(0, rig.Page);
        Assert.Null(rig.Safety.Status.Lockout);
    }

    [Theory]
    [InlineData("refused", "refused the turn")]
    [InlineData("deaf", "did not show its flags")]
    [InlineData("direction", "A direction was pressed")]
    [InlineData("ended", "Ended where it was")]
    public void A_turn_that_does_not_run_its_course_is_told(string what, string note)
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        Run(rig);
        rig.Idle(2000);
        rig.OpenFrames.Clear();
        rig.RefusesTurn = what == "refused";
        rig.Deaf = what == "deaf";
        Assert.True(rig.Safety.RequestTurn(450, "test").Success);
        rig.Idle(1200);
        if (what == "direction")
        {
            rig.Hold(Ahead, 300);
        }
        else if (what == "ended")
        {
            rig.Safety.EndTurn("test");
        }

        rig.Idle(1500);
        Assert.False(rig.Safety.Status.Turning);
        Assert.Contains(note, rig.Safety.Status.TurnNote, StringComparison.Ordinal);
        Assert.True(rig.Safety.Status.IsRunning); // it goes on balancing
        Assert.Equal(what == "ended", rig.OpenFrames.Any(f => f.Name == "end_turn"));
        Assert.Equal(what == "deaf" ? 0 : 1, rig.OpenFrames.Count(f => f.Name == "turn_left_45"));
    }

    [Theory]
    [InlineData("not running", "Only while it balances")]
    [InlineData("too early", "Wait until it has balanced")]
    [InlineData("key held", "Release all direction keys")]
    [InlineData("short run", "Too little run time")]
    [InlineData("other angle", "does not offer")]
    [InlineData("calibrating", "calibration is over")]
    public void A_turn_is_refused_with_a_reason(string what, string reason)
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        if (what != "not running")
        {
            Run(rig, what == "short run" ? 10 : 30);
            rig.Idle(what == "too early" ? 200 : 2000);
        }

        if (what == "key held")
        {
            rig.Hold(Ahead, 100);
        }
        else if (what == "calibrating")
        {
            Assert.True(rig.Safety.RequestCalibration("test").Success);
        }

        rig.OpenFrames.Clear();
        var result = rig.Safety.RequestTurn(what == "other angle" ? 3600 : 900, "test");
        Assert.False(result.Success);
        Assert.Contains(reason, result.Message, StringComparison.Ordinal);
        rig.Idle(400);
        Assert.Empty(rig.OpenFrames);
    }

    [Fact]
    public void The_stop_goes_out_first_during_a_turn_too()
    {
        using var rig = new UniRig();
        rig.Open();
        rig.Connect();
        Run(rig);
        rig.Idle(2000);
        Assert.True(rig.Safety.RequestTurn(900, "test").Success);
        rig.Idle(1200);
        rig.Frames.Clear();
        rig.Safety.EmergencyStop("test");
        rig.Advance(500);
        Assert.Equal(UniRig.Stop, rig.Names.First());
        Assert.False(rig.Safety.IsArmed);
        Assert.False(rig.Safety.Status.Turning);
    }

    private static void Run(UniRig rig, int seconds = 30)
    {
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(seconds)));
        rig.Upright();
        rig.Advance(400);
        var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (8, -8);
        Assert.True(rig.Safety.Status.IsRunning);
    }

    private static int[] TestVectorsInts(System.Text.Json.JsonElement list) => [.. list.EnumerateArray().Select(v => v.GetInt32())];

    /// <summary>CRC-8/SMBUS, written again here so that the fixed bytes are checked by something else.</summary>
    private static byte Crc(IEnumerable<byte> bytes)
    {
        var crc = 0;
        foreach (var b in bytes)
        {
            crc ^= b;
            for (var i = 0; i < 8; i++)
            {
                crc = (crc & 0x80) != 0 ? ((crc << 1) ^ 0x07) & 0xFF : crc << 1;
            }
        }

        return (byte)crc;
    }
}
