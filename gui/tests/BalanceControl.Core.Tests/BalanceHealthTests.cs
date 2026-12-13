using System.Text;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>The balance health monitor recognises each failure the simulator can inject.</summary>
public sealed class BalanceHealthTests
{
    private sealed class Setup : IDisposable
    {
        public Setup(SimulatedPosture posture = SimulatedPosture.OnSide, double battery = 3.92, bool simulate = true)
        {
            Time = new FakeTimeProvider(new DateTimeOffset(2026, 12, 11, 22, 0, 0, TimeSpan.Zero));
            Telemetry = new TelemetryMonitor(Time);
            Journal = new EventJournal(Time);
            Health = new BalanceHealthMonitor(Telemetry, Time, Journal);
            Bike = new SimulatedBike(Time, new SimulatorOptions { Quiet = true, StartPosture = posture, StartBattery = battery });
            if (simulate)
            {
                Bike.PacketProduced += p => Telemetry.Feed(p);
            }
        }

        public FakeTimeProvider Time { get; }

        public TelemetryMonitor Telemetry { get; }

        public EventJournal Journal { get; }

        public BalanceHealthMonitor Health { get; }

        public SimulatedBike Bike { get; }

        public void Run(double seconds)
        {
            for (var t = 0.0; t < seconds; t += 0.01)
            {
                Time.Advance(TimeSpan.FromMilliseconds(10));
            }
        }

        public void Feed(double roll, int gyro, int wheel)
        {
            var text = "dx\0" + SimulatedBike.Pad((int)Math.Round(roll * 100), 5) + SimulatedBike.Pad(gyro, 5) + SimulatedBike.Pad(wheel, 4);
            Telemetry.Feed(Encoding.ASCII.GetBytes(text));
        }

        public IEnumerable<HealthIssue> Issues => Health.Evaluate().Findings.Select(f => f.Issue);

        public void Dispose()
        {
            Bike.Dispose();
            Health.Dispose();
        }
    }

    [Fact]
    public void Unknown_before_any_telemetry()
    {
        using var s = new Setup();
        Assert.Equal(HealthLevel.Unknown, s.Health.Evaluate().Level);
    }

    [Fact]
    public void Balancing_normally_has_no_findings()
    {
        using var s = new Setup(SimulatedPosture.Balancing);
        s.Run(3);
        var report = s.Health.Evaluate();
        Assert.Equal(HealthLevel.Ok, report.Level);
        Assert.Equal("Balancing normally", report.Headline);
        Assert.Empty(report.Findings);
    }

    [Fact]
    public void Wheel_runaway_is_critical_then_wound_up_until_the_board_restarts()
    {
        using var s = new Setup(SimulatedPosture.Balancing);
        s.Run(1);
        s.Bike.StartWheelRunaway();
        s.Run(0.3);
        Assert.DoesNotContain(HealthIssue.WheelRunaway, s.Issues); // not yet 0.5 s

        s.Run(0.5);
        var report = s.Health.Evaluate();
        Assert.Equal(HealthLevel.Critical, report.Level);
        Assert.Equal(HealthIssue.WheelRunaway, report.Top!.Issue);
        Assert.Contains("Lay the bike on its side", report.Top.Fix, StringComparison.Ordinal);

        s.Bike.LayOnSide();
        s.Run(2);
        report = s.Health.Evaluate();
        Assert.Equal(HealthLevel.Warning, report.Level);
        Assert.Equal([HealthIssue.WoundUp], report.Findings.Select(f => f.Issue));

        s.Bike.RestartBoard();
        s.Run(5);
        Assert.Equal([HealthIssue.BoardRestarted], s.Issues);
    }

    [Fact]
    public void A_short_wheel_burst_is_not_a_runaway()
    {
        using var s = new Setup(simulate: false);
        for (var i = 0; i < 10; i++)
        {
            s.Feed(88.0, 10, 180); // 0.4 s pinned
            s.Time.Advance(TimeSpan.FromMilliseconds(40));
        }

        s.Feed(88.0, 10, 20);
        Assert.Empty(s.Issues);
    }

    [Fact]
    public void Full_wheel_outside_the_balance_window_is_not_a_runaway()
    {
        using var s = new Setup(simulate: false);
        for (var i = 0; i < 40; i++)
        {
            s.Feed(130.0, 10, 190); // spinning down after a fall past 120°
            s.Time.Advance(TimeSpan.FromMilliseconds(40));
        }

        Assert.DoesNotContain(HealthIssue.WheelRunaway, s.Issues);
    }

    [Fact]
    public void A_board_restart_is_seen_from_a_telemetry_gap_with_the_link_up()
    {
        using var s = new Setup();
        s.Run(1);
        s.Bike.RestartBoard();
        s.Run(4.5);
        var report = s.Health.Evaluate();
        Assert.Equal(HealthIssue.BoardRestarted, report.Top!.Issue);
        Assert.Contains("3.", report.Top.Fix, StringComparison.Ordinal); // the gap in seconds

        s.Run(61);
        Assert.DoesNotContain(HealthIssue.BoardRestarted, s.Issues); // shown for a minute
    }

    [Fact]
    public void A_reconnect_is_not_a_restart_but_a_long_outage_clears_the_wind_up()
    {
        using var s = new Setup(simulate: false);
        for (var i = 0; i < 20; i++)
        {
            s.Feed(88.0, 10, -190);
            s.Time.Advance(TimeSpan.FromMilliseconds(40));
        }

        s.Feed(-17.8, 9, 0);
        Assert.Equal([HealthIssue.WoundUp], s.Issues);

        s.Telemetry.Reset(); // a new connection after 2 s: the bike was probably still on
        s.Time.Advance(TimeSpan.FromSeconds(2));
        s.Feed(-17.8, 9, 0);
        Assert.Equal([HealthIssue.WoundUp], s.Issues);

        s.Telemetry.Reset(); // a new connection after 8 s: probably switched off and on
        s.Time.Advance(TimeSpan.FromSeconds(8));
        s.Feed(-17.8, 9, 0);
        Assert.Empty(s.Issues);
    }

    [Fact]
    public void Gyro_rest_value_is_learned_and_an_unusual_one_is_reported()
    {
        using var s = new Setup();
        s.Run(3);
        var report = s.Health.Evaluate();
        Assert.Equal(9, report.GyroAtRest);
        Assert.Empty(report.Findings);

        s.Bike.SetGyroOffset(80);
        s.Run(3);
        report = s.Health.Evaluate();
        Assert.Equal(89, report.GyroAtRest);
        Assert.Equal(HealthIssue.GyroRestAbnormal, report.Top!.Issue);
        Assert.Equal(HealthLevel.Info, report.Level);
    }

    [Fact]
    public void Battery_sag_under_a_hard_working_wheel_is_reported()
    {
        using var s = new Setup(SimulatedPosture.Balancing, battery: 4.0);
        s.Bike.SetBatterySag(0.12);
        s.Run(3);
        s.Bike.StartWheelRunaway();
        s.Run(2);
        Assert.Contains(HealthIssue.BatterySag, s.Issues);
        Assert.Contains(HealthIssue.WheelRunaway, s.Issues);
    }

    [Fact]
    public void Low_battery_is_reported()
    {
        using var s = new Setup(battery: 3.55);
        s.Run(1);
        Assert.Contains(HealthIssue.BatteryLow, s.Issues);
    }

    [Fact]
    public void Each_finding_is_journalled_once_while_it_lasts()
    {
        using var s = new Setup(SimulatedPosture.Balancing);
        s.Run(1);
        s.Bike.StartWheelRunaway();
        for (var i = 0; i < 20; i++)
        {
            s.Run(0.1);
            s.Health.Evaluate();
        }

        var entries = s.Journal.Snapshot().Where(e => e.Message.StartsWith("Balance health:", StringComparison.Ordinal)).ToList();
        Assert.Single(entries);
        Assert.Equal(EventSeverity.Error, entries[0].Severity);
        Assert.Equal(EventCategory.Telemetry, entries[0].Category);
    }

    [Fact]
    public void Thresholds_match_the_firmware()
    {
        var o = new BalanceHealthOptions();
        Assert.Equal(60.0, o.WindowMin);
        Assert.Equal(120.0, o.WindowMax);
        Assert.Equal(BikeLimits.MinBattery, o.LowBattery);
        Assert.InRange(o.RunawayWheel, 50, 185); // above balancing (±45), below full drive (185-194)
    }
}
