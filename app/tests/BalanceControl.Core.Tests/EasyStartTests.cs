using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Core.Tests;

/// <summary>
/// The easy start (owner's order F6, 2026-12-23; docs/firmware/history/F6-LOG.md, part B): with the open firmware 2.2.0 the app's start window is wide,
/// "let go" is said once the robot has the start, a tone leads his hands, and Enter arms again right after a run. The whole Core against the
/// simulated unicycle, as the app wires them.
/// </summary>
public sealed class EasyStartTests
{
    private const double ZeroRoll = 3.0, ZeroPitch = 1.0;
    private const int Open211 = 211, Open220 = 220;

    private sealed class World : IDisposable
    {
        public World(int version)
        {
            Transport = new SimulatedTransport(Time, new SimulatorOptions
            {
                Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.Zero, Unicycle = true,
            });
            Telemetry = new TelemetryMonitor(Time);
            Journal = new EventJournal(Time);
            Connection = new ConnectionManager(new Provider(Transport), Telemetry, Journal, Time);
            Point = new BalancePointCheck(Telemetry);
            Safety = new SafetyController(Connection, Telemetry, Journal, new RecordingKeepAwake(), Time, balancePoint: Point);
            Safety.RunStarted += (_, _) => LetGoSaid++;
            Robot.SetFirmware(version);
            Advance(1500);
            Assert.True(Safety.SetOpenFirmware(true));
            var found = Connection.ScanAsync().GetAwaiter().GetResult();
            Assert.True(Connection.ConnectAsync(found.Single(d => d.Profile is UnicycleProfile)).GetAwaiter().GetResult());
            Advance(1000);
            for (var i = 0; i < 100 && Safety.Status.Gains is GainsState.Waiting or GainsState.Working; i++)
            {
                Advance(100);
            }

            for (var i = 0; i < BalancePointCheck.Needed; i++)
            {
                Robot.HoldAtBalancePoint();
                Advance(10500);
                Assert.Null(Point.Record());
            }

            Assert.True(Safety.SetSupervised(true, confirmed: true).Success);
            Assert.True(Safety.SetRunLimit(TimeSpan.FromSeconds(30)));
            Robot.LayDown();
            Advance(3000);
        }

        public FakeTimeProvider Time { get; } = new(new DateTimeOffset(2026, 12, 23, 12, 0, 0, TimeSpan.Zero));

        public SimulatedTransport Transport { get; }

        public SimulatedUnicycle Robot => Transport.Unicycle!;

        public TelemetryMonitor Telemetry { get; }

        public EventJournal Journal { get; }

        public ConnectionManager Connection { get; }

        public BalancePointCheck Point { get; }

        public SafetyController Safety { get; }

        public int LetGoSaid { get; private set; }

        public void Advance(int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 5)
            {
                Time.Advance(TimeSpan.FromMilliseconds(5));
            }
        }

        /// <summary>The Drive page is in front and no key is held, for so long.</summary>
        public void Wait(int milliseconds)
        {
            for (var t = 0; t < milliseconds; t += 5)
            {
                if (t % 25 == 0)
                {
                    Safety.ReportInput(DriveIntent.None);
                }

                Time.Advance(TimeSpan.FromMilliseconds(5));
            }
        }

        /// <summary>Armed with the robot lying, the start by itself on: as he does it at the PC before he walks to the robot.</summary>
        public void ArmLying()
        {
            Robot.LayDown();
            Wait(1500);
            var armed = Safety.Arm(DriveMode.Supervised, confirmed: true);
            Assert.True(armed.Success, armed.Message);
            Assert.True(Safety.SetAutoStart(true));
            Wait(1500);
        }

        /// <summary>The link is closed and made again: a new link session.</summary>
        public void Reconnect()
        {
            Connection.DisconnectAsync("test").GetAwaiter().GetResult();
            Advance(500);
            var found = Connection.ScanAsync().GetAwaiter().GetResult();
            Assert.True(Connection.ConnectAsync(found.Single(d => d.Profile is UnicycleProfile)).GetAwaiter().GetResult());
            Advance(2000);
        }

        public void Dispose()
        {
            Safety.Dispose();
            Transport.Dispose();
        }

        private sealed class Provider(IBikeTransport transport) : ITransportProvider
        {
            public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
        }
    }

    // ---- the window ----

    [Fact]
    public void Firmware_220_reports_the_wide_start_and_211_does_not()
    {
        using var wide = new World(Open220);
        Assert.True(wide.Safety.Status.Firmware!.WideStart);
        Assert.True(wide.Safety.Status.WideStart);
        using var old = new World(Open211);
        Assert.False(old.Safety.Status.Firmware!.WideStart);
        Assert.False(old.Safety.Status.WideStart);
    }

    [Fact]
    public void Wide_start_is_off_with_the_open_firmware_support_off()
    {
        using var world = new World(Open220);
        Assert.True(world.Safety.SetOpenFirmware(false));
        world.Wait(500);
        Assert.False(world.Safety.Status.WideStart);
    }

    [Theory]
    [InlineData(3.4, 0.0)]
    [InlineData(-3.4, 0.0)]
    [InlineData(0.0, 4.4)]
    [InlineData(0.0, -4.4)]
    [InlineData(3.0, 4.0)]
    public void Held_roughly_upright_it_is_started_by_itself_within_a_second(double sideways, double frontToBack)
    {
        using var world = new World(Open220);
        world.ArmLying();
        world.Robot.Hold(ZeroRoll + sideways, ZeroPitch + frontToBack);
        world.Wait(1000);
        Assert.True(world.Safety.Status.IsRunning, world.Safety.Status.StartGate);
        Assert.True(world.Robot.State.Started);
    }

    [Theory]
    [InlineData(3.7, 0.0)]
    [InlineData(0.0, 4.7)]
    public void Outside_the_wide_window_nothing_is_sent_and_the_gate_says_both_angles(double sideways, double frontToBack)
    {
        using var world = new World(Open220);
        world.ArmLying();
        var sent = world.Robot.ReceivedFrames.Count;
        world.Robot.Hold(ZeroRoll + sideways, ZeroPitch + frontToBack);
        world.Wait(3000);
        Assert.False(world.Safety.Status.IsRunning);
        Assert.Equal(sent, world.Robot.ReceivedFrames.Count);
        Assert.Contains("3.5° sideways and 4.5° front to back", world.Safety.Status.StartGate, StringComparison.Ordinal);
    }

    [Fact]
    public void An_older_firmware_keeps_the_narrow_window()
    {
        using var world = new World(Open211);
        world.ArmLying();
        world.Robot.Hold(ZeroRoll + 3.0, ZeroPitch);
        world.Wait(3000);
        Assert.False(world.Safety.Status.IsRunning);
        Assert.Contains("within 2°", world.Safety.Status.StartGate, StringComparison.Ordinal);
    }

    [Fact]
    public void The_start_by_itself_still_wants_to_see_it_lying_first()
    {
        using var world = new World(Open220);
        world.Robot.HoldAtZeros();
        world.Wait(1500);
        Assert.True(world.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        Assert.True(world.Safety.SetAutoStart(true));
        world.Wait(3000);
        Assert.False(world.Safety.Status.IsRunning);
        Assert.Contains("Lay it down first", world.Safety.Status.StartGate, StringComparison.Ordinal);
    }

    // ---- "let go" ----

    [Fact]
    public void Let_go_is_said_once_the_robot_is_seen_to_have_taken_the_start_not_when_the_frame_goes_out()
    {
        using var world = new World(Open220);
        world.ArmLying();
        world.Robot.Hold(ZeroRoll + 2.0, ZeroPitch + 2.0);
        for (var i = 0; i < 400 && !world.Safety.Status.IsRunning; i++)
        {
            world.Wait(5);
        }

        Assert.True(world.Safety.Status.IsRunning);
        Assert.Equal(0, world.LetGoSaid); // the frame is out; nothing shows yet that the robot has it
        world.Wait(1500);
        Assert.Equal(1, world.LetGoSaid);
    }

    [Fact]
    public void With_an_older_firmware_let_go_is_said_with_the_frame_as_before()
    {
        using var world = new World(Open211);
        world.ArmLying();
        world.Robot.HoldAtZeros();
        for (var i = 0; i < 800 && !world.Safety.Status.IsRunning; i++)
        {
            world.Wait(5);
        }

        Assert.True(world.Safety.Status.IsRunning, world.Safety.Status.StartGate);
        world.Wait(10);
        Assert.Equal(1, world.LetGoSaid);
    }

    // ---- the tone ----

    [Theory]
    [InlineData(0.0, 0.0, 7)]
    [InlineData(3.5, 4.5, 7)]
    [InlineData(3.6, 0.0, 6)]
    [InlineData(0.0, 9.0, 4)]
    [InlineData(10.5, 0.0, 2)]
    [InlineData(14.0, 0.0, 0)]
    public void The_tone_rises_as_it_gets_nearer(double sideways, double frontToBack, int step)
    {
        var rules = UnicycleProfile.Instance.Balance;
        Assert.Equal(step, StartTone.Step(sideways, frontToBack, rules));
        Assert.Equal(step, StartTone.Step(-sideways, -frontToBack, rules));
    }

    [Fact]
    public void Far_off_there_is_no_tone_and_every_step_is_higher_and_sooner_than_the_one_before()
    {
        var rules = UnicycleProfile.Instance.Balance;
        Assert.Null(StartTone.Step(14.1, 0.0, rules));
        Assert.Null(StartTone.Step(0.0, 80.0, rules));
        for (var step = 1; step <= StartTone.Inside; step++)
        {
            Assert.True(StartTone.Hertz(step) > StartTone.Hertz(step - 1));
            Assert.True(StartTone.Every(step) < StartTone.Every(step - 1));
        }
    }

    [Fact]
    public void The_status_carries_the_tone_only_while_armed_for_a_start_by_itself_and_upright_in_his_hands()
    {
        using var world = new World(Open220);
        world.Robot.Hold(ZeroRoll + 8.0, ZeroPitch);
        world.Wait(1000);
        Assert.Null(world.Safety.Status.StartTone); // not armed
        world.ArmLying();
        Assert.Null(world.Safety.Status.StartTone); // lying
        world.Robot.Hold(ZeroRoll + 8.0, ZeroPitch);
        world.Wait(600);
        var far = world.Safety.Status.StartTone;
        Assert.NotNull(far);
        world.Robot.Hold(ZeroRoll + 5.0, ZeroPitch);
        world.Wait(600);
        Assert.True(world.Safety.Status.StartTone > far);
        world.Safety.Disarm();
        world.Wait(600);
        Assert.Null(world.Safety.Status.StartTone);
    }

    // ---- run again with Enter ----

    private static void RunAndStop(World world)
    {
        world.ArmLying();
        world.Robot.HoldAtZeros();
        world.Wait(1000);
        Assert.True(world.Safety.Status.IsRunning, world.Safety.Status.StartGate);
        world.Robot.Release();
        world.Wait(2000);
        world.Safety.EmergencyStop("Space key");
        world.Wait(1000);
        Assert.False(world.Safety.Status.IsArmed);
        world.Robot.LayDown();
        world.Wait(8000); // the app reads the robot's state after a run: about 5 s lying
    }

    [Fact]
    public void Arming_again_makes_every_readiness_check_and_waits_for_the_reading_after_the_run()
    {
        using var world = new World(Open220);
        Assert.True(world.Safety.SetRunAgain(true));
        world.ArmLying();
        world.Robot.HoldAtZeros();
        world.Wait(1000);
        Assert.True(world.Safety.Status.IsRunning, world.Safety.Status.StartGate);
        world.Safety.EmergencyStop("Space key");
        world.Wait(300);
        world.Robot.LayDown();
        world.Wait(300);
        var early = world.Safety.ArmAgain("Enter key"); // the app is still reading the robot's state after the run
        Assert.False(early.Success);
        Assert.False(world.Safety.Status.IsArmed);
        var later = early;
        for (var i = 0; i < 60 && !later.Success; i++)
        {
            world.Wait(500);
            later = world.Safety.ArmAgain("Enter key");
        }

        Assert.True(later.Success, later.Message);
    }

    [Fact]
    public void Run_again_is_off_until_the_owner_turns_it_on()
    {
        using var world = new World(Open220);
        RunAndStop(world);
        Assert.False(world.Safety.Status.RunAgainOn);
        Assert.False(world.Safety.Status.CanArmAgain);
        var refused = world.Safety.ArmAgain("Enter key");
        Assert.False(refused.Success);
        Assert.Contains("off", refused.Message, StringComparison.Ordinal);
        Assert.False(world.Safety.Status.IsArmed);
    }

    [Fact]
    public void Before_any_run_there_is_nothing_to_arm_again()
    {
        using var world = new World(Open220);
        Assert.True(world.Safety.SetRunAgain(true));
        Assert.False(world.Safety.Status.CanArmAgain);
        Assert.False(world.Safety.ArmAgain("Enter key").Success);
        Assert.False(world.Safety.Status.IsArmed);
    }

    [Fact]
    public void Right_after_a_run_Enter_arms_again_and_the_next_start_by_itself_follows()
    {
        using var world = new World(Open220);
        Assert.True(world.Safety.SetRunAgain(true));
        RunAndStop(world);
        Assert.True(world.Safety.Status.CanArmAgain);
        var again = world.Safety.ArmAgain("Enter key");
        Assert.True(again.Success, again.Message);
        Assert.True(world.Safety.Status.IsArmed);
        Assert.Contains(world.Journal.Snapshot(), e => e.Message.StartsWith("Armed again (Enter key)", StringComparison.Ordinal));
        Assert.True(world.Safety.Status.AutoStart); // it stays on for the connection
        world.Wait(1000); // seen lying since this arming
        world.Robot.Hold(ZeroRoll + 1.0, ZeroPitch - 2.0);
        world.Wait(1000);
        Assert.True(world.Safety.Status.IsRunning, world.Safety.Status.StartGate);
    }

    [Fact]
    public void Three_minutes_after_the_run_it_takes_the_checklist_again()
    {
        using var world = new World(Open220);
        Assert.True(world.Safety.SetRunAgain(true));
        RunAndStop(world);
        world.Wait((int)SafetyController.AgainWithin.TotalMilliseconds);
        Assert.False(world.Safety.Status.CanArmAgain);
        var late = world.Safety.ArmAgain("Enter key");
        Assert.False(late.Success);
        Assert.Contains("three minutes", late.Message, StringComparison.Ordinal);
        Assert.False(world.Safety.Status.IsArmed);
    }

    [Fact]
    public void Armed_it_cannot_be_armed_again_and_the_setting_cannot_be_changed()
    {
        using var world = new World(Open220);
        Assert.True(world.Safety.SetRunAgain(true));
        RunAndStop(world);
        Assert.True(world.Safety.ArmAgain("Enter key").Success);
        Assert.False(world.Safety.ArmAgain("Enter key").Success);
        Assert.False(world.Safety.SetRunAgain(false));
        Assert.True(world.Safety.Status.RunAgainOn);
    }

    [Fact]
    public void A_new_connection_takes_the_checklist_again()
    {
        using var world = new World(Open220);
        Assert.True(world.Safety.SetRunAgain(true));
        RunAndStop(world);
        world.Reconnect();
        Assert.False(world.Safety.Status.CanArmAgain);
        Assert.False(world.Safety.ArmAgain("Enter key").Success);
    }
}
