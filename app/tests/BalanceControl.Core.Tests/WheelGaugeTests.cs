using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>What the wheel display shows: bands, peaks, the sentence for screen readers and the drawn angle.</summary>
public sealed class WheelGaugeTests
{
    private static readonly UnicycleProfile Uni = UnicycleProfile.Instance;
    private static readonly BalanceRules Rules = Uni.Balance;
    private static readonly FirmwareInfo Reworked = Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 100, 0, 0))!;

    // ---- bands ----------------------------------------------------------------------------------------

    [Theory]
    [InlineData(0, false, WheelBand.Calm)]
    [InlineData(59, false, WheelBand.Calm)]
    [InlineData(60, false, WheelBand.Warning)] // the warning starts at 60, or at three quarters of a lower limit
    [InlineData(-99, false, WheelBand.Warning)]
    [InlineData(100, false, WheelBand.Limit)] // the app stops a standing run here too (owner's decision 2026-12-20, F3-LOG CD-22; was 72, before that 60)
    [InlineData(-100, false, WheelBand.Limit)]
    [InlineData(59, true, WheelBand.Calm)]
    [InlineData(60, true, WheelBand.Warning)] // while turning the warning starts at 60
    [InlineData(-99, true, WheelBand.Warning)]
    [InlineData(100, true, WheelBand.Limit)]
    [InlineData(-130, true, WheelBand.Limit)]
    public void A_flywheel_is_classified_against_the_limit_in_force(int speed, bool turning, WheelBand expected)
    {
        var scale = WheelScale.Flywheels(Rules, null, turning);
        Assert.Equal(expected, scale.Classify(speed));
        Assert.Equal(turning ? Rules.TurnStopWheel : Rules.StopWheel, scale.Stop);
    }

    [Fact]
    public void The_bands_are_the_ones_the_safety_controller_stops_at()
    {
        Assert.Equal(100, WheelScale.Flywheels(Rules, null, turning: false).Stop);
        Assert.Equal(60, WheelScale.Flywheels(Rules, null, turning: false).Warning);
        Assert.Equal(100, WheelScale.Flywheels(Rules, null, turning: true).Stop);
        Assert.Equal(60, WheelScale.Flywheels(Rules, null, turning: true).Warning);
        Assert.Equal(WheelBand.Calm, WheelScale.Flywheels(Rules, null, false).Classify(null));
    }

    [Fact]
    public void The_firmwares_own_limits_show_only_when_it_reported_itself()
    {
        var stock = WheelScale.Flywheels(Rules, Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 0, 0, 0)), turning: false);
        Assert.Empty(stock.Firmware);
        Assert.Equal("Warning from 60, the app stops above 100.", stock.Legend);

        var reworked = WheelScale.Flywheels(Rules, Reworked, turning: false);
        Assert.Equal([72, 85], reworked.Firmware.Select(f => f.Speed));
        Assert.Equal("Warning from 60, the firmware stops at 85. Firmware: 72 for 0.5 s, 85 at once.", reworked.Legend);
        Assert.Equal(WheelBand.Warning, reworked.Classify(84)); // a firmware that stops below the app's 100 sets the limit shown
        Assert.Equal(WheelBand.Limit, reworked.Classify(85));

        // The open firmware names its own limits by version: 2.0.0 as built, 2.0.1 with the limits of F3 (CD-22).
        var open200 = WheelScale.Flywheels(Rules, Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 200, 0, 0)), turning: false);
        Assert.Equal([60, 72, 85], open200.Firmware.Select(f => f.Speed));
        var open201 = WheelScale.Flywheels(Rules, Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 201, 0, 0)), turning: false);
        Assert.Equal([90, 100, 110], open201.Firmware.Select(f => f.Speed));
        Assert.Equal("Warning from 60, the app stops above 100. Firmware: 90 for 1 s, 100 for 0.5 s, 110 at once.", open201.Legend);

        // 2.9.2 (the owner's decision of 2026-12-27): every stop 20 higher, the firmware's three and the app's own.
        var open291 = WheelScale.Flywheels(Rules, Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 291, 0, 0)), turning: false);
        Assert.Equal([90, 100, 110], open291.Firmware.Select(f => f.Speed));
        Assert.Equal(100, open291.Stop);
        var open292 = WheelScale.Flywheels(Rules, Uni.ReadFirmware(UnicycleProfile.Page(300, 100, 292, 0, 0)), turning: false);
        Assert.Equal([110, 120, 130], open292.Firmware.Select(f => f.Speed));
        Assert.Equal("Warning from 60, the app stops above 120. Firmware: 110 for 1 s, 120 for 0.5 s, 130 at once.", open292.Legend);
        Assert.Equal(WheelBand.Warning, open292.Classify(119));
        Assert.Equal(WheelBand.Limit, open292.Classify(120));
    }

    [Fact]
    public void While_turning_a_firmware_that_stops_earlier_than_the_app_sets_the_limit_shown()
    {
        // The app waits until 100, standing or turning; a firmware with lower limits of its own does not.
        var turning = WheelScale.Flywheels(Rules, Reworked, turning: true);
        Assert.Equal((60, 85, "the firmware"), (turning.Warning, turning.Stop, turning.StopBy));
        Assert.Equal(WheelBand.Limit, turning.Classify(-85));
        Assert.Equal(WheelBand.Warning, turning.Classify(84));
        Assert.Equal("Warning from 60, the firmware stops at 85. Firmware: 72 for 0.5 s, 85 at once.", turning.Legend);
        Assert.Equal("the app", WheelScale.Flywheels(Rules, null, turning: true).StopBy);
    }

    [Fact]
    public void The_drive_wheel_has_bands_only_from_a_firmware_that_limits_it()
    {
        var stock = WheelScale.DriveWheel(Rules, null);
        Assert.Null(stock.Stop);
        Assert.Equal(WheelBand.Calm, stock.Classify(49));
        Assert.Equal("No limit.", stock.Legend);

        var reworked = WheelScale.DriveWheel(Rules, Reworked);
        Assert.Equal((25, 40, "the firmware"), (reworked.Warning, reworked.Stop, reworked.StopBy));
        Assert.Equal(WheelBand.Calm, reworked.Classify(24));
        Assert.Equal(WheelBand.Warning, reworked.Classify(-25));
        Assert.Equal(WheelBand.Limit, reworked.Classify(40));
        Assert.Equal("Warning from 25, the firmware stops at 40. Firmware: 25 for 0.5 s, 40 at once.", reworked.Legend);
    }

    /// <summary>The legend, the announcement and the sentence after the stop say the limit that is applied (Q45: the app keeps its limit at once; 100 since 2026-12-20).</summary>
    [Theory]
    [InlineData(false, 100)]
    [InlineData(true, 100)]
    public void Every_sentence_takes_the_limit_from_one_place(bool turning, int limit)
    {
        Assert.Equal(limit, Rules.WheelLimit(turning));
        var scale = WheelScale.Flywheels(Rules, null, turning);
        Assert.Equal(limit, scale.Stop);
        Assert.Contains($"the app stops above {limit}", scale.Legend, StringComparison.Ordinal);
        var monitor = new WheelMonitor(new FakeTimeProvider());
        monitor.Update(Line(1, limit + 1, 0, 0), turning);
        Assert.Contains($"the app stops above {limit}", monitor.Announcement, StringComparison.Ordinal);

        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
        rig.Safety.RequestStart("test");
        rig.Idle(1600);
        (rig.WheelA, rig.WheelB) = (20, 20);
        rig.Idle(400);
        (rig.WheelA, rig.WheelB) = (limit, 0);
        var held = turning ? new Protocol.DriveIntent(0, 1) : Protocol.DriveIntent.None;
        rig.Hold(held, 250);
        Assert.True(rig.Safety.Status.IsRunning); // at the limit it still runs
        rig.WheelA = limit + 1;
        rig.Hold(held, 300);
        Assert.False(rig.Safety.Status.IsRunning);
        Assert.Contains($"the app stops above {limit}{(turning ? " while turning" : string.Empty)}.", rig.Safety.Status.LastRun!.Why, StringComparison.Ordinal);
    }

    /// <summary>With the bench day setting on the dial shows its limit: 100 itself in the first 3 s, then above 90, and no more while turning.</summary>
    [Fact]
    public void The_bench_day_limit_is_the_one_shown()
    {
        Assert.Equal((100, 100, 90, 90), (BenchDay.WheelLimit(TimeSpan.Zero), BenchDay.WheelLimit(TimeSpan.FromSeconds(3)),
            BenchDay.WheelLimit(TimeSpan.FromSeconds(3.1)), BenchDay.WheelLimit(null)));
        Assert.Equal("Warning from 60, the app stops at 100.", WheelScale.Flywheels(Rules, null, false, 100).Legend);
        Assert.Equal("Warning from 60, the app stops above 90.", WheelScale.Flywheels(Rules, null, false, 90).Legend);
        Assert.Equal("Warning from 30, the app stops above 40.", WheelScale.Flywheels(Rules, null, false, 40).Legend); // any lower limit: three quarters of it
        Assert.Equal((40, "the app"), (WheelScale.Flywheels(Rules, Reworked, true, 40).Stop, WheelScale.Flywheels(Rules, Reworked, true, 40).StopBy));
        Assert.Equal(WheelScale.Flywheels(Rules, null, true), WheelScale.Flywheels(Rules, null, true, null));
    }

    // ---- peaks and words --------------------------------------------------------------------------------

    [Fact]
    public void The_peak_holds_the_reading_furthest_from_zero_with_its_sign_until_reset()
    {
        var monitor = new WheelMonitor(new FakeTimeProvider());
        var frame = monitor.Update(Line(1, 12, -8, 3), false)!;
        Assert.Equal((12, -8, 3), (frame.A.Peak, frame.B.Peak, frame.Drive.Peak));
        frame = monitor.Update(Line(2, -30, 5, 1), false)!;
        Assert.Equal((-30, -8, 3), (frame.A.Peak, frame.B.Peak, frame.Drive.Peak));
        frame = monitor.Update(Line(3, 4, 2, 0), false)!;
        Assert.Equal((-30, -8, 3), (frame.A.Peak, frame.B.Peak, frame.Drive.Peak)); // held
        Assert.Equal((4, 2, 0), (frame.A.Speed, frame.B.Speed, frame.Drive.Speed));
        Assert.Equal("peak -30", frame.A.PeakText);

        monitor.ResetPeaks();
        frame = monitor.Update(Line(4, 4, 2, 0), false)!;
        Assert.Equal((4, 2, 0), (frame.A.Peak, frame.B.Peak, frame.Drive.Peak));
    }

    [Fact]
    public void A_stale_line_adds_no_peak_and_shows_no_speed()
    {
        var monitor = new WheelMonitor(new FakeTimeProvider());
        monitor.Update(Line(1, 10, 10, 0), false);
        var frame = monitor.Update(Line(2, 90, 90, 0) with { IsLive = false }, false)!;
        Assert.False(frame.Live);
        Assert.Null(frame.A.Speed);
        Assert.Equal(10, frame.A.Peak);
        Assert.Equal(WheelBand.Calm, frame.Worst);
        Assert.Equal("No live readings.", frame.Spoken);
    }

    [Fact]
    public void A_new_connection_starts_the_peaks_again()
    {
        var monitor = new WheelMonitor(new FakeTimeProvider());
        monitor.Update(Line(40, 50, 50, 9), false);
        var frame = monitor.Update(Line(1, 3, 3, 0), false)!; // the line count started again
        Assert.Equal(3, frame.A.Peak);
    }

    [Fact]
    public void A_robot_without_flywheels_has_no_wheel_display()
    {
        var monitor = new WheelMonitor(new FakeTimeProvider());
        Assert.Null(monitor.Update(new TelemetrySnapshot { Profile = BalanceBikeProfile.Instance, IsLive = true, Wheel = 5 }, false));
        Assert.Empty(monitor.Announcement);
    }

    [Fact]
    public void Each_wheel_is_named_and_described_for_a_screen_reader()
    {
        var monitor = new WheelMonitor(new FakeTimeProvider());
        var frame = monitor.Update(Line(1, 77, -3, 0), false)!;
        Assert.Equal(["Reaction wheel A", "Reaction wheel B", "Drive wheel"], frame.All.Select(w => w.Name));
        // Each direction as the real wheel turns: a reaction wheel seen along its axle from its motor, the drive wheel by where it rolls.
        Assert.Equal("Reaction wheel A: 77, anticlockwise seen from its motor, close to the limit, peak 77", frame.A.Spoken);
        Assert.Equal("Reaction wheel B: -3, clockwise seen from its motor, calm, peak -3", frame.B.Spoken);
        Assert.Equal("Drive wheel: 0, still, peak 0", frame.Drive.Spoken);
        var rolling = monitor.Update(Line(2, 0, 0, 12), false)!;
        Assert.Equal("Drive wheel: 12, forward, calm, peak 12", rolling.Drive.Spoken);
        Assert.Equal("Drive wheel: -9, back, calm, peak 12", monitor.Update(Line(3, 0, 0, -9), false)!.Drive.Spoken);
        Assert.Equal(WheelBand.Warning, frame.Worst);
        Assert.StartsWith("Reaction wheels, standing: Warning from 60, the app stops above 100.", frame.Legend, StringComparison.Ordinal);
        Assert.Contains("while turning: Warning from 60, the app stops above 100", monitor.Update(Line(2, 57, -3, 0), true)!.Legend, StringComparison.Ordinal);
    }

    [Fact]
    public void The_sentence_for_screen_readers_changes_with_the_band_and_not_with_every_number()
    {
        var time = new FakeTimeProvider();
        var monitor = new WheelMonitor(time);
        monitor.Update(Line(1, 5, 5, 0), false);
        Assert.Equal("All wheels calm.", monitor.Announcement);
        monitor.Update(Line(2, 9, -7, 2), false);
        Assert.Equal("All wheels calm.", monitor.Announcement);

        // A change within three seconds waits, unless a wheel reaches its limit.
        time.Advance(TimeSpan.FromSeconds(1));
        monitor.Update(Line(3, 60, 5, 0), false);
        Assert.Equal("All wheels calm.", monitor.Announcement);
        time.Advance(TimeSpan.FromSeconds(2.1));
        monitor.Update(Line(4, 62, 5, 0), false);
        Assert.Equal("Reaction wheel A close to the limit: 62.", monitor.Announcement);
        monitor.Update(Line(5, 65, 5, 0), false);
        Assert.Equal("Reaction wheel A close to the limit: 62.", monitor.Announcement); // the number alone is no news

        time.Advance(TimeSpan.FromSeconds(0.2));
        monitor.Update(Line(6, 101, -104, 0), false);
        Assert.Equal("Reaction wheel A at the limit, the app stops above 100: 101. Reaction wheel B at the limit, the app stops above 100: -104.", monitor.Announcement); // at once

        time.Advance(TimeSpan.FromSeconds(1));
        monitor.Update(Line(7, 3, 3, 0), false);
        Assert.StartsWith("Reaction wheel A at the limit", monitor.Announcement, StringComparison.Ordinal);
        time.Advance(WheelMonitor.AnnounceEvery);
        monitor.Update(Line(8, 3, 3, 0), false);
        Assert.Equal("All wheels calm.", monitor.Announcement);
    }

    // ---- the drawn angle ----------------------------------------------------------------------------------

    [Fact]
    public void The_angle_is_the_integral_of_the_speed_and_a_positive_reading_turns_clockwise()
    {
        var spin = new WheelSpin { Target = 30 };
        for (var i = 0; i < 120; i++)
        {
            spin.Advance(1 / 60.0);
        }

        Assert.Equal(30, spin.Shown, 1);
        Assert.True(spin.Moving);

        // Settled: one second at 30 is 360 degrees, a full turn.
        var before = spin.Angle;
        for (var i = 0; i < 30; i++)
        {
            spin.Advance(1 / 60.0);
        }

        Assert.Equal((before + (30 * WheelSpin.DegreesPerUnit * 0.5)) % 360, spin.Angle, 0);

        var back = new WheelSpin { Target = -30 };
        back.Advance(0.1);
        Assert.InRange(back.Angle, 300, 359.99); // below zero wraps: it turns the other way
    }

    [Fact]
    public void The_speed_is_eased_between_status_lines()
    {
        var spin = new WheelSpin { Target = 60 };
        spin.Advance(1 / 60.0);
        Assert.InRange(spin.Shown, 1, 20); // no jump to the new reading
        spin.Advance(WheelSpin.Ease);
        Assert.InRange(spin.Shown, 30, 59);
        for (var i = 0; i < 120; i++)
        {
            spin.Advance(1 / 60.0);
        }

        Assert.Equal(60, spin.Shown);
    }

    [Fact]
    public void A_stalled_picture_does_not_make_the_wheel_jump_and_a_fast_wheel_does_not_strobe()
    {
        var spin = new WheelSpin { Target = 20 };
        for (var i = 0; i < 60; i++)
        {
            spin.Advance(1 / 60.0);
        }

        var before = spin.Angle;
        spin.Advance(5); // the window was hidden for five seconds
        var turned = ((spin.Angle - before) % 360 + 360) % 360;
        Assert.Equal(20 * WheelSpin.DegreesPerUnit * WheelSpin.LongestStep, turned, 0);

        var fast = new WheelSpin { Target = 500 };
        for (var i = 0; i < 120; i++)
        {
            fast.Advance(1 / 60.0);
        }

        before = fast.Angle;
        fast.Advance(1 / 60.0);
        Assert.Equal(WheelSpin.MaxRate / 60, ((fast.Angle - before) % 360 + 360) % 360, 1);
    }

    [Fact]
    public void A_wheel_that_stands_stops_the_clock_and_reduced_motion_halts_it_at_once()
    {
        var spin = new WheelSpin();
        Assert.False(spin.Moving);
        spin.Target = 10;
        Assert.True(spin.Moving);
        spin.Advance(0.05);
        spin.Target = 0;
        for (var i = 0; i < 120; i++)
        {
            spin.Advance(1 / 60.0);
        }

        Assert.False(spin.Moving);
        var rest = spin.Angle;
        spin.Advance(1);
        Assert.Equal(rest, spin.Angle);

        spin.Target = 80;
        spin.Advance(0.05);
        spin.Halt();
        Assert.False(spin.Moving);
        Assert.Equal(0, spin.Shown);
    }

    private static TelemetrySnapshot Line(long count, int a, int b, int drive) => new()
    {
        Profile = Uni,
        IsLive = true,
        FastCount = count,
        Roll = 3.0,
        Pitch = 1.0,
        Wheel = a,
        WheelB = b,
        Gyro = drive,
    };
}
