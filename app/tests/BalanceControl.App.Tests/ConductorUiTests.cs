using System.Speech.AudioFormat;
using System.Speech.Recognition;
using System.Speech.Synthesis;
using System.Text.RegularExpressions;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Conductor;

namespace BalanceControl.App.Tests;

/// <summary>The test conductor in the app: hidden by default, offline, and no word that arms.</summary>
public sealed class ConductorUiTests
{
    [Fact]
    public void It_is_experimental_and_off_by_default()
    {
        Assert.False(new AppSettings().TestConductor);
        Assert.Equal(70, new AppSettings().VoiceThreshold);
        var window = Sources.Read("Views/MainWindow.xaml");
        var item = window[window.IndexOf("AutomationProperties.Name=\"Test conductor\"", StringComparison.Ordinal)..];
        Assert.Contains("Visibility=\"{Binding Conductor.IsEnabled", item[..item.IndexOf('>')], StringComparison.Ordinal);
        Assert.Contains("if (script is null || !IsEnabled)", Sources.Read("ViewModels/ConductorViewModel.cs"), StringComparison.Ordinal);
    }

    /// <summary>Arming is one call, after the dialog was closed with its Arm button. Voice ticks points and moves the focus, no more.</summary>
    [Fact]
    public void Voice_confirms_points_but_arming_needs_the_button()
    {
        Assert.Equal(["ViewModels/DriveViewModel.cs"],
            Sources.Files("*.cs").Where(f => !f.EndsWith("ScreenshotRunner.cs", StringComparison.Ordinal) && Regex.IsMatch(File.ReadAllText(f), @"\b_?safety\.Arm\(")).Select(Sources.Relative));
        var drive = Sources.Read("ViewModels/DriveViewModel.cs");
        Assert.Contains("if (result != ContentDialogResult.Primary || !content.CanArm", drive, StringComparison.Ordinal);

        foreach (var file in (string[])["ViewModels/ConductorViewModel.cs", "Services/WindowsVoice.cs", "ViewModels/ArmDialogViewModel.cs"])
        {
            Assert.DoesNotMatch(@"\.Arm\(|RequestStart|BeginCountdown|ArmCommand|SetSupervised|SetAutoStart|RequestTurn|RequestBelt", Sources.Read(file));
        }

        // The view offers the normal Arm button, which opens the dialog; the dialog's button is focused, not pressed.
        Assert.Contains("Command=\"{Binding Drive.ArmCommand}\"", Sources.Read("Controls/RobotView.xaml"), StringComparison.Ordinal);
        Assert.Contains("ArmButton.Focus()", Sources.Read("Views/Dialogs/ArmDialogView.xaml.cs"), StringComparison.Ordinal);
        Assert.DoesNotContain("PerformClick", Sources.Read("Views/Dialogs/ArmDialogView.xaml.cs"), StringComparison.Ordinal);
    }

    [Fact]
    public void The_conductor_gets_the_stop_and_the_state_not_the_controller()
    {
        var app = Sources.Read("App.xaml.cs");
        var at = app.IndexOf("= new TestConductor(", StringComparison.Ordinal);
        var call = app[at..app.IndexOf(");", at, StringComparison.Ordinal)];
        Assert.Contains("() => safety.Status", call, StringComparison.Ordinal);
        Assert.Contains("safety.EmergencyStop", call, StringComparison.Ordinal);
        Assert.Equal(2, Regex.Matches(call, @"\bsafety\b").Count);
    }

    /// <summary>The large view covers the pages only: the alert, the status bar and STOP stay, and dialogs lie above it.</summary>
    [Fact]
    public void The_large_view_never_hides_the_stop_button()
    {
        var window = Sources.Read("Views/MainWindow.xaml");
        Assert.Contains("<c:RobotView x:Name=\"RobotView\" Grid.Row=\"1\" DataContext", window, StringComparison.Ordinal);
        Assert.True(window.IndexOf("x:Name=\"RobotView\"", StringComparison.Ordinal) < window.IndexOf("x:Name=\"DialogHost\"", StringComparison.Ordinal));
        Assert.Matches("x:Name=\"AlertBar\"\\s+Grid.Row=\"3\"", window);
        Assert.Matches("x:Name=\"StatusBar\"\\s+Grid.Row=\"4\"", window);
    }

    [Fact]
    public void The_large_view_shows_the_steps_the_robot_and_the_hold()
    {
        var view = Sources.Read("Controls/RobotView.xaml");
        Assert.Contains("ItemsSource=\"{Binding Steps}\"", view, StringComparison.Ordinal);
        Assert.Contains("<c:RobotPicture", view, StringComparison.Ordinal);
        Assert.Contains("{Binding HoldPercent, Mode=OneWay}", view, StringComparison.Ordinal);
        Assert.Contains("{Binding HeardNow}", view, StringComparison.Ordinal);
        Assert.Contains("{Binding ResultRecording}", view, StringComparison.Ordinal);
        Assert.DoesNotContain("SafetyController", Sources.Read("ViewModels/ConductorViewModel.cs"), StringComparison.Ordinal);
    }

    /// <summary>In a small window the instruction must not be cut for the sake of the picture.</summary>
    [Theory]
    [InlineData("Controls/RobotView.xaml")]
    [InlineData("Controls/CountdownView.xaml")]
    public void The_picture_goes_when_the_words_need_the_room(string file)
    {
        var view = Sources.Read(file);
        Assert.Contains("c:Room.Watch=\"True\"", view, StringComparison.Ordinal);
        Assert.Matches("<Grid [^>]*\\(c:Room.IsRoomy\\), ElementName=Root, Converter={StaticResource VisibleWhen}}\">\\s*<c:RobotPicture", view);
    }

    [Fact]
    public void A_step_is_told_in_words_not_only_by_its_colour()
    {
        Assert.Equal("Step 3, now", new ConductorStep(3, true, StepOutcome.Skipped).Spoken); // gone back to it
        Assert.Equal("Step 1, done", new ConductorStep(1, false, StepOutcome.Done).Spoken);
        Assert.Equal("Step 2, left out", new ConductorStep(2, false, StepOutcome.Skipped).Spoken);
        Assert.Equal("Step 4, to come", new ConductorStep(4, false, StepOutcome.Open).Spoken);
    }

    [Fact]
    public void Speech_is_the_one_in_windows_and_talk_is_not_kept()
    {
        var voice = Sources.Read("Services/WindowsVoice.cs");
        Assert.DoesNotContain("Http", voice, StringComparison.Ordinal);
        Assert.DoesNotContain("Windows.Media.SpeechRecognition", voice, StringComparison.Ordinal); // that one can go online
        Assert.DoesNotContain("result.Text", voice, StringComparison.Ordinal);
        Assert.DoesNotContain("SetInputToWaveFile", voice, StringComparison.Ordinal);
    }

    /// <summary>
    /// The real engine, fed with spoken sound instead of a microphone: it knows the words, and neither the app's own instructions nor
    /// ordinary talk are taken for one. Skipped where Windows has no English speech.
    /// </summary>
    [Fact]
    public void The_real_engine_tells_words_from_talk()
    {
        var engine = SpeechRecognitionEngine.InstalledRecognizers().FirstOrDefault(r => r.Culture.TwoLetterISOLanguageName == "en");
        using var speaker = new SpeechSynthesizer();
        var voice = speaker.GetInstalledVoices().FirstOrDefault(v => v.Enabled && v.VoiceInfo.Culture.TwoLetterISOLanguageName == "en");
        Assert.SkipWhen(engine is null || voice is null, "No English speech on this PC.");
        speaker.SelectVoice(voice!.VoiceInfo.Name);
        using var ear = WindowsVoice.CreateEar(engine!);

        foreach (var command in (VoiceCommand[])[VoiceCommand.Ready, VoiceCommand.Done, VoiceCommand.Stop, VoiceCommand.Status])
        {
            Assert.Contains(Hear(ear, speaker, command.ToString()), h => h.Command == command && h.Confidence >= TestConductor.DefaultThreshold);
        }

        Assert.Contains(Hear(ear, speaker, "Please stop the robot now."), h => h.Command == VoiceCommand.Stop && h.Confidence >= TestConductor.StopThreshold);
        foreach (var talk in (string[])["Lay it down.", "Wait a moment, I am not ready yet.", "It is not done.", "Don't touch the wheels.", "Let me get it back up.",
            "Countdown. Lift it slowly.", "Good. Find the point slowly.", "A little further back.", "Hold it still there.", "Three.", "Two.", "One.", "Go!", "Wait.", "Hands off."])
        {
            Assert.Empty(Hear(ear, speaker, talk));
        }
    }

    private static List<(VoiceCommand Command, double Confidence)> Hear(SpeechRecognitionEngine ear, SpeechSynthesizer speaker, string text)
    {
        var format = new SpeechAudioFormatInfo(16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono);
        using var sound = new MemoryStream();
        speaker.SetOutputToAudioStream(sound, format);
        var prompt = new PromptBuilder();
        prompt.AppendBreak(TimeSpan.FromMilliseconds(400));
        prompt.AppendText(text);
        prompt.AppendBreak(TimeSpan.FromMilliseconds(900));
        speaker.Speak(prompt);
        speaker.SetOutputToNull();
        sound.Position = 0;

        var heard = new List<(VoiceCommand, double)>();
        using var done = new ManualResetEventSlim();
        void Recognized(object? s, SpeechRecognizedEventArgs e)
        {
            if (WindowsVoice.CommandIn(e.Result) is { } command)
            {
                heard.Add((command, e.Result.Confidence));
            }
        }

        void Completed(object? s, RecognizeCompletedEventArgs e) => done.Set();
        ear.SetInputToAudioStream(sound, format);
        ear.SpeechRecognized += Recognized;
        ear.RecognizeCompleted += Completed;
        ear.RecognizeAsync(RecognizeMode.Multiple);
        Assert.True(done.Wait(TimeSpan.FromSeconds(20)), "The engine did not finish.");
        ear.SpeechRecognized -= Recognized;
        ear.RecognizeCompleted -= Completed;
        return heard;
    }
}
