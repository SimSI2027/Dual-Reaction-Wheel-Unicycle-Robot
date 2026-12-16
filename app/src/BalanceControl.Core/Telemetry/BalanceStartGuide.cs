using System.Globalization;
using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Telemetry;

/// <summary>
/// The guided start for a device that is started by a command (<see cref="BalanceRules"/>), after its
/// manual: switch on lying still, wait about 15 s, hold it near balance, start, let go. Used by
/// <see cref="StartupCoach"/>; receive only. It is told when a start or a stop went out, it cannot
/// send one.
/// </summary>
internal sealed class BalanceStartGuide(BalanceRules rules, string name, TimeProvider time, Func<BalanceZeros?>? zeros = null)
{
    private static readonly TimeSpan CueShownFor = TimeSpan.FromSeconds(2);
    private static readonly TimeSpan Calm = TimeSpan.FromSeconds(3);
    private const double CalmDegrees = 0.5;
    private const double LeaveTolerance = 1.8;

    private StartupStep _step = StartupStep.LieStill;
    private long _stepAt = time.GetTimestamp();
    private long? _firstFast;
    private long? _lastFast;
    private long _calmSince;
    private (double Roll, double Pitch) _calmAt;
    private long? _nearSince;
    private double _roll;
    private double _pitch;
    private int _peak;
    private string _outcome = string.Empty;
    private string _outcomeTitle = string.Empty;

    public static IReadOnlyList<string> Labels { get; } = ["Switch on, lying still", "Wait 15 seconds", "Hold near balance", "Start, let go"];

    public StartupStep Step => _step;

    /// <summary>A new connection: the robot was switched on, or the radio came back. Count again.</summary>
    public void OnLinkReset()
    {
        _firstFast = null;
        _lastFast = null;
        _nearSince = null;
        if (_step is StartupStep.Settle or StartupStep.HoldNear or StartupStep.ReadyToStart)
        {
            Enter(StartupStep.LieStill);
        }
    }

    public void OnFast(long now, FastPacket fast)
    {
        _firstFast ??= now;
        _lastFast = now;
        var zero = zeros?.Invoke(); // a reworked firmware reports its own
        _roll = BalanceRules.AngleChange(fast.Roll, zero?.Roll ?? rules.ZeroRoll);
        _pitch = BalanceRules.AngleChange(fast.Pitch ?? 0, zero?.Pitch ?? rules.ZeroPitch);
        _peak = Math.Max(Math.Abs(fast.Wheel), Math.Abs(fast.WheelB ?? 0));
        if (_calmSince == 0 || Math.Abs(_roll - _calmAt.Roll) > CalmDegrees || Math.Abs(_pitch - _calmAt.Pitch) > CalmDegrees || _peak > rules.StillWheel)
        {
            _calmSince = now;
            _calmAt = (_roll, _pitch);
        }

        var off = Math.Max(Math.Abs(_roll), Math.Abs(_pitch));
        if (off > (_step == StartupStep.ReadyToStart ? LeaveTolerance : rules.StartTolerance))
        {
            _nearSince = null;
        }
        else
        {
            _nearSince ??= now;
        }

        Advance(now); // also while nobody looks at the guide
    }

    /// <summary>Start went out: this is the moment to let go.</summary>
    public bool OnStarted()
    {
        if (_step is StartupStep.LieStill or StartupStep.Settle or StartupStep.HoldNear or StartupStep.ReadyToStart)
        {
            Enter(StartupStep.Release);
            return true;
        }

        return false;
    }

    /// <summary>The run ended. <paramref name="fault"/> says why when a safety rule ended it.</summary>
    public void OnStopped(TimeSpan ran, string? fault)
    {
        if (_step != StartupStep.Release)
        {
            return;
        }

        var seconds = ran.TotalSeconds.ToString("0.0", CultureInfo.CurrentCulture);
        (_outcomeTitle, _outcome) = fault is null
            ? ("Run finished", $"The {name} ran for {seconds} s, then the app sent stop. Wait until both reaction wheels stand still, then switch it off.")
            : ("Run stopped early", $"After {seconds} s: {fault} Wait until both reaction wheels stand still, then switch it off.");
        Enter(fault is null ? StartupStep.Balancing : StartupStep.Fell);
    }

    public StartupStatus Evaluate()
    {
        var now = time.GetTimestamp();
        Advance(now);
        return _step switch
        {
            StartupStep.LieStill => Status("Switch it on, lying still", _lastFast is null
                ? $"Lay the {name} down, switch it on and take your hands away."
                : $"Lay the {name} down and leave it. It learns where level is while it lies still."),
            StartupStep.Settle => Status("Leave it lying still", string.Create(CultureInfo.CurrentCulture,
                $"Its angles are settling: {Math.Max(1, Math.Ceiling(SettleLeft(now).TotalSeconds)):0} s more.")),
            StartupStep.HoldNear => Status("Arm, then hold it near balance", string.Create(CultureInfo.CurrentCulture,
                $"Arm on the Drive page first. Then hold the frame lightly, hands away from the reaction wheels. Sideways {_roll:+0.0;-0.0;0.0}°, front to back {_pitch:+0.0;-0.0;0.0}°: both must be within {rules.StartTolerance:0}°.")),
            StartupStep.ReadyToStart => Status("Press Start, then let go at once", "Start with Enter, the Start button, or A on the controller, or let the app start it by itself. Holding on makes the reaction wheels run away."),
            StartupStep.Release when time.GetElapsedTime(_stepAt, now) < CueShownFor => Status("Let go now", "Open your hands and step back. If it falls, let it fall.") with { IsCue = true },
            StartupStep.Release => Status("Hands off", "It is running. Space stops it."),
            _ => Status(_outcomeTitle, _outcome),
        };
    }

    private static StartupStatus Status(StartupStep step, string title, string instruction) =>
        new(step, title, instruction) { Labels = Labels };

    private StartupStatus Status(string title, string instruction) => Status(_step, title, instruction);

    private void Advance(long now)
    {
        var live = _lastFast is { } last && time.GetElapsedTime(last, now) < TimeSpan.FromSeconds(1);
        var lying = Math.Max(Math.Abs(_roll), Math.Abs(_pitch)) >= rules.LyingLean;
        switch (_step)
        {
            case StartupStep.LieStill when live && lying && _peak <= rules.StillWheel:
                Enter(StartupStep.Settle);
                break;
            case StartupStep.Settle when !live || !lying:
                Enter(StartupStep.LieStill);
                break;
            case StartupStep.Settle when SettleLeft(now) <= TimeSpan.Zero:
                Enter(StartupStep.HoldNear);
                break;
            case StartupStep.HoldNear when live && _nearSince is { } since && time.GetElapsedTime(since, now) >= rules.StartHold:
                Enter(StartupStep.ReadyToStart);
                break;
            case StartupStep.ReadyToStart when !live || _nearSince is null:
                Enter(StartupStep.HoldNear);
                break;
        }
    }

    /// <summary>15 s of telemetry since the link came up, and the last 3 s without a change.</summary>
    private TimeSpan SettleLeft(long now)
    {
        var boot = rules.BootSettle - time.GetElapsedTime(_firstFast ?? now, now);
        var calm = Calm - time.GetElapsedTime(_calmSince == 0 ? now : _calmSince, now);
        return boot > calm ? boot : calm;
    }

    private void Enter(StartupStep step)
    {
        _step = step;
        _stepAt = time.GetTimestamp();
    }
}
