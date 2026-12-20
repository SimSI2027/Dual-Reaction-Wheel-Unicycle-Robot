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
        "In the simulator only. Open firmware 2.0.0 has not been on a robot yet.",
        "Other firmware never gets these commands, and the app never installs, saves or updates a firmware.");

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

    public static IReadOnlyList<Experimental> All { get; } = [OpenFirmware, Conductor, Countdown, BenchDay];
}
