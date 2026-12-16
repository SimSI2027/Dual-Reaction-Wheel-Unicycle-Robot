using System.Globalization;
using System.IO;
using System.Windows.Threading;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Recording;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Microsoft.Win32;

namespace BalanceControl.App.ViewModels;

/// <summary>One line of the list.</summary>
public sealed class RecordingRow(RecordingFile file, bool hasUsb)
{
    public RecordingFile File => file;

    public string When => file.Began.ToString("g", CultureInfo.CurrentCulture);

    public string Robot => DeviceProfiles.Find(file.Header.ProfileId)?.DisplayName ?? file.Header.Robot;

    public bool IsDemo => file.Header.Demo;

    public bool IsUsb => file.Header.Source == "usb";

    /// <summary>It holds Bluetooth data, from a robot this app knows.</summary>
    public bool CanPlay => !IsUsb && DeviceProfiles.Find(file.Header.ProfileId) is not null;

    public string Detail => string.Create(CultureInfo.CurrentCulture,
        $"{(file.Length.TotalMinutes < 1 ? $"{file.Length.TotalSeconds:0} s" : $"{file.Length.TotalMinutes:0} min")}, {file.Bytes / 1024.0:0} KB{(IsUsb ? ", over USB (200 a second)" : hasUsb ? ", with a USB recording of the same time" : string.Empty)}");
}

/// <summary>The recordings: what there is, a sanitised export, and playing one in the simulator.</summary>
public sealed partial class RecordingsViewModel : ObservableObject
{
    private const int Shown = 100;

    private readonly RecordingStore _store;
    private readonly SessionRecorder _recorder;
    private readonly ReplayService _replay;
    private readonly SettingsStore _settings;
    private readonly DispatcherTimer _timer;
    private readonly HashSet<string> _devices = new(StringComparer.OrdinalIgnoreCase);
    private bool _loading;

    public RecordingsViewModel(
        RecordingStore store, SessionRecorder recorder, ReplayService replay, SettingsStore settings, Core.Link.ConnectionManager connection)
    {
        _store = store;
        _recorder = recorder;
        _replay = replay;
        _settings = settings;
        var dispatcher = Dispatcher.CurrentDispatcher;
        store.Changed += (_, _) => dispatcher.BeginInvoke(() => _ = LoadAsync());
        recorder.Changed += (_, _) => dispatcher.BeginInvoke(ShowState);
        connection.Changed += (_, _) => dispatcher.BeginInvoke(() =>
        {
            if (connection.Bike is { IsSimulated: false } bike)
            {
                _devices.Add(bike.Name);
            }
        });
        replay.Changed += (_, _) =>
        {
            IsPlaying = replay.Robot is not null;
            ShowReplay();
        };
        settings.Changed += (_, _) => LoadSettings();
        _timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(250) };
        _timer.Tick += (_, _) => ShowReplay();
        LoadSettings();
        ShowState();
    }

    [ObservableProperty] public partial IReadOnlyList<RecordingRow> Rows { get; set; } = [];

    [ObservableProperty] public partial bool IsEmpty { get; set; } = true;

    /// <summary>Every session is recorded by itself.</summary>
    [ObservableProperty] public partial bool IsOn { get; set; }

    [ObservableProperty] public partial string StateText { get; set; } = string.Empty;

    [ObservableProperty] public partial string? Problem { get; set; }

    /// <summary>What became of the last export or replay.</summary>
    [ObservableProperty] public partial string? Message { get; set; }

    [ObservableProperty] public partial bool IsBusy { get; set; }

    [ObservableProperty] public partial bool IsPlaying { get; set; }

    [ObservableProperty] public partial string ReplayTitle { get; set; } = string.Empty;

    [ObservableProperty] public partial double ReplayPosition { get; set; }

    [ObservableProperty] public partial double ReplayLength { get; set; } = 1;

    /// <summary>What was sent, said and done just before this point.</summary>
    [ObservableProperty] public partial string ReplayStory { get; set; } = string.Empty;

    public string FolderText => AppPaths.RecordingFolderDisplay;

    partial void OnIsOnChanged(bool value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { RecordSessions = value });
        }
    }

    partial void OnIsPlayingChanged(bool value)
    {
        if (value)
        {
            _timer.Start();
        }
        else
        {
            _timer.Stop();
        }
    }

    public async Task LoadAsync()
    {
        var rows = await Task.Run(() =>
        {
            var files = _store.List();
            return files.Take(Shown).Select(f => new RecordingRow(f, f.Header.Source == "app" && RecordingStore.UsbOf(f, files) is not null)).ToList();
        }).ConfigureAwait(true);
        Rows = rows;
        IsEmpty = rows.Count == 0;
    }

    [RelayCommand]
    private async Task ExportAsync(RecordingRow? row)
    {
        if (row is null || IsBusy)
        {
            return;
        }

        var dialog = new OpenFolderDialog { Title = "Export to a folder", InitialDirectory = AppPaths.ExportFolderOrDefault() };
        if (dialog.ShowDialog() != true)
        {
            return;
        }

        IsBusy = true;
        Message = "Exporting…";
        try
        {
            var clean = new Sanitiser(_devices, AppInfo.People);
            var usb = row.IsUsb ? row.File.Path : RecordingStore.UsbOf(row.File, Rows.Select(r => r.File))?.Path;
            var result = await Task.Run(() => new RecordingExport(clean).Write(row.IsUsb ? null : row.File.Path, usb, dialog.FolderName)).ConfigureAwait(true);
            Message = result.Success
                ? $"{result.Message} No clock times, names, addresses or paths are in it. Folder: {Path.GetFileName(result.Folder)}"
                : result.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task PlayAsync(RecordingRow? row)
    {
        if (row is null || IsBusy)
        {
            return;
        }

        IsBusy = true;
        try
        {
            ReplayTitle = row.When;
            Message = await _replay.PlayAsync(row.File).ConfigureAwait(true);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private Task StopReplayAsync() => _replay.StopAsync();

    [RelayCommand]
    private void Jump(string seconds)
    {
        if (_replay.Robot is { } robot)
        {
            robot.PlayFrom(robot.Position + double.Parse(seconds, CultureInfo.InvariantCulture));
            ShowReplay();
        }
    }

    [RelayCommand]
    private void OpenFolder()
    {
        try
        {
            Directory.CreateDirectory(_store.Folder);
            using var opened = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(_store.Folder) { UseShellExecute = true });
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or System.ComponentModel.Win32Exception)
        {
            Message = "The folder could not be opened.";
        }
    }

    private void LoadSettings()
    {
        _loading = true;
        IsOn = _settings.Current.RecordSessions;
        _loading = false;
        ShowState();
    }

    private void ShowState()
    {
        StateText = _recorder.IsRecording ? "Recording this session"
            : IsOn ? "The next session is recorded by itself" : "Sessions are not recorded";
        Problem = _recorder.Problem;
    }

    private void ShowReplay()
    {
        if (_replay.Robot is not { } robot)
        {
            ReplayStory = string.Empty;
            return;
        }

        var now = robot.Position;
        ReplayLength = Math.Max(1, robot.Length);
        ReplayPosition = now;
        ReplayStory = string.Join('\n', robot.Story.Where(l => l.T <= now && l.Kind is not "state").TakeLast(4).Reverse().Select(Tell));
    }

    /// <summary>"12.0 s: sent start (Enter key)".</summary>
    internal static string Tell(RecordedLine line) => string.Create(CultureInfo.CurrentCulture, $"{line.T:0.0} s: {line.Kind switch
    {
        "tx" => $"sent {line.Text("name")} ({line.Text("why")})",
        "mark" => $"test {line.Text("script")}, step {line.Text("step")}: {line.Text("what")}",
        "voice" => $"{line.Text("dir")} \"{line.Text("text")}\"",
        _ => line.Text("msg"),
    }}");
}
