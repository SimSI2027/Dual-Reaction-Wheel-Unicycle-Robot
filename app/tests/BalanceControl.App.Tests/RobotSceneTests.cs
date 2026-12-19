using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Media.Media3D;
using BalanceControl.App.Controls;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.App.Tests;

/// <summary>The robot's picture: it leans and turns with the readings, stands with reduced motion, has a name, and sends nothing.</summary>
[Collection("Motion")] // the motion switch is one for the whole app: not beside another test that sets it
public sealed class RobotSceneTests
{
    [Fact]
    public void The_body_leans_about_the_point_where_the_wheel_touches_the_floor()
    {
        Assert.Equal(default, RobotScene.Lean(default, 20, -30));
        var top = RobotScene.Lean(new Vector3D(0, 0, 100), 0, 30); // front to back: the top goes forward
        Assert.Equal((50, 0), (Math.Round(top.X, 6), Math.Round(top.Y, 6)));
        var side = RobotScene.Lean(new Vector3D(0, 0, 100), 30, 0); // sideways: the top goes to one side only
        Assert.Equal((0, -50), (Math.Round(side.X, 6), Math.Round(side.Y, 6)));
        Assert.Equal(100, RobotScene.Lean(new Vector3D(0, 0, 100), 17, 23).Length, 6); // nothing stretches
    }

    [Fact]
    public void Up_is_up_in_the_picture_and_both_directions_of_falling_show()
    {
        var origin = RobotScene.Flat(default);
        var up = RobotScene.Flat(new Vector3D(0, 0, 100));
        Assert.Equal(origin.X, up.X, 6);
        Assert.True(up.Y < origin.Y - 90);

        // Forward and sideways both move a point well across the picture: neither lean hides behind the other.
        Assert.True(Math.Abs(RobotScene.Flat(new Vector3D(100, 0, 0)).X) > 50);
        Assert.True(Math.Abs(RobotScene.Flat(new Vector3D(0, 100, 0)).X) > 50);
    }

    [Theory]
    [InlineData(0, 0)]
    [InlineData(50, 0.5)]
    [InlineData(-50, -0.5)]
    [InlineData(200, 1)]
    [InlineData(-900, -1)]
    public void An_arrow_grows_with_the_root_of_the_push_up_to_its_full_length(double push, double share) =>
        Assert.Equal(share, RobotScene.Share(push), 9);

    [Fact]
    public void With_reduced_motion_the_picture_shows_the_reading_as_it_is_and_nothing_turns() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (true, null);
            var scene = Shown(Frame(roll: 1.5, pitch: -2, a: 30, b: -30, drive: 12, push: true));
            Assert.False(scene.IsAnimating);
            Assert.Equal((6, -8), scene.DrawnLean); // four times larger, at once
            Assert.True(scene.DrawnSweep.Roll > RobotScene.SmallestSweep);
            Assert.Equal((0, 0, 0), (scene.SpinAngle(0), scene.SpinAngle(1), scene.SpinAngle(2)));
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    [Fact]
    public void With_motion_the_lean_glides_and_each_wheel_turns_its_own_way() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            var scene = new RobotScene();
            scene.Measure(new Size(600, 520));
            scene.Arrange(new Rect(scene.DesiredSize));
            scene.Axes = Frame(roll: 2, pitch: 0, a: 30, b: -30, drive: 0, push: false);
            scene.Step(0.05);
            Assert.InRange(scene.DrawnLean.Sideways, 0.5, 7.5); // on its way to 8
            for (var i = 0; i < 120; i++)
            {
                scene.Step(1 / 60.0);
            }

            Assert.Equal(8, scene.DrawnLean.Sideways, 6);
            Assert.NotEqual(0, scene.SpinAngle(0));
            Assert.Equal(360, scene.SpinAngle(0) + scene.SpinAngle(1), 3); // A and B against each other
            Assert.Equal(0, scene.SpinAngle(2));

            scene.Axes = Frame(0, 0, 0, 0, 0, push: false) with { Live = false };
            for (var i = 0; i < 240; i++)
            {
                scene.Step(1 / 60.0);
            }

            Assert.Equal((0, 0), scene.DrawnLean); // no readings: upright, greyed
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    [Fact]
    public void A_screen_reader_gets_a_picture_with_a_name_and_the_axes_in_words() => OnUiThread(() =>
    {
        var scene = Shown(Frame(1.5, 0, 12, -8, 3, push: false));
        var peer = UIElementAutomationPeer.CreatePeerForElement(scene);
        Assert.Equal(AutomationControlType.Image, peer.GetAutomationControlType());
        Assert.Equal("The robot, drawn", peer.GetName());
        Assert.StartsWith("Sideways: lean 1.5 degrees", peer.GetHelpText(), StringComparison.Ordinal);
    });

    [Theory]
    [InlineData(null, 8, 0)]
    [InlineData(4.0, 8, 0.5)]
    [InlineData(-20.0, 8, -1)]
    [InlineData(3.0, 0, 0)]
    public void A_bar_fills_one_half_from_the_middle_and_no_further(double? value, double full, double share) =>
        Assert.Equal(share, AxisBar.Share(value, full));

    /// <summary>The Robot page only shows: no command, no key, nothing that reaches the safety controller.</summary>
    [Fact]
    public void The_robot_page_cannot_send()
    {
        var page = Sources.Read("Views/Pages/RobotPage.xaml");
        Assert.DoesNotContain("Command", page, StringComparison.Ordinal);
        Assert.DoesNotContain("Button", page, StringComparison.Ordinal);
        foreach (var file in new[] { "Views/Pages/RobotPage.xaml.cs", "ViewModels/RobotViewModel.cs", "Controls/RobotScene.cs", "Controls/AxisBar.cs" })
        {
            var code = Sources.Read(file);
            Assert.DoesNotContain("SafetyController", code, StringComparison.Ordinal);
            Assert.DoesNotContain("InputService", code, StringComparison.Ordinal);
            Assert.DoesNotContain("WriteFrame", code, StringComparison.Ordinal);
        }
    }

    private static RobotScene Shown(AxesFrame frame)
    {
        var scene = new RobotScene { Axes = frame };
        scene.Measure(new Size(600, 520));
        scene.Arrange(new Rect(scene.DesiredSize));
        scene.RefreshMotion();
        return scene;
    }

    private static AxesFrame Frame(double roll, double pitch, int a, int b, int drive, bool push)
    {
        var rules = UnicycleProfile.Instance.Balance!;
        var time = new FakeTimeProvider();
        var monitor = new AxesMonitor(time);
        TelemetrySnapshot Line(long n, int wa, int wb, int wd) => new()
        {
            Profile = UnicycleProfile.Instance, IsLive = true, FastCount = n,
            Roll = rules.ZeroRoll + roll, Pitch = rules.ZeroPitch + pitch, Wheel = wa, WheelB = wb, Gyro = wd,
        };
        if (push)
        {
            monitor.Update(Line(1, 0, 0, 0));
            time.Advance(TimeSpan.FromSeconds(0.2));
        }

        return monitor.Update(Line(2, a, b, drive))!;
    }

    /// <summary>WPF elements need a single-threaded apartment.</summary>
    private static void OnUiThread(Action test)
    {
        Exception? failure = null;
        var thread = new Thread(() =>
        {
            try
            {
                test();
            }
            catch (Exception ex)
            {
                failure = ex;
            }
        });
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();
        Assert.True(thread.Join(TimeSpan.FromSeconds(60)), "the test hangs");
        if (failure is not null)
        {
            System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(failure).Throw();
        }
    }
}
