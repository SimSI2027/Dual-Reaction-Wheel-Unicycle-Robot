using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Tests;

/// <summary>After switching on, the reported angles creep for a while. No arming on those (seen on the robot 2026-12-13).</summary>
public class UnicycleSettlingTests
{
    private static bool Settled(UniRig rig) =>
        rig.Safety.CheckReadiness(DriveMode.Supervised).Checks.Single(c => c.Title == "Angles settled").Passed;

    [Fact]
    public void Angles_that_still_creep_after_switching_on_block_arming()
    {
        using var rig = new UniRig { Pitch = -77 };
        rig.Connect(settings: false);
        var passedAt = -1.0;
        for (var t = 0.0; t < 40 && passedAt < 0; t += 0.2)
        {
            rig.Pitch = Math.Round(-94.3 + (17 * Math.Exp(-t / 5)), 1); // 7 degrees off after 4 s, 2 after 10 s
            rig.Advance(200);
            passedAt = Settled(rig) ? t : -1;
        }

        Assert.InRange(passedAt, 12, 30);
        Assert.InRange(rig.Pitch, -94.4, -93.3); // within a degree of the real value
        Assert.Equal(GainsState.Done, rig.Safety.Status.Gains); // the settings do not wait for it
    }

    [Fact]
    public void Standing_still_upright_does_not_count()
    {
        using var rig = new UniRig();
        rig.Upright();
        rig.Connect(settings: false);
        rig.Advance(10000);
        Assert.False(Settled(rig));
    }

    [Fact]
    public void It_is_asked_once_and_again_after_a_power_cycle()
    {
        using var rig = new UniRig();
        rig.Connect();
        Assert.True(Settled(rig));
        rig.Upright();
        rig.Advance(2000);
        Assert.True(Settled(rig));
        rig.Pitch = -95;
        rig.PowerCycle();
        Assert.False(Settled(rig));
        rig.Advance(5000);
        Assert.True(Settled(rig));
    }
}
