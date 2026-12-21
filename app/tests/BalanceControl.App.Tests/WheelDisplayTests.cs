using System.Runtime.ExceptionServices;
using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Media;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.App.Tests;

/// <summary>The wheel display: the drawing turns with the readings, stands with reduced motion, and has names.</summary>
[Collection("Motion")] // the motion switch is one for the whole app: not beside another test that sets it
public sealed class WheelDisplayTests
{
    /// <summary>The name beside a small drawing: which of the two it is must stay readable.</summary>
    [Theory]
    [InlineData("Reaction wheel A", "Reaction\nwheel A")]
    [InlineData("Wheel", "Wheel")]
    public void A_long_wheel_name_goes_onto_two_lines(string name, string shown) => Assert.Equal(shown, WheelSchematic.TwoLines(name));

    [Fact]
    public void A_reading_sits_on_the_dial_by_its_share_of_the_full_scale_clockwise_for_positive()
    {
        Assert.Equal(0, WheelSchematic.DialAngle(0, 120));
        Assert.Equal(WheelSchematic.Sweep / 2, WheelSchematic.DialAngle(60, 120));
        Assert.Equal(-WheelSchematic.Sweep / 2, WheelSchematic.DialAngle(-60, 120));
        Assert.Equal(WheelSchematic.Sweep, WheelSchematic.DialAngle(500, 120)); // the end of the dial
        Assert.Equal(-WheelSchematic.Sweep, WheelSchematic.DialAngle(-500, 120));
        Assert.Equal(0, WheelSchematic.DialAngle(5, 0));
    }

    /// <summary>
    /// The robot seen from the side: the reaction wheels at the same height, mirrored about the middle and leaning
    /// together like a roof by the same angle (bench day 6), the drive wheel under the middle and below both.
    /// </summary>
    [Fact]
    public void The_drawing_has_the_robots_layout()
    {
        var (a, b, drive) = (WheelSchematic.Centres[0], WheelSchematic.Centres[1], WheelSchematic.Centres[2]);
        Assert.Equal(a.Y, b.Y);
        Assert.Equal(WheelSchematic.DesignWidth, a.X + b.X);
        Assert.Equal(WheelSchematic.DesignWidth / 2, drive.X);
        Assert.True(drive.Y > a.Y + 100);
        Assert.Equal((30, -30, 0), (WheelSchematic.Tilts[0], WheelSchematic.Tilts[1], WheelSchematic.Tilts[2]));
    }

    [Fact]
    public void The_wheels_turn_with_their_readings_each_in_its_own_direction() => OnUiThread(() =>
    {
        var before = (Motion.Suppressed, Motion.WindowsSetting);
        try
        {
            // A build server has Windows' animation effects off: the test must not depend on the machine.
            (Motion.Suppressed, Motion.WindowsSetting) = (false, true);
            var drawing = Shown(Frame(30, -30, 0));
            for (var i = 0; i < 60; i++)
            {
                drawing.Step(1 / 60.0);
            }

            Assert.InRange(drawing.RotorAngle(0), 1, 359);
            Assert.InRange(drawing.RotorAngle(1), 1, 359);
            Assert.Equal(360, drawing.RotorAngle(0) + drawing.RotorAngle(1), 3); // the same speed, the other way round
            Assert.Equal(0, drawing.RotorAngle(2)); // the drive wheel stands

            // Twice the reading turns twice as far.
            var slow = Shown(Frame(10, 0, 0));
            var fast = Shown(Frame(20, 0, 0));
            for (var i = 0; i < 30; i++)
            {
                slow.Step(1 / 60.0);
                fast.Step(1 / 60.0);
            }

            Assert.Equal(2 * slow.RotorAngle(0), fast.RotorAngle(0), 3);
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
                for (var i = 0; i < 60; i++)
                {
                    drawing.Step(1 / 60.0);
                }

                Assert.Equal((0, 0, 0), (drawing.RotorAngle(0), drawing.RotorAngle(1), drawing.RotorAngle(2)));
            }

            // The direction and the speed are still there, in words, for every wheel.
            Assert.Contains("clockwise", drawing.Frame!.A.Spoken, StringComparison.Ordinal);
            Assert.Contains("anticlockwise", drawing.Frame.B.Spoken, StringComparison.Ordinal);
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
        Assert.Contains("Reaction wheel A: 77, clockwise, close to the limit", help, StringComparison.Ordinal);
        Assert.Contains("Reaction wheel B: -3, anticlockwise, calm", help, StringComparison.Ordinal);
        Assert.Contains("Drive wheel: 6, clockwise", help, StringComparison.Ordinal);

        drawing.Frame = null;
        Assert.Equal("No readings.", peer.GetHelpText());
    });

    [Fact]
    public void The_drawing_keeps_its_shape_at_every_width() => OnUiThread(() =>
    {
        foreach (var width in new[] { 200.0, 344.0, 520.0, 900.0 })
        {
            var drawing = new WheelSchematic();
            drawing.Measure(new Size(width, double.PositiveInfinity));
            Assert.Equal(width, drawing.DesiredSize.Width, 3);
            Assert.Equal(width * WheelSchematic.DesignHeight / WheelSchematic.DesignWidth, drawing.DesiredSize.Height, 3);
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
        Assert.DoesNotContain("Color.FromRgb", drawing, StringComparison.Ordinal);
        Assert.DoesNotContain("#", drawing.Replace("#pragma", string.Empty, StringComparison.Ordinal), StringComparison.Ordinal);

        Assert.Contains("<c:WheelsPanel", Sources.Read("Views/Pages/DrivePage.xaml"), StringComparison.Ordinal);
        Assert.Contains("<c:WheelsPanel", Sources.Read("Views/Pages/DashboardPage.xaml"), StringComparison.Ordinal);
    }

    private static WheelSchematic Shown(WheelsFrame frame)
    {
        var drawing = new WheelSchematic { Frame = frame };
        drawing.Measure(new Size(344, double.PositiveInfinity));
        drawing.Arrange(new Rect(drawing.DesiredSize));
        drawing.RefreshMotion();
        Assert.Equal(5, VisualTreeHelper.GetChildrenCount(drawing)); // back, three wheels, front
        return drawing;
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
