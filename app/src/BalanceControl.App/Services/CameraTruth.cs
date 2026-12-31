using System.Net;
using System.Net.Sockets;
using System.Text;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Listens on this PC only (127.0.0.1, UDP) for the camera tool's readings of where the robot truly is (<c>camera/watch.py</c>; the owner's order F28).
/// It only receives: numbers, never a picture. Without the tool nothing arrives and <see cref="Latest"/> stays null, so the app sends nothing for it.
/// </summary>
public sealed class CameraTruth : ITruthSource, IDisposable
{
    /// <summary>The camera tool's port (<c>truth.PORT</c>).</summary>
    public const int Port = 47012;

    private readonly TimeProvider _time;
    private readonly ILogger<CameraTruth> _logger;
    private readonly UdpClient? _udp;
    private readonly CancellationTokenSource _stop = new();
    private readonly object _gate = new();
    private TruthReading? _latest;
    private long _count;

    public CameraTruth(TimeProvider time, ILogger<CameraTruth> logger, int port = Port)
    {
        _time = time;
        _logger = logger;
        try
        {
            _udp = new UdpClient(new IPEndPoint(IPAddress.Loopback, port));
            _ = Task.Run(ListenAsync);
        }
        catch (SocketException e)
        {
            _logger.LogWarning(e, "The camera tool's port {Port} is taken: no true place will be read", port);
        }
    }

    public TruthReading? Latest
    {
        get
        {
            lock (_gate)
            {
                return _latest;
            }
        }
    }

    /// <summary>How many readings arrived since the app began.</summary>
    public long Count => Interlocked.Read(ref _count);

    private async Task ListenAsync()
    {
        while (!_stop.IsCancellationRequested)
        {
            try
            {
                var got = await _udp!.ReceiveAsync(_stop.Token).ConfigureAwait(false);
                if (got.Buffer.Length <= 80 && TruthLine.Parse(Encoding.ASCII.GetString(got.Buffer), _time.GetTimestamp()) is { } reading)
                {
                    lock (_gate)
                    {
                        _latest = reading;
                    }

                    if (Interlocked.Increment(ref _count) == 1)
                    {
                        _logger.LogInformation("The camera tool's first reading arrived");
                    }
                }
            }
            catch (OperationCanceledException)
            {
                return;
            }
            catch (ObjectDisposedException)
            {
                return;
            }
            catch (SocketException e)
            {
                _logger.LogDebug(e, "The camera tool's port");
            }
        }
    }

    public void Dispose()
    {
        _stop.Cancel();
        _udp?.Dispose();
        _stop.Dispose();
    }
}
