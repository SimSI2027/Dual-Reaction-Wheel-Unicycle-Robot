using System.IO;
using System.Text.Json;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Keeps the balance-point holds of the real robot. The balance point is a fixed property of the robot (owner, 2026-12-21: "the app
/// must never forget it"; QUESTIONS Q61): the stored holds have no time limit, and only the operator's own "clear" or a new round of
/// holds replaces them, which is for a robot that was rebuilt. Until 2026-12-21 they lapsed after 12 hours. Holds made in demo mode
/// are never saved and never reach the real robot.
/// </summary>
public sealed class BalancePointStore
{
    private readonly BalancePointCheck _check;
    private readonly AppTransportProvider _transports;
    private readonly TimeProvider _time;
    private readonly ILogger<BalancePointStore> _logger;
    private readonly string _path;

    public BalancePointStore(BalancePointCheck check, AppTransportProvider transports, TimeProvider time, ILogger<BalancePointStore> logger, string? path = null)
    {
        _check = check;
        _transports = transports;
        _time = time;
        _logger = logger;
        _path = path ?? AppPaths.BalancePointFile;
        _check.Changed += (_, _) => Save();
    }

    private sealed record Stored(string Device, DateTimeOffset MeasuredAt, IReadOnlyList<BalancePoint> Points);

    /// <summary>At start, and after switching between the simulator and Bluetooth: never mixes the two.</summary>
    public void Reload()
    {
        IReadOnlyList<BalancePoint> points = [];
        try
        {
            if (!_transports.DemoMode && File.Exists(_path)
                && JsonSerializer.Deserialize<Stored>(File.ReadAllText(_path)) is { } stored
                && stored.Device == UnicycleProfile.Instance.Id)
            {
                points = stored.Points ?? [];
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException)
        {
            _logger.LogWarning(ex, "The saved balance point could not be read; measure again");
        }

        _check.Restore(UnicycleProfile.Instance, points);
    }

    private void Save()
    {
        if (_transports.DemoMode)
        {
            return;
        }

        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
            File.WriteAllText(_path, JsonSerializer.Serialize(new Stored(UnicycleProfile.Instance.Id, _time.GetUtcNow(), _check.Evaluate().Points)));
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            _logger.LogWarning(ex, "The balance point could not be saved");
        }
    }
}
