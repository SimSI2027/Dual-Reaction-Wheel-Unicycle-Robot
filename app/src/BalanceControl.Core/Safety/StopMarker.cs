namespace BalanceControl.Core.Safety;

/// <summary>
/// A robot that was moved by the app and has not confirmed its stop. No address: addresses are never stored.
/// </summary>
/// <param name="Name">The name it was found with.</param>
/// <param name="ProfileId">Its device profile.</param>
/// <param name="Since">When the stop became owed.</param>
public sealed record OwedStop(string Name, string ProfileId, DateTimeOffset Since);

/// <summary>
/// Remembers an owed stop outside this process. If the PC crashes while a robot drives, the robot keeps its last
/// command; the next start of the app must know. The safety controller keeps it in step with its own state.
/// </summary>
public interface IStopMarker
{
    /// <summary>What an earlier session left behind, or null. Called once, at the start.</summary>
    OwedStop? Read();

    /// <summary>Null when no stop is owed any more. Called while driving, so it must return at once.</summary>
    void Set(OwedStop? owed);
}
