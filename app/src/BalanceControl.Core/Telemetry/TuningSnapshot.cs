namespace BalanceControl.Core.Telemetry;

/// <summary>A device's read-only settings (the bike's six PID gains), exactly as sent (text).</summary>
public sealed class TuningSnapshot : IEquatable<TuningSnapshot>
{
    public TuningSnapshot(IEnumerable<KeyValuePair<string, string>> items)
    {
        Items = items.ToList();
    }

    public IReadOnlyList<KeyValuePair<string, string>> Items { get; }

    public string? this[string tag] => Items.FirstOrDefault(i => i.Key == tag).Value;

    /// <summary>"bpx 375.0 → 380.0" for every value that differs.</summary>
    public IReadOnlyList<string> Differences(TuningSnapshot other) =>
        Items.Where(i => other[i.Key] != i.Value)
            .Select(i => $"{i.Key} {i.Value} → {other[i.Key] ?? "missing"}")
            .ToList();

    public bool Equals(TuningSnapshot? other) =>
        other is not null && Items.Count == other.Items.Count
        && Items.Zip(other.Items).All(p => p.First.Key == p.Second.Key && p.First.Value == p.Second.Value);

    public override bool Equals(object? obj) => Equals(obj as TuningSnapshot);

    public override int GetHashCode()
    {
        var hash = default(HashCode);
        foreach (var item in Items)
        {
            hash.Add(item.Key);
            hash.Add(item.Value);
        }

        return hash.ToHashCode();
    }

    public override string ToString() => string.Join(' ', Items.Select(i => i.Value));

    public static bool operator ==(TuningSnapshot? left, TuningSnapshot? right) => Equals(left, right);

    public static bool operator !=(TuningSnapshot? left, TuningSnapshot? right) => !Equals(left, right);

    /// <summary>The values of <paramref name="tags"/>, or null until every one has arrived.</summary>
    public static TuningSnapshot? From(IReadOnlyList<string> tags, IReadOnlyDictionary<string, string> values)
    {
        foreach (var tag in tags)
        {
            if (!values.ContainsKey(tag))
            {
                return null;
            }
        }

        return new TuningSnapshot(tags.Select(t => new KeyValuePair<string, string>(t, values[t])));
    }
}
