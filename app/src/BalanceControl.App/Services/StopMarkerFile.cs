using System.IO;
using System.Text.Json;
using BalanceControl.Core.Safety;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// The owed stop as a small file, which is there only while a stop is owed. Written in the background (the newest state
/// wins) and flushed to the disk, so that it survives a crash of the app and of the PC. A virus scanner or a backup may
/// hold the file for a moment, so a failed write is tried again. No address is stored.
/// </summary>
public sealed class StopMarkerFile : IStopMarker, IDisposable
{
    private const int Tries = 10;
    private static readonly TimeSpan TryAgainAfter = TimeSpan.FromMilliseconds(50);

    private readonly object _gate = new();
    private readonly string _path;
    private readonly ILogger<StopMarkerFile> _logger;
    private readonly TimeSpan _closeWithin;
    private OwedStop? _next;
    private bool _dirty;
    private bool _writing;

    /// <param name="closeWithin">How long closing may wait for the disk: 2 s, so that a stuck disk does not keep the app open.</param>
    public StopMarkerFile(ILogger<StopMarkerFile> logger, string? path = null, TimeSpan? closeWithin = null)
    {
        _logger = logger;
        _path = path ?? AppPaths.StopMarkerFile;
        _closeWithin = closeWithin ?? TimeSpan.FromSeconds(2);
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
            var until = Environment.TickCount64 + (long)_closeWithin.TotalMilliseconds;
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
        var failed = 0;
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
                failed = 0;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                if (++failed < Tries)
                {
                    if (failed == 1)
                    {
                        _logger.LogWarning(ex, "The owed-stop file is held by another program; trying again");
                    }

                    Thread.Sleep(TryAgainAfter);
                    lock (_gate)
                    {
                        _dirty = true; // the same state again, or a newer one
                    }

                    continue;
                }

                failed = 0;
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
