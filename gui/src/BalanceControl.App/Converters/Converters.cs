using System.Globalization;
using System.Windows;
using System.Windows.Data;

namespace BalanceControl.App.Converters;

/// <summary>
/// true → Visible, false/null → Collapsed. ConverterParameter "Invert" flips it; "Hide" and
/// "InvertHide" keep the element's space (Hidden) so the layout does not jump.
/// </summary>
public sealed class VisibleWhen : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        var on = value switch
        {
            bool b => b,
            null => false,
            string s => s.Length > 0,
            int i => i > 0,
            _ => true,
        };
        if (parameter is "Invert" or "InvertHide")
        {
            on = !on;
        }

        return on ? Visibility.Visible : parameter is "Hide" or "InvertHide" ? Visibility.Hidden : Visibility.Collapsed;
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture) =>
        throw new NotSupportedException();
}

/// <summary>Visible when every bound value is "on" (true, a non-empty string, a positive number).</summary>
public sealed class VisibleWhenAll : IMultiValueConverter
{
    public object Convert(object?[] values, Type targetType, object? parameter, CultureInfo culture) =>
        values.All(v => v switch
        {
            bool b => b,
            string s => s.Length > 0,
            int i => i > 0,
            null => false,
            _ => v != DependencyProperty.UnsetValue,
        })
            ? Visibility.Visible
            : Visibility.Collapsed;

    public object[] ConvertBack(object? value, Type[] targetTypes, object? parameter, CultureInfo culture) =>
        throw new NotSupportedException();
}

/// <summary>Visible when the value's text equals the parameter (enum states). "A|B" matches either.</summary>
public sealed class VisibleWhenEquals : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        var text = value?.ToString();
        var options = (parameter as string ?? string.Empty).Split('|');
        return options.Contains(text) ? Visibility.Visible : Visibility.Collapsed;
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture) =>
        throw new NotSupportedException();
}

/// <summary>For radio buttons bound to an enum: true when the value equals the parameter.</summary>
public sealed class EnumEquals : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, CultureInfo culture) =>
        string.Equals(value?.ToString(), parameter as string, StringComparison.Ordinal);

    public object ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture) =>
        value is true && parameter is string name ? Enum.Parse(targetType, name) : Binding.DoNothing;
}

public sealed class Not : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, CultureInfo culture) => value is not true;

    public object ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture) => value is not true;
}
