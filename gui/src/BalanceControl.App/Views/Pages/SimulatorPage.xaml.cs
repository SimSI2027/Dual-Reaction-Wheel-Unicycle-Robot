using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class SimulatorPage
{
    public SimulatorPage(SimulatorViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
        IsVisibleChanged += (_, e) => viewModel.SetVisible((bool)e.NewValue);
    }
}
