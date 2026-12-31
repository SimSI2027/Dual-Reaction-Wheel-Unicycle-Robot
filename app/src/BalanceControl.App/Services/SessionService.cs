using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Start-up options from the command line. <c>--screenshots &lt;folder&gt;</c> alone runs every theme
/// and scale, one after the other, each in its own process started with <c>--shot &lt;theme&gt;-&lt;scale&gt;</c>.
/// <c>--camera</c> lets the app hear the camera tool (camera/) on the PC's own loopback: without it nothing listens, and no true place is ever told (the gate, F28).
/// </summary>
public sealed record StartupOptions(bool ForceDemo, string? ScreenshotFolder, string? Shot = null, bool Camera = false)
{
    public static StartupOptions Parse(IReadOnlyList<string> args)
    {
        string? shots = null;
        string? shot = null;
        var demo = false;
        var camera = false;
        for (var i = 0; i < args.Count; i++)
        {
            if (string.Equals(args[i], "--demo", StringComparison.OrdinalIgnoreCase))
            {
                demo = true;
            }
            else if (string.Equals(args[i], "--camera", StringComparison.OrdinalIgnoreCase))
            {
                camera = true;
            }
            else if (string.Equals(args[i], "--screenshots", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Count)
            {
                shots = args[++i];
                demo = true; // screenshots always use the simulator
            }
            else if (string.Equals(args[i], "--shot", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Count)
            {
                shot = args[++i];
            }
        }

        return new StartupOptions(demo, shots, shots is null ? null : shot, camera && shots is null);
    }
}

/// <summary>Demo mode switching and orderly shutdown (stop first, then disconnect).</summary>
public sealed class SessionService(
    AppTransportProvider transports,
    ConnectionManager connection,
    SafetyController safety,
    SettingsStore settings,
    BalancePointStore balancePoint,
    FlightApprovalStore flightApproval,
    EventJournal journal,
    StartupOptions options,
    ILogger<SessionService> logger)
{
    public bool DemoMode => transports.DemoMode;

    public void Initialise()
    {
        transports.DemoMode = options.ForceDemo || settings.Current.DemoMode;
        balancePoint.Reload();
        flightApproval.Reload();
        safety.Policy = settings.Current.ToPolicy();
        safety.SetOpenFirmware(settings.Current.OpenFirmware);
        safety.SetFastData(settings.Current.FastData);
        safety.SetFastDataMost(settings.Current.FastDataFull ? 50 : 25);
        safety.SetCountdown(settings.Current.CountdownStart);
        safety.SetBenchDay(settings.Current.BenchDay);
        safety.SetRunAgain(settings.Current.RunAgain);
        settings.Changed += (_, s) =>
        {
            safety.Policy = s.ToPolicy();
            if (!safety.SetOpenFirmware(s.OpenFirmware))
            {
                settings.Update(now => now with { OpenFirmware = !s.OpenFirmware }); // refused while armed: the switch goes back
            }

            if (!safety.SetFastData(s.FastData))
            {
                settings.Update(now => now with { FastData = !s.FastData });
            }

            if (!safety.SetFastDataMost(s.FastDataFull ? 50 : 25))
            {
                settings.Update(now => now with { FastDataFull = !s.FastDataFull });
            }

            if (!safety.SetCountdown(s.CountdownStart))
            {
                settings.Update(now => now with { CountdownStart = !s.CountdownStart });
            }

            if (!safety.SetBenchDay(s.BenchDay))
            {
                settings.Update(now => now with { BenchDay = !s.BenchDay });
            }

            if (!safety.SetRunAgain(s.RunAgain))
            {
                settings.Update(now => now with { RunAgain = !s.RunAgain });
            }
        };
        journal.Add(EventCategory.App, EventSeverity.Info, $"Balance Control {AppInfo.Version} started", transports.DemoMode ? "demo mode (simulated robots)" : "Bluetooth LE");
    }

    /// <summary>Switches between the simulated bike and Bluetooth. Disconnects first (stop, then close).</summary>
    public async Task SetDemoModeAsync(bool on)
    {
        if (on == transports.DemoMode)
        {
            return;
        }

        connection.CancelScan();
        connection.CancelReconnect();
        if (connection.IsConnected || connection.Bike is not null)
        {
            await safety.DisconnectAsync(on ? "switching to demo mode" : "leaving demo mode").ConfigureAwait(true);
        }

        transports.DemoMode = on;
        balancePoint.Reload();
        flightApproval.Reload();
        if (!options.ForceDemo || !on)
        {
            settings.Update(s => s with { DemoMode = on });
        }

        journal.Add(EventCategory.App, EventSeverity.Info, on ? "Demo mode on (simulated robots)" : "Demo mode off (Bluetooth LE)");
        logger.LogInformation("Demo mode {State}", on ? "on" : "off");
    }

    /// <summary>
    /// App closing: stop and disarm, then disconnect. Returns false if the stop was not confirmed
    /// (the link is gone or the device did not acknowledge): the caller must tell the operator
    /// before the window goes away, because the device keeps its last command.
    /// </summary>
    public async Task<bool> ShutdownAsync()
    {
        connection.CancelScan();
        var stopped = true;
        if (connection.IsConnected || connection.Bike is not null)
        {
            stopped = await safety.DisconnectAsync("app closing").ConfigureAwait(true);
        }

        connection.CancelReconnect();
        stopped = stopped && safety.Status.StopConfirmed;
        if (!stopped)
        {
            journal.Add(EventCategory.Safety, EventSeverity.Error, "Closing with the stop not confirmed", "the operator is told to switch the robot off");
            logger.LogError("Closing with the stop not confirmed");
        }

        return stopped;
    }
}
