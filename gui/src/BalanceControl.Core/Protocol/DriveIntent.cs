namespace BalanceControl.Core.Protocol;

/// <summary>
/// What the operator asks for right now: drive -1/0/+1 (back/none/forward) and turn -1/0/+1
/// (right/none/left). Opposite inputs cancel.
/// </summary>
public readonly record struct DriveIntent
{
    public DriveIntent(int drive, int turn)
    {
        Drive = Math.Sign(drive);
        Turn = Math.Sign(turn);
    }

    public static DriveIntent None => default;

    public int Drive { get; }

    public int Turn { get; }

    public bool IsNeutral => Drive == 0 && Turn == 0;

    public static DriveIntent From(bool forward, bool back, bool left, bool right) =>
        new((forward ? 1 : 0) - (back ? 1 : 0), (left ? 1 : 0) - (right ? 1 : 0));

    /// <summary>Combines two sources (keyboard and gamepad, say); opposite requests cancel.</summary>
    public DriveIntent Combine(DriveIntent other) =>
        new(Math.Sign(Drive + other.Drive), Math.Sign(Turn + other.Turn));

    public override string ToString() => (Drive, Turn) switch
    {
        (0, 0) => "none",
        _ => $"{(Drive > 0 ? "forward" : Drive < 0 ? "back" : string.Empty)}{(Drive != 0 && Turn != 0 ? " + " : string.Empty)}{(Turn > 0 ? "left" : Turn < 0 ? "right" : string.Empty)}",
    };
}
