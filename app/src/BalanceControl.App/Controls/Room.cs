using System.Windows;

namespace BalanceControl.App.Controls;

/// <summary>
/// Says whether a view has room for a picture beside its words (Size.Roomy.*). In a small window or with large text the words win: the
/// picture goes, the numbers stay.
/// </summary>
public static class Room
{
    public static readonly DependencyProperty WatchProperty = DependencyProperty.RegisterAttached(
        "Watch", typeof(bool), typeof(Room), new PropertyMetadata(false, OnWatchChanged));

    public static readonly DependencyProperty IsRoomyProperty = DependencyProperty.RegisterAttached(
        "IsRoomy", typeof(bool), typeof(Room), new PropertyMetadata(false));

    public static bool GetWatch(DependencyObject element) => (bool)element.GetValue(WatchProperty);

    public static void SetWatch(DependencyObject element, bool value) => element.SetValue(WatchProperty, value);

    public static bool GetIsRoomy(DependencyObject element) => (bool)element.GetValue(IsRoomyProperty);

    public static void SetIsRoomy(DependencyObject element, bool value) => element.SetValue(IsRoomyProperty, value);

    private static void OnWatchChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
    {
        if (d is FrameworkElement element && e.NewValue is true)
        {
            element.SizeChanged += (_, args) => SetIsRoomy(element,
                args.NewSize.Width >= (double)element.FindResource("Size.Roomy.Width") && args.NewSize.Height >= (double)element.FindResource("Size.Roomy.Height"));
        }
    }
}
