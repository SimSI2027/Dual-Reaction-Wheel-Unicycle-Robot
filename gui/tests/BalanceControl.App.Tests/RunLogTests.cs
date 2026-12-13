using System.Text;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

public sealed class RunLogTests : IDisposable
{
    private readonly string _folder = Path.Combine(Path.GetTempPath(), "BalanceControl.App.Tests", Guid.NewGuid().ToString("N"));

    public void Dispose()
    {
        if (Directory.Exists(_folder))
        {
            Directory.Delete(_folder, recursive: true);
        }
    }

    [Theory]
    [InlineData(false, 1)]
    [InlineData(true, 0)]
    public async Task A_run_is_described_and_saved_but_a_demo_run_gets_no_file(bool demo, int files)
    {
        var time = new Clock();
        var monitor = new TelemetryMonitor(time);
        monitor.Reset(UnicycleProfile.Instance);
        var journal = new EventJournal(time);
        for (var i = 0; i < 40; i++)
        {
            time.Ticks += TimeSpan.TicksPerSecond / 5;
            monitor.Feed(Encoding.ASCII.GetBytes("  A:2.3B:0.5C:24.00VD:-50E:30F:1G700H3I33J5K25; "));
        }

        var log = new RunLog(monitor, journal, new AppTransportProvider(time, NullLoggerFactory.Instance) { DemoMode = demo }, time,
            NullLogger<RunLog>.Instance, _folder);
        await log.SaveAsync(TimeSpan.FromSeconds(6));

        Assert.Contains("-40 against each other", Assert.Single(journal.Snapshot()).Detail, StringComparison.Ordinal);
        var saved = Directory.Exists(_folder) ? Directory.GetFiles(_folder) : [];
        Assert.Equal(files, saved.Length);
        Assert.All(saved, f =>
        {
            var rows = File.ReadAllLines(f);
            Assert.Equal("time_s,roll,pitch,roll_from_zero,pitch_from_zero,wheel_a,wheel_b,drive", rows[0]);
            Assert.StartsWith("-", rows[1], StringComparison.Ordinal); // the seconds before the start come along
            Assert.Contains("0.000,2.3,0.5,-0.7,-0.5,-50,30,1", rows);
        });
    }

    private sealed class Clock : TimeProvider
    {
        public long Ticks { get; set; }

        public override long TimestampFrequency => TimeSpan.TicksPerSecond;

        public override long GetTimestamp() => Ticks;

        public override DateTimeOffset GetUtcNow() => new DateTimeOffset(2026, 12, 13, 14, 0, 0, TimeSpan.Zero).AddTicks(Ticks);
    }
}
