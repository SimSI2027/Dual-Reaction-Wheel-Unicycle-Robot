using System.IO;
using System.Text.Json;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Link;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Keeps what the last calibration of a robot's gyro found, in the app's settings folder, so that the app can tell it again after each switch-on (the
/// owner's order F17). By a hash of the robot's address, as the robot's lock is named: the address itself is never stored. What a simulated robot was
/// found to have is kept only as long as the app runs and never reaches a real one.
/// </summary>
public sealed class GyroScaleFile(ILogger<GyroScaleFile> logger, TimeProvider time, string? path = null) : IGyroScaleStore
{
    private sealed record Kept(int Left, int Right, DateTimeOffset MeasuredAt);

    private readonly string _path = path ?? AppPaths.GyroScaleFile;
    private readonly GyroScaleMemory _simulated = new();
    private Dictionary<string, Kept>? _kept;

    public GyroScale? Read(DiscoveredBike robot)
    {
        ArgumentNullException.ThrowIfNull(robot);
        if (robot.IsSimulated)
        {
            return _simulated.Read(robot);
        }

        return All().TryGetValue(RobotLockName.For(robot.Address), out var kept) && new GyroScale(kept.Left, kept.Right) is { Allowed: true } scale ? scale : null;
    }

    public void Keep(DiscoveredBike robot, GyroScale scale)
    {
        ArgumentNullException.ThrowIfNull(robot);
        if (robot.IsSimulated)
        {
            _simulated.Keep(robot, scale);
            return;
        }

        All()[RobotLockName.For(robot.Address)] = new Kept(scale.Left, scale.Right, time.GetUtcNow());
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
            File.WriteAllText(_path, JsonSerializer.Serialize(_kept));
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            logger.LogWarning(ex, "The gyro's scale could not be saved; it holds until the app is closed");
        }
    }

    private Dictionary<string, Kept> All()
    {
        if (_kept is not null)
        {
            return _kept;
        }

        try
        {
            _kept = File.Exists(_path) ? JsonSerializer.Deserialize<Dictionary<string, Kept>>(File.ReadAllText(_path)) : null;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException)
        {
            logger.LogWarning(ex, "The saved scale of the gyro could not be read; calibrate again");
        }

        return _kept ??= [];
    }
}
