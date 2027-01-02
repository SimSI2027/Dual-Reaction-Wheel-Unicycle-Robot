using System.IO;

namespace BalanceControl.App.Services;

/// <summary>Where the app keeps its files. The display forms never show the user name.</summary>
public static class AppPaths
{
    public static string SettingsFolder { get; } =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "BalanceControl");

    public static string SettingsFile { get; } = Path.Combine(SettingsFolder, "settings.json");

    public static string BalancePointFile { get; } = Path.Combine(SettingsFolder, "balance-point.json");

    /// <summary>The flight day's sentence as the owner typed it, kept until midnight (the owner's order F8, 2026-12-24).</summary>
    /// <summary>What the last calibration of each robot's gyro found.</summary>
    public static string GyroScaleFile { get; } = Path.Combine(SettingsFolder, "gyro-scale.json");

    /// <summary>The safe zone each robot walked (F32): deleted, the next flight maps it anew.</summary>
    public static string SafeZoneFile { get; } = Path.Combine(SettingsFolder, "safe-zone.json");

    public static string FlightApprovalFile { get; } = Path.Combine(SettingsFolder, "flight-approval.txt");

    public static string LogFolder { get; } =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "BalanceControl", "logs");

    /// <summary>There only while a robot has not confirmed its stop.</summary>
    public static string StopMarkerFile { get; } = Path.Combine(Path.GetDirectoryName(LogFolder)!, "owed-stop.json");

    /// <summary>One CSV file for each run of a robot that is started by command.</summary>
    public static string RunFolder { get; } = Path.Combine(Path.GetDirectoryName(LogFolder)!, "runs");

    /// <summary>One file for each session with a robot (protocol/recording-format.md). The toolkit's USB recordings go there too.</summary>
    public static string RecordingFolder { get; } = Path.Combine(Path.GetDirectoryName(LogFolder)!, "recordings");

    public static string ExportFolder { get; } =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "Balance Control");

    /// <summary>The export folder, made if needed; the documents folder when Windows does not allow that.</summary>
    public static string ExportFolderOrDefault()
    {
        try
        {
            Directory.CreateDirectory(ExportFolder);
            return ExportFolder;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            return Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        }
    }

    public const string SettingsFileDisplay = @"%APPDATA%\BalanceControl\settings.json";

    public const string LogFolderDisplay = @"%LOCALAPPDATA%\BalanceControl\logs";

    public const string RecordingFolderDisplay = @"%LOCALAPPDATA%\BalanceControl\recordings";

    public const string ExportFolderDisplay = @"Documents\Balance Control";
}
