using System.Text.RegularExpressions;

namespace BalanceControl.App.Tests;

/// <summary>The app reaches the bike only through the safety core, and never touches USB serial.</summary>
public sealed partial class SafetyWiringTests
{
    [Fact]
    public void The_app_never_writes_frames_itself()
    {
        var offenders = Sources.Files("*.cs")
            .Where(f => FrameWrite().IsMatch(File.ReadAllText(f)))
            .Select(Sources.Relative)
            .ToList();
        Assert.Empty(offenders);
    }

    [Fact]
    public void The_app_never_opens_a_serial_port()
    {
        var offenders = Sources.Files("*.cs")
            .Where(f => File.ReadAllText(f).Contains("System.IO.Ports", StringComparison.Ordinal) || File.ReadAllText(f).Contains("SerialPort", StringComparison.Ordinal))
            .Select(Sources.Relative)
            .ToList();
        Assert.Empty(offenders);
        Assert.DoesNotContain("System.IO.Ports", Sources.Read("BalanceControl.App.csproj"), StringComparison.Ordinal);
    }

    [Fact]
    public void Screenshots_refuse_to_run_outside_demo_mode()
    {
        var runner = Sources.Read("Services/ScreenshotRunner.cs");
        Assert.Contains("if (!transports.DemoMode)", runner, StringComparison.Ordinal);
    }

    [Fact]
    public void Every_exit_path_stops_first()
    {
        var app = Sources.Read("App.xaml.cs");
        foreach (var hook in new[] { "DispatcherUnhandledException", "UnhandledException", "UnobservedTaskException", "PowerModeChanged", "SessionEnding" })
        {
            Assert.Contains(hook, app, StringComparison.Ordinal);
        }

        var window = Sources.Read("Views/MainWindow.xaml.cs");
        Assert.Contains("ShutdownAsync", window, StringComparison.Ordinal);
    }

    [GeneratedRegex(@"WriteFrameAsync|WriteWithResponseAsync|WriteValue|FrameEncoder|new DriveFrame")]
    private static partial Regex FrameWrite();
}
