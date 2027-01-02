using System.IO;
using System.Text.Json;
using BalanceControl.Core.Link;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Keeps the safe zone each robot walked, in the app's settings folder (the owner's order F32, 2027-01-01: "The zone is saved and used every day, since the
/// space never changes"). By a hash of the robot's address, as the robot's lock is named: the address itself is never stored. A simulated robot's zone is
/// kept only as long as the app runs and never reaches a real one. Delete the file, and the next flight maps the zone anew from the landing.
/// </summary>
public sealed class SafeZoneFile(ILogger<SafeZoneFile> logger, TimeProvider time, string? path = null) : ISafeZoneStore
{
    private sealed record Kept(int Ahead, int Behind, int Left, int Right, bool Confirmed, DateTimeOffset WalkedAt);

    private readonly string _path = path ?? AppPaths.SafeZoneFile;
    private readonly SafeZoneMemory _simulated = new();
    private Dictionary<string, Kept>? _kept;

    public SafeZone? Read(DiscoveredBike robot)
    {
        ArgumentNullException.ThrowIfNull(robot);
        if (robot.IsSimulated)
        {
            return _simulated.Read(robot);
        }

        // Whatever the file says, a zone is never wider than the landing and never smaller than the least: a damaged file cannot widen the fence.
        return All().TryGetValue(RobotLockName.For(robot.Address), out var kept)
            && kept is { Ahead: >= SafeZone.AheadLeast, Behind: >= SafeZone.BehindLeast, Left: >= SafeZone.SideLeast, Right: >= SafeZone.SideLeast }
            ? new SafeZone(kept.Ahead, kept.Behind, kept.Left, kept.Right).Within(SafeZone.Landing) with { Confirmed = kept.Confirmed }
            : null;
    }

    public void Keep(DiscoveredBike robot, SafeZone zone)
    {
        ArgumentNullException.ThrowIfNull(robot);
        ArgumentNullException.ThrowIfNull(zone);
        if (robot.IsSimulated)
        {
            _simulated.Keep(robot, zone);
            return;
        }

        All()[RobotLockName.For(robot.Address)] = new Kept(zone.Ahead, zone.Behind, zone.Left, zone.Right, zone.Confirmed, time.GetUtcNow());
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
            File.WriteAllText(_path, JsonSerializer.Serialize(_kept));
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            logger.LogWarning(ex, "The safe zone could not be saved; it holds until the app is closed");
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
            logger.LogWarning(ex, "The saved safe zone could not be read; the next flight maps it anew");
        }

        return _kept ??= [];
    }
}
