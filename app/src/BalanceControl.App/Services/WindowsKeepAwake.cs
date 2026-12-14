using System.Runtime.InteropServices;
using System.Windows.Threading;
using BalanceControl.Core.Safety;

namespace BalanceControl.App.Services;

/// <summary>
/// Keeps the PC and display awake while armed (SetThreadExecutionState). The state belongs to the
/// calling thread, so every call is made on the UI thread, which lives as long as the app.
/// </summary>
public sealed partial class WindowsKeepAwake(Dispatcher dispatcher) : IKeepAwake
{
    private const uint EsContinuous = 0x80000000;
    private const uint EsSystemRequired = 0x00000001;
    private const uint EsDisplayRequired = 0x00000002;

    public void Set(bool on) =>
        dispatcher.BeginInvoke(() => SetThreadExecutionState(on ? EsContinuous | EsSystemRequired | EsDisplayRequired : EsContinuous));

    [LibraryImport("kernel32.dll")]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static partial uint SetThreadExecutionState(uint flags);
}
