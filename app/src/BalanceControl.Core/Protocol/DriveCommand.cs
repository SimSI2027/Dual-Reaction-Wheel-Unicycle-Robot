using System.Globalization;
using BalanceControl.Core.Devices;

namespace BalanceControl.Core.Protocol;

/// <summary>What a command is, apart from its set-point.</summary>
public enum CommandKind
{
    /// <summary>A set-point; speed and steering 0 is the stop command.</summary>
    Drive,

    /// <summary>The stick released: a robot that balances by itself stops driving and keeps balancing.</summary>
    Neutral,

    /// <summary>Start balancing. Only for devices with <see cref="BalanceRules"/>.</summary>
    Start,

    /// <summary>Show the next page of balance settings. Moves nothing and saves nothing.</summary>
    NextPage,

    /// <summary>Set one page of the approved balance settings, in RAM only; which one is in <see cref="DriveCommand.Speed"/>.</summary>
    Gains,

    /// <summary>
    /// Reworked firmware only: take the average lean of the next seconds as the balance zero, in RAM. Sent
    /// only while it balances in a supervised run with the stick released.
    /// </summary>
    Calibrate,

    /// <summary>Reworked firmware only: the factory balance zeros again, in RAM. Sent only while it lies still, motors off.</summary>
    FactoryZero,
}

/// <summary>
/// A drive set-point in hundredths: +speed = forward, +steering = left (verified on the bike).
/// <c>default</c> is the stop command. A command is checked against a device's caps when it is
/// created with <see cref="TryCreate"/>, and again, as bytes, before anything is sent.
/// </summary>
public readonly record struct DriveCommand
{
    private DriveCommand(int speed, int steering, CommandKind kind = CommandKind.Drive)
    {
        Speed = speed;
        Steering = steering;
        Kind = kind;
    }

    public static DriveCommand Stop => default;

    public static DriveCommand Neutral => new(0, 0, CommandKind.Neutral);

    public static DriveCommand Start => new(0, 0, CommandKind.Start);

    internal static DriveCommand NextPage => new(0, 0, CommandKind.NextPage);

    /// <summary>The approved settings of one page, 1 to 3. The bytes are fixed in the device's codec.</summary>
    internal static DriveCommand Gains(int page) => new(page, 0, CommandKind.Gains);

    internal static DriveCommand Calibrate => new(0, 0, CommandKind.Calibrate);

    internal static DriveCommand FactoryZero => new(0, 0, CommandKind.FactoryZero);

    public CommandKind Kind { get; }

    /// <summary>Speed in hundredths (600 = 6.00), positive = forward.</summary>
    public int Speed { get; }

    /// <summary>Steering in hundredths (200 = 2.00), positive = left.</summary>
    public int Steering { get; }

    public bool IsStop => Kind == CommandKind.Drive && Speed == 0 && Steering == 0;

    public bool IsNeutral => Kind == CommandKind.Neutral;

    public bool IsStart => Kind == CommandKind.Start;

    /// <summary>Reads or sets the balance settings; only <c>SafetyController</c>'s settings step may send it.</summary>
    public bool IsSetup => Kind is CommandKind.NextPage or CommandKind.Gains;

    /// <summary>Sent only to a robot that lies still with its motors off, never while armed.</summary>
    public bool AtRestOnly => IsSetup || Kind == CommandKind.FactoryZero;

    /// <summary>
    /// Understood only by a reworked firmware, which was recognised in this connection before anything like this is
    /// sent. The program the robot came with never gets one.
    /// </summary>
    public bool NeedsReworkedFirmware => Kind is CommandKind.Calibrate or CommandKind.FactoryZero;

    /// <summary>True when the device acts on it: a direction, or start. Such a command owes a stop.</summary>
    public bool IsAction => !IsStop && !IsNeutral && !IsSetup && !NeedsReworkedFirmware;

    public static bool TryCreate(int speed, int steering, DeviceCaps caps, out DriveCommand command)
    {
        if (Math.Abs(speed) > caps.MaxSpeed || Math.Abs(steering) > caps.MaxSteering)
        {
            command = Stop;
            return false;
        }

        command = new DriveCommand(speed, steering);
        return true;
    }

    public static DriveCommand Create(int speed, int steering, DeviceCaps caps) =>
        TryCreate(speed, steering, caps, out var command)
            ? command
            : throw new ArgumentOutOfRangeException(
                nameof(speed),
                $"Speed {FormatValue(speed)} or steering {FormatValue(steering)} is above the caps.");

    /// <summary>"6.00", "-2.00": two decimals, optional minus.</summary>
    public static string FormatValue(int hundredths)
    {
        var magnitude = Math.Abs(hundredths);
        var text = string.Create(CultureInfo.InvariantCulture, $"{magnitude / 100}.{magnitude % 100:00}");
        return hundredths < 0 ? "-" + text : text;
    }

    public override string ToString() => Kind != CommandKind.Drive ? Kind.ToString().ToLowerInvariant() : $"speed {FormatValue(Speed)}, steering {FormatValue(Steering)}";
}
