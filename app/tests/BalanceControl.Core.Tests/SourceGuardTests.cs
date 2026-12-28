using System.Text.RegularExpressions;

namespace BalanceControl.Core.Tests;

/// <summary>
/// Source-level guarantees for the app, like toolkit/tests/test_no_transmit.py for the toolkit: one Bluetooth
/// write site, aimed at the command characteristic; frames only from the safety controller; no
/// serial port anywhere (any byte on the bike's USB serial port freezes its firmware).
/// </summary>
public sealed partial class SourceGuardTests
{
    private static readonly Lazy<IReadOnlyList<(string Path, string Text)>> Sources = new(() =>
    {
        var root = Path.Combine(TestVectors.RepoRoot(), "app", "src");
        return Directory.EnumerateFiles(root, "*.*", SearchOption.AllDirectories)
            .Where(p => p.EndsWith(".cs", StringComparison.Ordinal) || p.EndsWith(".xaml", StringComparison.Ordinal) || p.EndsWith(".csproj", StringComparison.Ordinal))
            .Where(p => !p.Contains($"{Path.DirectorySeparatorChar}obj{Path.DirectorySeparatorChar}", StringComparison.Ordinal)
                && !p.Contains($"{Path.DirectorySeparatorChar}bin{Path.DirectorySeparatorChar}", StringComparison.Ordinal))
            .Select(p => (Path.GetRelativePath(root, p).Replace('\\', '/'), File.ReadAllText(p)))
            .ToList();
    });

    [GeneratedRegex(@"\bWriteValue\w*Async\b")]
    private static partial Regex GattWrite();

    [GeneratedRegex(@"\.WriteFrameAsync\(")]
    private static partial Regex FrameWriteCall();

    [GeneratedRegex(@"\b([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")]
    private static partial Regex MacAddress();

    [Fact]
    public void Sources_are_found()
    {
        Assert.Contains(Sources.Value, s => s.Path.EndsWith("SafetyController.cs", StringComparison.Ordinal));
    }

    [Fact]
    public void There_is_exactly_one_gatt_write_and_it_is_in_the_ble_project()
    {
        var hits = Sources.Value.SelectMany(s => GattWrite().Matches(s.Text).Select(m => (s.Path, m.Value))).ToList();
        Assert.Single(hits);
        Assert.StartsWith("BalanceControl.Ble/", hits[0].Path, StringComparison.Ordinal);
        Assert.Equal("WriteValueWithResultAsync", hits[0].Value);
    }

    [Fact]
    public void The_gatt_write_is_guarded_and_without_response_only_where_a_profile_asks()
    {
        var port = Sources.Value.Single(s => GattWrite().IsMatch(s.Text)).Text;
        var method = port[port.IndexOf("public async Task<GattWriteStatus> WriteCommandAsync", StringComparison.Ordinal)..];
        method = method[..method.IndexOf("private void OnValueChanged", StringComparison.Ordinal)];
        Assert.Contains("if (!_forWriting)", method, StringComparison.Ordinal);
        // With response, as ever; without it only where the transport set the port so, which it does for one profile (owner's approval, flight 1, 2026-12-24).
        Assert.Contains("WithoutResponse ? GattWriteOption.WriteWithoutResponse : GattWriteOption.WriteWithResponse", method, StringComparison.Ordinal);
        var setters = Sources.Value.Where(s => Regex.IsMatch(s.Text, @"\.WithoutResponse = ")).Select(s => s.Path).ToList();
        Assert.Equal(["BalanceControl.Ble/BleBikeTransport.cs"], setters);
        var asking = Sources.Value.Where(s => s.Text.Contains("WithoutResponse: true", StringComparison.Ordinal)).Select(s => s.Path).ToList();
        Assert.Equal(["BalanceControl.Core/Devices/Unicycle/UnicycleProfile.cs"], asking);
        Assert.True(method.IndexOf("if (!_forWriting)", StringComparison.Ordinal) < method.IndexOf("WriteValueWithResultAsync", StringComparison.Ordinal));
    }

    [Fact]
    public void Only_the_command_characteristic_is_opened_for_writing()
    {
        var calls = Sources.Value.SelectMany(s => Regex.Matches(s.Text, @"forWriting: (true|false)").Select(m => (s.Path, m.Value))).ToList();
        Assert.Contains(calls, c => c.Value == "forWriting: true");
        var transport = Sources.Value.Single(s => s.Path == "BalanceControl.Ble/BleBikeTransport.cs").Text;
        Assert.Contains("layout.Command, forWriting: true", transport, StringComparison.Ordinal);
        Assert.Contains("layout.Telemetry, forWriting: false", transport, StringComparison.Ordinal);
        Assert.Single(calls, c => c.Value == "forWriting: true");
    }

    [Fact]
    public void Port_writes_happen_only_in_the_link()
    {
        var callers = Sources.Value.Where(s => s.Text.Contains(".WriteCommandAsync(", StringComparison.Ordinal)).Select(s => s.Path).ToList();
        Assert.Equal(["BalanceControl.Ble/BleBikeLink.cs"], callers);
    }

    [Fact]
    public void Frames_are_written_only_by_the_safety_controller()
    {
        var callers = Sources.Value.Where(s => FrameWriteCall().IsMatch(s.Text)).Select(s => s.Path).ToList();
        Assert.Equal(["BalanceControl.Core/Safety/SafetyController.cs"], callers);
    }

    [Fact]
    public void Frames_are_created_only_by_the_encoder()
    {
        var creators = Sources.Value.Where(s => s.Text.Contains("new DriveFrame(", StringComparison.Ordinal)).Select(s => s.Path).ToList();
        Assert.Equal(["BalanceControl.Core/Protocol/DriveFrame.cs"], creators);
        var encoders = Sources.Value.Where(s => s.Text.Contains("FrameEncoder.Encode(", StringComparison.Ordinal)).Select(s => s.Path).ToList();
        Assert.Equal(["BalanceControl.Core/Safety/SafetyController.cs"], encoders);
    }

    /// <summary>The gyro's scale leaves the app in one place, and the calibration's own class cannot send: it knows no link, no frame and no controller.</summary>
    [Fact]
    public void The_gyro_s_scale_is_told_in_one_place_and_the_calibration_only_listens()
    {
        var tellers = Sources.Value.Where(s => s.Text.Contains("DriveCommand.Scale(", StringComparison.Ordinal)).Select(s => s.Path).Order().ToList();
        Assert.Equal(["BalanceControl.Core/Devices/Unicycle/UnicycleFrameCodec.cs", "BalanceControl.Core/Safety/SafetyController.Gyro.cs"], tellers);
        var gyro = Sources.Value.Single(s => s.Path.EndsWith("/SafetyController.Gyro.cs", StringComparison.Ordinal)).Text;
        Assert.Single(Regex.Matches(gyro, @"PrepareLocked\(")); // the scale; the fast data has its own place
        var listens = Sources.Value.Single(s => s.Path.EndsWith("/GyroCalibration.cs", StringComparison.Ordinal)).Text;
        Assert.DoesNotMatch(@"IBikeLink|DriveFrame|DriveCommand|SafetyController|WriteFrame", listens);
        Assert.DoesNotContain("SafetyController ", Sources.Value.Single(s => s.Path.EndsWith("/TestConductor.cs", StringComparison.Ordinal)).Text.Replace("the safety controller", string.Empty, StringComparison.Ordinal), StringComparison.Ordinal);
    }

    /// <summary>The recorder and a replay listen. Neither has a way to make the robot do anything.</summary>
    [Fact]
    public void Recording_only_listens()
    {
        var files = Sources.Value.Where(s => s.Path.StartsWith("BalanceControl.Core/Recording/", StringComparison.Ordinal)).ToList();
        Assert.True(files.Count >= 5);
        var safety = files.SelectMany(f => Regex.Matches(f.Text, @"\bsafety\.(\w+)|_safety\.(\w+)").Select(m => m.Value.Split('.')[1])).Distinct().Order();
        Assert.Equal(["Changed", "FrameNoted", "Status"], safety);
        var link = files.SelectMany(f => Regex.Matches(f.Text, @"_connection\.(\w+)").Select(m => m.Groups[1].Value)).Distinct().Order();
        Assert.Equal(["Bike", "Changed", "LinkDown"], link);
        Assert.DoesNotContain(files, f => Regex.IsMatch(f.Text, @"System\.Net|HttpClient|\.Arm\(|RequestStart|ReportInput|ConnectAsync\("));
        Assert.Contains("CommandSupport.MonitorOnly", Sources.Value.Single(s => s.Path.EndsWith("ReplayRobot.cs", StringComparison.Ordinal)).Text, StringComparison.Ordinal);
    }

    [Fact]
    public void No_serial_port_is_used_anywhere()
    {
        foreach (var (path, text) in Sources.Value)
        {
            Assert.DoesNotContain("System.IO.Ports", text, StringComparison.Ordinal);
            Assert.DoesNotContain("SerialPort", text, StringComparison.Ordinal);
            Assert.DoesNotContain("SerialDevice", text, StringComparison.Ordinal);
            Assert.DoesNotContain("SerialCommunication", text, StringComparison.Ordinal);
        }
    }

    [Fact]
    public void Tuning_tags_appear_only_in_the_codec_that_refuses_them()
    {
        var hits = Sources.Value.Where(s => s.Text.Contains("_KP_", StringComparison.Ordinal) || s.Text.Contains("_KD_", StringComparison.Ordinal) || s.Text.Contains("_KI_", StringComparison.Ordinal))
            .Select(s => s.Path).ToList();
        Assert.Equal(["BalanceControl.Core/Devices/BalanceBike/BikeFrameCodec.cs"], hits);
    }

    [Fact]
    public void No_device_address_is_hard_coded()
    {
        foreach (var (path, text) in Sources.Value)
        {
            Assert.False(MacAddress().IsMatch(text), $"{path} contains a Bluetooth address");
        }
    }
}
