using System.IO;
using BalanceControl.Core.Safety;

namespace BalanceControl.App.Services;

/// <summary>
/// Keeps the flight day's sentence as the owner typed it (the owner's order F8, 2026-12-24: typed once, it holds until midnight, also when the
/// app is restarted). What is kept has its date in it; the safety controller takes it again only on that day, letter by letter, as if typed anew.
/// What was typed for the simulated robot is never kept and is forgotten when demo mode ends, so that a rehearsal cannot approve a real day.
/// </summary>
public sealed class FlightApprovalStore(SafetyController safety, AppTransportProvider transports, string? path = null)
{
    private readonly string _path = path ?? AppPaths.FlightApprovalFile;

    /// <summary>At start, and after switching between the simulator and Bluetooth: never mixes the two.</summary>
    public void Reload()
    {
        safety.ForgetPatternApprovals();
        try
        {
            if (!transports.DemoMode && File.Exists(_path))
            {
                safety.ApprovePattern(TestPattern.FlightDay[0], File.ReadAllText(_path)); // another day's sentence is not taken
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            // As if it had not been kept: he types it again.
        }
    }

    /// <summary>The sentence was typed and taken.</summary>
    public void Keep(string typed)
    {
        ArgumentNullException.ThrowIfNull(typed);
        if (transports.DemoMode)
        {
            return;
        }

        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
            File.WriteAllText(_path, typed.Trim());
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            // Not kept: he types it again after a restart.
        }
    }
}
