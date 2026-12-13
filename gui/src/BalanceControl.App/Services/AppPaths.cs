using System.IO;

namespace BalanceControl.App.Services;

/// <summary>Where the app keeps its files. The display forms never show the user name.</summary>
public static class AppPaths
{
    public static string SettingsFolder { get; } =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "BalanceControl");

    public static string SettingsFile { get; } = Path.Combine(SettingsFolder, "settings.json");

    public static string BalancePointFile { get; } = Path.Combine(SettingsFolder, "balance-point.json");

    public static string LogFolder { get; } =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "BalanceControl", "logs");

    /// <summary>One CSV file for each run of a robot that is started by command.</summary>
    public static string RunFolder { get; } = Path.Combine(Path.GetDirectoryName(LogFolder)!, "runs");

    public static string ExportFolder { get; } =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "Balance Control");

    public const string SettingsFileDisplay = @"%APPDATA%\BalanceControl\settings.json";

    public const string LogFolderDisplay = @"%LOCALAPPDATA%\BalanceControl\logs";

    public const string ExportFolderDisplay = @"Documents\Balance Control";
}
