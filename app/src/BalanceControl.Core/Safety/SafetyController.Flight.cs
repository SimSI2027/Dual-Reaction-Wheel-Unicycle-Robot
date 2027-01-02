using System.Globalization;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Safety;

/// <summary>
/// A flight that runs itself (the owner's order F8, 2026-12-24): one typed sentence, one click and the checklist once; after that the app does
/// everything. It speaks, starts when the robot is stood up, plays the next pattern of its list, fetches the black box, arms again by itself
/// once the robot lies still, says what comes next and goes on until the list is flown or Space ends it. The owner only picks the robot up
/// and lets go.
/// <list type="bullet">
/// <item>It adds no frame and no way to move: every run is a run of a <see cref="TestPattern"/>, with that pattern's gates and every stop of
/// the operator, the app and the firmware. Space, Esc, STOP, B and a spoken "stop" end the run and the flight. Between two runs, with the
/// robot not armed, Space is only a stop sent once more: the flight stays (the owner's decision, F9); Esc, STOP and "End the flight" end it.</item>
/// <item>It arms again on the strength of the checklist confirmed at its first arming, through every readiness check of <see cref="Arm"/>.
/// The start by itself still wants to see the robot lying before it is stood up.</item>
/// <item>A run that breaks off is not flown again: the next one follows (the owner's rule for flight 4; before that it was flown again once). A start the
/// robot refused was no run: it is armed again.</item>
/// <item>Before its first run it tries the link: 60 s at 50 readings a second, the robot lying (SafetyController.Line.cs).</item>
/// <item>A lost link ends the run as ever (the robot stops by itself after 1 s; from 2.9.1 on it holds its place, and the run goes on:
/// SafetyController.Gap.cs). The flight stays: when the link is back and the robot is read
/// again, supervised verification and the start by itself are put back as they were, and the flight goes on with its list.</item>
/// <item>With battery left after its list it flies the runs it was given for that ("run 1 again, then run 3", the owner, flight 2). An empty
/// battery then ends the flight; before that it asks aloud for the other battery and waits.</item>
/// <item>It never waits without a word: what it waits for is said aloud after a while, and again, because nobody looks at the screen.</item>
/// </list>
/// </summary>
public sealed partial class SafetyController
{
    /// <summary>Starts the robot refused, one after the other, before the flight gives up.</summary>
    internal const int FlightRefusalsMost = 5;

    /// <summary>What a flight waits for is said aloud after this long, and after each such time again: longer than a whole black box takes (52 s).</summary>
    internal static readonly TimeSpan FlightSaysWhy = TimeSpan.FromSeconds(75);

    /// <summary>Only his hands can end this wait, so it is said sooner.</summary>
    internal static readonly TimeSpan FlightSaysLayDown = TimeSpan.FromSeconds(12);

    private IReadOnlyList<TestPattern>? _flight;
    private IReadOnlyList<TestPattern> _flightAgain = []; // flown after the list, while the battery lasts
    private (string Why, long Since)? _flightWaitsSince; // what it waits for, and since when, or since it was last said
    private int _flightAt;
    private int _flightRunsMust; // the length of the list as it was asked for, without the runs after it
    private int _flightRefusals;
    private int _flightWhole;
    private int _flightSkipped;
    private readonly Dictionary<TestPattern, int> _flightBroke = []; // how often each run of this flight broke off
    private bool _flightArmed;     // its first arming, by hand and with the checklist, was made
    private bool _flightWaits;     // disarmed: it arms again as soon as it may
    private bool _flightLinkLost;
    private DriveMode _flightMode;
    private string? _flightWhy;    // what it waits for
    private string? _flightNote;   // how it ended
    private bool _flightOffOwed;   // the next run waits until the robot was switched off and on: the weight goes on or comes off with the motors dead
    private string? _flightOffSays;

    /// <summary>
    /// The one click. Refused unless a pattern could be switched on now (connected, disarmed, open firmware 2.3.0 or later read, supervised
    /// verification on) and the owner's sentence of the day covers every pattern of the list. The next arming, with its checklist, begins it.
    /// </summary>
    /// <param name="again">Flown after the list while the battery is good enough to arm; an empty battery then ends the flight.</param>
    /// <param name="fifty">It asks for 50 readings a second, and tries for a minute before its first run whether the link carries them.</param>
    public ArmResult BeginFlight(IReadOnlyList<TestPattern> list, IReadOnlyList<TestPattern>? again = null, bool fifty = false)
    {
        ArgumentNullException.ThrowIfNull(list);
        var calibrate = list.Any(p => p.CalibratesGyro); // flight 6's day begins and ends at the wall: SafetyController.Gyro.cs
        var result = new ArmResult(true, "The flight is on. Arm once, with the checklist; from then on it runs itself. Space ends it.");
        Run(_ =>
        {
            // The owner's decision, F9: it says why when it cannot start, on the screen and aloud. Nobody looks at the screen.
            if ((list.Count == 0 ? "its list is empty." : FlightGateLocked(list.Concat(again ?? []), fifty, calibrate)) is { } gate)
            {
                result = new ArmResult(false, $"The flight cannot start: {gate}");
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Flight not started", result.Message);
                SayLocked(result.Message);
                return;
            }

            _flightFast = fifty ? 50 : null;
            _lineNote = null;
            if (SwitchPatternLocked(list[0]) is { } why)
            {
                _flightFast = null;
                result = new ArmResult(false, $"The flight cannot start: {why}");
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Flight not started", result.Message);
                SayLocked(result.Message);
                return;
            }

            (_flight, _flightAt, _flightRefusals, _flightWhole, _flightSkipped) = (list, 0, 0, 0, 0);
            (_flightArmed, _flightWaits, _flightLinkLost, _flightWhy, _flightNote) = (false, false, false, null, null);
            (_flightAgain, _flightWaitsSince, _flightRunsMust) = (again ?? [], null, list.Count);
            _flightBroke.Clear();
            _pulls.Clear();
            (_flightOffOwed, _flightOffSays) = (false, null);
            (_calibratesFlight, _flightGyro, _flightFirstGyro) = (calibrate, calibrate ? FlightGyro.First : FlightGyro.None, null);
            _connection.KeepReconnecting = true; // a flight does not give up on its link after 30 s
            if (!_autoStart)
            {
                _autoStart = true;
                CancelCountLocked();
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Start by itself ON for this session", "for the flight");
            }

            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Flight ON: it runs itself",
                string.Create(CultureInfo.InvariantCulture, $"{list.Count} runs: {string.Join("; ", list.Select(p => p.Name))}. A run that breaks off is not flown again. {(fifty ? "50 readings a second, if the link carries them. " : string.Empty)}{(calibrate ? "The gyro is calibrated before the first run and after the last. " : string.Empty)}Space ends it."));
        });
        return result;
    }

    /// <summary>Why "Fly the day" cannot begin now, as a sentence that says what to do; null: it can.</summary>
    private string? FlightGateLocked(IEnumerable<TestPattern> all, bool fifty, bool calibrate) =>
        _link is not { IsConnected: true } ? "no robot is connected. Connect first."
        : _running ? "a run is on. End it with the Space key, lay the robot down, then click again."
        : _armed ? "the app is armed for a run by hand. Press the Space key to disarm, then click again."
        : !_openFirmware ? "the open firmware's commands are switched off. Switch them on in Settings, under Experimental."
        : _gyro is not null ? "a calibration of the gyro is on. Bring it to its end, or end it, then click again."
        : (fifty || calibrate) && !_fastData ? "the fast data is switched off. Switch it on in Settings, under Experimental."
        : _firmware is not { IsOpen: true, OpenCommands: true } ? "the robot's firmware version is not read yet. Leave the robot lying still for a few seconds, then click again."
        : all.Any(p => p.NeedsHome) && !HomesLocked ? string.Create(CultureInfo.InvariantCulture, $"the robot has firmware {_firmware.VersionText}, and these runs end with \"come home\", which needs 2.5.0.")
        : all.Any(p => p.NeedsDistance) && !DrivesByDistanceLocked ? string.Create(CultureInfo.InvariantCulture, $"the robot has firmware {_firmware.VersionText}, and these runs drive by distance or turn by 180 degrees, which needs 2.7.0.")
        : all.Any(p => p.DropsLink) && !HoldsLocked ? string.Create(CultureInfo.InvariantCulture, $"the robot has firmware {_firmware.VersionText}, and in one of these runs the app drops its own link, which needs 2.9.1.")
        : calibrate && !TakesScaleLocked ? string.Create(CultureInfo.InvariantCulture, $"the robot has firmware {_firmware.VersionText}, and this day begins with a calibration of the gyro, which needs 2.9.3.")
        : all.FirstOrDefault(p => p.FirstVersion > _firmware.Version) is { } made ? string.Create(CultureInfo.InvariantCulture, $"the robot has firmware {_firmware.VersionText}, and \"{made.Name}\" is made for {made.FirstVersion / 100}.{made.FirstVersion / 10 % 10}.{made.FirstVersion % 10} or later. Write that firmware first.")
        : !_supervised ? "supervised verification is off. Switch it on, with you next to the robot, then click again."
        : all.Any(p => !ApprovedLocked(p)) ? $"it needs your sentence, typed today: {TestPattern.FlightApproval} {DateOnly.FromDateTime(_time.GetLocalNow().DateTime):yyyy-MM-dd}"
        : null;

    /// <summary>A flight is on, or its sentence was typed today (the owner's decision, F9: Enter does nothing on a flight day).</summary>
    private bool FlightDayLocked => _flight is not null || _patternApprovals.Contains((TestPattern.FlightApproval, DateOnly.FromDateTime(_time.GetLocalNow().DateTime)));

    /// <summary>
    /// Ends the flight; a run that is on goes on as any run. F22: armed for the next run, but not started, it is disarmed as well. (Flight 8: the flight's
    /// end left it armed, he stood the robot up, and it ran.)
    /// </summary>
    public void EndFlight(string why = "switched off")
    {
        Run(_ =>
        {
            var on = _flight is not null;
            EndFlightLocked(why);
            if (on && _armed && !_running)
            {
                DisarmLocked("the flight was ended");
            }
        });
    }

    private void EndFlightLocked(string why)
    {
        if (_flight is not { } list)
        {
            return;
        }

        _flightNote = string.Create(CultureInfo.CurrentCulture, $"The flight ended ({why}): {_flightWhole} of {(_flightAt >= _flightRunsMust ? Math.Max(_flightRunsMust, _flightWhole + _flightSkipped) : list.Count)} runs whole{(_flightSkipped > 0 ? string.Create(CultureInfo.CurrentCulture, $", {_flightSkipped} broke off") : string.Empty)}.");
        (_flight, _flightWaits, _flightWhy, _flightFast, _line) = (null, false, null, null, null);
        (_calibratesFlight, _flightGyro) = (false, FlightGyro.None);
        _fastCarried = Math.Min(_fastCarried, _fastMost);
        _connection.KeepReconnecting = false;
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Flight off", _flightNote);
    }

    /// <summary>The first arming of a flight is the operator's own, with the checklist: from it the flight has its mode.</summary>
    private void FlightArmedByHandLocked(DriveMode mode)
    {
        if (_flight is not null && !_flightArmed)
        {
            (_flightArmed, _flightMode) = (true, mode);
            if (_flightGyro == FlightGyro.First)
            {
                // The checklist is confirmed and every readiness check was made. The calibration needs the motors off and the robot not armed; the
                // flight arms again by itself once it is over and the robot lies.
                DisarmLocked("the calibration of the gyro comes first");
                return;
            }

            BeginLineCheckLocked(_time.GetTimestamp());
            SayLocked(_line is not null
                ? "I test the link for one minute. Leave it lying, hands off."
                : $"{_flight[_flightAt].Called} Stand it up and let go.");
        }
    }

    /// <summary>With every end of a run, after the pattern has said whether it was whole.</summary>
    private void FlightRunEndedLocked(string reason, bool neverRan)
    {
        if (_flight is not { } list || !_flightArmed)
        {
            return;
        }

        if (neverRan && reason is not ("e-stop" or "disarm" or "closing" or "supervised verification off" or "internal error" or "link lost"))
        {
            reason = "start refused"; // the app ended it while the robot still waited for its moment (a lean, say): no run was flown
        }

        var (falls, news) = (string.Empty, _ladderNews); // flight 12: what the run's last ladder held is said with its end
        _ladderNews = null;
        if (_resume is { } left && ReferenceEquals(left.Pattern, list[_flightAt]) && !neverRan && reason is not ("test pattern done" or "start refused" or "link lost")
            && left.Pattern.BrokeAt(left.Pattern.UsesZone ? left.Step : left.Step - 1) is { } fell) // (flight 14 goes on with the block that broke, the others with the one after it)
        {
            _blockBroke[fell] = _blockBroke.GetValueOrDefault(fell) + 1; // (flight 12: a rung counts for its ladder)
            if (_rung is { } broke && broke.Ladder == fell)
            {
                RungBrokeLocked(broke); // what the ladder held for sure ends below it
            }

            _resume = NotLeftOutLocked(left.Pattern, left.Step) is { } further ? (left.Pattern, further) : null;
            if (left.Pattern.FallsMost > 0 && ++_runBroke >= left.Pattern.FallsMost && _resume is not null)
            {
                _resume = null; // the owner's order F28: "at most 12 falls"
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Flight: the run is over", string.Create(CultureInfo.InvariantCulture, $"{_runBroke} of its blocks broke off"));
                falls = string.Create(CultureInfo.InvariantCulture, $"{_runBroke} falls: this run is over. ");
            }
        }

        string? goesOn = null;
        switch (reason)
        {
            case "e-stop" or "disarm" or "closing" or "supervised verification off" or "internal error":
                EndFlightLocked(reason == "e-stop" ? $"stopped ({_stopSource})" : reason);
                return;

            case "test pattern done":
                _flightWhole++;
                (_flightAt, _flightRefusals) = (_flightAt + 1, 0);
                break;

            case "link lost" when neverRan:
                _flightLinkLost = true;
                break; // the robot still waited for its moment: no run

            case "start refused":
                if (++_flightRefusals >= FlightRefusalsMost)
                {
                    EndFlightLocked("the robot refused the start five times");
                    SayLocked("The robot refuses the start. The flight is off.");
                    return;
                }

                break; // no run: armed again

            case var _ when _resume is { } resume && ReferenceEquals(resume.Pattern, list[_flightAt]):
                // Flight 10 (the owner's order F25): a long run goes on at its next block; he only stands the robot up.
                _flightLinkLost |= reason == "link lost";
                goesOn = resume.Pattern.Steps[resume.Step].Block;
                _flightRefusals = 0;
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Flight: a block broke off, the run goes on at its next block", $"{reason}; next: {goesOn}");
                break;

            default:
                _flightLinkLost |= reason == "link lost";
                _flightSkipped++;
                (_flightAt, _flightRefusals) = (_flightAt + 1, 0);
                _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Flight: a run broke off, the next one follows", $"{reason}; it is not flown again");
                var broken = list[_flightAt - 1];
                _flightBroke[broken] = _flightBroke.GetValueOrDefault(broken) + 1;
                if (!broken.HasBlocks && _flightBroke[broken] >= (broken == TestPattern.ShowEight ? 1 : 2))
                {
                    // The owner's orders: once "the eight" of flight 7's shows broke off, the later rounds go without it; any other run after it broke off twice (flight 8).
                    // A run in blocks is never left out: "Run C goes round until the app no longer arms or I say stop" (flight 10); its blocks are, one by one.
                    var fixedRuns = Math.Max(_flightAt, _flightRunsMust);
                    _flightAgain = [.. _flightAgain.Where(p => p != broken)];
                    _flight = list = [.. list.Take(fixedRuns), .. list.Skip(fixedRuns).Where(p => p != broken)];
                    _journal.Add(EventCategory.Safety, EventSeverity.Info, "Flight: a run is left out of the later rounds", broken.Name);
                }

                break;
        }

        if (_flightAt >= list.Count && _flightAgain.Count > 0)
        {
            (_flight, _flightAgain) = ([.. list, .. _flightAgain], []);
            list = _flight;
            _journal.Add(EventCategory.Safety, EventSeverity.Info, "Flight: its list is flown, more while the battery lasts",
                string.Join("; ", list.Skip(_flightAt).Select(p => p.Name)));
        }

        if (_flightAt >= list.Count && _calibratesFlight)
        {
            (_flightGyro, _flightWaits) = (FlightGyro.Last, true);
            SayLocked($"{(reason == "test pattern done" ? "Whole." : "That run broke off.")} The runs are flown. Leave it lying a moment. Then once more to the wall.");
            return;
        }

        if (_flightAt >= list.Count)
        {
            EndFlightLocked("its list is flown");
            SayLocked($"{news}{falls}The flight is flown.");
            return;
        }

        _flightWaits = true;
        var next = _flightAt < _flightRunsMust ? $"Next: {list[_flightAt].Called}" : "The list is flown. I look at the battery.";
        if (reason != "start refused" && _flightAt > 0 && goesOn is null)
        {
            // The weight (F22): put on, or taken off again, while the robot is switched off. The flight goes on by itself once it is back.
            var weight = WeightSaysLocked(list[_flightAt - 1]);
            _flightOffSays = list[_flightAt].Before ?? (weight is not null && weight.Contains("Take it off", StringComparison.Ordinal) ? "Switch off, take the weight off, switch on." : null);
            _flightOffOwed = _flightOffSays is not null;
            next = $"{weight}{(weight is null ? string.Empty : " ")}{next}{(_flightOffOwed ? " Leave it lying and switched on: I say when to switch off." : string.Empty)}"; // the black box first
        }

        next = _scoreText is null ? next : $"{_scoreText}. {next}"; // the owner's order F24: orders done right
        SayLocked(reason switch
        {
            "test pattern done" => $"{news}Whole. {next}",
            "start refused" => "Not started. Again.",
            "link lost" when _link is not null => $"The link is back, but the robot no longer runs. {next}",
            "link lost" when _gapWhy is not null => "Its motors are off now. Reconnecting.",
            "link lost" => "The link dropped. Reconnecting.",
            _ when goesOn is not null && _hit => $"It hit something, so the figure is off. Stand it up at the start: it goes on with {goesOn}.",
            _ when goesOn is not null => $"That block broke off. Stand it up again: it goes on with {goesOn}.",
            _ when falls.Length > 0 => $"{falls}{next}",
            _ when _hit => $"It hit something, so the run is off. {next}",
            _ => $"That run broke off. {next}",
        });
    }

    /// <summary>Disarmed while armed and not started (the link, the app's own five minutes, a rule): the owner's own stop ends the flight, anything else arms again.</summary>
    private void FlightDisarmedIdleLocked(string reason)
    {
        if (_flight is null || !_flightArmed)
        {
            return;
        }

        if (reason is "e-stop" or "disarm" or "closing" or "supervised verification off" or "internal error")
        {
            EndFlightLocked(reason == "e-stop" ? $"stopped ({_stopSource})" : reason);
            return;
        }

        if (reason == "link lost" && !_flightLinkLost)
        {
            _flightLinkLost = true;
            SayLocked("The link dropped. Reconnecting.");
        }

        _flightWaits = true;
    }

    /// <summary>A new link, or none: the pattern is off with it; the flight stays and goes on when the robot is read again.</summary>
    private void FlightLinkChangedLocked()
    {
        if (_flight is not null && _flightArmed)
        {
            _flightWaits = true;
            _flightLinkLost = true;
            _flightOffOwed = false; // it was switched off, as he was asked
        }
    }

    /// <summary>
    /// Disarmed, with nothing else to send: arms the flight's next run as soon as everything a first arming asks for holds. True: armed.
    /// </summary>
    private bool FlightArmsLocked(long now, TelemetrySnapshot snapshot)
    {
        if (_flight is not { } list || !_flightWaits || _armed)
        {
            return false;
        }

        if (FlightCalibratesLocked(now, snapshot))
        {
            return false;
        }

        _flightWhy = FlightWaitsForLocked(snapshot, out var say);
        if (_flightWhy is not null)
        {
            FlightSaysWhyLocked(now, say);
            return false;
        }

        if (_flightAt >= _flightRunsMust && list[_flightAt] == TestPattern.Flight8LabSets && _flightAt + 1 < list.Count && !(snapshot.Battery > TestPattern.LabAgainFrom))
        {
            // The owner's order for flight 8: the lab once more only above 23.6 V; the wild ones follow until the battery no longer arms.
            _flight = list = [.. list.Take(_flightAt), .. list.Skip(_flightAt + 1)];
            _journal.Add(EventCategory.Safety, EventSeverity.Info, "Flight: the lab is not flown once more",
                string.Create(CultureInfo.InvariantCulture, $"the battery reads {snapshot.Battery:0.0} V, not above {TestPattern.LabAgainFrom:0.0}"));
        }

        if (_flightAt >= _flightRunsMust && TestPattern.AgainAbove(list[_flightAt]) is > 0 and var volts && !(snapshot.Battery > volts))
        {
            // The runs after the list are for a battery that is still good; what it reads now is at rest: the robot has lain since the last run.
            _flight = [.. list.Take(_flightRunsMust)]; // "4 of 4 runs whole": what was not to be flown is not counted
            if (_calibratesFlight)
            {
                _flightGyro = FlightGyro.Last;
                return false;
            }

            EndFlightLocked(string.Create(CultureInfo.CurrentCulture, $"its list is flown, and the battery reads {snapshot.Battery:0.0} V, not above {volts:0.0}"));
            SayLocked("The flight is flown.");
            return false;
        }

        if (!_supervised || !_autoStart)
        {
            // Gone with the link. The owner is at the robot: a flight is nothing else. Put back as they were when he began it.
            (_supervised, _autoStart) = (true, true);
            _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Supervised verification and the start by itself are on again", "for the flight that was on when the link dropped (the owner's order F8)");
        }

        if (_alert is { Title: "Connection lost" or "Connection lost while moving" or "Connection lost while balancing" or "No answer from the robot" or "Run ended" or "The robot refused the start" })
        {
            _alert = null; // told aloud, logged, and the stop is confirmed: nothing is left to answer
        }

        if (SwitchPatternLocked(list[_flightAt]) is { } why)
        {
            _flightWhy = why;
            return false;
        }

        var armed = ArmLocked(_flightMode, snapshot);
        if (!armed.Success)
        {
            _flightWhy = armed.Message;
            return false;
        }

        (_flightWaits, _flightWhy, _flightWaitsSince) = (false, null, null);
        _journal.Add(EventCategory.Safety, EventSeverity.Warning, "Armed again (the flight)",
            string.Create(CultureInfo.InvariantCulture, $"run {_flightAt + 1} of {list.Count}: {list[_flightAt].Name}; the checklist confirmed at the flight's first arming stands"));
        if (_flightFast == 50 && _lineNote is null)
        {
            BeginLineCheckLocked(now); // the first one was cut short with its arming
        }

        SayLocked($"{(_flightLinkLost ? $"The link is back. {list[_flightAt].Called} " : _flightAt >= _flightRunsMust ? $"The battery is good. {list[_flightAt].Name}, once more. {(list[_flightAt].Place is null ? string.Empty : $"{list[_flightAt].Where} ")}" : list[_flightAt].Place is not null ? $"{list[_flightAt].Where} " : string.Empty)}{(_line is null ? "Stand it up." : "I test the link for one minute. Leave it lying.")}");
        _flightLinkLost = false;
        return true;
    }

    /// <summary>What still keeps the next run from being armed, for the screen; <paramref name="say"/>: the same for the ear. Null: nothing.</summary>
    private string? FlightWaitsForLocked(TelemetrySnapshot snapshot, out string say)
    {
        say = "I wait for the robot's data.";
        if (_link is not { IsConnected: true } || !snapshot.IsLive)
        {
            return "the robot's data";
        }

        say = "I wait for the robot to answer."; // never the word the microphone listens for
        if (_stopRequested || !_stopConfirmed)
        {
            return "the stop to be confirmed";
        }

        say = "I wait for the robot's settings. Leave it lying still.";
        if (!_openFirmware || _firmware is not { IsOpen: true, OpenCommands: true, Laws: true })
        {
            return "the firmware's version to be read";
        }

        if (_flightGyro == FlightGyro.First)
        {
            return null; // it may be in his hands already
        }

        // Before the black box: it is fetched from a robot that lies, and from no other.
        say = FlightLayDown;
        if (snapshot.Profile.Balance is not { } rules || !(snapshot.Lean >= rules.LyingLean))
        {
            return "the robot to lie down";
        }

        say = "Still fetching the black box. Leave it lying still.";
        if (_box is BoxStage.Wanted or BoxStage.Asked or BoxStage.Arriving)
        {
            return "the black box";
        }

        if (_flightOffOwed && _flightOffSays is { } off)
        {
            say = off;
            return "the weight: switch the robot off, change it, switch on";
        }

        if (_flightGyro == FlightGyro.Last)
        {
            return null; // no run follows: the battery and the rest no longer matter
        }

        if (snapshot.Battery is { } volts && volts > 0 && volts < snapshot.Profile.Rules.MinBattery)
        {
            say = FlightBattery;
            return string.Create(CultureInfo.CurrentCulture, $"the other battery: this one reads {volts:0.0} V, and a run is armed from {snapshot.Profile.Rules.MinBattery:0.0} V");
        }

        if (ReadinessLocked(_flightMode, snapshot) is { CanArm: false } readiness && readiness.FirstFailure is { } failure && failure.Title is not "Supervised verification")
        {
            say = $"I wait. {failure.Title}.";
            return failure.Detail;
        }

        return null;
    }

    private const string FlightLayDown = "Lay it down.";
    private const string FlightBattery = "The battery is low. Switch off, change it, lay the robot down, switch on. The flight goes on by itself.";

    /// <summary>Nobody looks at the screen: what the flight waits for is said aloud, an empty battery at once.</summary>
    private void FlightSaysWhyLocked(long now, string say)
    {
        var since = _flightWaitsSince is { } waiting && waiting.Why == say ? waiting.Since : (long?)null;
        if (say == FlightBattery && since is null)
        {
            if (_flightAgain.Count == 0 && _flightRunsMust <= _flightAt)
            {
                EndFlightLocked("its list is flown, and the battery is used up");
                SayLocked("The flight is flown. The battery is used up.");
                return;
            }

            SayLocked(say);
        }
        else if (say == _flightOffSays && since is null)
        {
            SayLocked(say); // its black box is in: now
        }
        else if (since is { } at && _time.GetElapsedTime(at, now) >= (say == FlightLayDown ? FlightSaysLayDown : FlightSaysWhy))
        {
            SayLocked(say);
            since = null; // from now on again
        }

        _flightWaitsSince = (say, since ?? now);
    }

    private string? FlightTextLocked() =>
        _flight is not { } list ? _flightNote
        : !_flightArmed ? string.Create(CultureInfo.CurrentCulture, $"The flight is on: {list.Count} runs. Arm once, with the checklist; then it runs itself. Space stops a run and ends the flight.")
        : _flightGyro != FlightGyro.None ? $"Flight: the calibration of the gyro {(_flightGyro == FlightGyro.First ? "before the first run" : "after the last run")}. {_gyro?.Text}{(_gyro is null && _flightWhy is { } wants ? $"It waits for {wants}." : string.Empty)}"
        : string.Create(CultureInfo.CurrentCulture, $"Flight: run {_flightAt + 1} of {list.Count}, {list[_flightAt].Name}{(_flightAt >= _flightRunsMust ? " (once more)" : string.Empty)}.{(list[_flightAt].Place is null ? string.Empty : $" {list[_flightAt].Where}")}{(_scoreText is { } scored ? $" The last run: {scored.ToLowerInvariant()}." : string.Empty)}{(_pullText is { } pull ? $" {pull}." : string.Empty)}{(_line is not null ? " Testing the link for a minute: leave the robot lying." : _lineNote is { } line ? $" {line}" : string.Empty)}{(_flightWaits && _flightWhy is { } why ? $" Waiting for: {why}" : string.Empty)} {(_armed ? "Space stops the run and ends the flight." : "Esc or \"End the flight\" ends it; Space only does once the robot is armed.")}");
}
