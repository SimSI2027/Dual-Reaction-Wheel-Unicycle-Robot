using System.Globalization;
using System.Windows.Input;
using System.Windows.Threading;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.App.Views.Dialogs;
using BalanceControl.Core.Conductor;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Wpf.Ui.Controls;

namespace BalanceControl.App.ViewModels;

public sealed record ModeReadiness(string Title, string Text, Tone Tone)
{
    /// <summary>What screen readers announce for a readiness pill.</summary>
    public override string ToString() => $"{Title}: {Text}";
}

public sealed partial class DriveViewModel : ObservableObject
{
    private readonly SafetyController _safety;
    private readonly SettingsStore _settings;
    private readonly DialogService _dialogs;
    private readonly TestConductor _conductor;
    private readonly DispatcherTimer _readinessTimer;

    public DriveViewModel(LiveStatus live, BalanceViewModel balance, RunViewModel run, SafetyController safety, SettingsStore settings, InputService input, DialogService dialogs, TestConductor conductor)
    {
        Live = live;
        Balance = balance;
        Run = run;
        Input = input;
        _safety = safety;
        _settings = settings;
        _dialogs = dialogs;
        _conductor = conductor;
        _settings.Changed += (_, _) => LoadSettings();
        Run.FlightBegun += (_, _) => ArmCommand.Execute(null); // the flight's one click opens the checklist, once
        _readinessTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(250) };
        _readinessTimer.Tick += (_, _) =>
        {
            RefreshReadiness();
            Run.Refresh();
        };
        LoadSettings();
        RefreshReadiness();
    }

    public LiveStatus Live { get; }

    /// <summary>Balance health and the start guide (shared with the Dashboard).</summary>
    public BalanceViewModel Balance { get; }

    /// <summary>Supervised verification, the balance point and Start (only for robots that have a start).</summary>
    public RunViewModel Run { get; }

    public InputService Input { get; }

    [ObservableProperty] public partial double Speed { get; set; }

    [ObservableProperty] public partial double SpeedMinimum { get; set; }

    [ObservableProperty] public partial double SpeedMaximum { get; set; }

    [ObservableProperty] public partial double SpeedStep { get; set; }

    [ObservableProperty] public partial bool CanChangeSpeed { get; set; }

    [ObservableProperty] public partial string SpeedNote { get; set; } = string.Empty;

    [ObservableProperty] public partial string ForwardKey { get; set; } = "W";

    [ObservableProperty] public partial string BackKey { get; set; } = "S";

    [ObservableProperty] public partial string LeftKey { get; set; } = "A";

    [ObservableProperty] public partial string RightKey { get; set; } = "D";

    /// <summary>Shown while a direction is pressed although nothing can move.</summary>
    [ObservableProperty] public partial string DisarmedHint { get; set; } = string.Empty;

    [ObservableProperty] public partial string? ArmMessage { get; set; }

    /// <summary>Connected to a robot that can be commanded: the arm dialog may open.</summary>
    [ObservableProperty] public partial bool CanOpenArm { get; set; }

    [ObservableProperty] public partial IReadOnlyList<ModeReadiness> Readiness { get; set; } = [];

    /// <summary>Called by the page: readiness is only polled while it is visible.</summary>
    public void SetVisible(bool visible)
    {
        if (visible)
        {
            RefreshReadiness();
            Run.Refresh();
            _readinessTimer.Start();
        }
        else
        {
            _readinessTimer.Stop();
        }
    }

    partial void OnSpeedChanged(double value)
    {
        var hundredths = (int)Math.Round(value * 100);
        if (hundredths != _settings.Current.Speed && CanChangeSpeed)
        {
            _settings.Update(s => s with { Speed = hundredths });
        }
    }

    [RelayCommand]
    private async Task ArmAsync()
    {
        if (_safety.IsArmed)
        {
            return;
        }

        ArmMessage = null;
        using var content = new ArmDialogViewModel(_safety, Live.Profile);
        if (_conductor.View.Script is not null)
        {
            content.ReadBy(_conductor); // the operator holds the robot: the points are read out and confirmed one by one
        }

        var dialog = new ContentDialog
        {
            Title = "Arm for driving",
            Content = new ArmDialogView { DataContext = content },
            IsFooterVisible = false,
            DialogMaxWidth = (double)System.Windows.Application.Current.FindResource("Size.Dialog") + 120,
        };
        var result = await _dialogs.ShowAsync(dialog).ConfigureAwait(true);
        if (result != ContentDialogResult.Primary || !content.CanArm || content.SelectedMode is null)
        {
            return;
        }

        var arm = _safety.Arm(content.SelectedMode.Info.Mode, confirmed: content.AllChecked);
        ArmMessage = arm.Success ? null : arm.Message;
        Live.Refresh();
    }

    /// <summary>The page's large STOP: sends stop at once and disarms, like the status bar STOP.</summary>
    [RelayCommand]
    private void Stop()
    {
        _safety.EmergencyStop("STOP button");
        Live.Refresh();
    }

    [RelayCommand]
    private void Disarm()
    {
        _safety.Disarm();
        Live.Refresh();
    }

    private void LoadSettings()
    {
        var s = _settings.Current;
        ForwardKey = KeyName(s.Keys.Forward);
        BackKey = KeyName(s.Keys.Back);
        LeftKey = KeyName(s.Keys.Left);
        RightKey = KeyName(s.Keys.Right);
        Live.SceneFromBehind = s.SceneFromBehind;
        if (!Live.HasSpeed)
        {
            return; // this robot has one fixed speed; the slider is hidden and keeps the other robot's values
        }

        var caps = Live.Profile.Caps;
        CanChangeSpeed = s.AllowUnverifiedSpeeds;
        SpeedStep = caps.SpeedStep / 100.0;
        SpeedMinimum = caps.MinSelectableSpeed / 100.0;
        SpeedMaximum = (s.AllowUnverifiedSpeeds ? s.SpeedLimit : caps.VerifiedSpeed) / 100.0;
        Speed = (s.AllowUnverifiedSpeeds ? s.Speed : caps.VerifiedSpeed) / 100.0;
        SpeedNote = s.AllowUnverifiedSpeeds
            ? string.Create(CultureInfo.CurrentCulture, $"Other speeds are allowed, up to {DriveCommand.FormatValue(s.SpeedLimit)}. Only {DriveCommand.FormatValue(caps.VerifiedSpeed)} has been tested on the bike.")
            : string.Create(CultureInfo.CurrentCulture, $"Only the tested speed, {DriveCommand.FormatValue(caps.VerifiedSpeed)}, is sent. Other speeds can be allowed in Settings.");
    }

    private void RefreshReadiness()
    {
        CanOpenArm = Live.IsConnected && Live.CanCommand;
        DisarmedHint = !Live.IsConnected ? "Not connected, so the direction keys do nothing. Connect to a robot first."
            : !Live.CanCommand ? "This robot is monitor only, so the direction keys do nothing."
            : "Not armed, so the direction keys do nothing. Press Arm first.";
        Readiness = [.. Live.Profile.Modes.Select(m =>
        {
            var r = _safety.CheckReadiness(m.Mode);
            return r.CanArm
                ? new ModeReadiness(m.Title, "Ready", Tone.Safe)
                : new ModeReadiness(m.Title, $"needs \u201C{r.FirstFailure!.Title.ToLowerInvariant()}\u201D", Tone.Neutral);
        })];
    }

    public static string KeyName(Key key) => key switch
    {
        >= Key.D0 and <= Key.D9 => ((int)(key - Key.D0)).ToString(CultureInfo.InvariantCulture),
        Key.OemComma => ",",
        Key.OemPeriod => ".",
        Key.OemMinus => "-",
        Key.OemPlus => "+",
        Key.OemQuestion => "/",
        Key.OemSemicolon => ";",
        Key.OemQuotes => "'",
        Key.OemOpenBrackets => "[",
        Key.OemCloseBrackets => "]",
        _ => key.ToString(),
    };
}
