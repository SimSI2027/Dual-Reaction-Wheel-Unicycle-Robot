using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Animation;

namespace BalanceControl.App.Controls;

/// <summary>
/// The app's few animations, all from the design tokens (Motion.Normal, Motion.Slow, Motion.EaseOut,
/// Motion.Offset). Every one of them is skipped when Windows has "Animation effects" turned off
/// (reduce motion) and while screenshots are taken: the element simply appears.
/// </summary>
public static class Motion
{
    /// <summary>Fade and slide in each time the element becomes visible.</summary>
    public static readonly DependencyProperty EntranceProperty = DependencyProperty.RegisterAttached(
        "Entrance", typeof(bool), typeof(Motion), new PropertyMetadata(false, OnEntranceChanged));

    /// <summary>A slow breathing emphasis while the element is visible (the "release now" cue).</summary>
    public static readonly DependencyProperty PulseProperty = DependencyProperty.RegisterAttached(
        "Pulse", typeof(bool), typeof(Motion), new PropertyMetadata(false, OnPulseChanged));

    /// <summary>Set by the screenshot runner: no animation at all.</summary>
    public static bool Suppressed { get; set; }

    /// <summary>For tests: what Windows' "Animation effects" setting is taken to be; null reads Windows.</summary>
    internal static bool? WindowsSetting { get; set; }

    /// <summary>False when the user asked Windows for reduced motion.</summary>
    public static bool Enabled => !Suppressed && (WindowsSetting ?? SystemParameters.ClientAreaAnimation);

    public static bool GetEntrance(DependencyObject element) => (bool)element.GetValue(EntranceProperty);

    public static void SetEntrance(DependencyObject element, bool value) => element.SetValue(EntranceProperty, value);

    public static bool GetPulse(DependencyObject element) => (bool)element.GetValue(PulseProperty);

    public static void SetPulse(DependencyObject element, bool value) => element.SetValue(PulseProperty, value);

    private static void OnEntranceChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
    {
        if (d is FrameworkElement element && e.NewValue is true)
        {
            element.IsVisibleChanged += (_, args) =>
            {
                if (args.NewValue is true)
                {
                    Enter(element);
                }
            };
        }
    }

    private static void OnPulseChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
    {
        if (d is FrameworkElement element && e.NewValue is true)
        {
            element.IsVisibleChanged += (_, args) => Pulse(element, args.NewValue is true);
        }
    }

    private static void Enter(FrameworkElement element)
    {
        if (!Enabled)
        {
            return;
        }

        var duration = (Duration)element.FindResource("Motion.Normal");
        var ease = (IEasingFunction)element.FindResource("Motion.EaseOut");
        var offset = (double)element.FindResource("Motion.Offset");
        var slide = new TranslateTransform(0, offset);
        element.RenderTransform = slide;
        element.BeginAnimation(UIElement.OpacityProperty, new DoubleAnimation(0, 1, duration) { EasingFunction = ease });
        slide.BeginAnimation(TranslateTransform.YProperty, new DoubleAnimation(offset, 0, duration) { EasingFunction = ease });
    }

    private static void Pulse(FrameworkElement element, bool on)
    {
        if (!on || !Enabled)
        {
            element.BeginAnimation(UIElement.OpacityProperty, null);
            return;
        }

        var low = (double)element.FindResource("Opacity.Pulse");
        element.BeginAnimation(UIElement.OpacityProperty, new DoubleAnimation(1, low, (Duration)element.FindResource("Motion.Slow"))
        {
            AutoReverse = true,
            RepeatBehavior = RepeatBehavior.Forever,
        });
    }
}
