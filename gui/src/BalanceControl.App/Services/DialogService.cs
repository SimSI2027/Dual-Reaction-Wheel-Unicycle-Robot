using Wpf.Ui;
using Wpf.Ui.Controls;

namespace BalanceControl.App.Services;

/// <summary>Friendly, plain dialogs (never a raw exception; details go to the log).</summary>
public sealed class DialogService(IContentDialogService dialogs)
{
    public IContentDialogService Dialogs => dialogs;

    /// <summary>The dialog on screen, if any.</summary>
    public ContentDialog? Current { get; private set; }

    public async Task<ContentDialogResult> ShowAsync(ContentDialog dialog, CancellationToken cancellationToken = default)
    {
        Current = dialog;
        try
        {
            return await dialogs.ShowAsync(dialog, cancellationToken).ConfigureAwait(true);
        }
        finally
        {
            Current = null;
        }
    }

    public Task<ContentDialogResult> InformAsync(string title, string message, CancellationToken cancellationToken = default) =>
        ShowAsync(
            new ContentDialog
            {
                Title = title,
                Content = new System.Windows.Controls.TextBlock
                {
                    Text = message,
                    TextWrapping = System.Windows.TextWrapping.Wrap,
                    Style = (System.Windows.Style)System.Windows.Application.Current.FindResource("Text.Body"),
                },
                CloseButtonText = "OK",
            },
            cancellationToken);
}
