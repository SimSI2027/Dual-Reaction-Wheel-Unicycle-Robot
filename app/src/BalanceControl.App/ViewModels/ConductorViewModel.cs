using BalanceControl.App.Services;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Conductor;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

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
    private bool _loading;
    private bool _preparing;

    public ConductorViewModel(LiveStatus live, TestConductor conductor, IVoice voice, SettingsStore settings, Navigator navigator, DriveViewModel drive)
    {
        Live = live;
        Drive = drive;
        _conductor = conductor;
        _voice = voice;
        _settings = settings;
        _navigator = navigator;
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
            LastHeard = $"Heard \"{e.Text}\", {e.Confidence:P0} sure{(e.Taken ? string.Empty : ", not used")}";
        }
    }

    private void Refresh()
    {
        var view = _conductor.View;
        IsRunning = view.Script is not null;
        ScriptTitle = view.Script?.Title ?? string.Empty;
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
