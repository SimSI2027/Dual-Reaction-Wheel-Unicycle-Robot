using System.Windows;

namespace BalanceControl.App.Controls;

/// <summary>State, angles, reaction wheels, battery and run time, large: shared by the views that are read from the robot.</summary>
public partial class RobotNow
{
    public static readonly DependencyProperty LeansShownProperty = DependencyProperty.Register(
        nameof(LeansShown), typeof(bool), typeof(RobotNow), new PropertyMetadata(true));

    public RobotNow()
    {
        InitializeComponent();
    }

    /// <summary>False where the robot's picture beside it shows the leans already.</summary>
    public bool LeansShown { get => (bool)GetValue(LeansShownProperty); set => SetValue(LeansShownProperty, value); }
}
