using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class OpenFirmwarePage
{
    public OpenFirmwarePage(OpenFirmwareViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
        IsVisibleChanged += (_, e) => viewModel.SetVisible((bool)e.NewValue);
    }
}
