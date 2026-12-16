using BalanceControl.Core.Link;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using BalanceControl.Simulator;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Plays a recording in the simulator: demo mode, connected to a robot that sends what the recorded one sent. Never beside a real
/// robot, and nothing can be sent to it. Afterwards the app is in the mode it was in before.
/// </summary>
public sealed class ReplayService(
    AppTransportProvider transports, ConnectionManager connection, SafetyController safety, SessionService session, TimeProvider time, ILogger<ReplayService> logger)
{
    private ReplayRobot? _robot;
    private bool _wasDemo;
    private bool _ending;

    public ReplayRobot? Robot => _robot;

    public string? File { get; private set; }

    /// <summary>It began or ended. On the thread of the user interface.</summary>
    public event EventHandler? Changed;

    /// <summary>Plays it from the beginning. Returns why not, or null.</summary>
    public async Task<string?> PlayAsync(RecordingFile file)
    {
        if (connection.IsConnected && !transports.DemoMode)
        {
            return "Disconnect from the robot first. A recording is never played beside a real one.";
        }

        await StopAsync().ConfigureAwait(true);
        ReplayRobot robot;
        try
        {
            robot = await Task.Run(() => new ReplayRobot(time, file.Header, RecordingReader.Read(file.Path))).ConfigureAwait(true);
        }
        catch (Exception ex) when (ex is System.IO.IOException or UnauthorizedAccessException or RecordingException)
        {
            logger.LogWarning(ex, "A recording could not be played");
            return ex is RecordingException ? ex.Message : "The recording could not be read.";
        }

        _wasDemo = transports.DemoMode;
        _robot = robot;
        File = System.IO.Path.GetFileName(file.Path);
        if (connection.IsConnected)
        {
            await safety.DisconnectAsync("playing a recording").ConfigureAwait(true);
        }

        await session.SetDemoModeAsync(true).ConfigureAwait(true);
        transports.Simulator.SetReplay(robot);
        var dispatcher = System.Windows.Threading.Dispatcher.CurrentDispatcher;
        robot.Ended += () => dispatcher.BeginInvoke(() => _ = StopAsync());
        if (!await connection.ConnectAsync(transports.Simulator.ReplayDevice!).ConfigureAwait(true))
        {
            await StopAsync().ConfigureAwait(true);
            return "The recording could not be played.";
        }

        robot.PlayFrom(0);
        Changed?.Invoke(this, EventArgs.Empty);
        return null;
    }

    public async Task StopAsync()
    {
        if (_robot is null || _ending)
        {
            return;
        }

        _ending = true;
        try
        {
            if (connection.Bike?.Address == _robot.Address)
            {
                await safety.DisconnectAsync("the recording ended").ConfigureAwait(true);
            }

            transports.Simulator.SetReplay(null);
            _robot = null;
            File = null;
            if (!_wasDemo && !connection.IsConnected)
            {
                await session.SetDemoModeAsync(false).ConfigureAwait(true);
            }
        }
        finally
        {
            _ending = false;
        }

        Changed?.Invoke(this, EventArgs.Empty);
    }
}
