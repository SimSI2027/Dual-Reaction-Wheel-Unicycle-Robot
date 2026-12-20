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
    private LastRobot? _lastSimulated;
    private bool _listIsOld; // from before the last connection: those robots may be gone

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

    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(HasDashboard), nameof(HasLast), nameof(FindAppearance))]
    public partial ConnectionView View { get; set; }

    /// <summary>Connected, or just lost: there is something to show. Otherwise the first screen.</summary>
    public bool HasDashboard => View is ConnectionView.Connected or ConnectionView.Reconnecting or ConnectionView.Lost;

    /// <summary>The robot connected last. In the demo the simulated one of this session, which is not kept.</summary>
    private LastRobot? Last => Live.IsDemo ? _lastSimulated : _settings.Current.LastRobot;

    /// <summary>Offered first, where nothing else is going on.</summary>
    public bool HasLast => Last is not null && View is ConnectionView.Welcome or ConnectionView.Idle or ConnectionView.NoBike or ConnectionView.Failed;

    public string? LastProfileId => Last?.ProfileId;

    public string? LastName => Last?.Name;

    public string? LastText => Last is { } last ? $"{Core.Devices.DeviceProfiles.Find(last.ProfileId)?.DisplayName ?? "Robot"} · {last.UsedText(DateTime.Now)}" : null;

    /// <summary>One main button on the screen: the last robot's, if there is one.</summary>
    public Wpf.Ui.Controls.ControlAppearance FindAppearance => HasLast ? Wpf.Ui.Controls.ControlAppearance.Secondary : Wpf.Ui.Controls.ControlAppearance.Primary;

    [RelayCommand]
    private async Task FindBikeAsync()
    {
        _settings.Update(s => s with { Welcomed = true });
        _listIsOld = false; // a search begins: its list is new
        var found = await _connection.ScanAsync().ConfigureAwait(true);
        if (found.Count == 1)
        {
            await _connection.ConnectAsync(found[0]).ConfigureAwait(true);
        }

        UpdateView();
    }

    /// <summary>Looks for the robot used last and connects to it, if it is the only one it can be. Otherwise the list is there to choose from.</summary>
    [RelayCommand]
    private async Task ConnectLastAsync()
    {
        var last = Last;
        _listIsOld = false; // a search begins: its list is new
        var found = await _connection.ScanAsync().ConfigureAwait(true);
        if (last?.In(found) is { } robot)
        {
            await _connection.ConnectAsync(robot).ConfigureAwait(true);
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
        if (e.PropertyName is nameof(LiveStatus.Phase) or nameof(LiveStatus.IsConnected) or nameof(LiveStatus.IsDemo))
        {
            _listIsOld = Live.Phase is ConnectionPhase.Connected || (_listIsOld && Live.Phase != ConnectionPhase.Scanning);
            NoteLast();
            UpdateView();
        }
    }

    private void NoteLast()
    {
        if (Live.Phase == ConnectionPhase.Connected && _connection.Bike is { } bike && bike.Profile.Commands != Core.Devices.CommandSupport.MonitorOnly)
        {
            var last = new LastRobot(bike.Profile.Id, bike.Name, DateTime.Now);
            if (bike.IsSimulated)
            {
                _lastSimulated = last;
            }
            else
            {
                _settings.Update(s => s with { LastRobot = last });
            }
        }

        foreach (var name in (string[])[nameof(HasLast), nameof(LastProfileId), nameof(LastName), nameof(LastText), nameof(FindAppearance)])
        {
            OnPropertyChanged(name);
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
        _ when Live.Discovered.Count > 0 && !_listIsOld => ConnectionView.Choose,
        _ when !_settings.Current.Welcomed => ConnectionView.Welcome,
        _ => ConnectionView.Idle,
    };
}
