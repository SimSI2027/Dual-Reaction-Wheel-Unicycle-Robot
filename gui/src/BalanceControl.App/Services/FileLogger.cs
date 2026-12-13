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
    private readonly BlockingCollection<string> _queue = new(boundedCapacity: 10_000);
    private readonly Thread _writer;

    public FileLoggerProvider(string folder)
    {
        _folder = folder;
        _writer = new Thread(Run) { IsBackground = true, Name = "Log writer" };
        _writer.Start();
    }

    public ILogger CreateLogger(string categoryName) => new FileLogger(this, categoryName);

    public void Dispose()
    {
        _queue.CompleteAdding();
        _writer.Join(TimeSpan.FromSeconds(2));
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
        try
        {
            Directory.CreateDirectory(_folder);
            Prune();
            foreach (var line in _queue.GetConsumingEnumerable())
            {
                var today = DateOnly.FromDateTime(DateTime.Now);
                if (writer is null || today != day || writer.BaseStream.Length > MaxBytes)
                {
                    part = today == day ? part + 1 : 0;
                    day = today;
                    writer?.Dispose();
                    writer = Open(day, ref part);
                }

                writer.WriteLine(line);
                if (_queue.Count == 0)
                {
                    writer.Flush();
                }
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or InvalidOperationException or ObjectDisposedException)
        {
            // Logging must never take the app down.
        }
        finally
        {
            writer?.Dispose();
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
            catch (IOException)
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
