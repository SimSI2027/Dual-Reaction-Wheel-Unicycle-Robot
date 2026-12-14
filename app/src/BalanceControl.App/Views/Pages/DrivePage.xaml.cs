using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class DrivePage
{
    public DrivePage(DriveViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
        IsVisibleChanged += (_, e) => viewModel.SetVisible((bool)e.NewValue);
        viewModel.Live.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName == nameof(LiveStatus.IsArmed))
            {
                ArmGlyph.Text = (string)FindResource(viewModel.Live.IsArmed ? "Glyph.Armed" : "Glyph.Disarmed");
            }
        };
    }
}
