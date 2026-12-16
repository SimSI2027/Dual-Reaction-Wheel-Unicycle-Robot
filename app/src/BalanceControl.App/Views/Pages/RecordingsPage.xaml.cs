using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class RecordingsPage
{
    public RecordingsPage(RecordingsViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
        IsVisibleChanged += (_, e) =>
        {
            if ((bool)e.NewValue)
            {
                _ = viewModel.LoadAsync();
            }
        };
    }
}
