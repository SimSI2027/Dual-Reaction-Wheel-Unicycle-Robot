using System.Runtime.ExceptionServices;
using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Media;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.App.Tests;

/// <summary>The wheel display: the drawing moves as the data says and only then, stands with reduced motion, and has names.</summary>
[Collection("Motion")] // the motion switch is one for the whole app: not beside another test that sets it
public sealed class WheelDisplayTests
{
    /// <summary>The name beside a small drawing: which of the two it is must stay readable.</summary>
    [Theory]
    [InlineData("Reaction wheel A", "Reaction\nwheel A")]
    [InlineData("Wheel", "Wheel")]
    public void A_long_wheel_name_goes_onto_two_lines(string name, string shown) => Assert.Equal(shown, WheelSchematic.TwoLines(name));

    [Fact]
    public void A_reading_sits_on_its_scale_by_its_share_of_the_full_scale()
    {
        Assert.Equal(0, WheelSchematic.DialAngle(0, 120));
        Assert.Equal(WheelSchematic.Sweep / 2, WheelSchematic.DialAngle(60, 120));
        Assert.Equal(-WheelSchematic.Sweep / 2, WheelSchematic.DialAngle(-60, 120));
        Assert.Equal(WheelSchematic.Sweep, WheelSchematic.DialAngle(500, 120)); // the end of the ring
        Assert.Equal(-WheelSchematic.Sweep, WheelSchematic.DialAngle(-500, 120));
        Assert.Equal(0, WheelSchematic.DialAngle(5, 0));

        // The drive wheel's scale is straight, under the floor: forward to the left.
        Assert.Equal(-WheelSchematic.FloorScale / 2, WheelSchematic.FloorOffset(20, 40));
        Assert.Equal(WheelSchematic.FloorScale, WheelSchematic.FloorOffset(-90, 40));
        Assert.Equal(0, WheelSchematic.FloorOffset(5, 0));
    }

    /// <summary>
    /// The robot from its left side, the front on the left, and beside it each reaction wheel seen along its axle from its motor: A, in
    /// front, on the left, B on the right, at the same height, mirrored about the middle; the drive wheel's axle in the middle, below both.
    /// A positive reading turns a reaction wheel anticlockwise seen from there, and the drive wheel too: forward, seen from the left (model/README.md).
    /// </summary>
    [Fact]
    public void The_drawing_has_the_robots_layout_and_its_real_directions()
    {
        var (a, b, drive) = (WheelSchematic.Centres[0], WheelSchematic.Centres[1], WheelSchematic.Centres[2]);
        Assert.Equal(a.Y, b.Y);
        Assert.True(a.X < b.X);
        Assert.Equal(WheelSchematic.DesignWidth, a.X + b.X);
        Assert.Equal(WheelSchematic.DesignWidth / 2, drive.X);
        Assert.True(drive.Y > a.Y + 100);
        Assert.Equal([-1, -1, -1], WheelSchematic.Way);
        Assert.Equal(RobotShape.DriveWheelRadius * WheelSchematic.PerMillimetre, 380 - drive.Y, 6); // the tyre stands on the floor line
    }

    [Fact]
    public void The_wheels_turn_with_their_readings_each_the_way_and_as_fast_as_the_real_one() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            // A build server has Windows' animation effects off: the test must not depend on the machine.
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            var drawing = Shown(Frame(3, -3, 0));
            Run(drawing, 2);
            Assert.Equal(-3 * RunTrack.ReactionTurnsPerUnit, drawing.RotorRate(0), 2); // anticlockwise, about three turns a second
            Assert.Equal(3 * RunTrack.ReactionTurnsPerUnit, drawing.RotorRate(1), 2); // the same speed, the other way round
            Assert.Equal(360, drawing.RotorAngle(0) + drawing.RotorAngle(1), 3);
            Assert.Equal((0, 0), (drawing.RotorRate(2), drawing.RotorAngle(2))); // the drive wheel stands, and so does the floor
            Assert.Equal(0, drawing.FloorSlide);

            // Twice the reading turns twice as fast.
            var (slow, fast) = (Shown(Frame(1, 0, 0)), Shown(Frame(2, 0, 0)));
            Run(slow, 2);
            Run(fast, 2);
            Assert.Equal(2 * slow.RotorRate(0), fast.RotorRate(0), 3);

            // Forward: the drive wheel turns anticlockwise seen from the left, its pulleys with it, and the floor's marks pass to the back.
            var rolling = Shown(Frame(0, 0, 12));
            Run(rolling, 2);
            Assert.Equal(-12 * RunTrack.DriveTurnsPerUnit, rolling.RotorRate(2), 3);
            var at = rolling.FloorSlide;
            rolling.Step(1 / 60.0);
            Assert.True(rolling.FloorSlide > at);
            var back = Shown(Frame(0, 0, -12));
            Run(back, 2);
            Assert.Equal(12 * RunTrack.DriveTurnsPerUnit, back.RotorRate(2), 3);
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    /// <summary>
    /// With the fast data a wheel that a status line calls 0 still turns: a quarter of a unit is a quarter turn a second, and the drawing
    /// shows it. When the data stops, so does the wheel: the drawing has no motion of its own.
    /// </summary>
    [Fact]
    public void The_small_corrections_of_a_standing_robot_show_and_nothing_moves_without_data() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            var time = new FakeTimeProvider();
            var feed = new WheelMotion(time) { ZeroPitch = 1.0 };
            var drawing = Shown(Frame(0, 0, 0));
            drawing.Feed = feed;
            for (var tick = 0; tick < 300; tick++)
            {
                if (tick % 6 == 0)
                {
                    // 50 frames a second among 300 steps: a frame every sixth step of 1/300 s.
                    feed.Feed(new FastDataFrame(4, tick / 6, 0, 1.5, 0, 0.5, -0.25, 0.25, 1750, -350, 3000));
                }

                time.Advance(TimeSpan.FromSeconds(1 / 300.0));
                if (tick % 5 == 0)
                {
                    drawing.Step(1 / 60.0);
                }
            }

            Assert.Equal(-0.5 * RunTrack.ReactionTurnsPerUnit, drawing.RotorRate(0), 2);
            Assert.Equal(0.25 * RunTrack.ReactionTurnsPerUnit, drawing.RotorRate(1), 2);
            Assert.Equal(-0.25 * RunTrack.DriveTurnsPerUnit, drawing.RotorRate(2), 3);
            Assert.InRange(drawing.RotorAngle(0), 1, 359);

            // The motors' commands are their push, apart from the speed: A pushes half, the drive motor half the other way.
            Assert.Equal(0.5, drawing.DrawnPush(0), 2);
            Assert.Equal(-0.1, drawing.DrawnPush(1), 2);
            Assert.Equal(-0.5, drawing.DrawnPush(2), 2);

            // Half a degree in front of its balance point: the body leans to the front, drawn four times larger.
            Assert.Equal(0.5 * WheelSchematic.LeanGain, drawing.DrawnLean, 1);

            // The data stops. A tenth of a second later the drawing knows nothing more, and the wheels come to a stand.
            for (var i = 0; i < 120; i++)
            {
                time.Advance(TimeSpan.FromSeconds(1 / 60.0));
                drawing.Step(1 / 60.0);
            }

            for (var wheel = 0; wheel < 3; wheel++)
            {
                Assert.Equal(0, drawing.RotorRate(wheel), 6);
                Assert.Equal(0, drawing.DrawnPush(wheel));
            }

            var stands = drawing.RotorAngle(0);
            drawing.Step(1 / 60.0);
            Assert.Equal(stands, drawing.RotorAngle(0));
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    [Fact]
    public void The_body_leans_with_the_reading_enlarged_and_no_further_than_the_drawing_has_room_for()
    {
        Assert.Equal(0, WheelSchematic.LeanShown(0));
        Assert.Equal(4, WheelSchematic.LeanShown(1));
        Assert.Equal(-6, WheelSchematic.LeanShown(-1.5));
        Assert.Equal(WheelSchematic.MostLean, WheelSchematic.LeanShown(9));
        Assert.Equal(-WheelSchematic.MostLean, WheelSchematic.LeanShown(-90)); // lying down
    }

    [Fact]
    public void A_small_push_still_shows_and_a_full_one_fills_its_arc()
    {
        Assert.Equal(0, WheelSchematic.PushAngle(0));
        Assert.Equal(WheelSchematic.PushSweep / 2, WheelSchematic.PushAngle(0.25), 6);
        Assert.Equal(-WheelSchematic.PushSweep, WheelSchematic.PushAngle(-3), 6);
    }

    /// <summary>A slow wheel is sharp; a faster one draws a tail behind it; a wheel too fast for the eye is an even ring that does not flicker.</summary>
    [Fact]
    public void A_fast_wheel_smears() => OnUiThread(() =>
    {
        Assert.Equal((0, 0), WheelSchematic.SmearOf(0));
        var (some, even) = WheelSchematic.SmearOf(-3);
        Assert.InRange(some, 30, 45);
        Assert.Equal(0, even);
        Assert.Equal((120.0 * WheelSchematic.Ghosts / (WheelSchematic.Ghosts + 1), 1), WheelSchematic.SmearOf(40));

        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            var drawing = Shown(Frame(30, 0, 0));
            Assert.Equal(0, drawing.Smear(0));
            Run(drawing, 2);
            Assert.Equal(WheelSchematic.Ghosts, drawing.Smear(0));
            Assert.Equal(0, drawing.Smear(1)); // B stands: sharp
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    [Fact]
    public void With_reduced_motion_nothing_turns_and_no_clock_runs() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            // Either switch is enough: "Animation effects: off" in Windows, or the app's own (screenshots).
            WheelSchematic drawing = null!;
            foreach (var (suppressed, windows) in new[] { (false, false), (true, true) })
            {
                (Motion.Suppressed, Motion.WindowsSetting) = (suppressed, windows);
                drawing = Shown(Frame(40, -40, 12));
                Assert.False(drawing.IsAnimating);
                Run(drawing, 1);
                Assert.Equal((0, 0, 0), (drawing.RotorAngle(0), drawing.RotorAngle(1), drawing.RotorAngle(2)));
                Assert.Equal((0, 0), (drawing.FloorSlide, drawing.Smear(0)));
            }

            // The direction and the speed are still there, in words, for every wheel.
            Assert.Contains("anticlockwise seen from its motor", drawing.Frame!.A.Spoken, StringComparison.Ordinal);
            Assert.Contains(", clockwise seen from its motor", drawing.Frame.B.Spoken, StringComparison.Ordinal);
            Assert.Contains("forward", drawing.Frame.Drive.Spoken, StringComparison.Ordinal);
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    [Fact]
    public void The_drawing_is_a_named_picture_whose_description_is_every_wheel() => OnUiThread(() =>
    {
        var drawing = Shown(Frame(77, -3, 6));
        var peer = UIElementAutomationPeer.CreatePeerForElement(drawing);
        Assert.Equal(AutomationControlType.Image, peer.GetAutomationControlType());
        Assert.Equal("Wheel speeds", peer.GetName());
        Assert.True(peer.IsControlElement());
        var help = peer.GetHelpText();
        Assert.Contains("Reaction wheel A: 77, anticlockwise seen from its motor, close to the limit", help, StringComparison.Ordinal);
        Assert.Contains("Reaction wheel B: -3, clockwise seen from its motor, calm", help, StringComparison.Ordinal);
        Assert.Contains("Drive wheel: 6, forward", help, StringComparison.Ordinal);

        drawing.Frame = null;
        Assert.Equal("No readings.", peer.GetHelpText());
    });

    [Fact]
    public void The_drawing_keeps_its_shape_at_every_width_with_one_line_of_text_under_it() => OnUiThread(() =>
    {
        foreach (var width in new[] { 200.0, 344.0, 520.0, 900.0 })
        {
            var drawing = new WheelSchematic();
            drawing.Measure(new Size(width, double.PositiveInfinity));
            Assert.Equal(width, drawing.DesiredSize.Width, 3);
            Assert.Equal((width * WheelSchematic.DesignHeight / WheelSchematic.DesignWidth) + drawing.LineBelow, drawing.DesiredSize.Height, 3);
        }
    });

    /// <summary>Every word on the drawing keeps clear of every other and stays on the drawing, at every width the panel gives it and with the longest numbers.</summary>
    [Fact]
    public void The_labels_never_touch() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            foreach (var width in new[] { 320.0, 344.0, 400.0, 480.0, 597.0, 720.0 })
            {
                foreach (var frame in new[] { Frame(0, 0, 0), Frame(-127, 127, -40), Frame(101, -88, 12) })
                {
                    var time = new FakeTimeProvider();
                    var feed = new WheelMotion(time) { ZeroPitch = 1.0 };
                    feed.Feed(new FastDataFrame(4, 0, 0, -11.4, 0, 0, 0, 0, 0, 0, 0)); // a lean with a sign and two digits
                    var drawing = Shown(frame, width);
                    drawing.Feed = feed;
                    drawing.Step(1 / 60.0);
                    var labels = drawing.Labels;
                    Assert.True(labels.Count >= (width >= 400 ? 13 : 9), $"{labels.Count} labels at {width}");
                    for (var i = 0; i < labels.Count; i++)
                    {
                        Assert.True(labels[i].Left >= 0 && labels[i].Top >= 0 && labels[i].Right <= drawing.ActualWidth + 0.5 && labels[i].Bottom <= drawing.ActualHeight + 0.5,
                            $"label {i} {labels[i]} leaves the drawing at {width}");
                        for (var j = i + 1; j < labels.Count; j++)
                        {
                            // Two lines one under the other share the edge of their boxes; that is a line's own spacing, not ink on ink.
                            Assert.False(Rect.Inflate(labels[i], -0.5, -0.5).IntersectsWith(Rect.Inflate(labels[j], -0.5, -0.5)), $"labels {i} {labels[i]} and {j} {labels[j]} touch at {width}");
                        }
                    }
                }
            }
        }
        finally
        {
            (Motion.Suppressed, Motion.WindowsSetting) = before;
        }
    });

    [Fact]
    public void A_row_says_in_words_what_its_colour_says()
    {
        var monitor = new WheelMonitor(new FakeTimeProvider());
        var frame = monitor.Update(Snapshot(101, 60, 0), turning: false)!;
        var row = new WheelRow();
        row.Show(frame.A, live: true);
        Assert.Equal((Tone.Critical, "at the limit, the app stops above 100", "101"), (row.Tone, row.BandText, row.SpeedText));
        Assert.Equal((120.0, 100.0), (row.Range, row.Limit));
        row.Show(frame.B, live: true);
        Assert.Equal((Tone.Caution, "close to the limit"), (row.Tone, row.BandText));
        row.Show(frame.Drive, live: true);
        Assert.Equal((Tone.Neutral, "still", 0.0), (row.Tone, row.BandText, row.Limit));
        row.Show(frame.A, live: false);
        Assert.Equal((Tone.Neutral, "no reading", "—"), (row.Tone, row.BandText, row.SpeedText));
        Assert.Equal("Reaction wheel A: no reading", row.ToString());
    }

    [Fact]
    public void The_trend_uses_the_dials_scale_when_it_is_given_one()
    {
        Assert.Equal((-120, 120), Sparkline.Span([3, 9, -4], minimumSpan: 10, range: 120));
        Assert.Equal((-2.5, 7.5), Sparkline.Span([2, 3], minimumSpan: 10, range: 0)); // as before: fitted to the values
        Assert.Equal((-4, 30), Sparkline.Span([30, -4], minimumSpan: 10, range: 0));
    }

    /// <summary>
    /// The page shows the display with design-system brushes only, turns nothing itself, and the drawing gets every
    /// colour from outside, so the three themes and high contrast reach it.
    /// </summary>
    [Fact]
    public void The_display_takes_its_colours_and_sizes_from_the_design_system()
    {
        var panel = Sources.Read("Controls/WheelsPanel.xaml");
        foreach (var brush in new[] { "Body", "Ink", "Rotor", "Stop", "Subtle", "Surface", "Track", "Warn" })
        {
            Assert.Contains($"{brush}=\"{{DynamicResource ", panel, StringComparison.Ordinal);
        }

        Assert.Contains("Stop=\"{DynamicResource Brush.CriticalOnSurface}\"", panel, StringComparison.Ordinal); // visible on a card in high contrast
        Assert.Contains("Warn=\"{DynamicResource Brush.CautionOnSurface}\"", panel, StringComparison.Ordinal);
        Assert.Contains("AutomationProperties.LiveSetting=\"Polite\"", panel, StringComparison.Ordinal);
        Assert.Contains("Visibility=\"{Binding Live.HasWheels", panel, StringComparison.Ordinal);

        var drawing = Sources.Read("Controls/WheelSchematic.cs");
        Assert.Contains("if (!Motion.Enabled)", drawing, StringComparison.Ordinal);
        Assert.Contains("CompositionTarget.Rendering -= OnRendering", drawing, StringComparison.Ordinal);
        Assert.Contains("DashStyle", drawing, StringComparison.Ordinal); // the warning band differs by more than colour
        foreach (var line in drawing.Split('\n').Where(l => l.Contains("new DashStyle([1.1", StringComparison.Ordinal) || l.Contains("new DashStyle([0.55", StringComparison.Ordinal)))
        {
            Assert.Contains("DashCap = PenLineCap.Flat", line, StringComparison.Ordinal); // with WPF's square caps the gaps close: no teeth, no dashes (seen on 2026-12-25)
        }
        Assert.DoesNotContain("Color.FromRgb", drawing, StringComparison.Ordinal); // its shades are mixed from the brushes it is given
        Assert.Contains("Feed=\"{Binding Live.WheelMotion}\"", panel, StringComparison.Ordinal);
        Assert.DoesNotContain("#", drawing.Replace("#pragma", string.Empty, StringComparison.Ordinal), StringComparison.Ordinal);

        Assert.Contains("<c:WheelsPanel", Sources.Read("Views/Pages/DrivePage.xaml"), StringComparison.Ordinal);
        Assert.Contains("<c:WheelsPanel", Sources.Read("Views/Pages/DashboardPage.xaml"), StringComparison.Ordinal);
    }

    private static WheelSchematic Shown(WheelsFrame frame, double width = 344)
    {
        var drawing = new WheelSchematic { Frame = frame };
        drawing.Measure(new Size(width, double.PositiveInfinity));
        drawing.Arrange(new Rect(drawing.DesiredSize));
        drawing.RefreshMotion();

        // The back, the floor, the body; for each reaction wheel its haze, its arms, their copies and the tape; the motors in front, what changes, the words.
        Assert.Equal(3 + (2 * (WheelSchematic.Ghosts + 3)) + 3, VisualTreeHelper.GetChildrenCount(drawing));
        return drawing;
    }

    /// <summary>So many seconds of pictures, sixty a second.</summary>
    private static void Run(WheelSchematic drawing, double seconds)
    {
        for (var i = 0; i < seconds * 60; i++)
        {
            drawing.Step(1 / 60.0);
        }
    }

    private static WheelsFrame Frame(int a, int b, int drive) =>
        new WheelMonitor(new FakeTimeProvider()).Update(Snapshot(a, b, drive), turning: false)!;

    private static TelemetrySnapshot Snapshot(int a, int b, int drive) => new()
    {
        Profile = UnicycleProfile.Instance,
        IsLive = true,
        FastCount = 1,
        Roll = 3.0,
        Pitch = 1.0,
        Wheel = a,
        WheelB = b,
        Gyro = drive,
    };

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
            ExceptionDispatchInfo.Capture(failure).Throw();
        }
    }
}
