using System.Globalization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Automation.Peers;
using System.Windows.Documents;
using System.Windows.Media;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Controls;

/// <summary>
/// A robot with two reaction wheels and a drive wheel, drawn as it is built and seen from its left side, the front on the left: a flat body plate
/// with its corners cut off and the electronics on top, the two reaction wheels at the same height, like a roof
/// (each about 30° from vertical, tops together, A in front), and the drive wheel under the middle. The real discs are seen
/// almost edge-on from there; here each is opened towards the viewer so that its turning can be seen. Our own
/// drawing, made of lines in code.
/// <list type="bullet">
/// <item>each wheel turns with its reading: the angle is the integral of the speed, eased between status lines
/// (<see cref="WheelSpin"/>), and a positive reading turns clockwise;</item>
/// <item>the dial around each wheel fills from the top towards the side it turns to; the dashed part is the
/// warning band, the solid part beyond it is where the run is stopped, small ticks outside are the
/// firmware's own limits, and a tick across the dial holds the peak;</item>
/// <item>with reduced motion (or while screenshots are taken) nothing turns: the arrow under each wheel and
/// the numbers say the same;</item>
/// <item>bands differ by dash and width as well as by colour, so high contrast loses nothing;</item>
/// <item>the clock that turns the wheels runs only while the drawing is visible and something moves.</item>
/// </list>
/// </summary>
public sealed class WheelSchematic : FrameworkElement
{
    public static readonly DependencyProperty FrameProperty = DependencyProperty.Register(
        nameof(Frame), typeof(WheelsFrame), typeof(WheelSchematic), new FrameworkPropertyMetadata(null, OnFrameChanged));

    public static readonly DependencyProperty BodyProperty = Brush(nameof(Body), Brushes.Gray);
    public static readonly DependencyProperty SurfaceProperty = Brush(nameof(Surface), Brushes.WhiteSmoke);
    public static readonly DependencyProperty RotorProperty = Brush(nameof(Rotor), Brushes.RoyalBlue);
    public static readonly DependencyProperty TrackProperty = Brush(nameof(Track), Brushes.LightGray);
    public static readonly DependencyProperty WarnProperty = Brush(nameof(Warn), Brushes.Orange);
    public static readonly DependencyProperty StopProperty = Brush(nameof(Stop), Brushes.Firebrick);
    public static readonly DependencyProperty InkProperty = Brush(nameof(Ink), Brushes.Black);
    public static readonly DependencyProperty SubtleProperty = Brush(nameof(Subtle), Brushes.DimGray);

    public static readonly DependencyProperty ValueFontSizeProperty = DependencyProperty.Register(
        nameof(ValueFontSize), typeof(double), typeof(WheelSchematic), new FrameworkPropertyMetadata(20.0, OnLookChanged));

    public static readonly DependencyProperty LabelFontSizeProperty = DependencyProperty.Register(
        nameof(LabelFontSize), typeof(double), typeof(WheelSchematic), new FrameworkPropertyMetadata(12.0, OnLookChanged));

    /// <summary>The drawing is laid out on this grid and scaled to the width it gets.</summary>
    internal const double DesignWidth = 520;
    internal const double DesignHeight = 336;

    /// <summary>Degrees from the top of a dial to its end, on each side.</summary>
    internal const double Sweep = 135;

    private const double Squash = 0.78; // a leaning disc, opened towards the viewer
    private const double NoDataOpacity = 0.45;

    /// <summary>Reaction wheel A, reaction wheel B, drive wheel, in design units.</summary>
    internal static readonly Point[] Centres = [new(176, 132), new(344, 132), new(260, 272)];
    private static readonly double[] Radii = [50, 50, 36];

    /// <summary>The lean of each reaction wheel in the drawing, clockwise: tops together, as on the robot.</summary>
    internal static readonly double[] Tilts = [30, -30, 0];

    private readonly VisualCollection _visuals;
    private readonly DrawingVisual _back = new();
    private readonly DrawingVisual _front = new();
    private readonly DrawingVisual[] _rotors = [new(), new(), new()];
    private readonly RotateTransform[] _turns = [new(), new(), new()];
    private readonly WheelSpin[] _spins = [new(), new(), new()];
    private TimeSpan? _lastRender;
    private bool _ticking;
    private double _scale = 1;

    public WheelSchematic()
    {
        _visuals = new VisualCollection(this) { _back, _rotors[0], _rotors[1], _rotors[2], _front };
        Loaded += (_, _) => UpdateClock();
        Unloaded += (_, _) => StopClock();
        IsVisibleChanged += (_, _) => UpdateClock();
    }

    public WheelsFrame? Frame { get => (WheelsFrame?)GetValue(FrameProperty); set => SetValue(FrameProperty, value); }

    /// <summary>Outlines of the body.</summary>
    public Brush Body { get => (Brush)GetValue(BodyProperty); set => SetValue(BodyProperty, value); }

    /// <summary>The fill of the body.</summary>
    public Brush Surface { get => (Brush)GetValue(SurfaceProperty); set => SetValue(SurfaceProperty, value); }

    /// <summary>The reaction wheels, and a dial's filled part while calm.</summary>
    public Brush Rotor { get => (Brush)GetValue(RotorProperty); set => SetValue(RotorProperty, value); }

    /// <summary>The empty part of a dial.</summary>
    public Brush Track { get => (Brush)GetValue(TrackProperty); set => SetValue(TrackProperty, value); }

    public Brush Warn { get => (Brush)GetValue(WarnProperty); set => SetValue(WarnProperty, value); }

    public Brush Stop { get => (Brush)GetValue(StopProperty); set => SetValue(StopProperty, value); }

    /// <summary>Numbers, arrows, ticks and the drive wheel's tyre.</summary>
    public Brush Ink { get => (Brush)GetValue(InkProperty); set => SetValue(InkProperty, value); }

    /// <summary>Names and peaks.</summary>
    public Brush Subtle { get => (Brush)GetValue(SubtleProperty); set => SetValue(SubtleProperty, value); }

    public double ValueFontSize { get => (double)GetValue(ValueFontSizeProperty); set => SetValue(ValueFontSizeProperty, value); }

    public double LabelFontSize { get => (double)GetValue(LabelFontSizeProperty); set => SetValue(LabelFontSizeProperty, value); }

    /// <summary>True while the clock that turns the wheels runs.</summary>
    internal bool IsAnimating => _ticking;

    /// <summary>The angle a wheel is drawn at: 0 reaction wheel A, 1 reaction wheel B, 2 the drive wheel.</summary>
    internal double RotorAngle(int wheel) => _turns[wheel].Angle;

    /// <summary>The motion setting changed (the screenshot run switches it): look again.</summary>
    internal void RefreshMotion() => UpdateClock();

    /// <summary>Where a reading sits on a dial, in degrees from the top; clockwise for positive readings.</summary>
    internal static double DialAngle(double speed, int fullScale) =>
        fullScale <= 0 ? 0 : Math.Clamp(speed / fullScale, -1, 1) * Sweep;

    /// <summary>One step of the clock, as the screen's refresh calls it.</summary>
    internal void Step(double seconds)
    {
        for (var i = 0; i < _spins.Length; i++)
        {
            _spins[i].Advance(seconds);
            _turns[i].Angle = _spins[i].Angle;
        }
    }

    protected override int VisualChildrenCount => _visuals.Count;

    protected override Visual GetVisualChild(int index) => _visuals[index];

    protected override AutomationPeer OnCreateAutomationPeer() => new Peer(this);

    protected override Size MeasureOverride(Size availableSize)
    {
        var width = double.IsInfinity(availableSize.Width) ? DesignWidth : availableSize.Width;
        if (!double.IsInfinity(availableSize.Height))
        {
            width = Math.Min(width, availableSize.Height * DesignWidth / DesignHeight);
        }

        return new Size(width, width * DesignHeight / DesignWidth);
    }

    protected override void OnRenderSizeChanged(SizeChangedInfo sizeInfo)
    {
        base.OnRenderSizeChanged(sizeInfo);
        Redraw();
    }

    private static DependencyProperty Brush(string name, Brush fallback) => DependencyProperty.Register(
        name, typeof(Brush), typeof(WheelSchematic), new FrameworkPropertyMetadata(fallback, OnLookChanged));

    private static void OnLookChanged(DependencyObject d, DependencyPropertyChangedEventArgs e) => ((WheelSchematic)d).Redraw();

    private static void OnFrameChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
    {
        var self = (WheelSchematic)d;
        var (before, now) = ((WheelsFrame?)e.OldValue, (WheelsFrame?)e.NewValue);
        if (before is null || now is null || before.A.Scale != now.A.Scale || before.Drive.Scale != now.Drive.Scale || before.Live != now.Live)
        {
            self.DrawBack();
            self.DrawRotors();
        }

        self.DrawFront();
        self._spins[0].Target = now is { Live: true } ? now.A.Speed ?? 0 : 0;
        self._spins[1].Target = now is { Live: true } ? now.B.Speed ?? 0 : 0;
        self._spins[2].Target = now is { Live: true } ? now.Drive.Speed ?? 0 : 0;
        self.UpdateClock();
        if (UIElementAutomationPeer.FromElement(self) is { } peer && before?.Worst != now?.Worst)
        {
            // Only when a wheel changes its band: the numbers move all the time.
            peer.RaisePropertyChangedEvent(AutomationElementIdentifiers.HelpTextProperty, before?.Spoken ?? string.Empty, now?.Spoken ?? string.Empty);
        }
    }

    // ---- the clock ----------------------------------------------------------------------------------

    private void UpdateClock()
    {
        if (!Motion.Enabled)
        {
            // Reduced motion: nothing turns. The arrows and numbers carry the direction and the speed.
            StopClock();
            foreach (var spin in _spins)
            {
                spin.Halt();
            }

            return;
        }

        var wanted = IsLoaded && IsVisible && _spins.Any(s => s.Moving);
        if (wanted && !_ticking)
        {
            _ticking = true;
            _lastRender = null;
            CompositionTarget.Rendering += OnRendering;
        }
        else if (!wanted)
        {
            StopClock();
        }
    }

    private void StopClock()
    {
        if (_ticking)
        {
            _ticking = false;
            CompositionTarget.Rendering -= OnRendering;
        }
    }

    private void OnRendering(object? sender, EventArgs e)
    {
        var at = ((RenderingEventArgs)e).RenderingTime;
        if (_lastRender == at)
        {
            return; // the event can come twice for one picture
        }

        var seconds = _lastRender is { } last ? (at - last).TotalSeconds : 0;
        _lastRender = at;
        Step(seconds);
        if (!_spins.Any(s => s.Moving))
        {
            StopClock();
        }
    }

    // ---- drawing --------------------------------------------------------------------------------------

    private void Redraw()
    {
        _scale = ActualWidth / DesignWidth;
        if (_scale <= 0)
        {
            return;
        }

        for (var i = 0; i < _rotors.Length; i++)
        {
            var c = At(Centres[i]);
            (_turns[i].CenterX, _turns[i].CenterY) = (c.X, c.Y);
            _rotors[i].Transform = new TransformGroup { Children = { _turns[i], Assembly(i) } };
        }

        DrawBack();
        DrawRotors();
        DrawFront();
    }

    private Point At(Point design) => new(design.X * _scale, design.Y * _scale);

    private Point At(double x, double y) => new(x * _scale, y * _scale);

    /// <summary>The tilt of a reaction wheel as the front view shows it: a little narrower, turned outwards.</summary>
    private Transform Assembly(int wheel)
    {
        if (Tilts[wheel] == 0)
        {
            return Transform.Identity;
        }

        var c = At(Centres[wheel]);
        var group = new TransformGroup { Children = { new ScaleTransform(Squash, 1, c.X, c.Y), new RotateTransform(Tilts[wheel], c.X, c.Y) } };
        group.Freeze();
        return group;
    }

    private Pen Line(Brush brush, double width, bool round = true)
    {
        var pen = new Pen(brush, Math.Max(1, width * _scale));
        if (round)
        {
            pen.StartLineCap = pen.EndLineCap = PenLineCap.Round;
            pen.LineJoin = PenLineJoin.Round;
        }

        pen.Freeze();
        return pen;
    }

    private void DrawBack()
    {
        using var dc = _back.RenderOpen();
        if (_scale <= 0)
        {
            return;
        }

        // The whole area takes the mouse (a tooltip) and gives the layout its size.
        dc.DrawRectangle(Brushes.Transparent, null, new Rect(0, 0, ActualWidth, ActualHeight));
        var outline = Line(Body, 2);
        var arm = Line(Body, 7);

        // The floor, open under the drive wheel where its arrow is.
        foreach (var (from, to) in ((double, double)[])[(150, 206), (314, 370)])
        {
            dc.DrawLine(outline, At(from, 312), At(to, 312));
            for (var x = from + 12; x <= to; x += 14)
            {
                dc.DrawLine(Line(Body, 1), At(x, 312), At(x - 7, 320));
            }
        }

        // The electronics on top, the body plate with its cut-off corner, its grip slot and middle hole, and the
        // strut down to the drive wheel's axle. The reaction wheels sit on the plate.
        dc.DrawRoundedRectangle(Surface, outline, new Rect(At(296, 12), At(384, 38)), 3 * _scale, 3 * _scale);
        var plate = new StreamGeometry();
        using (var g = plate.Open())
        {
            g.BeginFigure(At(150, 36), true, true);
            g.PolyLineTo([At(398, 36), At(414, 52), At(414, 192), At(396, 210), At(300, 216), At(220, 216), At(124, 210), At(106, 192), At(106, 80)], true, true);
        }

        plate.Freeze();
        dc.DrawGeometry(Surface, outline, plate);
        dc.DrawLine(arm, At(260, 214), At(Centres[2]));
        dc.DrawRoundedRectangle(null, Line(Body, 1.2), new Rect(At(170, 44), At(214, 54)), 4 * _scale, 4 * _scale);
        dc.DrawEllipse(null, Line(Body, 1.2), At(260, 136), 7 * _scale, 7 * _scale);

        var frame = Frame;
        for (var i = 0; i < Centres.Length; i++)
        {
            dc.PushTransform(Assembly(i));
            DrawDial(dc, i, i == 2 ? frame?.Drive.Scale : frame?.A.Scale);
            dc.Pop();
        }
    }

    /// <summary>The fixed part of a dial: the track, the bands on both sides and the limit ticks.</summary>
    private void DrawDial(DrawingContext dc, int wheel, WheelScale? scale)
    {
        var c = At(Centres[wheel]);
        var (inner, outer) = (DialRadius(wheel), BandRadius(wheel));
        dc.DrawGeometry(null, Line(Track, 5, round: false), Arc(c, inner, -Sweep, Sweep));
        if (scale is not { Stop: { } stop })
        {
            return;
        }

        var warn = scale.Warning ?? stop;
        var dashed = new Pen(Warn, Math.Max(1.5, 3.5 * _scale)) { DashStyle = new DashStyle([1.1, 1.1], 0) };
        dashed.Freeze();
        var solid = Line(Stop, 3.5, round: false);
        var tick = Line(Ink, 1.6);
        foreach (var side in (ReadOnlySpan<int>)[1, -1])
        {
            double Angle(int speed) => side * DialAngle(speed, scale.FullScale);
            if (warn < stop)
            {
                dc.DrawGeometry(null, dashed, Arc(c, outer, Math.Min(Angle(warn), Angle(stop)), Math.Max(Angle(warn), Angle(stop))));
            }

            dc.DrawGeometry(null, solid, Arc(c, outer, Math.Min(Angle(stop), side * Sweep), Math.Max(Angle(stop), side * Sweep)));
            dc.DrawLine(tick, Polar(c, inner - (4 * _scale), Angle(stop)), Polar(c, outer + (4 * _scale), Angle(stop)));

            // The firmware's own limits, when it has said so: short ticks outside the bands.
            foreach (var limit in scale.Firmware.Where(f => f.Speed != stop))
            {
                dc.DrawLine(tick, Polar(c, outer + (3 * _scale), Angle(limit.Speed)), Polar(c, outer + (8 * _scale), Angle(limit.Speed)));
            }
        }
    }

    private void DrawRotors()
    {
        for (var i = 0; i < _rotors.Length; i++)
        {
            using var dc = _rotors[i].RenderOpen();
            if (_scale <= 0)
            {
                continue;
            }

            var live = Frame is { Live: true };
            if (!live)
            {
                dc.PushOpacity(NoDataOpacity);
            }

            var c = At(Centres[i]);
            var r = Radii[i] * _scale;
            if (i == 2)
            {
                DrawDriveWheel(dc, c, r);
            }
            else
            {
                DrawFlywheel(dc, c, r);
            }

            if (!live)
            {
                dc.Pop();
            }
        }
    }

    /// <summary>A heavy rim on three spokes, with three holes and one mark so that a turn can be seen.</summary>
    private void DrawFlywheel(DrawingContext dc, Point c, double r)
    {
        dc.DrawEllipse(null, Line(Rotor, 6), c, r - (3 * _scale), r - (3 * _scale));
        dc.DrawEllipse(null, Line(Rotor, 1), c, r * 0.74, r * 0.74);
        var spoke = Line(Rotor, 3.5);
        for (var a = 0; a < 360; a += 120)
        {
            dc.DrawLine(spoke, Polar(c, r * 0.2, a), Polar(c, r * 0.86, a));
            dc.DrawEllipse(null, Line(Rotor, 1.2), Polar(c, r * 0.5, a + 60), r * 0.11, r * 0.11);
        }

        dc.DrawEllipse(Rotor, null, Polar(c, r * 0.62, 0), r * 0.07, r * 0.07);
    }

    /// <summary>A tyre with its tread, five spokes and a mark.</summary>
    private void DrawDriveWheel(DrawingContext dc, Point c, double r)
    {
        dc.DrawEllipse(null, Line(Ink, 5), c, r - (2.5 * _scale), r - (2.5 * _scale));
        var tread = Line(Ink, 1.6);
        for (var a = 0; a < 360; a += 20)
        {
            dc.DrawLine(tread, Polar(c, r, a), Polar(c, r + (3 * _scale), a));
        }

        dc.DrawEllipse(null, Line(Body, 1.2), c, r * 0.7, r * 0.7);
        var spoke = Line(Body, 2.5);
        for (var a = 0; a < 360; a += 72)
        {
            dc.DrawLine(spoke, Polar(c, r * 0.22, a), Polar(c, r * 0.7, a));
        }

        dc.DrawEllipse(Ink, null, Polar(c, r * 0.5, 36), r * 0.08, r * 0.08);
    }

    /// <summary>What changes with every reading: the filled part of each dial, the peak, the arrow, the numbers.</summary>
    private void DrawFront()
    {
        using var dc = _front.RenderOpen();
        if (_scale <= 0)
        {
            return;
        }

        var frame = Frame;
        var readings = frame is null ? new WheelReading?[3] : [frame.A, frame.B, frame.Drive];
        for (var i = 0; i < Centres.Length; i++)
        {
            var c = At(Centres[i]);
            dc.PushTransform(Assembly(i));
            if (readings[i] is { } reading && frame is { Live: true })
            {
                DrawReading(dc, i, c, reading);
            }

            // The hub cap stays on top of the turning spokes.
            dc.DrawEllipse(Surface, Line(Body, 2), c, Radii[i] * 0.17 * _scale, Radii[i] * 0.17 * _scale);
            dc.Pop();
        }

        DrawText(dc, readings[0], frame, At(98, Centres[0].Y), rightAligned: true, 98 * _scale);
        DrawText(dc, readings[1], frame, At(422, Centres[1].Y), rightAligned: false, 98 * _scale);
        DrawText(dc, readings[2], frame, At(328, Centres[2].Y - 10), rightAligned: false, 190 * _scale);
    }

    private void DrawReading(DrawingContext dc, int wheel, Point c, WheelReading reading)
    {
        var scale = reading.Scale;
        var inner = DialRadius(wheel);
        if (reading.Speed is { } speed && speed != 0)
        {
            var brush = reading.Band switch
            {
                WheelBand.Limit => Stop,
                WheelBand.Warning => Warn,
                _ => Rotor,
            };
            var to = DialAngle(speed, scale.FullScale);
            dc.DrawGeometry(null, Line(brush, 5, round: false), Arc(c, inner, Math.Min(0, to), Math.Max(0, to)));

            // Which way it turns, without watching it turn: an arrow in the gap under the wheel.
            var clockwise = speed > 0;
            var (from, tip) = clockwise ? (152.0, 208.0) : (208.0, 152.0);
            var pen = Line(Ink, 2);
            dc.DrawGeometry(null, pen, Arc(c, inner, Math.Min(from, tip), Math.Max(from, tip)));
            var head = Polar(c, inner, tip);
            var back = clockwise ? tip - 14 : tip + 14;
            dc.DrawLine(pen, head, Polar(c, inner + (6 * _scale), back));
            dc.DrawLine(pen, head, Polar(c, inner - (6 * _scale), back));
        }

        if (reading.Peak is { } peak && peak != 0)
        {
            var at = DialAngle(peak, scale.FullScale);
            dc.DrawLine(Line(Ink, 2.4), Polar(c, inner - (5 * _scale), at), Polar(c, inner + (5 * _scale), at));
        }
    }

    /// <summary>Name, speed and peak beside a wheel, in the page's own font.</summary>
    private void DrawText(DrawingContext dc, WheelReading? reading, WheelsFrame? frame, Point middle, bool rightAligned, double width)
    {
        if (reading is null)
        {
            return;
        }

        var family = TextElement.GetFontFamily(this);
        var dpi = VisualTreeHelper.GetDpi(this).PixelsPerDip;
        var culture = CultureInfo.CurrentCulture;
        FormattedText Text(string text, double size, Brush brush, FontWeight weight)
        {
            var formatted = new FormattedText(text, culture, FlowDirection.LeftToRight, new Typeface(family, FontStyles.Normal, weight, FontStretches.Normal), size, brush, dpi)
            {
                MaxTextWidth = Math.Max(1, width),
                MaxLineCount = 2,
                Trimming = TextTrimming.CharacterEllipsis,
                TextAlignment = rightAligned ? TextAlignment.Right : TextAlignment.Left,
            };
            return formatted;
        }

        // "Reaction wheel A" in one line where it fits; otherwise "wheel A" below, so that A and B are always readable.
        var oneLine = Text(reading.Name, LabelFontSize, Subtle, FontWeights.Normal);
        oneLine.MaxTextWidth = 0;
        var name = oneLine.Width <= width ? oneLine : Text(TwoLines(reading.Name), LabelFontSize, Subtle, FontWeights.Normal);
        name.MaxTextWidth = Math.Max(1, width);
        var value = Text(frame is { Live: true } ? reading.SpeedText : "—", ValueFontSize, Ink, FontWeights.SemiBold);
        var peak = Text(reading.PeakText.Length > 0 ? reading.PeakText : " ", LabelFontSize, Subtle, FontWeights.Normal);
        var x = rightAligned ? middle.X - width : middle.X;
        var y = middle.Y - ((name.Height + value.Height + peak.Height) / 2);
        dc.DrawText(name, new Point(x, y));
        dc.DrawText(value, new Point(x, y + name.Height));
        dc.DrawText(peak, new Point(x, y + name.Height + value.Height));
    }

    internal static string TwoLines(string name)
    {
        var words = name.Split(' ', 2);
        return string.Join('\n', words);
    }

    private double DialRadius(int wheel) => (Radii[wheel] + 9) * _scale;

    private double BandRadius(int wheel) => (Radii[wheel] + 16) * _scale;

    /// <summary>A point at <paramref name="degrees"/> from the top, clockwise.</summary>
    private static Point Polar(Point c, double radius, double degrees)
    {
        var a = degrees * Math.PI / 180;
        return new Point(c.X + (radius * Math.Sin(a)), c.Y - (radius * Math.Cos(a)));
    }

    private static Geometry Arc(Point c, double radius, double from, double to)
    {
        var geometry = new StreamGeometry();
        using (var g = geometry.Open())
        {
            g.BeginFigure(Polar(c, radius, from), false, false);
            g.ArcTo(Polar(c, radius, to), new Size(radius, radius), 0, to - from > 180, SweepDirection.Clockwise, true, false);
        }

        geometry.Freeze();
        return geometry;
    }

    /// <summary>What a screen reader gets: a picture with a name, and every wheel's reading as its description.</summary>
    private sealed class Peer(WheelSchematic owner) : FrameworkElementAutomationPeer(owner)
    {
        protected override AutomationControlType GetAutomationControlTypeCore() => AutomationControlType.Image;

        protected override string GetClassNameCore() => nameof(WheelSchematic);

        protected override string GetNameCore() => base.GetNameCore() is { Length: > 0 } name ? name : "Wheel speeds";

        protected override string GetHelpTextCore() => owner.Frame?.Spoken ?? "No readings.";

        protected override bool IsControlElementCore() => true;

        protected override bool IsContentElementCore() => true;
    }
}
