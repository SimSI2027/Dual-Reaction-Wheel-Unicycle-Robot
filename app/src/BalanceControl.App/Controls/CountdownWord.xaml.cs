using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Animation;
using BalanceControl.Core.Safety;

namespace BalanceControl.App.Controls;

/// <summary>
/// The word said now, with a bar that runs down to "Go!". It shows the count and has no part in it: each word that arrives sets the
/// bar anew, so it cannot drift from what is said, and every other word takes it away. With reduced motion it steps once a word.
/// </summary>
public partial class CountdownWord
{
    private static readonly string[] Count = ["Three.", "Two.", "One."];

    public static readonly DependencyProperty WordProperty = DependencyProperty.Register(
        nameof(Word), typeof(string), typeof(CountdownWord), new PropertyMetadata(null, (d, _) => ((CountdownWord)d).Show()));

    public CountdownWord()
    {
        InitializeComponent();
        Show();
    }

    public string? Word { get => (string?)GetValue(WordProperty); set => SetValue(WordProperty, value); }

    /// <summary>The share of the count that is left when this word is said; null for a word that is not of the count.</summary>
    internal static double? LeftAt(string? word) => Array.IndexOf(Count, word) is var i and >= 0 ? (Count.Length - i) / (double)Count.Length : null;

    internal bool BarShown => Track.Visibility == Visibility.Visible;

    internal double BarLeft => Left.ScaleX;

    private void Show()
    {
        Left.BeginAnimation(ScaleTransform.ScaleXProperty, null);
        if (LeftAt(Word) is not { } left)
        {
            Track.Visibility = Visibility.Hidden; // its room stays: the word does not jump
            Left.ScaleX = 0;
            return;
        }

        Track.Visibility = Visibility.Visible;
        Left.ScaleX = left;
        if (Motion.Enabled)
        {
            Left.BeginAnimation(ScaleTransform.ScaleXProperty, new DoubleAnimation(left, left - (1.0 / Count.Length), CountdownStart.Beat));
        }
    }
}
