using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;

namespace BalanceControl.App.ViewModels;

/// <summary>The Robot page: the three axes of a robot on one wheel, from the live status or from a recorded run. It only shows.</summary>
public sealed class RobotViewModel : ObservableObject
{
    /// <summary>A number that changes sixty times a second cannot be read: the cards follow a replay ten times a second.</summary>
    private static readonly TimeSpan CardsEvery = TimeSpan.FromMilliseconds(100);

    private readonly TimeProvider _time;
    private long _shown;

    public RobotViewModel(LiveStatus live, RunReplayViewModel replay, TimeProvider time)
    {
        (Live, Replay, _time) = (live, replay, time);
        live.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName is nameof(LiveStatus.Axes) or nameof(LiveStatus.HasAxes) && !replay.IsOpen)
            {
                Show();
            }

            if (e.PropertyName is nameof(LiveStatus.RateText) or nameof(LiveStatus.TelemetryTone))
            {
                OnPropertyChanged(nameof(SourceText));
                OnPropertyChanged(nameof(SourceTone));
            }
        };
        replay.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName is nameof(RunReplayViewModel.IsOpen)
                || (e.PropertyName is nameof(RunReplayViewModel.Moment) && (!replay.IsPlaying || time.GetElapsedTime(_shown) >= CardsEvery)))
            {
                Show();
            }
        };
        Show();
    }

    public LiveStatus Live { get; }

    public RunReplayViewModel Replay { get; }

    /// <summary>What the cards show.</summary>
    public AxesFrame? Axes { get; private set; }

    /// <summary>There is a robot with these axes, or a recording of one.</summary>
    public bool HasPicture => Replay.IsOpen || Live.HasAxes;

    /// <summary>Where the picture comes from: the link, or a recording. What is over must not look live.</summary>
    public string SourceText => Replay.IsOpen ? "Recorded, not live" : Live.RateText;

    public Tone SourceTone => Replay.IsOpen ? Tone.Demo : Live.TelemetryTone;

    private void Show()
    {
        _shown = _time.GetTimestamp();
        Axes = Replay.IsOpen ? Replay.Moment?.Axes : Live.Axes;
        OnPropertyChanged(nameof(Axes));
        OnPropertyChanged(nameof(HasPicture));
        OnPropertyChanged(nameof(SourceText));
        OnPropertyChanged(nameof(SourceTone));
    }
}
