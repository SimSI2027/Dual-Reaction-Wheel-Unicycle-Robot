using System.Globalization;
using System.IO;
using System.Windows.Threading;
using BalanceControl.App.Services;
using BalanceControl.Core.Link;
using BalanceControl.Core.Recording;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Microsoft.Extensions.Logging;
using Microsoft.Win32;

namespace BalanceControl.App.ViewModels;

/// <summary>A stretch of a track that can be chosen: one run with a little before and after it, or all of it.</summary>
public sealed record TrackStretch(string Label, double From, double To, double Origin)
{
    private const double Before = 2;
    private const double After = 3;

    /// <summary>The runs, then the whole recording.</summary>
    public static IReadOnlyList<TrackStretch> Of(RunTrack track) =>
    [
        .. track.Runs.Select((r, i) => new TrackStretch(
            string.Create(CultureInfo.CurrentCulture, $"Run {i + 1} · {r.Seconds:0.0} s"), Math.Max(track.Start, r.Start - Before), Math.Min(track.End, r.End + After), r.Start)),
        new TrackStretch("Whole recording", track.Start, track.End, track.Start),
    ];

    public override string ToString() => Label;
}

/// <summary>How fast it is played.</summary>
public sealed record ReplayPace(string Label, double Times)
{
    public static IReadOnlyList<ReplayPace> All { get; } = [new("Real speed", 1), new("Half speed", 0.5), new("A tenth of the speed", 0.1), new("Twice the speed", 2)];

    public override string ToString() => Label;
}

/// <summary>
/// A recorded run on the Robot page: the picture, the three axes and the charts show the same moment. It reads a file and draws it: there is no robot in it,
/// simulated or real, and nothing here can reach one. Never beside a real robot: what looks live must be live.
/// </summary>
public sealed partial class RunReplayViewModel : ObservableObject
{
    internal const string NotBesideARobot = "Disconnect from the robot first. A recording is never shown beside a real one.";
    internal const string EndedByARobot = "The replay ended: a robot is connected.";
    private const string Example = "Robot/example-run.csv.gz";

    private readonly ConnectionManager _connection;
    private readonly ILogger<RunReplayViewModel> _logger;
    private readonly TrackClock _clock;

    public RunReplayViewModel(TimeProvider time, ConnectionManager connection, ILogger<RunReplayViewModel> logger)
    {
        _connection = connection;
        _logger = logger;
        _clock = new TrackClock(time);
        var dispatcher = Dispatcher.CurrentDispatcher;
        connection.Changed += (_, _) => dispatcher.BeginInvoke(EndBesideARobot);
    }

    [ObservableProperty, NotifyPropertyChangedFor(nameof(IsOpen))] public partial RunTrack? Track { get; private set; }

    public bool IsOpen => Track is not null;

    /// <summary>What is shown, in words.</summary>
    [ObservableProperty] public partial string Title { get; private set; } = string.Empty;

    /// <summary>How closely the file follows the robot.</summary>
    [ObservableProperty] public partial string Detail { get; private set; } = string.Empty;

    [ObservableProperty] public partial string? Message { get; private set; }

    [ObservableProperty] public partial IReadOnlyList<TrackStretch> Stretches { get; private set; } = [];

    [ObservableProperty] public partial TrackStretch? Stretch { get; set; }

    [ObservableProperty] public partial ReplayPace? Pace { get; set; } = ReplayPace.All[0];

    /// <summary>The moment that is shown now.</summary>
    [ObservableProperty] public partial TrackMoment? Moment { get; private set; }

    [ObservableProperty] public partial string Clock { get; private set; } = string.Empty;

    [ObservableProperty] public partial string PlayText { get; private set; } = "Play";

    [ObservableProperty] public partial bool IsPlaying { get; private set; }

    [ObservableProperty] public partial bool IsBusy { get; private set; }

    private bool BesideARobot => _connection.IsConnected && _connection.Bike is { IsSimulated: false };

    /// <summary>The run that is always there: 120 s on the real robot, from the public data pack.</summary>
    [RelayCommand]
    internal Task PlayExampleAsync() => ShowAsync("The 120 s run of 20 December 2026", () =>
        typeof(RunReplayViewModel).Assembly.GetManifestResourceStream(Example) ?? throw new IOException("The example is missing."));

    [RelayCommand]
    private async Task ChooseAsync()
    {
        var dialog = new OpenFileDialog
        {
            Title = "Open a recording",
            Filter = "Recordings and exported runs|*.jsonl;*.jsonl.gz;*.csv;*.csv.gz|All files|*.*",
            InitialDirectory = Directory.Exists(AppPaths.RecordingFolder) ? AppPaths.RecordingFolder : string.Empty,
        };
        if (dialog.ShowDialog() == true)
        {
            await OpenAsync(dialog.FileName, $"Recording {Path.GetFileName(dialog.FileName)}").ConfigureAwait(true);
        }
    }

    /// <summary>Shows a recording from the disk and plays its longest run. False: <see cref="Message"/> says why not.</summary>
    public Task<bool> OpenAsync(string path, string title) =>
        ShowAsync(title, () => File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete));

    private async Task<bool> ShowAsync(string title, Func<Stream> open)
    {
        if (IsBusy)
        {
            return false;
        }

        if (BesideARobot)
        {
            Message = NotBesideARobot;
            return false;
        }

        Close();
        IsBusy = true;
        try
        {
            var track = await Task.Run(() =>
            {
                using var file = open();
                return RunTrack.Read(file);
            }).ConfigureAwait(true);
            if (BesideARobot)
            {
                Message = NotBesideARobot; // one was connected while the file was read
                return false;
            }

            Title = title;
            Detail = track.RowsPerSecond > 50
                ? string.Create(CultureInfo.CurrentCulture, $"Recorded over USB, {track.RowsPerSecond:0} readings a second.")
                : string.Create(CultureInfo.CurrentCulture, $"Recorded over Bluetooth, {track.RowsPerSecond:0} readings a second: between two of them the picture goes in a straight line.");
            Track = track;
            Stretches = TrackStretch.Of(track);
            Stretch = Stretches.Take(Math.Max(1, Stretches.Count - 1)).MaxBy(s => s.To - s.From);
            _clock.Play();
            Tick();
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or RecordingException or System.Text.Json.JsonException)
        {
            _logger.LogWarning(ex, "A recording could not be shown");
            Message = ex is RecordingException ? ex.Message : "The recording could not be read.";
            return false;
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    internal void PlayOrPause()
    {
        if (IsPlaying)
        {
            _clock.Pause();
        }
        else if (IsOpen)
        {
            _clock.Play();
        }

        Tick();
    }

    public void Pause()
    {
        _clock.Pause();
        Tick();
    }

    /// <summary>Another moment; it plays on from there if it was playing.</summary>
    [RelayCommand]
    internal void Seek(double second)
    {
        _clock.Seek(second);
        Tick();
    }

    [RelayCommand]
    private void Jump(string seconds) => Seek(_clock.Position + double.Parse(seconds, CultureInfo.InvariantCulture));

    [RelayCommand]
    public void Close()
    {
        _clock.Pause();
        IsPlaying = false;
        (Track, Moment, Stretch, Stretches, Message) = (null, null, null, [], null);
    }

    /// <summary>The moment of now, for each picture the screen shows.</summary>
    public void Tick()
    {
        if (Track is not { } track || Stretch is not { } stretch)
        {
            return;
        }

        if (_clock.IsPlaying && _clock.IsOver)
        {
            _clock.Pause();
        }

        IsPlaying = _clock.IsPlaying;
        Moment = track.At(_clock.Position);
        Clock = string.Create(CultureInfo.CurrentCulture, $"{_clock.Position - stretch.Origin:0.0} s of {stretch.To - stretch.Origin:0.0} s");
        PlayText = IsPlaying ? "Pause" : _clock.IsOver ? "Play again" : "Play";
    }

    partial void OnStretchChanged(TrackStretch? value)
    {
        if (value is not null)
        {
            var playing = _clock.IsPlaying;
            _clock.Show(value.From, value.To);
            if (playing)
            {
                _clock.Play();
            }

            Tick();
        }
    }

    partial void OnPaceChanged(ReplayPace? value)
    {
        if (value is not null)
        {
            _clock.SetPace(value.Times);
        }
    }

    private void EndBesideARobot()
    {
        if (IsOpen && BesideARobot)
        {
            Close();
            Message = EndedByARobot;
        }
    }
}
