using System.ComponentModel;
using System.Globalization;
using System.IO;
using System.Text;
using System.Windows.Data;
using System.Windows.Threading;
using BalanceControl.App.Services;
using BalanceControl.Core.Journal;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Microsoft.Win32;

namespace BalanceControl.App.ViewModels;

public sealed record FilterOption<T>(T? Value, string Label);

public sealed partial class EventLogViewModel : ObservableObject
{
    private readonly JournalFeed _feed;
    private readonly DispatcherTimer _debounce;

    private readonly SettingsStore _settings;

    public EventLogViewModel(JournalFeed feed, SettingsStore settings)
    {
        _feed = feed;
        _settings = settings;
        Compact = settings.Current.CompactEventLog;
        Entries = CollectionViewSource.GetDefaultView(feed.Rows);
        Entries.Filter = Matches;
        _debounce = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(200) };
        _debounce.Tick += (_, _) =>
        {
            _debounce.Stop();
            Apply();
        };
        feed.RowsAdded += (_, _) => UpdateCount();
        SelectedCategory = Categories[0];
        SelectedSeverity = Severities[0];
        UpdateCount();
    }

    public ICollectionView Entries { get; }

    public IReadOnlyList<FilterOption<EventCategory?>> Categories { get; } =
    [
        new(null, "All events"),
        new(EventCategory.Transmit, "Sent commands"),
        new(EventCategory.Safety, "Safety"),
        new(EventCategory.State, "State changes"),
        new(EventCategory.Connection, "Connection"),
        new(EventCategory.Telemetry, "Telemetry"),
        new(EventCategory.App, "App"),
    ];

    public IReadOnlyList<FilterOption<EventSeverity?>> Severities { get; } =
    [
        new(null, "Any level"),
        new(EventSeverity.Warning, "Warnings and errors"),
        new(EventSeverity.Error, "Errors only"),
    ];

    [ObservableProperty] public partial string SearchText { get; set; } = string.Empty;

    [ObservableProperty] public partial FilterOption<EventCategory?> SelectedCategory { get; set; }

    [ObservableProperty] public partial FilterOption<EventSeverity?> SelectedSeverity { get; set; }

    [ObservableProperty] public partial string CountText { get; set; } = string.Empty;

    [ObservableProperty] public partial bool IsEmpty { get; set; }

    [ObservableProperty] public partial string? ExportMessage { get; set; }

    /// <summary>Tighter rows, for reading a long run.</summary>
    [ObservableProperty] public partial bool Compact { get; set; }

    /// <summary>The row height for the current density, from the design tokens.</summary>
    public double RowHeight => (double)System.Windows.Application.Current.FindResource(Compact ? "Size.Row.Compact" : "Size.Row");

    partial void OnCompactChanged(bool value)
    {
        _settings.Update(s => s with { CompactEventLog = value });
        OnPropertyChanged(nameof(RowHeight));
    }

    partial void OnSearchTextChanged(string value)
    {
        _debounce.Stop();
        _debounce.Start();
    }

    partial void OnSelectedCategoryChanged(FilterOption<EventCategory?> value) => Apply();

    partial void OnSelectedSeverityChanged(FilterOption<EventSeverity?> value) => Apply();

    [RelayCommand]
    private void ClearFilters()
    {
        SearchText = string.Empty;
        SelectedCategory = Categories[0];
        SelectedSeverity = Severities[0];
    }

    [RelayCommand]
    private void Export()
    {
        var dialog = new SaveFileDialog
        {
            Title = "Export event log",
            Filter = "CSV file (*.csv)|*.csv",
            InitialDirectory = AppPaths.ExportFolderOrDefault(),
            FileName = string.Create(CultureInfo.InvariantCulture, $"event-log-{DateTime.Now:yyyyMMdd-HHmmss}.csv"),
        };
        if (dialog.ShowDialog() != true)
        {
            return;
        }

        var rows = Entries.Cast<JournalRow>().Select(r => r.Entry).OrderBy(e => e.Sequence).ToList();
        try
        {
            using var writer = new StreamWriter(dialog.FileName, false, new UTF8Encoding(true));
            EventJournal.WriteCsv(writer, rows);
            ExportMessage = string.Create(CultureInfo.CurrentCulture, $"Exported {rows.Count:N0} events to {Path.GetFileName(dialog.FileName)}.");
        }
        catch (UnauthorizedAccessException)
        {
            ExportMessage = "Windows does not allow writing there. Pick another folder.";
        }
        catch (IOException)
        {
            ExportMessage = "The file could not be written. Is it open in another app, or is the disk full?";
        }
    }

    private bool Matches(object item)
    {
        if (item is not JournalRow row)
        {
            return false;
        }

        if (SelectedCategory?.Value is { } category && row.Entry.Category != category)
        {
            return false;
        }

        if (SelectedSeverity?.Value is { } severity && row.Entry.Severity < severity)
        {
            return false;
        }

        var text = SearchText.Trim();
        return text.Length == 0 ||
            row.Message.Contains(text, StringComparison.OrdinalIgnoreCase) ||
            row.Detail?.Contains(text, StringComparison.OrdinalIgnoreCase) == true ||
            row.Category.Contains(text, StringComparison.OrdinalIgnoreCase);
    }

    private void Apply()
    {
        Entries.Refresh();
        UpdateCount();
    }

    private void UpdateCount()
    {
        var shown = Entries.Cast<object>().Count();
        var total = _feed.Rows.Count;
        IsEmpty = shown == 0;
        CountText = shown == total
            ? string.Create(CultureInfo.CurrentCulture, $"{total:N0} events")
            : string.Create(CultureInfo.CurrentCulture, $"{shown:N0} of {total:N0} events");
    }
}
