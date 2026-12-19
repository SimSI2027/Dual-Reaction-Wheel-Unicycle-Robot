using System.ComponentModel;
using System.Windows.Automation.Peers;
using System.Windows.Controls;

namespace BalanceControl.App.Controls;

/// <summary>Whether the robot's firmware is on trial or has confirmed itself, where it cannot be missed.</summary>
public partial class TrialBanner
{
    public TrialBanner()
    {
        InitializeComponent();
        var text = DependencyPropertyDescriptor.FromProperty(TextBlock.TextProperty, typeof(TextBlock));
        Loaded += (_, _) =>
        {
            text.RemoveValueChanged(Announcement, OnAnnouncement); // Loaded can come twice without Unloaded
            text.AddValueChanged(Announcement, OnAnnouncement);
        };
        Unloaded += (_, _) => text.RemoveValueChanged(Announcement, OnAnnouncement);
    }

    /// <summary>Only the page that is shown tells a screen reader, once per change.</summary>
    private void OnAnnouncement(object? sender, EventArgs e)
    {
        if (IsVisible && Announcement.Text.Length > 0)
        {
            UIElementAutomationPeer.CreatePeerForElement(Announcement)?.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
        }
    }
}
