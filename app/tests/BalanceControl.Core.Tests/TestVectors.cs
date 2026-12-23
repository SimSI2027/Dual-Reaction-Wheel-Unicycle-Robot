using System.Text.Json;

namespace BalanceControl.Core.Tests;

/// <summary>protocol/test-vectors.json, shared with the Python toolkit's tests.</summary>
internal static class TestVectors
{
    private static readonly Lazy<JsonElement> Root = new(() =>
        JsonDocument.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "test-vectors.json"))).RootElement);

    public static JsonElement Limits => Root.Value.GetProperty("limits");

    public static JsonElement Gatt => Root.Value.GetProperty("gatt");

    public static JsonElement Frames => Root.Value.GetProperty("frames");

    public static JsonElement Telemetry => Root.Value.GetProperty("telemetry");

    public static JsonElement Intents => Root.Value.GetProperty("intents");

    public static JsonElement AppPolicy => Root.Value.GetProperty("app_policy");

    public static JsonElement RobotLock => Root.Value.GetProperty("robot_lock");

    public static JsonElement Unicycle => Root.Value.GetProperty("unicycle");

    /// <summary>The data day's pattern, step by step, as the firmware's simulation of it plays it (firmware/scripts/data_day.py).</summary>
    public static JsonElement DataDayPattern => Root.Value.GetProperty("data_day_pattern");

    public static byte[] Bytes(JsonElement vector) => Convert.FromHexString(vector.GetProperty("hex").GetString()!.Replace(" ", string.Empty, StringComparison.Ordinal));

    public static int Hundredths(JsonElement value) => (int)Math.Round(value.GetDouble() * 100);

    public static TheoryData<string> Names(JsonElement array, string property)
    {
        var data = new TheoryData<string>();
        foreach (var item in array.EnumerateArray())
        {
            data.Add(item.TryGetProperty(property, out var p) ? p.GetString()! : item.GetProperty("hex").GetString()!);
        }

        return data;
    }

    /// <summary>The repository root (contains protocol/test-vectors.json).</summary>
    public static string RepoRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "protocol", "test-vectors.json")))
        {
            dir = dir.Parent;
        }

        return dir?.FullName ?? throw new InvalidOperationException("Repository root not found.");
    }
}
