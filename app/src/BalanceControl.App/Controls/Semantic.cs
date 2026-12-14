using System.Windows;

namespace BalanceControl.App.Controls;

/// <summary>What a state means, mapped to colour by the styles (and always also said in text).</summary>
public enum Tone
{
    Neutral,
    Safe,
    Caution,
    Critical,
    Demo,
}

/// <summary>Attached properties the design-system styles trigger on.</summary>
public static class Semantic
{
    public static readonly DependencyProperty ToneProperty = DependencyProperty.RegisterAttached(
        "Tone", typeof(Tone), typeof(Semantic), new FrameworkPropertyMetadata(Tone.Neutral));

    public static readonly DependencyProperty IsActiveProperty = DependencyProperty.RegisterAttached(
        "IsActive", typeof(bool), typeof(Semantic), new FrameworkPropertyMetadata(false));

    public static Tone GetTone(DependencyObject element) => (Tone)element.GetValue(ToneProperty);

    public static void SetTone(DependencyObject element, Tone value) => element.SetValue(ToneProperty, value);

    public static bool GetIsActive(DependencyObject element) => (bool)element.GetValue(IsActiveProperty);

    public static void SetIsActive(DependencyObject element, bool value) => element.SetValue(IsActiveProperty, value);
}
