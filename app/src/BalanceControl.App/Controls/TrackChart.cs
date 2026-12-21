using System.Globalization;
using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using BalanceControl.Core.Recording;

namespace BalanceControl.App.Controls;

/// <summary>
/// A recorded run over its time, for the replay on the Robot page: both leans, each wheel in turns a second and, where the recording has it, the heading.
/// The line that moves is the moment the picture above shows, with that moment's numbers beside each trace. A click or a drag asks for another moment.
/// </summary>
public sealed class TrackChart : FrameworkElement
{
    /// <summary>What a lane reaches from its middle to its edge: the smallest of these that holds all of it.</summary>
    private static readonly double[] Ranges = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000];

    private static DependencyProperty Register<T>(string name, T value, bool still = true) => DependencyProperty.Register(
        name, typeof(T), typeof(TrackChart), new FrameworkPropertyMetadata(value, (d, _) => ((TrackChart)d).Changed(still)));

    public static readonly DependencyProperty TrackProperty = Register<RunTrack?>(nameof(Track), null);
    public static readonly DependencyProperty FromProperty = Register(nameof(From), 0.0);
    public static readonly DependencyProperty ToProperty = Register(nameof(To), 1.0);
    public static readonly DependencyProperty OriginProperty = Register(nameof(Origin), 0.0);
    public static readonly DependencyProperty MomentProperty = Register<TrackMoment?>(nameof(Moment), null, still: false);
    public static readonly DependencyProperty SeekCommandProperty = Register<ICommand?>(nameof(SeekCommand), null, still: false);
    public static readonly DependencyProperty RollProperty = Register<Brush>(nameof(Roll), Brushes.SteelBlue);
    public static readonly DependencyProperty PitchProperty = Register<Brush>(nameof(Pitch), Brushes.SlateBlue);
    public static readonly DependencyProperty YawProperty = Register<Brush>(nameof(Yaw), Brushes.Teal);
    public static readonly DependencyProperty InkProperty = Register<Brush>(nameof(Ink), Brushes.Black);
    public static readonly DependencyProperty SubtleProperty = Register<Brush>(nameof(Subtle), Brushes.Gray);
    public static readonly DependencyProperty GridProperty = Register<Brush>(nameof(Grid), Brushes.LightGray);
    public static readonly DependencyProperty NumbersProperty = Register(nameof(Numbers), new FontFamily("Segoe UI"));
    public static readonly DependencyProperty LabelFontSizeProperty = Register(nameof(LabelFontSize), 12.0);

    private readonly DrawingVisual _now = new();
    private IReadOnlyList<Lane> _lanes = [];
    private bool _dragging;

    public TrackChart() => AddVisualChild(_now);

    /// <summary>One trace. <see cref="Range"/>: from its middle to its edge.</summary>
    internal sealed record Lane(string Name, string Unit, IReadOnlyList<double> Values, double Times, Func<TrackMoment, double> Now, Func<TrackChart, Brush> Colour, bool Dashed, double Range);

    public RunTrack? Track { get => (RunTrack?)GetValue(TrackProperty); set => SetValue(TrackProperty, value); }

    /// <summary>The first second shown.</summary>
    public double From { get => (double)GetValue(FromProperty); set => SetValue(FromProperty, value); }

    public double To { get => (double)GetValue(ToProperty); set => SetValue(ToProperty, value); }

    /// <summary>The second that the scale calls 0: the start of a run.</summary>
    public double Origin { get => (double)GetValue(OriginProperty); set => SetValue(OriginProperty, value); }

    /// <summary>The moment the picture shows.</summary>
    public TrackMoment? Moment { get => (TrackMoment?)GetValue(MomentProperty); set => SetValue(MomentProperty, value); }

    /// <summary>Gets the second that was clicked or dragged to.</summary>
    public ICommand? SeekCommand { get => (ICommand?)GetValue(SeekCommandProperty); set => SetValue(SeekCommandProperty, value); }

    public Brush Roll { get => (Brush)GetValue(RollProperty); set => SetValue(RollProperty, value); }

    public Brush Pitch { get => (Brush)GetValue(PitchProperty); set => SetValue(PitchProperty, value); }

    public Brush Yaw { get => (Brush)GetValue(YawProperty); set => SetValue(YawProperty, value); }

    public Brush Ink { get => (Brush)GetValue(InkProperty); set => SetValue(InkProperty, value); }

    public Brush Subtle { get => (Brush)GetValue(SubtleProperty); set => SetValue(SubtleProperty, value); }

    public Brush Grid { get => (Brush)GetValue(GridProperty); set => SetValue(GridProperty, value); }

    /// <summary>The font of the read-outs.</summary>
    public FontFamily Numbers { get => (FontFamily)GetValue(NumbersProperty); set => SetValue(NumbersProperty, value); }

    public double LabelFontSize { get => (double)GetValue(LabelFontSizeProperty); set => SetValue(LabelFontSizeProperty, value); }

    internal IReadOnlyList<Lane> Lanes => _lanes;

    protected override int VisualChildrenCount => 1;

    private double Left => LabelFontSize * 9.5;

    private double Right => LabelFontSize * 7.5;

    private double PlotWidth => Math.Max(1, ActualWidth - Left - Right);

    private double Span => Math.Max(0.1, To - From);

    private double Bottom => ActualHeight - (LabelFontSize * 1.5);

    private bool HasRoom => ActualWidth >= 240 && ActualHeight >= 100;

    internal double X(double second) => Left + ((second - From) / Span * PlotWidth);

    internal double SecondAt(double x) => Math.Clamp(From + ((x - Left) / PlotWidth * Span), From, Math.Max(From, To));

    /// <summary>The lanes of a track; the range of each holds what it does between these two seconds.</summary>
    internal static IReadOnlyList<Lane> LanesOf(RunTrack track, double from, double to)
    {
        double RangeOf(IReadOnlyList<double> values, double times)
        {
            var most = 0.0;
            for (var i = 0; i < values.Count; i++)
            {
                if (track.T[i] >= from && track.T[i] <= to)
                {
                    most = Math.Max(most, Math.Abs(values[i] * times));
                }
            }

            var range = Array.Find(Ranges, r => r >= most);
            return range > 0 ? range : Ranges[^1];
        }

        // The two leans on one scale and the two reaction wheels on one: the eye compares them.
        var leans = Math.Max(RangeOf(track.Sideways, 1), RangeOf(track.FrontToBack, 1));
        var wheels = Math.Max(RangeOf(track.WheelA, RunTrack.ReactionTurnsPerUnit), RangeOf(track.WheelB, RunTrack.ReactionTurnsPerUnit));
        var lanes = new List<Lane>
        {
            new("Sideways", "°", track.Sideways, 1, m => m.Axes.Roll.Lean ?? 0, c => c.Roll, false, leans),
            new("Front to back", "°", track.FrontToBack, 1, m => m.Axes.Pitch.Lean ?? 0, c => c.Pitch, false, leans),
            new("Wheel A", "/s", track.WheelA, RunTrack.ReactionTurnsPerUnit, m => m.Rates.A, c => c.Roll, false, wheels),
            new("Wheel B", "/s", track.WheelB, RunTrack.ReactionTurnsPerUnit, m => m.Rates.B, c => c.Roll, true, wheels),
            new("Drive wheel", "/s", track.Drive, RunTrack.DriveTurnsPerUnit, m => m.Rates.Drive, c => c.Pitch, false, RangeOf(track.Drive, RunTrack.DriveTurnsPerUnit)),
        };
        if (track.Heading is { } heading)
        {
            lanes.Add(new("Heading", "°", heading, 1, m => m.Heading ?? 0, c => c.Yaw, false, RangeOf(heading, 1)));
        }

        return lanes;
    }

    protected override Visual GetVisualChild(int index) => _now;

    protected override AutomationPeer OnCreateAutomationPeer() => new ChartPeer(this);

    protected override void OnRenderSizeChanged(SizeChangedInfo sizeInfo)
    {
        base.OnRenderSizeChanged(sizeInfo);
        Changed(still: true);
    }

    private void Changed(bool still)
    {
        if (still)
        {
            _lanes = Track is null ? [] : LanesOf(Track, From, To);
            InvalidateVisual();
        }

        DrawNow();
    }

    protected override void OnRender(DrawingContext dc)
    {
        dc.DrawRectangle(Brushes.Transparent, null, new Rect(RenderSize)); // all of it takes the mouse
        if (Track is not { } track || _lanes.Count == 0 || !HasRoom)
        {
            return;
        }

        var step = RunTimeline.ScaleStep(Span, PlotWidth, LabelFontSize * 4.5);
        for (var second = Math.Ceiling((From - Origin) / step) * step; second <= To - Origin + 1e-6; second += step)
        {
            var x = X(second + Origin);
            dc.DrawLine(Line(Grid, 1), new Point(x, 0), new Point(x, Bottom));
            var label = Words(string.Create(CultureInfo.CurrentCulture, $"{second + 0.0:0} s"), Subtle);
            dc.DrawText(label, new Point(Math.Clamp(x - (label.Width / 2), Left, Math.Max(Left, Left + PlotWidth - label.Width)), Bottom + 2));
        }

        var height = Bottom / _lanes.Count;
        for (var i = 0; i < _lanes.Count; i++)
        {
            var (lane, middle) = (_lanes[i], (i + 0.5) * height);
            var brush = lane.Colour(this);
            dc.DrawLine(Line(Grid, 1), new Point(Left, middle), new Point(Left + PlotWidth, middle));
            if (i > 0)
            {
                dc.DrawLine(Line(Grid, 1), new Point(0, i * height), new Point(ActualWidth, i * height));
            }

            var name = Words(lane.Name, brush);
            var range = Words(string.Create(CultureInfo.CurrentCulture, $"±{lane.Range:0} {(lane.Unit == "°" ? "degrees" : "turns/s")}"), Subtle);
            var top = middle - ((name.Height + range.Height) / 2);
            dc.DrawText(name, new Point(0, top));
            dc.DrawText(range, new Point(0, top + name.Height));
            DrawTrace(dc, track, lane, brush, middle, (height / 2) - 2);
        }
    }

    private void DrawTrace(DrawingContext dc, RunTrack track, Lane lane, Brush brush, double middle, double half)
    {
        var columns = RunTimeline.Columns(track.T, lane.Values, From, To, Math.Max(1, (int)PlotWidth));
        if (columns.Count < 2)
        {
            return;
        }

        double Y(double v) => middle - (Math.Clamp(v * lane.Times / lane.Range, -1, 1) * half);
        var geometry = new StreamGeometry();
        using (var g = geometry.Open())
        {
            g.BeginFigure(new Point(Left + columns[0].Column, Y(columns[0].Low)), false, false);
            foreach (var (column, low, high) in columns)
            {
                g.LineTo(new Point(Left + column, Y(low)), true, true);
                if (high > low)
                {
                    g.LineTo(new Point(Left + column, Y(high)), true, true);
                }
            }
        }

        geometry.Freeze();
        var pen = new Pen(brush, 1.5) { LineJoin = PenLineJoin.Round, DashStyle = lane.Dashed ? DashStyles.Dash : DashStyles.Solid };
        pen.Freeze();
        dc.DrawGeometry(null, pen, geometry);
    }

    /// <summary>The line of the moment and its numbers: a layer of its own, so that sixty of them a second cost next to nothing.</summary>
    private void DrawNow()
    {
        using var dc = _now.RenderOpen();
        if (Moment is not { } moment || _lanes.Count == 0 || !HasRoom)
        {
            return;
        }

        var x = X(Math.Clamp(moment.T, From, Math.Max(From, To)));
        dc.DrawLine(Line(Ink, 2), new Point(x, 0), new Point(x, Bottom));
        dc.DrawEllipse(Ink, null, new Point(x, Bottom), 5, 5);
        var height = Bottom / _lanes.Count;
        for (var i = 0; i < _lanes.Count; i++)
        {
            var value = _lanes[i].Now(moment);
            var text = Words(Signed(value) + (_lanes[i].Unit == "°" ? "°" : " /s"), Ink, Numbers, LabelFontSize * 1.25);
            dc.DrawText(text, new Point(ActualWidth - text.Width, ((i + 0.5) * height) - (text.Height / 2)));
        }
    }

    private static string Signed(double value)
    {
        var text = Math.Abs(value).ToString("0.0", CultureInfo.CurrentCulture);
        return value <= -0.05 ? "−" + text : value >= 0.05 ? "+" + text : text;
    }

    private FormattedText Words(string text, Brush brush, FontFamily? font = null, double size = 0) => new(
        text, CultureInfo.CurrentUICulture, FlowDirection.LeftToRight,
        new Typeface(font ?? TextBlock.GetFontFamily(this), FontStyles.Normal, FontWeights.Normal, FontStretches.Normal),
        size > 0 ? size : LabelFontSize, brush, VisualTreeHelper.GetDpi(this).PixelsPerDip);

    private static Pen Line(Brush brush, double width)
    {
        var pen = new Pen(brush, width);
        pen.Freeze();
        return pen;
    }

    protected override void OnMouseLeftButtonDown(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonDown(e);
        if (SeekCommand is not null && Track is not null && e.GetPosition(this).X >= Left)
        {
            _dragging = CaptureMouse();
            SeekCommand.Execute(SecondAt(e.GetPosition(this).X));
            e.Handled = true;
        }
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (_dragging)
        {
            SeekCommand?.Execute(SecondAt(e.GetPosition(this).X)); // the picture follows the hand
        }
    }

    protected override void OnMouseLeftButtonUp(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonUp(e);
        ReleaseMouseCapture();
    }

    protected override void OnLostMouseCapture(MouseEventArgs e)
    {
        base.OnLostMouseCapture(e);
        _dragging = false;
    }

    /// <summary>What the chart says, in words.</summary>
    internal string Spoken()
    {
        if (Moment is not { } moment || _lanes.Count == 0)
        {
            return "Nothing to show.";
        }

        var values = _lanes.Select(l => $"{l.Name.ToLowerInvariant()} {Signed(l.Now(moment))} {(l.Unit == "°" ? "degrees" : "turns a second")}");
        return string.Create(CultureInfo.CurrentCulture, $"At {moment.T - Origin:0.0} seconds: {string.Join(", ", values)}.");
    }

    private sealed class ChartPeer(TrackChart owner) : FrameworkElementAutomationPeer(owner)
    {
        protected override AutomationControlType GetAutomationControlTypeCore() => AutomationControlType.Image;

        protected override string GetClassNameCore() => nameof(TrackChart);

        protected override bool IsControlElementCore() => true;

        protected override string GetHelpTextCore() => owner.Spoken();
    }
}
