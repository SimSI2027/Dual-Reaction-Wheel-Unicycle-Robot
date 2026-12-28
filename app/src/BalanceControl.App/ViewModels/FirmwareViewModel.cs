using System.Globalization;
using System.IO;
using System.Windows.Threading;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

/// <summary>
/// One value of the drive belt: what the robot uses, what the operator picked, and the button that sets it. The slider's
/// unit is the operator's (counts), <see cref="Wanted"/> is the robot's whole number.
/// </summary>
public sealed partial class BeltRow : ObservableObject
{
    private readonly double _perUnit;
    private readonly string _format;
    private readonly string _unit;
    private int? _inUse;

    public BeltRow(BeltValue which, string title, string explanation, double perUnit, double step, string format, string unit)
    {
        Which = which;
        Title = title;
        Explanation = explanation;
        Step = step;
        _perUnit = perUnit;
        _format = format;
        _unit = unit;
        var (min, max) = BeltSettings.Bounds(which);
        Minimum = min / perUnit;
        Maximum = max / perUnit;
        Value = BeltSettings.BuiltIn[which] / perUnit;
        BuiltInText = which == BeltValue.Slack
            ? $"Built in: {Text(BeltSettings.BuiltIn[which])} until 2.9.4; {Text(BeltSettings.BuiltInOf(300)[which])} from 3.0.0 on, which learns it by itself"
            : $"Built in: {Text(BeltSettings.BuiltIn[which])}";
    }

    public BeltValue Which { get; }

    public string Title { get; }

    public string Explanation { get; }

    public double Minimum { get; }

    public double Maximum { get; }

    public double Step { get; }

    public string BuiltInText { get; }

    /// <summary>The robot's own number for the slider's position.</summary>
    public int Wanted => (int)Math.Round(Value * _perUnit);

    [ObservableProperty] public partial double Value { get; set; }

    [ObservableProperty] public partial string ValueText { get; set; } = string.Empty;

    [ObservableProperty] public partial string InUseText { get; set; } = "Not read yet";

    [ObservableProperty] public partial string? Caution { get; set; }

    /// <summary>The robot would take it now, and it is another value than the one in use.</summary>
    [ObservableProperty] public partial bool CanSet { get; set; }

    public override string ToString() => $"{Title}: {InUseText}";

    partial void OnValueChanged(double value)
    {
        ValueText = Text(Wanted);
        Caution = Which == BeltValue.Slack && Wanted < 30
            ? "Below 3 counts the robot hardly knows its belt has slack: the drive wheel may chatter."
            : null;
    }

    /// <summary>Follows the robot. The slider moves only when the robot's value changed, so a pick is not lost.</summary>
    public void Show(int? inUse, bool allowed)
    {
        if (inUse != _inUse)
        {
            _inUse = inUse;
            InUseText = inUse is { } known ? $"In use: {Text(known)}" : "Not read yet";
            if (inUse is { } now)
            {
                Value = now / _perUnit;
            }
        }

        CanSet = allowed && inUse is { } used && used != Wanted;
    }

    private string Text(int value) => (value / _perUnit).ToString(_format, CultureInfo.CurrentCulture) + " " + _unit;
}

/// <summary>
/// The page "Firmware": which program the robot runs and its safety rules (<see cref="FirmwareReport"/>); with the
/// experimental support on, also every warning of an open firmware 2.x and its two drive belt settings. Everything goes through the safety controller; values are for this switch-on only.
/// </summary>
public sealed partial class FirmwareViewModel : ObservableObject
{
    private readonly SafetyController _safety;
    private readonly RecordingStore _recordings;
    private readonly DispatcherTimer _timer;

    public FirmwareViewModel(LiveStatus live, SafetyController safety, RecordingStore recordings)
    {
        Live = live;
        _recordings = recordings;
        _safety = safety;
        Rows =
        [
            new(BeltValue.Slack, "Slack of the belt",
                "How far the drive motor turns before the loose belt is tight again. The firmware closes that gap gently. Set it lower after the belt was tightened; 0 switches the gentle push off.",
                10, 0.5, "0.0", "counts"),
            new(BeltValue.MaxChange, "Largest change of the drive command",
                "How much the drive motor's power may change in one control step. Lower is softer on the belt, higher answers faster.",
                1, 10, "0", "PWM per step"),
        ];
        _timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(250) };
        _timer.Tick += (_, _) => Refresh();
        Refresh();
    }

    public LiveStatus Live { get; }

    public IReadOnlyList<BeltRow> Rows { get; }

    [ObservableProperty] public partial FirmwareReport Report { get; set; } = FirmwareReport.From(new SafetyStatus());

    /// <summary>The robot's flags, one line each.</summary>
    [ObservableProperty] public partial IReadOnlyList<string> Warnings { get; set; } = [];

    [ObservableProperty] public partial string WarningsNote { get; set; } = string.Empty;

    /// <summary>Why nothing can be set right now; null when it can.</summary>
    [ObservableProperty] public partial string? Blocked { get; set; }

    [ObservableProperty] public partial string? Message { get; set; }

    /// <summary>Its longest control step, from the last recording over USB.</summary>
    [ObservableProperty] public partial string LongestStep { get; set; } = NotReported;

    /// <summary>The length of its last soft start, from the same recording.</summary>
    [ObservableProperty] public partial string SoftStart { get; set; } = NotReported;

    [ObservableProperty] public partial string TimingSource { get; set; } = NoUsb;

    private const string NotReported = "not reported";

    internal const string NoUsb = "Bluetooth does not carry these two. They are in a recording over USB (stm32bc uni record); the last one of this robot is shown here.";

    /// <summary>The last recording over USB in the recordings' folder; read only, away from the user interface's thread.</summary>
    internal async Task ReadTimingAsync()
    {
        var found = await Task.Run(() =>
        {
            foreach (var file in _recordings.List().Where(f => f.Header.Source == "usb" && f.Header.ProfileId == UnicycleProfile.Instance.Id))
            {
                try
                {
                    return ((RecordingFile File, FirmwareTiming Timing)?)(file, FirmwareTiming.From(RecordingReader.Read(file.Path)));
                }
                catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or RecordingException)
                {
                    // Not readable: the one before it.
                }
            }

            return null;
        }).ConfigureAwait(true);
        (LongestStep, SoftStart, TimingSource) = found is { } last
            ? (last.Timing.StepText, last.Timing.SoftStartText, string.Create(CultureInfo.CurrentCulture, $"From the recording over USB of {last.File.Began:g}."))
            : (NotReported, NotReported, NoUsb);
    }

    /// <summary>Called by the page: polled only while it is visible.</summary>
    public void SetVisible(bool visible)
    {
        if (visible)
        {
            Message = null;
            Refresh();
            _ = ReadTimingAsync();
            _timer.Start();
        }
        else
        {
            _timer.Stop();
        }
    }

    [RelayCommand]
    private void Set(BeltRow? row)
    {
        if (row is not null)
        {
            Message = _safety.RequestBelt(row.Which, row.Wanted, "Firmware page").Message;
            Refresh();
        }
    }

    public void Refresh()
    {
        var status = _safety.Status;
        var firmware = status is { IsConnected: true } ? status.Firmware : null;
        var report = FirmwareReport.From(status);
        if (!report.SameAs(Report))
        {
            Report = report; // only when it changed: a screen reader keeps its place in the list
        }

        var read = firmware is { IsOpen: true, AllFlags: not null };
        var texts = read ? firmware!.FlagTexts : [];
        if (!texts.SequenceEqual(Warnings))
        {
            Warnings = texts;
        }

        WarningsNote = !status.IsConnected ? "Connect to a robot with open firmware 2.x."
            : firmware is null ? "Not read yet. It is read while the robot lies still."
            : !firmware.IsOpen ? $"This robot runs: {firmware.Name.ToLowerInvariant()}. This page is for open firmware 2.x only."
            : !read ? "Not read yet. It is read while the robot lies still."
            : texts.Count == 0 ? "Nothing to report."
            : "It reports:";
        Blocked = _safety.WhyNoBelt();
        foreach (var row in Rows)
        {
            row.Show(firmware?.Belt?[row.Which], Blocked is null);
        }
    }
}
