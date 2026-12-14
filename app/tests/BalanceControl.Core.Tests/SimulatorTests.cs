using System.Text;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>The simulated bike behaves like the real one, and each failure injection works.</summary>
public sealed class SimulatorTests
{
    private static (FakeTimeProvider Time, SimulatedBike Bike, List<TelemetryPacket> Packets) Start(
        SimulatedPosture posture = SimulatedPosture.OnSide, bool quiet = true)
    {
        var time = new FakeTimeProvider();
        var bike = new SimulatedBike(time, new SimulatorOptions { Quiet = quiet, StartPosture = posture });
        var packets = new List<TelemetryPacket>();
        bike.PacketProduced += p => packets.Add(BikeTelemetryParser.Parse(p));
        return (time, bike, packets);
    }

    private static void Run(FakeTimeProvider time, double seconds)
    {
        for (var t = 0.0; t < seconds; t += 0.01)
        {
            time.Advance(TimeSpan.FromMilliseconds(10));
        }
    }

    [Fact]
    public void Telemetry_rates_match_the_bike()
    {
        var (time, bike, packets) = Start();
        using (bike)
        {
            Run(time, 8.4);
            Assert.InRange(packets.OfType<FastPacket>().Count(), 208, 211); // 25 per second
            foreach (var tag in BikeTelemetryTags.All)
            {
                Assert.Equal(10, packets.OfType<SlowPacket>().Count(p => p.Tag == tag)); // every 0.84 s
            }

            Assert.Empty(packets.OfType<MalformedPacket>());
        }
    }

    [Fact]
    public void On_its_side_roll_is_minus_17_8_and_the_wheel_is_0()
    {
        var (time, bike, packets) = Start();
        using (bike)
        {
            Run(time, 1);
            var fast = packets.OfType<FastPacket>().Last();
            Assert.Equal(-17.8, fast.Roll, 2);
            Assert.Equal(0, fast.Wheel);
        }
    }

    [Fact]
    public void Slow_values_are_the_recorded_PID_values()
    {
        var (time, bike, packets) = Start();
        using (bike)
        {
            Run(time, 1);
            var slow = packets.OfType<SlowPacket>().GroupBy(p => p.Tag).ToDictionary(g => g.Key, g => g.Last().Raw);
            foreach (var (tag, value) in BalanceBikeProfile.Instance.RecordedTuning.Items)
            {
                Assert.Equal(value, slow[tag]);
            }
        }
    }

    [Theory]
    [InlineData(-1767, 5, "-1767")]
    [InlineData(-5, 4, "-005")]
    [InlineData(10, 5, "00010")]
    [InlineData(8898, 5, "08898")]
    public void Integers_are_padded_like_printf(int value, int width, string text) =>
        Assert.Equal(text, SimulatedBike.Pad(value, width));

    [Theory]
    [InlineData(375.0, "375.0")]
    [InlineData(-2.2, "-2.20")]
    [InlineData(0.05, "0.050")]
    [InlineData(65.0, "65.00")]
    [InlineData(3.79, "3.790")]
    public void Floats_are_cut_to_five_characters(double value, string text) =>
        Assert.Equal(text, SimulatedBike.CutFloat(value));

    [Fact]
    public void Drive_frames_are_parsed_like_the_firmware()
    {
        var (time, bike, _) = Start();
        using (bike)
        {
            bike.Receive("f:6.00s:2.00"u8);
            var state = bike.State;
            Assert.Equal(600, state.SpeedHundredths);
            Assert.Equal(200, state.SteeringHundredths);
            Assert.True(state.RearTurning);
            Assert.Equal(0.625, state.RearDuty, 3);
            Assert.Equal(1.13, state.ServoPulseMs, 2);

            bike.Receive("f:5.00s:0.00"u8);
            Assert.False(bike.State.RearTurning); // the 5.00 dead zone: hiss only

            bike.Receive("f:6.00s:-2.00"u8);
            Assert.Equal(1.37, bike.State.ServoPulseMs, 2);

            bike.Receive("f:x.00s:2.00"u8);
            Assert.Equal((0, 0), (bike.State.SpeedHundredths, bike.State.SteeringHundredths));
        }
    }

    [Fact]
    public void Tuning_frames_are_never_acted_on()
    {
        var (time, bike, packets) = Start();
        using (bike)
        {
            bike.Receive("B_KP_x:380.0"u8);
            Run(time, 1);
            Assert.Equal("375.0", packets.OfType<SlowPacket>().Last(p => p.Tag == "bpx").Raw);
        }
    }

    [Fact]
    public void There_is_no_timeout_the_last_command_holds()
    {
        var (time, bike, _) = Start();
        using (bike)
        {
            bike.Receive("f:-6.00s:0.00"u8);
            Run(time, 10);
            Assert.Equal(-600, bike.State.SpeedHundredths);
            Assert.True(bike.State.SinceLastFrame >= TimeSpan.FromSeconds(9.9));
        }
    }

    [Fact]
    public void Balancing_stays_in_the_upright_band()
    {
        var (time, bike, packets) = Start(SimulatedPosture.Balancing, quiet: false);
        using (bike)
        {
            bike.Receive("f:6.00s:2.00"u8);
            Run(time, 20);
            var rolls = packets.OfType<FastPacket>().Select(p => p.Roll).ToList();
            Assert.All(rolls, r => Assert.InRange(r, 78, 98));
            Assert.Contains(packets.OfType<FastPacket>(), p => p.Wheel != 0);
        }
    }

    [Fact]
    public void Tipping_over_lands_on_its_side_and_keeps_the_rear_wheel_turning()
    {
        var (time, bike, packets) = Start(SimulatedPosture.Balancing);
        using (bike)
        {
            bike.Receive("f:6.00s:0.00"u8);
            bike.TipOver();
            Run(time, 1.5);
            Assert.Equal(SimulatedPosture.OnSide, bike.State.Posture);
            Assert.Equal(-17.8, packets.OfType<FastPacket>().Last().Roll, 1);
            Assert.Equal(0, packets.OfType<FastPacket>().Last().Wheel);
            Assert.True(bike.State.RearTurning);
        }
    }

    [Fact]
    public void Standing_up_and_laying_down()
    {
        var (time, bike, _) = Start();
        using (bike)
        {
            bike.StandUp();
            Run(time, 1.5);
            Assert.Equal(SimulatedPosture.Balancing, bike.State.Posture);
            bike.LayOnSide();
            Run(time, 1.5);
            Assert.Equal(SimulatedPosture.OnSide, bike.State.Posture);
        }
    }

    [Fact]
    public void Paused_telemetry_resumes_after_its_duration()
    {
        var (time, bike, packets) = Start();
        using (bike)
        {
            Run(time, 0.5);
            bike.PauseTelemetry(TimeSpan.FromSeconds(1));
            var before = packets.Count;
            Run(time, 0.9);
            Assert.Equal(before, packets.Count);
            Run(time, 0.5);
            Assert.True(packets.Count > before);
        }
    }

    [Fact]
    public void Garbling_produces_malformed_packets()
    {
        var (time, bike, packets) = Start();
        using (bike)
        {
            bike.GarbleTelemetry(TimeSpan.FromSeconds(2));
            Run(time, 2);
            Assert.True(packets.OfType<MalformedPacket>().Count() >= 5);
            packets.Clear();
            Run(time, 1);
            Assert.Empty(packets.OfType<MalformedPacket>());
        }
    }

    [Fact]
    public void Low_battery_injection()
    {
        var (time, bike, packets) = Start();
        using (bike)
        {
            bike.SetBattery(3.62);
            Run(time, 1);
            Assert.Equal("3.620", packets.OfType<SlowPacket>().Last(p => p.Tag == "bat").Raw);
        }
    }

    [Fact]
    public async Task A_dropped_link_refuses_writes_and_reconnects_after_the_outage()
    {
        var time = new FakeTimeProvider();
        using var transport = new SimulatedTransport(time, new SimulatorOptions
        {
            Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.Zero,
        });
        var found = await transport.ScanAsync(TimeSpan.FromSeconds(1), null, TestContext.Current.CancellationToken);
        var bike = Assert.Single(found);
        Assert.True(bike.IsSimulated);
        Assert.Same(BalanceBikeProfile.Instance, bike.Profile);
        var link = await transport.ConnectAsync(bike, TestContext.Current.CancellationToken);
        var lost = 0;
        link.ConnectionLost += (_, _) => lost++;
        transport.Bike.DropConnection(TimeSpan.FromSeconds(2));
        Assert.Equal(1, lost);
        Assert.False(link.IsConnected);
        await Assert.ThrowsAsync<LinkException>(() => link.WriteFrameAsync(FrameEncoder.Encode(BalanceBikeProfile.Instance, DriveCommand.Stop), TestContext.Current.CancellationToken));
        await Assert.ThrowsAsync<LinkException>(() => transport.ConnectAsync(bike, TestContext.Current.CancellationToken));
        Assert.Empty(await transport.ScanAsync(TimeSpan.FromSeconds(1), null, TestContext.Current.CancellationToken));
        time.Advance(TimeSpan.FromSeconds(2.1));
        var again = await transport.ConnectAsync(bike, TestContext.Current.CancellationToken);
        Assert.True(again.IsConnected);
    }

    [Fact]
    public async Task Out_of_range_bike_is_not_found()
    {
        var time = new FakeTimeProvider();
        using var transport = new SimulatedTransport(time, new SimulatorOptions { BikeInRange = false, ScanDelay = TimeSpan.Zero });
        Assert.Empty(await transport.ScanAsync(TimeSpan.FromSeconds(1), null, TestContext.Current.CancellationToken));
    }

    [Fact]
    public async Task Write_failures_can_be_injected()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Transport.FailNextWrites = 1;
        var link = rig.Transport.Link!;
        var stop = FrameEncoder.Encode(BalanceBikeProfile.Instance, DriveCommand.Stop);
        await Assert.ThrowsAsync<LinkException>(() => link.WriteFrameAsync(stop, TestContext.Current.CancellationToken));
        await link.WriteFrameAsync(stop, TestContext.Current.CancellationToken);
        Assert.Equal(["f:0.00s:0.00"], rig.Bike.ReceivedFrames);
        Assert.Equal("f:0.00s:0.00", Encoding.ASCII.GetString(stop.Bytes.Span));
    }
}
