using System.Text;
using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.Ble.Tests;

/// <summary>The Bluetooth LE transport and link, against fakes of the WinRT stack (no radio is used).</summary>
public sealed class BleTransportTests
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private const ulong BikeAddress = 0x0A1B2C3D4E5F;

    private static (BleBikeTransport Transport, FakeAdvertisements Ads, FakePeripherals Peripherals, FakeTimeProvider Time) Create(
        FakePeripheral? peripheral = null, TransportAvailability availability = TransportAvailability.Ready)
    {
        var time = new FakeTimeProvider();
        var ads = new FakeAdvertisements();
        var peripherals = new FakePeripherals(peripheral);
        return (new BleBikeTransport(new FakeRadio(availability), ads, peripherals, time), ads, peripherals, time);
    }

    private static DiscoveredBike Bike() => new("@1B2C3D4E5F", BikeAddress, -60, false, BalanceBikeProfile.Instance);

    [Fact]
    public async Task Scan_reports_only_devices_a_profile_matches()
    {
        var (transport, ads, _, time) = Create();
        var reported = new List<DiscoveredBike>();
        var scan = transport.ScanAsync(TimeSpan.FromSeconds(8), reported.Add, Ct);
        Assert.True(ads.Running);
        ads.Emit(0x111111111111, "Headphones", -40);
        ads.Emit(0x222222222222, null, -70);
        ads.Emit(BikeAddress, "@1B2C3D4E5F", -61);
        time.Advance(TimeSpan.FromSeconds(2));
        var found = await scan;
        var bike = Assert.Single(found);
        Assert.Equal("@1B2C3D4E5F", bike.Name);
        Assert.Same(BalanceBikeProfile.Instance, bike.Profile);
        Assert.False(bike.IsSimulated);
        Assert.NotEmpty(reported);
        Assert.False(ads.Running);
    }

    [Fact]
    public async Task A_name_from_a_later_scan_response_is_merged()
    {
        var (transport, ads, _, time) = Create();
        var scan = transport.ScanAsync(TimeSpan.FromSeconds(8), null, Ct);
        ads.Emit(BikeAddress, null, -65);
        ads.Emit(BikeAddress, "@1B2C3D4E5F", -63);
        ads.Emit(BikeAddress, string.Empty, -59);
        time.Advance(TimeSpan.FromSeconds(2));
        var bike = Assert.Single(await scan);
        Assert.Equal("@1B2C3D4E5F", bike.Name);
        Assert.Equal(-59, bike.Rssi);
    }

    [Fact]
    public async Task A_device_advertising_the_service_is_found_without_a_name()
    {
        var (transport, ads, _, time) = Create();
        var scan = transport.ScanAsync(TimeSpan.FromSeconds(8), null, Ct);
        ads.Emit(BikeAddress, null, -65, BikeGatt.Service);
        time.Advance(TimeSpan.FromSeconds(2));
        Assert.Single(await scan);
    }

    [Fact]
    public async Task Scan_ends_early_after_the_first_find_or_at_the_deadline()
    {
        var (transport, ads, _, time) = Create();
        var scan = transport.ScanAsync(TimeSpan.FromSeconds(8), null, Ct);
        ads.Emit(BikeAddress, "@1B2C3D4E5F", -61);
        time.Advance(BleBikeTransport.SettleAfterFirst - TimeSpan.FromMilliseconds(100));
        Assert.False(scan.IsCompleted);
        time.Advance(TimeSpan.FromMilliseconds(200));
        await scan;

        var empty = transport.ScanAsync(TimeSpan.FromSeconds(8), null, Ct);
        time.Advance(TimeSpan.FromSeconds(7.9));
        Assert.False(empty.IsCompleted);
        time.Advance(TimeSpan.FromSeconds(0.2));
        Assert.Empty(await empty);
        Assert.False(ads.Running);
    }

    [Fact]
    public async Task Availability_comes_from_the_radio()
    {
        var (transport, _, _, _) = Create(availability: TransportAvailability.RadioOff);
        Assert.Equal(TransportAvailability.RadioOff, await transport.CheckAvailabilityAsync(Ct));
    }

    [Fact]
    public async Task Connect_checks_the_layout_and_subscribes_to_telemetry()
    {
        var peripheral = new FakePeripheral();
        var (transport, _, peripherals, _) = Create(peripheral);
        await using var link = await transport.ConnectAsync(Bike(), Ct);
        Assert.Equal([BikeAddress], peripherals.Opened);
        Assert.True(peripheral.Telemetry!.Subscribed);
        Assert.True(link.IsConnected);
        Assert.Equal(247, link.Mtu);
        Assert.Empty(peripheral.Command!.Writes); // connecting sends nothing
        Assert.False(peripheral.Command.WithoutResponse); // the bike: with response, as ever
    }

    [Theory]
    [InlineData(false, GattProperties.Write, GattProperties.Notify)]
    [InlineData(true, GattProperties.WriteWithoutResponse, GattProperties.Notify)]
    [InlineData(true, GattProperties.Write, GattProperties.Read)]
    public async Task Connect_refuses_a_wrong_layout_and_closes_the_device(bool hasCommand, GattProperties command, GattProperties telemetry)
    {
        var peripheral = new FakePeripheral(telemetry, command, hasCommand);
        var (transport, _, _, _) = Create(peripheral);
        await Assert.ThrowsAsync<LinkException>(() => transport.ConnectAsync(Bike(), Ct));
        Assert.True(peripheral.Disposed);
    }

    [Fact]
    public async Task Connect_fails_when_windows_cannot_find_the_device()
    {
        var (transport, _, _, _) = Create(peripheral: null);
        await Assert.ThrowsAsync<LinkException>(() => transport.ConnectAsync(Bike(), Ct));
    }

    [Fact]
    public async Task Notifications_become_packets()
    {
        var peripheral = new FakePeripheral();
        var (transport, _, _, _) = Create(peripheral);
        await using var link = await transport.ConnectAsync(Bike(), Ct);
        var packets = new List<byte[]>();
        link.PacketReceived += (_, e) => packets.Add(e.Data.ToArray());
        peripheral.Telemetry!.Notify("bat3.790"u8.ToArray());
        Assert.Equal("bat3.790", Encoding.ASCII.GetString(Assert.Single(packets)));
    }

    [Fact]
    public async Task Frames_go_to_the_command_characteristic_only_with_their_exact_bytes()
    {
        var peripheral = new FakePeripheral();
        var (transport, _, _, _) = Create(peripheral);
        await using var link = await transport.ConnectAsync(Bike(), Ct);
        var frame = FrameEncoder.Encode(BalanceBikeProfile.Instance, DriveCommand.Create(-600, 300, BalanceBikeProfile.Instance.Caps));
        await link.WriteFrameAsync(frame, Ct);
        Assert.Equal("f:-6.00s:3.00", Encoding.ASCII.GetString(Assert.Single(peripheral.Command!.Writes)));
        Assert.Empty(peripheral.Telemetry!.Writes);
    }

    [Theory]
    [InlineData(GattWriteStatus.Unreachable)]
    [InlineData(GattWriteStatus.ProtocolError)]
    [InlineData(GattWriteStatus.AccessDenied)]
    public async Task An_unacknowledged_write_throws(GattWriteStatus status)
    {
        var peripheral = new FakePeripheral();
        var (transport, _, _, _) = Create(peripheral);
        await using var link = await transport.ConnectAsync(Bike(), Ct);
        peripheral.Command!.NextStatus = status;
        var stop = FrameEncoder.Encode(BalanceBikeProfile.Instance, DriveCommand.Stop);
        await Assert.ThrowsAsync<LinkException>(() => link.WriteFrameAsync(stop, Ct));
    }

    [Fact]
    public async Task A_drop_is_reported_once_and_writes_then_fail()
    {
        var peripheral = new FakePeripheral();
        var (transport, _, _, _) = Create(peripheral);
        var link = await transport.ConnectAsync(Bike(), Ct);
        var lost = 0;
        link.ConnectionLost += (_, _) => lost++;
        peripheral.Drop();
        peripheral.Drop();
        Assert.Equal(1, lost);
        Assert.False(link.IsConnected);
        var stop = FrameEncoder.Encode(BalanceBikeProfile.Instance, DriveCommand.Stop);
        await Assert.ThrowsAsync<LinkException>(() => link.WriteFrameAsync(stop, Ct));
        await link.DisposeAsync();
        Assert.True(peripheral.Disposed);
    }

    [Fact]
    public async Task Disposing_does_not_report_a_drop()
    {
        var peripheral = new FakePeripheral();
        var (transport, _, _, _) = Create(peripheral);
        var link = await transport.ConnectAsync(Bike(), Ct);
        var lost = 0;
        link.ConnectionLost += (_, _) => lost++;
        await link.DisposeAsync();
        peripheral.Drop();
        Assert.Equal(0, lost);
    }

    [Fact]
    public async Task The_safety_controller_drives_the_ble_link_end_to_end()
    {
        var peripheral = new FakePeripheral();
        var (transport, ads, _, time) = Create(peripheral);
        var telemetry = new TelemetryMonitor(time);
        var journal = new EventJournal(time);
        var connection = new ConnectionManager(new Provider(transport), telemetry, journal, time);
        using var safety = new SafetyController(connection, telemetry, journal, new NoKeepAwake(), time);

        var scan = connection.ScanAsync(Ct);
        ads.Emit(BikeAddress, "@1B2C3D4E5F", -61);
        time.Advance(TimeSpan.FromSeconds(2));
        var bike = Assert.Single(await scan);
        Assert.True(await connection.ConnectAsync(bike, Ct));

        // One second of side-lying telemetry with PID values and battery, as the bike sends it.
        string[] slow = ["bpx375.0", "bix0.000", "bdx-2.20", "spx65.00", "six0.050", "sdx0.000", "bat3.790"];
        for (var i = 0; i < 25; i++)
        {
            peripheral.Telemetry!.Notify("dx\u0000-1780000090000"u8.ToArray());
            if (i < slow.Length)
            {
                peripheral.Telemetry.Notify(Encoding.ASCII.GetBytes(slow[i]));
            }

            time.Advance(TimeSpan.FromMilliseconds(40));
        }

        Assert.Empty(peripheral.Command!.Writes);
        Assert.True(safety.Arm(DriveMode.Bench, confirmed: true).Success);
        safety.ReportInput(DriveIntent.None);
        time.Advance(TimeSpan.FromMilliseconds(60));
        safety.ReportInput(new DriveIntent(1, 0));
        peripheral.Telemetry!.Notify("dx\u0000-1780000090000"u8.ToArray());
        time.Advance(TimeSpan.FromMilliseconds(60));
        safety.EmergencyStop("test");
        peripheral.Telemetry.Notify("dx\u0000-1780000090000"u8.ToArray());
        time.Advance(TimeSpan.FromMilliseconds(60));

        var texts = peripheral.Command.Writes.Select(w => Encoding.ASCII.GetString(w)).ToList();
        Assert.Equal(["f:0.00s:0.00", "f:6.00s:0.00", "f:0.00s:0.00"], texts);
        Assert.Empty(peripheral.Telemetry.Writes);
    }

    private sealed class Provider(IBikeTransport transport) : ITransportProvider
    {
        public IReadOnlyList<IBikeTransport> Current { get; } = [transport];
    }

    [Fact]
    public async Task The_unicycle_shares_one_characteristic_for_status_and_commands()
    {
        var peripheral = new FakeUnicyclePeripheral();
        var transport = new BleBikeTransport(
            new FakeRadio(TransportAvailability.Ready), new FakeAdvertisements(), new UnicyclePeripherals(peripheral), new FakeTimeProvider());
        var robot = new DiscoveredBike("JDY-31-SPP", 0x0B1B2C3D4E5F, -60, false, UnicycleProfile.Instance);
        await using var link = await transport.ConnectAsync(robot, Ct);
        Assert.True(peripheral.Reader!.Subscribed);
        Assert.False(peripheral.Reader.ForWriting);
        Assert.Empty(peripheral.Writer!.Writes); // connecting sends nothing
        Assert.True(peripheral.Writer.WithoutResponse); // flight 1: a write the module does not answer would hold back every later one, a stop included

        await link.WriteFrameAsync(FrameEncoder.Encode(UnicycleProfile.Instance, DriveCommand.Stop), Ct);
        await link.WriteFrameAsync(FrameEncoder.Encode(UnicycleProfile.Instance, DriveCommand.Neutral), Ct);
        Assert.Equal(["7962020A0D", "7964FFFF0A0D"], peripheral.Writer.Writes.Select(Convert.ToHexString));
        Assert.Empty(peripheral.Reader.Writes);
    }

    /// <summary>The module: FFE1 only. Asking for anything else, such as FFE2, fails the test.</summary>
    private sealed class FakeUnicyclePeripheral : IBlePeripheral
    {
        public FakePort? Reader { get; private set; }

        public FakePort? Writer { get; private set; }

        public ulong Address => 0x0B1B2C3D4E5F;

        public int? MaxPduSize => 23;

        public event Action? Disconnected
        {
            add { }
            remove { }
        }

        public Task<IGattCharacteristicPort?> GetCharacteristicAsync(Guid service, Guid characteristic, bool forWriting, CancellationToken cancellationToken)
        {
            Assert.Equal(UnicycleGatt.Service, service);
            Assert.Equal(UnicycleGatt.Data, characteristic);
            var port = new FakePort(characteristic, GattProperties.Notify | GattProperties.Write | GattProperties.WriteWithoutResponse, forWriting);
            if (forWriting)
            {
                Writer = port;
            }
            else
            {
                Reader = port;
            }

            return Task.FromResult<IGattCharacteristicPort?>(port);
        }

        public void Dispose()
        {
        }
    }

    private sealed class UnicyclePeripherals(IBlePeripheral peripheral) : IBlePeripheralFactory
    {
        public Task<IBlePeripheral?> OpenAsync(ulong address, CancellationToken cancellationToken) =>
            Task.FromResult<IBlePeripheral?>(peripheral);
    }
}
