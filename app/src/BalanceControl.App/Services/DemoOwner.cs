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
