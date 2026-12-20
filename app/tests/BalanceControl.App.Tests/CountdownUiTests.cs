using System.Text.RegularExpressions;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Conductor;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Tests;

/// <summary>The countdown start in the app: off by default, begun by a key or a click only, and never in the way of STOP.</summary>
public sealed class CountdownUiTests
{
    [Fact]
    public void It_is_experimental_and_off_by_default()
    {
        Assert.False(new AppSettings().CountdownStart);
        var settings = Sources.Read("Views/Pages/SettingsPage.xaml");
        Assert.True(settings.IndexOf("Text=\"Experimental\"", StringComparison.Ordinal) < settings.IndexOf("AutomationProperties.Name=\"Countdown start\"", StringComparison.Ordinal));
        var session = Sources.Read("Services/SessionService.cs");
        Assert.Contains("safety.SetCountdown(settings.Current.CountdownStart)", session, StringComparison.Ordinal);
        Assert.Contains("if (!safety.SetCountdown(s.CountdownStart))", session, StringComparison.Ordinal); // refused while armed: the switch goes back
    }

    /// <summary>Two places in the whole app begin one: the Enter key of the window and the button of the run panel.</summary>
    [Fact]
    public void Only_the_enter_key_and_the_button_begin_it()
    {
        static List<string> Callers(string pattern) =>
            [.. Sources.Files("*.cs").Concat(Sources.Files("*.xaml")).Where(f => Regex.IsMatch(File.ReadAllText(f), pattern)).Select(Sources.Relative).Order()];

        Assert.Equal(["Services/InputService.cs", "ViewModels/RunViewModel.cs"], Callers(@"\bBeginCountdown\("));
        Assert.Contains("BeginCountdown(CountdownPress.EnterKey)", Sources.Read("Services/InputService.cs"), StringComparison.Ordinal);
        Assert.Contains("BeginCountdown(CountdownPress.StartButton)", Sources.Read("ViewModels/RunViewModel.cs"), StringComparison.Ordinal);

        // The screenshot runner is simulator only: it presses Enter as the window does.
        Assert.Equal(["Services/InputService.cs", "Services/ScreenshotRunner.cs", "Views/MainWindow.xaml.cs"], Callers(@"\bPressEnter\("));
        var window = Sources.Read("Views/MainWindow.xaml.cs");
        Assert.Single(Regex.Matches(window, @"PressEnter\("));
        Assert.Matches(@"protected override void OnPreviewKeyDown[\s\S]*key == Key\.Enter\)\s*\{\s*if \(!e\.IsRepeat\)\s*\{\s*_input\.PressEnter\(\);", window);
        Assert.Equal(["Controls/RunPanel.xaml"], Callers(@"\bStartCommand\b"));
    }

    /// <summary>The voice's side has no name for it, and the countdown reaches it as text only.</summary>
    [Fact]
    public void Nothing_that_hears_can_begin_it()
    {
        foreach (var file in (string[])["ViewModels/ConductorViewModel.cs", "Services/WindowsVoice.cs", "ViewModels/ArmDialogViewModel.cs", "Services/DemoOwner.cs"])
        {
            Assert.DoesNotMatch("BeginCountdown|SetCountdown|CountdownPress|PressEnter|StartCommand", Sources.Read(file));
        }

        Assert.Contains("safety.CountdownCue += (_, cue) => conductor.Cue(cue.Text);", Sources.Read("App.xaml.cs"), StringComparison.Ordinal);
    }

    [Fact]
    public void Its_large_view_never_hides_the_stop_button()
    {
        var window = Sources.Read("Views/MainWindow.xaml");
        Assert.Contains("<c:CountdownView x:Name=\"CountdownView\" Grid.Row=\"1\" DataContext", window, StringComparison.Ordinal);
        Assert.DoesNotContain("RowSpan", window[window.IndexOf("<c:CountdownView", StringComparison.Ordinal)..window.IndexOf("x:Name=\"ConductorBar\"", StringComparison.Ordinal)], StringComparison.Ordinal);
        Assert.DoesNotContain("Button", Sources.Read("Controls/CountdownView.xaml"), StringComparison.Ordinal); // nothing on it to press by mistake
    }

    /// <summary>The sound check can refuse a countdown. It has no way to begin one, and none to the safety controller.</summary>
    [Fact]
    public void The_sound_check_only_refuses()
    {
        Assert.DoesNotMatch("BeginCountdown|SafetyController|CountdownPress|PressEnter|StartCommand", Sources.Read("ViewModels/SoundCheckViewModel.cs"));
        Assert.Contains("safety.CountdownBlocked = conductor.CountdownBlocked;", Sources.Read("App.xaml.cs"), StringComparison.Ordinal);

        static string Text(SoundCheckView view, bool speak = true, bool hear = true) => string.Join(' ', SoundCheckViewModel.Describe(view, speak, hear));
        Assert.Contains("say \u201Cready\u201D", Text(new SoundCheckView { Asking = true }), StringComparison.Ordinal);
        Assert.DoesNotContain("ready", Text(new SoundCheckView { Asking = true }, hear: false), StringComparison.Ordinal);
        Assert.Contains("on the screen only", Text(new SoundCheckView { Asking = true }, speak: false), StringComparison.Ordinal);
        Assert.Contains("180 ms", Text(new SoundCheckView { Result = new SoundCheckResult(true, TimeSpan.FromMilliseconds(180)) }), StringComparison.Ordinal);
        Assert.Contains("not measured", Text(new SoundCheckView { Result = new SoundCheckResult(true, null) }), StringComparison.Ordinal);
        Assert.Contains("No countdown begins", Text(new SoundCheckView { Result = new SoundCheckResult(false, null) }), StringComparison.Ordinal);
    }

    [Fact]
    public void The_presses_are_a_key_and_a_click() =>
        Assert.Equal(["EnterKey", "StartButton"], Enum.GetNames<CountdownPress>());

    /// <summary>The bar follows the words of the count itself, so it can never show another time than the one that is said.</summary>
    [Fact]
    public void The_bar_runs_down_with_the_words_of_the_count_and_only_with_them()
    {
        var time = new Microsoft.Extensions.Time.Testing.FakeTimeProvider();
        var count = new CountdownStart(time);
        var level = new LevelReading(0, 0, Measured: true);
        var shares = new List<double?>();
        for (var i = 0; i < 4; i++)
        {
            var (say, go) = count.Step(true, 0, 0, level);
            Assert.Equal(i == 3, go);
            shares.Add(CountdownWord.LeftAt(say));
            time.Advance(CountdownStart.Beat);
        }

        Assert.Equal([1, 2 / 3.0, 1 / 3.0, null], shares);
        Assert.All(new[] { "Wait.", "Hold it still there.", "Hands off.", null }, w => Assert.Null(CountdownWord.LeftAt(w)));
        Assert.DoesNotMatch("SafetyController|Command|BeginCountdown", Sources.Read("Controls/CountdownWord.xaml.cs"));
    }

    [Fact]
    public void After_go_the_view_shows_the_robot_and_the_runs_time()
    {
        var view = Sources.Read("Controls/CountdownView.xaml");
        Assert.Matches("<c:RobotPicture [^>]*Visibility=\"{Binding Live.IsRunning, Converter={StaticResource VisibleWhen}}\"", view);
        Assert.Contains("{Binding Live.RunTime.Percent, Mode=OneWay}", view, StringComparison.Ordinal);
        Assert.Contains("CountdownStopHint", view, StringComparison.Ordinal);
    }
}
