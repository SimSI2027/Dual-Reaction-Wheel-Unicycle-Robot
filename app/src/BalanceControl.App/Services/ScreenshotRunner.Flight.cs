using System.Diagnostics;
using System.Globalization;
using System.IO;
using BalanceControl.App.Controls;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// <c>--screenshots &lt;folder&gt; --shot flight-light</c> (or <c>flightrough-light</c>): the whole flight day on the screen with nobody at the PC, against
/// the simulator only. The sentence is typed, "Fly the day" is pressed on its page, the simulated owner follows the voice (flight 8: the lab first, which takes a tenth of its time here; then the sprint, curves, circles and spins); every
/// word the app would say is written down with its time and its picture. <c>flightrough</c> has what a day has: two turns for three at the wall, a fall,
/// a lost link, a low battery. In real time: about twelve minutes.
/// </summary>
public sealed partial class ScreenshotRunner
{
    private static readonly TimeSpan DayMost = TimeSpan.FromMinutes(25);

    private async Task FlyTheDay(SimulatedUnicycle unicycle, bool rough)
    {
        Motion.Suppressed = false;
        settingsPage.OpenFirmware = true;
        settingsPage.FastData = true; // "Fly the day" refuses without it, and says so
        unicycle.SetFirmware(BalanceControl.Core.Devices.Unicycle.UnicycleFirmware.FirstThatFindsItsBalance); // flight 9 is flown with nothing older
        unicycle.QuickLab = true; // the lab's 4 minutes are 25 s here: the rehearsal is for the talk between the app and the robot
        unicycle.SetBattery(24.9);
        unicycle.LayDown();
        simulator.OwnerMode = DemoOwnerMode.Off;
        await Settle(2000);

        var clock = Stopwatch.StartNew();
        var said = new Queue<(double At, string Text)>();
        void OnCue(object? sender, CountdownCueEventArgs e)
        {
            lock (said)
            {
                said.Enqueue((clock.Elapsed.TotalSeconds, e.Text));
            }
        }

        safety.CountdownCue += OnCue;
        await using var words = new StreamWriter(Path.Combine(_folder, $"{_variant}-words.txt")) { AutoFlush = true };
        try
        {
            await dashboard.FindBikeCommand.ExecuteAsync(null);
            await WaitFor(() => dashboard.Devices.Any(d => d.Name == unicycle.Name), 5);
            await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == unicycle.Name));
            await WaitFor(() => safety.WhyNoBelt() is null, 30); // its version and settings were read
            safety.SetSupervised(true, confirmed: true);
            navigator.Navigate(typeof(DrivePage));
            await Settle(700);
            for (var i = 0; i < BalancePointCheck.Needed; i++) // the throw-away settings know no balance point; on the real PC it is kept
            {
                unicycle.HoldAtBalancePoint();
                await Settle(11000);
                drive.Run.RecordPointCommand.Execute(null);
            }

            unicycle.LayDown();
            simulator.OwnerMode = rough ? DemoOwnerMode.RoughDay : DemoOwnerMode.FollowsGuide;
            drive.Run.FlightTyped = drive.Run.FlightSentence;
            await Capture("sentence-typed");
            drive.Run.ApproveFlightCommand.Execute(null);
            await WaitFor(() => safety.CheckReadiness(DriveMode.Supervised).CanArm, 40);

            // The button opens the arming dialog with the day's one checklist: a picture of it, then it is confirmed as the button "Arm" would.
            drive.Run.FlyTheDayCommand.Execute(null);
            await words.WriteLineAsync($"Fly the day: {drive.Run.FlightMessage ?? "taken"}");
            await Settle(1200);
            await Capture("checklist");
            dialogs.Current?.Hide();
            await Settle(400);
            ArmSimulated();

            var shot = 0;
            while (safety.Status.FlightOn && clock.Elapsed < DayMost)
            {
                (double At, string Text) cue = default;
                lock (said)
                {
                    cue = said.Count > 0 ? said.Dequeue() : default;
                }

                if (cue.Text is null)
                {
                    await Task.Delay(50);
                    continue;
                }

                if (cue.Text.Contains("once more", StringComparison.Ordinal))
                {
                    unicycle.SetBattery(22.9); // the wild ones go round until the battery no longer arms: one of them is enough to see it
                }

                if (cue.Text.Contains("Switch off, ", StringComparison.Ordinal))
                {
                    unicycle.PowerOff(); // the weight goes on
                    await Settle(6000);
                    unicycle.PowerOn();
                }

                await words.WriteLineAsync(string.Create(CultureInfo.InvariantCulture, $"{cue.At,7:0.0} s  {++shot:000}  {cue.Text}"));
                await Capture($"{shot:000}", settle: false);
            }

            await Settle(1500);
            lock (said)
            {
                while (said.TryDequeue(out var last))
                {
                    words.WriteLine(string.Create(CultureInfo.InvariantCulture, $"{last.At,7:0.0} s       {last.Text}"));
                }
            }

            await Capture("the-day-is-over");
            await words.WriteLineAsync(string.Create(CultureInfo.InvariantCulture, $"over after {clock.Elapsed.TotalSeconds:0} s; the flight is {(safety.Status.FlightOn ? "STILL ON" : "off")}"));
            logger.LogInformation("Flight day on the screen: {Shots} words, {Seconds:0} s", shot, clock.Elapsed.TotalSeconds);
        }
        finally
        {
            safety.CountdownCue -= OnCue;
            simulator.OwnerMode = DemoOwnerMode.Off;
        }
    }
}
