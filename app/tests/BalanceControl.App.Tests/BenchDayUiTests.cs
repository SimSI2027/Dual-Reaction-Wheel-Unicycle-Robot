using System.Text.RegularExpressions;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Safety;

namespace BalanceControl.App.Tests;

/// <summary>The bench day setting in the app: off by default, plain to see, spoken, and in the way of no stop.</summary>
public sealed class BenchDayUiTests
{
    [Fact]
    public void It_is_experimental_off_by_default_and_not_switched_while_armed()
    {
        Assert.False(new AppSettings().BenchDay);
        var settings = Sources.Read("Views/Pages/SettingsPage.xaml");
        var card = settings.IndexOf("AutomationProperties.Name=\"Bench day\"", StringComparison.Ordinal);
        Assert.True(settings.IndexOf("Text=\"Experimental\"", StringComparison.Ordinal) < card && card < settings.IndexOf("Text=\"About\"", StringComparison.Ordinal));
        Assert.Contains("IsEnabled=\"{Binding Live.IsArmed, Converter={StaticResource Not}}\"",
            settings[settings[..card].LastIndexOf("<ui:CardControl ", StringComparison.Ordinal)..card], StringComparison.Ordinal);
        var session = Sources.Read("Services/SessionService.cs");
        Assert.Contains("safety.SetBenchDay(settings.Current.BenchDay)", session, StringComparison.Ordinal);
        Assert.Contains("if (!safety.SetBenchDay(s.BenchDay))", session, StringComparison.Ordinal); // refused while armed: the switch goes back
    }

    /// <summary>The settings decide it, and nothing else in the app does.</summary>
    [Fact]
    public void Only_the_setting_switches_it()
    {
        var callers = Sources.Files("*.cs").Where(f => Regex.IsMatch(File.ReadAllText(f), @"\bSetBenchDay\(")).Select(Sources.Relative);
        Assert.Equal(["Services/SessionService.cs"], callers);
        Assert.Equal(true, (new AppSettings() with { BenchDay = true }).ForRecording()["bench_day"]);
    }

    /// <summary>In the card with Start, which stays in view while armed, with the limits in the words of the one place that has them.</summary>
    [Fact]
    public void It_is_shown_beside_start_with_its_limits()
    {
        var panel = Sources.Read("Controls/RunPanel.xaml");
        var start = panel.IndexOf("AutomationProperties.Name=\"Start and stop\"", StringComparison.Ordinal);
        Assert.True(start > 0 && panel.IndexOf("Text=\"Bench day is on\"", StringComparison.Ordinal) > start);
        Assert.Contains("Visibility=\"{Binding Live.BenchDayOn, Converter={StaticResource VisibleWhen}}\"", panel, StringComparison.Ordinal);
        Assert.Equal("The app stops a run at a reaction wheel above 40 later than 2 s after GO, at any reaction wheel at 60, and at a lean over 5\u00B0.", BenchDay.Text);
        Assert.Contains("{BenchDay.Text}", Sources.Read("ViewModels/RunViewModel.cs"), StringComparison.Ordinal);
        Assert.Contains("BenchDay.Text}", Sources.Read("ViewModels/SettingsViewModel.cs"), StringComparison.Ordinal);
    }

    /// <summary>It never promises a voice or an ear that is not there.</summary>
    [Fact]
    public void It_says_whether_it_can_speak_and_hear()
    {
        Assert.Equal("It says so aloud. While armed it listens for \u201Cstop\u201D.", SoundCheckViewModel.DescribeBenchDay(canSpeak: true, canHear: true));
        Assert.Contains("only shows it", SoundCheckViewModel.DescribeBenchDay(canSpeak: false, canHear: true), StringComparison.Ordinal);
        Assert.Contains("Space, Esc, STOP or B", SoundCheckViewModel.DescribeBenchDay(canSpeak: true, canHear: false), StringComparison.Ordinal);
    }

    [Fact]
    public void Its_stops_are_spoken_and_its_voice_is_opened_early()
    {
        var app = Sources.Read("App.xaml.cs");
        Assert.Matches(@"safety\.RunEnded \+= \(_, e\) =>\s*\{\s*if \(e\.BenchDay is \{ \} limit\)\s*\{\s*conductor\.RunStopped\(limit\.Say\);", app);
        Assert.Contains("if ((s.CountdownStart || s.BenchDay) && !_preparing)", Sources.Read("ViewModels/ConductorViewModel.cs"), StringComparison.Ordinal);
    }

    /// <summary>The keys, the controller's B button and the word end at the emergency stop, which does not know the setting.</summary>
    [Fact]
    public void No_stop_of_the_operator_asks_for_it()
    {
        var input = Sources.Read("Services/InputService.cs");
        Assert.DoesNotContain("BenchDay", input, StringComparison.Ordinal);
        Assert.Contains("_safety.EmergencyStop(\"controller B button\")", input, StringComparison.Ordinal);
        Assert.DoesNotContain("BenchDay", Sources.Read("ViewModels/ShellViewModel.cs"), StringComparison.Ordinal);
        Assert.DoesNotContain("BenchDay", Sources.Read("Services/GamepadService.cs"), StringComparison.Ordinal);
    }
}
