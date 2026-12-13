using System.ComponentModel;
using System.Diagnostics;
using BalanceControl.App.Services;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Link;
using BalanceControl.Core.Safety;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace BalanceControl.App.ViewModels;

/// <summary>Which connection card the dashboard shows.</summary>
public enum ConnectionView
{
    Welcome,
    Idle,
    Scanning,
    Choose,
    NoBike,
    BluetoothOff,
    Connecting,
    Connected,
    Reconnecting,
    Lost,
    Failed,
}

/// <summary>One robot in range, as the picker shows it. Everything comes from its device profile.</summary>
public sealed record DeviceRow(DiscoveredBike Device)
{
    public string Name => Device.Name;

    public string TypeName => Device.Profile.DisplayName;

    public string Summary => Device.Profile.Summary;

    public string ProfileId => Device.Profile.Id;

    public string MaskedAddress => Device.MaskedAddress;

    public string Signal => DiscoveredBike.SignalQuality(Device.Rssi);

    public bool MonitorOnly => Device.Profile.Commands == BalanceControl.Core.Devices.CommandSupport.MonitorOnly;

    public string? Note => Device.Profile.CommandNote;

    public string Action => MonitorOnly ? "Monitor" : "Connect";

    public string Spoken => $"{Action} {Name}, {TypeName}, signal {Signal}{(MonitorOnly ? ", monitor only" : string.Empty)}";

    /// <summary>The automation name. Never the record's own text, which would include the address.</summary>
    public override string ToString() => $"{Name}, {TypeName}";
}

public sealed partial class DashboardViewModel : ObservableObject
{
    private readonly ConnectionManager _connection;
    private readonly SafetyController _safety;
    private readonly SessionService _session;
    private readonly Navigator _navigator;
    private readonly SettingsStore _settings;

    public DashboardViewModel(
        LiveStatus live,
        BalanceViewModel balance,
        ConnectionManager connection,
        SafetyController safety,
        SessionService session,
        Navigator navigator,
        SettingsStore settings)
    {
        Live = live;
        Balance = balance;
        _connection = connection;
        _safety = safety;
        _session = session;
        _navigator = navigator;
        _settings = settings;
        live.PropertyChanged += OnLiveChanged;
        live.Discovered.CollectionChanged += (_, _) =>
        {
            Devices = [.. live.Discovered.Select(d => new DeviceRow(d))];
            UpdateView();
        };
        UpdateView();
    }

    public LiveStatus Live { get; }

    /// <summary>Balance health and the start guide (shared with the Drive page).</summary>
    public BalanceViewModel Balance { get; }

    /// <summary>The robots in range, closest first: the picker.</summary>
    [ObservableProperty] public partial IReadOnlyList<DeviceRow> Devices { get; set; } = [];

    [ObservableProperty] public partial ConnectionView View { get; set; }

    [RelayCommand]
    private async Task FindBikeAsync()
    {
        _settings.Update(s => s with { Welcomed = true });
        var found = await _connection.ScanAsync().ConfigureAwait(true);
        if (found.Count == 1)
        {
            await _connection.ConnectAsync(found[0]).ConfigureAwait(true);
        }

        UpdateView();
    }

    [RelayCommand]
    private async Task ConnectAsync(DeviceRow? row)
    {
        if (row is not null)
        {
            await _connection.ConnectAsync(row.Device).ConfigureAwait(true);
            UpdateView();
        }
    }

    [RelayCommand]
    private async Task DisconnectAsync()
    {
        await _safety.DisconnectAsync().ConfigureAwait(true);
        UpdateView();
    }

    [RelayCommand]
    private void Cancel()
    {
        _connection.CancelScan();
        _connection.CancelReconnect();
    }

    [RelayCommand]
    private async Task UseDemoAsync()
    {
        await _session.SetDemoModeAsync(true).ConfigureAwait(true);
        await FindBikeAsync().ConfigureAwait(true);
    }

    [RelayCommand]
    private static void OpenBluetoothSettings() =>
        Process.Start(new ProcessStartInfo("ms-settings:bluetooth") { UseShellExecute = true });

    [RelayCommand]
    private void GoToDrive() => _navigator.Navigate(typeof(DrivePage));

    private void OnLiveChanged(object? sender, PropertyChangedEventArgs e)
    {
        if (e.PropertyName is nameof(LiveStatus.Phase) or nameof(LiveStatus.IsConnected))
        {
            UpdateView();
        }
    }

    private void UpdateView() => View = Live.Phase switch
    {
        ConnectionPhase.Scanning => ConnectionView.Scanning,
        ConnectionPhase.Connecting => ConnectionView.Connecting,
        ConnectionPhase.Connected => ConnectionView.Connected,
        ConnectionPhase.Reconnecting => ConnectionView.Reconnecting,
        ConnectionPhase.NoBikeFound => ConnectionView.NoBike,
        ConnectionPhase.BluetoothUnavailable => ConnectionView.BluetoothOff,
        ConnectionPhase.Lost => ConnectionView.Lost,
        ConnectionPhase.Failed => ConnectionView.Failed,
        _ when Live.Discovered.Count > 0 => ConnectionView.Choose,
        _ when !_settings.Current.Welcomed => ConnectionView.Welcome,
        _ => ConnectionView.Idle,
    };
}
