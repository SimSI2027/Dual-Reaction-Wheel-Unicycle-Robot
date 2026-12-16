using System.Windows;
using System.Windows.Media;
using Wpf.Ui.Controls;

namespace BalanceControl.App.Views.Dialogs;

public partial class ArmDialogView
{
    public ArmDialogView()
    {
        InitializeComponent();
        Loaded += (_, _) => FitBody();
        DataContextChanged += (_, e) =>
        {
            if (e.NewValue is ViewModels.ArmDialogViewModel model)
            {
                // Confirmed by voice, hands on the robot: Enter then presses Arm instead of Cancel. A key press it stays.
                model.PropertyChanged += (_, p) =>
                {
                    if (p.PropertyName == nameof(model.FocusArm) && model.FocusArm)
                    {
                        Dispatcher.BeginInvoke(() => ArmButton.Focus(), System.Windows.Threading.DispatcherPriority.Input);
                    }
                };
            }
        };
    }

    /// <summary>
    /// The checks and confirmations get all the height the window can give, so nothing is hidden
    /// in a normal window, and scroll in a small one so the Arm and Cancel buttons stay on screen.
    /// </summary>
    private void FitBody()
    {
        if (Window.GetWindow(this) is not { } window)
        {
            return;
        }

        var floor = (double)FindResource("Size.DialogBody");
        var chrome = (double)FindResource("Size.DialogChrome");
        Body.MaxHeight = Math.Max(floor, window.ActualHeight - chrome);

        // In a small window the list scrolls. With every check passed, what the operator still has
        // to do is tick the confirmations, so show those; a failed check stays in view instead.
        if (DataContext is ViewModels.ArmDialogViewModel { Checks: var checks } && checks.All(c => c.Passed))
        {
            Dispatcher.BeginInvoke(Body.ScrollToEnd, System.Windows.Threading.DispatcherPriority.Loaded);
        }
    }

    private void OnArm(object sender, RoutedEventArgs e) => Close(ContentDialogResult.Primary);

    private void OnCancel(object sender, RoutedEventArgs e) => Close(ContentDialogResult.None);

    private void Close(ContentDialogResult result)
    {
        for (DependencyObject? node = this; node is not null; node = VisualTreeHelper.GetParent(node))
        {
            if (node is ContentDialog dialog)
            {
                dialog.Hide(result);
                return;
            }
        }
    }
}
