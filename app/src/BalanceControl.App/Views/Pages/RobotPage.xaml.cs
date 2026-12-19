using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

/// <summary>The robot's picture and its three axes. It only shows: nothing here can send.</summary>
public partial class RobotPage
{
    public RobotPage(RobotViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
    }
}
