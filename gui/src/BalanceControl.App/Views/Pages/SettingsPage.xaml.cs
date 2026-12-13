using System.Windows.Input;
using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class SettingsPage
{
    private readonly SettingsViewModel _viewModel;

    public SettingsPage(SettingsViewModel viewModel)
    {
        _viewModel = viewModel;
        DataContext = viewModel;
        InitializeComponent();
    }

    /// <summary>While a key is being changed, the next key press is captured.</summary>
    protected override void OnPreviewKeyDown(KeyEventArgs e)
    {
        if (_viewModel.Capturing is not null && _viewModel.TryCapture(e.Key == Key.System ? e.SystemKey : e.Key))
        {
            e.Handled = true;
            return;
        }

        base.OnPreviewKeyDown(e);
    }
}
