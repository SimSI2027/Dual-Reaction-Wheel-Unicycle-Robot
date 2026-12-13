using System.Windows;
using System.Windows.Media;

namespace BalanceControl.App.Controls;

/// <summary>
/// The picture of a robot type: a line drawing from Icons.xaml, looked up by the device profile's
/// id ("Icon.Device.&lt;id&gt;"), with a general robot for profiles that bring no drawing. Decorative:
/// the name next to it says what it is.
/// </summary>
public sealed class DeviceIcon : FrameworkElement
{
    public static readonly DependencyProperty ProfileIdProperty = DependencyProperty.Register(
        nameof(ProfileId), typeof(string), typeof(DeviceIcon), new FrameworkPropertyMetadata(null, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty StrokeProperty = DependencyProperty.Register(
        nameof(Stroke), typeof(Brush), typeof(DeviceIcon), new FrameworkPropertyMetadata(Brushes.Gray, FrameworkPropertyMetadataOptions.AffectsRender));

    /// <summary>The drawings are made on a 24 by 24 grid.</summary>
    private const double Grid = 24;

    public string? ProfileId { get => (string?)GetValue(ProfileIdProperty); set => SetValue(ProfileIdProperty, value); }

    public Brush Stroke { get => (Brush)GetValue(StrokeProperty); set => SetValue(StrokeProperty, value); }

    protected override void OnRender(DrawingContext dc)
    {
        var size = Math.Min(ActualWidth, ActualHeight);
        var geometry = (TryFindResource("Icon.Device." + ProfileId) ?? TryFindResource("Icon.Device.Generic")) as Geometry;
        if (size <= 0 || geometry is null)
        {
            return;
        }

        var pen = new Pen(Stroke, (double)FindResource("Stroke.Line")) { StartLineCap = PenLineCap.Round, EndLineCap = PenLineCap.Round, LineJoin = PenLineJoin.Round };
        pen.Freeze();
        dc.PushTransform(new TranslateTransform((ActualWidth - size) / 2, (ActualHeight - size) / 2));
        dc.PushTransform(new ScaleTransform(size / Grid, size / Grid));
        dc.DrawGeometry(null, pen, geometry);
        dc.Pop();
        dc.Pop();
    }
}
