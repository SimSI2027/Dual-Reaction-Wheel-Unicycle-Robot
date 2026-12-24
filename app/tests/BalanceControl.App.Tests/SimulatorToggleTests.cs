using System.Runtime.CompilerServices;
using System.Runtime.ExceptionServices;
using System.Text.RegularExpressions;
using System.Windows.Automation.Peers;
using System.Windows.Automation.Provider;
using System.Windows.Controls.Primitives;
using System.Windows.Data;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

/// <summary>
/// The switches on the Simulator page, pressed as Narrator and a script press them: Windows then turns the switch over and raises no click,
/// so a command of the button never runs. In S27 the open-firmware switch was lit that way while the robot kept its stock program.
/// </summary>
public sealed partial class SimulatorToggleTests
{
    [GeneratedRegex("<ToggleButton [^>]*>")]
    private static partial Regex Toggle();

    [GeneratedRegex(@"IsChecked=""\{Binding (\w+)(, Mode=OneWay)?\}""")]
    private static partial Regex Checked();

    private static ToggleButton Button(string content, SimulatorViewModel page)
    {
        var tag = Toggle().Matches(Sources.Read("Views/Pages/SimulatorPage.xaml")).Select(m => m.Value).Single(t => t.Contains($"Content=\"{content}\"", StringComparison.Ordinal));
        var bound = Checked().Match(tag);
        var button = new ToggleButton { DataContext = page };
        button.SetBinding(ToggleButton.IsCheckedProperty, new Binding(bound.Groups[1].Value) { Mode = bound.Groups[2].Success ? BindingMode.OneWay : BindingMode.TwoWay });
        return button;
    }

    private static void Press(ToggleButton button) => ((IToggleProvider)new ToggleButtonAutomationPeer(button).GetPattern(PatternInterface.Toggle)!).Toggle();

    [Fact]
    public void A_switch_turned_over_without_a_click_changes_the_robot() => OnUiThread((transports, page) =>
    {
        var robot = transports.Simulator.Unicycle!;
        var bike = transports.Simulator.Bike;

        var firmware = Button("Open firmware 2.5.0", page);
        Press(firmware);
        Assert.Equal(250, robot.FirmwareVersion);
        Press(firmware);
        Assert.Equal(0, robot.FirmwareVersion);

        var trial = Button("Open firmware on trial", page);
        Press(trial);
        Assert.True(robot.OnTrial);
        Press(trial);
        Assert.False(robot.OnTrial);

        Press(Button("Balance zero 3.5° off", page));
        Assert.Equal(3.5, robot.State.MismatchRoll);
        Press(Button("Gyro offset", page));
        Assert.Equal(80, bike.State.GyroOffset);
        Press(Button("Battery sag", page));
        Assert.Equal(0.12, bike.State.BatterySag);
    });

    [Fact]
    public void No_switch_in_the_app_depends_on_a_click() =>
        Assert.DoesNotContain(Sources.Files("*.xaml").SelectMany(f => Toggle().Matches(File.ReadAllText(f)).Select(m => m.Value)),
            t => t.Contains("Command=", StringComparison.Ordinal) || t.Contains("Mode=OneWay", StringComparison.Ordinal));

    private static void OnUiThread(Action<AppTransportProvider, SimulatorViewModel> test)
    {
        Exception? failure = null;
        var thread = new Thread(() =>
        {
            try
            {
                var transports = new AppTransportProvider(TimeProvider.System, NullLoggerFactory.Instance) { DemoMode = true };
                // Neither the page's texts nor the demo owner has a part in this.
                test(transports, new SimulatorViewModel(transports, null!, (DemoOwner)RuntimeHelpers.GetUninitializedObject(typeof(DemoOwner))));
            }
            catch (Exception ex)
            {
                failure = ex;
            }
        });
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();
        Assert.True(thread.Join(TimeSpan.FromSeconds(60)), "the test hangs");
        if (failure is not null)
        {
            ExceptionDispatchInfo.Capture(failure).Throw();
        }
    }
}
