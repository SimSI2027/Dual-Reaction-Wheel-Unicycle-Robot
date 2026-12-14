namespace BalanceControl.App.Tests;

/// <summary>Finds the app's source files from the test output folder.</summary>
internal static class Sources
{
    public static string AppFolder { get; } = Find();

    public static string Read(string relative) => File.ReadAllText(Path.Combine(AppFolder, relative));

    public static IEnumerable<string> Files(string pattern) =>
        Directory.EnumerateFiles(AppFolder, pattern, SearchOption.AllDirectories)
            .Where(f => !f.Contains($"{Path.DirectorySeparatorChar}obj{Path.DirectorySeparatorChar}", StringComparison.Ordinal)
                && !f.Contains($"{Path.DirectorySeparatorChar}bin{Path.DirectorySeparatorChar}", StringComparison.Ordinal));

    public static string Relative(string path) => Path.GetRelativePath(AppFolder, path).Replace('\\', '/');

    private static string Find()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "app", "BalanceControl.sln")))
        {
            dir = dir.Parent;
        }

        return dir is null
            ? throw new InvalidOperationException("Repository root not found.")
            : Path.Combine(dir.FullName, "app", "src", "BalanceControl.App");
    }
}
