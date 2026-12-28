using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Link;

namespace BalanceControl.Core.Safety;

/// <summary>
/// Keeps the last calibration's scale of the gyro with the robot it was found on (the owner's order F17): the firmware forgets it when it is switched
/// off, so the app tells it again once after each connection. A robot without a calibration has none, and is told none.
/// </summary>
public interface IGyroScaleStore
{
    /// <summary>What the last calibration of this robot found, or null. Called when its firmware is known, so it must return at once.</summary>
    GyroScale? Read(DiscoveredBike robot);

    /// <summary>A calibration of this robot found this.</summary>
    void Keep(DiscoveredBike robot, GyroScale scale);
}

/// <summary>For as long as the app runs: the simulated robot, and tests.</summary>
public sealed class GyroScaleMemory : IGyroScaleStore
{
    private readonly Dictionary<ulong, GyroScale> _kept = [];

    public GyroScale? Read(DiscoveredBike robot) => _kept.TryGetValue(robot.Address, out var scale) ? scale : null;

    public void Keep(DiscoveredBike robot, GyroScale scale) => _kept[robot.Address] = scale;
}
