using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>The unicycle's health rules, balance-point check and start guide.</summary>
public sealed class UnicycleHealthTests
{
    private static IEnumerable<HealthIssue> Issues(UniRig rig) => rig.Health.Evaluate().Findings.Select(f => f.Issue);

    [Fact]
    public void Lying_still_is_healthy()
    {
        using var rig = new UniRig();
        Assert.Empty(Issues(rig));
        rig.Connect();
        Assert.Empty(Issues(rig));
        Assert.Equal("No problems seen", rig.Health.Evaluate().Headline);
    }

    [Fact]
    public void A_runaway_is_critical_and_says_switch_off_first()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Upright();
        rig.WheelA = 98;
        rig.WheelB = -100;
        rig.Advance(400);
        var finding = Assert.Single(rig.Health.Evaluate().Findings);
        Assert.Equal((HealthIssue.WheelRunaway, HealthLevel.Critical), (finding.Issue, finding.Level));
        Assert.Equal("Power switch first.", finding.Steps[0]);
        Assert.Contains("against each other", finding.Why, StringComparison.Ordinal);
        rig.WheelB = 100;
        rig.Advance(400);
        Assert.Contains("same way", rig.Health.Evaluate().Findings[0].Why, StringComparison.Ordinal);
    }

    [Fact]
    public void A_flywheel_that_hovers_around_the_limit_is_reported_once()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Upright();
        foreach (var speed in new[] { 102, 98, 103, 95, 101 }) // around the app's 100
        {
            rig.WheelA = speed;
            rig.Advance(400);
            Assert.Contains(HealthIssue.WheelRunaway, Issues(rig));
        }

        rig.WheelA = 40;
        rig.Advance(400);
        Assert.DoesNotContain(HealthIssue.WheelRunaway, Issues(rig)); // a wheel that was at 100 also asks for a restart: that finding stays
    }

    [Fact]
    public void No_battery_reading_yet_is_not_a_low_battery()
    {
        using var rig = new UniRig { Volts = 0 };
        rig.Connect();
        Assert.Empty(Issues(rig));
    }

    [Fact]
    public void A_report_says_what_the_flywheels_hold_against()
    {
        var rules = Devices.Unicycle.UnicycleProfile.Instance.Balance;
        var run = Enumerable.Range(0, 30).Select(i => new TelemetrySample(i * 0.2, 2.3, i % 2 == 0 ? 4 : -4, i < 5 ? 0 : -50, 0.5, i < 5 ? 0 : 30)).ToList();
        var report = BalanceReport.From(run, rules)!;
        Assert.Equal((2.3, -40, -10, 4, 50), (Math.Round(report.Roll, 1), report.Opposed, report.Common, report.DriveSpread, report.Peak));
        Assert.Null(BalanceReport.From(run[..15], rules)); // too short
        var rolling = BalanceReport.From([.. run.Select((s, i) => s with { Gyro = i < 10 ? -11 : 6 })], rules)!;
        Assert.Equal((-11, 6, 0), (rolling.DriveStart, rolling.DriveMean, rolling.DriveSpread)); // it drives off
        Assert.Null(BalanceReport.From([.. run.Select(s => s with { Pitch = -95 })], rules)); // lying down
    }

    [Fact]
    public void A_zero_that_may_have_moved_survives_a_short_gap_but_not_a_power_off()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.WheelA = 120;
        rig.Advance(400);
        rig.WheelA = 0;
        rig.Advance(400);
        Assert.Equal([HealthIssue.WoundUp], Issues(rig));
        rig.Link.Drop();
        rig.Advance(3000);
        Assert.Equal([HealthIssue.WoundUp], Issues(rig));

        rig.PowerCycle();
        Assert.Empty(Issues(rig));
    }

    [Theory]
    [InlineData(24.1, null)]
    [InlineData(23.4, HealthLevel.Warning)] // below the start limit of 23.5 V, above the run limit of 23.0 V
    [InlineData(22.8, HealthLevel.Critical)]
    public void Battery_levels(double volts, HealthLevel? expected)
    {
        using var rig = new UniRig { Volts = volts };
        rig.Connect();
        Assert.Equal(expected, rig.Health.Evaluate().Findings.SingleOrDefault(f => f.Issue == HealthIssue.BatteryLow)?.Level);
    }

    [Fact]
    public void Silence_is_critical_because_it_keeps_running()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Silent = true;
        rig.Advance(2000);
        var finding = Assert.Single(rig.Health.Evaluate().Findings);
        Assert.Equal((HealthIssue.TelemetryStale, HealthLevel.Critical), (finding.Issue, finding.Level));
        rig.Silent = false;
        rig.Advance(500);
        Assert.Empty(Issues(rig));
    }

    [Fact]
    public void A_fall_is_reported_but_laying_it_down_is_not()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Upright();
        rig.Advance(1000);
        rig.Pitch = -60;
        rig.Advance(400);
        Assert.Empty(Issues(rig)); // never ran: carried and laid down

        rig.Upright();
        rig.WheelA = 12;
        rig.Advance(600);
        Assert.Equal("Balancing normally", rig.Health.Evaluate().Headline);
        rig.Pitch = 40;
        rig.Advance(400);
        Assert.Equal([HealthIssue.Fell], Issues(rig));
        rig.Advance(31000);
        Assert.Empty(Issues(rig));
    }

    // ---- balance point ----------------------------------------------------------------------------

    [Theory]
    [InlineData(3.4, 0.6, BalancePointVerdict.Good)]
    [InlineData(4.6, 1.0, BalancePointVerdict.Marginal)]
    [InlineData(3.0, 3.3, BalancePointVerdict.NoStart)]
    public void Balance_point_verdicts(double roll, double pitch, BalancePointVerdict expected)
    {
        using var rig = new UniRig();
        rig.Connect();
        Assert.Equal(BalancePointVerdict.NotMeasured, rig.Point.Evaluate().Verdict);
        rig.MeasureBalancePoint(roll, pitch);
        var report = rig.Point.Evaluate();
        Assert.Equal(expected, report.Verdict);
        Assert.Equal(roll - 3.0, report.OffRoll!.Value, 3);
        Assert.Equal(pitch - 1.0, report.OffPitch!.Value, 3);
        Assert.Empty(rig.Frames); // receive only
    }

    [Fact]
    public void Measurements_that_disagree_give_no_start()
    {
        using var rig = new UniRig();
        rig.Connect();
        foreach (var roll in new[] { 2.4, 3.0, 3.6 })
        {
            rig.Upright(roll);
            rig.Advance(10500);
            Assert.Null(rig.Point.Record());
        }

        Assert.Equal(BalancePointVerdict.NoStart, rig.Point.Evaluate().Verdict);
        rig.Point.Clear();
        Assert.Equal(BalancePointVerdict.NotMeasured, rig.Point.Evaluate().Verdict);
    }

    [Fact]
    public void A_measurement_needs_an_upright_still_robot_with_still_wheels()
    {
        using var rig = new UniRig();
        Assert.NotNull(rig.Point.Record());
        rig.Connect();
        Assert.Contains("upright", rig.Point.Record(), StringComparison.Ordinal);
        rig.Upright(roll: 3.0);
        rig.Advance(5000);
        Assert.Contains("for 10 seconds", rig.Point.Record(), StringComparison.Ordinal);
        rig.Advance(5500);
        rig.Upright(roll: 9.0);
        rig.Advance(400);
        Assert.Contains("moved", rig.Point.Record(), StringComparison.Ordinal);
        rig.WheelA = 9;
        rig.Advance(1300);
        Assert.Contains("reaction wheels", rig.Point.Record(), StringComparison.Ordinal);
        rig.WheelA = 0;
        rig.Silent = true;
        rig.Advance(1300);
        Assert.Contains("telemetry", rig.Point.Record(), StringComparison.Ordinal);
    }

    [Fact]
    public void A_wobbling_hand_is_averaged_out()
    {
        using var rig = new UniRig();
        rig.Connect();
        for (var i = 0; i < 27; i++)
        {
            rig.Upright(roll: 3.0 + (i % 2 == 0 ? 1.2 : -1.2));
            rig.Advance(400);
        }

        Assert.Null(rig.Point.Record());
        Assert.InRange(rig.Point.Evaluate().OffRoll!.Value, -0.3, 0.3);
    }

    [Fact]
    public void A_creeping_angle_is_not_recorded()
    {
        using var rig = new UniRig();
        rig.Connect();
        for (var i = 0; i < 27; i++)
        {
            rig.Upright(roll: 2.0 + (i * 0.1));
            rig.Advance(400);
        }

        Assert.Contains("creeping", rig.Point.Record(), StringComparison.Ordinal);
    }

    [Fact]
    public void One_hold_counts_only_once()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Upright();
        rig.Advance(10500);
        Assert.Null(rig.Point.Record());
        rig.Advance(2000);
        Assert.Contains("same hold", rig.Point.Record(), StringComparison.Ordinal);
        rig.Advance(8600);
        Assert.Null(rig.Point.Record());
    }

    // ---- start guide --------------------------------------------------------------------------------

    [Fact]
    public void The_guide_walks_through_the_manual_and_cues_the_release()
    {
        using var rig = new UniRig();
        var cues = 0;
        rig.Coach.ReleaseCue += (_, _) => cues++;
        Assert.False(rig.Coach.Begin(out _)); // not connected
        rig.Connect(settings: false);
        Assert.True(rig.Coach.Begin(out var refusal), refusal);
        Assert.Equal(StartupStep.Settle, rig.Coach.Evaluate().Step);
        Assert.Equal(2, rig.Coach.Evaluate().Number);
        rig.Advance(12000);
        Assert.Equal(StartupStep.Settle, rig.Coach.Evaluate().Step);
        rig.Advance(4000);
        Assert.Equal(StartupStep.HoldNear, rig.Coach.Evaluate().Step);

        rig.MeasureBalancePoint();
        rig.Safety.SetSupervised(true, confirmed: true);
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(Safety.DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(1500);
        var ready = rig.Coach.Evaluate();
        Assert.Equal((StartupStep.ReadyToStart, 4), (ready.Step, ready.Number));
        Assert.False(ready.IsCue);
        Assert.Equal(0, cues);

        rig.Safety.RequestStart("test");
        rig.Idle(25);
        Assert.Equal(1, cues);
        Assert.True(rig.Coach.Evaluate().IsCue);
        rig.Idle(4000);
        var done = rig.Coach.Evaluate();
        Assert.True(done.Succeeded);
        Assert.Contains("switch it off", done.Instruction, StringComparison.Ordinal);
    }

    [Fact]
    public void Picking_it_up_too_early_goes_back_to_lying_still()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Coach.Begin(out _);
        rig.Advance(5000);
        rig.Upright();
        rig.Advance(400);
        Assert.Equal(StartupStep.LieStill, rig.Coach.Evaluate().Step);
    }

    [Fact]
    public void A_run_that_a_fault_ended_is_a_failed_start()
    {
        using var rig = new UniRig();
        rig.ReadyToStart();
        Assert.True(rig.Coach.Begin(out _));
        rig.Safety.RequestStart("test");
        rig.Idle(500);
        rig.WheelA = 101;
        rig.Idle(600);
        var status = rig.Coach.Evaluate();
        Assert.Equal(StartupStep.Fell, status.Step);
        Assert.Contains("reaction wheels read", status.Instruction, StringComparison.Ordinal);
    }

    [Fact]
    public void The_guide_itself_never_sends()
    {
        using var rig = new UniRig();
        rig.Connect();
        rig.Coach.Begin(out _);
        rig.Advance(20000);
        rig.Upright();
        rig.Advance(5000);
        Assert.Equal(StartupStep.ReadyToStart, rig.Coach.Evaluate().Step);
        rig.Coach.Cancel();
        Assert.Equal(StartupStep.Idle, rig.Coach.Evaluate().Step);
        Assert.Empty(rig.Frames);
    }
}
