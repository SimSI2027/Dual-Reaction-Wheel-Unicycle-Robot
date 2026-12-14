using BalanceControl.App.Services;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

/// <summary>
/// Balance health and the start guide, shared by the Dashboard and the Drive page (one state, two
/// places to see it). Receive only: nothing here transmits.
/// </summary>
public sealed partial class BalanceViewModel(LiveStatus live, StartupCoach coach, BalanceHealthMonitor health) : ObservableObject
{
    public LiveStatus Live => live;

    /// <summary>Why the guide could not start (not connected), shown under the button.</summary>
    [ObservableProperty] public partial string? GuideMessage { get; set; }

    [RelayCommand]
    private void StartGuide()
    {
        GuideMessage = coach.Begin(out var refusal) ? null : refusal;
        live.Refresh();
    }

    [RelayCommand]
    private void CloseGuide()
    {
        coach.Cancel();
        GuideMessage = null;
        live.Refresh();
    }

    [RelayCommand]
    private void Acknowledge(HealthCard? card)
    {
        if (card is not null)
        {
            health.Acknowledge(card.Issue);
            live.Refresh();
        }
    }
}
