using System.Globalization;
using System.Windows.Threading;
using BalanceControl.App.Services;
using BalanceControl.Simulator;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

/// <summary>Demo mode only: the inside view of the simulated robots, and failure injection.</summary>
public sealed partial class SimulatorViewModel : ObservableObject
{
    private readonly AppTransportProvider _transports;
    private readonly DispatcherTimer _timer;

    private readonly DemoOwner _owner;

    public SimulatorViewModel(AppTransportProvider transports, LiveStatus live, DemoOwner owner)
    {
        _transports = transports;
        _owner = owner;
        OwnerMode = owner.Mode;
        Live = live;
        _timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(100) };
        _timer.Tick += (_, _) => Refresh();
    }

    public LiveStatus Live { get; }

    [ObservableProperty] public partial string PostureText { get; set; } = "—";

    [ObservableProperty] public partial string RearText { get; set; } = "—";

    [ObservableProperty] public partial string ServoText { get; set; } = "—";

    [ObservableProperty] public partial string LastFrameText { get; set; } = "—";

    [ObservableProperty] public partial string BatteryText { get; set; } = "—";

    [ObservableProperty] public partial string FaultText { get; set; } = "None";

    [ObservableProperty] public partial bool InRange { get; set; } = true;

    [ObservableProperty] public partial string PowerText { get; set; } = "On";

    [ObservableProperty] public partial bool Powered { get; set; } = true;

    [ObservableProperty] public partial bool Held { get; set; }

    [ObservableProperty] public partial bool Dropped { get; set; }

    [ObservableProperty] public partial bool Paused { get; set; }

    [ObservableProperty] public partial bool Garbling { get; set; }

    [ObservableProperty] public partial bool GyroOffsetOn { get; set; }

    [ObservableProperty] public partial bool BatterySagOn { get; set; }

    [ObservableProperty] public partial string RangeAction { get; set; } = "Move out of range";

    /// <summary>What the simulated owner does while the start guide runs.</summary>
    [ObservableProperty] public partial DemoOwnerMode OwnerMode { get; set; }

    partial void OnOwnerModeChanged(DemoOwnerMode value) => _owner.Mode = value;

    private SimulatedBike Bike => _transports.Simulator.Bike;

    // ---- the unicycle ----

    private SimulatedUnicycle Uni => _transports.Simulator.Unicycle!;

    [ObservableProperty] public partial string UniPosture { get; set; } = "—";

    [ObservableProperty] public partial string UniWheels { get; set; } = "—";

    [ObservableProperty] public partial string UniFirmware { get; set; } = "—";

    [ObservableProperty] public partial string UniBattery { get; set; } = "—";

    [ObservableProperty] public partial string UniLastFrame { get; set; } = "—";

    [ObservableProperty] public partial bool UniPowered { get; set; } = true;

    [ObservableProperty] public partial bool UniHeld { get; set; }

    [ObservableProperty] public partial bool UniZeroOff { get; set; }

    [RelayCommand] private void UniPowerOff() => Uni.PowerOff();

    [RelayCommand] private void UniPowerOn() => Uni.PowerOn();

    [RelayCommand] private void UniLayDown() => Uni.LayDown();

    [RelayCommand] private void UniHoldBalance() => Uni.HoldAtBalancePoint();

    [RelayCommand] private void UniHoldZeros() => Uni.HoldAtZeros();

    [RelayCommand] private void UniLetGo() => Uni.Release();

    [RelayCommand] private void UniStartButton() => Uni.PressStartButton();

    [RelayCommand] private void UniTipOver() => Uni.TipOver();

    [RelayCommand] private void UniZero() => Uni.SetMismatch(Uni.State.MismatchRoll == 0 ? 3.5 : 0, 0);

    /// <summary>The open firmware 2.0.0 on the simulated board, or the stock program again. It restarts.</summary>
    [RelayCommand] private void UniTrial() => Uni.SetFirmware(202, trial: !Uni.OnTrial);

    [ObservableProperty] public partial bool UniOnTrial { get; set; }

    [RelayCommand] private void UniOpenFirmware() => Uni.SetFirmware(Uni.FirmwareVersion == 0 ? 202 : 0);

    [ObservableProperty] public partial bool UniOpen { get; set; }

    [RelayCommand] private void UniLowBattery() => Uni.SetBattery(22.8);

    [RelayCommand] private void UniCharge() => Uni.SetBattery(24.9);

    [RelayCommand] private void UniDrop() => Uni.DropConnection(TimeSpan.FromSeconds(4));

    [RelayCommand] private void UniPause() => Uni.PauseTelemetry(TimeSpan.FromSeconds(2));

    [RelayCommand] private void UniGarble() => Uni.GarbleTelemetry(TimeSpan.FromSeconds(2));

    private void RefreshUnicycle()
    {
        var culture = CultureInfo.CurrentCulture;
        var s = Uni.State;
        UniPosture = string.Create(culture, $"{s.Posture switch
        {
            UnicyclePosture.Lying => "Lying down",
            UnicyclePosture.Held => "Held",
            UnicyclePosture.Free => "Standing free",
            _ => "Falling",
        }}, {s.Roll:0.0}° and {s.Pitch:0.0}°");
        UniWheels = string.Create(culture, $"Reaction wheels {s.FlywheelA:0} and {s.FlywheelB:0}, drive {s.Drive:0}");
        UniFirmware = !s.Powered ? "Switched off"
            : s.ParserLocked ? "Parser locked"
            : string.Create(culture, $"{(s.Started ? "Balancing" : "Motors off")}, stick {(s.StickAngle == 510 ? "released" : $"{s.StickAngle}°")}{(s.ZeroMoved ? ", zero moved" : string.Empty)}");
        UniBattery = string.Create(culture, $"{s.Volts:0.00} V");
        UniLastFrame = s.LastFrame is null ? "Nothing received" : string.Create(culture, $"{s.LastFrame}, {s.SinceLastFrame?.TotalSeconds:0.0} s ago");
        UniPowered = s.Powered;
        UniHeld = s.Posture == UnicyclePosture.Held;
        UniZeroOff = s.MismatchRoll != 0;
        UniOpen = Uni.FirmwareVersion > 0;
        UniOnTrial = Uni.OnTrial;
    }

    public void SetVisible(bool visible)
    {
        if (visible)
        {
            Refresh();
            _timer.Start();
        }
        else
        {
            _timer.Stop();
        }
    }

    [RelayCommand] private void DropConnection() => Bike.DropConnection(TimeSpan.FromSeconds(4));

    [RelayCommand] private void PauseTelemetry() => Bike.PauseTelemetry(TimeSpan.FromSeconds(2));

    [RelayCommand] private void GarbleTelemetry() => Bike.GarbleTelemetry(TimeSpan.FromSeconds(2));

    [RelayCommand] private void LowBattery() => Bike.SetBattery(3.55);

    [RelayCommand] private void ChargeBattery() => Bike.SetBattery(4.05);

    [RelayCommand] private void ChangePid() => Bike.ChangePid("bpx", 380.0);

    [RelayCommand] private void TipOver() => Bike.TipOver();

    [RelayCommand] private void StandUp() => Bike.StandUp();

    [RelayCommand] private void LayOnSide() => Bike.LayOnSide();

    [RelayCommand] private void PowerOff() => Bike.PowerOff();

    [RelayCommand] private void PowerOn() => Bike.PowerOn();

    [RelayCommand] private void HoldUpright() => Bike.HoldUpright();

    [RelayCommand] private void LetGo() => Bike.Release();

    [RelayCommand] private void WheelRunaway() => Bike.StartWheelRunaway();

    [RelayCommand] private void RestartBoard() => Bike.RestartBoard();

    [RelayCommand] private void GyroOffset() => Bike.SetGyroOffset(Bike.State.GyroOffset == 0 ? 80 : 0);

    [RelayCommand] private void BatterySag() => Bike.SetBatterySag(Bike.State.BatterySag == 0 ? 0.12 : 0);

    [RelayCommand] private void FailWrites() => _transports.Simulator.FailNextWrites = 3;

    [RelayCommand]
    private void ToggleRange()
    {
        Bike.SetInRange(!Bike.InRange);
        Refresh();
    }

    private void Refresh()
    {
        RefreshUnicycle();
        var culture = CultureInfo.CurrentCulture;
        var s = Bike.State;
        PostureText = s.Held ? string.Create(culture, $"Held upright, roll {s.Roll:0.0}°") : s.Posture switch
        {
            SimulatedPosture.OnSide => string.Create(culture, $"On its side, roll {s.Roll:0.0}°"),
            SimulatedPosture.Balancing => string.Create(culture, $"Balancing, roll {s.Roll:0.0}°"),
            _ => string.Create(culture, $"Moving, roll {s.Roll:0.0}°"),
        };
        RearText = s.RearTurning
            ? string.Create(culture, $"Turning, duty {s.RearDuty:P0}")
            : s.RearDuty > 0 ? string.Create(culture, $"Hissing, duty {s.RearDuty:P0} (too low to turn)") : "Still";
        ServoText = string.Create(culture, $"{s.ServoPulseMs:0.000} ms pulse");
        LastFrameText = s.LastFrame is null
            ? "Nothing received"
            : string.Create(culture, $"{s.LastFrame}, {s.SinceLastFrame?.TotalSeconds:0.0} s ago");
        BatteryText = string.Create(culture, $"{s.Battery:0.00} V per cell");
        var faults = new List<string>();
        if (s.TelemetryPaused)
        {
            faults.Add("telemetry paused");
        }

        if (s.Garbling)
        {
            faults.Add("garbling telemetry");
        }

        if (s.WheelRunaway)
        {
            faults.Add("reaction wheel running away");
        }

        if (s.GyroOffset != 0)
        {
            faults.Add(string.Create(culture, $"gyro offset {s.GyroOffset}"));
        }

        if (s.BatterySag > 0)
        {
            faults.Add(string.Create(culture, $"battery sag {s.BatterySag:0.00} V"));
        }

        if (!s.InRange)
        {
            faults.Add("out of range");
        }

        if (_transports.Simulator.FailNextWrites > 0)
        {
            faults.Add(string.Create(culture, $"next {_transports.Simulator.FailNextWrites} writes fail"));
        }

        FaultText = faults.Count == 0 ? "None" : string.Join(", ", faults);
        InRange = s.InRange;
        Powered = s.Powered;
        Held = s.Held;
        PowerText = !s.Powered ? "Switched off" : s.Booting ? "Starting (no telemetry yet)" : s.WoundUp ? "On, controller wound up" : "On";
        Dropped = !s.InRange && s.Powered;
        Paused = s.TelemetryPaused;
        Garbling = s.Garbling;
        GyroOffsetOn = s.GyroOffset != 0;
        BatterySagOn = s.BatterySag > 0;
        RangeAction = Bike.Options.BikeInRange ? "Move out of range" : "Move back in range";
    }
}
