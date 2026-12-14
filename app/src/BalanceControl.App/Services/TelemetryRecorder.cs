using System.Globalization;
using System.IO;
using System.Text;
using System.Windows.Threading;
using BalanceControl.Core.Telemetry;
using CommunityToolkit.Mvvm.ComponentModel;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>Writes every decoded telemetry packet to a CSV file while recording.</summary>
public sealed partial class TelemetryRecorder : ObservableObject, IDisposable
{
    private readonly TelemetryMonitor _telemetry;
    private readonly ILogger<TelemetryRecorder> _logger;
    private readonly object _gate = new();
    private readonly Dispatcher _dispatcher = Dispatcher.CurrentDispatcher;
    private StreamWriter? _writer;
    private long _rows;

    public TelemetryRecorder(TelemetryMonitor telemetry, ILogger<TelemetryRecorder> logger)
    {
        _telemetry = telemetry;
        _logger = logger;
        _telemetry.PacketDecoded += OnPacket;
    }

    [ObservableProperty] public partial bool IsRecording { get; set; }

    [ObservableProperty] public partial string? FileName { get; set; }

    /// <summary>Why the last recording could not start or stopped early; null when fine.</summary>
    [ObservableProperty] public partial string? Problem { get; set; }

    public long Rows => Interlocked.Read(ref _rows);

    /// <summary>Starts a new recording. Returns false (and sets <see cref="Problem"/>) if the file cannot be written.</summary>
    public bool Start(string path)
    {
        Stop();
        Problem = null;
        try
        {
            lock (_gate)
            {
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                _writer = new StreamWriter(path, false, new UTF8Encoding(false));
                _writer.WriteLine("time_s,kind,roll,gyro,wheel,tag,value,raw,pitch,wheel_b");
                Interlocked.Exchange(ref _rows, 0);
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            _logger.LogWarning(ex, "Telemetry recording could not start");
            Problem = "Could not create that file. Pick another folder.";
            return false;
        }

        FileName = Path.GetFileName(path);
        IsRecording = true;
        _logger.LogInformation("Telemetry recording started: {File}", FileName);
        return true;
    }

    public void Stop()
    {
        lock (_gate)
        {
            if (_writer is null)
            {
                return;
            }

            try
            {
                _writer.Dispose();
            }
            catch (IOException ex)
            {
                _logger.LogWarning(ex, "The end of the recording could not be written");
                Problem = "The end of the recording is missing: the file could not be written.";
            }

            _writer = null;
        }

        IsRecording = false;
        _logger.LogInformation("Telemetry recording stopped after {Rows} rows", Rows);
    }

    public void Dispose()
    {
        _telemetry.PacketDecoded -= OnPacket;
        Stop();
    }

    private void OnPacket(object? sender, TelemetryPacket packet)
    {
        lock (_gate)
        {
            if (_writer is null)
            {
                return;
            }

            var t = _telemetry.Now.ToString("0.000", CultureInfo.InvariantCulture);
            var line = packet switch
            {
                FastPacket f => string.Create(CultureInfo.InvariantCulture, $"{t},fast,{f.Roll:0.0},{f.Gyro},{f.Wheel},,,,{f.Pitch:0.0},{f.WheelB}"),
                SlowPacket s => string.Create(CultureInfo.InvariantCulture, $"{t},slow,,,,{Csv(s.Tag)},{s.Value},{Csv(s.Raw)},,"),
                MalformedPacket m => $"{t},malformed,,,,,,{m.Hex},,",
                _ => null,
            };
            if (line is not null)
            {
                try
                {
                    _writer.WriteLine(line);
                    Interlocked.Increment(ref _rows);
                }
                catch (IOException ex)
                {
                    _logger.LogWarning(ex, "Telemetry recording failed");
                    try
                    {
                        _writer.Dispose();
                    }
                    catch (IOException)
                    {
                        // The disk is gone; nothing more to save.
                    }

                    _writer = null;
                    _dispatcher.BeginInvoke(() =>
                    {
                        IsRecording = false;
                        Problem = "Recording stopped: the file could not be written.";
                    });
                }
            }
        }
    }

    private static string Csv(string value) =>
        value.AsSpan().IndexOfAny(",\"\r\n") < 0 ? value : $"\"{value.Replace("\"", "\"\"", StringComparison.Ordinal)}\"";
}
