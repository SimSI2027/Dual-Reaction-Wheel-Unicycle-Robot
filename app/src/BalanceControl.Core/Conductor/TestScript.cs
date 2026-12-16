using System.Reflection;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace BalanceControl.Core.Conductor;

/// <summary>What must be true on the robot or in the app before a step counts as done.</summary>
[JsonConverter(typeof(JsonStringEnumConverter<StepCheck>))]
public enum StepCheck
{
    /// <summary>Nothing to check: the operator says so.</summary>
    [JsonStringEnumMemberName("none")] None,

    [JsonStringEnumMemberName("live")] Live,
    [JsonStringEnumMemberName("disconnected")] Disconnected,
    [JsonStringEnumMemberName("disarmed")] Disarmed,
    [JsonStringEnumMemberName("lying")] Lying,
    [JsonStringEnumMemberName("upright")] Upright,
    [JsonStringEnumMemberName("settings-read")] SettingsRead,

    /// <summary>Takes a measurement of the balance point (the same as the Record button).</summary>
    [JsonStringEnumMemberName("record-point")] RecordPoint,

    [JsonStringEnumMemberName("supervised")] Supervised,
    [JsonStringEnumMemberName("armed")] Armed,
    [JsonStringEnumMemberName("running")] Running,
    [JsonStringEnumMemberName("run-over")] RunOver,
}

/// <summary>
/// One short instruction. <see cref="Say"/> is spoken and shown large; <see cref="Show"/> is only shown. The word "stop" is
/// never in <see cref="Say"/>: the microphone would hear the app say it.
/// </summary>
public sealed record TestStep
{
    public required string Id { get; init; }

    public required string Say { get; init; }

    public string? Show { get; init; }

    public StepCheck Check { get; init; }

    /// <summary>Goes on by itself as soon as <see cref="Check"/> holds: the hands are busy.</summary>
    public bool Auto { get; init; }
}

/// <summary>A hands-on test, step by step (Conductor/Scripts/*.json). A script only speaks and watches; it cannot send anything.</summary>
public sealed record TestScript
{
    private static readonly JsonSerializerOptions Json = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
    };

    private static readonly Lazy<IReadOnlyList<TestScript>> BuiltIn = new(Load);

    public required string Id { get; init; }

    public required string Title { get; init; }

    /// <summary>Where the test is specified.</summary>
    public required string Source { get; init; }

    public required string About { get; init; }

    public required string Needs { get; init; }

    public required IReadOnlyList<TestStep> Steps { get; init; }

    /// <summary>The scripts in the app, in their order.</summary>
    public static IReadOnlyList<TestScript> All => BuiltIn.Value;

    public override string ToString() => Title;

    internal static TestScript Parse(string json) => JsonSerializer.Deserialize<TestScript>(json, Json) ?? throw new JsonException("Empty script.");

    private static List<TestScript> Load()
    {
        var assembly = Assembly.GetExecutingAssembly();
        return [.. assembly.GetManifestResourceNames()
            .Where(n => n.Contains(".Conductor.Scripts.", StringComparison.Ordinal))
            .Order(StringComparer.Ordinal)
            .Select(name =>
            {
                using var reader = new StreamReader(assembly.GetManifestResourceStream(name)!);
                return Parse(reader.ReadToEnd());
            })];
    }
}
