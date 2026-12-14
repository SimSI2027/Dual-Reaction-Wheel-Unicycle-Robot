using System.Globalization;
using System.IO;
using System.Text;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Keeps the telemetry of every run of a robot that is started by command: one line in the event log
/// that says how well it balanced, and one CSV file, kept for 90 days. Runs in demo mode get no file. Reads only.
/// </summary>
public sealed class RunLog(
    TelemetryMonitor telemetry, EventJournal journal, AppTransportProvider transports, TimeProvider time, ILogger<RunLog> logger, string? folder = null)
{
    /// <summary>How it was held before the start shows why it drives off after it.</summary>
    private static readonly TimeSpan Lead = TimeSpan.FromSeconds(5);

    private static readonly TimeSpan Keep = TimeSpan.FromDays(90);

    private readonly string _folder = folder ?? AppPaths.RunFolder;

    /// <summary>
    /// Called on the safety controller's own thread while the stop is still on its way, so it only
    /// copies the samples here; the rest happens elsewhere.
    /// </summary>
    public Task SaveAsync(TimeSpan ran)
    {
        var profile = telemetry.Profile;
        var recent = telemetry.History(ran + Lead);
        var samples = telemetry.History(ran);
        var demo = transports.DemoMode;
        var zeros = telemetry.Snapshot().Zeros; // a reworked firmware reports its own
        return Task.Run(() =>
        {
            try
            {
                if (profile.Balance is not { } rules || samples.Count == 0)
                {
                    return;
                }

                if (BalanceReport.From(samples, rules, zeros) is { } report)
                {
                    journal.Add(EventCategory.Telemetry, EventSeverity.Info, "How it balanced", report.ToString());
                }

                if (!demo)
                {
                    Write(recent, samples[0].Time, rules, zeros);
                }
            }
            catch (Exception ex)
            {
                logger.LogWarning(ex, "The run could not be saved");
            }
        });
    }

    private void Write(IReadOnlyList<TelemetrySample> samples, double start, BalanceRules rules, BalanceZeros? zeros)
    {
        Directory.CreateDirectory(_folder);
        Prune();
        var text = new StringBuilder("time_s,roll,pitch,roll_from_zero,pitch_from_zero,wheel_a,wheel_b,drive\n");
        foreach (var s in samples)
        {
            var pitchOff = s.Pitch is { } pitch ? BalanceRules.AngleChange(pitch, zeros?.Pitch ?? rules.ZeroPitch) : (double?)null;
            text.Append(CultureInfo.InvariantCulture,
                $"{s.Time - start:0.000},{s.Roll:0.0},{s.Pitch:0.0},{BalanceRules.AngleChange(s.Roll, zeros?.Roll ?? rules.ZeroRoll):0.0},{pitchOff:0.0},{s.Wheel},{s.WheelB},{s.Gyro}\n");
        }

        File.WriteAllText(Path.Combine(_folder, string.Create(CultureInfo.InvariantCulture, $"run-{time.GetLocalNow():yyyyMMdd-HHmmss}.csv")), text.ToString());
    }

    private void Prune()
    {
        foreach (var file in Directory.EnumerateFiles(_folder, "run-*.csv"))
        {
            try
            {
                if (time.GetUtcNow() - File.GetLastWriteTimeUtc(file) > Keep)
                {
                    File.Delete(file);
                }
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                logger.LogDebug(ex, "An old run file could not be removed");
            }
        }
    }
}
