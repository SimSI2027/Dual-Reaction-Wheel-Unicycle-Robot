using System.Windows;
using BalanceControl.App.Services;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

/// <summary>What must outlive a crash, a full disk or a second copy of the app.</summary>
public sealed class RobustnessTests : IDisposable
{
    private readonly string _folder = Path.Combine(Path.GetTempPath(), "BalanceControl.App.Tests", Guid.NewGuid().ToString("N"));

    /// <summary>Far longer than any test needs: closing waits for the disk, and on a busy PC that takes seconds.</summary>
    private static readonly TimeSpan BusyPc = TimeSpan.FromMinutes(1);

    private string Marker => Path.Combine(_folder, "owed-stop.json");

    public void Dispose()
    {
        if (Directory.Exists(_folder))
        {
            Directory.Delete(_folder, recursive: true);
        }
    }

    private sealed class OnWarning(Action act) : ILogger<StopMarkerFile>
    {
        public int Count { get; private set; }

        public IDisposable? BeginScope<TState>(TState state)
            where TState : notnull => null;

        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter)
        {
            Count++;
            act();
        }
    }

    private StopMarkerFile Open() => new(NullLogger<StopMarkerFile>.Instance, Marker, BusyPc);

    [Fact]
    public void An_owed_stop_is_read_by_the_next_start_and_the_file_goes_with_it()
    {
        var owed = new OwedStop("@BIKE", "some-profile", new DateTimeOffset(2026, 12, 13, 18, 0, 0, TimeSpan.Zero));
        using (var first = Open())
        {
            Assert.Null(first.Read());
            first.Set(new OwedStop("older", "x", owed.Since));
            first.Set(owed);
        }

        using (var second = Open())
        {
            Assert.Equal(owed, second.Read());
            second.Set(null);
        }

        Assert.False(File.Exists(Marker));
    }

    /// <summary>A virus scanner that held the file for a moment used to leave the old state on the disk.</summary>
    [Fact]
    public void A_marker_held_by_another_program_is_written_once_it_lets_go()
    {
        var since = new DateTimeOffset(2026, 12, 13, 18, 0, 0, TimeSpan.Zero);
        using (var first = Open())
        {
            first.Set(new OwedStop("older", "x", since));
        }

        var scanner = new FileStream(Marker, FileMode.Open, FileAccess.Read, FileShare.Read);
        var failed = new OnWarning(scanner.Dispose); // it lets go once the first try has failed
        using (var second = new StopMarkerFile(failed, Marker, BusyPc))
        {
            second.Set(new OwedStop("newer", "x", since));
        }

        Assert.Equal(1, failed.Count);
        using var third = Open();
        Assert.Equal("newer", third.Read()?.Name);
    }

    /// <summary>The file exists only while a stop is owed, so a damaged one must not be taken for "all is well".</summary>
    [Theory]
    [InlineData("")]
    [InlineData("{ \"Name\": ")]
    [InlineData("{}")]
    [InlineData("null")]
    public void A_damaged_marker_still_warns(string text)
    {
        Directory.CreateDirectory(_folder);
        File.WriteAllText(Marker, text);
        using var marker = Open();
        Assert.NotNull(marker.Read());
    }

    [Fact]
    public void The_marker_never_holds_an_address() =>
        Assert.Equal(["Holds", "Name", "ProfileId", "Since"], typeof(OwedStop).GetProperties().Select(p => p.Name).Order(StringComparer.Ordinal));

    [Fact]
    public void Only_one_program_gets_a_robot()
    {
        var name = @"Local\BalanceControl-test-" + Guid.NewGuid().ToString("N");
        var first = RobotLocks.TryTake(name);
        Assert.NotNull(first);
        Assert.Null(RobotLocks.TryTake(name));
        first.Dispose();
        using var again = RobotLocks.TryTake(name);
        Assert.NotNull(again);
    }

    [Fact]
    public void A_second_copy_of_the_app_calls_the_first_one()
    {
        var name = @"Local\BalanceControl-test-" + Guid.NewGuid().ToString("N");
        using var called = new ManualResetEventSlim();
        using var first = SingleInstance.TryClaim(name);
        Assert.NotNull(first);
        first.OnSecondStart(called.Set);
        Assert.Null(SingleInstance.TryClaim(name));
        Assert.True(called.Wait(BusyPc, TestContext.Current.CancellationToken));
    }

    /// <summary>One failed write used to end the log until the next start.</summary>
    [Fact]
    public void The_log_goes_on_once_it_can_be_written_again()
    {
        Directory.CreateDirectory(Path.GetDirectoryName(_folder)!);
        File.WriteAllText(_folder, "a file where the folder should be");
        using (var provider = new FileLoggerProvider(_folder, TimeSpan.Zero, BusyPc))
        {
            var log = provider.CreateLogger("Test");
            log.LogInformation("lost");
            Assert.True(SpinWait.SpinUntil(() => provider.LinesLost == 1, BusyPc));
            File.Delete(_folder);
            log.LogInformation("kept");
        }

        var text = File.ReadAllText(Assert.Single(Directory.GetFiles(_folder)));
        Assert.Contains("kept", text, StringComparison.Ordinal);
        Assert.Contains("1 line(s) are missing", text, StringComparison.Ordinal);
    }

    [Fact]
    public void The_exe_carries_its_licence_notices()
    {
        var text = Notices.Text();
        Assert.Contains("MIT License", text, StringComparison.Ordinal);
        Assert.Contains("WPF UI", text, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("Skia", text, StringComparison.Ordinal);
        Assert.Equal(text, File.ReadAllText(Notices.Save(_folder)));
    }

    // ---- the Windows text size ----

    [Theory]
    [InlineData(1.0, 1280, 800, 1.0)]
    [InlineData(1.5, 1920, 1200, 1.5)]
    [InlineData(2.25, 1440, 1200, 1.5)] // only as far as the window has room
    [InlineData(2.0, 960, 600, 1.0)]
    [InlineData(1.5, 500, 300, 1.0)] // never smaller than normal
    public void The_text_grows_as_far_as_the_window_has_room(double wanted, double width, double height, double expected) =>
        Assert.Equal(expected, TextSize.Fit(wanted, new Size(width, height), new Size(960, 600)), 3);
}
