using System.Globalization;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.Core.Conductor;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

/// <summary>
/// The sound check before the first count of a session: the app says one word, the owner answers at the robot. Its answer lets a countdown
/// be begun with a key or a click; it begins nothing itself.
/// </summary>
public sealed partial class SoundCheckViewModel : ObservableObject
{
    private readonly TestConductor _conductor;
    private readonly IVoice _voice;

    public SoundCheckViewModel(TestConductor conductor, IVoice voice)
    {
        _conductor = conductor;
        _voice = voice;
        var dispatcher = System.Windows.Threading.Dispatcher.CurrentDispatcher;
        conductor.Changed += (_, _) => dispatcher.BeginInvoke(Refresh);
        Refresh();
    }

    /// <summary>The word is being said, and the app waits for the answer.</summary>
    [ObservableProperty] public partial bool IsAsking { get; set; }

    [ObservableProperty] public partial bool Passed { get; set; }

    [ObservableProperty] public partial string Title { get; set; } = string.Empty;

    [ObservableProperty] public partial string Text { get; set; } = string.Empty;

    [ObservableProperty] public partial Tone Tone { get; set; }

    [ObservableProperty] public partial string BeginLabel { get; set; } = string.Empty;

    [RelayCommand]
    private void Begin() => _conductor.BeginSoundCheck();

    [RelayCommand]
    private void Yes() => _conductor.AnswerSoundCheck(heard: true);

    [RelayCommand]
    private void No() => _conductor.AnswerSoundCheck(heard: false);

    /// <summary>For the bench day line of the run panel: asked again each time, the speech engine opens late.</summary>
    public string BenchDayVoice => DescribeBenchDay(_voice.CanSpeak, _voice.CanHear);

    internal static string DescribeBenchDay(bool canSpeak, bool canHear) =>
        (canSpeak ? "It says so aloud." : "There is no speech here: it only shows it.")
        + (canHear ? " While armed it listens for \u201Cstop\u201D." : " It cannot hear you: Space, Esc, STOP or B on a controller.");

    private void Refresh()
    {
        var sound = _conductor.Sound;
        IsAsking = sound.Asking;
        Passed = sound.Passed;
        Tone = sound.Passed ? Tone.Safe : Tone.Caution;
        BeginLabel = sound.Result is null ? "Sound check" : "Check again";
        (Title, Text) = Describe(sound, _voice.CanSpeak, _voice.CanHear);
    }

    internal static (string Title, string Text) Describe(SoundCheckView sound, bool canSpeak, bool canHear) => sound switch
    {
        { Asking: true } when !canSpeak => ("Sound check: there is no speech here",
            "The countdown will be on the screen only. Go to the robot: can you read the screen from there?"),
        { Asking: true } => ($"Sound check: the app says \u201C{TestConductor.SoundWord.TrimEnd('.')}\u201D",
            canHear ? "Go to the robot. If you hear it there, say \u201Cready\u201D, or come back and click." : "Go to the robot and listen, then come back and click."),
        { Result: { Heard: true, Delay: { } delay } } => ("Sound check: heard at the robot", string.Create(CultureInfo.CurrentCulture,
            $"About {delay.TotalMilliseconds:0} ms from the word to its sound, measured at the microphone. \u201CGo\u201D comes as late.")),
        { Result.Heard: true } => ("Sound check: heard at the robot", "By your answer. The delay was not measured: no microphone heard the word."),
        { Result: not null } => ("Sound check: not heard", "Turn the volume up or move the PC closer, and check again. No countdown begins before it is heard."),
        _ => ("Sound check", "Before the first countdown, best before you arm: can you hear the app at the robot?"),
    };
}
