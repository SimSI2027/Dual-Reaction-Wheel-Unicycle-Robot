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

    public IReadOnlyList<double>? Values { get => (IReadOnlyList<double>?)GetValue(ValuesProperty); set => SetValue(ValuesProperty, value); }

    public Brush Stroke { get => (Brush)GetValue(StrokeProperty); set => SetValue(StrokeProperty, value); }

    public Brush Baseline { get => (Brush)GetValue(BaselineProperty); set => SetValue(BaselineProperty, value); }

    public double MinimumSpan { get => (double)GetValue(MinimumSpanProperty); set => SetValue(MinimumSpanProperty, value); }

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

        var min = double.MaxValue;
        var max = double.MinValue;
        foreach (var v in values)
        {
            min = Math.Min(min, v);
            max = Math.Max(max, v);
        }

        if (max - min < MinimumSpan)
        {
            var mid = (max + min) / 2;
            min = mid - (MinimumSpan / 2);
            max = mid + (MinimumSpan / 2);
        }

        var pad = 2.0;
        double Y(double v) => pad + ((max - v) / (max - min) * (height - (2 * pad)));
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
