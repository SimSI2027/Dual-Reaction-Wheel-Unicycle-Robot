using BalanceControl.App.Services;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

public sealed class BalancePointStoreTests : IDisposable
{
    private static readonly BalancePoint[] Holds = [new(3.0, 0.1), new(3.1, -0.2), new(3.3, 0.4)];
    private readonly string _folder = Path.Combine(Path.GetTempPath(), "BalanceControl.App.Tests", Guid.NewGuid().ToString("N"));
    private readonly Clock _clock = new();

    private string File => Path.Combine(_folder, "balance-point.json");

    public void Dispose()
    {
        if (Directory.Exists(_folder))
        {
            Directory.Delete(_folder, recursive: true);
        }
    }

    [Fact]
    public void Holds_survive_a_restart_and_are_never_forgotten()
    {
        // The balance point belongs to the robot, not to the day (owner, 2026-12-21). Until then it lapsed after 12 hours.
        Write(Holds);
        Assert.Equal(3, Open(demo: false).Count);
        _clock.Now += TimeSpan.FromHours(12);
        Assert.Equal(3, Open(demo: false).Count);
        _clock.Now += TimeSpan.FromDays(400);
        Assert.Equal(3, Open(demo: false).Count);
        _clock.Now -= TimeSpan.FromDays(800); // a PC clock that was set back does not lose them either
        Assert.Equal(3, Open(demo: false).Count);
    }

    [Fact]
    public void Demo_mode_neither_reads_nor_writes_the_real_holds()
    {
        Write(Holds);
        Assert.Empty(Open(demo: true, clear: true));
        Assert.Equal(3, Open(demo: false).Count);
    }

    [Fact]
    public void Clearing_is_saved_and_a_damaged_file_means_not_measured()
    {
        Write(Holds);
        Open(demo: false, clear: true);
        Assert.Empty(Open(demo: false));
        System.IO.File.WriteAllText(File, "{ not json");
        Assert.Empty(Open(demo: false));
    }

    private void Write(BalancePoint[] points)
    {
        Directory.CreateDirectory(_folder);
        System.IO.File.WriteAllText(File, System.Text.Json.JsonSerializer.Serialize(
            new { Device = UnicycleProfile.Instance.Id, MeasuredAt = _clock.Now, Points = points }));
    }

    private List<BalancePoint> Open(bool demo, bool clear = false)
    {
        var restored = new List<BalancePoint>();
        var monitor = new TelemetryMonitor(_clock);
        monitor.Reset(UnicycleProfile.Instance);
        var check = new BalancePointCheck(monitor);
        var store = new BalancePointStore(check, new AppTransportProvider(_clock, NullLoggerFactory.Instance) { DemoMode = demo }, _clock,
            NullLogger<BalancePointStore>.Instance, File);
        store.Reload();
        restored.AddRange(check.Evaluate().Points);
        if (clear)
        {
            check.Clear();
        }

        return restored;
    }

    private sealed class Clock : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = new(2026, 12, 13, 14, 0, 0, TimeSpan.Zero);

        public override DateTimeOffset GetUtcNow() => Now;
    }
}
