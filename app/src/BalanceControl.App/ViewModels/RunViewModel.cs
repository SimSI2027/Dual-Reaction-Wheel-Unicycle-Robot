using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Wpf.Ui.Controls;

namespace BalanceControl.App.ViewModels;

/// <summary>One choice of how long a run may last.</summary>
public sealed partial class RunLimitOption(TimeSpan limit, Action<TimeSpan> pick) : ObservableObject
{
    public TimeSpan Limit { get; } = limit;

    public string Label { get; } = string.Create(CultureInfo.CurrentCulture, $"{limit.TotalSeconds:0} s");

    [ObservableProperty] public partial bool IsSelected { get; set; }

    public override string ToString() => Label;

    partial void OnIsSelectedChanged(bool value)
    {
        if (value)
        {
            pick(Limit);
        }
    }
}

/// <summary>One turn by angle an open firmware can be asked for.</summary>
public sealed partial class TurnOption(int tenths) : ObservableObject
{
    public int Tenths { get; } = tenths;

    public string Label { get; } = string.Create(CultureInfo.CurrentCulture, $"{(tenths > 0 ? "←" : "→")} {Math.Abs(tenths) / 10}°");

    public string Name { get; } = string.Create(CultureInfo.CurrentCulture, $"Turn {(tenths > 0 ? "left" : "right")} by {Math.Abs(tenths) / 10} degrees");

    [ObservableProperty] public partial bool IsPossible { get; set; }

    /// <summary>Why not, for the tooltip; otherwise what it does.</summary>
    [ObservableProperty] public partial string Hint { get; set; } = string.Empty;

    public override string ToString() => Name;
}

/// <summary>
/// The run panel of the Drive page, for a robot that is started by command: supervised verification,
/// the balance-point check, the run length and Start. Everything goes through the safety controller,
/// which refuses with a reason whatever is not allowed.
/// </summary>
public sealed partial class RunViewModel : ObservableObject
{
    private readonly SafetyController _safety;
    private readonly BalancePointCheck _point;
    private readonly DialogService _dialogs;
    private readonly FlightApprovalStore _flightApproval;

    public RunViewModel(LiveStatus live, SafetyController safety, BalancePointCheck point, DialogService dialogs, SoundCheckViewModel sound, FlightApprovalStore flightApproval)
    {
        Live = live;
        Sound = sound;
        _safety = safety;
        _point = point;
        _dialogs = dialogs;
        _flightApproval = flightApproval;
        Refresh();
    }

    public LiveStatus Live { get; }

    public SoundCheckViewModel Sound { get; }

    /// <summary>Start by itself once it is held still; only with supervised verification on.</summary>
    public bool AutoStart
    {
        get => Live.AutoStart;
        set
        {
            _safety.SetAutoStart(value);
            Live.Refresh();
            OnPropertyChanged();
        }
    }

    /// <summary>
    /// The next runs play the bench day's test pattern by themselves (owner's approval, 2026-12-21). The safety controller refuses with the
    /// reason; Space, Esc, B and every stop end it at once, a direction key takes over.
    /// </summary>
    public bool PlayPattern
    {
        get => Live.PatternName == TestPattern.BenchDay6.Name;
        set => Switch(TestPattern.BenchDay6, value);
    }

    /// <summary>
    /// The next runs play the data day's pattern by themselves. It is not approved for good: the safety controller refuses it until the
    /// owner typed its sentence with today's date (<see cref="ApproveDataDayCommand"/>). The same gates and stops as the other pattern.
    /// </summary>
    public bool PlayDataDay
    {
        get => Live.PatternName == TestPattern.DataDay.Name;
        set => Switch(TestPattern.DataDay, value);
    }

    /// <summary>What the owner types today to approve the data day's pattern.</summary>
    public string DataDaySentence => TestPattern.DataDay.ApprovalFor(DateOnly.FromDateTime(DateTime.Now)) ?? string.Empty;

    /// <summary>The steps of the data day's pattern, for the tooltip.</summary>
    public string DataDaySteps { get; } = "After your hands let go: " + string.Join(", ", TestPattern.DataDay.Steps.Select(s => s.Text)) + ", stop. Space, Esc or B stops it at once; a direction key takes over.";

    public bool DataDayApproved => _safety.IsPatternApproved(TestPattern.DataDay);

    /// <summary>What the owner typed as approval; never saved.</summary>
    [ObservableProperty] public partial string DataDayTyped { get; set; } = string.Empty;

    /// <summary>Whether the typed approval was taken.</summary>
    [ObservableProperty] public partial string? DataDayMessage { get; set; }

    [RelayCommand]
    private void ApproveDataDay()
    {
        var result = _safety.ApprovePattern(TestPattern.DataDay, DataDayTyped);
        DataDayMessage = result.Message;
        if (result.Success)
        {
            DataDayTyped = string.Empty;
        }

        OnPropertyChanged(nameof(DataDayApproved));
    }

    // ---- the patterns of a flight day (owner's order F7, 2026-12-23; open firmware 2.3.0) ----

    /// <summary>The runs of docs/firmware/history/FLIGHT-1.md that play themselves, in its order.</summary>
    public IReadOnlyList<string> FlightPatterns { get; } = [.. TestPattern.Flight.Select(p => p.Name)];

    /// <summary>Which of them the switch below plays.</summary>
    public string FlightChoice
    {
        get;
        set
        {
            if (field == value || value is null)
            {
                return;
            }

            if (PlayFlight)
            {
                Switch(Chosen, false); // the one that was on goes off first
            }

            field = value;
            OnPropertyChanged();
            OnPropertyChanged(nameof(PlayFlight));
            OnPropertyChanged(nameof(FlightSteps));
        }
    } = TestPattern.Flight[0].Name;

    private TestPattern Chosen => TestPattern.Flight.First(p => p.Name == FlightChoice);

    /// <summary>
    /// The next runs play the chosen flight pattern by themselves. The safety controller refuses it for a firmware before 2.3.0 and until the
    /// owner typed the flight day's sentence with today's date. The same gates and stops as every pattern.
    /// </summary>
    public bool PlayFlight
    {
        get => Live.PatternName == FlightChoice;
        set => Switch(Chosen, value);
    }

    /// <summary>What the owner types today: one sentence covers every pattern of the flight day.</summary>
    public string FlightSentence => Chosen.ApprovalFor(DateOnly.FromDateTime(DateTime.Now)) ?? string.Empty;

    public string FlightSteps => "After your hands let go: " + string.Join(", ", Chosen.Steps.Select(s => s.Text)) + ", stop. " + (Chosen.DropsLink
        ? "The app drops its own Bluetooth link in it on purpose: in those seconds Space is kept and sent when the link is back, and only the power switch stops it at once."
        : "Space or Esc stops it at once; a direction key takes over.");

    public bool FlightApproved => _safety.IsPatternApproved(Chosen);

    /// <summary>What the owner typed as approval. Kept until midnight once it was taken (F8): <see cref="FlightApprovalStore"/>.</summary>
    [ObservableProperty] public partial string FlightTyped { get; set; } = string.Empty;

    [ObservableProperty] public partial string? FlightMessage { get; set; }

    [RelayCommand]
    private void ApproveFlight()
    {
        var typed = FlightTyped;
        var result = _safety.ApprovePattern(Chosen, typed);
        FlightMessage = result.Success ? "Approved for today. It holds until midnight, also when the app is started again." : result.Message;
        if (result.Success)
        {
            FlightTyped = string.Empty;
            _flightApproval.Keep(typed);
        }

        OnPropertyChanged(nameof(FlightApproved));
    }

    /// <summary>Raised when the flight was switched on: the Drive page opens its arming dialog, the one checklist of the flight.</summary>
    public event EventHandler? FlightBegun;

    public string FlyTheDayLabel => Live.FlightOn ? "End the flight" : "Fly the day";

    /// <summary>The drive's PWM for the rest of the flight (flight 12): the button says the one it would change to.</summary>
    public string RestPwmLabel => _safety.RestPwm == 20 ? "The rest at 10 kHz" : "The rest at 20 kHz";

    [RelayCommand]
    private void ChangeRestPwm()
    {
        _safety.ChooseRestPwm(_safety.RestPwm == 20 ? 10 : 20);
        OnPropertyChanged(nameof(RestPwmLabel));
    }

    /// <summary>The flight asks for 50 readings a second (the owner's order for flight 4). On unless he switches it off for a flight.</summary>
    [ObservableProperty] public partial bool FlightFifty { get; set; } = true;

    public string FlyTheDayHelp => "One click and the checklist once; then it runs itself. It flies "
        + string.Join(", ", TestPattern.FlightDay.Select(p => p.Name[(p.Name.IndexOf(": ", StringComparison.Ordinal) + 2)..])) + "; each run lasts five to eleven minutes, one start each, in blocks that the app says aloud; every block ends at home. After a fall the run goes on at its next block: you only stand the robot up and let go. After each run the app says its score, orders done right out of 100. Run B is the limit run, in which falls are the purpose: the hard stop, the long lean, the circle at speed, the tightest circle and the catch on the spot each get harder step by step until a trick has failed twice, and the run is over after twelve falls; the app says what each held, and the free ride then leans at 80 per cent of it. After the three the free ride is flown again until the battery is low. Space stops a run and ends the flight. It needs firmware 3.7.0. " + SafetyController.LostLinkPoint;

    /// <summary>
    /// The flight that runs itself (the owner's order F8): the list of docs/firmware/history/FLIGHT-12.md, one run after the other, with no question
    /// between them. The safety controller refuses it without the day's sentence, supervised verification and an open firmware with laws.
    /// </summary>
    [RelayCommand]
    private void FlyTheDay()
    {
        if (Live.FlightOn)
        {
            _safety.EndFlight();
            FlightMessage = null;
        }
        else
        {
            var (list, again) = TestPattern.FlightFrom(FlightChoice);
            var result = _safety.BeginFlight(list, again, FlightFifty);
            FlightMessage = result.Message;
            if (result.Success)
            {
                FlightBegun?.Invoke(this, EventArgs.Empty);
            }
        }

        Live.Refresh();
        Refresh();
    }

    public string GyroLabel => Live.GyroCalibrating ? "End the calibration" : "Calibrate the gyro at a wall";

    /// <summary>Why the calibration of the gyro did not begin.</summary>
    [ObservableProperty] public partial string? GyroMessage { get; set; }

    /// <summary>
    /// The calibration of the gyro at a wall, led by the app's voice (open firmware 2.9.3 on; the owner's order F17). It arms nothing and moves
    /// nothing: the safety controller listens, and tells the robot the scale once at its end. Flight 6's day does the same by itself.
    /// </summary>
    [RelayCommand]
    private void CalibrateGyro()
    {
        if (Live.GyroCalibrating)
        {
            _safety.EndGyroCalibration("button");
            GyroMessage = null;
        }
        else
        {
            var result = _safety.CalibrateGyro("button");
            GyroMessage = result.Success ? null : result.Message;
        }

        Live.Refresh();
        Refresh();
    }

    private void Switch(TestPattern pattern, bool on)
    {
        if (!on && Live.PatternName != pattern.Name)
        {
            return; // the other pattern's switch went off because this one came on
        }

        var result = _safety.SetPattern(on ? pattern : null);
        PatternMessage = result.Success ? null : result.Message;
        Live.Refresh();
        Refresh();
    }

    /// <summary>Why the test pattern was not switched on.</summary>
    [ObservableProperty] public partial string? PatternMessage { get; set; }

    [ObservableProperty] public partial string PointSummary { get; set; } = string.Empty;

    [ObservableProperty] public partial Tone PointTone { get; set; }

    /// <summary>Why the last measurement was not taken.</summary>
    [ObservableProperty] public partial string? PointMessage { get; set; }

    [ObservableProperty] public partial string? Message { get; set; }

    /// <summary>What the bench day setting does in every run, and whether the app can speak and hear here.</summary>
    [ObservableProperty] public partial string BenchDayText { get; set; } = string.Empty;

    [ObservableProperty] public partial IReadOnlyList<RunLimitOption> Limits { get; set; } = [];

    public void Refresh()
    {
        OnPropertyChanged(nameof(FlyTheDayLabel));
        OnPropertyChanged(nameof(GyroLabel));
        OnPropertyChanged(nameof(AutoStart)); // it goes off with the link
        OnPropertyChanged(nameof(PlayPattern));
        OnPropertyChanged(nameof(PlayDataDay));
        OnPropertyChanged(nameof(DataDayApproved));
        OnPropertyChanged(nameof(DataDaySentence));
        OnPropertyChanged(nameof(PlayFlight));
        OnPropertyChanged(nameof(FlightApproved));
        OnPropertyChanged(nameof(FlightSentence));
        BenchDayText = $"{BenchDay.Text} {Sound.BenchDayVoice}";
        var report = _point.Evaluate();
        PointSummary = report.Summary;
        PointTone = report.Verdict switch
        {
            BalancePointVerdict.Good => Tone.Safe,
            BalancePointVerdict.Marginal => Tone.Caution,
            BalancePointVerdict.NoStart => Tone.Critical,
            _ => Tone.Neutral,
        };
        var allowed = Live.Profile.Balance?.RunLimits ?? [];
        if (!allowed.SequenceEqual(Limits.Select(l => l.Limit)))
        {
            Limits = [.. allowed.Select(l => new RunLimitOption(l, t => _safety.SetRunLimit(t)))];
        }

        if (Live.HasTurns)
        {
            foreach (var turn in Turns)
            {
                var why = _safety.WhyNoTurn(turn.Tenths);
                turn.IsPossible = why is null;
                turn.Hint = why ?? $"{turn.Name}, on the spot. Any direction key ends it, Space or Esc stops the robot.";
            }
        }

        var current = _safety.Status.RunLimit;
        foreach (var option in Limits)
        {
            option.IsSelected = option.Limit == current; // also after a new link went back to the shortest
        }
    }

    /// <summary>What the last click on a zero command led to.</summary>
    [ObservableProperty] public partial string? ZeroMessage { get; set; }

    /// <summary>The balance zero from the next five seconds. The safety controller refuses with the reason.</summary>
    [RelayCommand]
    private void CalibrateZero()
    {
        ZeroMessage = _safety.RequestCalibration("button").Message;
        Live.Refresh();
    }

    /// <summary>The factory zeros again. Only disarmed and lying still: the safety controller decides.</summary>
    [RelayCommand]
    private void FactoryZero()
    {
        ZeroMessage = _safety.RequestFactoryZero("button").Message;
        Live.Refresh();
    }

    /// <summary>Largest left turn first, largest right turn last: the buttons lie as the robot turns.</summary>
    public IReadOnlyList<TurnOption> Turns { get; } = [.. SafetyController.TurnAngles.OrderDescending().Select(t => new TurnOption(t))];

    /// <summary>Why the last turn by angle was not sent.</summary>
    [ObservableProperty] public partial string? TurnMessage { get; set; }

    /// <summary>A turn by angle. The safety controller refuses with the reason.</summary>
    [RelayCommand]
    private void Turn(TurnOption? option)
    {
        if (option is not null)
        {
            var result = _safety.RequestTurn(option.Tenths, "button");
            TurnMessage = result.Success ? null : result.Message;
            Live.Refresh();
        }
    }

    /// <summary>Why "come home" was not taken.</summary>
    [ObservableProperty] public partial string? HomeMessage { get; set; }

    /// <summary>Open firmware 2.5.0: from wherever it stands, back to where the hands let go, facing as it did then. The safety controller refuses with the reason.</summary>
    [RelayCommand]
    private void ComeHome()
    {
        var result = _safety.ComeHome("button");
        HomeMessage = result.Success ? null : result.Message;
        Live.Refresh();
    }

    [RelayCommand]
    private void EndTurn()
    {
        _safety.EndTurn("button");
        Live.Refresh();
    }

    [RelayCommand]
    private async Task ToggleSupervisedAsync()
    {
        Message = null;
        if (Live.SupervisedOn)
        {
            _safety.SetSupervised(false);
            Live.Refresh();
            return;
        }

        var session = _safety.LinkSession;
        var dialog = new ContentDialog
        {
            Title = "Supervised verification",
            Content = new System.Windows.Controls.TextBlock
            {
                Text = $"{Live.CommandNote}\n\n" +
                    $"Turn this on only while you stand next to the {Live.Noun} and can reach its power switch. " +
                    "If anything goes wrong: let go, step back, let it fall, never catch it. Switch it off once it is down.\n\n" +
                    "It goes off again when the connection ends.",
                TextWrapping = TextWrapping.Wrap,
                MaxWidth = (double)Application.Current.FindResource("Size.Dialog"),
                Style = (Style)Application.Current.FindResource("Text.Body"),
            },
            PrimaryButtonText = "I am next to it: turn it on",
            PrimaryButtonAppearance = ControlAppearance.Caution,
            CloseButtonText = "Cancel",
            DefaultButton = ContentDialogButton.Close,
        };
        var answer = await _dialogs.ShowAsync(dialog).ConfigureAwait(true);
        if (answer == ContentDialogResult.Primary)
        {
            // A link that dropped while the question was open ends what was confirmed.
            var result = _safety.SetSupervised(true, confirmed: session == _safety.LinkSession);
            Message = result.Success ? null : result.Message;
        }

        Live.Refresh();
    }

    [RelayCommand]
    private void RecordPoint()
    {
        PointMessage = _point.Record();
        Refresh();
    }

    [RelayCommand]
    private void ClearPoints()
    {
        _point.Clear();
        PointMessage = null;
        Refresh();
    }

    [RelayCommand]
    private void Start()
    {
        if (_safety.Status.Countdown)
        {
            _safety.BeginCountdown(CountdownPress.StartButton);
        }
        else
        {
            _safety.RequestStart("Start button");
        }

        Live.Refresh();
    }
}
