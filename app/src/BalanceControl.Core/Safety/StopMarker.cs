namespace BalanceControl.Core.Safety;

/// <summary>
/// A robot that was moved by the app and has not confirmed its stop. No address: addresses are never stored.
/// </summary>
/// <param name="Name">The name it was found with.</param>
/// <param name="ProfileId">Its device profile.</param>
/// <param name="Since">When the stop became owed.</param>
/// <param name="Holds">
/// It was in a run, no stop had been asked for, and its firmware holds its place without a link (open firmware 2.9.1 on). The next session then
/// says that it still runs and offers the stop, instead of dropping it with one.
/// </param>
public sealed record OwedStop(string Name, string ProfileId, DateTimeOffset Since, bool Holds = false);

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
