using System.IO;
using System.Text.Json;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// The owed stop as a small file, which is there only while a stop is owed. Written in the background (the newest state
/// wins) and flushed to the disk, so that it survives a crash of the app and of the PC. No address is stored.
/// </summary>
public sealed class StopMarkerFile : IStopMarker, IDisposable
{
    private readonly object _gate = new();
    private readonly string _path;
    private readonly ILogger<StopMarkerFile> _logger;
    private OwedStop? _next;
    private bool _dirty;
    private bool _writing;

    public StopMarkerFile(ILogger<StopMarkerFile> logger, string? path = null)
    {
        _logger = logger;
        _path = path ?? AppPaths.StopMarkerFile;
    }

    public OwedStop? Read()
    {
        try
        {
            if (!File.Exists(_path))
            {
                return null;
            }

            return JsonSerializer.Deserialize<OwedStop>(File.ReadAllText(_path)) is { Name.Length: > 0, ProfileId: not null } owed ? owed : Unreadable();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException or NotSupportedException)
        {
            _logger.LogWarning(ex, "The owed-stop file could not be read");
            return Unreadable();
        }
    }

    public void Set(OwedStop? owed)
    {
        lock (_gate)
        {
            _next = owed;
            _dirty = true;
            if (_writing)
            {
                return;
            }

            _writing = true;
        }

        ThreadPool.QueueUserWorkItem(_ => WriteAll());
    }

    /// <summary>Waits for the last state to reach the disk.</summary>
    public void Dispose()
    {
        lock (_gate)
        {
            var until = Environment.TickCount64 + 2000;
            while (_writing && Environment.TickCount64 < until)
            {
                Monitor.Wait(_gate, 100);
            }
        }
    }

    /// <summary>The file is there only while a stop is owed, so a damaged one still means: a stop was owed.</summary>
    private static OwedStop Unreadable() => new("A robot", string.Empty, DateTimeOffset.Now);

    private void WriteAll()
    {
        while (true)
        {
            OwedStop? owed;
            lock (_gate)
            {
                if (!_dirty)
                {
                    _writing = false;
                    Monitor.PulseAll(_gate);
                    return;
                }

                _dirty = false;
                owed = _next;
            }

            try
            {
                Write(owed);
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                _logger.LogError(ex, "The owed stop could not be recorded; after a crash the app would not know of it");
            }
        }
    }

    private void Write(OwedStop? owed)
    {
        if (owed is null)
        {
            File.Delete(_path);
            return;
        }

        Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
        var temp = _path + ".tmp";
        using (var file = new FileStream(temp, FileMode.Create, FileAccess.Write, FileShare.None))
        {
            JsonSerializer.Serialize(file, owed);
            file.Flush(flushToDisk: true);
        }

        File.Move(temp, _path, overwrite: true);
    }
}
