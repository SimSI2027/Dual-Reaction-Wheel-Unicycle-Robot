using System.Windows.Media;
using BalanceControl.App.ViewModels;

namespace BalanceControl.App.Controls;

/// <summary>The replay's controls and its charts. While it plays and can be seen, it asks for the moment of now with every picture of the screen.</summary>
public partial class RunReplayPanel
{
    private bool _ticking;

    public RunReplayPanel()
    {
        InitializeComponent();
        Loaded += (_, _) => Follow();
        Unloaded += (_, _) =>
        {
            (DataContext as RunReplayViewModel)?.Pause(); // nobody sees it: it waits where it is
            Follow();
        };
        DataContextChanged += (_, e) =>
        {
            if (e.OldValue is RunReplayViewModel old)
            {
                old.PropertyChanged -= OnReplayChanged;
            }

            if (e.NewValue is RunReplayViewModel now)
            {
                now.PropertyChanged += OnReplayChanged;
            }
        };
    }

    private void OnReplayChanged(object? sender, System.ComponentModel.PropertyChangedEventArgs e)
    {
        if (e.PropertyName == nameof(RunReplayViewModel.IsPlaying))
        {
            Follow();
        }
    }

    private void Follow()
    {
        var wanted = IsLoaded && DataContext is RunReplayViewModel { IsPlaying: true };
        if (wanted == _ticking)
        {
            return;
        }

        _ticking = wanted;
        if (wanted)
        {
            CompositionTarget.Rendering += OnFrame;
        }
        else
        {
            CompositionTarget.Rendering -= OnFrame;
        }
    }

    private void OnFrame(object? sender, EventArgs e) => (DataContext as RunReplayViewModel)?.Tick();
}
