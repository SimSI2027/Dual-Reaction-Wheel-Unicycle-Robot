using System.Collections.ObjectModel;
using System.Windows.Threading;
using BalanceControl.App.Controls;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;

namespace BalanceControl.App.ViewModels;

public sealed partial class CheckItem(string text) : ObservableObject
{
    public string Text { get; } = text;

    public override string ToString() => Text;

    [ObservableProperty] public partial bool IsChecked { get; set; }
}

public sealed record ReadinessRow(string Title, string Detail, bool Passed)
{
    public Tone Tone => Passed ? Tone.Safe : Tone.Critical;

    public override string ToString() => $"{Title}: {Detail}";
}

public sealed partial class ModeOption : ObservableObject
{
    public ModeOption(ModeInfo info)
    {
        Info = info;
        Checklist = [.. info.Checklist.Select(t => new CheckItem(t))];
    }

    public ModeInfo Info { get; }

    public string Title => Info.Title;

    public string Summary => Info.Summary;

    public override string ToString() => Title;

    public ObservableCollection<CheckItem> Checklist { get; }

    [ObservableProperty] public partial bool IsSelected { get; set; }
}

/// <summary>
/// The arm dialog: pick Bench or Floor, see every readiness check live, and tick the mode's
/// checklist. Arm is enabled only when the checklist is ticked and every check passes.
/// </summary>
public sealed partial class ArmDialogViewModel : ObservableObject, IDisposable
{
    private readonly SafetyController _safety;
    private readonly DispatcherTimer _timer;
    private int _linkSession;

    public ArmDialogViewModel(SafetyController safety, IDeviceProfile profile)
    {
        _safety = safety;
        Intro = profile.Balance is null
            ? $"Where is the {profile.ShortName}? The safety checks depend on it. Nothing moves until you press a direction."
            : $"Confirm each point, next to the {profile.ShortName}. Nothing is sent until you press Start.";
        _linkSession = safety.LinkSession;
        Modes = [.. profile.Modes.Select(m => new ModeOption(m))];
        foreach (var mode in Modes)
        {
            mode.PropertyChanged += (s, e) =>
            {
                if (e.PropertyName == nameof(ModeOption.IsSelected) && s is ModeOption { IsSelected: true } picked)
                {
                    SelectedMode = picked;
                }
            };
            foreach (var item in mode.Checklist)
            {
                item.PropertyChanged += (_, _) => Refresh();
            }
        }

        Modes[0].IsSelected = true;
        _timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(250) };
        _timer.Tick += (_, _) => Refresh();
        _timer.Start();
        Refresh();
    }

    public IReadOnlyList<ModeOption> Modes { get; }

    public string Intro { get; }

    public ObservableCollection<ReadinessRow> Checks { get; } = [];

    [ObservableProperty] public partial ModeOption? SelectedMode { get; set; }

    [ObservableProperty] public partial bool CanArm { get; set; }

    [ObservableProperty] public partial string Summary { get; set; } = string.Empty;

    public bool AllChecked => SelectedMode?.Checklist.All(c => c.IsChecked) == true;

    public void Dispose() => _timer.Stop();

    partial void OnSelectedModeChanged(ModeOption? value)
    {
        foreach (var mode in Modes)
        {
            mode.IsSelected = ReferenceEquals(mode, value);
        }

        Refresh();
    }

    private void Refresh()
    {
        if (SelectedMode is null)
        {
            CanArm = false;
            return;
        }

        // A link that dropped (even if it came back) ends what was confirmed: the robot may have
        // moved or been picked up in between, so every point is asked again.
        var session = _safety.LinkSession;
        if (session != _linkSession)
        {
            _linkSession = session;
            foreach (var item in Modes.SelectMany(m => m.Checklist))
            {
                item.IsChecked = false;
            }
        }

        var readiness = _safety.CheckReadiness(SelectedMode.Info.Mode);
        var rows = readiness.Checks.Select(c => new ReadinessRow(c.Title, c.Detail, c.Passed)).ToList();
        if (!rows.SequenceEqual(Checks))
        {
            Checks.Clear();
            foreach (var row in rows)
            {
                Checks.Add(row);
            }
        }

        CanArm = readiness.CanArm && AllChecked;
        Summary = !readiness.CanArm
            ? $"Not ready: {readiness.FirstFailure!.Title.ToLowerInvariant()}."
            : AllChecked ? "Ready to arm." : "Confirm each point to arm.";
    }
}
