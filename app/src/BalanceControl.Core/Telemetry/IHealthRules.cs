namespace BalanceControl.Core.Telemetry;

/// <summary>
/// Health rules a device profile brings itself (see <see cref="BalanceHealthMonitor"/>, which feeds
/// them and takes care of acknowledging, ordering and logging). Receive only.
/// </summary>
public interface IHealthRules
{
    /// <summary>Shown while there is no open finding.</summary>
    string Headline { get; }

    /// <summary>A new connection. What only a power-off can clear must survive it.</summary>
    void OnLinkReset();

    void OnFast(long now, FastPacket fast);

    void OnBattery(double volts);

    /// <summary>The battery by its calm voltage, before each <see cref="Evaluate"/>; null: not known.</summary>
    void OnBatteryState(BatteryState? state)
    {
    }

    IReadOnlyList<HealthFinding> Evaluate(long now);

    /// <summary>What the connected robot's firmware reported about itself; null until it did.</summary>
    void OnFirmware(Devices.FirmwareInfo? firmware)
    {
    }
}
