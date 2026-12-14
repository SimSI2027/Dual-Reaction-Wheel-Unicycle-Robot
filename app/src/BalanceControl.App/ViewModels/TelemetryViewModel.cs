using System.Globalization;
using System.IO;
using BalanceControl.App.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Microsoft.Win32;

namespace BalanceControl.App.ViewModels;

public sealed record WindowOption(int Seconds, string Label);

public sealed partial class TelemetryViewModel : ObservableObject
{
    private readonly SettingsStore _settings;

    public TelemetryViewModel(LiveStatus live, TelemetryRecorder recorder, SettingsStore settings)
    {
        Live = live;
        Recorder = recorder;
        _settings = settings;
        SelectedWindow = Windows.FirstOrDefault(w => w.Seconds == settings.Current.TelemetryWindowSeconds) ?? Windows[1];
        FitToData = settings.Current.FitChartsToData;
    }

    public LiveStatus Live { get; }

    public TelemetryRecorder Recorder { get; }

    public IReadOnlyList<WindowOption> Windows { get; } =
    [
        new(10, "Last 10 seconds"),
        new(30, "Last 30 seconds"),
        new(60, "Last minute"),
        new(300, "Last 5 minutes"),
    ];

    [ObservableProperty] public partial WindowOption SelectedWindow { get; set; }

    [ObservableProperty] public partial bool IsPaused { get; set; }

    /// <summary>
    /// Off: the attitude chart always keeps the upright band in view, so a robot lying down shows as
    /// a flat line far from it. On: each chart is scaled to its own data.
    /// </summary>
    [ObservableProperty] public partial bool FitToData { get; set; }

    partial void OnFitToDataChanged(bool value) => _settings.Update(s => s with { FitChartsToData = value });

    partial void OnSelectedWindowChanged(WindowOption value) =>
        _settings.Update(s => s with { TelemetryWindowSeconds = value.Seconds });

    [RelayCommand]
    private void TogglePause() => IsPaused = !IsPaused;

    [RelayCommand]
    private void ToggleRecording()
    {
        if (Recorder.IsRecording)
        {
            Recorder.Stop();
            return;
        }

        Directory.CreateDirectory(AppPaths.ExportFolder);
        var dialog = new SaveFileDialog
        {
            Title = "Record telemetry",
            Filter = "CSV file (*.csv)|*.csv",
            InitialDirectory = AppPaths.ExportFolder,
            FileName = string.Create(CultureInfo.InvariantCulture, $"telemetry-{DateTime.Now:yyyyMMdd-HHmmss}.csv"),
        };
        if (dialog.ShowDialog() == true)
        {
            Recorder.Start(dialog.FileName);
        }
    }
}
