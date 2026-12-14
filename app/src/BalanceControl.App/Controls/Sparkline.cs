using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Media;

namespace BalanceControl.App.Controls;

/// <summary>A light-weight line of recent values (cards). Full charts use ScottPlot.</summary>
public sealed class Sparkline : FrameworkElement
{
    public static readonly DependencyProperty ValuesProperty = DependencyProperty.Register(
        nameof(Values), typeof(IReadOnlyList<double>), typeof(Sparkline), new FrameworkPropertyMetadata(null, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty StrokeProperty = DependencyProperty.Register(
        nameof(Stroke), typeof(Brush), typeof(Sparkline), new FrameworkPropertyMetadata(Brushes.SteelBlue, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty BaselineProperty = DependencyProperty.Register(
        nameof(Baseline), typeof(Brush), typeof(Sparkline), new FrameworkPropertyMetadata(Brushes.LightGray, FrameworkPropertyMetadataOptions.AffectsRender));

    /// <summary>Smallest range shown, so a flat signal does not fill the height with noise.</summary>
    public static readonly DependencyProperty MinimumSpanProperty = DependencyProperty.Register(
        nameof(MinimumSpan), typeof(double), typeof(Sparkline), new FrameworkPropertyMetadata(10.0, FrameworkPropertyMetadataOptions.AffectsRender));

    /// <summary>Half the height in the values' units, around zero; 0 fits the range to the values.</summary>
    public static readonly DependencyProperty RangeProperty = DependencyProperty.Register(
        nameof(Range), typeof(double), typeof(Sparkline), new FrameworkPropertyMetadata(0.0, FrameworkPropertyMetadataOptions.AffectsRender));

    /// <summary>A limit drawn as a dashed line on both sides of zero; 0 for none.</summary>
    public static readonly DependencyProperty LimitProperty = DependencyProperty.Register(
        nameof(Limit), typeof(double), typeof(Sparkline), new FrameworkPropertyMetadata(0.0, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty LimitStrokeProperty = DependencyProperty.Register(
        nameof(LimitStroke), typeof(Brush), typeof(Sparkline), new FrameworkPropertyMetadata(Brushes.IndianRed, FrameworkPropertyMetadataOptions.AffectsRender));

    public IReadOnlyList<double>? Values { get => (IReadOnlyList<double>?)GetValue(ValuesProperty); set => SetValue(ValuesProperty, value); }

    public Brush Stroke { get => (Brush)GetValue(StrokeProperty); set => SetValue(StrokeProperty, value); }

    public Brush Baseline { get => (Brush)GetValue(BaselineProperty); set => SetValue(BaselineProperty, value); }

    public double MinimumSpan { get => (double)GetValue(MinimumSpanProperty); set => SetValue(MinimumSpanProperty, value); }

    public double Range { get => (double)GetValue(RangeProperty); set => SetValue(RangeProperty, value); }

    public double Limit { get => (double)GetValue(LimitProperty); set => SetValue(LimitProperty, value); }

    public Brush LimitStroke { get => (Brush)GetValue(LimitStrokeProperty); set => SetValue(LimitStrokeProperty, value); }

    /// <summary>The lowest and highest value the height stands for.</summary>
    internal static (double Min, double Max) Span(IReadOnlyList<double> values, double minimumSpan, double range)
    {
        if (range > 0)
        {
            return (-range, range);
        }

        var min = double.MaxValue;
        var max = double.MinValue;
        foreach (var v in values)
        {
            min = Math.Min(min, v);
            max = Math.Max(max, v);
        }

        if (max - min < minimumSpan)
        {
            var mid = (max + min) / 2;
            min = mid - (minimumSpan / 2);
            max = mid + (minimumSpan / 2);
        }

        return (min, max);
    }

    protected override AutomationPeer OnCreateAutomationPeer() => new FrameworkElementAutomationPeer(this);

    protected override void OnRender(DrawingContext dc)
    {
        var width = ActualWidth;
        var height = ActualHeight;
        dc.DrawRectangle(Brushes.Transparent, null, new Rect(0, 0, width, height));
        var values = Values;
        if (values is null || values.Count < 2 || width <= 0 || height <= 0)
        {
            var empty = new Pen(Baseline, 1) { DashStyle = DashStyles.Dash };
            empty.Freeze();
            dc.DrawLine(empty, new Point(0, height / 2), new Point(width, height / 2));
            return;
        }

        var (min, max) = Span(values, MinimumSpan, Range);
        var pad = 2.0;
        double Y(double v) => pad + ((max - Math.Clamp(v, min, max)) / (max - min) * (height - (2 * pad)));
        if (Limit > 0 && Limit < max && -Limit > min)
        {
            // Dashed, so it is told from the zero line without its colour.
            var limit = new Pen(LimitStroke, 1) { DashStyle = DashStyles.Dash };
            limit.Freeze();
            dc.DrawLine(limit, new Point(0, Y(Limit)), new Point(width, Y(Limit)));
            dc.DrawLine(limit, new Point(0, Y(-Limit)), new Point(width, Y(-Limit)));
        }

        if (min < 0 && max > 0)
        {
            var zero = new Pen(Baseline, 1);
            zero.Freeze();
            dc.DrawLine(zero, new Point(0, Y(0)), new Point(width, Y(0)));
        }

        var geometry = new StreamGeometry();
        using (var g = geometry.Open())
        {
            var step = width / (values.Count - 1);
            g.BeginFigure(new Point(0, Y(values[0])), false, false);
            for (var i = 1; i < values.Count; i++)
            {
                g.LineTo(new Point(i * step, Y(values[i])), true, true);
            }
        }

        geometry.Freeze();
        var pen = new Pen(Stroke, 1.5) { LineJoin = PenLineJoin.Round };
        pen.Freeze();
        dc.DrawGeometry(null, pen, geometry);
    }
}
