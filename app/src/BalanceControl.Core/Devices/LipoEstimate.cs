namespace BalanceControl.Core.Devices;

/// <summary>
/// Rough LiPo state of charge from volts per cell. For display only: the bike's battery scale is
/// not yet confirmed (docs/devices/bike/protocol.md), and the lockout uses the raw reading.
/// </summary>
public static class LipoEstimate
{
    private static readonly (double Volts, int Percent)[] Curve =
    [
        (3.27, 0), (3.61, 5), (3.69, 10), (3.71, 15), (3.73, 20), (3.75, 25), (3.77, 30),
        (3.79, 35), (3.80, 40), (3.82, 45), (3.84, 50), (3.85, 55), (3.87, 60), (3.91, 65),
        (3.95, 70), (3.98, 75), (4.02, 80), (4.08, 85), (4.11, 90), (4.15, 95), (4.20, 100),
    ];

    public static int Percent(double volts)
    {
        if (volts <= Curve[0].Volts)
        {
            return 0;
        }

        for (var i = 1; i < Curve.Length; i++)
        {
            if (volts <= Curve[i].Volts)
            {
                var (v0, p0) = Curve[i - 1];
                var (v1, p1) = Curve[i];
                return (int)Math.Round(p0 + ((volts - v0) / (v1 - v0) * (p1 - p0)));
            }
        }

        return 100;
    }
}
