using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Protocol;

/// <summary>
/// The exact bytes of one drive frame. Only <see cref="FrameEncoder"/> inside this assembly can create
/// one, after the device profile's validator accepted it, so no other code can hand arbitrary bytes
/// to a link. Links write <see cref="Bytes"/> as one write to the command characteristic.
/// </summary>
public sealed class DriveFrame
{
    private readonly byte[] _bytes;

    internal DriveFrame(IDeviceProfile profile, DriveCommand command, byte[] bytes)
    {
        Profile = profile;
        Command = command;
        _bytes = bytes;
        Text = profile.FormatFrame(command);
    }

    public IDeviceProfile Profile { get; }

    public DriveCommand Command { get; }

    public ReadOnlyMemory<byte> Bytes => _bytes;

    public string Text { get; }

    public string Hex => Convert.ToHexString(_bytes);

    public bool IsStop => Command.IsStop;

    public override string ToString() => Text;
}

/// <summary>Builds frames through the device profile and refuses anything its validator rejects.</summary>
internal static class FrameEncoder
{
    /// <param name="profile">The device the frame is for.</param>
    /// <param name="command">What to send.</param>
    /// <param name="supervised">
    /// True only while the operator is in supervised verification. Without it a device whose
    /// commands are not verified yet gets stop and the released stick, nothing else.
    /// </param>
    /// <param name="setup">True only for the step that sets the approved balance settings, lying down, or for the factory zeros under the same conditions.</param>
    /// <param name="reworked">True only after a reworked firmware was recognised in this connection.</param>
    /// <param name="open">True only after an open firmware 2.x was recognised in this connection, with its support switched on.</param>
    /// <param name="motorsOff">True only while the robot is not armed, no run is on and no wheel turns.</param>
    public static DriveFrame Encode(IDeviceProfile profile, DriveCommand command, bool supervised = false, bool setup = false, bool reworked = false, bool open = false, bool motorsOff = false)
    {
        if (command.MotorsOffOnly && !motorsOff)
        {
            throw new InvalidOperationException($"Refused {command}: the gyro's scale is told only to a robot that is not armed, with its motors off.");
        }

        if (command.AtRestOnly != setup)
        {
            throw new InvalidOperationException($"Refused {command}: balance settings are sent only by the step after switching on, to a robot that lies still.");
        }

        if (command.NeedsReworkedFirmware && !reworked)
        {
            throw new InvalidOperationException($"Refused {command}: only a reworked firmware understands it, and none was recognised in this connection.");
        }

        if (command.NeedsOpenFirmware && !open)
        {
            throw new InvalidOperationException($"Refused {command}: only the open firmware 2.x understands it, and it was not recognised in this connection or its support is off.");
        }

        if (command.Kind is CommandKind.Calibrate or CommandKind.TurnBy or CommandKind.EndTurn or CommandKind.Law or CommandKind.Home or CommandKind.Distance or CommandKind.Lab && !supervised)
        {
            throw new InvalidOperationException($"Refused {command}: only in a supervised run.");
        }

        if (profile.Commands == CommandSupport.MonitorOnly)
        {
            throw new InvalidOperationException($"Refused {command}: {profile.DisplayName} is monitor only.");
        }

        if (profile.Commands == CommandSupport.Supervised && command.IsAction && !supervised)
        {
            throw new InvalidOperationException($"Refused {command}: only in supervised verification.");
        }

        if (command.Kind != CommandKind.Drive && profile.Balance is null)
        {
            throw new InvalidOperationException($"Refused {command}: {profile.DisplayName} has no such command.");
        }

        if (!DriveCommand.TryCreate(command.Speed, command.Steering, profile.Caps, out _))
        {
            throw new InvalidOperationException($"Refused {command}: above the caps of {profile.DisplayName}.");
        }

        var bytes = profile.BuildFrame(command);
        var reason = profile.ForbiddenReason(bytes);
        if (reason is not null)
        {
            throw new InvalidOperationException($"Refused to send {profile.FormatFrame(command)}: {reason}.");
        }

        return new DriveFrame(profile, command, bytes);
    }
}
