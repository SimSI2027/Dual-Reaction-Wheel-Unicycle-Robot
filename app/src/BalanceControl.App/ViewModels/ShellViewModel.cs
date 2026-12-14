using BalanceControl.App.Services;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Safety;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

public sealed partial class ShellViewModel(LiveStatus live, SafetyController safety, Navigator navigator) : ObservableObject
{
    [RelayCommand]
    private void GoToDashboard() => navigator.Navigate(typeof(DashboardPage));

    [RelayCommand]
    private void GoToDrive() => navigator.Navigate(typeof(DrivePage));

    [RelayCommand]
    private void GoToTelemetry() => navigator.Navigate(typeof(TelemetryPage));

    public LiveStatus Live => live;

    public string Version => AppInfo.Version;

    /// <summary>E-stop: sends stop at once (also when disarmed) and disarms.</summary>
    [RelayCommand]
    private void Stop()
    {
        safety.EmergencyStop("STOP button");
        live.Refresh();
    }

    [RelayCommand]
    private void DismissAlert()
    {
        safety.DismissAlert();
        live.Refresh();
    }
}
