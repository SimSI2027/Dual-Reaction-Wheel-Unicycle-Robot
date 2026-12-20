using BalanceControl.App.Controls;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Tests;

/// <summary>What the Drive page says about the firmware and the input, and that it all still goes one way.</summary>
public sealed class DrivingFeelTests
{
    private static readonly UnicycleProfile Uni = UnicycleProfile.Instance;

    private static FirmwareInfo Read(params int[] page) => Uni.ReadFirmware(new TuningSnapshot(UnicycleStatusDecoder.GainTags.Zip(
        page, (tag, v) => new KeyValuePair<string, string>(tag, v.ToString(System.Globalization.CultureInfo.InvariantCulture)))))!;

    private static TelemetrySnapshot Snapshot(FirmwareInfo? firmware) => new()
    {
        Profile = Uni,
        IsLive = true,
        Firmware = firmware,
    };

    [Fact]
    public void Before_the_firmware_is_read_nothing_is_promised()
    {
        var view = FirmwareView.From(new SafetyStatus { IsConnected = true, Profile = Uni }, Snapshot(null));
        Assert.Equal("Not read yet", view.Name);
        Assert.Equal(Tone.Caution, view.DeadManTone);
        Assert.StartsWith("No dead-man is assumed", view.DeadMan, StringComparison.Ordinal);
        Assert.Contains("assumed until it is read", view.ZerosInUse, StringComparison.Ordinal);
        Assert.False(view.HasZeroCommands);
        Assert.Equal("Connect to read it.", FirmwareView.From(new SafetyStatus { Profile = Uni }, Snapshot(null)).Detail);
    }

    [Fact]
    public void The_stock_firmware_is_named_and_has_no_dead_man_and_no_zero_commands()
    {
        var stock = Read(300, 100, 0, 0, 0);
        var view = FirmwareView.From(new SafetyStatus { IsConnected = true, Profile = Uni, Firmware = stock }, Snapshot(stock));
        Assert.Equal(("Stock firmware", Tone.Neutral), (view.Name, view.Tone));
        Assert.StartsWith("No dead-man:", view.DeadMan, StringComparison.Ordinal);
        Assert.Equal(Tone.Caution, view.DeadManTone);
        Assert.Contains("fixed in its program", view.ZerosInUse, StringComparison.Ordinal);
        Assert.Equal(string.Empty, view.LastStop);
        Assert.Equal(string.Empty, view.Flags);
        Assert.False(view.HasZeroCommands);
    }

    [Fact]
    public void A_reworked_firmware_shows_its_version_its_dead_man_its_zeros_and_its_last_report()
    {
        var calm = Read(300, 100, 100, 0, 0);
        var view = FirmwareView.From(new SafetyStatus { IsConnected = true, Profile = Uni, Firmware = calm }, Snapshot(calm));
        Assert.Equal(("Reworked firmware 1.0.0", Tone.Safe), (view.Name, view.Tone));
        Assert.Equal((Tone.Safe, true), (view.DeadManTone, view.HasZeroCommands));
        Assert.Contains("after 3 s without a command", view.DeadMan, StringComparison.Ordinal);
        Assert.Contains("(factory)", view.ZerosInUse, StringComparison.Ordinal);
        Assert.StartsWith("Its last report: nothing", view.LastStop, StringComparison.Ordinal);
        Assert.Equal(Tone.Neutral, view.LastStopTone);

        // Calibrated zeros, a reason and flags: each in words.
        var ran = Read(342, 87, 100, 7, 4);
        view = FirmwareView.From(new SafetyStatus { IsConnected = true, Profile = Uni, Firmware = ran }, Snapshot(ran));
        Assert.Contains("calibrated, not saved", view.ZerosInUse, StringComparison.Ordinal);
        Assert.Contains(ran.ReasonText!, view.LastStop, StringComparison.Ordinal);
        Assert.Equal(Tone.Caution, view.LastStopTone);
        Assert.StartsWith("Flags: ", view.Flags, StringComparison.Ordinal);

        // What the safety controller concluded after a run comes first.
        view = FirmwareView.From(new SafetyStatus { Profile = Uni, Firmware = ran, FirmwareNote = "The robot stopped by itself: x." }, Snapshot(ran));
        Assert.Equal("The robot stopped by itself: x.", view.LastStop);
    }

    [Fact]
    public void A_newer_firmware_is_shown_but_its_commands_are_not_offered()
    {
        var newer = Read(300, 100, 300, 0, 0);
        var view = FirmwareView.From(new SafetyStatus { IsConnected = true, Profile = Uni, Firmware = newer }, Snapshot(newer));
        Assert.Equal("Reworked firmware 3.0.0", view.Name);
        Assert.False(view.HasZeroCommands);
        Assert.StartsWith("Newer than this app knows", view.Detail, StringComparison.Ordinal);
        Assert.StartsWith("No dead-man", view.DeadMan, StringComparison.Ordinal); // not known, so not promised
    }

    [Fact]
    public void An_open_firmware_is_named_and_says_when_its_support_is_off()
    {
        var open = Read(300, 100, 200, 0, 2);
        var on = FirmwareView.From(new SafetyStatus { IsConnected = true, Profile = Uni, Firmware = open, OpenFirmwareSupport = true }, Snapshot(open));
        Assert.Equal(("Open firmware 2.0.0", true, Tone.Safe), (on.Name, on.HasZeroCommands, on.DeadManTone));

        var without = open.WithoutCommands();
        var off = FirmwareView.From(new SafetyStatus { IsConnected = true, Profile = Uni, Firmware = without }, Snapshot(without));
        Assert.Contains("Settings, Experimental", off.Detail, StringComparison.Ordinal);
        Assert.Equal((false, Tone.Caution), (off.HasZeroCommands, off.DeadManTone));
        Assert.StartsWith("No dead-man is relied on", off.DeadMan, StringComparison.Ordinal);
    }

    /// <summary>The two zero commands leave the app only through the safety controller's own gates.</summary>
    [Fact]
    public void The_zero_commands_go_only_through_the_safety_controller()
    {
        foreach (var call in new[] { "RequestCalibration(", "RequestFactoryZero(" })
        {
            var callers = Sources.Files("*.cs")
                .Where(f => File.ReadAllText(f).Contains(call, StringComparison.Ordinal))
                .Select(Sources.Relative)
                .ToList();
            Assert.Equal(["ViewModels/RunViewModel.cs"], callers);
        }

        var panel = Sources.Read("Controls/RunPanel.xaml");
        Assert.Contains("IsEnabled=\"{Binding Live.CanCalibrate}\"", panel, StringComparison.Ordinal);
        Assert.Contains("IsEnabled=\"{Binding Live.CanFactoryZero}\"", panel, StringComparison.Ordinal);
        Assert.Equal(2, panel.Split("Visibility=\"{Binding Live.HasZeroCommands").Length - 1); // stock firmware: neither button
        var live = Sources.Read("Services/LiveStatus.cs");
        Assert.Contains("_safety.WhyNoCalibration()", live, StringComparison.Ordinal);
        Assert.Contains("_safety.WhyNoFactoryZero()", live, StringComparison.Ordinal);
    }

    /// <summary>Shaping sits between the keys and the safety controller, and is the only thing reported.</summary>
    [Fact]
    public void Input_is_shaped_before_it_is_reported_and_released_when_focus_goes()
    {
        var input = Sources.Read("Services/InputService.cs");
        Assert.Contains("_safety.ReportInput(shaped);", input, StringComparison.Ordinal);
        Assert.Equal(1, input.Split("_safety.ReportInput(").Length - 1);
        var poll = input[input.IndexOf("private void Poll()", StringComparison.Ordinal)..];
        var inactive = poll[poll.IndexOf("if (!active)", StringComparison.Ordinal)..];
        Assert.True(inactive.IndexOf("_shaper.Reset();", StringComparison.Ordinal) < inactive.IndexOf("ReportFocusLost();", StringComparison.Ordinal));
        Assert.Contains("var shaped = driving ? _shaper.Update(pressed) : DriveIntent.None;", poll, StringComparison.Ordinal);

        // The stop keys and the controller's B button do not pass through it.
        var stop = poll[..poll.IndexOf("_shaper", StringComparison.Ordinal)];
        Assert.Contains("_safety.EmergencyStop(\"controller B button\")", stop, StringComparison.Ordinal);

        var pad = Sources.Read("Services/GamepadService.cs");
        Assert.Contains("_stick.Update(r.LeftThumbstickX, r.LeftThumbstickY)", pad, StringComparison.Ordinal);
        Assert.DoesNotContain("Threshold", pad, StringComparison.Ordinal);
    }

    [Fact]
    public void The_drive_page_says_what_happens_to_the_input()
    {
        var page = Sources.Read("Views/Pages/DrivePage.xaml");
        Assert.Contains("Text=\"{Binding Input.IgnoredNote}\"", page, StringComparison.Ordinal);
        Assert.Contains("Text=\"{Binding Live.AcceptedText}\"", page, StringComparison.Ordinal);
        var panel = Sources.Read("Controls/RunPanel.xaml");
        Assert.Contains("AutomationProperties.Name=\"Run time\" AutomationProperties.HelpText", page, StringComparison.Ordinal);
        Assert.Contains("AutomationProperties.Name=\"Firmware\"", panel, StringComparison.Ordinal);
        Assert.Contains("AutomationProperties.Name=\"Calm settings\"", panel, StringComparison.Ordinal);
    }
}
