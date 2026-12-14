namespace BalanceControl.Core.Telemetry;

public enum Posture
{
    /// <summary>No attitude reading yet.</summary>
    Unknown,

    /// <summary>Lying down (outside the held range).</summary>
    Side,

    /// <summary>Leaning: between the upright band and lying down.</summary>
    Tilted,

    /// <summary>Inside the upright band.</summary>
    Upright,
}

public static class PostureText
{
    public static string Describe(Posture posture) => posture switch
    {
        Posture.Side => "On its side",
        Posture.Tilted => "Leaning",
        Posture.Upright => "Upright",
        _ => "Unknown",
    };
}
