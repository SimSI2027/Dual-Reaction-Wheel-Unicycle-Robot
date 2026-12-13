using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class DashboardPage
{
    public DashboardPage(DashboardViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
        viewModel.Live.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName == nameof(LiveStatus.IsArmed))
            {
                ArmGlyph.Text = (string)FindResource(viewModel.Live.IsArmed ? "Glyph.Armed" : "Glyph.Disarmed");
            }
        };
    }
}
