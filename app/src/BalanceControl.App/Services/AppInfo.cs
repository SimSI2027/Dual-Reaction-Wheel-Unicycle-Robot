using System.Reflection;

namespace BalanceControl.App.Services;

public static class AppInfo
{
    public static string Version { get; } =
        typeof(AppInfo).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion.Split('+')[0]
        ?? typeof(AppInfo).Assembly.GetName().Version?.ToString(3)
        ?? "0.0.0";

    /// <summary>The Windows user and this PC: taken out of every recording and export.</summary>
    public static IReadOnlyList<string> People { get; } =
    [
        Environment.UserName, Environment.MachineName, System.IO.Path.GetFileName(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile)),
    ];

    public static string Copyright { get; } =
        typeof(AppInfo).Assembly.GetCustomAttribute<AssemblyCopyrightAttribute>()?.Copyright ?? string.Empty;
}
