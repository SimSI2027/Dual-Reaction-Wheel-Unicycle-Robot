using System.Text.RegularExpressions;

namespace BalanceControl.Core.Recording;

/// <summary>
/// Takes out of free text what could say whose PC or robot it was (protocol/recording-format.md, "What sanitising does"), and finds
/// whatever is left of it. What it puts in is never found again, so cleaning twice changes nothing.
/// </summary>
public sealed partial class Sanitiser
{
    private readonly (Regex Find, string Word)[] _rules;

    /// <param name="devices">Names of Bluetooth devices.</param>
    /// <param name="people">The Windows user and the computer's name.</param>
    public Sanitiser(IEnumerable<string>? devices = null, IEnumerable<string>? people = null)
    {
        var rules = new List<(Regex, string)>
        {
            (Guids(), "[id]"),
            (DeviceIds(), "[id]"),
            (Mails(), "[mail]"),
            (Addresses(), "[address]"),
            (Paths(), "[path]"),
            (DateTimes(), "[time]"),
            (IpV6(), "[ip]"),
            (IpV4(), "[ip]"),
            (Times(), "[time]"),
            (Ports(), "[port]"),
            (RobotNames(), "[device]"),
        };
        Add(rules, devices, "[device]");
        Add(rules, people, "[name]");
        _rules = [.. rules];
    }

    public string Clean(string text)
    {
        foreach (var (find, word) in _rules)
        {
            text = find.Replace(text, word);
        }

        return text;
    }

    /// <summary>The kinds of what would be taken out; empty when the text is clean. Never the found text itself.</summary>
    public IReadOnlyList<string> Find(string text) => [.. _rules.Where(r => r.Find.IsMatch(text)).Select(r => r.Word).Distinct()];

    private static void Add(List<(Regex, string)> rules, IEnumerable<string>? names, string word)
    {
        var known = (names ?? []).Select(n => n.Trim()).Where(n => n.Length >= 2).Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderByDescending(n => n.Length).Select(Regex.Escape).ToList();
        if (known.Count > 0)
        {
            rules.Add((new Regex($@"(?<![\p{{L}}\p{{N}}])(?:{string.Join('|', known)})(?![\p{{L}}\p{{N}}])", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant), word));
        }
    }

    [GeneratedRegex(@"\{?\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b\}?", RegexOptions.IgnoreCase)]
    private static partial Regex Guids();

    [GeneratedRegex(@"(?:\\\\[?.]\\|\b(?:BluetoothLE|Bluetooth|BTHENUM|BTHLE|BTHLEDEVICE|USB|HID|SWD|ACPI)[#\\])[^\s""]+", RegexOptions.IgnoreCase)]
    private static partial Regex DeviceIds();

    [GeneratedRegex(@"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")]
    private static partial Regex Mails();

    // Whole, masked as the app shows it, or as twelve digits without separators.
    [GeneratedRegex(@"(?:[0-9A-F*•]{2}[:-]){5}[0-9A-F*•]{2}|\b(?:0x)?[0-9A-F]{12}\b", RegexOptions.IgnoreCase)]
    private static partial Regex Addresses();

    // A user's folder may have spaces in its name, so everything up to the next separator belongs to it.
    [GeneratedRegex(@"\b[A-Z]:[\\/](?:Users[\\/][^\\/""]+)?[^\s""]*|\\\\[^\s\\""]+\\[^\s""]+|%\w+%\\[^\s""]*|(?<![\w./])/(?:home|Users|mnt|tmp|var|etc|root|opt|dev)/[^\s""]*", RegexOptions.IgnoreCase)]
    private static partial Regex Paths();

    [GeneratedRegex(@"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?")]
    private static partial Regex DateTimes();

    [GeneratedRegex(@"(?<![\w:])(?:[0-9a-f]{1,4}:){4,7}:?[0-9a-f]{1,4}|(?<![\w:])[0-9a-f]{1,4}(?::[0-9a-f]{1,4}){0,5}::(?:[0-9a-f]{1,4}:?){0,6}", RegexOptions.IgnoreCase)]
    private static partial Regex IpV6();

    [GeneratedRegex(@"\b(?:\d{1,3}\.){3}\d{1,3}\b")]
    private static partial Regex IpV4();

    [GeneratedRegex(@"(?<![\d:])(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:[.,]\d+)?)?(?![\d:])(?:\s?[ap]\.?m\b\.?)?", RegexOptions.IgnoreCase)]
    private static partial Regex Times();

    // How the two robots' Bluetooth modules call themselves, whatever the rest of the name is.
    [GeneratedRegex(@"(?<![\w.])@\w{2,}|\bJDY-\d+[\w-]*", RegexOptions.IgnoreCase)]
    private static partial Regex RobotNames();

    [GeneratedRegex(@"\bCOM\d{1,3}\b", RegexOptions.IgnoreCase)]
    private static partial Regex Ports();
}
