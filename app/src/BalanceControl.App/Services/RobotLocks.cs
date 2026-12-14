using BalanceControl.Core.Link;

namespace BalanceControl.App.Services;

/// <summary>
/// A named system object per robot. <c>stm32bc</c> uses the same name (toolkit/src/stm32bc/robot_lock.py). Whoever
/// creates it has the robot; Windows removes it with the last handle, also when a program crashes.
/// </summary>
public sealed class RobotLocks : IRobotLocks
{
    public IDisposable? TryTake(DiscoveredBike bike) => TryTake(RobotLockName.For(bike.Address));

    public static IDisposable? TryTake(string name)
    {
        try
        {
            // Its existence is the lock. It is never waited for, so it does not belong to a thread.
            var handle = new Mutex(false, name, out var created);
            if (created)
            {
                return handle;
            }

            handle.Dispose();
            return null;
        }
        catch (Exception ex) when (ex is UnauthorizedAccessException or WaitHandleCannotBeOpenedException)
        {
            return null; // a program of another Windows user has it
        }
    }
}
