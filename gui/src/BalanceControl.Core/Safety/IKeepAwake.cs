namespace BalanceControl.Core.Safety;

/// <summary>Keeps the PC from sleeping while armed (the app uses SetThreadExecutionState).</summary>
public interface IKeepAwake
{
    void Set(bool keepAwake);
}

public sealed class NoKeepAwake : IKeepAwake
{
    public void Set(bool keepAwake)
    {
    }
}
