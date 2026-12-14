using System.ComponentModel;
using System.Windows.Automation.Peers;

namespace BalanceControl.App.Controls;

/// <summary>The wheel display: the drawing, each wheel in words with its trend, and the limits.</summary>
public partial class WheelsPanel
{
    public WheelsPanel()
    {
        InitializeComponent();
        var text = DependencyPropertyDescriptor.FromProperty(System.Windows.Controls.TextBlock.TextProperty, typeof(System.Windows.Controls.TextBlock));
        Loaded += (_, _) =>
        {
            text.RemoveValueChanged(Announcement, OnAnnouncement); // Loaded can come twice without Unloaded
            text.AddValueChanged(Announcement, OnAnnouncement);
        };
        Unloaded += (_, _) => text.RemoveValueChanged(Announcement, OnAnnouncement);
    }

    /// <summary>Tells a screen reader that the sentence changed. It changes rarely: see the wheel monitor.</summary>
    private void OnAnnouncement(object? sender, EventArgs e)
    {
        if (IsVisible && Announcement.Text.Length > 0)
        {
            UIElementAutomationPeer.FromElement(Announcement)?.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
        }
    }
}
