using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Media.Media3D;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Recording;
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
        var side = RobotScene.Lean(new Vector3D(0, 0, 100), 30, 0); // sideways: plus is to the robot's left
        Assert.Equal((0, 50), (Math.Round(side.X, 6), Math.Round(side.Y, 6)));
        Assert.Equal(100, RobotScene.Lean(new Vector3D(0, 0, 100), 17, 23).Length, 6); // nothing stretches
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Up_is_up_in_the_picture_and_both_directions_of_falling_show(bool behind)
    {
        var camera = behind ? RobotScene.Behind : RobotScene.InFront;
        var origin = camera.Flat(default);
        var up = camera.Flat(new Vector3D(0, 0, 100));
        Assert.Equal(origin.X, up.X, 6);
        Assert.True(up.Y < origin.Y - 90);

        // Forward and sideways both move a point well across the picture: neither lean hides behind the other.
        Assert.True(Math.Abs(camera.Flat(new Vector3D(100, 0, 0)).X) > 50);
        Assert.True(Math.Abs(camera.Flat(new Vector3D(0, 100, 0)).X) > 50);
    }

    /// <summary>The same lean: towards the one who looks from in front, away from the one behind; left and right change places.</summary>
    [Fact]
    public void From_behind_the_same_lean_goes_the_other_way()
    {
        var (forward, aside) = (new Vector3D(100, 0, 0), new Vector3D(0, 100, 0));
        Assert.True(RobotScene.InFront.Flat(forward).Y > 0); // nearer is lower in the picture
        Assert.True(RobotScene.Behind.Flat(forward).Y < 0);
        Assert.True(RobotScene.InFront.Flat(aside).X > 50);
        Assert.True(RobotScene.Behind.Flat(aside).X < -50);
        Assert.False(new AppSettings().SceneFromBehind);
        Assert.Contains("Property=\"FromBehind\" Value=\"{Binding Live.SceneFromBehind}\"", Sources.Read("Resources/Styles.xaml"), StringComparison.Ordinal); // every picture alike
    }

    /// <summary>Whatever way it lies, it lies inside its picture: not over the words under it.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Standing_or_lying_it_stays_inside_its_picture(bool behind) => OnUiThread(() =>
    {
        foreach (var solid in new[] { false, true })
        foreach (var (roll, pitch) in new (double, double)[] { (0, 0), (8, -8), (0, -95), (0, 95), (90, 0), (-90, 0), (60, 60), (-60, -60) })
        {
            var scene = new RobotScene { Solid = solid, FromBehind = behind, Still = true, Axes = Frame(roll, pitch, 30, -30, 5, push: true) };
            scene.Measure(new Size(460, 440));
            scene.Arrange(new Rect(scene.DesiredSize));
            scene.UpdateLayout();
            var drawn = System.Windows.Media.VisualTreeHelper.GetDrawing(scene).Bounds;
            if (solid)
            {
                drawn.Union(scene.SolidBounds()); // every corner of the model, as its camera sees it
            }

            var room = new Rect(scene.RenderSize);
            room.Inflate(2, 2);
            Assert.True(room.Contains(drawn), $"{roll}, {pitch}, solid {solid}: {drawn} in {room}");
        }
    });

    /// <summary>The model in the app is the one of the renders: its parts are where model/dimensions.json has them.</summary>
    [Fact]
    public void The_solid_robot_has_the_shape_the_lines_have() => OnUiThread(() =>
    {
        var model = RobotModel.Shared;
        Assert.Equal(RobotModel.Turning.Order(StringComparer.Ordinal), model.Rest.Keys.Order(StringComparer.Ordinal));
        Point3D Hub(string name) => model.Rest[name].Transform(default(Point3D));
        void At(string name, double x, double z)
        {
            var hub = Hub(name);
            Assert.Equal((x, z), (Math.Round(hub.X, 1), Math.Round(hub.Z, 1)));
        }

        At("Reaction wheel A", RobotShape.ReactionWheelOffset, RobotShape.ReactionWheelHeight); // A is the one in front (bench day 6)
        At("Reaction wheel B", -RobotShape.ReactionWheelOffset, RobotShape.ReactionWheelHeight);
        At("Drive wheel", 0, RobotShape.DriveWheelRadius);

        // A positive reading is a positive turn about the part's own axis. These three axes give what the plant model has: rolling forward for plus,
        // A minus B pushes the body to its left, A plus B turns it to its right.
        Vector3D Axle(string name) => model.Rest[name].Transform(new Vector3D(0, 0, 1));
        var (a, b, drive) = (Axle("Reaction wheel A"), Axle("Reaction wheel B"), Axle("Drive wheel"));
        Assert.Equal((1, 1, 1), (Math.Round(a.Length, 6), Math.Round(b.Length, 6), Math.Round(drive.Length, 6)));
        Assert.Equal((0, 1), (Math.Round(drive.X, 3), Math.Round(drive.Y, 3)));
        Assert.Equal((0.866, -0.866), (Math.Round(a.X, 3), Math.Round(b.X, 3)));
        Assert.Equal((0.5, 0.5), (Math.Round(a.Z, 3), Math.Round(b.Z, 3)));

        // The control board is at the back and the belt on the left (the owner, 2026-12-22): the drive's pulley is outside the left plate, and what
        // stands higher than the plates is behind the middle.
        Assert.InRange(Hub("Drive pulley").Y, RobotShape.PlateHalfGap, RobotShape.PlateHalfGap + 20);
        var top = model.Parts.Where(p => p.Owner.Length == 0).SelectMany(p => p.Mesh.Positions).Where(p => p.Z < RobotShape.PlateTop && p.Z > RobotShape.PlateTop - 20 && Math.Abs(p.Y) > RobotShape.PlateHalfGap + 5).ToList();
        Assert.NotEmpty(top); // the board is the one thing up there that is wider than the plates
        Assert.True(top.Max(p => p.X) < 0, $"the board reaches to {top.Max(p => p.X)}");

        var points = model.Parts.Where(p => p.Owner == "Reaction wheel A" && !p.IsMark).SelectMany(p => p.Mesh.Positions).ToList();
        Assert.Equal(RobotShape.ReactionWheelRadius, points.Max(p => Math.Sqrt((p.X * p.X) + (p.Y * p.Y))), 1.0);
        Assert.InRange(model.Parts.Sum(p => p.Mesh.TriangleIndices.Count / 3), 1000, 60000); // light enough for any PC
    });

    /// <summary>What a wheel does at 60 turns a second cannot be seen: the marks become a ring, as in a photograph, and stand sharp when it is slow.</summary>
    [Fact]
    public void A_fast_wheel_is_smeared_and_a_slow_one_is_sharp() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            var scene = new RobotScene { Solid = true };
            scene.Measure(new Size(600, 520));
            scene.Arrange(new Rect(scene.DesiredSize));
            TrackMoment At(double turnsA, double rateA) => new(0, Frame(1, 0, 0, 0, 0, push: false), null, 0, 0, 0, new(turnsA, 0, 0), new(rateA, 0, 0));
            scene.Moment = At(2.25, 0.2);
            Assert.Equal((810, 1), (scene.SolidAngle(0), scene.SmearOf(0)));
            Assert.Equal((4, 0), scene.DrawnLean); // at once: a recording is asked for any moment
            scene.Moment = At(3, 50);
            Assert.Equal((1080, RobotScene.Ghosts), (scene.SolidAngle(0), scene.SmearOf(0)));
            Assert.False(scene.IsAnimating); // the replay moves it, not its own clock
            scene.Axes = Frame(8, 0, 30, 30, 0, push: false);
            Assert.Equal((4, 0), scene.DrawnLean); // readings that arrive meanwhile change nothing
            scene.Moment = null;
            for (var i = 0; i < 120; i++)
            {
                scene.Step(1 / 60.0);
            }

            Assert.Equal(32, scene.DrawnLean.Sideways, 3); // and then they do again
            Assert.True(scene.SolidAngle(0) > 1080 + (20 * 360)); // 30 is 29 turns a second
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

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

    [Fact]
    public void After_a_stop_the_reading_it_ended_with_is_kept_until_the_next()
    {
        var picture = new StopPicture();
        var (before, inRun, tripped, fallen) = (Frame(0.1, 0, 0, 0, 0, push: false), Frame(0.2, 0, 60, -40, 3, push: false), Frame(9.9, 1.2, 60, -40, 3, push: false), Frame(40, 80, 0, 0, 0, push: false));
        picture.Update(false, before);
        Assert.Null(picture.At); // nothing ran yet
        picture.Update(true, before);
        picture.Update(true, inRun);
        Assert.Null(picture.At);
        picture.Update(false, tripped); // the reading beyond the limit is what ended the run
        picture.Update(false, fallen);
        Assert.Same(tripped, picture.At);
        Assert.Equal($"Where it was when it stopped: sideways {tripped.Roll.LeanText}, front to back {tripped.Pitch.LeanText}.", picture.Text);
        picture.Update(true, before); // the next run begins
        Assert.Null(picture.At);
        Assert.Equal(string.Empty, picture.Text);

        picture.Update(true, inRun);
        picture.Update(true, inRun with { Live = false }); // the link went: the last live reading counts
        picture.Update(false, inRun with { Live = false });
        Assert.Same(inRun, picture.At);
        Assert.StartsWith("The last reading that arrived before it stopped: ", picture.Text, StringComparison.Ordinal); // not more than is known

        picture.Update(true, before);
        picture.Update(true, inRun);
        picture.Update(false, inRun, linkLost: true); // the last reading still looks fresh when the link drops
        Assert.StartsWith("The last reading that arrived", picture.Text, StringComparison.Ordinal);
    }

    [Fact]
    public void A_kept_moment_stands_still() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            var scene = new RobotScene { Still = true, Axes = Frame(roll: 2, pitch: -1, a: 30, b: -30, drive: 12, push: true) };
            Assert.Equal((8, -4), scene.DrawnLean); // at once, not gliding
            scene.Step(0.5);
            Assert.Equal((0, 0, 0), (scene.SpinAngle(0), scene.SpinAngle(1), scene.SpinAngle(2)));
            Assert.False(scene.IsAnimating);
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    /// <summary>A run ends when the Drive page is left, so the picture that shows it has to be on that page.</summary>
    [Fact]
    public void The_drive_page_shows_the_robot_first_small_and_cannot_send_through_it()
    {
        var page = Sources.Read("Views/Pages/DrivePage.xaml");
        var picture = page.IndexOf("<c:RobotPicture", StringComparison.Ordinal);
        Assert.InRange(picture, 1, page.IndexOf("<c:RunPanel", StringComparison.Ordinal));
        Assert.True(page.IndexOf("StopButton.Large", StringComparison.Ordinal) < page.IndexOf("x:Name=\"ArmGlyph\"", StringComparison.Ordinal)); // STOP is first in its column

        var view = Sources.Read("Controls/RobotPicture.xaml");
        Assert.Contains("ShowNames=\"False\"", view, StringComparison.Ordinal);
        foreach (var axis in new[] { "Roll", "Pitch", "Yaw" })
        {
            Assert.Contains($"Content=\"{{Binding Live.Axes.{axis}}}\"", view, StringComparison.Ordinal);
        }

        Assert.DoesNotContain("Command", view, StringComparison.Ordinal);
        Assert.DoesNotContain("Button", view, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(true, 30.0, 30, 0, "0:00 of 0:30")]
    [InlineData(true, 17.9, 30, 40, "0:12 of 0:30")]
    [InlineData(true, 0.4, 30, 99, "0:29 of 0:30")] // full only when it is over
    [InlineData(true, -0.2, 30, 100, "0:30 of 0:30")]
    [InlineData(true, 65.0, 90, 28, "0:25 of 1:30")]
    [InlineData(false, null, 30, 0, "0:00 of 0:30")]
    public void The_runs_time_fills_up_to_the_moment_it_stops(bool running, double? left, int limit, int percent, string clock)
    {
        var time = RunTime.Of(running, left is { } s ? TimeSpan.FromSeconds(s) : null, TimeSpan.FromSeconds(limit));
        Assert.Equal(percent, time.Percent, 0.7);
        Assert.Equal(clock, time.Clock);
        Assert.Equal($"Stops by itself at {limit / 60}:{limit % 60:00}.", time.Stop);
        Assert.Equal(new RunTime(0, string.Empty, string.Empty), RunTime.Of(running, null, TimeSpan.Zero)); // a robot that is not started by command
    }

    /// <summary>The Robot page only shows: no command, no key, nothing that reaches the safety controller.</summary>
    [Fact]
    public void The_robot_page_cannot_send()
    {
        var page = Sources.Read("Views/Pages/RobotPage.xaml");
        Assert.DoesNotContain("Command", page, StringComparison.Ordinal);
        Assert.DoesNotContain("Button", page, StringComparison.Ordinal);
        foreach (var file in new[] { "Views/Pages/RobotPage.xaml.cs", "ViewModels/RobotViewModel.cs", "Controls/RobotScene.cs", "Controls/RobotScene.Solid.cs", "Controls/RobotModel.cs", "Controls/RobotPicture.xaml.cs", "Controls/AxisBar.cs" })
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
