using System.Text;
using System.Text.Json;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>The app agrees with protocol/test-vectors.json (the Python toolkit checks the same file).</summary>
public sealed class VectorTests
{
    private static readonly BalanceBikeProfile Bike = BalanceBikeProfile.Instance;

    public static TheoryData<string> Verified => TestVectors.Names(TestVectors.Frames.GetProperty("verified"), "action");

    public static TheoryData<string> Valid => TestVectors.Names(TestVectors.Frames.GetProperty("valid"), "text");

    public static TheoryData<string> Forbidden => TestVectors.Names(TestVectors.Frames.GetProperty("forbidden"), "why");

    [Fact]
    public void Limits_match_the_code()
    {
        var l = TestVectors.Limits;
        Assert.Equal(BikeLimits.MaxSpeed, TestVectors.Hundredths(l.GetProperty("max_speed")));
        Assert.Equal(BikeLimits.MaxSteering, TestVectors.Hundredths(l.GetProperty("max_steering")));
        Assert.Equal(BikeLimits.VerifiedSpeed, TestVectors.Hundredths(l.GetProperty("verified_speed")));
        Assert.Equal(BikeLimits.MinSelectableSpeed, TestVectors.Hundredths(l.GetProperty("min_selectable_speed")));
        Assert.Equal(BikeLimits.SpeedStep, TestVectors.Hundredths(l.GetProperty("speed_step")));
        Assert.Equal(BikeLimits.SteeringAmount, TestVectors.Hundredths(l.GetProperty("steering_amount")));
        Assert.Equal(BikeLimits.MinBattery, l.GetProperty("min_battery").GetDouble());
        Assert.Equal(BikeLimits.TelemetryMaxAge.TotalSeconds, l.GetProperty("telemetry_max_age_s").GetDouble());
        Assert.Equal(BikeLimits.MinFrameGap.TotalSeconds, l.GetProperty("min_frame_gap_s").GetDouble());
        Assert.Equal(SafetyLimits.ResendInterval.TotalSeconds, l.GetProperty("resend_interval_s").GetDouble());
        Assert.Equal(SafetyLimits.InputTimeout.TotalSeconds, l.GetProperty("input_timeout_s").GetDouble());
        Assert.Equal(SafetyLimits.StopTries, l.GetProperty("stop_tries").GetInt32());
        Assert.Equal([BikeLimits.UprightMin, BikeLimits.UprightMax], l.GetProperty("upright_band").EnumerateArray().Select(v => v.GetDouble()));
        Assert.Equal([BikeLimits.HeldMin, BikeLimits.HeldMax], l.GetProperty("held_range").EnumerateArray().Select(v => v.GetDouble()));
        Assert.Equal(BikeLimits.SideWheelLimit, l.GetProperty("side_wheel_limit").GetInt32());
        Assert.Equal(BikeLimits.SideRollDrift, l.GetProperty("side_roll_drift").GetDouble());
    }

    [Fact]
    public void Gatt_layout_matches_the_code()
    {
        Assert.Equal(Guid.Parse(TestVectors.Gatt.GetProperty("service").GetString()!), BikeGatt.Service);
        Assert.Equal(Guid.Parse(TestVectors.Gatt.GetProperty("telemetry").GetString()!), BikeGatt.Telemetry);
        Assert.Equal(Guid.Parse(TestVectors.Gatt.GetProperty("command").GetString()!), BikeGatt.Command);
        Assert.Equal(BikeGatt.NamePrefix, TestVectors.Gatt.GetProperty("name_prefix").GetString());
    }

    [Theory]
    [MemberData(nameof(Verified))]
    public void Verified_frames_are_encoded_exactly(string action)
    {
        var v = Find("verified", "action", action);
        var command = DriveCommand.Create(TestVectors.Hundredths(v.GetProperty("speed")), TestVectors.Hundredths(v.GetProperty("steering")), Bike.Caps);
        var frame = FrameEncoder.Encode(Bike, command);
        Assert.Equal(TestVectors.Bytes(v), frame.Bytes.ToArray());
        Assert.Equal(v.GetProperty("text").GetString(), frame.Text);
    }

    [Theory]
    [MemberData(nameof(Verified))]
    public void Keys_map_to_the_verified_frame_at_the_default_policy(string action)
    {
        var v = Find("verified", "action", action);
        var intent = IntentFor(v.GetProperty("keys"));
        Assert.Equal(v.GetProperty("drive").GetInt32(), intent.Drive);
        Assert.Equal(v.GetProperty("turn").GetInt32(), intent.Turn);
        var frame = FrameEncoder.Encode(Bike, DrivePolicy.Default.CommandFor(intent, Bike.Caps));
        Assert.Equal(v.GetProperty("text").GetString(), frame.Text);
    }

    [Fact]
    public void Opposite_keys_cancel()
    {
        foreach (var v in TestVectors.Intents.EnumerateArray())
        {
            if (v.GetProperty("drive").ValueKind == JsonValueKind.Null)
            {
                continue; // Space: an e-stop, handled by the controller rather than the intent
            }

            var intent = IntentFor(v.GetProperty("keys"));
            Assert.Equal(v.GetProperty("drive").GetInt32(), intent.Drive);
            Assert.Equal(v.GetProperty("turn").GetInt32(), intent.Turn);
        }
    }

    [Theory]
    [MemberData(nameof(Valid))]
    public void Valid_frames_pass_the_validator(string text)
    {
        Assert.Null(Bike.ForbiddenReason(Encoding.ASCII.GetBytes(text)));
    }

    [Theory]
    [MemberData(nameof(Forbidden))]
    public void Forbidden_frames_are_refused(string why)
    {
        var v = Find("forbidden", "why", why);
        Assert.NotNull(Bike.ForbiddenReason(TestVectors.Bytes(v)));
    }

    [Fact]
    public void Fast_packets_decode()
    {
        foreach (var v in TestVectors.Telemetry.GetProperty("fast").EnumerateArray())
        {
            var packet = Assert.IsType<FastPacket>(Bike.ParseTelemetry(TestVectors.Bytes(v)));
            Assert.Equal(v.GetProperty("roll").GetDouble(), packet.Roll, 6);
            Assert.Equal(v.GetProperty("gyro").GetInt32(), packet.Gyro);
            Assert.Equal(v.GetProperty("wheel").GetInt32(), packet.Wheel);
        }
    }

    [Fact]
    public void Slow_packets_decode()
    {
        foreach (var v in TestVectors.Telemetry.GetProperty("slow").EnumerateArray())
        {
            var packet = Assert.IsType<SlowPacket>(Bike.ParseTelemetry(TestVectors.Bytes(v)));
            Assert.Equal(v.GetProperty("tag").GetString(), packet.Tag);
            Assert.Equal(v.GetProperty("raw").GetString(), packet.Raw);
            var value = v.GetProperty("value");
            if (value.ValueKind == JsonValueKind.Null)
            {
                Assert.Null(packet.Value);
            }
            else
            {
                Assert.Equal(value.GetDouble(), packet.Value!.Value, 6);
            }
        }
    }

    [Fact]
    public void Malformed_packets_are_reported_as_malformed()
    {
        foreach (var v in TestVectors.Telemetry.GetProperty("malformed").EnumerateArray())
        {
            Assert.IsType<MalformedPacket>(Bike.ParseTelemetry(TestVectors.Bytes(v)));
        }
    }

    [Fact]
    public void Recorded_PID_values_match_the_profile()
    {
        var recorded = TestVectors.Telemetry.GetProperty("recorded_pid").EnumerateObject()
            .Select(p => new KeyValuePair<string, string>(p.Name, p.Value.GetString()!));
        Assert.Equal(new TuningSnapshot(recorded), Bike.RecordedTuning);
    }

    [Fact]
    public void App_policy_speeds()
    {
        var verified = TestVectors.AppPolicy.GetProperty("verified_only_speeds").EnumerateArray().Select(TestVectors.Hundredths);
        Assert.Equal(verified, DrivePolicy.Default.AllowedSpeeds(Bike.Caps));
        var unverified = TestVectors.AppPolicy.GetProperty("unverified_speeds_up_to_cap").EnumerateArray().Select(TestVectors.Hundredths);
        Assert.Equal(unverified, new DrivePolicy { AllowUnverifiedSpeeds = true, SpeedLimit = 999 }.AllowedSpeeds(Bike.Caps));
    }

    [Fact]
    public void Commands_above_the_caps_cannot_be_created()
    {
        foreach (var v in TestVectors.AppPolicy.GetProperty("rejected_commands").EnumerateArray())
        {
            Assert.False(DriveCommand.TryCreate(
                TestVectors.Hundredths(v.GetProperty("speed")), TestVectors.Hundredths(v.GetProperty("steering")), Bike.Caps, out _));
        }
    }

    private static JsonElement Find(string list, string property, string value) =>
        TestVectors.Frames.GetProperty(list).EnumerateArray().First(v =>
            (v.TryGetProperty(property, out var p) ? p.GetString() : v.GetProperty("hex").GetString()) == value);

    private static DriveIntent IntentFor(JsonElement keys)
    {
        var set = keys.EnumerateArray().Select(k => k.GetString()).ToHashSet();
        return DriveIntent.From(set.Contains("up"), set.Contains("down"), set.Contains("left"), set.Contains("right"));
    }
}
