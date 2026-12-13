using System.Xml.Linq;
using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Journal;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Tests;

/// <summary>Bugs found in the first live test with the bike (2026-12-11).</summary>
public sealed class LiveTestRegressionTests
{
    private static readonly XNamespace Presentation = "http://schemas.microsoft.com/winfx/2006/xaml/presentation";
    private static readonly XNamespace Xaml = "http://schemas.microsoft.com/winfx/2006/xaml";

    /// <summary>Bug 1: events reached the log file only after the Event log page had been opened.</summary>
    [Fact]
    public void Journal_entries_reach_the_log_file_from_before_and_after_the_feed_exists()
    {
        var journal = new EventJournal(TimeProvider.System);
        journal.Add(EventCategory.App, EventSeverity.Info, "started early");
        var logger = new ListLogger();

        using var feed = new JournalFeed(journal, logger);
        journal.Add(EventCategory.Transmit, EventSeverity.Info, "TX f:0.00s:0.00", "released");

        Assert.Equal(2, logger.Lines.Count);
        Assert.Contains("started early", logger.Lines[0], StringComparison.Ordinal);
        Assert.Contains("TX f:0.00s:0.00 | released", logger.Lines[1], StringComparison.Ordinal);
    }

    [Fact]
    public void The_app_creates_the_journal_feed_before_the_first_event()
    {
        var app = Sources.Read("App.xaml.cs");
        var feed = app.IndexOf("GetRequiredService<JournalFeed>()", StringComparison.Ordinal);
        var session = app.IndexOf("GetRequiredService<SessionService>().Initialise()", StringComparison.Ordinal);
        Assert.True(feed >= 0 && feed < session, "JournalFeed must be created at startup, before SessionService.Initialise.");
    }

    /// <summary>Bug 2: the Drive page's large STOP did nothing (its command binding looked for the window and failed).</summary>
    [Fact]
    public void Every_stop_button_binds_to_a_command_on_its_own_view_model()
    {
        foreach (var file in Sources.Files("*.xaml"))
        {
            var doc = XDocument.Load(file);
            foreach (var button in doc.Descendants().Where(e => (string?)e.Attribute(XName.Get("AutomationProperties.Name")) == "Emergency stop" && e.Name.LocalName == "Button"))
            {
                Assert.Equal("{Binding StopCommand}", (string?)button.Attribute("Command"));
            }

            Assert.DoesNotContain("AncestorType=Window", File.ReadAllText(file), StringComparison.Ordinal);
        }

        var drive = Sources.Read("ViewModels/DriveViewModel.cs");
        Assert.Contains("private void Stop()", drive, StringComparison.Ordinal);
        Assert.Contains("_safety.EmergencyStop(\"STOP button\")", drive, StringComparison.Ordinal);
    }

    /// <summary>Audit H3: closing with an unconfirmed stop must tell the operator before the window goes.</summary>
    [Fact]
    public void Closing_with_an_unconfirmed_stop_warns_before_the_window_closes()
    {
        var window = Sources.Read("Views/MainWindow.xaml.cs");
        var shutdown = window.IndexOf("var stopped = await _session.ShutdownAsync()", StringComparison.Ordinal);
        var warn = window.IndexOf("If the robot is moving, switch it off now.", StringComparison.Ordinal);
        var close = window.IndexOf("Dispatcher.BeginInvoke(Close)", StringComparison.Ordinal);
        Assert.True(shutdown >= 0 && shutdown < warn && warn < close, "The warning must come after the shutdown result and before Close.");

        var session = Sources.Read("Services/SessionService.cs");
        Assert.Contains("stopped && safety.Status.StopConfirmed", session, StringComparison.Ordinal);
        Assert.Contains("Closing with the stop not confirmed", session, StringComparison.Ordinal);
    }

    /// <summary>Audit M7: the arm checklist is asked again after any link drop.</summary>
    [Fact]
    public void The_arm_checklist_is_cleared_when_the_link_session_changes()
    {
        var dialog = Sources.Read("ViewModels/ArmDialogViewModel.cs");
        Assert.Contains("_safety.LinkSession", dialog, StringComparison.Ordinal);
        Assert.Contains("item.IsChecked = false", dialog, StringComparison.Ordinal);
    }

    /// <summary>Bug 3: the "Now / Last frame sent" column jumped up and down while armed.</summary>
    [Fact]
    public void The_frame_detail_line_never_wraps()
    {
        var doc = XDocument.Load(Path.Combine(Sources.AppFolder, "Views", "Pages", "DrivePage.xaml"));
        var detail = doc.Descendants(Presentation + "TextBlock").Single(e => (string?)e.Attribute(Xaml + "Name") == "FrameDetailText");
        Assert.Equal("NoWrap", (string?)detail.Attribute("TextWrapping"));
    }

    /// <summary>Bug 4: screen readers announced the readiness pills as "ModeReadiness { Title = … }".</summary>
    [Fact]
    public void Readiness_pills_read_as_plain_text()
    {
        Assert.Equal("Bench: Ready", new ModeReadiness("Bench", "Ready", Tone.Safe).ToString());
    }

    private sealed class ListLogger : ILogger<JournalFeed>
    {
        public List<string> Lines { get; } = [];

        public IDisposable? BeginScope<TState>(TState state)
            where TState : notnull => null;

        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
            Lines.Add(formatter(state, exception));
    }
}
