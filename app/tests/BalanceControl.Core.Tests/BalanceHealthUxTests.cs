using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;

namespace BalanceControl.Core.Tests;

/// <summary>Severity, steps and the acknowledge rules of the balance health findings.</summary>
public sealed class BalanceHealthUxTests
{
    private static void Run(Rig rig, int milliseconds)
    {
        for (var elapsed = 0; elapsed < milliseconds; elapsed += 50)
        {
            rig.Advance(50);
            rig.Health.Evaluate();
        }
    }

    [Fact]
    public void A_runaway_cannot_be_acknowledged_and_offers_the_start_guide()
    {
        using var rig = new Rig(SimulatedPosture.Balancing);
        rig.Connect();
        rig.Bike.StartWheelRunaway();
        Run(rig, 1000);
        var top = rig.Health.Evaluate().Top!;
        Assert.Equal(HealthLevel.Critical, top.Level);
        Assert.False(rig.Health.Acknowledge(HealthIssue.WheelRunaway));
        Assert.Equal(HealthIssue.WheelRunaway, rig.Health.Evaluate().Top?.Issue);
        Assert.True(top.OffersStartGuide);
        Assert.All(top.Steps, step => Assert.EndsWith(".", step, StringComparison.Ordinal));
    }

    [Fact]
    public void A_low_battery_warning_can_be_acknowledged_and_returns_when_it_happens_again()
    {
        using var rig = new Rig();
        rig.Connect();
        rig.Bike.SetBattery(3.55);
        Run(rig, 1500);
        var report = rig.Health.Evaluate();
        Assert.Equal(HealthIssue.BatteryLow, report.Top?.Issue);
        Assert.True(report.Top!.CanAcknowledge);

        Assert.True(rig.Health.Acknowledge(HealthIssue.BatteryLow));

        report = rig.Health.Evaluate();
        Assert.Null(report.Top);
        Assert.Equal(HealthLevel.Ok, report.Level);
        Assert.Equal(1, report.AcknowledgedCount);
        Assert.Single(report.Findings); // still listed, out of the way
        Assert.False(rig.Health.Acknowledge(HealthIssue.BatteryLow)); // already acknowledged
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message.StartsWith("Balance health acknowledged", StringComparison.Ordinal));

        rig.Bike.SetBattery(3.95); // charged: the episode ends
        Run(rig, 1500);
        Assert.Empty(rig.Health.Evaluate().Findings);
        rig.Bike.SetBattery(3.5); // and comes back
        Run(rig, 1500);
        Assert.Equal(HealthIssue.BatteryLow, rig.Health.Evaluate().Top?.Issue);
    }

    [Fact]
    public void Open_findings_come_first_and_the_headline_describes_them()
    {
        using var rig = new Rig(SimulatedPosture.Balancing);
        rig.Connect();
        rig.Bike.SetBattery(3.55);
        Run(rig, 1500);
        Assert.True(rig.Health.Acknowledge(HealthIssue.BatteryLow));
        rig.Bike.StartWheelRunaway();
        Run(rig, 1000);
        var report = rig.Health.Evaluate();
        Assert.Equal(HealthIssue.WheelRunaway, report.Findings[0].Issue);
        Assert.Equal(report.Findings[0].Title, report.Headline);
        Assert.True(report.Findings[^1].Acknowledged);
        Assert.Single(report.Open);
    }

    [Fact]
    public void Every_finding_has_steps_in_plain_words()
    {
        using var rig = new Rig(SimulatedPosture.Balancing);
        rig.Connect();
        rig.Bike.SetBatterySag(0.12);
        rig.Bike.StartWheelRunaway();
        Run(rig, 2500);
        rig.Bike.LayOnSide();
        rig.Bike.SetGyroOffset(80);
        Run(rig, 3500);
        rig.Bike.RestartBoard();
        Run(rig, 5000);
        var findings = rig.Health.Evaluate().Findings;
        Assert.True(findings.Count >= 2, string.Join(", ", findings.Select(f => f.Issue)));
        Assert.All(findings, f =>
        {
            Assert.NotEmpty(f.Steps);
            Assert.All(f.Steps, s => Assert.True(s.Length <= 70, s));
        });
    }
}
