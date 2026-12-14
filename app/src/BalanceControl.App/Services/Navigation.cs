using System.Windows;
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
            CurrentPage = e.Page?.GetType();
            if (CurrentPage is not null)
            {
                Navigated?.Invoke(this, CurrentPage);
            }
        };
    }

    public bool Navigate(Type page) => _view?.Navigate(page) == true;
}
