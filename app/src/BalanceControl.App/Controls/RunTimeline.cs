using System.Globalization;
using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using BalanceControl.Core.Recording;

namespace BalanceControl.App.Controls;

/// <summary>
/// A recording as it went: three thin traces in the colours of their axes, the moments that matter as marks with words,
/// and, while it is played, a handle to drag. It only asks for another moment of the recording; it cannot send.
/// </summary>
public sealed class RunTimeline : FrameworkElement
{
    /// <summary>A lean this large reaches the edge of its lane; a larger one stays there.</summary>
    internal const double LeanRange = 10;

    internal const double WheelRange = 100;
    private const double MarkGap = 4;

    private static DependencyProperty Register<T>(string name, T value) => DependencyProperty.Register(
        name, typeof(T), typeof(RunTimeline), new FrameworkPropertyMetadata(value, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty TimelineProperty = Register<RecordingTimeline?>(nameof(Timeline), null);
    public static readonly DependencyProperty FromProperty = Register(nameof(From), 0.0);
    public static readonly DependencyProperty ToProperty = Register(nameof(To), 1.0);
    public static readonly DependencyProperty OriginProperty = Register(nameof(Origin), 0.0);
    public static readonly DependencyProperty PositionProperty = Register(nameof(Position), double.NaN);
    public static readonly DependencyProperty SeekCommandProperty = Register<ICommand?>(nameof(SeekCommand), null);
    public static readonly DependencyProperty RollProperty = Register<Brush>(nameof(Roll), Brushes.SteelBlue);
    public static readonly DependencyProperty PitchProperty = Register<Brush>(nameof(Pitch), Brushes.SlateBlue);
    public static readonly DependencyProperty InkProperty = Register<Brush>(nameof(Ink), Brushes.Black);
    public static readonly DependencyProperty SubtleProperty = Register<Brush>(nameof(Subtle), Brushes.Gray);
    public static readonly DependencyProperty GridProperty = Register<Brush>(nameof(Grid), Brushes.LightGray);
    public static readonly DependencyProperty WarningProperty = Register<Brush>(nameof(Warning), Brushes.DarkOrange);
    public static readonly DependencyProperty LabelFontSizeProperty = Register(nameof(LabelFontSize), 12.0);

    private double? _dragged;

    public RecordingTimeline? Timeline { get => (RecordingTimeline?)GetValue(TimelineProperty); set => SetValue(TimelineProperty, value); }

    /// <summary>The first second shown.</summary>
    public double From { get => (double)GetValue(FromProperty); set => SetValue(FromProperty, value); }

    public double To { get => (double)GetValue(ToProperty); set => SetValue(ToProperty, value); }

    /// <summary>The second that the scale calls 0: the start of a run.</summary>
    public double Origin { get => (double)GetValue(OriginProperty); set => SetValue(OriginProperty, value); }

    /// <summary>Where the replay is; not a number: no handle.</summary>
    public double Position { get => (double)GetValue(PositionProperty); set => SetValue(PositionProperty, value); }

    /// <summary>Gets the second the handle was let go at.</summary>
    public ICommand? SeekCommand { get => (ICommand?)GetValue(SeekCommandProperty); set => SetValue(SeekCommandProperty, value); }

    public Brush Roll { get => (Brush)GetValue(RollProperty); set => SetValue(RollProperty, value); }

    public Brush Pitch { get => (Brush)GetValue(PitchProperty); set => SetValue(PitchProperty, value); }

    public Brush Ink { get => (Brush)GetValue(InkProperty); set => SetValue(InkProperty, value); }

    public Brush Subtle { get => (Brush)GetValue(SubtleProperty); set => SetValue(SubtleProperty, value); }

    public Brush Grid { get => (Brush)GetValue(GridProperty); set => SetValue(GridProperty, value); }

    public Brush Warning { get => (Brush)GetValue(WarningProperty); set => SetValue(WarningProperty, value); }

    public double LabelFontSize { get => (double)GetValue(LabelFontSizeProperty); set => SetValue(LabelFontSizeProperty, value); }

    private double LabelWidth => LabelFontSize * 8.5;

    private double PlotWidth => Math.Max(1, ActualWidth - LabelWidth);

    private double Span => Math.Max(0.1, To - From);

    internal double X(double second) => LabelWidth + ((second - From) / Span * PlotWidth);

    internal double SecondAt(double x) => Math.Clamp(From + ((x - LabelWidth) / PlotWidth * Span), From, Math.Max(From, To));

    /// <summary>A step of the scale that leaves room for its numbers: 1, 2, 5, 10, 20, 30, 60 … seconds.</summary>
    internal static double ScaleStep(double span, double width, double room)
    {
        foreach (var step in new double[] { 1, 2, 5, 10, 20, 30, 60, 120, 300, 600, 1200, 1800, 3600 })
        {
            if (step / span * width >= room)
            {
                return step;
            }
        }

        return 7200;
    }

    /// <summary>For each column of the picture the lowest and highest value in it: a long recording has more lines than columns.</summary>
    internal static List<(int Column, double Low, double High)> Columns(IReadOnlyList<double> t, IReadOnlyList<double> values, double from, double to, int width)
    {
        var columns = new List<(int Column, double Low, double High)>();
        for (var i = 0; i < Math.Min(t.Count, values.Count); i++)
        {
            if (t[i] < from || t[i] > to)
            {
                continue;
            }

            var at = (int)((t[i] - from) / (to - from) * width);
            if (columns.Count > 0 && columns[^1].Column == at)
            {
                var last = columns[^1];
                columns[^1] = (at, Math.Min(last.Low, values[i]), Math.Max(last.High, values[i]));
            }
            else
            {
                columns.Add((at, values[i], values[i]));
            }
        }

        return columns;
    }

    protected override AutomationPeer OnCreateAutomationPeer() => new TimelinePeer(this);

    protected override void OnRender(DrawingContext dc)
    {
        if (ActualWidth < 120 || ActualHeight < 60)
        {
            return;
        }

        dc.DrawRectangle(Brushes.Transparent, null, new Rect(RenderSize)); // all of it takes the mouse
        if (Timeline is not { } line)
        {
            return;
        }

        var row = LabelFontSize * 1.5;
        var top = row; // the marks' words
        var bottom = ActualHeight - row; // the scale
        var lanes = new (string Name, IReadOnlyList<double> Values, Brush Brush, double Range)[]
        {
            ("Sideways", line.Sideways, Roll, LeanRange),
            ("Front to back", line.FrontToBack, Pitch, LeanRange),
            ("Wheels A − B", line.Wheels, Ink, WheelRange),
        };
        var height = (bottom - top) / lanes.Length;
        DrawScale(dc, top, bottom);
        dc.PushClip(new RectangleGeometry(new Rect(LabelWidth, 0, PlotWidth, ActualHeight)));
        for (var i = 0; i < lanes.Length; i++)
        {
            DrawTrace(dc, line.T, lanes[i].Values, lanes[i].Brush, lanes[i].Range, top + (i * height), height);
        }

        DrawMarks(dc, line, top, bottom);
        if (!double.IsNaN(_dragged ?? Position))
        {
            var x = X(_dragged ?? Position);
            dc.DrawLine(Line(Ink, 2), new Point(x, top), new Point(x, bottom));
            dc.DrawEllipse(Ink, null, new Point(x, bottom), 5, 5);
        }

        dc.Pop();
        for (var i = 0; i < lanes.Length; i++)
        {
            var name = Words(lanes[i].Name, lanes[i].Values.Count > 0 ? lanes[i].Brush : Subtle);
            dc.DrawText(name, new Point(0, top + ((i + 0.5) * height) - (name.Height / 2)));
        }
    }

    private void DrawScale(DrawingContext dc, double top, double bottom)
    {
        var step = ScaleStep(Span, PlotWidth, LabelFontSize * 4.5);
        for (var second = Math.Ceiling((From - Origin) / step) * step; second <= To - Origin + 1e-6; second += step)
        {
            var x = X(second + Origin);
            dc.DrawLine(Line(Grid, 1), new Point(x, top), new Point(x, bottom));
            var label = Words(Span > 120 ? Clock(second) : string.Create(CultureInfo.CurrentCulture, $"{second:0} s"), Subtle);
            dc.DrawText(label, new Point(Math.Clamp(x - (label.Width / 2), LabelWidth, Math.Max(LabelWidth, ActualWidth - label.Width)), bottom + 2));
        }
    }

    private static string Clock(double seconds) =>
        string.Create(CultureInfo.InvariantCulture, $"{(seconds < 0 ? "−" : string.Empty)}{(int)Math.Abs(seconds) / 60}:{(int)Math.Abs(seconds) % 60:00}");

    private void DrawTrace(DrawingContext dc, IReadOnlyList<double> t, IReadOnlyList<double> values, Brush brush, double range, double top, double height)
    {
        var middle = top + (height / 2);
        dc.DrawLine(Line(Grid, 1), new Point(LabelWidth, middle), new Point(ActualWidth, middle));
        var columns = Columns(t, values, From, To, (int)PlotWidth);
        if (columns.Count < 2)
        {
            return;
        }

        double Y(double v) => middle - (Math.Clamp(v / range, -1, 1) * ((height / 2) - 2));
        var geometry = new StreamGeometry();
        using (var g = geometry.Open())
        {
            g.BeginFigure(new Point(LabelWidth + columns[0].Column, Y(columns[0].Low)), false, false);
            foreach (var (column, low, high) in columns)
            {
                g.LineTo(new Point(LabelWidth + column, Y(low)), true, true);
                if (high > low)
                {
                    g.LineTo(new Point(LabelWidth + column, Y(high)), true, true);
                }
            }
        }

        geometry.Freeze();
        dc.DrawGeometry(null, Line(brush, 1.5), geometry);
    }

    private void DrawMarks(DrawingContext dc, RecordingTimeline line, double top, double bottom)
    {
        var free = LabelWidth;
        foreach (var mark in line.Marks.Where(m => m.T >= From && m.T <= To))
        {
            var brush = mark.Kind == TimelineMarkKind.Warning ? Warning : Ink;
            var x = X(mark.T);
            var pen = new Pen(brush, mark.Kind is TimelineMarkKind.Start or TimelineMarkKind.Stop ? 1.5 : 1);
            if (mark.Kind is TimelineMarkKind.Armed or TimelineMarkKind.Warning)
            {
                pen.DashStyle = DashStyles.Dash;
            }

            pen.Freeze();
            dc.DrawLine(pen, new Point(x, top), new Point(x, bottom));
            if (x < free || ActualWidth - x < LabelFontSize * 3)
            {
                continue; // no room for its words: the mark stays, and the spoken text names it
            }

            var words = Words(mark.Text, brush);
            words.MaxLineCount = 1;
            words.MaxTextWidth = Math.Min(LabelFontSize * 22, ActualWidth - x);
            words.Trimming = TextTrimming.CharacterEllipsis;
            dc.DrawText(words, new Point(x, 0));
            free = x + words.Width + MarkGap;
        }
    }

    private FormattedText Words(string text, Brush brush) => new(
        text, CultureInfo.CurrentUICulture, FlowDirection.LeftToRight,
        new Typeface(TextBlock.GetFontFamily(this), FontStyles.Normal, FontWeights.Normal, FontStretches.Normal),
        LabelFontSize, brush, VisualTreeHelper.GetDpi(this).PixelsPerDip);

    private static Pen Line(Brush brush, double width)
    {
        var pen = new Pen(brush, width) { LineJoin = PenLineJoin.Round };
        pen.Freeze();
        return pen;
    }

    protected override void OnMouseLeftButtonDown(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonDown(e);
        if (SeekCommand is not null && e.GetPosition(this).X >= LabelWidth)
        {
            CaptureMouse();
            Drag(e.GetPosition(this).X);
            e.Handled = true;
        }
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (_dragged is not null)
        {
            Drag(e.GetPosition(this).X);
        }
    }

    protected override void OnMouseLeftButtonUp(MouseButtonEventArgs e)
    {
        base.OnMouseLeftButtonUp(e);
        if (_dragged is { } second)
        {
            ReleaseMouseCapture();
            SeekCommand?.Execute(second); // only now: the replay jumps once, not with every step of the mouse
        }
    }

    protected override void OnLostMouseCapture(MouseEventArgs e)
    {
        base.OnLostMouseCapture(e);
        _dragged = null;
        InvalidateVisual();
    }

    private void Drag(double x)
    {
        _dragged = SecondAt(x);
        InvalidateVisual();
    }

    private sealed class TimelinePeer(RunTimeline owner) : FrameworkElementAutomationPeer(owner)
    {
        protected override AutomationControlType GetAutomationControlTypeCore() => AutomationControlType.Image;

        protected override string GetClassNameCore() => nameof(RunTimeline);

        protected override bool IsControlElementCore() => true;

        protected override string GetHelpTextCore() => owner.Timeline?.Spoken ?? "Nothing to show.";
    }
}
