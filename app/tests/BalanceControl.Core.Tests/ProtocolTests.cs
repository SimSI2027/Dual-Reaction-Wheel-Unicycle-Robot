using System.Text;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

public sealed class ProtocolTests
{
    private static readonly DeviceCaps Caps = BalanceBikeProfile.Instance.Caps;

    [Theory]
    [InlineData(0, "0.00")]
    [InlineData(600, "6.00")]
    [InlineData(-600, "-6.00")]
    [InlineData(525, "5.25")]
    [InlineData(-5, "-0.05")]
    public void Values_are_formatted_d_dd(int hundredths, string text) =>
        Assert.Equal(text, DriveCommand.FormatValue(hundredths));

    [Fact]
    public void Stop_is_the_default_command()
    {
        Assert.True(default(DriveCommand).IsStop);
        Assert.Equal("f:0.00s:0.00", BalanceBikeProfile.Instance.FormatFrame(DriveCommand.Stop));
    }

    [Fact]
    public void Tuning_tags_can_never_be_encoded_or_validated()
    {
        foreach (var tag in BikeFrameCodec.TuningTags)
        {
            Assert.NotNull(BikeFrameCodec.ForbiddenReason(Encoding.ASCII.GetBytes(tag + ":1.00")));
            Assert.NotNull(BikeFrameCodec.ForbiddenReason(Encoding.ASCII.GetBytes("f:0.00s:0.00" + tag)));
        }
    }

    [Fact]
    public void The_encoder_refuses_commands_outside_the_profile_caps()
    {
        var tight = BalanceBikeProfile.Instance.Caps with { MaxSpeed = 100 };
        var command = DriveCommand.Create(600, 0, Caps);
        Assert.False(DriveCommand.TryCreate(command.Speed, command.Steering, tight, out _));
    }

    [Theory]
    [InlineData(true, false, false, false, 1, 0)]
    [InlineData(true, true, false, false, 0, 0)]
    [InlineData(false, true, true, false, -1, 1)]
    [InlineData(false, false, true, true, 0, 0)]
    public void Intents_from_keys(bool f, bool b, bool l, bool r, int drive, int turn)
    {
        var intent = DriveIntent.From(f, b, l, r);
        Assert.Equal((drive, turn), (intent.Drive, intent.Turn));
    }

    [Fact]
    public void Intents_combine_and_cancel()
    {
        Assert.Equal(new DriveIntent(1, 1), new DriveIntent(1, 0).Combine(new DriveIntent(0, 1)));
        Assert.Equal(DriveIntent.None, new DriveIntent(1, 0).Combine(new DriveIntent(-1, 0)));
        Assert.Equal(new DriveIntent(1, 0), new DriveIntent(5, 0)); // clamped to a sign
    }

    [Fact]
    public void Policy_defaults_to_the_verified_speed()
    {
        var policy = new DrivePolicy { Speed = 700, SpeedLimit = 700 };
        Assert.Equal(600, policy.EffectiveSpeed(Caps));
        Assert.Equal([600], policy.AllowedSpeeds(Caps));
    }

    [Theory]
    [InlineData(650, 700, 650)]
    [InlineData(999, 999, 700)]
    [InlineData(100, 700, 525)]
    [InlineData(612, 700, 600)]
    [InlineData(700, 500, 525)]
    public void Unverified_speeds_snap_into_range(int speed, int limit, int expected)
    {
        var policy = new DrivePolicy { AllowUnverifiedSpeeds = true, Speed = speed, SpeedLimit = limit };
        Assert.Equal(expected, policy.EffectiveSpeed(Caps));
        Assert.True(policy.EffectiveSpeed(Caps) <= Caps.MaxSpeed);
    }

    [Theory]
    [InlineData(-17.8, Posture.Side)]
    [InlineData(78.0, Posture.Upright)]
    [InlineData(98.0, Posture.Upright)]
    [InlineData(98.1, Posture.Tilted)]
    [InlineData(50.0, Posture.Tilted)]
    [InlineData(130.1, Posture.Side)]
    public void Posture_bands(double roll, Posture posture) =>
        Assert.Equal(posture, BalanceBikeProfile.Instance.Rules.Bands.Classify(roll));

    [Fact]
    public void Unknown_posture_without_a_reading() =>
        Assert.Equal(Posture.Unknown, BalanceBikeProfile.Instance.Rules.Bands.Classify(null));

    [Theory]
    [InlineData(4.2, 100)]
    [InlineData(3.84, 50)]
    [InlineData(3.2, 0)]
    [InlineData(4.5, 100)]
    public void Battery_estimate(double volts, int percent) => Assert.Equal(percent, LipoEstimate.Percent(volts));

    [Fact]
    public void Profile_detection_uses_the_name_prefix_or_the_service()
    {
        Assert.Same(BalanceBikeProfile.Instance, DeviceProfiles.Detect(new(TransportKind.BluetoothLe, "@1B2C3D4E5F", [])));
        Assert.Same(BalanceBikeProfile.Instance, DeviceProfiles.Detect(new(TransportKind.BluetoothLe, null, [BikeGatt.Service])));
        Assert.Null(DeviceProfiles.Detect(new(TransportKind.BluetoothLe, "Headphones", [])));
        Assert.Null(DeviceProfiles.Detect(new(TransportKind.BluetoothSpp, "@1B2C3D4E5F", [])));
        Assert.Null(DeviceProfiles.Detect(new(TransportKind.BluetoothLe, "@", [])));
    }

    [Fact]
    public void Addresses_are_masked_except_the_last_four_digits()
    {
        var bike = new DiscoveredBike("@1B2C3D4E5F", 0x0A1B2C3D4E5F, -60, false, BalanceBikeProfile.Instance);
        Assert.Equal("0A:1B:2C:3D:4E:5F", bike.AddressText);
        Assert.Equal("••:••:••:••:4E:5F", bike.MaskedAddress);
        Assert.DoesNotContain("1B", bike.MaskedAddress, StringComparison.Ordinal);
    }

    [Fact]
    public void Tuning_snapshot_differences()
    {
        var a = BalanceBikeProfile.Instance.RecordedTuning;
        var b = new TuningSnapshot(a.Items.Select(i => i.Key == "bdx" ? new KeyValuePair<string, string>("bdx", "-3.00") : i));
        Assert.NotEqual(a, b);
        Assert.Equal(["bdx -2.20 → -3.00"], a.Differences(b));
        Assert.Equal(a, new TuningSnapshot(a.Items));
    }

    [Fact]
    public void Monitor_tracks_age_rate_battery_and_tuning()
    {
        var time = new FakeTimeProvider();
        var monitor = new TelemetryMonitor(time);
        Assert.False(monitor.Snapshot().IsLive);
        for (var i = 0; i < 50; i++)
        {
            monitor.Feed("dx\u00000889800010-012"u8);
            time.Advance(TimeSpan.FromMilliseconds(40));
        }

        foreach (var (tag, value) in BalanceBikeProfile.Instance.RecordedTuning.Items)
        {
            monitor.Feed(Encoding.ASCII.GetBytes(tag + value));
        }

        monitor.Feed("bat3.812"u8);
        var snapshot = monitor.Snapshot();
        Assert.True(snapshot.IsLive);
        Assert.Equal(88.98, snapshot.Roll!.Value, 6);
        Assert.Equal(-12, snapshot.Wheel);
        Assert.Equal(3.812, snapshot.Battery!.Value, 6);
        Assert.Equal(BalanceBikeProfile.Instance.RecordedTuning, snapshot.Tuning);
        Assert.InRange(snapshot.RateHz, 24, 26);
        Assert.Equal(Posture.Upright, snapshot.Posture);
        time.Advance(TimeSpan.FromMilliseconds(400));
        Assert.False(monitor.Snapshot().IsLive);
        Assert.Equal(50, monitor.History(TimeSpan.FromSeconds(10)).Count);
    }

    [Fact]
    public void Journal_exports_csv_safely()
    {
        var journal = new EventJournal(new FakeTimeProvider());
        journal.Add(EventCategory.Transmit, EventSeverity.Info, "TX f:6.00s:0.00", "input; roll -17.8, wheel 0");
        journal.Add(EventCategory.Safety, EventSeverity.Error, "=cmd|' /C calc'!A0", "line\nbreak \"quoted\"");
        using var writer = new StringWriter();
        EventJournal.WriteCsv(writer, journal.Snapshot());
        var csv = writer.ToString();
        Assert.StartsWith("sequence,time,category,severity,message,detail", csv, StringComparison.Ordinal);
        Assert.Contains("\"input; roll -17.8, wheel 0\"", csv, StringComparison.Ordinal);
        Assert.Contains("'=cmd", csv, StringComparison.Ordinal);
        Assert.Contains("\"line\nbreak \"\"quoted\"\"\"", csv, StringComparison.Ordinal);
    }

    [Fact]
    public void Journal_is_bounded()
    {
        var journal = new EventJournal(new FakeTimeProvider(), capacity: 10);
        for (var i = 0; i < 25; i++)
        {
            journal.Add(EventCategory.App, EventSeverity.Info, $"entry {i}");
        }

        Assert.Equal(10, journal.Count);
        Assert.Equal("entry 15", journal.Snapshot()[0].Message);
    }
}
