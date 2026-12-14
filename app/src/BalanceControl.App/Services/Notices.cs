using System.IO;
using System.Text;

namespace BalanceControl.App.Services;

/// <summary>The licence notices. They are inside the exe, because it is also offered as a single file.</summary>
public static class Notices
{
    private const string Prefix = "Notices/";

    /// <summary>This app's licence and notices first, then those of the parts it is built from.</summary>
    public static string Text()
    {
        var assembly = typeof(Notices).Assembly;
        var line = new string('=', 100);
        var text = new StringBuilder();
        foreach (var name in assembly.GetManifestResourceNames().Where(n => n.StartsWith(Prefix, StringComparison.Ordinal)).Order(StringComparer.Ordinal))
        {
            using var reader = new StreamReader(assembly.GetManifestResourceStream(name)!);
            text.AppendLine(line).AppendLine(name[(Prefix.Length + 2)..]).AppendLine(line).AppendLine();
            text.AppendLine(reader.ReadToEnd()).AppendLine();
        }

        return text.ToString();
    }

    /// <summary>Writes them to a text file, which every PC can open, and returns its path.</summary>
    public static string Save(string folder)
    {
        Directory.CreateDirectory(folder);
        var path = Path.Combine(folder, "licence-notices.txt");
        File.WriteAllText(path, Text(), new UTF8Encoding(false));
        return path;
    }
}
