using System.Globalization;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// "Come home" (the owner's order F9, 2026-12-24; open firmware 2.5.0, firmware-spec PR-24). The moment his hands let go, the robot itself
/// stores where it stands and which way it faces, and keeps both for the whole run. Asked to come home, it turns towards that place, drives
/// there and turns to the direction it began in. The app holds nothing of it: it sends the one frame, shows what the robot tells, and waits.
/// <list type="bullet">
/// <item>One frame, <see cref="DriveCommand.ComeHome"/>, in a supervised run, in place of a "released", while nothing else is asked for.</item>
/// <item>Every stop holds. A direction key ends it: the firmware gives the robot to the stick at once.</item>
/// <item>It is over when the robot says "home" (it also says so when it gave up on the way, with how far it is), or when its flag went out.
/// A frame that the robot did not take is sent again a few times; after that the app says so and goes on. The run does not break off for it.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>So long after the frame the robot's flag or its word is waited for before the frame is sent again.</summary>
    internal static readonly TimeSpan HomeAnswer = TimeSpan.FromSeconds(2.5);

    /// <summary>The firmware gives up its way after 60 s, faces as at home and settles: a turn and 8 s more at most.</summary>
    internal static readonly TimeSpan HomeMost = TimeSpan.FromSeconds(110);

    internal const int HomeSendsMost = 4;

    private (int Sends, long At, long Since, long Arrivals, bool Seen)? _home;
    private string? _homeNote;

    private bool HomesLocked => _openFirmware && _firmware is { OpenCommands: true, ComesHome: true };

    /// <summary>
    /// The button "Come home": in a run, from wherever the robot stands. Refused outside a run, while a pattern plays (its last step does it),
    /// while a turn is under way and for a firmware before 2.5.0.
    /// </summary>
    public ArmResult ComeHome(string source)
    {
        var result = new ArmResult(true, "It comes home. A direction key or Space ends it.");
        Run(now =>
        {
            if (HomeGateLocked() is { } why)
            {
                result = new ArmResult(false, why);
                return;
            }

            BeginHomeLocked(now);
            _journal.Add(EventCategory.State, EventSeverity.Warning, "Come home asked for", source);
        });
        return result;
    }

    private string? HomeGateLocked() =>
        !_running ? "Only in a run: it comes home from where it stands."
        : !HomesLocked ? "Only open firmware 2.5.0 or later holds its home."
        : _gap is not null ? "The link is lost. Wait until it is back."
        : !_supervised ? "Only in supervised verification."
        : _home is not null ? "It is coming home already."
        : _patternStep is not null ? "A pattern is playing: it comes home as its last step. A direction key takes over first."
        : _turn is not null ? "A turn is under way."
        : _calibratingSince is not null || _calibrateRequested is not null ? "A calibration is under way."
        : !_intent.IsNeutral ? "Release the direction first."
        : null;

    private void BeginHomeLocked(long now)
    {
        _home = (0, now, now, _telemetry.Snapshot().Home?.Arrivals ?? 0, false);
        _homeNote = null;
    }

    /// <summary>A new run: a new home. What the last run told of its place is forgotten.</summary>
    private void ForgetHomeLocked()
    {
        (_home, _homeNote) = (null, null);
        _telemetry.ForgetHome();
    }

    /// <summary>In a run, in place of a "released": the frame, and the wait for the robot's word.</summary>
    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateHomeLocked(IBikeLink link, long now, TelemetrySnapshot snapshot, DriveCommand desired)
    {
        if (_home is not { } home)
        {
            return null;
        }

        if (!_running || !HomesLocked)
        {
            _home = null;
            return null;
        }

        if (!desired.IsNeutral)
        {
            HomeOverLocked("A direction was pressed: it no longer comes home. You drive.", EventSeverity.Info);
            return null;
        }

        int? flags = snapshot.Tuning is { } shown && link.Profile.ReadAllFlags(shown) is { } read ? read : null;
        if (home.Sends > 0)
        {
            if ((snapshot.Home?.Arrivals ?? 0) > home.Arrivals && snapshot.Home is { } told)
            {
                HomeOverLocked(string.Create(CultureInfo.CurrentCulture,
                    $"{(told.ArrivedOff <= HomeNear ? "Home" : "It gave up on the way home")}: {told.ArrivedOff * 100:0} cm from its place and {Math.Abs(told.ArrivedFaces):0.0}° off its first direction, by the robot's own count."),
                    told.ArrivedOff <= HomeNear ? EventSeverity.Info : EventSeverity.Warning);
                return null;
            }

            var homing = flags is { } seen && (seen & UnicycleFirmware.FlagHoming) != 0;
            if (homing && !home.Seen)
            {
                _home = home = home with { Seen = true };
            }
            else if (home.Seen && flags is not null && !homing)
            {
                HomeOverLocked($"It no longer comes home; the robot's last word did not arrive. {PlaceLocked(snapshot)}", EventSeverity.Warning);
                return null;
            }

            if (_time.GetElapsedTime(home.Since, now) > HomeMost)
            {
                HomeOverLocked($"Coming home took longer than {HomeMost.TotalSeconds:0} s: the app waits no longer. {PlaceLocked(snapshot)}", EventSeverity.Warning);
                return null;
            }

            if (home.Seen || _time.GetElapsedTime(home.At, now) < HomeAnswer)
            {
                return null;
            }

            if (home.Sends >= HomeSendsMost)
            {
                HomeOverLocked($"The robot did not take \"come home\" ({home.Sends} times asked): it was not standing between two moves. {PlaceLocked(snapshot)}", EventSeverity.Warning);
                return null;
            }
        }

        if (flags is null)
        {
            // Page 5 shows whether it is on its way. A second command 60 within a second would step the fast data: the page waits its turn.
            return FlagsAskedLatelyLocked(now) ? null : PrepareLocked(link, DriveCommand.ShowFlags, "come home: show its flags", now, snapshot);
        }

        var send = PrepareLocked(link, DriveCommand.ComeHome, "come home", now, snapshot);
        if (send is not null)
        {
            _home = home with { Sends = home.Sends + 1, At = now };
            LimitOverLocked(now); // 3.7.0: the way home ends a limit run
        }

        return send;
    }

    /// <summary>Within this the robot calls itself at home (the firmware drives no way shorter than 4 cm, and settles).</summary>
    internal const double HomeNear = 0.10;

    private void HomeOverLocked(string note, EventSeverity severity)
    {
        (_home, _homeNote) = (null, note);
        _journal.Add(EventCategory.State, severity, "Come home", note);
    }

    private static string PlaceLocked(TelemetrySnapshot snapshot) => snapshot.Home is { Away: { } away } home
        ? string.Create(CultureInfo.CurrentCulture, $"By its own count it stands {away:0.00} m from home{(home.Faces is { } faces ? string.Create(CultureInfo.CurrentCulture, $" and faces {Math.Abs(faces):0}° {(faces >= 0 ? "left" : "right")} of its first direction") : string.Empty)}.")
        : "It has not told its place.";

    /// <summary>For the screen: the way home while it comes, how it ended, or where the robot says it is; null outside a run that tells it.</summary>
    private string? HomeTextLocked(TelemetrySnapshot snapshot) =>
        !HomesLocked ? null
        : _home is not null ? $"Coming home. {PlaceLocked(snapshot)} A direction key or Space ends it."
        : _homeNote is { } note ? note
        : snapshot.Home is { Away: not null } ? PlaceLocked(snapshot)
        : null;
}
