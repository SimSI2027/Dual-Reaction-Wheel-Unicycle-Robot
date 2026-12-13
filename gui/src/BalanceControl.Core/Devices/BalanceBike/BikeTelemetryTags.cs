namespace BalanceControl.Core.Devices.BalanceBike;

/// <summary>The bike's slow-packet tags. The six PID gains are read-only for this app.</summary>
public static class BikeTelemetryTags
{
    public const string BalanceP = "bpx";
    public const string BalanceI = "bix";
    public const string BalanceD = "bdx";
    public const string SpeedP = "spx";
    public const string SpeedI = "six";
    public const string SpeedD = "sdx";
    public const string Battery = "bat";

    public static readonly IReadOnlyList<string> Tuning = [BalanceP, BalanceI, BalanceD, SpeedP, SpeedI, SpeedD];

    public static readonly IReadOnlySet<string> All =
        new HashSet<string>(StringComparer.Ordinal) { BalanceP, BalanceI, BalanceD, SpeedP, SpeedI, SpeedD, Battery };

    public static string DisplayName(string tag) => tag switch
    {
        BalanceP => "Balance P",
        BalanceI => "Balance I",
        BalanceD => "Balance D",
        SpeedP => "Speed P",
        SpeedI => "Speed I",
        SpeedD => "Speed D",
        Battery => "Battery",
        _ => tag,
    };
}
