using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class ConductorPage
{
    public ConductorPage(ConductorViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
        IsVisibleChanged += (_, e) =>
        {
            if ((bool)e.NewValue)
            {
                _ = viewModel.PrepareAsync();
            }
        };
    }
}
