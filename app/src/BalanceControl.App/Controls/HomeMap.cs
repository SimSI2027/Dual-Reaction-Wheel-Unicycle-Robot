using System.Globalization;
using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Media;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Controls;

/// <summary>
/// The floor seen from above, as the robot itself counts it (open firmware 2.5.0): home in the middle with the direction it began in pointing
/// up, the robot where it says it stands and facing as it says it faces, and the straight way back between them. Rings every half metre.
/// It shows the robot's own count, from its wheel and its gyro, and nothing the app worked out: where it truly stands, only the floor says.
/// </summary>
public sealed class HomeMap : FrameworkElement
{
    private static DependencyProperty Register<T>(string name, T value) => DependencyProperty.Register(
        name, typeof(T), typeof(HomeMap), new FrameworkPropertyMetadata(value, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty HomeProperty = Register<HomeStatus?>(nameof(Home), null);
    public static readonly DependencyProperty ComingProperty = Register(nameof(Coming), false);
    public static readonly DependencyProperty InkProperty = Register<Brush>(nameof(Ink), Brushes.Gray);
    public static readonly DependencyProperty GridProperty = Register<Brush>(nameof(Grid), Brushes.LightGray);
    public static readonly DependencyProperty RobotProperty = Register<Brush>(nameof(Robot), Brushes.SteelBlue);
    public static readonly DependencyProperty PlaceProperty = Register<Brush>(nameof(Place), Brushes.SeaGreen);

    public HomeStatus? Home { get => (HomeStatus?)GetValue(HomeProperty); set => SetValue(HomeProperty, value); }

    /// <summary>It is coming home: the way back is drawn solid.</summary>
    public bool Coming { get => (bool)GetValue(ComingProperty); set => SetValue(ComingProperty, value); }

    public Brush Ink { get => (Brush)GetValue(InkProperty); set => SetValue(InkProperty, value); }

    public Brush Grid { get => (Brush)GetValue(GridProperty); set => SetValue(GridProperty, value); }

    public Brush Robot { get => (Brush)GetValue(RobotProperty); set => SetValue(RobotProperty, value); }

    public Brush Place { get => (Brush)GetValue(PlaceProperty); set => SetValue(PlaceProperty, value); }

    /// <summary>Metres from the middle to the edge: the smallest of these that holds the robot, with room for its mark.</summary>
    internal static double Reach(double away) => away < 0.8 ? 1 : away < 1.7 ? 2 : away < 3.5 ? 4 : 8;

    /// <summary>Where a place is drawn, in shares of the reach from the middle: ahead is up, left is left.</summary>
    internal static (double X, double Y) Spot(double ahead, double left, double reach) => (Math.Clamp(-left / reach, -1, 1), Math.Clamp(-ahead / reach, -1, 1));

    protected override AutomationPeer OnCreateAutomationPeer() => new MapPeer(this);

    protected override void OnRender(DrawingContext dc)
    {
        var size = Math.Min(RenderSize.Width, RenderSize.Height);
        if (size < 40)
        {
            return;
        }

        var middle = new Point(RenderSize.Width / 2, RenderSize.Height / 2);
        var radius = (size / 2) - 2;
        var home = Home;
        var reach = Reach(home?.Away ?? 0);
        var thin = new Pen(Grid, 1);
        for (var ring = 0.5; ring <= reach; ring += reach > 2 ? 1 : 0.5)
        {
            dc.DrawEllipse(null, thin, middle, radius * ring / reach, radius * ring / reach);
        }

        var words = new FormattedText(string.Create(CultureInfo.CurrentCulture, $"{reach:0} m"), CultureInfo.CurrentCulture, FlowDirection.LeftToRight,
            new Typeface("Segoe UI"), 11, Ink, VisualTreeHelper.GetDpi(this).PixelsPerDip);
        dc.DrawText(words, new Point(middle.X + 3, middle.Y - radius + 1));

        // Home: a square, with the direction it began in.
        var place = new Pen(Place, 2);
        dc.DrawRectangle(null, place, new Rect(middle.X - 5, middle.Y - 5, 10, 10));
        dc.DrawLine(place, new Point(middle.X, middle.Y - 5), new Point(middle.X, middle.Y - 16));

        if (home is not { Ahead: { } ahead, Left: { } left })
        {
            return;
        }

        var (x, y) = Spot(ahead, left, reach);
        var at = new Point(middle.X + (x * radius), middle.Y + (y * radius));
        var way = new Pen(Coming ? Robot : Ink, Coming ? 2 : 1) { DashStyle = Coming ? DashStyles.Solid : DashStyles.Dash };
        dc.DrawLine(way, at, middle);
        dc.DrawEllipse(Robot, null, at, 5, 5);
        if (home.Faces is { } faces)
        {
            var turned = faces * Math.PI / 180; // left is counter-clockwise, seen from above
            dc.DrawLine(new Pen(Robot, 2), at, new Point(at.X - (16 * Math.Sin(turned)), at.Y - (16 * Math.Cos(turned))));
        }
    }

    private sealed class MapPeer(HomeMap owner) : FrameworkElementAutomationPeer(owner)
    {
        protected override AutomationControlType GetAutomationControlTypeCore() => AutomationControlType.Image;

        protected override string GetClassNameCore() => nameof(HomeMap);

        protected override string GetNameCore() => "The robot and its home, seen from above, as the robot counts them";
    }
}
