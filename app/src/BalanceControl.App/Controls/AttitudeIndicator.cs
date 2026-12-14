using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Media;

namespace BalanceControl.App.Controls;

/// <summary>
/// The lean seen from behind the robot. The horizon stays level and the robot symbol leans (roll
/// minus <see cref="Vertical"/>), so lying on its side looks like lying on its side. The top scale shows the upright
/// band (green) and the held range (amber) from the device profile; the pointer on the rim marks
/// the current lean on that scale.
/// </summary>
public sealed class AttitudeIndicator : FrameworkElement
{
    public static readonly DependencyProperty RollProperty = Register(nameof(Roll), typeof(double?), null);
    public static readonly DependencyProperty VerticalProperty = Register(nameof(Vertical), typeof(double), 90.0);
    public static readonly DependencyProperty UprightMinProperty = Register(nameof(UprightMin), typeof(double), 78.0);
    public static readonly DependencyProperty UprightMaxProperty = Register(nameof(UprightMax), typeof(double), 98.0);
    public static readonly DependencyProperty HeldMinProperty = Register(nameof(HeldMin), typeof(double), 50.0);
    public static readonly DependencyProperty HeldMaxProperty = Register(nameof(HeldMax), typeof(double), 130.0);
    public static readonly DependencyProperty SkyProperty = Register(nameof(Sky), typeof(Brush), Brushes.LightSkyBlue);
    public static readonly DependencyProperty GroundProperty = Register(nameof(Ground), typeof(Brush), Brushes.Tan);
    public static readonly DependencyProperty HorizonProperty = Register(nameof(Horizon), typeof(Brush), Brushes.Gray);
    public static readonly DependencyProperty SymbolProperty = Register(nameof(Symbol), typeof(Brush), Brushes.RoyalBlue);
    public static readonly DependencyProperty BandProperty = Register(nameof(Band), typeof(Brush), Brushes.Green);
    public static readonly DependencyProperty HeldProperty = Register(nameof(Held), typeof(Brush), Brushes.Orange);
    public static readonly DependencyProperty TickProperty = Register(nameof(Tick), typeof(Brush), Brushes.Gray);
    public static readonly DependencyProperty RimProperty = Register(nameof(Rim), typeof(Brush), Brushes.LightGray);

    private static readonly double[] Ticks = [-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60];

    public double? Roll { get => (double?)GetValue(RollProperty); set => SetValue(RollProperty, value); }

    /// <summary>The reading when the robot stands straight.</summary>
    public double Vertical { get => (double)GetValue(VerticalProperty); set => SetValue(VerticalProperty, value); }

    public double UprightMin { get => (double)GetValue(UprightMinProperty); set => SetValue(UprightMinProperty, value); }

    public double UprightMax { get => (double)GetValue(UprightMaxProperty); set => SetValue(UprightMaxProperty, value); }

    public double HeldMin { get => (double)GetValue(HeldMinProperty); set => SetValue(HeldMinProperty, value); }

    public double HeldMax { get => (double)GetValue(HeldMaxProperty); set => SetValue(HeldMaxProperty, value); }

    public Brush Sky { get => (Brush)GetValue(SkyProperty); set => SetValue(SkyProperty, value); }

    public Brush Ground { get => (Brush)GetValue(GroundProperty); set => SetValue(GroundProperty, value); }

    public Brush Horizon { get => (Brush)GetValue(HorizonProperty); set => SetValue(HorizonProperty, value); }

    public Brush Symbol { get => (Brush)GetValue(SymbolProperty); set => SetValue(SymbolProperty, value); }

    public Brush Band { get => (Brush)GetValue(BandProperty); set => SetValue(BandProperty, value); }

    public Brush Held { get => (Brush)GetValue(HeldProperty); set => SetValue(HeldProperty, value); }

    public Brush Tick { get => (Brush)GetValue(TickProperty); set => SetValue(TickProperty, value); }

    public Brush Rim { get => (Brush)GetValue(RimProperty); set => SetValue(RimProperty, value); }

    protected override AutomationPeer OnCreateAutomationPeer() => new FrameworkElementAutomationPeer(this);

    protected override Size MeasureOverride(Size availableSize)
    {
        var side = Math.Min(
            double.IsInfinity(availableSize.Width) ? 200 : availableSize.Width,
            double.IsInfinity(availableSize.Height) ? 200 : availableSize.Height);
        return new Size(side, side);
    }

    private const double NoDataOpacity = 0.35;

    protected override void OnRender(DrawingContext dc)
    {
        var size = Math.Min(ActualWidth, ActualHeight);
        if (size <= 0)
        {
            return;
        }

        var center = new Point(ActualWidth / 2, ActualHeight / 2);
        var radius = (size / 2) - 2;
        var face = radius * 0.78;
        var lean = Roll is { } roll ? roll - Vertical : 0.0;

        // Face: sky above a level horizon. The world stays still; the symbol leans, as the robot does.
        dc.PushClip(new EllipseGeometry(center, face, face));
        dc.DrawRectangle(Sky, null, new Rect(center.X - face, center.Y - face, face * 2, face * 1.55));
        dc.DrawRectangle(Ground, null, new Rect(center.X - face, center.Y + (face * 0.55), face * 2, face * 0.45));
        var horizonPen = Freeze(new Pen(Horizon, 1.5));
        dc.DrawLine(horizonPen, new Point(center.X - face, center.Y + (face * 0.55)), new Point(center.X + face, center.Y + (face * 0.55)));
        dc.Pop();
        dc.DrawEllipse(null, Freeze(new Pen(Rim, 1)), center, face, face);

        // Fixed scale: held range, upright band, ticks. Angles are leans (0 = vertical).
        var scaleRadius = radius * 0.89;
        DrawArc(dc, center, scaleRadius, HeldMin - Vertical, HeldMax - Vertical, Freeze(new Pen(Held, radius * 0.07) { StartLineCap = PenLineCap.Flat, EndLineCap = PenLineCap.Flat }));
        DrawArc(dc, center, scaleRadius, UprightMin - Vertical, UprightMax - Vertical, Freeze(new Pen(Band, radius * 0.07) { StartLineCap = PenLineCap.Flat, EndLineCap = PenLineCap.Flat }));
        var tickPen = Freeze(new Pen(Tick, 1.2));
        var dpi = VisualTreeHelper.GetDpi(this).PixelsPerDip;
        foreach (var t in Ticks)
        {
            var major = t is 0 or 30 or -30 or 60 or -60;
            var inner = radius * (major ? 0.80 : 0.83);
            dc.DrawLine(tickPen, Polar(center, inner, t), Polar(center, radius * 0.85, t));
            if (t is 0 or 30 or -30)
            {
                var label = new FormattedText(
                    Math.Abs(t).ToString("0", System.Globalization.CultureInfo.CurrentCulture) + "°",
                    System.Globalization.CultureInfo.CurrentCulture,
                    FlowDirection.LeftToRight,
                    LabelFace,
                    Math.Max(9, radius * 0.1),
                    Tick,
                    dpi);
                var at = Polar(center, radius * 0.68, t);
                dc.DrawText(label, new Point(at.X - (label.Width / 2), at.Y - (label.Height / 2)));
            }
        }

        // The robot seen from behind, turned by its lean about the point where it touches the ground:
        // contact point, wheel, frame and reaction wheel. Its tip is the pointer on the scale.
        // Faded with no data; the readout under the dial says why.
        if (Roll is null)
        {
            dc.PushOpacity(NoDataOpacity);
        }

        var foot = new Point(center.X, center.Y + (face * 0.55));
        var shown = Math.Clamp(lean, -MaxDrawnLean, MaxDrawnLean);
        dc.PushTransform(new RotateTransform(shown, foot.X, foot.Y));
        var symbolPen = Freeze(new Pen(Symbol, Math.Max(2, radius * 0.05)) { StartLineCap = PenLineCap.Round, EndLineCap = PenLineCap.Round });
        var top = new Point(foot.X, foot.Y - (face * 0.78));
        dc.DrawLine(symbolPen, foot, top);
        dc.DrawLine(symbolPen, new Point(top.X - (face * 0.2), top.Y), new Point(top.X + (face * 0.2), top.Y));
        dc.DrawEllipse(null, symbolPen, new Point(foot.X, foot.Y - (face * 0.42)), face * 0.15, face * 0.15);
        dc.DrawEllipse(Symbol, null, foot, radius * 0.04, radius * 0.04);
        dc.Pop();
        if (Roll is null)
        {
            dc.Pop();
        }

        // Pointer on the scale at the true lean (also when the symbol is drawn at its limit).
        if (Roll is not null)
        {
            var tip = Polar(center, radius * 0.86, lean);
            var left = Polar(center, radius * 0.97, lean - 4);
            var right = Polar(center, radius * 0.97, lean + 4);
            var pointer = new StreamGeometry();
            using (var g = pointer.Open())
            {
                g.BeginFigure(tip, true, true);
                g.LineTo(left, true, false);
                g.LineTo(right, true, false);
            }

            pointer.Freeze();
            dc.DrawGeometry(Symbol, null, pointer);
        }
    }

    /// <summary>Lying flat is about 108° from vertical; the symbol is drawn no further than this.</summary>
    private const double MaxDrawnLean = 112;

    private static readonly Typeface LabelFace = new("Segoe UI Variable Small, Segoe UI");

    private static DependencyProperty Register(string name, Type type, object? defaultValue) =>
        DependencyProperty.Register(name, type, typeof(AttitudeIndicator), new FrameworkPropertyMetadata(defaultValue, FrameworkPropertyMetadataOptions.AffectsRender));

    private static Pen Freeze(Pen pen)
    {
        pen.Freeze();
        return pen;
    }

    /// <summary>A point at <paramref name="degrees"/> from straight up, clockwise.</summary>
    private static Point Polar(Point center, double radius, double degrees)
    {
        var rad = degrees * Math.PI / 180.0;
        return new Point(center.X + (radius * Math.Sin(rad)), center.Y - (radius * Math.Cos(rad)));
    }

    private static void DrawArc(DrawingContext dc, Point center, double radius, double from, double to, Pen pen)
    {
        if (to <= from)
        {
            return;
        }

        var geometry = new StreamGeometry();
        using (var g = geometry.Open())
        {
            g.BeginFigure(Polar(center, radius, from), false, false);
            g.ArcTo(Polar(center, radius, to), new Size(radius, radius), 0, to - from > 180, SweepDirection.Clockwise, true, false);
        }

        geometry.Freeze();
        dc.DrawGeometry(null, pen, geometry);
    }
}
