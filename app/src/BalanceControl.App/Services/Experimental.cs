namespace BalanceControl.App.Services;

/// <summary>
/// What an experimental switch says about itself, in three sentences: what it turns on, what was tried and where, and what
/// stays as it is with it on. "Tried" follows docs/development/LEDGER.md: change it on the day something was tried.
/// </summary>
public sealed record Experimental(string Name, string TurnsOn, string Tried, string Stays)
{
    /// <summary>The one sentence over all of them.</summary>
    public const string Fence = "Not finished. Each of these has been tried only as far as it says. All are off until you turn them on.";

    public static Experimental OpenFirmware { get; } = new(
        "Open firmware 2.x",
        "For a unicycle that runs the project's open firmware: all its warnings, the drive belt settings and turns by angle.",
        "On the unicycle on 21 December 2026 and on three flights, 24 and 25 December 2026, with open firmware 2.0.2 to 2.6.1. The drive by distance and half and full turns (2.7.0) and the drive belt settings: in the simulator only.",
        "Other firmware never gets these commands, and the app never installs, saves or updates a firmware.");

    public static Experimental FastData { get; } = new(
        "Fast data without the cable",
        "While armed, an open firmware from 2.0.4 on sends its heading, wheel speeds and motor commands over Bluetooth 25 times a second: what the USB cable carried. The app shows the heading and records it all.",
        "On the unicycle on 24 and 25 December 2026, flights 2 and 3: 24 minutes of runs at 25 a second, and no run was lost to the link. If frames go missing the app asks for fewer.",
        "Nothing new is sent: the app sends “show page 5” twice within a second, and the released stick once a second while armed. The stop rules read the status line; if it comes late in a run they watch the wheels and the lean in the fast data, and a second without any sign of the robot is a lost link. Needs the open firmware switch.");

    public static Experimental Conductor { get; } = new(
        "Test conductor",
        "Leads you through hands-on tests by voice, with Windows' own speech engine, on this PC only. The microphone is open only while a test runs.",
        "In the simulator only. On 19 December 2026 the microphone gave no signal and a spoken \u201Cstop\u201D was not heard: do not rely on it.",
        "Nothing you say can arm the robot or start a motor.");

    public static Experimental Countdown { get; } = new(
        "Countdown start",
        "For the unicycle's start by itself: the voice tells you which way to lean, then counts three, two, one, go.",
        "In the simulator only, not on a robot yet.",
        "It begins only with Enter or a click, never with a word. Space, Esc, STOP and the word \u201Cstop\u201D end it.");

    public static Experimental BenchDay { get; } = new(
        "Bench day",
        $"For when you are alone with the unicycle and nobody sits at Space. {Core.Safety.BenchDay.Text} It says so aloud. While armed, the microphone is open for the word \u201Cstop\u201D.",
        "On the unicycle on 19 December 2026: four runs, and none reached its limits. Its stops themselves: in the simulator only.",
        "It can only stop sooner, never later: Space, Esc, STOP and B on a controller still stop.");

    public static Experimental FastDataFull { get; } = new(
        "Fast data at 50 a second",
        "For a day of measurements: the fast data comes 50 times a second instead of 25. That fills the robot's Bluetooth link to 95 %; at 25 a second it is half full.",
        "On the unicycle on 23 December 2026: 8 minutes of runs, then one frame got no answer and the stop did not arrive; the robot stopped by itself. Whether the full link was the cause is not known.",
        "Nothing else changes: the same commands ask for it, and the app goes down to 25 by itself when frames go missing or the link stalls; the run goes on. A flight has its own switch on the Drive page and tests the link for a minute first. Needs the fast data switch.");

    public static Experimental RunAgain { get; } = new(
        "Run again with Enter",
        "For the unicycle, with a keyboard at the robot: within three minutes of a run's end, Enter on the Drive page arms again without the dialog. The checklist you confirmed before that run stands. A rising sound says it is armed; then stand the robot up.",
        "In the simulator only, not on a robot yet.",
        "Nothing else changes: every readiness check is made again, the start by itself still wants to see the robot lying first, and Space stops as ever. Later than three minutes, or in a new connection, you arm with the checklist.");

    public static IReadOnlyList<Experimental> All { get; } = [OpenFirmware, FastData, FastDataFull, Conductor, Countdown, BenchDay, RunAgain];
}
