using BalanceControl.Core.Devices.BalanceBike;
using BalanceControl.Core.Devices.Unicycle;

namespace BalanceControl.Core.Devices;

/// <summary>The registry of supported device types. Add new profiles here.</summary>
public static class DeviceProfiles
{
    public static IReadOnlyList<IDeviceProfile> All { get; } = [BalanceBikeProfile.Instance, UnicycleProfile.Instance];

    public static IDeviceProfile Default => BalanceBikeProfile.Instance;

    /// <summary>The profile whose detection rule matches, or null for an unknown device.</summary>
    public static IDeviceProfile? Detect(DeviceAdvertisement advertisement) =>
        All.FirstOrDefault(p => p.Transport == advertisement.Transport && p.Matches(advertisement));

    public static IDeviceProfile? Find(string id) => All.FirstOrDefault(p => p.Id == id);
}
