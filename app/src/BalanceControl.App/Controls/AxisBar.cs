using System.Windows;
using System.Windows.Media;

namespace BalanceControl.App.Controls;

/// <summary>
/// A bar that starts in the middle: a value to one side or the other of nothing, up to <see cref="Full"/>.
/// The middle has a tick, so that "nothing" is seen and not guessed; a value beyond the scale fills its half.
/// It is a picture of the number beside it and has no name of its own for a screen reader.
/// </summary>
public sealed class AxisBar : FrameworkElement
{
    public static readonly DependencyProperty ValueProperty = DependencyProperty.Register(
        nameof(Value), typeof(double?), typeof(AxisBar), new FrameworkPropertyMetadata(null, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty FullProperty = DependencyProperty.Register(
        nameof(Full), typeof(double), typeof(AxisBar), new FrameworkPropertyMetadata(1.0, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty MarkProperty = DependencyProperty.Register(
        nameof(Mark), typeof(double), typeof(AxisBar), new FrameworkPropertyMetadata(0.0, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty FillProperty = DependencyProperty.Register(
        nameof(Fill), typeof(Brush), typeof(AxisBar), new FrameworkPropertyMetadata(Brushes.Gray, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty TrackProperty = DependencyProperty.Register(
        nameof(Track), typeof(Brush), typeof(AxisBar), new FrameworkPropertyMetadata(Brushes.LightGray, FrameworkPropertyMetadataOptions.AffectsRender));

    public double? Value { get => (double?)GetValue(ValueProperty); set => SetValue(ValueProperty, value); }

    /// <summary>The value at which a half is full.</summary>
    public double Full { get => (double)GetValue(FullProperty); set => SetValue(FullProperty, value); }

    /// <summary>A limit on both sides, drawn as a thin line; 0: none.</summary>
    public double Mark { get => (double)GetValue(MarkProperty); set => SetValue(MarkProperty, value); }

    public Brush Fill { get => (Brush)GetValue(FillProperty); set => SetValue(FillProperty, value); }

    public Brush Track { get => (Brush)GetValue(TrackProperty); set => SetValue(TrackProperty, value); }

    /// <summary>The filled part as a share of one half, -1 to 1.</summary>
    internal static double Share(double? value, double full) =>
        value is { } v && full > 0 && !double.IsNaN(v) ? Math.Clamp(v / full, -1, 1) : 0;

    protected override void OnRender(DrawingContext dc)
    {
        var (width, height) = (RenderSize.Width, RenderSize.Height);
        if (width < 8 || height < 2)
        {
            return;
        }

        var radius = height / 2;
        dc.DrawRoundedRectangle(Track, null, new Rect(0, 0, width, height), radius, radius);
        var (middle, share) = (width / 2, Share(Value, Full));
        var reach = Math.Abs(share) * middle;
        if (reach >= 1)
        {
            dc.DrawRoundedRectangle(Fill, null, new Rect(share < 0 ? middle - reach : middle, 0, reach, height), radius, radius);
        }

        var mark = Share(Mark, Full) * middle;
        if (mark > 0)
        {
            dc.DrawRectangle(Fill, null, new Rect(middle - mark - 0.5, -2, 1, height + 4));
            dc.DrawRectangle(Fill, null, new Rect(middle + mark - 0.5, -2, 1, height + 4));
        }

        // The tick at nothing, a little taller than the bar.
        dc.DrawRectangle(Fill, null, new Rect(middle - 1, -2, 2, height + 4));
    }
}
