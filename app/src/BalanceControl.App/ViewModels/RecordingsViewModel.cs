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
public sealed partial class RecordingRow(RecordingFile file, bool hasUsb) : ObservableObject
{
    /// <summary>What happened in it, in one line; read from the file after the list is shown.</summary>
    [ObservableProperty] public partial string Story { get; set; } = file.Header.Source == "usb" ? "Every control step, over USB" : "Reading…";

    /// <summary>What its button does now: plays it, holds it, or goes on.</summary>
    [ObservableProperty] public partial string PlayText { get; set; } = "Play";

    public RecordingFile File => file;

    public string When => file.Began.ToString("g", CultureInfo.CurrentCulture);

    public string Robot => DeviceProfiles.Find(file.Header.ProfileId)?.DisplayName ?? file.Header.Robot;

    public bool IsDemo => file.Header.Demo;

    public bool IsUsb => file.Header.Source == "usb";

    /// <summary>It holds Bluetooth data, from a robot this app knows.</summary>
    public bool CanPlay => !IsUsb && DeviceProfiles.Find(file.Header.ProfileId) is not null;

    /// <summary>The Robot page can draw it: a robot with two reaction wheels, over Bluetooth or USB.</summary>
    public bool CanShow => DeviceProfiles.Find(file.Header.ProfileId)?.Balance is not null;

    public string Detail => string.Create(CultureInfo.CurrentCulture,
        $"{(file.Length.TotalMinutes < 1 ? $"{file.Length.TotalSeconds:0} s" : $"{file.Length.TotalMinutes:0} min")}, {file.Bytes / 1024.0:0} KB{(IsUsb ? ", over USB (200 a second)" : hasUsb ? ", with a USB recording of the same time" : string.Empty)}");
}

/// <summary>A stretch of a recording to look at: all of it, or one run.</summary>
public sealed record TimelineWindow(string Label, double From, double To, double Origin)
{
    private const double Before = 2;
    private const double After = 3;

    public static TimelineWindow Of(RecordedRun run, double length) => new(
        string.Create(CultureInfo.CurrentCulture, $"Run {run.Number} · {run.Seconds:0.0} s"), Math.Max(0, run.Start - Before), Math.Min(length, run.End + After), run.Start);

    public static IReadOnlyList<TimelineWindow> All(RecordingTimeline line) =>
        [new("Whole recording", 0, Math.Max(1, line.Length), 0), .. line.Story.Runs.Select(r => Of(r, line.Length))];

    public override string ToString() => Label;
}

/// <summary>A run that can be put beside another one.</summary>
public sealed record RunChoice(RecordingRow Row, RecordedRun Run)
{
    public override string ToString() => $"{Row.When}, run {Run.Number}: {Run.Text}";
}

/// <summary>One of the two runs side by side.</summary>
public sealed record ComparedRun(string Title, RecordingTimeline Timeline, double From, double To, double Origin)
{
    private const double Around = 1;

    /// <summary>Both on the same scale, from their starts: the longer one gives the length.</summary>
    public static (ComparedRun A, ComparedRun B) Pair((RunChoice Run, RecordingTimeline Line) a, (RunChoice Run, RecordingTimeline Line) b)
    {
        var length = Math.Max(a.Run.Run.Seconds, b.Run.Run.Seconds) + Around;
        ComparedRun Of((RunChoice Run, RecordingTimeline Line) x) =>
            new(x.Run.ToString(), x.Line, x.Run.Run.Start - Around, x.Run.Run.Start + length, x.Run.Run.Start);
        return (Of(a), Of(b));
    }
}

/// <summary>The recordings: what there is and what happened in each, a sanitised export, playing one in the simulator, two runs side by side.</summary>
public sealed partial class RecordingsViewModel : ObservableObject
{
    private const int Shown = 100;

    private readonly RecordingStore _store;
    private readonly SessionRecorder _recorder;
    private readonly ReplayService _replay;
    private readonly SettingsStore _settings;
    private readonly DispatcherTimer _timer;
    private readonly HashSet<string> _devices = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, RecordingStory> _stories = new(StringComparer.OrdinalIgnoreCase);
    private readonly Navigator _navigator;
    private readonly DialogService _dialogs;
    private readonly RunReplayViewModel _onRobotPage;
    private int _listing;
    private int _comparing;
    private bool _loading;

    public RecordingsViewModel(
        RecordingStore store, SessionRecorder recorder, ReplayService replay, SettingsStore settings, Core.Link.ConnectionManager connection,
        Navigator navigator, DialogService dialogs, RunReplayViewModel onRobotPage)
    {
        _navigator = navigator;
        _dialogs = dialogs;
        _onRobotPage = onRobotPage;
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
            if (IsPlaying)
            {
                onRobotPage.Close(); // one recording at a time: the pages show the one in the simulator now
            }

            ShowReplay();
            ShowPlayTexts();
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

    /// <summary>The replay is held: the other pages then say that the readings stopped, which is so.</summary>
    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(PauseText))]
    public partial bool IsPaused { get; set; }

    public string PauseText => IsPaused ? "Go on" : "Pause";

    [ObservableProperty] public partial string ReplayTitle { get; set; } = string.Empty;

    [ObservableProperty] public partial double ReplayPosition { get; set; }

    [ObservableProperty] public partial double ReplayLength { get; set; } = 1;

    /// <summary>What was sent, said and done just before this point.</summary>
    [ObservableProperty] public partial string ReplayStory { get; set; } = string.Empty;

    /// <summary>The recording being played, drawn; null until it was read.</summary>
    [ObservableProperty] public partial RecordingTimeline? Timeline { get; set; }

    /// <summary>All of it, and each of its runs.</summary>
    [ObservableProperty] public partial IReadOnlyList<TimelineWindow> Windows { get; set; } = [];

    [ObservableProperty] public partial TimelineWindow? Window { get; set; }

    /// <summary>Every run of the recordings listed, newest recording first.</summary>
    [ObservableProperty] public partial IReadOnlyList<RunChoice> Runs { get; set; } = [];

    [ObservableProperty] public partial bool CanCompare { get; set; }

    [ObservableProperty] public partial RunChoice? FirstRun { get; set; }

    [ObservableProperty] public partial RunChoice? SecondRun { get; set; }

    [ObservableProperty] public partial ComparedRun? First { get; set; }

    [ObservableProperty] public partial ComparedRun? Second { get; set; }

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
        var listing = ++_listing;
        Rows = rows;
        IsEmpty = rows.Count == 0;
        ShowPlayTexts();
        await TellAsync(rows, () => listing != _listing).ConfigureAwait(true);
    }

    /// <summary>Reads what happened in each recording, one after the other, away from the user interface; each file once.</summary>
    private async Task TellAsync(IReadOnlyList<RecordingRow> rows, Func<bool> outdated)
    {
        var runs = new List<RunChoice>();
        foreach (var row in rows.Where(r => !r.IsUsb))
        {
            var key = $"{row.File.Path}|{row.File.Bytes}";
            if (!_stories.TryGetValue(key, out var story))
            {
                story = await Task.Run(() => ReadStory(row.File.Path)).ConfigureAwait(true);
                if (outdated())
                {
                    return; // another list is on the page, and tells its own
                }

                if (story is null)
                {
                    row.Story = "It could not be read.";
                    continue;
                }

                _stories[key] = story;
            }

            row.Story = story.Line;
            if (row.CanPlay)
            {
                runs.AddRange(story.Runs.Select(r => new RunChoice(row, r)));
            }
        }

        // The picks stay when the list is read again.
        var (first, second) = (FirstRun, SecondRun);
        Runs = runs;
        CanCompare = runs.Count > 1;
        FirstRun = Same(first);
        SecondRun = Same(second);

        RunChoice? Same(RunChoice? was) => was is null ? null : runs.Find(r => r.Row.File.Path == was.Row.File.Path && r.Run == was.Run);
    }

    private static RecordingStory? ReadStory(string path)
    {
        try
        {
            return RecordingStory.From(RecordingReader.Read(path, RecordingStory.NotNeeded));
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or InvalidDataException or RecordingException)
        {
            return null;
        }
    }

    private static Task<RecordingTimeline?> ReadTimelineAsync(RecordingFile file) => Task.Run(() =>
    {
        try
        {
            return RecordingTimeline.From(RecordingReader.Read(file.Path), DeviceProfiles.Find(file.Header.ProfileId));
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or InvalidDataException or RecordingException)
        {
            return null;
        }
    });

    partial void OnFirstRunChanged(RunChoice? value) => _ = CompareAsync();

    partial void OnSecondRunChanged(RunChoice? value) => _ = CompareAsync();

    /// <summary>Both runs on one scale, counted from their starts.</summary>
    internal async Task CompareAsync()
    {
        var comparing = ++_comparing;
        if (FirstRun is not { } a || SecondRun is not { } b)
        {
            (First, Second) = (null, null);
            return;
        }

        var lineA = await ReadTimelineAsync(a.Row.File).ConfigureAwait(true);
        var lineB = a.Row.File.Path == b.Row.File.Path ? lineA : await ReadTimelineAsync(b.Row.File).ConfigureAwait(true);
        if (comparing != _comparing)
        {
            return;
        }

        (First, Second) = lineA is null || lineB is null ? (null, null) : ComparedRun.Pair((a, lineA), (b, lineB));
    }

    [RelayCommand]
    private async Task ExportAsync(RecordingRow? row)
    {
        if (row is null || IsBusy)
        {
            return;
        }

        // Said before anything is written.
        var question = new Wpf.Ui.Controls.ContentDialog
        {
            Title = "Export this recording",
            Content = new System.Windows.Controls.TextBlock
            {
                Text = ExportNote,
                TextWrapping = System.Windows.TextWrapping.Wrap,
                MaxWidth = (double)System.Windows.Application.Current.FindResource("Size.Dialog"),
                Style = (System.Windows.Style)System.Windows.Application.Current.FindResource("Text.Body"),
            },
            PrimaryButtonText = "Choose a folder…",
            CloseButtonText = "Cancel",
            DefaultButton = Wpf.Ui.Controls.ContentDialogButton.Primary,
        };
        if (await _dialogs.ShowAsync(question).ConfigureAwait(true) != Wpf.Ui.Controls.ContentDialogResult.Primary)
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
                ? $"{result.Message} No clock times, names, addresses or paths are in it. Folder: {Path.GetFileName(result.Folder)}, {SizeOf(result.Folder!)}"
                : result.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }

    internal const string ExportNote =
        "The copy leaves out the time of day, Bluetooth addresses, device names and ids, ports, the names of people and PCs, and folder paths. " +
        "The date, the readings, the commands and what happened stay in it.\n\n" +
        "The finished files are searched once more; if anything is found, the copy is deleted. The notes are free text: read them before you publish it.";

    /// <summary>"240 KB in 7 files".</summary>
    internal static string SizeOf(string folder)
    {
        var files = new DirectoryInfo(folder).GetFiles("*", SearchOption.AllDirectories);
        var bytes = files.Sum(f => f.Length);
        var size = bytes < 1024 * 1024
            ? string.Create(CultureInfo.CurrentCulture, $"{Math.Max(1, bytes / 1024.0):0} KB")
            : string.Create(CultureInfo.CurrentCulture, $"{bytes / 1024.0 / 1024.0:0.0} MB");
        return $"{size} in {files.Length} {(files.Length == 1 ? "file" : "files")}";
    }

    /// <summary>The fastest way to see a run again: the Robot page, with the longest run of this recording, its charts and every wheel at its real speed.</summary>
    [RelayCommand]
    private async Task PlayOnRobotPageAsync(RecordingRow? row)
    {
        if (row is null || IsBusy)
        {
            return;
        }

        await _replay.StopAsync().ConfigureAwait(true);
        if (await _onRobotPage.OpenAsync(row.File.Path, $"Recording of {row.When}").ConfigureAwait(true))
        {
            _navigator.Navigate(typeof(Views.Pages.RobotPage));
        }
        else
        {
            Message = _onRobotPage.Message ?? "The recording could not be read.";
        }
    }

    /// <summary>One run: shown, and played from just before its start. All of it: shown, and the replay goes on where it is.</summary>
    partial void OnWindowChanged(TimelineWindow? value)
    {
        if (value is { Origin: > 0 })
        {
            Seek(value.From);
        }
    }

    [RelayCommand]
    private void Seek(double second)
    {
        if (_replay.Robot is { } robot)
        {
            robot.PlayFrom(second);
            ShowReplay();
        }
    }

    [RelayCommand]
    private async Task PlayAsync(RecordingRow? row)
    {
        if (row is null || IsBusy)
        {
            return;
        }

        if (IsThePlayed(row))
        {
            Pause();
            return;
        }

        IsBusy = true;
        try
        {
            ReplayTitle = row.When;
            (Timeline, Windows, Window) = (null, [], null);
            Message = await _replay.PlayAsync(row.File).ConfigureAwait(true);
            if (_replay.Robot is not null && await ReadTimelineAsync(row.File).ConfigureAwait(true) is { } line)
            {
                Timeline = line;
                Windows = TimelineWindow.All(line);
                Window = Windows[0];
            }
        }
        finally
        {
            IsBusy = false;
        }
    }

    private bool IsThePlayed(RecordingRow row) => _replay.Robot is not null && Path.GetFileName(row.File.Path) == _replay.File;

    /// <summary>Holds the replay where it is, or goes on from there.</summary>
    [RelayCommand]
    private void Pause()
    {
        if (_replay.Robot is { } robot)
        {
            if (robot.IsPlaying)
            {
                robot.Pause();
            }
            else
            {
                robot.PlayFrom(robot.Position);
            }

            ShowReplay();
        }
    }

    partial void OnIsPausedChanged(bool value) => ShowPlayTexts();

    private void ShowPlayTexts()
    {
        foreach (var row in Rows)
        {
            row.PlayText = !IsThePlayed(row) ? "Play" : IsPaused ? "Go on" : "Pause";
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
            IsPaused = false;
            return;
        }

        var now = robot.Position;
        ReplayLength = Math.Max(1, robot.Length);
        ReplayPosition = now;
        IsPaused = !robot.IsPlaying;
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
