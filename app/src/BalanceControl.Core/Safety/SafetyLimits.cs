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

    /// <summary>
    /// A write that is not answered within this time has failed. Twice the slowest answer on record (153 ms of 9331 frames,
    /// firmware/scripts/link_gaps.py; 500 ms until F6): the sooner a dead line is known, the sooner it is made again.
    /// </summary>
    public static readonly TimeSpan WriteTimeout = TimeSpan.FromMilliseconds(300);

    /// <summary>
    /// A write that has had no answer for this long: the link is closed and made again. Bluetooth sends one write with response at a
    /// time and waits 30 s for its answer; until then every later frame, a stop too, waits behind it (bench day 8, run 3), and only a
    /// new connection has a free line. Six times the slowest answer on record, so a slow answer is not taken for a lost one.
    /// </summary>
    public static readonly TimeSpan LineDeadAfter = TimeSpan.FromSeconds(1);

    /// <summary>
    /// A robot that has given no sign of life for this long has lost its link, and the run ends (the owner's order for flight 4, 2026-12-26: lost data must
    /// never end a run; a lost link stops it, as ever). Only for a firmware that switches its motors off by itself after the same time (2.2.0 on);
    /// every other robot's run ends with the telemetry's own age, 0.6 s.
    /// </summary>
    public static readonly TimeSpan LinkLost = TimeSpan.FromSeconds(1);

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
