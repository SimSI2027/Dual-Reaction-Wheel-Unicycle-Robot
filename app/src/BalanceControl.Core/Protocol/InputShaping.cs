using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Safety;

namespace BalanceControl.Core.Protocol;

/// <summary>
/// One axis of a stick as a switch: on beyond <see cref="On"/>, and off again only below <see cref="Off"/>,
/// so a stick held near the threshold does not chatter.
/// </summary>
public sealed class AxisLatch
{
    public const double On = 0.6;
    public const double Off = 0.4;

    public int State { get; private set; }

    public int Update(double value)
    {
        if (double.IsNaN(value))
        {
            value = 0;
        }

        State = State switch
        {
            1 when value >= Off => 1,
            -1 when value <= -Off => -1,
            _ => value > On ? 1 : value < -On ? -1 : 0,
        };
        return State;
    }

    public void Reset() => State = 0;
}

/// <summary>
/// A stick as eight directions: a round dead zone in the middle, then one <see cref="AxisLatch"/> per axis. A
/// diagonal is both axes on, so the same stick position always gives the same direction.
/// </summary>
public sealed class StickShaper
{
    /// <summary>Inside this radius the stick counts as released, whatever it was before.</summary>
    public const double DeadZone = 0.25;

    private readonly AxisLatch _x = new();
    private readonly AxisLatch _y = new();

    /// <param name="x">Right is positive.</param>
    /// <param name="y">Forward is positive.</param>
    public DriveIntent Update(double x, double y)
    {
        if (double.IsNaN(x) || double.IsNaN(y) || (x * x) + (y * y) < DeadZone * DeadZone)
        {
            _x.Reset();
            _y.Reset();
            return DriveIntent.None;
        }

        return new DriveIntent(_y.Update(y), -_x.Update(x));
    }
}

/// <summary>
/// Makes the keys, the pad and the stick feel the same every time, before anything reaches the safety controller:
/// <list type="bullet">
/// <item>a release counts at once, always;</item>
/// <item>a press counts once it has been held for <see cref="Settle"/>: the two keys of a diagonal never arrive in
/// the same instant, and without this the first frame would be the wrong direction;</item>
/// <item>the opposite direction counts only <see cref="ReversalPause"/> after the first was let go: never straight from
/// forward to back.</item>
/// </list>
/// It only ever delays a movement or leaves it out. It cannot add one.
/// </summary>
public sealed class IntentShaper(TimeProvider time)
{
    public static readonly TimeSpan Settle = TimeSpan.FromMilliseconds(40);
    public static readonly TimeSpan ReversalPause = TimeSpan.FromMilliseconds(150);

    private readonly Axis _drive = new();
    private readonly Axis _turn = new();

    /// <summary>What counts now.</summary>
    public DriveIntent Shaped { get; private set; }

    /// <summary>True while a change of direction waits for its pause.</summary>
    public bool Reversing => _drive.Reversing || _turn.Reversing;

    public DriveIntent Update(DriveIntent raw)
    {
        var now = time.GetTimestamp();
        Shaped = new DriveIntent(_drive.Update(raw.Drive, now, time), _turn.Update(raw.Turn, now, time));
        return Shaped;
    }

    /// <summary>Everything released, at once: focus lost, page left, stop.</summary>
    public void Reset()
    {
        _drive.Clear();
        _turn.Clear();
        Shaped = DriveIntent.None;
    }

    private sealed class Axis
    {
        private int _shaped;
        private int _pending;
        private long _pendingSince;
        private int _last;
        private long _releasedAt;

        public bool Reversing { get; private set; }

        public void Clear()
        {
            (_shaped, _pending, _last) = (0, 0, 0);
            Reversing = false;
        }

        public int Update(int raw, long now, TimeProvider time)
        {
            if (raw == 0 || raw != _shaped)
            {
                if (_shaped != 0)
                {
                    _last = _shaped;
                    _releasedAt = now;
                    _shaped = 0; // a release, or the first half of a reversal: at once
                }
            }

            if (raw == 0)
            {
                _pending = 0;
                Reversing = false;
                return 0;
            }

            if (raw == _shaped)
            {
                return _shaped;
            }

            if (_pending != raw)
            {
                _pending = raw;
                _pendingSince = now;
            }

            Reversing = raw == -_last && time.GetElapsedTime(_releasedAt, now) < ReversalPause;
            if (!Reversing && time.GetElapsedTime(_pendingSince, now) >= Settle)
            {
                _shaped = raw;
                _last = 0;
            }

            return _shaped;
        }
    }
}

/// <summary>Says in a sentence why a pressed direction does nothing, and how old the last accepted frame is.</summary>
public static class InputFeedback
{
    /// <summary>
    /// Null when the pressed direction is on its way to the robot (or nothing is pressed).
    /// </summary>
    /// <param name="status">The safety state.</param>
    /// <param name="pressed">What the keys, the pad and the stick ask for together.</param>
    /// <param name="opposite">Two opposite directions are pressed at once.</param>
    /// <param name="reversing">A change of direction waits for its pause.</param>
    /// <param name="onDrivePage">Directions drive only on the Drive page.</param>
    public static string? WhyIgnored(SafetyStatus status, DriveIntent pressed, bool opposite, bool reversing, bool onDrivePage)
    {
        if ((pressed.IsNeutral && !opposite) || !onDrivePage)
        {
            return null;
        }

        var profile = status.Profile;
        if (!status.IsConnected)
        {
            return "Not connected: nothing is sent.";
        }

        if (profile.Commands == CommandSupport.MonitorOnly)
        {
            return "This robot is monitor only: nothing is sent.";
        }

        if (!status.IsArmed)
        {
            return "Not armed: directions do nothing. Space and Esc still stop.";
        }

        if (opposite && pressed.IsNeutral)
        {
            return "Opposite directions cancel each other.";
        }

        if (profile.Balance is { } rules)
        {
            if (!status.IsRunning)
            {
                return "Not started: directions work once it balances.";
            }

            if (status.RunElapsed is { } ran && ran < rules.SettleBeforeMove)
            {
                return string.Create(CultureInfo.CurrentCulture, $"Directions wait {rules.SettleBeforeMove.TotalSeconds:0.0} s after the start: it settles first.");
            }
        }

        if (status.FocusLost)
        {
            return "Input stopped when the window lost focus. Let go of every direction once.";
        }

        if (status.InputLocked)
        {
            return status.PauseNote ?? "Let go of every direction once: movement is locked until then.";
        }

        if (status.PauseNote is { } paused && status.Current.IsStop)
        {
            return paused;
        }

        return reversing ? "Changing direction: a short pause first." : null;
    }

    /// <summary>"0.2 s ago", "14 s ago", "3 min ago": short enough to read while it changes.</summary>
    public static string Ago(TimeSpan age)
    {
        var c = CultureInfo.CurrentCulture;
        return age < TimeSpan.Zero ? "now"
            : age < TimeSpan.FromSeconds(10) ? string.Create(c, $"{age.TotalSeconds:0.0} s ago")
            : age < TimeSpan.FromMinutes(1) ? string.Create(c, $"{age.TotalSeconds:0} s ago")
            : string.Create(c, $"{Math.Floor(age.TotalMinutes):0} min ago");
    }
}
