using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using Microsoft.Extensions.DependencyInjection;
using Wpf.Ui.Abstractions;
using Wpf.Ui.Controls;

namespace BalanceControl.App.Services;

/// <summary>Pages come from the DI container (singletons, so live views keep their state).</summary>
public sealed class PageProvider(IServiceProvider services) : INavigationViewPageProvider
{
    public object? GetPage(Type pageType) => services.GetService(pageType) as FrameworkElement;
}

/// <summary>Programmatic navigation (dashboard buttons, screenshots).</summary>
public sealed class Navigator
{
    private INavigationView? _view;

    public Type? CurrentPage { get; private set; }

    public event EventHandler<Type>? Navigated;

    public void Attach(INavigationView view)
    {
        _view = view;
        view.Navigated += (_, e) =>
        {
            var page = e.Page?.GetType();
            if (page != CurrentPage && e.Page is FrameworkElement element)
            {
                // All pages share one scroll viewer, which would keep the last page's position.
                element.Dispatcher.BeginInvoke(() => ScrollToTop(element), System.Windows.Threading.DispatcherPriority.Loaded);
            }

            CurrentPage = page;
            if (CurrentPage is not null)
            {
                Navigated?.Invoke(this, CurrentPage);
            }
        };
    }

    public bool Navigate(Type page) => _view?.Navigate(page) == true;

    private static void ScrollToTop(DependencyObject page)
    {
        for (var node = VisualTreeHelper.GetParent(page); node is not null; node = VisualTreeHelper.GetParent(node))
        {
            if (node is ScrollViewer scroll)
            {
                scroll.ScrollToTop();
            }
        }
    }
}
