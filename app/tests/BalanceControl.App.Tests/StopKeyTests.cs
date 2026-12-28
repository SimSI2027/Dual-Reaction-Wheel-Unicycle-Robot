using System.Runtime.ExceptionServices;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using BalanceControl.App.Services;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.App.Tests;

/// <summary>Space and Esc are the emergency stop at all times while connected (owner's decision, docs/development/decisions.md 9).</summary>
public sealed class StopKeyTests
{
    private const string BikeStop = "f:0.00s:0.00";
    private static readonly string[] UnicycleStop = ["79 62 02 0A 0D", "79 64 FF FF 0A 0D"];

    /// <summary>The real key handling and safety core against the simulated robots, on the fake clock.</summary>
    private sealed class World : ITransportProvider, IKeepAwake, IDisposable
    {
        private readonly string _folder = Path.Combine(Path.GetTempPath(), "BalanceControl.App.Tests", Guid.NewGuid().ToString("N"));
        private readonly SimulatedTransport _transport;

        public World()
        {
            _transport = new SimulatedTransport(Time, new SimulatorOptions
            {
                Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.Zero, Unicycle = true,
            });
            var telemetry = new TelemetryMonitor(Time);
            var journal = Journal = new EventJournal(Time);
            Connection = new ConnectionManager(this, telemetry, journal, Time);
            Point = new BalancePointCheck(telemetry, journal);
            Safety = new SafetyController(Connection, telemetry, journal, this, Time, balancePoint: Point);
            Input = new InputService(Safety, new SettingsStore(NullLogger<SettingsStore>.Instance, Path.Combine(_folder, "settings.json")), new GamepadService());
            _transport.Bike.FrameReceived += Frames.Add;
            Robot.FrameReceived += Frames.Add;
        }

        public FakeTimeProvider Time { get; } = new(new DateTimeOffset(2026, 12, 13, 12, 0, 0, TimeSpan.Zero));

        public ConnectionManager Connection { get; }

        public EventJournal Journal { get; }

        public SafetyController Safety { get; }

        public InputService Input { get; }

        public BalancePointCheck Point { get; }

        /// <summary>The window reports released keys, as it does every 25 ms.</summary>
        public void Idle(int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 25)
            {
                Safety.ReportInput(DriveIntent.None);
                Advance(25);
            }
        }

        public List<string> Frames { get; } = [];

        public SimulatedUnicycle Robot => _transport.Unicycle!;

        public IReadOnlyList<IBikeTransport> Current => [_transport];

        public void Set(bool keepAwake)
        {
        }

        public void Advance(int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 5)
            {
                Time.Advance(TimeSpan.FromMilliseconds(5));
            }
        }

        public void Connect(bool unicycle)
        {
            var found = Connection.ScanAsync().GetAwaiter().GetResult();
            Assert.True(Connection.ConnectAsync(found.Single(d => d.Profile.Balance is not null == unicycle)).GetAwaiter().GetResult());
            Advance(1000);
            for (var i = 0; i < 100 && Safety.Status.Gains is GainsState.Waiting or GainsState.Working; i++)
            {
                Advance(100);
            }

            Frames.Clear();
        }

        public void Dispose()
        {
            Input.Dispose();
            Safety.Dispose();
            _transport.Dispose();
            if (Directory.Exists(_folder))
            {
                Directory.Delete(_folder, recursive: true);
            }
        }
    }

    /// <summary>WPF input needs a single-threaded apartment.</summary>
    private static void OnUiThread(Action<World> test)
    {
        Exception? failure = null;
        var thread = new Thread(() =>
        {
            try
            {
                using var world = new World();
                test(world);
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

    [Theory]
    [InlineData(Key.Space)]
    [InlineData(Key.Escape)]
    public void Disarmed_it_stops_a_unicycle_started_with_its_own_button(Key key) => OnUiThread(world =>
    {
        world.Connect(unicycle: true);
        world.Robot.HoldAtZeros();
        world.Robot.PressStartButton();
        world.Robot.Release();
        world.Advance(2000);
        Assert.True(world.Robot.State.Started);
        Assert.Empty(world.Frames);
        Assert.False(world.Safety.IsArmed);

        world.Input.HandleStopKey(key, isRepeat: false, passOn: false);
        world.Advance(1000);
        Assert.Equal(UnicycleStop, world.Frames);
        Assert.False(world.Robot.State.Started);
        Assert.True(world.Safety.Status.StopConfirmed);
    });

    [Theory]
    [InlineData(Key.Space)]
    [InlineData(Key.Escape)]
    public void It_stops_the_bike_disarmed_and_armed(Key key) => OnUiThread(world =>
    {
        world.Connect(unicycle: false);
        world.Input.HandleStopKey(key, isRepeat: false, passOn: false);
        world.Advance(100);
        Assert.Equal([BikeStop], world.Frames);

        Assert.True(world.Safety.Arm(DriveMode.Bench, confirmed: true).Success);
        world.Safety.ReportInput(DriveIntent.None);
        world.Advance(60);
        world.Safety.ReportInput(new DriveIntent(1, 0));
        world.Advance(60);
        Assert.Contains("f:6.00s:0.00", world.Frames);
        Assert.True(world.Input.HandleStopKey(key, isRepeat: false, passOn: true)); // armed: it does nothing else
        world.Advance(100);
        Assert.False(world.Safety.IsArmed);
        Assert.Equal(BikeStop, world.Frames.Last());
    });

    /// <summary>Enter begins the count and nothing else does; Space and Esc end it, whatever is being counted.</summary>
    [Theory]
    [InlineData(Key.Space, 400)]
    [InlineData(Key.Space, 2000)]
    [InlineData(Key.Escape, 2800)]
    [InlineData(Key.Space, 3400)]
    public void They_stop_a_countdown_that_only_enter_began(Key key, int milliseconds) => OnUiThread(world =>
    {
        Assert.True(world.Safety.SetCountdown(true));
        world.Connect(unicycle: true);
        for (var i = 0; i < BalancePointCheck.Needed; i++)
        {
            world.Robot.HoldAtBalancePoint();
            world.Advance(11000);
            Assert.Null(world.Point.Record());
        }

        world.Robot.LayDown();
        world.Advance(6000);
        Assert.True(world.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(world.Safety.SetAutoStart(true));
        var armed = world.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        world.Input.DrivePageActive = true;
        world.Idle(500);
        world.Robot.HoldAtZeros();
        world.Idle(5000);
        Assert.False(world.Safety.Status.CountdownAsked);

        world.Input.PressEnter();
        Assert.True(world.Safety.Status.CountdownAsked);
        world.Robot.LayDown();
        world.Idle(1000);
        world.Robot.HoldAtZeros();
        world.Idle(milliseconds);
        Assert.Empty(world.Frames);
        Assert.True(world.Input.HandleStopKey(key, isRepeat: false, passOn: false));
        Assert.False(world.Safety.Status.CountdownAsked);
        world.Idle(8000);
        Assert.Equal(UnicycleStop, world.Frames);
        Assert.False(world.Robot.State.Started);
        world.Input.PressEnter(); // disarmed: nothing
        world.Idle(5000);
        Assert.Equal(UnicycleStop, world.Frames);
    });

    /// <summary>The bench day setting only adds stops: the keys work as ever, also before its limits can.</summary>
    [Theory]
    [InlineData(Key.Space, 300)]
    [InlineData(Key.Escape, 2600)]
    public void They_stop_a_run_with_the_bench_day_setting_on(Key key, int milliseconds) => OnUiThread(world =>
    {
        Assert.True(world.Safety.SetBenchDay(true));
        world.Connect(unicycle: true);
        for (var i = 0; i < BalancePointCheck.Needed; i++)
        {
            world.Robot.HoldAtBalancePoint();
            world.Advance(11000);
            Assert.Null(world.Point.Record());
        }

        world.Robot.LayDown();
        world.Advance(6000);
        Assert.True(world.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(world.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        world.Robot.HoldAtZeros();
        world.Advance(400);
        Assert.True(world.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        world.Idle(2500);
        world.Safety.RequestStart("test");
        world.Idle(100);
        world.Robot.Release();
        world.Idle(milliseconds);
        Assert.True(world.Safety.Status.IsRunning);
        Assert.True(world.Robot.State.Started);

        Assert.True(world.Input.HandleStopKey(key, isRepeat: false, passOn: false));
        Assert.False(world.Safety.Status.IsRunning);
        world.Advance(800);
        Assert.Equal(UnicycleStop, world.Frames.TakeLast(2));
        Assert.False(world.Robot.State.Started);
        Assert.Equal(StoppedBy.Owner, world.Safety.Status.LastRun!.By);
    });

    [Fact]
    public void Not_connected_the_keys_keep_their_normal_meaning() => OnUiThread(world =>
    {
        Assert.False(world.Input.HandleStopKey(Key.Space, isRepeat: false, passOn: false));
        Assert.False(world.Input.HandleStopKey(Key.Escape, isRepeat: false, passOn: false));
        Assert.Null(world.Safety.Status.Alert);
    });

    [Fact]
    public void A_held_key_stops_once_and_other_keys_never() => OnUiThread(world =>
    {
        world.Connect(unicycle: true);
        Assert.True(world.Input.HandleStopKey(Key.Space, isRepeat: false, passOn: false));
        for (var i = 0; i < 60; i++)
        {
            Assert.True(world.Input.HandleStopKey(Key.Space, isRepeat: true, passOn: false)); // never presses a button either
            world.Advance(30);
        }

        Assert.Equal(UnicycleStop, world.Frames);
        Assert.False(world.Input.HandleStopKey(Key.Enter, isRepeat: false, passOn: false));
        Assert.False(world.Input.HandleStopKey(Key.A, isRepeat: false, passOn: false));
    });

    /// <summary>
    /// Owner, F6 (2026-12-23): the approval sentence has spaces in it, and each one was logged as an emergency stop. Disarmed, with nothing
    /// running, a space typed into a text box is a space. Esc stops as ever, and so does Space anywhere else or as soon as it is armed.
    /// </summary>
    [Fact]
    public void A_space_typed_into_a_text_box_while_disarmed_is_only_a_space() => OnUiThread(world =>
    {
        world.Connect(unicycle: true);
        var before = world.Frames.Count;
        Assert.False(world.Input.HandleStopKey(Key.Space, isRepeat: false, passOn: true, typing: true));
        world.Advance(500);
        Assert.Equal(before, world.Frames.Count); // nothing was sent
        Assert.DoesNotContain(world.Journal.Snapshot(), e => e.Message.StartsWith("Emergency stop", StringComparison.Ordinal));

        world.Input.HandleStopKey(Key.Escape, isRepeat: false, passOn: true, typing: true); // Esc in the same box: a stop
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("Emergency stop (Esc key", StringComparison.Ordinal));
        Assert.True(world.Input.HandleStopKey(Key.Space, isRepeat: false, passOn: false)); // Space on a button: a stop
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("Emergency stop (Space key", StringComparison.Ordinal));
    });

    /// <summary>
    /// The owner, for flight 2 (2026-12-24): "It must stop a run from any window." Windows gives a hot key to one program only, so the key is
    /// looked at as well; here without any hot key, as if another program had taken it.
    /// </summary>
    [Fact]
    public void With_another_window_in_front_space_stops_a_flight_even_without_the_hot_key() => OnUiThread(world =>
    {
        var down = false;
        world.Input.SpaceDown = () => down;
        Assert.True(world.Safety.SetOpenFirmware(true));
        world.Robot.SetFirmware(291);
        world.Advance(1500);
        world.Connect(unicycle: true);
        for (var i = 0; i < BalancePointCheck.Needed; i++)
        {
            world.Robot.HoldAtBalancePoint();
            world.Advance(11000);
            Assert.Null(world.Point.Record());
        }

        world.Robot.LayDown();
        world.Advance(6000);
        down = true;
        world.Input.WatchFlight(active: false); // no flight: a space in another program is none of the app's business
        world.Advance(500);
        Assert.Empty(world.Frames);
        world.Input.WatchFlight(active: false);

        Assert.True(world.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(world.Safety.ApprovePattern(TestPattern.Flight5Day[0], "I approve the flight day for 2026-12-13").Success);
        var begun = world.Safety.BeginFlight(TestPattern.Flight5Day);
        Assert.True(begun.Success, begun.Message);
        world.Input.WatchFlight(active: false); // still held from before: not a new press
        Assert.True(world.Safety.Status.FlightOn);
        down = false;
        world.Input.WatchFlight(active: false);

        // The owner's decision F9: with the robot not armed, a space typed into another program is none of the app's business, flight or not.
        down = true;
        world.Input.WatchFlight(active: false);
        world.Advance(500);
        Assert.True(world.Safety.Status.FlightOn);
        Assert.Empty(world.Frames);
        Assert.DoesNotContain(world.Journal.Snapshot(), e => e.Message.StartsWith("Emergency stop", StringComparison.Ordinal));
        down = false;
        world.Input.WatchFlight(active: false);
        Assert.True(world.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        for (var t = 0; t < 3000; t += 25)
        {
            world.Input.WatchFlight(active: false); // it keeps the dead-man alive
            world.Advance(25);
        }

        Assert.True(world.Safety.IsArmed);
        world.Frames.Clear();
        down = true;
        world.Input.WatchFlight(active: false);
        world.Advance(1000);
        Assert.False(world.Safety.IsArmed);
        Assert.False(world.Safety.Status.FlightOn);
        Assert.Equal(UnicycleStop, world.Frames);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("Emergency stop (Space key", StringComparison.Ordinal));
    });

    /// <summary>Through WPF itself: the focused box must not be ticked, and Esc must still reach a dialog.</summary>
    [Fact]
    public void The_window_hands_the_key_to_the_stop_before_any_control() => OnUiThread(world =>
    {
        var box = new CheckBox();
        var text = new TextBox();
        var window = new Window { Content = new StackPanel { Children = { box, text } } };
        world.Input.Attach(window);
        using var source = new HwndSource(new HwndSourceParameters("stop key test") { Width = 1, Height = 1, WindowStyle = 0 });

        bool Press(UIElement target, Key key)
        {
            var e = new KeyEventArgs(Keyboard.PrimaryDevice, source, 0, key) { RoutedEvent = Keyboard.PreviewKeyDownEvent };
            target.RaiseEvent(e);
            return e.Handled;
        }

        Assert.False(Press(box, Key.Space)); // not connected: an ordinary key

        world.Connect(unicycle: true);
        Assert.True(Press(box, Key.Space));
        world.Advance(1000);
        Assert.Equal(UnicycleStop, world.Frames);

        Assert.False(Press(box, Key.Escape)); // stops, and still closes a dialog
        world.Advance(1000);
        Assert.Equal([.. UnicycleStop, .. UnicycleStop], world.Frames);

        Assert.False(Press(text, Key.Space)); // F6: typed into a text box while disarmed it is a space, and no stop
        world.Advance(1000);
        Assert.Equal(4, world.Frames.Count);

        Assert.False(Press(text, Key.Escape)); // Esc there stops as ever
        world.Advance(1000);
        Assert.Equal(6, world.Frames.Count);
    });

    /// <summary>
    /// The owner's decision F9: on a flight day Enter does nothing on the Drive page, armed or not. (On flight 2 it armed a run by hand, and "Fly the
    /// day" then did nothing.) The same press on any other day begins the countdown: the test above.
    /// </summary>
    [Fact]
    public void On_a_flight_day_enter_does_nothing() => OnUiThread(world =>
    {
        Assert.True(world.Safety.SetCountdown(true));
        Assert.True(world.Safety.SetOpenFirmware(true));
        world.Robot.SetFirmware(291);
        world.Advance(1500);
        world.Connect(unicycle: true);
        for (var i = 0; i < BalancePointCheck.Needed; i++)
        {
            world.Robot.HoldAtBalancePoint();
            world.Advance(11000);
            Assert.Null(world.Point.Record());
        }

        world.Robot.LayDown();
        world.Advance(6000);
        Assert.True(world.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(world.Safety.ApprovePattern(TestPattern.Flight5Day[0], "I approve the flight day for 2026-12-13").Success);
        Assert.True(world.Safety.Status.FlightDay);
        Assert.False(world.Input.EnterDoesNothing); // another page: Enter is Enter
        world.Input.DrivePageActive = true;
        Assert.True(world.Input.EnterDoesNothing); // nor does it click the button with the focus: "Fly the day" is "End the flight" by then
        Assert.Null(world.Input.PressEnterDisarmed());
        Assert.False(world.Safety.Status.IsArmed);

        var armed = world.Safety.Arm(DriveMode.Supervised, confirmed: true);
        Assert.True(armed.Success, armed.Message);
        world.Idle(500);
        world.Robot.HoldAtZeros();
        world.Idle(3000);
        world.Input.PressEnter();
        world.Input.RequestStart("Enter key");
        world.Idle(3000);
        Assert.False(world.Safety.Status.CountdownAsked);
        Assert.False(world.Robot.State.Started);
        Assert.Empty(world.Frames);
        Assert.True(world.Input.HandleStopKey(Key.Space, isRepeat: false, passOn: false)); // and Space stops as ever
        Assert.False(world.Safety.Status.IsArmed);
    });

    /// <summary>Space stops, so everything that Space used to tick must work with Enter.</summary>
    [Fact]
    public void Enter_ticks_boxes() =>
        Assert.Contains("SetAcceptsReturn(toggle, true)", Sources.Read("Views/MainWindow.xaml.cs"), StringComparison.Ordinal);

    [Fact]
    public void Pressing_stop_again_and_again_does_not_hide_that_it_fails() => OnUiThread(world =>
    {
        world.Connect(unicycle: true);
        ((SimulatedTransport)world.Current[0]).FailNextWrites = 1000;
        for (var i = 0; i < 20; i++)
        {
            world.Input.HandleStopKey(Key.Space, isRepeat: false, passOn: false);
            world.Advance(100);
        }

        Assert.Equal("Stop not confirmed", world.Safety.Status.Alert!.Title);
    });
}
