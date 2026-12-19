using System.Globalization;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// After each switch-on: the approved balance settings, once (owner approval 2026-12-13). They live in the
/// robot's RAM, so switching it off brings the factory values back.
/// <list type="bullet">
/// <item>only while disarmed, with no stop owed, the robot lying down, all wheels still and telemetry live;</item>
/// <item>key 8 turns through the four pages; a page is written only if it shows exactly the factory
/// values, so values set by hand for a test stay;</item>
/// <item>every write is read back in two status lines before the next frame. If one is not taken, nothing
/// more is sent and arming is blocked until the robot was switched off;</item>
/// <item>an open firmware 2.x brings its own gains, which are left alone. With its support switched on, the same round also
/// reads its pages 5 (all flags) and 6 (drive belt) and turns back to page 1.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>It has to lie still this long first; after switching on the robot is still settling.</summary>
    internal static readonly TimeSpan GainsRest = TimeSpan.FromSeconds(2);

    /// <summary>Longer than the slowest answer seen (two status lines, 0.7 s).</summary>
    internal static readonly TimeSpan GainsAnswer = TimeSpan.FromSeconds(3);

    private const int SettingsPages = 4;

    private GainsState _gainsState;
    private long? _gainsRestSince;
    private (TuningSnapshot Before, TuningSnapshot? Want, RoundStep Step, long SentAt)? _gainsAwait;
    private bool _flagsRead; // in this round
    private bool _beltRead;
    private long? _gainsSeenLine;
    private int _gainsTurns;
    private int _gainsWritten;
    private readonly List<string> _gainsKept = [];

    /// <summary>What the frame under way must lead to.</summary>
    private enum RoundStep
    {
        Page,
        Gains,
        Flags,
        Belt,
        SetBelt,
    }

    private void ResetGainsLocked()
    {
        _gainsState = _link?.Profile.GoodGains.Count > 0 ? GainsState.Waiting : GainsState.None;
        _gainsRestSince = null;
        _gainsAwait = null;
        _gainsSeenLine = null;
        _gainsTurns = 0;
        _gainsWritten = 0;
        _gainsKept.Clear();
        _flagsRead = false;
        _beltRead = false;
        ResetFirmwareLocked();
    }

    /// <summary>Checked again when the frame is built.</summary>
    private bool GainsMaySendLocked(TelemetrySnapshot snapshot) =>
        !_armed && !_running && !_stopRequested && _stopConfirmed && _lockout is null
        && snapshot.IsLive && snapshot.Profile.Balance is { } rules
        && snapshot.Lean >= rules.LyingLean && snapshot.WheelPeak <= rules.StillWheel && Math.Abs(snapshot.Gyro ?? 0) <= rules.StillWheel;

    private (IBikeLink Link, DriveFrame Frame, string Reason)? EvaluateGainsLocked(IBikeLink link, long now, TelemetrySnapshot snapshot)
    {
        ConsiderTrialReadLocked(now, snapshot);
        if (_gainsState is not (GainsState.Waiting or GainsState.Working))
        {
            return null;
        }

        _gainsRestSince = GainsMaySendLocked(snapshot) ? _gainsRestSince ?? now : null;
        if (_inFlight || (_gainsAwait is { } awaited && !GainsAnsweredLocked(awaited, now, snapshot)))
        {
            return null;
        }

        if (snapshot.Tuning is not { } shown || _gainsRestSince is not { } since || _time.GetElapsedTime(since, now) < GainsRest)
        {
            return null;
        }

        if (_gainsTurns == SettingsPages)
        {
            if (NextExtraLocked(link.Profile, shown) is not { } extra)
            {
                FinishGainsLocked(shown);
                return null;
            }

            var sent = PrepareLocked(link, extra.Command, extra.Why, now, snapshot);
            if (sent is not null)
            {
                _gainsState = GainsState.Working;
                _gainsAwait = (shown, extra.Want, extra.Step, now);
                _gainsSeenLine = null;
            }

            return sent;
        }

        var page = link.Profile.GoodGains.FirstOrDefault(g => g.Factory == shown && g.Good != shown);
        var send = PrepareLocked(link, page?.Command ?? DriveCommand.NextPage, page is null ? "settings: next page" : $"settings: {page.Summary}", now, snapshot);
        if (send is null)
        {
            return null;
        }

        if (page is null && !link.Profile.IsRecordedTuning(shown))
        {
            _gainsKept.Add(shown.ToString());
        }

        NoteFirmwareLocked(link, shown); // each page passes here once per round

        _gainsState = GainsState.Working;
        _gainsAwait = (shown, page?.Good, page is null ? RoundStep.Page : RoundStep.Gains, now);
        _gainsSeenLine = null;
        return send;
    }

    /// <summary>True once the answer stood in two status lines. Fails on a wrong value or none in time.</summary>
    private bool GainsAnsweredLocked((TuningSnapshot Before, TuningSnapshot? Want, RoundStep Step, long SentAt) awaited, long now, TelemetrySnapshot snapshot)
    {
        var shown = snapshot.Tuning;
        if (shown is null || shown == awaited.Before)
        {
            _gainsSeenLine = null;
            if (_time.GetElapsedTime(awaited.SentAt, now) > GainsAnswer)
            {
                FailGainsLocked($"no answer within {GainsAnswer.TotalSeconds:0} s; it still shows {awaited.Before}");
            }

            return false;
        }

        var profile = snapshot.Profile;
        if ((awaited.Want is { } want && shown != want)
            || (awaited.Step == RoundStep.Flags && profile.ReadAllFlags(shown) is null)
            || (awaited.Step == RoundStep.Belt && profile.ReadBelt(shown) is null))
        {
            FailGainsLocked($"sent {awaited.Want?.ToString() ?? awaited.Step.ToString()}, it shows {shown}");
            return false;
        }

        _gainsSeenLine ??= snapshot.FastCount;
        if (snapshot.FastCount == _gainsSeenLine)
        {
            return false;
        }

        switch (awaited.Step)
        {
            case RoundStep.Page when profile.ReadAllFlags(awaited.Before) is null && profile.ReadBelt(awaited.Before) is null:
                _gainsTurns++;
                break;
            case RoundStep.Page:
                break; // back from page 5 or 6 to page 1: not one of the four
            case RoundStep.Gains:
                _gainsWritten++;
                _journal.Add(EventCategory.State, EventSeverity.Info, "Balance settings read back", $"{awaited.Before} -> {shown}");
                break;
            default:
                NoteExtraLocked(profile, awaited.Step, awaited.Before, shown);
                break;
        }

        _gainsAwait = null;
        return true;
    }

    private void FinishGainsLocked(TuningSnapshot shown)
    {
        if (_firmware is { IsOpen: true })
        {
            _gainsKept.Clear(); // its own gains, not somebody's test values
        }

        _gainsState = _gainsKept.Count > 0 ? GainsState.Custom : GainsState.Done;
        _baseline = shown; // from here on every change blocks driving again
        if (_round != RoundPurpose.Settings)
        {
            _journal.Add(EventCategory.State, EventSeverity.Info, _round switch { RoundPurpose.AfterRun => "Firmware state read after the run", RoundPurpose.Belt => "Drive belt settings read", RoundPurpose.Trial => "Asked again whether the firmware has confirmed itself", _ => "Zeros read back" },
                _firmware is { } f ? string.Create(CultureInfo.InvariantCulture, $"zeros {f.ZeroRoll:0.00} and {f.ZeroPitch:0.00}; reason {f.Reason}; flags {f.Flags}") : "no fourth page seen");
            _round = RoundPurpose.Settings;
            return;
        }

        if (_firmware is { IsOpen: true } open)
        {
            _journal.Add(EventCategory.State, EventSeverity.Info, "Settings read: the firmware's own gains are in use", open.Name);
            return;
        }

        _journal.Add(EventCategory.State, _gainsKept.Count > 0 ? EventSeverity.Warning : EventSeverity.Info,
            _gainsKept.Count > 0 ? "Balance settings: test values kept" : "Balance settings are set",
            string.Create(CultureInfo.InvariantCulture, $"{_gainsWritten} of {SettingsPages - 1} pages written, RAM only{(_gainsKept.Count > 0 ? $"; kept {string.Join(" | ", _gainsKept)}" : string.Empty)}"));
    }

    private void FailGainsLocked(string why)
    {
        if (_gainsState is not (GainsState.Waiting or GainsState.Working))
        {
            return;
        }

        if (_round == RoundPurpose.Trial)
        {
            // Nothing was written, and "switch it off" would cost a firmware on trial one of its three starts.
            (_gainsState, _gainsAwait, _round, _trialReadAt, _trialUnread) = (GainsState.Done, null, RoundPurpose.Settings, null, true);
            _journal.Add(EventCategory.State, EventSeverity.Warning, "The robot did not say whether its firmware has confirmed itself", $"{why}; not asked again in this connection");
            return;
        }

        _gainsState = GainsState.Failed;
        _gainsAwait = null;
        _lockout = "The balance settings were not taken. Switch the robot off and unplug USB, wait 5 seconds, then switch it on.";
        _journal.Add(EventCategory.Safety, EventSeverity.Error, "Balance settings not taken: driving blocked", why);
        RaiseAlertLocked(AlertLevel.Critical, "Balance settings not taken", $"{_lockout} Nothing more is sent.");
    }

    private string? GainsNoteLocked() => _gainsState switch
    {
        GainsState.Waiting when _round == RoundPurpose.AfterRun => "Lay the robot down with its wheels still. The app then reads why the run ended, and the zeros.",
        GainsState.Waiting when _round == RoundPurpose.Trial => "The firmware is on trial. Leave the robot lying still: the app asks again whether it has confirmed itself.",
        GainsState.Waiting when _round == RoundPurpose.Belt => "Lay the robot down with its wheels still. The app then sets and reads the drive belt values.",
        GainsState.Working when _round == RoundPurpose.Belt => "Setting the drive belt values. Leave it lying for a moment.",
        GainsState.Done when _firmware is { IsOpen: true } own => $"{own.Name} uses its own balance settings. The app leaves them alone.",
        GainsState.Working when _round != RoundPurpose.Settings => "Reading the robot's state. Leave it lying for about 5 seconds.",
        GainsState.Waiting => "Lay the robot down with its wheels still. The app then puts in the calm settings by itself.",
        GainsState.Working => "Putting in the calm settings. Leave it lying for about 5 seconds.",
        GainsState.Done when _firmware is { IsReworked: true } && _gainsWritten == 0 =>
            $"Calm settings are in: {string.Join(", ", _link?.Profile.GoodGains.Select(g => g.Summary) ?? [])}. This firmware starts with them.",
        GainsState.Done => $"Calm settings are in: {string.Join(", ", _link?.Profile.GoodGains.Select(g => g.Summary) ?? [])}. They last until it is switched off.",
        GainsState.Custom => $"Test values found and kept: {string.Join(" | ", _gainsKept)}.",
        GainsState.Failed => _lockout,
        _ => null,
    };
}
