using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using Microsoft.Extensions.Logging;

namespace BalanceControl.Core.Safety;

/// <summary>A link that comes, goes or is given up, and the stop that is owed across it.</summary>
public sealed partial class SafetyController
{
    // ---- connection events ----------------------------------------------------------------

    private void OnLinkUp(object? sender, IBikeLink link)
    {
        Interlocked.Increment(ref _linkSession);
        Run(now =>
        {
            _link = link;
            _armed = false;
            _baseline = null;
            _lockout = null;
            _lastSent = null;
            _lastTxEnd = null;
            _inFlight = false;
            _wasLive = false;
            _stopFailures = 0;
            _remade = false;
            _stopRequested = false;
            _stopAcknowledged = false;
            var back = _lost?.Address == link.Bike.Address;
            _lost = null;
            ResetBalanceLocked(now);
            _lossAlert = null;
            if (!_stopConfirmed && _owedTo is null && _earlier is { } earlier)
            {
                if (!link.Bike.IsSimulated && link.Bike.Name == earlier.Name && link.Profile.Id == earlier.ProfileId
                    && link.Profile.Commands != CommandSupport.MonitorOnly)
                {
                    _earlier = null;
                    OweStopLocked(link);
                    _owedSince = earlier.Since;
                    RequestStopLocked("reconnect");
                    _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Connected: sending stop",
                        "The app ended earlier before this robot confirmed its stop.");
                }
                else
                {
                    // Another robot: a stop acknowledged by it would prove nothing about the first one.
                    _stranded = earlier.Name;
                    _stopConfirmed = true;
                    RaiseAlertLocked(AlertLevel.Critical, "An earlier stop was not confirmed",
                        $"{earlier.Name} did not confirm its last stop and is not the robot connected now. If it is moving, switch it off. Dismiss this message once it is off.");
                }
            }
            else if (!_stopConfirmed && _owedTo is { } owed && owed.Address != link.Bike.Address)
            {
                // The stop is owed to another device. A stop acknowledged by this one would prove
                // nothing about the one that may still be driving, so say so and keep it visible.
                _stranded = owed.Name;
                _earlier = owed.IsSimulated ? _earlier : new OwedStop(owed.Name, owed.Profile.Id, _owedSince);
                _stopConfirmed = true; // nothing was ever sent to the device connected now
                _owedTo = null;
                _journal.Add(EventCategory.Safety, EventSeverity.Error, $"{owed.Name} never confirmed its stop",
                    $"Connected to {link.Bike.Name} instead. Arming is blocked until this is acknowledged.");
                RaiseAlertLocked(AlertLevel.Critical, "An earlier stop was not confirmed",
                    $"{owed.Name} did not confirm its last stop and is no longer connected. If it is moving, switch it off. Dismiss this message once it is off.");
            }
            else if (!_stopConfirmed && link.Profile.Commands != CommandSupport.MonitorOnly)
            {
                RequestStopLocked("reconnect");
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Reconnected: sending stop",
                    _linkDownAt is { } down
                        ? string.Create(CultureInfo.InvariantCulture, $"The last stop was not confirmed before the link dropped. The new link is up {_time.GetElapsedTime(down, now).TotalSeconds:0.0} s after the old one went.")
                        : "The last stop was not confirmed before the link dropped.");
            }
            else
            {
                _backSince = back ? now : null; // after the reset above

                if (_alert is { Title: "Connection lost" })
                {
                    _alert = null;
                }
            }
        });
    }

    private void OnLinkDown(object? sender, string reason)
    {
        List<TaskCompletionSource<bool>> waiters;
        Interlocked.Increment(ref _linkSession);
        lock (_gate)
        {
            var name = NameLocked();
            var link = _link;
            var active = link is { Profile.Commands: not CommandSupport.MonitorOnly } && _balancing;

            // Said, never relied on: every stop the app owes is still owed.
            var byItself = _firmware?.DeadMan is { } after
                ? string.Create(CultureInfo.CurrentCulture, $" Its firmware stops by itself within {after.TotalSeconds:0} s without a command, and then it falls.")
                : string.Empty;
            _lost = link?.Bike;
            _link = null;
            _linkDownAt = _time.GetTimestamp();
            _gainsState = GainsState.None;
            _supervised = false;
            _stopWatch = null;
            EndRunLocked("link lost", "The Bluetooth link was lost.");
            ResetFirmwareLocked(); // the next connection reads it again
            if (_armed)
            {
                DisarmLocked("link lost");
                _journal.Add(EventCategory.Safety, EventSeverity.Error, "Disarmed: connection lost while armed", reason);
            }

            _stopRequested = false;
            _lossAlert = null;
            var remade = _remade;
            _remade = false;
            _unanswered.RemoveAll(u => ReferenceEquals(u.Link, link));
            var retry = _connection.AutoReconnect || remade ? " The app is reconnecting to send a stop." : string.Empty;
            if (remade && !_stopConfirmed)
            {
                // Its own doing, and said as such: the robot's data still came, only its answers did not.
                RaiseAlertLocked(AlertLevel.Critical, "No answer from the robot",
                    byItself.Length > 0
                        ? $"A frame got no answer for a second, so the stop may not have arrived.{byItself} Switch it off now. The app has closed the Bluetooth link and is making it again to send the stop."
                        : $"A frame got no answer for a second, so the stop may not have arrived, and the {name} keeps its last command. Switch it off now. The app has closed the Bluetooth link and is making it again to send the stop.");
            }
            else if (active && _stopConfirmed)
            {
                // Started at its own button, or an acknowledged stop did not work.
                OweStopLocked(link!);
                _journal.Add(EventCategory.Safety, EventSeverity.Error, $"The {name} was still balancing when the link dropped", "a stop is owed");
                RaiseAlertLocked(AlertLevel.Critical, "Connection lost while balancing",
                    $"The {name} was still balancing in its last readings.{byItself} Switch it off now.{retry}");
            }
            else if (!_stopConfirmed)
            {
                RaiseAlertLocked(AlertLevel.Critical, "Connection lost while moving",
                    byItself.Length > 0
                        ? $"The {name} got no stop.{byItself} Switch it off now.{retry}"
                        : $"The {name} keeps its last command. Switch it off now.{retry}");
            }
            else
            {
                // Say only what is known. Nobody can see from here what it does now.
                RaiseAlertLocked(AlertLevel.Warning, "Connection lost",
                    $"The {name} {(_stopAcknowledged ? "acknowledged its last stop" : "was not moved by the app: it had sent it no drive command")}. If it is moving, switch it off.");
            }

            if (_connection.AutoReconnect || remade)
            {
                _lossAlert = _alert;
                _lossText = _alert!.Message.Replace(retry, string.Empty, StringComparison.Ordinal);
            }

            waiters = [.. _stopWaiters];
            _stopWaiters.Clear();
        }

        foreach (var waiter in waiters)
        {
            waiter.TrySetResult(false);
        }

        RaiseRunEvents();
        Notify();
    }

    /// <summary>The app gave up, or was told to stop trying: the message may not promise a reconnect any more.</summary>
    private void OnConnectionChanged(object? sender, EventArgs e)
    {
        if (_connection.Phase is not (ConnectionPhase.Lost or ConnectionPhase.Idle))
        {
            return;
        }

        lock (_gate)
        {
            if (_lossAlert is not { } loss || !ReferenceEquals(_alert, loss) || _link is not null)
            {
                return;
            }

            _lossAlert = null;
            _alert = loss with { Message = $"{_lossText} The app is no longer trying to reconnect." };
        }

        Notify();
    }

    // ---- an owed stop outlives this process ------------------------------------------------

    /// <summary>Keeps the marker in step with the state. Outside the lock: it reaches the disk.</summary>
    private void SyncMarker()
    {
        if (_marker is null)
        {
            return;
        }

        lock (_markerGate)
        {
            OwedStop? owed;
            lock (_gate)
            {
                owed = !_stopConfirmed && _owedTo is { IsSimulated: false } bike
                    ? new OwedStop(bike.Name, bike.Profile.Id, _owedSince)
                    : _earlier;
            }

            if (owed == _marked)
            {
                return;
            }

            _marked = owed;
            try
            {
                _marker.Set(owed);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "The owed stop could not be recorded");
            }
        }
    }
}
