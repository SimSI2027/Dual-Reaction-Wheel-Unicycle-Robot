using System.Security.Cryptography;
using System.Text;

namespace BalanceControl.Core.Link;

/// <summary>
/// One controlling program per robot. Two programs on one robot would each keep their own limits and know nothing
/// of the other's commands.
/// </summary>
public interface IRobotLocks
{
    /// <summary>The right to control this robot until it is disposed; null when another program has it.</summary>
    IDisposable? TryTake(DiscoveredBike bike);
}

/// <summary>
/// The name that the app and <c>stm32bc</c> share for one robot (protocol/test-vectors.json, robot_lock). It carries a
/// hash of the address, not the address.
/// </summary>
public static class RobotLockName
{
    public static string For(ulong address)
    {
        var hash = SHA256.HashData(Encoding.ASCII.GetBytes(DiscoveredBike.FormatAddress(address)));
        return @"Global\BalanceControl-" + Convert.ToHexStringLower(hash)[..16];
    }
}
