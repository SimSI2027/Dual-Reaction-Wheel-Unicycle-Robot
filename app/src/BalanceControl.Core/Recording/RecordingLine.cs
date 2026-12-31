using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using BalanceControl.Core.Protocol;

namespace BalanceControl.Core.Recording;

/// <summary>Builds one line of a recording (protocol/recording-format.md). A field without a value is left out.</summary>
internal sealed class RecordingLine
{
    /// <summary>The version of the format this app writes, and the highest it reads.</summary>
    public const int Format = 1;

    internal static readonly JsonSerializerOptions Options = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };

    private readonly JsonObject _fields = [];

    public RecordingLine(string kind, double t)
    {
        _fields["k"] = kind;
        _fields["t"] = Math.Round(t, 4);
    }

    public RecordingLine Add(string name, JsonNode? value)
    {
        if (value is not null)
        {
            _fields[name] = value;
        }

        return this;
    }

    public override string ToString() => _fields.ToJsonString(Options);

    /// <summary>The robot's name in recordings. The app's own ids are older and stay as they are in its settings.</summary>
    public static string RobotId(string profileId) => profileId switch
    {
        "flywheel-unicycle" => "dual-reaction-wheel-unicycle",
        "stm32-balance-bike" => "self-balancing-bicycle",
        _ => profileId,
    };

    public static string ProfileId(string robotId) => robotId switch
    {
        "dual-reaction-wheel-unicycle" => "flywheel-unicycle",
        "self-balancing-bicycle" => "stm32-balance-bike",
        _ => robotId,
    };

    /// <summary>The name of a frame as in the whitelists (protocol/).</summary>
    public static string FrameName(DriveCommand command, bool balancesByCommand) => command.Kind switch
    {
        CommandKind.Neutral => "neutral",
        CommandKind.Start => "start",
        CommandKind.NextPage => "next_page",
        CommandKind.Gains => FormattableString.Invariant($"gains_{command.Speed}"),
        CommandKind.Calibrate => "calibrate",
        CommandKind.FactoryZero => "factory_zero",
        CommandKind.ShowFlags => "show_flags",
        CommandKind.ShowBelt => "show_belt",
        CommandKind.SetBelt => command.Speed == 1 ? "set_belt_slack" : "set_belt_change",
        CommandKind.TurnBy => "turn_by",
        CommandKind.EndTurn => "end_turn",
        CommandKind.FetchBox => command.Argument switch { 0xFF => "fetch_box", 0xFD => "box_fetched", var slot => FormattableString.Invariant($"fetch_box_{slot}") },
        CommandKind.Law => FormattableString.Invariant($"law_{command.Argument >> 4}{command.Argument & 15}"),
        CommandKind.Home => "come_home",
        CommandKind.Distance => command.Argument > 0 ? "forward_by" : "back_by",
        CommandKind.Lab when command.Argument >= 0x40000 => FormattableString.Invariant($"pwm_{command.Argument & 0xFF}"),
        CommandKind.Lab when command.Argument >= 0x30000 => FormattableString.Invariant($"truth_{(command.Argument >> 14) & 3}"),
        CommandKind.Lab when command.Argument >= 0x20000 => FormattableString.Invariant($"limit_{(command.Argument >> 8) & 0xFF}_{command.Argument & 0xFF}"),
        CommandKind.Lab when command.Argument >= 0x10000 => FormattableString.Invariant($"number_{(command.Argument >> 8) & 0xFF}"),
        CommandKind.Lab => (command.Argument >> 8) switch { 0 => FormattableString.Invariant($"lab_{command.Argument}"), 1 => FormattableString.Invariant($"hold_set_{command.Argument & 0xFF}"), _ => FormattableString.Invariant($"arc_radius_{command.Argument & 0xFF}") },
        _ => (Math.Sign(command.Speed), Math.Sign(command.Steering)) switch
        {
            (0, 0) => "stop",
            (> 0, 0) => balancesByCommand ? "forward" : "forward_slow",
            (< 0, 0) => balancesByCommand ? "back" : "back_slow",
            (0, > 0) => balancesByCommand ? "spin_left" : "steer_left",
            (0, < 0) => balancesByCommand ? "spin_right" : "steer_right",
            (> 0, > 0) => "forward_left",
            (> 0, < 0) => "forward_right",
            (< 0, > 0) => "back_left",
            _ => "back_right",
        },
    };
}
