using System.Collections.Concurrent;
using System.Collections.ObjectModel;
using System.Globalization;
using System.Windows.Threading;
using BalanceControl.App.Controls;
using BalanceControl.Core.Journal;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

public sealed record JournalRow(JournalEntry Entry)
{
    public string Time { get; } = Entry.Time.ToLocalTime().ToString("HH:mm:ss.fff", CultureInfo.CurrentCulture);

    public string Date { get; } = Entry.Time.ToLocalTime().ToString("d", CultureInfo.CurrentCulture);

    public string Category { get; } = Entry.Category switch
    {
        EventCategory.Transmit => "Sent",
        EventCategory.Safety => "Safety",
        EventCategory.State => "State",
        EventCategory.Connection => "Connection",
        EventCategory.Telemetry => "Telemetry",
        _ => "App",
    };

    public string Severity { get; } = Entry.Severity.ToString();

    public override string ToString() => $"{Time} {Severity}: {Message}";

    public Tone Tone { get; } = Entry.Severity switch
    {
        EventSeverity.Error => Tone.Critical,
        EventSeverity.Warning => Tone.Caution,
        _ => Tone.Neutral,
    };

    public string Message => Entry.Message;

    public string? Detail => Entry.Detail;
}

/// <summary>
/// Moves journal entries to the UI thread in batches (the journal raises its event on whichever
/// thread wrote, sometimes under the safety lock, so handlers must not block or marshal synchronously).
/// Also mirrors every entry into the log file.
/// </summary>
public sealed class JournalFeed : IDisposable
{
    public const int MaxRows = 50_000;

    private readonly EventJournal _journal;
    private readonly ILogger _logger;
    private readonly ConcurrentQueue<JournalEntry> _pending = new();
    private readonly DispatcherTimer _timer;

    public JournalFeed(EventJournal journal, ILogger<JournalFeed> logger)
    {
        _journal = journal;
        _logger = logger;
        foreach (var entry in journal.Snapshot())
        {
            Rows.Insert(0, new JournalRow(entry));
            Log(entry); // entries from before the feed existed reach the log file too
        }

        journal.EntryAdded += OnEntry;
        _timer = new DispatcherTimer(DispatcherPriority.Background) { Interval = TimeSpan.FromMilliseconds(150) };
        _timer.Tick += (_, _) => Drain();
        _timer.Start();
    }

    /// <summary>Newest first.</summary>
    public ObservableCollection<JournalRow> Rows { get; } = [];

    public event EventHandler? RowsAdded;

    public void Dispose()
    {
        _journal.EntryAdded -= OnEntry;
        _timer.Stop();
    }

    private void OnEntry(object? sender, JournalEntry entry)
    {
        _pending.Enqueue(entry);
        Log(entry);
    }

    private void Log(JournalEntry entry)
    {
        var level = entry.Severity switch
        {
            EventSeverity.Error => LogLevel.Error,
            EventSeverity.Warning => LogLevel.Warning,
            _ => LogLevel.Information,
        };
        _logger.Log(level, "[{Category}] {Message}{Detail}", entry.Category, entry.Message, entry.Detail is null ? string.Empty : " | " + entry.Detail);
    }

    private void Drain()
    {
        var added = false;
        while (_pending.TryDequeue(out var entry))
        {
            Rows.Insert(0, new JournalRow(entry));
            added = true;
        }

        while (Rows.Count > MaxRows)
        {
            Rows.RemoveAt(Rows.Count - 1);
        }

        if (added)
        {
            RowsAdded?.Invoke(this, EventArgs.Empty);
        }
    }
}
