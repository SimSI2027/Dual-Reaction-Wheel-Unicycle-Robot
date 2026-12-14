using System.Globalization;
using System.Text;

namespace BalanceControl.Core.Journal;

public enum EventCategory
{
    Transmit,
    Safety,
    State,
    Connection,
    Telemetry,
    App,
}

public enum EventSeverity
{
    Info,
    Warning,
    Error,
}

/// <summary>One entry: every transmitted frame, safety event and state change is recorded.</summary>
public sealed record JournalEntry(
    long Sequence,
    DateTimeOffset Time,
    EventCategory Category,
    EventSeverity Severity,
    string Message,
    string? Detail);

/// <summary>Thread-safe, bounded event log with CSV export.</summary>
public sealed class EventJournal
{
    private readonly object _gate = new();
    private readonly LinkedList<JournalEntry> _entries = new();
    private readonly TimeProvider _time;
    private readonly int _capacity;
    private long _sequence;
    private long _subscriberFailures;

    public EventJournal(TimeProvider time, int capacity = 50_000)
    {
        _time = time;
        _capacity = capacity;
    }

    public event EventHandler<JournalEntry>? EntryAdded;

    /// <summary>How many times a subscriber of <see cref="EntryAdded"/> threw (they are ignored).</summary>
    public long SubscriberFailures => Interlocked.Read(ref _subscriberFailures);

    public int Count
    {
        get
        {
            lock (_gate)
            {
                return _entries.Count;
            }
        }
    }

    public JournalEntry Add(EventCategory category, EventSeverity severity, string message, string? detail = null)
    {
        JournalEntry entry;
        lock (_gate)
        {
            entry = new JournalEntry(++_sequence, _time.GetLocalNow(), category, severity, message, detail);
            _entries.AddLast(entry);
            if (_entries.Count > _capacity)
            {
                _entries.RemoveFirst();
            }
        }

        // Subscribers are isolated: the safety controller writes entries inside its evaluation, and a
        // failing listener must never stop a stop frame (audit 2026-12, H1).
        if (EntryAdded is { } handlers)
        {
            foreach (var handler in handlers.GetInvocationList())
            {
                try
                {
                    ((EventHandler<JournalEntry>)handler)(this, entry);
                }
                catch (Exception)
                {
                    Interlocked.Increment(ref _subscriberFailures);
                }
            }
        }

        return entry;
    }

    public IReadOnlyList<JournalEntry> Snapshot()
    {
        lock (_gate)
        {
            return _entries.ToList();
        }
    }

    public void Clear()
    {
        lock (_gate)
        {
            _entries.Clear();
        }
    }

    public static void WriteCsv(TextWriter writer, IEnumerable<JournalEntry> entries)
    {
        writer.WriteLine("sequence,time,category,severity,message,detail");
        foreach (var e in entries)
        {
            writer.Write(e.Sequence.ToString(CultureInfo.InvariantCulture));
            writer.Write(',');
            writer.Write(e.Time.ToString("yyyy-MM-dd'T'HH:mm:ss.fffzzz", CultureInfo.InvariantCulture));
            writer.Write(',');
            writer.Write(e.Category.ToString());
            writer.Write(',');
            writer.Write(e.Severity.ToString());
            writer.Write(',');
            writer.Write(Csv(e.Message));
            writer.Write(',');
            writer.WriteLine(Csv(e.Detail ?? string.Empty));
        }
    }

    /// <summary>Quotes a CSV field; neutralises leading = + - @ so spreadsheets do not run it as a formula.</summary>
    public static string Csv(string value)
    {
        if (value.Length > 0 && "=+-@\t\r".Contains(value[0], StringComparison.Ordinal))
        {
            value = "'" + value;
        }

        if (value.IndexOfAny([',', '"', '\n', '\r']) < 0)
        {
            return value;
        }

        var sb = new StringBuilder(value.Length + 2).Append('"');
        sb.Append(value.Replace("\"", "\"\"", StringComparison.Ordinal));
        return sb.Append('"').ToString();
    }
}
