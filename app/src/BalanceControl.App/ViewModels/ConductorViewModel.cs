using System.Globalization;
using BalanceControl.App.Services;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Conductor;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

/// <summary>One step of the row of dots.</summary>
public sealed record ConductorStep(int Number, bool IsCurrent, StepOutcome Outcome)
{
    public bool IsDone => Outcome == StepOutcome.Done;

    public bool IsSkipped => Outcome == StepOutcome.Skipped && !IsCurrent;

    public string Spoken => $"Step {Number}, {(IsCurrent ? "now" : IsDone ? "done" : IsSkipped ? "left out" : "to come")}";
}

/// <summary>
/// The test conductor's page, its large "at the robot" view and the bar that stays when that view is put away. The buttons do what the
/// words do. Arming opens the normal arm dialog: the points can be confirmed by voice there, the arming itself needs the key.
/// </summary>
public sealed partial class ConductorViewModel : ObservableObject
{
    private readonly TestConductor _conductor;
    private readonly IVoice _voice;
    private readonly SettingsStore _settings;
    private readonly Navigator _navigator;
    private readonly BalancePointCheck _point;
    private readonly SessionRecorder _recorder;
    private readonly RecordingStore _recordings;
    private readonly System.Windows.Threading.DispatcherTimer _tick;
    private bool _loading;
    private bool _preparing;
    private string? _recording;
    private DateTime _heardUntil;

    public ConductorViewModel(LiveStatus live, TestConductor conductor, IVoice voice, SettingsStore settings, Navigator navigator, DriveViewModel drive,
        BalancePointCheck point, SessionRecorder recorder, RecordingStore recordings)
    {
        Live = live;
        Drive = drive;
        _conductor = conductor;
        _voice = voice;
        _settings = settings;
        _navigator = navigator;
        _point = point;
        _recorder = recorder;
        _recordings = recordings;
        _tick = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromMilliseconds(100) };
        _tick.Tick += (_, _) => Tick();
        settings.Changed += (_, _) => Load();
        var dispatcher = System.Windows.Threading.Dispatcher.CurrentDispatcher;
        conductor.Changed += (_, _) => dispatcher.BeginInvoke(Refresh);
        conductor.VoiceUsed += (_, e) => dispatcher.BeginInvoke(() => NoteVoice(e));
        Load();
        Refresh();
    }

    public LiveStatus Live { get; }

    /// <summary>For its Arm command, which opens the normal arm dialog.</summary>
    public DriveViewModel Drive { get; }

    public IReadOnlyList<TestScript> Scripts { get; } = TestScript.All;

    /// <summary>Switched on in the settings (Experimental).</summary>
    [ObservableProperty] public partial bool IsEnabled { get; set; }

    /// <summary>A script runs.</summary>
    [ObservableProperty] public partial bool IsRunning { get; set; }

    /// <summary>The large view is open.</summary>
    [ObservableProperty] public partial bool IsOpen { get; set; }

    /// <summary>A script runs and the large view is put away: the bar shows the step.</summary>
    [ObservableProperty] public partial bool ShowBar { get; set; }

    [ObservableProperty] public partial string ScriptTitle { get; set; } = string.Empty;

    [ObservableProperty] public partial string Progress { get; set; } = string.Empty;

    [ObservableProperty] public partial string Text { get; set; } = string.Empty;

    [ObservableProperty] public partial string? More { get; set; }

    [ObservableProperty] public partial string? Note { get; set; }

    [ObservableProperty] public partial string LastHeard { get; set; } = "Nothing heard yet";

    /// <summary>The word just heard and what the app did with it, for two seconds beside the instruction.</summary>
    [ObservableProperty] public partial string? HeardNow { get; set; }

    /// <summary>The script's steps as a row of dots.</summary>
    [ObservableProperty] public partial IReadOnlyList<ConductorStep> Steps { get; set; } = [];

    /// <summary>The step waits for ten seconds held still.</summary>
    [ObservableProperty] public partial bool WaitsForHold { get; set; }

    [ObservableProperty] public partial double HoldPercent { get; set; }

    [ObservableProperty] public partial string HoldText { get; set; } = string.Empty;

    /// <summary>The test came to its end: what was done takes the place of the instruction.</summary>
    [ObservableProperty] public partial bool IsFinished { get; set; }

    [ObservableProperty] public partial string ResultText { get; set; } = string.Empty;

    /// <summary>The steps that were left out, one a line; null when there were none.</summary>
    [ObservableProperty] public partial string? ResultSkipped { get; set; }

    [ObservableProperty] public partial string ResultRecording { get; set; } = string.Empty;

    /// <summary>The microphone is open.</summary>
    [ObservableProperty] public partial bool IsListening { get; set; }

    /// <summary>The last cue of a countdown start, for the large view; null without one.</summary>
    [ObservableProperty] public partial string? Countdown { get; set; }

    /// <summary>What ends the countdown.</summary>
    [ObservableProperty] public partial string CountdownStopHint { get; set; } = string.Empty;

    /// <summary>Why there is no speech, if there is none.</summary>
    [ObservableProperty] public partial string? VoiceProblem { get; set; }

    /// <summary>The confidence a word needs, in percent.</summary>
    [ObservableProperty] public partial double Threshold { get; set; }

    public double ThresholdMinimum => TestConductor.MinThreshold * 100;

    public double ThresholdMaximum => TestConductor.MaxThreshold * 100;

    /// <summary>Opens the speech engine early, so that its state can be shown before a test begins.</summary>
    public async Task PrepareAsync()
    {
        if ((IsEnabled || _settings.Current.CountdownStart || _settings.Current.BenchDay) && _voice is WindowsVoice windows)
        {
            await windows.PrepareAsync().ConfigureAwait(true);
            Refresh();
        }
    }

    partial void OnThresholdChanged(double value)
    {
        if (!_loading)
        {
            _settings.Update(s => s with { VoiceThreshold = (int)Math.Round(value) });
        }
    }

    partial void OnIsOpenChanged(bool value) => ShowBar = IsRunning && !value;

    partial void OnIsRunningChanged(bool value) => ShowBar = value && !IsOpen;

    [RelayCommand]
    private async Task BeginAsync(TestScript? script)
    {
        if (script is null || !IsEnabled)
        {
            return;
        }

        // The Drive page stays underneath: only there do keys drive, and leaving it disarms.
        _navigator.Navigate(typeof(DrivePage));
        IsOpen = true;
        _recording = null;
        _conductor.Begin(script);
        Refresh();
        await PrepareAsync().ConfigureAwait(true);
    }

    [RelayCommand]
    private void Done() => _conductor.Do(VoiceCommand.Done, "button");

    [RelayCommand]
    private void Repeat() => _conductor.Do(VoiceCommand.Repeat, "button");

    [RelayCommand]
    private void Skip() => _conductor.Do(VoiceCommand.Skip, "button");

    [RelayCommand]
    private void Back() => _conductor.Do(VoiceCommand.Back, "button");

    [RelayCommand]
    private void SayStatus() => _conductor.Do(VoiceCommand.Status, "button");

    [RelayCommand]
    private void End()
    {
        _conductor.End("ended by the operator");
        IsOpen = false;
    }

    /// <summary>Shows the Drive page; the script goes on.</summary>
    [RelayCommand]
    private void Hide() => IsOpen = false;

    [RelayCommand]
    private void Open()
    {
        _navigator.Navigate(typeof(DrivePage));
        IsOpen = true;
    }

    private void Load()
    {
        _loading = true;
        var s = _settings.Current;
        IsEnabled = s.TestConductor;
        Threshold = s.VoiceThreshold;
        if ((s.CountdownStart || s.BenchDay) && !_preparing)
        {
            _preparing = true;
            _ = PrepareAsync(); // early: opening the engine takes a second or two, and a count cannot wait for it
        }

        _conductor.Threshold = s.VoiceThreshold / 100.0;
        _loading = false;
        if (!s.TestConductor && _conductor.View.Active)
        {
            _conductor.End("the test conductor was switched off");
            IsOpen = false;
        }
    }

    private void NoteVoice(VoiceEvent e)
    {
        if (e.Direction == "heard")
        {
            if (e.Effect is { } effect)
            {
                HeardNow = $"Heard \u201C{e.Text}\u201D: {effect}";
                _heardUntil = DateTime.UtcNow + HeardFor;
                _tick.Start();
            }

            LastHeard = $"Heard \"{e.Text}\", {e.Confidence:P0} sure{(e.Taken ? string.Empty : ", not used")}";
        }
    }

    private static readonly TimeSpan HeardFor = TimeSpan.FromSeconds(2);

    /// <summary>Runs only while a word is shown or a hold is waited for.</summary>
    private void Tick()
    {
        if (HeardNow is not null && DateTime.UtcNow >= _heardUntil)
        {
            HeardNow = null;
        }

        if (WaitsForHold)
        {
            var held = _point.Held();
            HoldPercent = held * 100;
            HoldText = held >= 1 ? "Held long enough: say done." : string.Create(CultureInfo.CurrentCulture, $"Held still: {Math.Floor(held * 10):0} of 10 s");
        }
        else if (HeardNow is null)
        {
            _tick.Stop();
        }
    }

    private void RefreshSteps(ConductorView view)
    {
        ConductorStep[] steps = view.Finished is { } over
            ? [.. over.Outcomes.Select((o, i) => new ConductorStep(i + 1, false, o))]
            : [.. view.Outcomes.Select((o, i) => new ConductorStep(i + 1, i == view.Index, o))];
        if (steps.Length > 0 && !steps.SequenceEqual(Steps))
        {
            Steps = steps;
        }

        WaitsForHold = view is { Confirming: false, Step.Check: StepCheck.RecordPoint };
        if (WaitsForHold)
        {
            _tick.Start();
        }

        if (view.Script is not null)
        {
            // The robot is switched off before the end, and its recording is closed by then: the name is kept from before.
            _recording = _recorder.Began is { } began ? _recordings.NameOf(began) ?? _recording : _recording;
        }

        if (view.Finished is { } result && !IsFinished)
        {
            var skipped = result.Skipped;
            ResultText = $"{result.Done} of {result.Script.Steps.Count} steps done{(skipped.Count == 0 ? ", none left out" : $", {skipped.Count} left out")}.";
            ResultSkipped = skipped.Count == 0 ? null : string.Join(Environment.NewLine, skipped.Select(s => s.Say));
            ResultRecording = _recording is { } name ? $"Recording: {name}" : "No recording: the robot was not connected, or recording is off.";
            IsFinished = true;
            IsOpen = true;
        }
        else if (view.Finished is null)
        {
            IsFinished = false;
        }
    }

    private void Refresh()
    {
        var view = _conductor.View;
        RefreshSteps(view);
        IsRunning = view.Script is not null;
        ScriptTitle = (view.Script ?? view.Finished?.Script)?.Title ?? string.Empty;
        Progress = view.Progress;
        Text = view.Text;
        More = view.More;
        Note = view.Note;
        VoiceProblem = _voice.Problem;
        IsListening = view.Listening && _voice.CanHear;
        Countdown = view.Countdown;
        CountdownStopHint = _voice.CanHear
            ? "Space, Esc, STOP or the word \u201Cstop\u201D end it at once. Nothing you say can start it."
            : "Space, Esc or STOP end it at once. The app cannot hear you.";
    }
}
