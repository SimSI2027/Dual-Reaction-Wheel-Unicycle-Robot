namespace BalanceControl.Core.Safety;

/// <summary>
/// App-wide safety timing (docs/guides/safety.md, Phase 4). Device-specific caps and rules live in each
/// device profile (for the bike: <see cref="Devices.BalanceBike.BikeLimits"/>). Constants on purpose:
/// no setting, file or UI can change them.
/// </summary>
public static class SafetyLimits
{
    /// <summary>The current command is resent this often while armed (dead-man).</summary>
    public static readonly TimeSpan ResendInterval = TimeSpan.FromMilliseconds(200);

    /// <summary>No input report for this long means stop.</summary>
    public static readonly TimeSpan InputTimeout = TimeSpan.FromMilliseconds(300);

    /// <summary>A write that is not acknowledged within this time has failed.</summary>
    public static readonly TimeSpan WriteTimeout = TimeSpan.FromMilliseconds(500);

    /// <summary>How often the controller evaluates its state.</summary>
    public static readonly TimeSpan TickInterval = TimeSpan.FromMilliseconds(20);

    /// <summary>A stop that fails is tried this many times before "stop not confirmed".</summary>
    public const int StopTries = 3;

    /// <summary>
    /// After <see cref="StopTries"/> failures the stop is still owed: it is tried again this often for
    /// as long as the link is up, because the firmware never stops by itself.
    /// </summary>
    public static readonly TimeSpan StopRetryInterval = TimeSpan.FromSeconds(1);

    /// <summary>
    /// Armed for this long without any direction or start: disarmed, stop first. Somebody who walked away does not
    /// come back to a live robot.
    /// </summary>
    public static readonly TimeSpan IdleDisarm = TimeSpan.FromMinutes(5);

    /// <summary>Garbled packets within one second, while armed, that trip the watchdog.</summary>
    public const int MalformedTripCount = 3;
}
