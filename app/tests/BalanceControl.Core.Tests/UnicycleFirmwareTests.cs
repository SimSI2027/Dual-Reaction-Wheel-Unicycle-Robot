using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>
/// A reworked firmware reports itself on the fourth settings page (docs/devices/unicycle/protocol.md).
/// The app reads that, uses what it offers and never sends its two commands to the stock program.
/// </summary>
public sealed class UnicycleFirmwareTests
{
    private static readonly UnicycleProfile Uni = UnicycleProfile.Instance;
    private static readonly DriveIntent Ahead = new(1, 0);
    private static readonly TimeSpan TenSeconds = TimeSpan.FromSeconds(10);

    // ---- reading the page ---------------------------------------------------------------------------

    [Fact]
    public void The_fourth_page_tells_the_firmware()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("firmware_pages").EnumerateArray())
        {
            var page = UnicycleProfile.Page([.. v.GetProperty("page").EnumerateArray().Select(n => n.GetInt32())]);
            var info = Uni.ReadFirmware(page);
            Assert.NotNull(info);
            Assert.Equal(v.GetProperty("reworked").GetBoolean(), info.IsReworked);
            Assert.Equal(v.GetProperty("zero_roll").GetDouble(), info.ZeroRoll);
            Assert.Equal(v.GetProperty("zero_pitch").GetDouble(), info.ZeroPitch);
            Assert.True(Uni.IsRecordedTuning(page)); // its report, not a test value
            if (!info.IsReworked)
            {
                Assert.Equal("Stock firmware", info.Name);
                Assert.Null(info.DeadMan);
                Assert.False(info.CanCalibrate || info.StartChecks);
                Assert.Empty(info.WheelLimits);
                continue;
            }

            Assert.Equal("Reworked firmware " + v.GetProperty("version").GetString(), info.Name);
            Assert.Equal(v.GetProperty("reason").GetInt32(), info.Reason);
            Assert.Equal(v.GetProperty("flags").GetInt32(), info.Flags);
            Assert.Equal(v.TryGetProperty("calibrated", out var c) && c.GetBoolean(), info.ZeroCalibrated);
            Assert.Equal(v.TryGetProperty("refusal", out var r) && r.GetBoolean(), info.ReasonIsRefusal);
            Assert.Equal(v.TryGetProperty("calibration_refused", out var x) && x.GetBoolean(), info.CalibrationRefused);
            Assert.Equal(info.Reason == 0, info.ReasonText is null);
            Assert.Equal(TimeSpan.FromSeconds(3), info.DeadMan);
            Assert.True(info.CanCalibrate && info.StartChecks);
            Assert.Equal([72, 85], info.WheelLimits.Select(l => l.Speed));
        }
    }

    [Fact]
    public void Other_pages_and_impossible_numbers_are_no_firmware_report()
    {
        foreach (var v in TestVectors.Unicycle.GetProperty("not_firmware_pages").EnumerateArray())
        {
            var values = v.EnumerateArray().Select(n => n.GetInt32()).ToArray();
            Assert.True(Uni.ReadFirmware(UnicycleProfile.Page(values)) is null, string.Join(' ', values));
        }
    }

    [Fact]
    public void Every_reason_and_flag_has_words()
    {
        foreach (var reason in Enumerable.Range(1, 10).Concat(Enumerable.Range(20, 6)))
        {
            var text = UnicycleFirmware.DescribeReason(reason);
            Assert.DoesNotContain("does not know", text, StringComparison.Ordinal);
            Assert.Equal(reason >= 20, text.StartsWith("start refused", StringComparison.Ordinal));
        }

        Assert.Contains("code 77", UnicycleFirmware.DescribeReason(77), StringComparison.Ordinal);
        Assert.Equal(5, Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 100, 0, 31))!.FlagTexts.Count);
        Assert.Contains("busy saving", UnicycleFirmware.DescribeReason(25), StringComparison.Ordinal);
        Assert.Contains("1.5°", UnicycleFirmware.DescribeReason(21), StringComparison.Ordinal);
    }

    [Fact]
    public void A_newer_major_version_is_read_but_its_commands_are_not_used()
    {
        var info = Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 200, 0, 0))!;
        Assert.True(info.IsReworked);
        Assert.Equal("2.0.0", info.VersionText);
        Assert.False(info.CanCalibrate || info.StartChecks);
        Assert.Null(info.DeadMan);
    }

    // ---- the two frames -----------------------------------------------------------------------------

    [Fact]
    public void The_zero_commands_are_the_shared_ones_and_need_a_reworked_firmware()
    {
        var shared = TestVectors.Unicycle.GetProperty("frames").GetProperty("firmware").EnumerateArray().ToList();
        var ours = UnicycleFrameCodec.Frames.Where(f => f.Command.NeedsReworkedFirmware).ToList();
        Assert.Equal(["calibrate_zero", "factory_zero"], ours.Select(f => f.Name));
        Assert.Equal(shared.Select(v => v.GetProperty("name").GetString()), ours.Select(f => f.Name));
        foreach (var (v, frame) in shared.Zip(ours))
        {
            Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
            Assert.False(frame.Command.IsAction);
            Assert.False(frame.Command.IsSetup);
        }

        var (calibrate, factory) = (DriveCommand.Calibrate, DriveCommand.FactoryZero);

        // Never without the firmware, whatever else holds.
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, calibrate, supervised: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, factory, setup: true));

        // Calibrate: only in a supervised run. Factory zeros: only under the rules of the settings step.
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, calibrate, reworked: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, calibrate, supervised: true, setup: true, reworked: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, factory, reworked: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(Uni, factory, supervised: true, reworked: true));
        Assert.Equal("7976C10A0D", Convert.ToHexString(FrameEncoder.Encode(Uni, calibrate, supervised: true, reworked: true).Bytes.Span));
        Assert.Equal("7976C20A0D", Convert.ToHexString(FrameEncoder.Encode(Uni, factory, setup: true, reworked: true).Bytes.Span));

        // And never to the bike.
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(BalanceBikeProfile.Instance, calibrate, supervised: true, reworked: true));
        Assert.Throws<InvalidOperationException>(() => FrameEncoder.Encode(BalanceBikeProfile.Instance, factory, setup: true, reworked: true));
    }

    [Fact]
    public void Every_other_slider_value_is_forbidden()
    {
        for (var value = 0; value < 256; value++)
        {
            byte[] frame = [0x79, 0x76, (byte)value, 0x0A, 0x0D];
            Assert.Equal(value is 0xC1 or 0xC2, Uni.ForbiddenReason(frame) is null);
        }

        Assert.NotNull(Uni.ForbiddenReason([0x79, 0x62, 0x09, 0x0A, 0x0D])); // key 9 saves: never
    }

    // ---- the stock program: exactly as before ---------------------------------------------------------

    [Fact]
    public void The_stock_program_is_recognised_and_gets_none_of_this()
    {
        using var rig = new UniRig();
        rig.Connect();
        var status = rig.Safety.Status;
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.NotNull(status.Firmware);
        Assert.False(status.Firmware.IsReworked);
        Assert.Null(rig.Telemetry.Snapshot().Zeros);
        Assert.Contains("They last until it is switched off", status.GainsNote, StringComparison.Ordinal);
        Assert.Equal(4 + 3, rig.Setup.Count); // four page keys and three pages, as in 0.5.2

        Assert.False(rig.Safety.RequestFactoryZero("test").Success);
        Assert.False(rig.Safety.RequestCalibration("test").Success);
        rig.Advance(3000);
        Assert.Empty(rig.Firmware);
        Assert.Empty(rig.Frames);
        Assert.Equal(7, rig.Setup.Count);
    }

    [Fact]
    public void On_the_stock_program_a_run_is_as_before_and_calibrating_is_refused()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        Assert.True(rig.Safety.Status.IsRunning);

        // No reaction wheel moves in the scripted robot: on the stock program that is not a refused start.
        rig.Idle(2500);
        Assert.True(rig.Safety.Status.IsRunning);
        var asked = rig.Safety.RequestCalibration("test");
        Assert.False(asked.Success);
        Assert.Contains("stock firmware", asked.Message, StringComparison.Ordinal);
        rig.Idle(1500);
        Assert.False(rig.Safety.IsArmed); // the 3 s limit
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));

        // Lying down afterwards: no second round of pages.
        rig.Upright(1.7, -95);
        rig.Advance(8000);
        Assert.Equal(7, rig.Setup.Count);
        Assert.Empty(rig.Firmware);
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        rig.AssertGaps();
    }

    [Fact]
    public void Losing_the_link_to_the_stock_program_says_it_keeps_its_last_command()
    {
        using var rig = new UniRig();
        rig.StartRun();
        rig.Idle(600);
        rig.Link.Drop();
        var message = rig.Safety.Status.Alert!.Message;
        Assert.Contains("keeps its last command", message, StringComparison.Ordinal);
        Assert.DoesNotContain("by itself", message, StringComparison.Ordinal);
    }

    // ---- a reworked firmware ----------------------------------------------------------------------------

    [Fact]
    public void A_reworked_firmware_is_recognised_while_the_pages_are_turned()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.Connect();
        var status = rig.Safety.Status;
        Assert.Equal(GainsState.Done, status.Gains); // no "test values kept"
        Assert.Equal("Reworked firmware 1.0.0", status.Firmware!.Name);
        Assert.Equal(["next_page", "next_page", "next_page", "next_page"], rig.Setup.Select(s => s.Name)); // nothing written: it starts calm
        Assert.Contains("This firmware starts with them", status.GainsNote, StringComparison.Ordinal);
        Assert.Empty(rig.Frames);
        Assert.Empty(rig.Firmware);
        Assert.True(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks.Single(c => c.Title == "Balance settings").Passed);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Firmware: Reworked firmware 1.0.0");
    }

    [Fact]
    public void Its_own_zeros_are_used_for_the_start_window()
    {
        using var rig = new UniRig();
        rig.Reworked(flags: UnicycleFirmware.FlagSaved);
        (rig.Pages[3][0], rig.Pages[3][1]) = (450, 20); // saved earlier: 4.5 and 0.2
        rig.Connect();
        var info = rig.Safety.Status.Firmware!;
        Assert.Equal((4.5, 0.2), (info.ZeroRoll, info.ZeroPitch));
        Assert.Equal(new BalanceZeros(4.5, 0.2), rig.Telemetry.Snapshot().Zeros);

        rig.MeasureBalancePoint(4.5, 0.2);
        Assert.Equal(BalancePointVerdict.Good, rig.Point.Evaluate().Verdict); // measured against the zeros in use
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        rig.Upright(4.5, 0.2);
        rig.Advance(400);
        Assert.Equal(0.0, rig.Telemetry.Snapshot().Lean!.Value, 3);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1800);
        Assert.Null(rig.Safety.Status.StartGate);

        // The stock zeros are 1.5 degrees away from these: outside the one-degree window.
        rig.Upright(3.0, 1.0);
        rig.Idle(600);
        Assert.Contains("Hold it within", rig.Safety.Status.StartGate, StringComparison.Ordinal);
    }

    [Fact]
    public void A_refused_start_ends_the_run_and_the_reason_is_read_lying_down()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.RefuseStart = 21;
        rig.ReadyToStart();
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        Assert.True(rig.Safety.Status.IsRunning);

        rig.Idle(3000); // no wheel moves
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.False(rig.Safety.IsArmed);
        Assert.True(rig.Safety.Status.StopConfirmed);
        Assert.Equal("The robot refused the start", rig.Safety.Status.Alert!.Title);
        Assert.Equal([UniRig.Stop, UniRig.Neutral], rig.Names.TakeLast(2));
        var ended = (rig.Frames[^2].Time - rig.Frames[0].Time).TotalSeconds;
        Assert.InRange(ended, 2.4, 3.0);

        // Still held upright: nothing is read, and arming waits for it.
        var setup = rig.Setup.Count;
        rig.Advance(3000);
        Assert.Equal(setup, rig.Setup.Count);
        Assert.Equal(GainsState.Waiting, rig.Safety.Status.Gains);
        Assert.False(rig.Safety.CheckReadiness(DriveMode.Supervised).CanArm);

        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        Assert.Equal(setup + 4, rig.Setup.Count);
        Assert.All(rig.Setup.Skip(setup), s => Assert.Equal("next_page", s.Name));
        var status = rig.Safety.Status;
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.Equal(21, status.Firmware!.Reason);
        Assert.True(status.Firmware.ReasonIsRefusal);
        Assert.Contains("still moving", status.FirmwareNote, StringComparison.Ordinal);
        Assert.Equal("The robot refused the start", status.Alert!.Title);
        Assert.Contains("still moving", status.Alert.Message, StringComparison.Ordinal);
        Assert.Empty(rig.Firmware);
        rig.AssertGaps();
    }

    [Fact]
    public void A_start_that_is_taken_is_no_refusal_and_the_state_is_read_after_the_run()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.ReadyToStart();
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (9, -7);
        rig.Idle(2500);
        Assert.True(rig.Safety.Status.IsRunning);
        (rig.WheelA, rig.WheelB) = (0, 0); // calm later in the run is fine
        rig.Idle(1200);
        Assert.False(rig.Safety.IsArmed); // the limit
        Assert.Equal("Run ended", rig.Safety.Status.Alert!.Title);

        var setup = rig.Setup.Count;
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        Assert.Equal(setup + 4, rig.Setup.Count);
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Equal(0, rig.Safety.Status.Firmware!.Reason);
        Assert.Null(rig.Safety.Status.FirmwareNote);
        Assert.Equal("Run ended", rig.Safety.Status.Alert!.Title); // no new alert without a reason
    }

    [Fact]
    public void A_stop_by_the_firmware_itself_is_told_after_the_run()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.ReadyToStart();
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (30, -30);
        rig.Idle(1000);
        rig.Pages[3][3] = 3; // its own reaction wheel limit
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95); // it fell
        rig.Idle(400);
        Assert.False(rig.Safety.IsArmed);
        rig.WaitForSettings();
        var status = rig.Safety.Status;
        Assert.Equal(3, status.Firmware!.Reason);
        Assert.False(status.Firmware.ReasonIsRefusal);
        Assert.Equal("The robot stopped by itself", status.Alert!.Title);
        Assert.Contains("a reaction wheel ran too fast", status.FirmwareNote, StringComparison.Ordinal);
    }

    [Fact]
    public void Losing_the_link_to_a_reworked_firmware_names_its_dead_man_and_still_owes_the_stop()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.ReadyToStart();
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (12, -12);
        rig.Idle(600);
        rig.Link.Drop();
        var status = rig.Safety.Status;
        Assert.Equal(AlertLevel.Critical, status.Alert!.Level);
        Assert.Contains("stops by itself within 3 s", status.Alert.Message, StringComparison.Ordinal);
        Assert.Contains("Switch it off now", status.Alert.Message, StringComparison.Ordinal);
        Assert.False(status.StopConfirmed); // every stop of the app stays
        Assert.Null(status.Firmware); // read again in the next connection

        for (var i = 0; i < 1000 && !rig.Connection.IsConnected; i++)
        {
            rig.Advance(5);
        }

        rig.Hook();
        rig.Advance(1500);
        Assert.StartsWith("stop", rig.Link.Written[0], StringComparison.Ordinal);
    }

    // ---- calibrate ------------------------------------------------------------------------------------

    [Fact]
    public void Calibrating_goes_out_once_in_a_calm_supervised_run_and_is_read_after_it()
    {
        using var rig = new UniRig();
        rig.ReworkedAtTarget(); // no calibration of the app's own
        rig.CalibratesTo = (321, 94);
        Running(rig, TenSeconds);
        rig.Idle(1600); // settled

        var asked = rig.Safety.RequestCalibration("test");
        Assert.True(asked.Success, asked.Message);
        rig.Idle(400);
        Assert.Equal("calibrate_zero", Assert.Single(rig.Firmware).Name);
        Assert.True(rig.Safety.Status.Calibrating);
        Assert.Contains("touch nothing", rig.Safety.Status.CalibrationNote, StringComparison.Ordinal);
        Assert.False(rig.Safety.RequestCalibration("again").Success);

        // "Released" keeps going out, so the firmware's dead-man stays quiet.
        var from = rig.Frames.Count;
        rig.Idle(5600);
        Assert.InRange(rig.Frames.Count - from, 20, 29);
        Assert.All(rig.Frames.Skip(from), f => Assert.Equal(UniRig.Neutral, f.Name));
        Assert.False(rig.Safety.Status.Calibrating);
        Assert.Single(rig.Firmware);
        Assert.Equal(3.5, rig.Safety.Status.Firmware!.ZeroRoll); // not known before it lies still

        rig.Idle(3000); // the limit
        Assert.False(rig.Safety.IsArmed);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        var status = rig.Safety.Status;
        Assert.Equal((3.21, 0.94), (status.Firmware!.ZeroRoll, status.Firmware.ZeroPitch));
        Assert.True(status.Firmware.ZeroCalibrated);
        Assert.Equal("Balance zero calibrated", status.Alert!.Title);
        Assert.Equal(new BalanceZeros(3.21, 0.94), rig.Telemetry.Snapshot().Zeros);
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.Null(status.Lockout);
        Assert.Single(rig.Firmware);
        AssertAllGaps(rig);
    }

    [Fact]
    public void A_calibration_that_was_not_taken_is_said()
    {
        using var rig = new UniRig();
        rig.ReworkedAtTarget(); // no calibration of the app's own
        Running(rig, TenSeconds);
        rig.Idle(1600);
        Assert.True(rig.Safety.RequestCalibration("test").Success);
        rig.Idle(9000);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        Assert.Equal("Calibration not taken", rig.Safety.Status.Alert!.Title);
        Assert.Equal(3.5, rig.Safety.Status.Firmware!.ZeroRoll); // what it held before
        Assert.True(rig.Safety.Status.Firmware.CalibrationRefused); // page 4 with flag 16 is still the firmware's page
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains);
        Assert.Null(rig.Safety.Status.Lockout);
        Assert.True(rig.Safety.CheckReadiness(DriveMode.Supervised).CanArm);
    }

    [Fact]
    public void A_calibration_without_an_answer_is_not_called_taken()
    {
        using var rig = new UniRig();
        rig.ReworkedAtTarget(); // no calibration of the app's own
        rig.CalibrationLost = true;
        Running(rig, TenSeconds);
        rig.Idle(1600);
        Assert.True(rig.Safety.RequestCalibration("test").Success);
        rig.Idle(9000);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        Assert.Equal("Calibration: zero unchanged", rig.Safety.Status.Alert!.Title);
        Assert.Equal(AlertLevel.Warning, rig.Safety.Status.Alert.Level);
        Assert.False(rig.Safety.Status.Firmware!.CalibrationRefused);
    }

    [Fact]
    public void A_start_refused_while_a_fault_is_held_is_told_as_a_refusal()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.RefuseStart = 3; // the firmware keeps the fault's reason while it refuses
        rig.ReadyToStart();
        rig.Safety.RequestStart("test");
        rig.Idle(2700); // no wheel moves
        Assert.False(rig.Safety.IsArmed);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        var status = rig.Safety.Status;
        Assert.Equal(3, status.Firmware!.Reason);
        Assert.Equal("The robot refused the start", status.Alert!.Title);
        Assert.Contains("still holds its last fault", status.FirmwareNote, StringComparison.Ordinal);
        Assert.Contains("a reaction wheel ran too fast", status.FirmwareNote, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("not running")]
    [InlineData("too early")]
    [InlineData("direction held")]
    [InlineData("wheels fast")]
    [InlineData("short run")]
    [InlineData("newer firmware")]
    public void Calibrating_is_refused_with_a_reason(string what)
    {
        using var rig = new UniRig();
        rig.Reworked(what == "newer firmware" ? 200 : 100);
        (rig.Pages[3][0], rig.Pages[3][1], rig.Pages[3][4]) = (350, 100, 4); // no calibration of the app's own
        if (what == "not running")
        {
            rig.ReadyToStart();
        }
        else
        {
            Running(rig, what == "short run" ? TimeSpan.FromSeconds(3) : TenSeconds);
            rig.Idle(what == "too early" ? 200 : 1600);
        }

        if (what == "direction held")
        {
            rig.Hold(Ahead, 100);
        }
        else if (what == "wheels fast")
        {
            (rig.WheelA, rig.WheelB) = (45, -12);
            rig.Idle(400);
        }

        var asked = rig.Safety.RequestCalibration("test");
        Assert.False(asked.Success);
        Assert.Contains(what switch
        {
            "not running" => "Only while it balances",
            "too early" => "Wait until",
            "direction held" => "Release all direction keys",
            "wheels fast" => "must be calm",
            "short run" => "Choose a longer run",
            _ => "newer than the app knows",
        }, asked.Message, StringComparison.Ordinal);
        if (what == "direction held")
        {
            rig.Hold(Ahead, 600);
        }
        else
        {
            rig.Idle(600);
        }

        Assert.Empty(rig.Firmware);
    }

    [Fact]
    public void A_direction_cancels_a_calibration_under_way()
    {
        using var rig = new UniRig();
        rig.ReworkedAtTarget(); // no calibration of the app's own
        rig.CalibratesTo = null;
        Running(rig, TenSeconds);
        rig.Idle(1600);
        Assert.True(rig.Safety.RequestCalibration("test").Success);
        rig.Idle(1000);
        Assert.True(rig.Safety.Status.Calibrating);
        rig.Hold(Ahead, 300);
        Assert.False(rig.Safety.Status.Calibrating);
        Assert.Null(rig.Safety.Status.CalibrationNote);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Calibration cancelled");
        Assert.Single(rig.Firmware);
    }

    // ---- the app's own calibration (owner, 2026-12-14) ---------------------------------------------------

    [Fact]
    public void The_app_calibrates_once_in_the_first_supervised_run_when_the_zeros_are_off_the_target()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.CalibratesTo = (348, 103);
        Running(rig, TenSeconds);
        rig.Idle(1300);
        Assert.Empty(rig.Firmware); // not before it balanced and its reaction wheels stayed calm for 1.5 s
        rig.Idle(800);
        Assert.Equal("calibrate_zero", Assert.Single(rig.Firmware).Name);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Automatic calibration asked for");
        Assert.True(rig.Safety.Status.Calibrating);

        rig.Idle(8000); // the limit
        Assert.False(rig.Safety.IsArmed);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        var status = rig.Safety.Status;
        Assert.Equal((3.48, 1.03), (status.Firmware!.ZeroRoll, status.Firmware.ZeroPitch));
        Assert.Equal("Balance zero calibrated by the app", status.Alert!.Title);
        Assert.Contains("calibrates it again", status.Alert.Message, StringComparison.Ordinal);
        Assert.Single(rig.Firmware); // no factory zeros
        Assert.True(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks.Single(c => c.Title == "Balance settings").Passed);
        AssertAllGaps(rig);
    }

    [Fact]
    public void A_calibration_by_the_app_that_ends_out_of_range_is_undone_lying_still()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.CalibratesTo = (390, 100); // 0.4 from the target: the firmware takes it, the app does not keep it
        Running(rig, TenSeconds);
        rig.Idle(10000);
        Assert.Equal("calibrate_zero", Assert.Single(rig.Firmware).Name);
        Assert.False(rig.Safety.IsArmed);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        rig.WaitForSettings(); // the factory zeros, then the pages read back
        var status = rig.Safety.Status;
        Assert.Equal(["calibrate_zero", "factory_zero"], rig.Firmware.Select(f => f.Name));
        Assert.Equal((3.0, 1.0), (status.Firmware!.ZeroRoll, status.Firmware.ZeroPitch));
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Automatic calibration out of range: undoing it");
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Calibration out of range" || e.Message == "Factory zeros requested");
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.True(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks.Single(c => c.Title == "Balance settings").Passed);
        AssertAllGaps(rig);
    }

    [Fact]
    public void Undoing_waits_until_it_lies_still_and_blocks_arming_until_then()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.CalibratesTo = (280, 100);
        Running(rig, TenSeconds);
        rig.Idle(10000);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        for (var i = 0; i < 2000 && !rig.Journal.Snapshot().Any(e => e.Message == "Automatic calibration out of range: undoing it"); i++)
        {
            rig.Advance(5);
        }

        // From the moment the app knows, until the factory zeros were read back, arming waits.
        for (var i = 0; i < 100 && rig.Firmware.Count < 2; i++)
        {
            Assert.False(rig.Safety.CheckReadiness(DriveMode.Supervised).CanArm);
            rig.Advance(5);
        }

        Assert.Equal(["calibrate_zero", "factory_zero"], rig.Firmware.Select(f => f.Name));
        Assert.False(rig.Safety.CheckReadiness(DriveMode.Supervised).CanArm);
        rig.WaitForSettings();
        Assert.Equal(3.0, rig.Safety.Status.Firmware!.ZeroRoll);
        Assert.True(rig.Safety.CheckReadiness(DriveMode.Supervised).Checks.Single(c => c.Title == "Balance settings").Passed);
    }

    [Fact]
    public void The_app_does_not_calibrate_a_robot_already_at_the_target_or_twice_in_a_connection()
    {
        using var rig = new UniRig();
        rig.ReworkedAtTarget();
        Running(rig, TenSeconds);
        rig.Idle(10000);
        Assert.Empty(rig.Firmware);

        using var second = new UniRig();
        second.Reworked();
        second.CalibratesTo = null; // refused: flag 16
        Running(second, TenSeconds);
        second.Idle(10000);
        (second.WheelA, second.WheelB) = (0, 0);
        second.Upright(1.7, -95);
        second.WaitForSettings();
        Assert.Equal("Calibration not taken", second.Safety.Status.Alert!.Title);

        // Another run in the same connection: no second try.
        second.Upright();
        second.Advance(400);
        Assert.True(second.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        second.Idle(1800);
        second.Safety.RequestStart("test");
        second.Idle(25);
        (second.WheelA, second.WheelB) = (8, -8);
        second.Idle(9000);
        Assert.Single(second.Firmware);
    }

    [Theory]
    [InlineData("unsupervised")]
    [InlineData("reaction wheels restless")]
    [InlineData("short run")]
    [InlineData("direction held")]
    public void The_app_calibrates_only_when_its_button_would(string what)
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.CalibratesTo = (348, 103);
        if (what == "unsupervised")
        {
            // Without supervised verification nothing runs at all: started at its own button, the app only watches.
            rig.Connect();
            rig.Upright();
            rig.Advance(400);
            (rig.WheelA, rig.WheelB) = (8, -8);
            rig.Idle(10000);
            Assert.Empty(rig.Firmware);
            return;
        }

        Running(rig, what == "short run" ? TimeSpan.FromSeconds(3) : TenSeconds);
        for (var i = 0; i < 40; i++)
        {
            if (what == "reaction wheels restless")
            {
                (rig.WheelA, rig.WheelB) = i % 2 == 0 ? (14, -2) : (2, -14);
                rig.Idle(250);
            }
            else if (what == "direction held")
            {
                rig.Hold(Ahead, 250);
            }
            else
            {
                rig.Idle(250);
            }
        }

        Assert.Empty(rig.Firmware);
    }

    [Fact]
    public void After_a_power_cycle_the_app_calibrates_again()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.CalibratesTo = (352, 98);
        Running(rig, TenSeconds);
        rig.Idle(10000);
        (rig.WheelA, rig.WheelB) = (0, 0);
        rig.Upright(1.7, -95);
        rig.WaitForSettings();
        Assert.Equal(3.52, rig.Safety.Status.Firmware!.ZeroRoll);

        rig.PowerCycle();
        rig.WaitForSettings();
        Assert.Equal(3.0, rig.Safety.Status.Firmware!.ZeroRoll); // its RAM is gone
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TenSeconds));
        rig.Upright();
        rig.Advance(400);
        var armed = rig.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (8, -8);
        rig.Idle(4000);
        Assert.Equal(["calibrate_zero", "calibrate_zero"], rig.Firmware.Select(f => f.Name));
    }

    // ---- factory zeros --------------------------------------------------------------------------------

    [Fact]
    public void Factory_zeros_go_out_once_lying_still_and_are_read_back()
    {
        using var rig = new UniRig();
        rig.Reworked(flags: UnicycleFirmware.FlagCalibrated);
        (rig.Pages[3][0], rig.Pages[3][1]) = (380, 60);
        rig.Connect();
        Assert.True(rig.Safety.Status.Firmware!.ZeroCalibrated);
        Assert.Null(rig.Safety.WhyNoFactoryZero());

        var setup = rig.Setup.Count;
        var asked = rig.Safety.RequestFactoryZero("test");
        Assert.True(asked.Success, asked.Message);
        rig.Advance(300);
        Assert.Equal("factory_zero", Assert.Single(rig.Firmware).Name);
        Assert.False(rig.Safety.CheckReadiness(DriveMode.Supervised).CanArm); // until it is read back
        rig.WaitForSettings();
        var status = rig.Safety.Status;
        Assert.Equal(setup + 4, rig.Setup.Count);
        Assert.Equal((3.0, 1.0), (status.Firmware!.ZeroRoll, status.Firmware.ZeroPitch));
        Assert.False(status.Firmware.ZeroCalibrated);
        Assert.Equal(GainsState.Done, status.Gains);
        Assert.Single(rig.Firmware);
        Assert.Empty(rig.Frames);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Balance zero changed");
    }

    [Theory]
    [InlineData("upright")]
    [InlineData("armed")]
    [InlineData("wheel turning")]
    [InlineData("before the pages were read")]
    public void Factory_zeros_are_refused_unless_it_lies_still_disarmed(string what)
    {
        using var rig = new UniRig();
        rig.Reworked();
        if (what == "armed")
        {
            rig.ReadyToStart();
        }
        else
        {
            rig.Connect(settings: what != "before the pages were read");
        }

        if (what == "upright")
        {
            rig.Upright();
            rig.Advance(400);
        }
        else if (what == "wheel turning")
        {
            rig.WheelA = 5;
            rig.Advance(400);
        }

        Assert.False(rig.Safety.RequestFactoryZero("test").Success);
        Assert.NotNull(rig.Safety.WhyNoFactoryZero());
        rig.Idle(1500);
        Assert.Empty(rig.Firmware);
    }

    [Fact]
    public void A_firmware_seen_in_an_earlier_connection_does_not_count()
    {
        using var rig = new UniRig();
        rig.Reworked();
        rig.Connect();
        Assert.True(rig.Safety.Status.Firmware!.IsReworked);
        rig.Link.Drop();
        Assert.Null(rig.Safety.Status.Firmware);
        for (var i = 0; i < 1000 && !rig.Connection.IsConnected; i++)
        {
            rig.Advance(5);
        }

        rig.Hook();
        Assert.False(rig.Safety.RequestFactoryZero("test").Success); // not read yet in this connection
        rig.Advance(200);
        Assert.Empty(rig.Firmware);
        rig.WaitForSettings();
        Assert.True(rig.Safety.Status.Firmware!.IsReworked);
    }

    private static void Running(UniRig rig, TimeSpan limit)
    {
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(limit));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1800);
        rig.Safety.RequestStart("test");
        rig.Idle(25);
        (rig.WheelA, rig.WheelB) = (8, -8);
        Assert.True(rig.Safety.Status.IsRunning);
    }

    /// <summary>The calibrate frame keeps the same 200 ms distance to its neighbours as every other frame.</summary>
    private static void AssertAllGaps(UniRig rig)
    {
        var all = rig.Frames.Concat(rig.Firmware).OrderBy(f => f.Time).ToList();
        for (var i = 1; i < all.Count; i++)
        {
            Assert.True(all[i].Time - all[i - 1].Time >= TimeSpan.FromMilliseconds(200), $"{all[i - 1].Name} then {all[i].Name}");
        }
    }
}
