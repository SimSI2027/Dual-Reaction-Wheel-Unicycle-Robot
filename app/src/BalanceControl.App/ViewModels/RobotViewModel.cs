using BalanceControl.App.Services;

namespace BalanceControl.App.ViewModels;

/// <summary>The Robot page: the three axes of a robot on one wheel, from the live status. It only shows.</summary>
public sealed class RobotViewModel(LiveStatus live)
{
    public LiveStatus Live { get; } = live;
}
