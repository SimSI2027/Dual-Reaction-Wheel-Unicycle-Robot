using System.Globalization;
using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Automation.Peers;

namespace BalanceControl.App.Services;

/// <summary>
/// Dumps the UI Automation tree of the window (what Narrator and test tools see) and lists every
/// interactive control that has no name or cannot be reached with the keyboard. Used by the
/// screenshot run; it only reads the tree.
/// </summary>
public sealed class AccessibilityAudit
{
    private static readonly HashSet<AutomationControlType> Interactive =
    [
        AutomationControlType.Button, AutomationControlType.CheckBox, AutomationControlType.RadioButton,
        AutomationControlType.ComboBox, AutomationControlType.Slider, AutomationControlType.Edit,
        AutomationControlType.Hyperlink, AutomationControlType.ListItem, AutomationControlType.TabItem,
        AutomationControlType.MenuItem, AutomationControlType.SplitButton,
    ];

    /// <summary>Parts of a composite control: the parent carries the name and the keyboard handling.</summary>
    private static readonly HashSet<AutomationControlType> Composite =
    [
        AutomationControlType.ScrollBar, AutomationControlType.Slider, AutomationControlType.ComboBox,
        AutomationControlType.TitleBar, AutomationControlType.Header, AutomationControlType.ProgressBar,
    ];

    private readonly StringBuilder _tree = new();
    private readonly List<string> _issues = [];
    private int _controls;
    private int _interactive;

    public IReadOnlyList<string> Issues => _issues;

    /// <summary>Adds the current window content under the heading <paramref name="view"/>.</summary>
    public void Record(Window window, string view)
    {
        _tree.AppendLine(CultureInfo.InvariantCulture, $"== {view} ==");
        if (UIElementAutomationPeer.CreatePeerForElement(window) is { } root)
        {
            Walk(root, 0, view, insideComposite: false);
        }

        _tree.AppendLine();
    }

    public void Save(string folder)
    {
        Directory.CreateDirectory(folder);
        File.WriteAllText(Path.Combine(folder, "uia-tree.txt"), _tree.ToString());
        var summary = new StringBuilder();
        summary.AppendLine(CultureInfo.InvariantCulture, $"Controls seen: {_controls}. Interactive controls checked: {_interactive}. Problems: {_issues.Count}.");
        summary.AppendLine("Checked: every enabled, on-screen Button, CheckBox, RadioButton, ComboBox, Slider, Edit, Hyperlink,");
        summary.AppendLine("ListItem, TabItem, MenuItem and SplitButton has a name and takes keyboard focus. Not checked: parts of");
        summary.AppendLine("composite controls (scroll bars, slider thumbs, combo box drop-downs, grid headers, the title bar's");
        summary.AppendLine("caption buttons, which Windows reaches with Alt+Space).");
        summary.AppendLine();
        foreach (var issue in _issues)
        {
            summary.AppendLine(issue);
        }

        File.WriteAllText(Path.Combine(folder, "uia-issues.txt"), summary.ToString());
    }

    private void Walk(AutomationPeer peer, int depth, string view, bool insideComposite)
    {
        var type = peer.GetAutomationControlType();
        var name = peer.GetName();
        var isControl = peer.IsControlElement();
        var offscreen = peer.IsOffscreen();
        if (isControl)
        {
            _controls++;
            var enabled = peer.IsEnabled();
            var focusable = peer.IsKeyboardFocusable();
            var help = peer.GetHelpText();
            _tree.Append(' ', depth * 2);
            _tree.Append(CultureInfo.InvariantCulture, $"{type}: \"{name}\"");
            if (!string.IsNullOrEmpty(help))
            {
                _tree.Append(CultureInfo.InvariantCulture, $" help=\"{help}\"");
            }

            _tree.AppendLine(CultureInfo.InvariantCulture, $"{(focusable ? " [keyboard]" : string.Empty)}{(enabled ? string.Empty : " [disabled]")}{(offscreen ? " [offscreen]" : string.Empty)}");

            if (Interactive.Contains(type) && !insideComposite && !offscreen)
            {
                _interactive++;
                if (string.IsNullOrWhiteSpace(name))
                {
                    _issues.Add($"{view}: {type} without a name (class {peer.GetClassName()}).");
                }

                // The caption buttons are reached with Alt+Space, as in every Windows app.
                var caption = peer is UIElementAutomationPeer { Owner: Wpf.Ui.Controls.TitleBarButton };
                if (enabled && !focusable && !caption)
                {
                    _issues.Add($"{view}: {type} \"{name}\" cannot take keyboard focus.");
                }
            }
        }

        var children = peer.GetChildren();
        if (children is null)
        {
            return;
        }

        var composite = insideComposite || Composite.Contains(type);
        foreach (var child in children)
        {
            Walk(child, depth + (isControl ? 1 : 0), view, composite);
        }
    }
}
