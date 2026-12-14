using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Views.Pages;

public partial class EventLogPage
{
    public EventLogPage(EventLogViewModel viewModel)
    {
        DataContext = viewModel;
        InitializeComponent();
    }
}
