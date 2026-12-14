using System.Runtime.InteropServices;

namespace BalanceControl.App.Services;

/// <summary>One copy of the app per signed-in user: a second start brings the first window to the front and ends.</summary>
public sealed partial class SingleInstance : IDisposable
{
    private const int AnyProcess = -1;
    private readonly Mutex _mutex;
    private readonly EventWaitHandle _show;
    private RegisteredWaitHandle? _waiting;

    private SingleInstance(Mutex mutex, EventWaitHandle show)
    {
        _mutex = mutex;
        _show = show;
    }

    /// <summary>Null when another copy runs; that copy is asked to show its window.</summary>
    public static SingleInstance? TryClaim(string name = @"Local\BalanceControl-app")
    {
        var mutex = new Mutex(false, name, out var first);
        var show = new EventWaitHandle(false, EventResetMode.AutoReset, name + "-show");
        if (first)
        {
            return new SingleInstance(mutex, show);
        }

        AllowSetForegroundWindow(AnyProcess); // the user has just started this process, so it may pass that on
        show.Set();
        show.Dispose();
        mutex.Dispose();
        return null;
    }

    /// <summary>Calls <paramref name="show"/> (on a pool thread) each time a second copy is started.</summary>
    public void OnSecondStart(Action show) =>
        _waiting = ThreadPool.RegisterWaitForSingleObject(_show, (_, _) => show(), null, Timeout.Infinite, executeOnlyOnce: false);

    public void Dispose()
    {
        _waiting?.Unregister(null);
        _show.Dispose();
        _mutex.Dispose();
    }

    [LibraryImport("user32.dll")]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool AllowSetForegroundWindow(int processId);
}
