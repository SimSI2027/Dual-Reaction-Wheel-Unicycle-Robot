using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using BalanceControl.App.Services;
using BalanceControl.Core.Protocol;

namespace BalanceControl.App.Controls;

/// <summary>
/// On-screen direction pad: press and hold to drive, release (or leave, or lose capture) to stop.
/// It feeds the same input path as the keyboard, so every safety rule applies.
/// </summary>
public partial class DirectionPad : UserControl
{
    public static readonly DependencyProperty InputProperty = DependencyProperty.Register(
        nameof(Input), typeof(InputService), typeof(DirectionPad));

    private Border? _held;

    public DirectionPad()
    {
        InitializeComponent();
        foreach (var cell in new[] { Up, Down, Left, Right })
        {
            Stylus.SetIsPressAndHoldEnabled(cell, false);
            cell.MouseLeftButtonDown += OnDown;
            cell.MouseLeftButtonUp += (_, _) => Release();
            cell.LostMouseCapture += (_, _) => Release();
            cell.TouchDown += (s, e) =>
            {
                Press((Border)s!);
                ((Border)s!).CaptureTouch(e.TouchDevice);
                e.Handled = true;
            };
            cell.TouchUp += (_, e) =>
            {
                Release();
                e.Handled = true;
            };
            cell.LostTouchCapture += (_, _) => Release();
        }

        IsVisibleChanged += (_, _) => Release();
    }

    public InputService? Input
    {
        get => (InputService?)GetValue(InputProperty);
        set => SetValue(InputProperty, value);
    }

    private void OnDown(object sender, MouseButtonEventArgs e)
    {
        var cell = (Border)sender;
        Press(cell);
        cell.CaptureMouse();
        e.Handled = true;
    }

    private void Press(Border cell)
    {
        _held = cell;
        var parts = ((string)cell.Tag).Split(',');
        var intent = new DriveIntent(int.Parse(parts[0], CultureInfo.InvariantCulture), int.Parse(parts[1], CultureInfo.InvariantCulture));
        if (Input is { } input)
        {
            input.PointerIntent = intent;
        }
    }

    private void Release()
    {
        if (Input is { } input)
        {
            input.PointerIntent = DriveIntent.None;
        }

        if (_held is { IsMouseCaptured: true } held)
        {
            _held = null;
            held.ReleaseMouseCapture();
        }

        _held = null;
    }
}
