using BalanceControl.Ble;
using BalanceControl.Core.Link;
using BalanceControl.Simulator;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// The transports the connection manager may use: the simulated robots in demo mode, otherwise
/// Bluetooth LE. Both are created on first use, so demo mode never touches the radio.
/// </summary>
public sealed class AppTransportProvider : ITransportProvider, IDisposable
{
    private readonly Lazy<BleBikeTransport> _ble;
    private readonly Lazy<SimulatedTransport> _simulator;

    public AppTransportProvider(TimeProvider time, ILoggerFactory loggers)
    {
        _ble = new Lazy<BleBikeTransport>(() => BleTransportFactory.Create(time, loggers.CreateLogger<BleBikeTransport>()));
        // Demo mode has three robots in range: the bike, the unicycle and a monitor-only stand-in,
        // so the robot picker and the profile-driven pages can be seen.
        _simulator = new Lazy<SimulatedTransport>(() => new SimulatedTransport(time, new SimulatorOptions { SecondRobot = true, Unicycle = true }));
    }

    public bool DemoMode { get; set; }

    public IReadOnlyList<IBikeTransport> Current => DemoMode ? [_simulator.Value] : [_ble.Value];

    /// <summary>The simulated robots (demo mode and the Simulator page).</summary>
    public SimulatedTransport Simulator => _simulator.Value;

    public void Dispose()
    {
        if (_simulator.IsValueCreated)
        {
            _simulator.Value.Dispose();
        }
    }
}
