using System.Windows.Threading;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;

namespace BalanceControl.App.Services;

/// <summary>What the simulated owner does while the start guide runs (demo mode only).</summary>
public enum DemoOwnerMode
{
    /// <summary>Follows each step and lets go on the cue.</summary>
    FollowsGuide,

    /// <summary>Follows each step but lets go far too late: shows the runaway and its fix.</summary>
    LetsGoLate,

    /// <summary>A flight day with what a day has: the first run is tipped over, the link drops in the third, the battery is empty after the fourth and is changed.</summary>
    RoughDay,

    /// <summary>Does nothing: use the buttons on the Simulator page.</summary>
    Off,
}

/// <summary>
/// Demo mode only. The real start needs hands on the bike (switch off, hold upright, switch on,
/// let go). In demo mode this stand-in does those things to the simulated bike when the guide asks
/// for them, so the whole flow can be shown from the Dashboard. It never touches a real device: it
/// only calls the simulator.
/// </summary>
public sealed class DemoOwner
{
    private static readonly TimeSpan ReadTime = TimeSpan.FromSeconds(1.4);
    private static readonly TimeSpan Reaction = TimeSpan.FromSeconds(0.25);
    private static readonly TimeSpan TooLate = TimeSpan.FromSeconds(1.6);

    private readonly AppTransportProvider _transports;
    private readonly StartupCoach _coach;
    private readonly TimeProvider _time;
    private readonly DispatcherTimer _timer;
    private StartupStep _step;
    private long _since;
    private bool _acted;
    private volatile string? _cue; // the countdown's last cue, not acted on yet
    private long _cueSince;

    public DemoOwner(AppTransportProvider transports, StartupCoach coach, TimeProvider time)
    {
        _transports = transports;
        _coach = coach;
        _time = time;
        _timer = new DispatcherTimer(DispatcherPriority.Normal) { Interval = TimeSpan.FromMilliseconds(50) };
        _timer.Tick += (_, _) => Tick();
        _timer.Start();
    }

    public DemoOwnerMode Mode { get; set; } = DemoOwnerMode.FollowsGuide;

    /// <summary>True when the stand-in will act on the guide's steps.</summary>
    public bool IsActive => _transports.DemoMode && Mode != DemoOwnerMode.Off;

    /// <summary>The countdown start said this. From any thread; the simulated hands move a moment later.</summary>
    public void FollowCountdown(string cue)
    {
        _cueSince = _time.GetTimestamp();
        _cue = cue;
    }

    // ---- a flight that runs itself: he hears "stand it up", lifts it crookedly and lets go once it pushes back ----

    private bool _flying;
    private int _raised; // how often he stood it up in this flight
    private long? _raiseAt;
    private long? _heldSince;
    private long? _letGoAt;
    private long? _changeAt; // the battery is being changed
    private bool _troubled;

    private double Since(long at) => _time.GetElapsedTime(at).TotalSeconds;

    private void FollowFlight(SimulatedUnicycle unicycle)
    {
        var now = _time.GetTimestamp();
        if (_cue is { } cue)
        {
            _flying &= !cue.Contains("flight is", StringComparison.Ordinal);
            if (cue.Contains("tand it up", StringComparison.Ordinal))
            {
                _raised = _flying ? _raised + 1 : 1;
                (_flying, _raiseAt, _heldSince, _letGoAt, _troubled, _cue) = (true, now, null, null, false, null);
            }
            else if (_flying && cue.Contains("change it", StringComparison.Ordinal))
            {
                unicycle.PowerOff();
                (_changeAt, _cue) = (now, null);
            }
        }

        if (_changeAt is { } change && Since(change) > 8)
        {
            unicycle.LayDown();
            unicycle.SetBattery(24.9);
            unicycle.PowerOn();
            _changeAt = null;
        }

        if (!_flying)
        {
            return;
        }

        var state = unicycle.State;
        if (_raiseAt is { } raise && Since(raise) > 2.5)
        {
            (_raiseAt, _heldSince) = (null, now);
            unicycle.Hold(3.0 + 4.0, 1.0 - 5.8); // raised, not yet where it can be caught
        }
        else if (_heldSince is { } held && state is { Posture: UnicyclePosture.Held })
        {
            if (state.Started)
            {
                (_heldSince, _letGoAt) = (null, now);
            }
            else if (Since(held) > 1.5)
            {
                unicycle.Hold(3.0 + 1.5, 1.0 - 2.0);
            }
        }
        else if (_letGoAt is { } go && Since(go) > 0.4 && state is { Posture: UnicyclePosture.Held })
        {
            unicycle.Release();
        }
        else if (Mode == DemoOwnerMode.RoughDay && !_troubled && _letGoAt is { } flown && Since(flown) > 40 && state is { Started: true })
        {
            _troubled = true;
            switch (_raised)
            {
                case 1:
                    unicycle.TipOver();
                    break;
                case 3:
                    unicycle.DropConnection(TimeSpan.FromSeconds(12));
                    break;
                case 4:
                    unicycle.SetBattery(22.9);
                    break;
            }
        }
    }

    /// <summary>Lifts it a little too far forward, corrects when told to, and lets go at "go".</summary>
    private void FollowCue(SimulatedUnicycle unicycle)
    {
        var waited = _time.GetElapsedTime(_cueSince);
        switch (_cue)
        {
            case { } cue when cue.StartsWith("Countdown.", StringComparison.Ordinal) && waited >= ReadTime:
                if (cue.Contains("Lay it down", StringComparison.Ordinal))
                {
                    unicycle.LayDown();
                    FollowCountdown("Countdown.");
                    break;
                }

                var zero = unicycle.Profile.Balance!;
                unicycle.Hold(zero.ZeroRoll, zero.ZeroPitch + 3.5);
                _cue = null;
                break;
            case { } cue when cue.StartsWith("A little ", StringComparison.Ordinal) && waited >= ReadTime:
                unicycle.HoldAtBalancePoint();
                _cue = null;
                break;
            case "Go!" when waited >= (Mode == DemoOwnerMode.LetsGoLate ? TooLate : Reaction):
                unicycle.Release();
                _cue = null;
                break;
        }
    }

    private void Tick()
    {
        if (!IsActive)
        {
            _cue = null;
            return;
        }

        FollowFlight(_transports.Simulator.Unicycle!);
        if (_flying)
        {
            return; // the start guide's steps are for a run by hand
        }

        FollowCue(_transports.Simulator.Unicycle!);

        var status = _coach.Evaluate();
        var now = _time.GetTimestamp();
        if (status.Step != _step)
        {
            _step = status.Step;
            _since = now;
            _acted = false;
        }

        if (_acted)
        {
            return;
        }

        var waited = _time.GetElapsedTime(_since, now);
        var unicycle = _transports.Simulator.Unicycle!;
        SimulatedBike bike = _transports.Simulator.Bike;
        switch (_step)
        {
            case StartupStep.SwitchOff when waited >= ReadTime:
                bike.PowerOff();
                _acted = true;
                break;
            case StartupStep.HoldAndSwitchOn when waited >= ReadTime:
                bike.HoldUpright();
                bike.PowerOn();
                _acted = true;
                break;
            case StartupStep.LieStill when waited >= ReadTime:
                unicycle.LayDown();
                unicycle.PowerOn();
                _acted = true;
                break;
            case StartupStep.HoldNear when waited >= ReadTime:
                unicycle.HoldAtZeros();
                _acted = true;
                break;
            case StartupStep.Release when waited >= (Mode == DemoOwnerMode.LetsGoLate ? TooLate : Reaction):
                bike.Release(); // each does nothing unless it is being held
                unicycle.Release();
                _acted = true;
                break;
            case StartupStep.Runaway when Mode == DemoOwnerMode.LetsGoLate: // the guide noticed first
                bike.Release();
                _acted = true;
                break;
        }
    }
}
