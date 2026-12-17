using System.Collections.Concurrent;
using System.Globalization;
using System.IO;
using System.Text;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Rolling text log: one file per day, a new part every 5 MB, files older than 14 days removed.
/// Writes on a background thread; never throws into the caller.
/// </summary>
public sealed class FileLoggerProvider : ILoggerProvider
{
    private const long MaxBytes = 5 * 1024 * 1024;
    private static readonly TimeSpan Keep = TimeSpan.FromDays(14);

    private readonly string _folder;
    private readonly TimeSpan _retryAfter;
    private readonly TimeSpan _closeWithin;
    private readonly BlockingCollection<string> _queue = new(boundedCapacity: 10_000);
    private readonly Thread _writer;
    private volatile int _lost;

    /// <param name="closeWithin">How long closing may wait for the disk: 2 s, so that a stuck disk does not keep the app open.</param>
    public FileLoggerProvider(string folder, TimeSpan? retryAfter = null, TimeSpan? closeWithin = null)
    {
        _folder = folder;
        _retryAfter = retryAfter ?? TimeSpan.FromSeconds(10);
        _closeWithin = closeWithin ?? TimeSpan.FromSeconds(2);
        _writer = new Thread(Run) { IsBackground = true, Name = "Log writer" };
        _writer.Start();
    }

    /// <summary>Lines that could not be written since the last one that could.</summary>
    internal int LinesLost => _lost;

    public ILogger CreateLogger(string categoryName) => new FileLogger(this, categoryName);

    public void Dispose()
    {
        _queue.CompleteAdding();
        _writer.Join(_closeWithin);
        _queue.Dispose();
    }

    internal void Enqueue(string line)
    {
        if (!_queue.IsAddingCompleted)
        {
            _queue.TryAdd(line);
        }
    }

    private void Run()
    {
        StreamWriter? writer = null;
        var day = DateOnly.MinValue;
        var part = 0;
        var pruned = false;
        var retryAt = 0L;
        foreach (var line in _queue.GetConsumingEnumerable())
        {
            if (_lost > 0 && Environment.TickCount64 < retryAt)
            {
                _lost++;
                continue;
            }

            try
            {
                if (!pruned)
                {
                    Directory.CreateDirectory(_folder);
                    Prune();
                    pruned = true;
                }

                var today = DateOnly.FromDateTime(DateTime.Now);
                if (writer is null || today != day || writer.BaseStream.Length > MaxBytes)
                {
                    part = today != day ? 0 : writer is null ? part : part + 1;
                    day = today;
                    Close(writer);
                    writer = null;
                    writer = Open(day, ref part);
                }

                if (_lost > 0)
                {
                    writer.WriteLine($"{DateTime.Now:yyyy-MM-dd HH:mm:ss.fff} WARN  Log: the log could not be written for a while; {_lost} line(s) are missing");
                }

                writer.WriteLine(line);
                if (_queue.Count == 0 || _lost > 0)
                {
                    writer.Flush();
                }

                _lost = 0;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ObjectDisposedException)
            {
                // A full disk must not take the app down, and not silence the log until the next start either.
                _lost++;
                retryAt = Environment.TickCount64 + (long)_retryAfter.TotalMilliseconds;
                Close(writer);
                writer = null;
            }
        }

        Close(writer);
    }

    /// <summary>Closing flushes, which fails again on a full disk.</summary>
    private static void Close(StreamWriter? writer)
    {
        try
        {
            writer?.Dispose();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ObjectDisposedException)
        {
        }
    }

    /// <summary>A second copy of the app holds today's file: take the next free one, so no session goes unlogged.</summary>
    private StreamWriter Open(DateOnly day, ref int part)
    {
        for (var tries = 0; ; tries++, part++)
        {
            var name = $"balance-control-{day:yyyyMMdd}{(part > 0 ? "-" + part.ToString(CultureInfo.InvariantCulture) : string.Empty)}.log";
            try
            {
                return new StreamWriter(new FileStream(Path.Combine(_folder, name), FileMode.Append, FileAccess.Write, FileShare.Read), new UTF8Encoding(false));
            }
            catch (IOException) when (tries < 20)
            {
            }
        }
    }

    private void Prune()
    {
        foreach (var file in Directory.EnumerateFiles(_folder, "balance-control-*.log"))
        {
            try
            {
                if (DateTime.Now - File.GetLastWriteTime(file) > Keep)
                {
                    File.Delete(file);
                }
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
            }
        }
    }

    private sealed class FileLogger(FileLoggerProvider provider, string category) : ILogger
    {
        private readonly string _category = category.Contains('.', StringComparison.Ordinal) ? category[(category.LastIndexOf('.') + 1)..] : category;

        public IDisposable? BeginScope<TState>(TState state)
            where TState : notnull => null;

        public bool IsEnabled(LogLevel logLevel) => logLevel >= LogLevel.Information;

        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter)
        {
            if (!IsEnabled(logLevel))
            {
                return;
            }

            var level = logLevel switch
            {
                LogLevel.Information => "INFO ",
                LogLevel.Warning => "WARN ",
                LogLevel.Error => "ERROR",
                LogLevel.Critical => "CRIT ",
                _ => "DEBUG",
            };
            var line = $"{DateTime.Now:yyyy-MM-dd HH:mm:ss.fff} {level} {_category}: {formatter(state, exception)}";
            if (exception is not null)
            {
                line += Environment.NewLine + exception;
            }

            provider.Enqueue(line);
        }
    }
}
