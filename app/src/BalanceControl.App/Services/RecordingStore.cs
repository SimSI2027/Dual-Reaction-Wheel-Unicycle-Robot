using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Text;
using BalanceControl.Core.Recording;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>One recording on the disk.</summary>
public sealed record RecordingFile(string Path, RecordingHeader Header, DateTime Began, TimeSpan Length, long Bytes);

/// <summary>
/// The recordings' folder: one file for each session, packed when it is over. Nothing leaves it by itself, and recordings of real
/// robots are never deleted by the app. Those of simulated robots have a folder of their own, and only the last ten stay.
/// </summary>
public sealed class RecordingStore(ILogger<RecordingStore> logger, string? folder = null) : IRecordingStore
{
    private const int DemosKept = 10;
    private const string Plain = ".jsonl";
    private const string Packed = ".jsonl.gz";

    private readonly object _gate = new();
    private readonly Dictionary<DateTimeOffset, string> _open = [];

    public string Folder { get; } = folder ?? AppPaths.RecordingFolder;

    private string DemoFolder => Path.Combine(Folder, "demo");

    /// <summary>A recording was finished, or the folder was tidied. From any thread.</summary>
    public event EventHandler? Changed;

    public TextWriter Open(DateTimeOffset began, bool demo)
    {
        var place = demo ? DemoFolder : Folder;
        Directory.CreateDirectory(place);
        var name = began.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture) + "-app";
        for (var i = 1; ; i++)
        {
            var path = Path.Combine(place, (i == 1 ? name : $"{name}-{i}") + Plain);
            if (File.Exists(path) || File.Exists(path + ".gz"))
            {
                continue;
            }

            // Others may read it while it is written: an editor, the toolkit.
            var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read);
            lock (_gate)
            {
                _open[began] = path;
            }

            return new StreamWriter(file, new UTF8Encoding(false));
        }
    }

    /// <summary>The name of the recording being written that began then, without its ending; null when there is none.</summary>
    public string? NameOf(DateTimeOffset began)
    {
        lock (_gate)
        {
            return _open.TryGetValue(began, out var path) ? Path.GetFileNameWithoutExtension(path) : null;
        }
    }

    public void Finished(DateTimeOffset began)
    {
        string? path;
        lock (_gate)
        {
            _open.Remove(began, out path);
        }

        if (path is not null)
        {
            Pack(path);
            if (Path.GetDirectoryName(path) == DemoFolder)
            {
                PruneDemos();
            }
        }

        Changed?.Invoke(this, EventArgs.Empty);
    }

    /// <summary>Packs what a crash left behind.</summary>
    public void Tidy()
    {
        foreach (var place in (string[])[Folder, DemoFolder])
        {
            if (!Directory.Exists(place))
            {
                continue;
            }

            // Only the app's own: the toolkit may be writing one of its own right now.
            foreach (var path in Directory.EnumerateFiles(place, "*-app*" + Plain).ToList())
            {
                bool open;
                lock (_gate)
                {
                    open = _open.ContainsValue(path);
                }

                if (!open)
                {
                    Pack(path);
                }
            }
        }

        Changed?.Invoke(this, EventArgs.Empty);
    }

    /// <summary>All recordings that are complete, newest first.</summary>
    public IReadOnlyList<RecordingFile> List()
    {
        var found = new List<RecordingFile>();
        foreach (var place in (string[])[Folder, DemoFolder])
        {
            if (!Directory.Exists(place))
            {
                continue;
            }

            foreach (var file in new DirectoryInfo(place).EnumerateFiles("*" + Packed))
            {
                try
                {
                    var header = RecordingReader.ReadHeader(file.FullName);
                    var began = header.Start?.LocalDateTime ?? file.LastWriteTime;
                    var length = file.LastWriteTime - began;
                    found.Add(new RecordingFile(file.FullName, header, began, length > TimeSpan.Zero ? length : TimeSpan.Zero, file.Length));
                }
                catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or RecordingException or InvalidDataException)
                {
                    logger.LogDebug(ex, "Not a recording: {File}", file.Name);
                }
            }
        }

        return [.. found.OrderByDescending(f => f.Began)];
    }

    /// <summary>The recording over USB of the same time, if there is one.</summary>
    public static RecordingFile? UsbOf(RecordingFile app, IEnumerable<RecordingFile> all) => all
        .Where(f => f.Header.Source == "usb" && f.Header.Robot == app.Header.Robot && f.Began < app.Began + app.Length && app.Began < f.Began + f.Length)
        .OrderByDescending(f => f.Length).FirstOrDefault();

    private void Pack(string path)
    {
        try
        {
            var written = File.GetLastWriteTime(path);
            var part = path + ".part";
            using (var from = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (var to = File.Create(part))
            using (var zip = new GZipStream(to, CompressionLevel.Optimal))
            {
                from.CopyTo(zip);
            }

            File.SetLastWriteTime(part, written); // the end of the session
            File.Move(part, path + ".gz", overwrite: false);
            File.Delete(path);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            logger.LogWarning(ex, "A recording could not be packed; it stays as it is");
        }
    }

    private void PruneDemos()
    {
        foreach (var file in new DirectoryInfo(DemoFolder).EnumerateFiles("*" + Packed).OrderByDescending(f => f.Name, StringComparer.Ordinal).Skip(DemosKept))
        {
            try
            {
                file.Delete();
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                logger.LogDebug(ex, "An old demo recording could not be removed");
            }
        }
    }
}
