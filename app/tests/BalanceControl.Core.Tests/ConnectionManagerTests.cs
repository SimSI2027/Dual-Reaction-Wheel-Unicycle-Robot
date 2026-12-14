using System.Runtime.CompilerServices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// A connect attempt that outlives its time limit. Seen on the bike (2026-12-11): the abandoned
/// attempt failed later, surfaced as an unobserved task exception and fired the emergency stop.
/// </summary>
public sealed class ConnectionManagerTests
{
    [Fact]
    public async Task An_abandoned_connect_that_fails_later_is_not_left_unobserved()
    {
        const string Marker = "late failure after the time limit";
        var unobserved = 0;
        void OnUnobserved(object? sender, UnobservedTaskExceptionEventArgs e)
        {
            if (e.Exception.InnerExceptions.Any(x => x.Message == Marker))
            {
                Interlocked.Increment(ref unobserved);
            }
        }

        TaskScheduler.UnobservedTaskException += OnUnobserved;
        try
        {
            await TimeOutThenFinish(late => late.SetException(new LinkException(Marker)));
            for (var i = 0; i < 3; i++)
            {
                GC.Collect();
                GC.WaitForPendingFinalizers();
            }

            Assert.Equal(0, unobserved);
        }
        finally
        {
            TaskScheduler.UnobservedTaskException -= OnUnobserved;
        }
    }

    [Fact]
    public async Task An_abandoned_connect_that_succeeds_later_is_closed()
    {
        var link = new LateLink();
        await TimeOutThenFinish(late => late.SetResult(link));
        Assert.True(link.Disposed);
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static async Task TimeOutThenFinish(Action<TaskCompletionSource<IBikeLink>> finish)
    {
        var time = new FakeTimeProvider();
        using var simulator = new SimulatedTransport(time, new SimulatorOptions { Quiet = true, ScanDelay = TimeSpan.Zero });
        var transport = new StalledTransport(simulator);
        var connection = new ConnectionManager(new Provider(transport), new TelemetryMonitor(time), new EventJournal(time), time);
        var found = await connection.ScanAsync();

        var connect = connection.ConnectAsync(found[0]);
        time.Advance(ConnectionManager.ConnectTimeout + TimeSpan.FromSeconds(1));
        Assert.False(await connect);

        finish(transport.Late);
        await transport.Finished;
    }

    private sealed class Provider(IBikeTransport transport) : ITransportProvider
    {
        public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
    }

    /// <summary>Scans like the simulator; connecting ignores cancellation and ends only when told to.</summary>
    private sealed class StalledTransport(SimulatedTransport inner) : IBikeTransport
    {
        private readonly TaskCompletionSource _finished = new();

        public TaskCompletionSource<IBikeLink> Late { get; } = new();

        public Task Finished => _finished.Task;

        public bool IsSimulated => inner.IsSimulated;

        public Devices.TransportKind Kind => inner.Kind;

        public Task<TransportAvailability> CheckAvailabilityAsync(CancellationToken cancellationToken) =>
            inner.CheckAvailabilityAsync(cancellationToken);

        public Task<IReadOnlyList<DiscoveredBike>> ScanAsync(
            TimeSpan duration, Action<DiscoveredBike>? found, CancellationToken cancellationToken) =>
            inner.ScanAsync(duration, found, cancellationToken);

        public async Task<IBikeLink> ConnectAsync(DiscoveredBike bike, CancellationToken cancellationToken)
        {
            try
            {
                return await Late.Task;
            }
            finally
            {
                _finished.SetResult();
            }
        }
    }

    private sealed class LateLink : IBikeLink
    {
        public bool Disposed { get; private set; }

        public DiscoveredBike Bike => null!;

        public bool IsConnected => !Disposed;

        public int? Mtu => null;

        public event EventHandler<PacketReceivedEventArgs>? PacketReceived
        {
            add { }
            remove { }
        }

        public event EventHandler<ConnectionLostEventArgs>? ConnectionLost
        {
            add { }
            remove { }
        }

        public Task WriteFrameAsync(DriveFrame frame, CancellationToken cancellationToken) =>
            throw new InvalidOperationException("Nothing may be written to an abandoned link.");

        public ValueTask DisposeAsync()
        {
            Disposed = true;
            return ValueTask.CompletedTask;
        }
    }
}
