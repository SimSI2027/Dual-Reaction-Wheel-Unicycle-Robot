using System.Windows.Automation.Peers;
using System.Windows.Controls;

namespace BalanceControl.App.Controls;

/// <summary>
/// An icon from Segoe Fluent Icons. Hidden from screen readers (the private-use character means
/// nothing); the control or text next to it carries the name.
/// </summary>
public sealed class Glyph : TextBlock
{
    protected override AutomationPeer OnCreateAutomationPeer() => new GlyphPeer(this);

    private sealed class GlyphPeer(Glyph owner) : TextBlockAutomationPeer(owner)
    {
        protected override bool IsControlElementCore() => false;

        protected override bool IsContentElementCore() => false;
    }
}
