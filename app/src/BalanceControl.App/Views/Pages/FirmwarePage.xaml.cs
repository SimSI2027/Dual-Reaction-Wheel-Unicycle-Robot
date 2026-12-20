using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class FirmwarePage
{
    public FirmwarePage(FirmwareViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
        IsVisibleChanged += (_, e) => viewModel.SetVisible((bool)e.NewValue);
    }
}
