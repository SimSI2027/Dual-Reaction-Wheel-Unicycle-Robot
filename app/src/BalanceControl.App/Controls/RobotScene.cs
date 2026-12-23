using System.Globalization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Automation.Peers;
using System.Windows.Media;
using System.Windows.Media.Media3D;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Controls;

/// <summary>
/// The robot on its one wheel, drawn in three dimensions from the numbers in <see cref="RobotShape"/>: our own
/// drawing, made of lines in code. It shows what the robot has to do, all of it at once:
/// <list type="bullet">
/// <item>the body leans as the readings say, sideways and front to back, about the point where the wheel touches
/// the floor. Small leans are drawn larger (<see cref="LeanDrawing"/>); the page says so;</item>
/// <item>on the floor, the dot under the robot's weight shows how far it is off the point it stands on: the bar along
/// the sideways line and the bar along the front-to-back line are the two leans, each in its axis colour, and the
/// rings are 2°, 5° and the lean at which the app stops the run;</item>
/// <item>three arrows show what the motors do about it: round the drive wheel (front to back), across the two
/// reaction wheels (sideways, A − B) and above the robot (turning, A + B). An arrow's length is the push: how
/// fast the wheels of that axis change their speed;</item>
/// <item>each wheel turns with its reading (<see cref="WheelSpin"/>);</item>
/// <item>with reduced motion (or while screenshots are taken) nothing glides or turns: the picture shows the
/// last reading, and the numbers beside it say the same;</item>
/// <item>every colour has its name in the picture, and each arrow its own place, so high contrast loses nothing.</item>
/// </list>
/// A positive sideways reading is a lean to the robot's left, a positive front-to-back reading one towards its front (bench days 1 and 2;
/// docs/research/data-pack/model/body.py).
/// </summary>
public sealed partial class RobotScene : FrameworkElement
{
    public static readonly DependencyProperty AxesProperty = DependencyProperty.Register(
        nameof(Axes), typeof(AxesFrame), typeof(RobotScene), new FrameworkPropertyMetadata(null, OnAxesChanged));

    public static readonly DependencyProperty StopLeanProperty = DependencyProperty.Register(
        nameof(StopLean), typeof(double), typeof(RobotScene), new FrameworkPropertyMetadata(8.0, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty ShowNamesProperty = DependencyProperty.Register(
        nameof(ShowNames), typeof(bool), typeof(RobotScene), new FrameworkPropertyMetadata(true, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty StillProperty = DependencyProperty.Register(
        nameof(Still), typeof(bool), typeof(RobotScene), new FrameworkPropertyMetadata(false, (d, _) => ((RobotScene)d).Follow(((RobotScene)d).Axes)));

    public static readonly DependencyProperty LabelFontSizeProperty = DependencyProperty.Register(
        nameof(LabelFontSize), typeof(double), typeof(RobotScene), new FrameworkPropertyMetadata(12.0, FrameworkPropertyMetadataOptions.AffectsRender));

    public static readonly DependencyProperty BodyProperty = Paint(nameof(Body), Brushes.Gainsboro);
    public static readonly DependencyProperty BodyEdgeProperty = Paint(nameof(BodyEdge), Brushes.DimGray);
    public static readonly DependencyProperty WheelProperty = Paint(nameof(Wheel), Brushes.Black);
    public static readonly DependencyProperty WheelSideProperty = Paint(nameof(WheelSide), Brushes.Gray);
    public static readonly DependencyProperty FloorProperty = Paint(nameof(Floor), Brushes.WhiteSmoke);
    public static readonly DependencyProperty FloorLineProperty = Paint(nameof(FloorLine), Brushes.Silver);
    public static readonly DependencyProperty PlumbProperty = Paint(nameof(Plumb), Brushes.Black);
    public static readonly DependencyProperty ShadowProperty = Paint(nameof(Shadow), Brushes.LightGray);
    public static readonly DependencyProperty RollProperty = Paint(nameof(Roll), Brushes.RoyalBlue);
    public static readonly DependencyProperty PitchProperty = Paint(nameof(Pitch), Brushes.BlueViolet);
    public static readonly DependencyProperty YawProperty = Paint(nameof(Yaw), Brushes.Teal);
    public static readonly DependencyProperty RollSoftProperty = Paint(nameof(RollSoft), Brushes.LightSteelBlue);
    public static readonly DependencyProperty PitchSoftProperty = Paint(nameof(PitchSoft), Brushes.Lavender);
    public static readonly DependencyProperty YawSoftProperty = Paint(nameof(YawSoft), Brushes.PaleTurquoise);
    public static readonly DependencyProperty SubtleProperty = Paint(nameof(Subtle), Brushes.DimGray);

    public static readonly DependencyProperty FromBehindProperty = DependencyProperty.Register(
        nameof(FromBehind), typeof(bool), typeof(RobotScene), new FrameworkPropertyMetadata(false, FrameworkPropertyMetadataOptions.AffectsRender));

    /// <summary>Where the picture is seen from, always a little above it and from the robot's left, the belt's side: in front of it, or behind it.</summary>
    internal static readonly Camera InFront = new(38, 17);
    internal static readonly Camera Behind = new(142, 17);

    /// <summary>An arrow reaches its full length (<see cref="FullSweep"/>) at this push; shorter ones grow with its square root, so that a small push still shows.</summary>
    internal const double FullPush = AxesMonitor.FullPush;
    internal const double FullSweep = 110;

    /// <summary>A shorter arrow than this is not drawn: a push of 2 or less is the readings' own unrest.</summary>
    internal const double SmallestSweep = 11;

    /// <summary>The picture's own space, in millimetres: what must fit, sideways and upwards.</summary>
    private const double ModelWidth = 320;
    private const double ModelHeight = 312;
    private const double ModelMiddle = 92;
    private const double FloorRadius = 126;
    private const double PlumbTop = 238;
    private const double NoDataOpacity = 0.45;
    private const double Settled = 0.01;

    private static readonly Vector3D X = new(1, 0, 0);
    private static readonly Vector3D Y = new(0, 1, 0);
    private static readonly Vector3D Z = new(0, 0, 1);

    private readonly WheelSpin[] _spins = [new(), new(), new()]; // reaction wheel A, B, the drive wheel
    private readonly double[] _target = new double[5]; // lean sideways, lean front to back (as drawn), push roll, pitch, yaw (-1..1)
    private readonly double[] _shown = new double[5];
    private TimeSpan? _lastRender;
    private bool _ticking;

    /// <summary>A direction the picture is seen from, in degrees: round the robot from its front, and above the floor.</summary>
    internal sealed class Camera
    {
        public Camera(double azimuth, double elevation)
        {
            var (a, e) = (azimuth * Math.PI / 180, elevation * Math.PI / 180);
            Right = new Vector3D(-Math.Sin(a), Math.Cos(a), 0);
            Up = new Vector3D(-Math.Sin(e) * Math.Cos(a), -Math.Sin(e) * Math.Sin(a), Math.Cos(e));
            Toward = new Vector3D(Math.Cos(e) * Math.Cos(a), Math.Cos(e) * Math.Sin(a), Math.Sin(e));
            Nearest = new Vector3D(Math.Cos(a), Math.Sin(a), 0);
        }

        public Vector3D Right { get; }

        public Vector3D Up { get; }

        public Vector3D Toward { get; }

        /// <summary>On the floor, towards the one who looks.</summary>
        public Vector3D Nearest { get; }

        /// <summary>A point of the picture's space on the flat picture, in millimetres: x to the right, y down.</summary>
        public Point Flat(Vector3D p) => new(Vector3D.DotProduct(p, Right), -Vector3D.DotProduct(p, Up));
    }

    private Camera Seen => FromBehind ? Behind : InFront;

    public RobotScene()
    {
        Loaded += (_, _) => UpdateClock();
        Unloaded += (_, _) => StopClock();
        IsVisibleChanged += (_, _) => UpdateClock();
    }

    public AxesFrame? Axes { get => (AxesFrame?)GetValue(AxesProperty); set => SetValue(AxesProperty, value); }

    /// <summary>The lean at which the app stops a run: the outer ring on the floor.</summary>
    public double StopLean { get => (double)GetValue(StopLeanProperty); set => SetValue(StopLeanProperty, value); }

    /// <summary>The names in the picture; off for a small one that sits beside its own legend.</summary>
    public bool ShowNames { get => (bool)GetValue(ShowNamesProperty); set => SetValue(ShowNamesProperty, value); }

    /// <summary>The robot from behind, for someone who stands there.</summary>
    public bool FromBehind { get => (bool)GetValue(FromBehindProperty); set => SetValue(FromBehindProperty, value); }

    /// <summary>One moment, kept: nothing glides or turns. For the picture of a run's end.</summary>
    public bool Still { get => (bool)GetValue(StillProperty); set => SetValue(StillProperty, value); }

    public double LabelFontSize { get => (double)GetValue(LabelFontSizeProperty); set => SetValue(LabelFontSizeProperty, value); }

    public Brush Body { get => (Brush)GetValue(BodyProperty); set => SetValue(BodyProperty, value); }

    public Brush BodyEdge { get => (Brush)GetValue(BodyEdgeProperty); set => SetValue(BodyEdgeProperty, value); }

    public Brush Wheel { get => (Brush)GetValue(WheelProperty); set => SetValue(WheelProperty, value); }

    public Brush WheelSide { get => (Brush)GetValue(WheelSideProperty); set => SetValue(WheelSideProperty, value); }

    public Brush Floor { get => (Brush)GetValue(FloorProperty); set => SetValue(FloorProperty, value); }

    public Brush FloorLine { get => (Brush)GetValue(FloorLineProperty); set => SetValue(FloorLineProperty, value); }

    /// <summary>True vertical through the point the robot stands on, the weight's dot and the names of the wheels.</summary>
    public Brush Plumb { get => (Brush)GetValue(PlumbProperty); set => SetValue(PlumbProperty, value); }

    public Brush Shadow { get => (Brush)GetValue(ShadowProperty); set => SetValue(ShadowProperty, value); }

    public Brush Roll { get => (Brush)GetValue(RollProperty); set => SetValue(RollProperty, value); }

    public Brush Pitch { get => (Brush)GetValue(PitchProperty); set => SetValue(PitchProperty, value); }

    public Brush Yaw { get => (Brush)GetValue(YawProperty); set => SetValue(YawProperty, value); }

    public Brush RollSoft { get => (Brush)GetValue(RollSoftProperty); set => SetValue(RollSoftProperty, value); }

    public Brush PitchSoft { get => (Brush)GetValue(PitchSoftProperty); set => SetValue(PitchSoftProperty, value); }

    public Brush YawSoft { get => (Brush)GetValue(YawSoftProperty); set => SetValue(YawSoftProperty, value); }

    /// <summary>The ring labels.</summary>
    public Brush Subtle { get => (Brush)GetValue(SubtleProperty); set => SetValue(SubtleProperty, value); }

    /// <summary>True while the clock that moves the picture runs.</summary>
    internal bool IsAnimating => _ticking;

    /// <summary>The leans as drawn now, in degrees: sideways, front to back.</summary>
    internal (double Sideways, double FrontToBack) DrawnLean => (_shown[0], _shown[1]);

    /// <summary>The arrows as drawn now, in degrees of their arcs: sideways, front to back, turning.</summary>
    internal (double Roll, double Pitch, double Yaw) DrawnSweep => (_shown[2] * FullSweep, _shown[3] * FullSweep, _shown[4] * FullSweep);

    /// <summary>The angle a wheel is drawn at: 0 reaction wheel A, 1 reaction wheel B, 2 the drive wheel.</summary>
    internal double SpinAngle(int wheel) => _spins[wheel].Angle;

    /// <summary>The motion setting changed (the screenshot run switches it): look again.</summary>
    internal void RefreshMotion() => UpdateClock();

    /// <summary>A push as a share of an arrow's full length, -1 to 1.</summary>
    internal static double Share(double push) => Math.CopySign(Math.Sqrt(Math.Min(Math.Abs(push) / FullPush, 1)), push);

    /// <summary>
    /// How far the picture moves over, in millimetres, and how much it shrinks, so that a robot that lies towards the viewer or far to one
    /// side stays inside it with the floor. Nothing while it stands.
    /// </summary>
    private static (Vector Offset, double Shrink) Room(Camera camera, double sideways, double frontToBack)
    {
        (Vector3D Point, double Radius)[] ends =
        [
            ((X * -40) + (Z * 100), 84), // two balls that hold the plates, the board, the wheels, the arrows and the letters
            ((X * 40) + (Z * 100), 84),
            (Z * TurnHeight, TurnRadius + 8),
        ];
        double left = FloorRadius + 6, right = FloorRadius + 6, down = 0;
        foreach (var (point, radius) in ends)
        {
            var at = camera.Flat(Lean(point, sideways, frontToBack));
            left = Math.Max(left, radius - at.X);
            right = Math.Max(right, at.X + radius);
            down = Math.Max(down, at.Y + radius - ((ModelHeight / 2) - ModelMiddle));
        }

        var wide = left + right;
        var aside = wide > ModelWidth ? (left - right) / 2 : Math.Max(0, left - (ModelWidth / 2)) - Math.Max(0, right - (ModelWidth / 2));
        return (new Vector(aside, -down), Math.Min(1, ModelWidth / wide));
    }

    /// <summary>The body's point after both leans, about the point where the wheel touches the floor.</summary>
    internal static Vector3D Lean(Vector3D p, double sideways, double frontToBack)
    {
        var (r, t) = (sideways * Math.PI / 180, frontToBack * Math.PI / 180);
        var y = (p.Y * Math.Cos(r)) + (p.Z * Math.Sin(r));
        var z = (-p.Y * Math.Sin(r)) + (p.Z * Math.Cos(r));
        return new Vector3D((p.X * Math.Cos(t)) + (z * Math.Sin(t)), y, (-p.X * Math.Sin(t)) + (z * Math.Cos(t)));
    }

    /// <summary>One step of the clock, as the screen's refresh calls it.</summary>
    internal void Step(double seconds)
    {
        var blend = 1 - Math.Exp(-Math.Clamp(seconds, 0, WheelSpin.LongestStep) / WheelSpin.Ease);
        for (var i = 0; i < _shown.Length; i++)
        {
            _shown[i] += (_target[i] - _shown[i]) * blend;
            if (Math.Abs(_target[i] - _shown[i]) < Settled)
            {
                _shown[i] = _target[i];
            }
        }

        foreach (var spin in _spins)
        {
            spin.Advance(seconds);
        }

        TurnSolid(seconds);
        InvalidateVisual();
    }

    protected override AutomationPeer OnCreateAutomationPeer() => new Peer(this);

    protected override Size MeasureOverride(Size availableSize)
    {
        var width = double.IsInfinity(availableSize.Width) ? ModelWidth : availableSize.Width;
        var height = double.IsInfinity(availableSize.Height) ? width * ModelHeight / ModelWidth : availableSize.Height;
        return new Size(width, Math.Min(height, width * ModelHeight / ModelWidth * 1.25));
    }

    protected override void OnRender(DrawingContext dc)
    {
        var size = RenderSize;
        if (size.Width < 48 || size.Height < 48)
        {
            return;
        }

        var room = Room(Seen, _shown[0], _shown[1]);
        var view = new View(Seen, room, size, VisualTreeHelper.GetDpi(this).PixelsPerDip);
        var live = Moment is not null || Axes is { Live: true };
        if (!live)
        {
            dc.PushOpacity(NoDataOpacity);
        }

        var (sideways, frontToBack) = (_shown[0], _shown[1]);
        Vector3D Body(Vector3D p) => Lean(p, sideways, frontToBack);

        DrawFloor(dc, view);
        if (_solid is null)
        {
            DrawRobot(dc, view, Body);
            DrawAround(dc);
        }
        else
        {
            // The model is a layer of its own above this drawing, and what explains it one more above that.
            _solid.Place(view, size, sideways, frontToBack, live);
            using var over = _over.RenderOpen();
            over.PushOpacity(live ? 1 : NoDataOpacity);
            DrawAround(over);
            over.Pop();
        }

        if (!live)
        {
            dc.Pop();
        }

        void DrawAround(DrawingContext on)
        {
            DrawWeight(on, view, Body(Z * RobotShape.WeightHeight));
            DrawPlumb(on, view);
            DrawArrows(on, view, Body);
            if (ShowNames)
            {
                DrawNames(on, view, Body);
            }
        }
    }

    private static DependencyProperty Paint(string name, Brush fallback) => DependencyProperty.Register(
        name, typeof(Brush), typeof(RobotScene), new FrameworkPropertyMetadata(fallback, FrameworkPropertyMetadataOptions.AffectsRender));

    private static void OnAxesChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
    {
        var self = (RobotScene)d;
        if (self.Moment is not null)
        {
            return; // a replay is shown
        }

        var (before, now) = ((AxesFrame?)e.OldValue, (AxesFrame?)e.NewValue);
        self.Follow(now);
        if (UIElementAutomationPeer.FromElement(self) is { } peer && before?.Live != now?.Live)
        {
            // Only when the readings come or go: the numbers move all the time.
            peer.RaisePropertyChangedEvent(AutomationElementIdentifiers.HelpTextProperty, before?.Spoken ?? string.Empty, now?.Spoken ?? string.Empty);
        }
    }

    private bool Aim(AxesFrame? frame)
    {
        var live = frame is { Live: true };
        _target[0] = live ? LeanDrawing.Shown(frame!.Roll.Lean ?? 0) : 0;
        _target[1] = live ? LeanDrawing.Shown(frame!.Pitch.Lean ?? 0) : 0;
        _target[2] = live ? Share(frame!.Roll.Push ?? 0) : 0;
        _target[3] = live ? Share(frame!.Pitch.Push ?? 0) : 0;
        _target[4] = live ? Share(frame!.Yaw.Push ?? 0) : 0;
        return live;
    }

    private void Follow(AxesFrame? frame)
    {
        var live = Aim(frame);
        // A − B and A + B back to the two wheels.
        var (difference, sum) = (frame?.Roll.Speed ?? 0, frame?.Yaw.Speed ?? 0);
        var turning = live && !Still;
        _spins[0].Target = turning ? (sum + difference) / 2 : 0;
        _spins[1].Target = turning ? (sum - difference) / 2 : 0;
        _spins[2].Target = turning ? frame!.Pitch.Speed ?? 0 : 0;
        if (Still || !Motion.Enabled)
        {
            _target.CopyTo(_shown, 0); // reduced motion, or a kept moment: the picture shows the reading as it is, at once
            InvalidateVisual();
        }

        UpdateClock();
    }

    // ---- the clock ------------------------------------------------------------------------------------------

    private bool Moving => _spins.Any(s => s.Moving) || _target.Zip(_shown).Any(p => Math.Abs(p.First - p.Second) > Settled);

    private void UpdateClock()
    {
        if (Moment is null && IsLoaded && IsVisible && Motion.Enabled && Moving)
        {
            if (!_ticking)
            {
                _ticking = true;
                _lastRender = null;
                CompositionTarget.Rendering += OnRendering;
            }
        }
        else
        {
            StopClock();
        }
    }

    private void StopClock()
    {
        if (_ticking)
        {
            _ticking = false;
            CompositionTarget.Rendering -= OnRendering;
        }
    }

    private void OnRendering(object? sender, EventArgs e)
    {
        if (e is not RenderingEventArgs args || args.RenderingTime == _lastRender)
        {
            return;
        }

        var seconds = _lastRender is { } last ? (args.RenderingTime - last).TotalSeconds : 0;
        _lastRender = args.RenderingTime;
        Step(seconds);
        if (!Moving)
        {
            StopClock();
        }
    }

    // ---- the floor: the point, the two lines, the rings and the weight's dot --------------------------------

    private void DrawFloor(DrawingContext dc, View view)
    {
        var line = new Pen(FloorLine, 1);
        dc.DrawGeometry(Floor, line, view.Loop(Ring(default, X, Y, FloorRadius)));

        // Rings: where the weight's dot lies at 2°, 5° and the lean at which the app stops the run.
        double[] leans = StopLean > 5 ? [2, 5, StopLean] : [2, StopLean];
        var stop = new Pen(FloorLine, 1.5) { DashStyle = new DashStyle([4, 3], 0) };
        for (var i = 0; i < leans.Length; i++)
        {
            var radius = RingRadius(leans[i]);
            if (radius >= FloorRadius || (i > 0 && radius - RingRadius(leans[i - 1]) < 8))
            {
                continue;
            }

            dc.DrawGeometry(null, i == leans.Length - 1 ? stop : line, view.Loop(Ring(default, X, Y, radius)));
            if (ShowNames)
            {
                var text = view.Text(string.Create(CultureInfo.CurrentCulture, $"{leans[i]:0.#}°"), LabelFontSize * 0.92, Subtle, this);
                var at = view.At(view.Camera.Right * radius); // where a ring is widest in the picture
                dc.DrawText(text, new Point(at.X + 3, at.Y - text.Height));
            }
        }

        // The two directions it can fall in.
        dc.DrawLine(new Pen(Roll, 1.5), view.At(Y * -FloorRadius), view.At(Y * FloorRadius));
        dc.DrawLine(new Pen(Pitch, 1.5), view.At(X * -FloorRadius), view.At(X * FloorRadius));

        dc.DrawGeometry(Shadow, null, view.Loop(Ring(default, X, Y, RobotShape.DriveWheelRadius * 0.62)));
    }

    /// <summary>
    /// How far the weight is off the point it stands on: one bar along each line, and the dot under the weight.
    /// Drawn over the robot: at a lean of a degree the dot lies behind the wheel, and it is the thing to see.
    /// </summary>
    private void DrawWeight(DrawingContext dc, View view, Vector3D weight)
    {
        var dot = new Vector3D(weight.X, weight.Y, 0);
        var limit = FloorRadius - 6;
        if (dot.Length > limit)
        {
            dot *= limit / dot.Length;
        }

        dc.DrawLine(Round(Roll, 5), view.At(default), view.At(Y * dot.Y));
        dc.DrawLine(Round(Pitch, 5), view.At(default), view.At(X * dot.X));
        dc.DrawLine(new Pen(FloorLine, 1) { DashStyle = new DashStyle([2, 3], 0) }, view.At(X * dot.X), view.At(dot));
        dc.DrawLine(new Pen(FloorLine, 1) { DashStyle = new DashStyle([2, 3], 0) }, view.At(Y * dot.Y), view.At(dot));
        dc.DrawEllipse(Floor, new Pen(Plumb, 2), view.At(dot), 5.5, 5.5);
        dc.DrawEllipse(Plumb, null, view.At(default), 3, 3);
    }

    private static double RingRadius(double lean) => RobotShape.WeightHeight * Math.Sin(LeanDrawing.Shown(lean) * Math.PI / 180);

    /// <summary>True vertical through the point the robot stands on: what the robot looks for.</summary>
    private void DrawPlumb(DrawingContext dc, View view) =>
        dc.DrawLine(new Pen(Plumb, 1.25) { DashStyle = new DashStyle([5, 4], 0) }, view.At(default), view.At(Z * (PlumbTop + (view.Offset.Y / view.Camera.Up.Z))));

    // ---- the robot ------------------------------------------------------------------------------------------

    /// <summary>Not in <see cref="RobotShape"/>; as in the render_only group of model/dimensions.json: the motors at the hubs, the belt's two pulleys, the drive motor's height.</summary>
    private const double MotorRadius = 18;
    private const double MotorLength = 26;
    private const double WheelPulley = 16;
    private const double MotorPulley = 8;
    private const double DriveMotorHeight = 89;
    private const double BeltOut = RobotShape.PlateHalfGap + 7;

    /// <summary>
    /// Two upright plates side by side with the drive wheel between them; the two reaction wheels pass through both, like a roof; a motor at each hub;
    /// the belt outside the left plate; the board on top at the back (the owner, 2026-12-22). Drawn from far to near: what reaches out beyond the far plate, the far plate,
    /// what is between the two, the near plate, what reaches out beyond it.
    /// </summary>
    private void DrawRobot(DrawingContext dc, View view, Func<Vector3D, Vector3D> body)
    {
        const double Gap = RobotShape.PlateHalfGap, R = RobotShape.ReactionWheelRadius, Wide = RobotShape.ReactionWheelWidth;
        var axle = Z * RobotShape.DriveWheelRadius;
        var tilt = RobotShape.ReactionWheelTilt * Math.PI / 180;
        var (sin, cos) = (Math.Sin(tilt), Math.Cos(tilt));
        (Vector3D Hub, Vector3D Up, Vector3D Out, double Spin)[] wheels =
        [
            ((X * RobotShape.ReactionWheelOffset) + (Z * RobotShape.ReactionWheelHeight), (X * -sin) + (Z * cos), (X * cos) + (Z * sin), _spins[0].Angle),
            ((X * -RobotShape.ReactionWheelOffset) + (Z * RobotShape.ReactionWheelHeight), (X * sin) + (Z * cos), (X * -cos) + (Z * sin), _spins[1].Angle),
        ];
        double Depth(Vector3D p) => Vector3D.DotProduct(body(p), view.Camera.Toward);
        var near = Depth(Y) >= Depth(-Y) ? 1 : -1; // the plate towards the viewer: 1 is the robot's left one

        if (near < 0)
        {
            DrawBelt(dc, view, body); // the belt is on the robot's left
        }

        foreach (var wheel in wheels.OrderBy(w => Depth(w.Hub)))
        {
            Slice(wheel, -near * R, -near * Gap);
        }

        DrawPlate(dc, view, body, -near * Gap);
        var between = new List<(double Depth, Action Draw)>
        {
            (Depth(axle), () => DrawWheel(dc, view, body, axle, X, Z, RobotShape.DriveWheelRadius, RobotShape.DriveRimRadius / RobotShape.DriveWheelRadius, RobotShape.DriveWheelWidth, 5, _spins[2].Angle, TyreShoulder)),
        };
        foreach (var wheel in wheels)
        {
            between.Add((Depth(wheel.Hub), () => Slice(wheel, -Gap, Gap)));
            between.Add((Depth(wheel.Hub + (wheel.Out * 20)), () => Motor(wheel.Hub + (wheel.Out * ((Wide / 2) + 2)), wheel.Up, wheel.Out)));
        }

        foreach (var part in between.OrderBy(p => p.Depth))
        {
            part.Draw();
        }

        DrawPlate(dc, view, body, near * Gap);
        if (near > 0)
        {
            DrawBelt(dc, view, body);
        }

        foreach (var wheel in wheels.OrderBy(w => Depth(w.Hub)))
        {
            Slice(wheel, near * Gap, near * R);
        }

        DrawBoard(dc, view, body, near);

        // The part of a reaction wheel between two distances from the middle of the robot: a wheel passes through both plates.
        void Slice((Vector3D Hub, Vector3D Up, Vector3D Out, double Spin) wheel, double from, double to)
        {
            var corners = new List<Point>(8);
            foreach (var across in new[] { from, to })
            {
                foreach (var along in new[] { -R - 2, R + 2 })
                {
                    foreach (var through in new[] { -Wide, Wide })
                    {
                        corners.Add(view.At(body(wheel.Hub + (Y * across) + (wheel.Up * along) + (wheel.Out * through))));
                    }
                }
            }

            dc.PushClip(View.Polygon(Hull([.. corners])));
            DrawWheel(dc, view, body, wheel.Hub, Y, wheel.Up, R, 0.8, Wide, 3, wheel.Spin);
            dc.Pop();
        }

        // A reaction wheel's motor: a can at its hub, on the wheel's outer side.
        void Motor(Vector3D from, Vector3D up, Vector3D along)
        {
            Point[] End(double at) => [.. Ring(from + (along * at), Y, up, MotorRadius, 32).Select(p => view.At(body(p)))];
            var (inner, outer) = (End(0), End(MotorLength));
            dc.DrawGeometry(WheelSide, new Pen(BodyEdge, 1), View.Polygon(Hull([.. inner, .. outer])));
            dc.DrawGeometry(null, new Pen(BodyEdge, 1), View.Polygon(Depth(along) - Depth(default) >= 0 ? outer : inner));
        }
    }

    /// <summary>One side plate: the lower corners and the upper front corner cut, a step at the upper rear for the board, and the two openings the reaction wheels and their motors sit in.</summary>
    private void DrawPlate(DrawingContext dc, View view, Func<Vector3D, Vector3D> body, double y)
    {
        const double L = RobotShape.PlateHalfLength, Low = RobotShape.PlateBottom, Top = RobotShape.PlateTop, Cut = RobotShape.PlateCornerCut;
        const double Foot = RobotShape.PlateFootCutLength, Rise = RobotShape.PlateFootCutHeight, Step = RobotShape.PlateNotchLength, Depth = RobotShape.PlateNotchDepth;
        Geometry Shape(IEnumerable<(double X, double Z)> points) => View.Polygon([.. points.Select(p => view.At(body(new Vector3D(p.X, y, p.Z))))]);
        var plate = Shape([(L - Foot, Low), (-L + Foot, Low), (-L, Low + Rise), (-L, Top - Depth), (-L + Step, Top - Depth), (-L + Step, Top), (L - Cut, Top), (L, Top - Cut), (L, Low + Rise)]);
        foreach (var side in new[] { 1, -1 })
        {
            plate = Geometry.Combine(plate, Shape(Opening(side)), GeometryCombineMode.Exclude, null);
        }

        dc.DrawGeometry(Body, new Pen(BodyEdge, 1.25), plate);
    }

    /// <summary>The opening in a side plate for one reaction wheel (1: A, in front): a slot the disc passes through, and beside it the window its motor sits in. As model/build_robot.py cuts it.</summary>
    internal static IEnumerable<(double X, double Z)> Opening(int side)
    {
        var tilt = RobotShape.ReactionWheelTilt * Math.PI / 180;
        var (hubX, hubZ) = (side * RobotShape.ReactionWheelOffset, RobotShape.ReactionWheelHeight);
        var (along, outward) = ((X: -side * Math.Sin(tilt), Z: Math.Cos(tilt)), (X: side * Math.Cos(tilt), Z: Math.Sin(tilt)));
        var reach = RobotShape.PlateHalfGap - (RobotShape.PlateThickness / 2);
        var half = Math.Sqrt((RobotShape.ReactionWheelRadius * RobotShape.ReactionWheelRadius) - (reach * reach)) + 3;
        var slot = (RobotShape.ReactionWheelWidth / 2) + 2;
        var (window, far) = (MotorRadius - 3, slot + MotorLength + 2);
        (double U, double V)[] shape = [(-half, -slot), (half, -slot), (half, slot), (window, slot), (window, far), (-window, far), (-window, slot), (-half, slot)];
        return shape.Select(p => (hubX + (p.U * along.X) + (p.V * outward.X), hubZ + (p.U * along.Z) + (p.V * outward.Z)));
    }

    /// <summary>The belt outside the left plate: the pulley on the wheel's axle, the small one on the motor above it. A line on each shows the drive wheel's turning: the plates hide its hub.</summary>
    private void DrawBelt(DrawingContext dc, View view, Func<Vector3D, Vector3D> body)
    {
        var (low, high) = ((Z * RobotShape.DriveWheelRadius) + (Y * BeltOut), (Z * DriveMotorHeight) + (Y * BeltOut));
        Point[] Loop(Vector3D centre, double radius) => [.. Ring(centre, X, Z, radius, 32).Select(p => view.At(body(p)))];
        dc.DrawGeometry(null, Round(Wheel, Math.Max(1.5, 2.6 * view.Scale)), View.Polygon(Hull([.. Loop(low, WheelPulley + 1.5), .. Loop(high, MotorPulley + 1.5)])));
        foreach (var (centre, radius, turns) in new[] { (low, WheelPulley, 1.0), (high, MotorPulley, PulleyRatio) })
        {
            dc.DrawGeometry(Floor, new Pen(BodyEdge, 1.25), View.Polygon(Loop(centre, radius)));
            var angle = _spins[2].Angle * turns * Math.PI / 180;
            var mark = ((X * Math.Sin(angle)) + (Z * Math.Cos(angle))) * (radius * 0.8);
            dc.DrawLine(Round(Wheel, Math.Max(1.5, 2 * view.Scale)), view.At(body(centre - (mark * 0.25))), view.At(body(centre + mark)));
        }
    }

    /// <summary>The control board on top, in the step at the back of the plates: wider than the two plates, on four posts.</summary>
    private void DrawBoard(DrawingContext dc, View view, Func<Vector3D, Vector3D> body, int near)
    {
        const double From = -RobotShape.PlateHalfLength + 5, To = -RobotShape.PlateHalfLength + RobotShape.PlateNotchLength - 5, Half = RobotShape.PlateHalfGap + 14;
        const double Seat = RobotShape.PlateTop - RobotShape.PlateNotchDepth, Under = RobotShape.PlateTop - 30, Over = RobotShape.PlateTop - 15;
        var post = Round(BodyEdge, Math.Max(1.5, 2.5 * view.Scale));
        foreach (var x in new[] { From + 6, To - 6 })
        {
            var foot = new Vector3D(x, near * RobotShape.PlateHalfGap, Seat);
            dc.DrawLine(post, view.At(body(foot)), view.At(body(foot + (Z * (Under - Seat)))));
        }

        Point[] Face(double z) => [.. new[] { (From, -Half), (To, -Half), (To, Half), (From, Half) }.Select(p => view.At(body(new Vector3D(p.Item1, p.Item2, z))))];
        var (under, upper) = (Face(Under), Face(Over));
        dc.DrawGeometry(BodyEdge, null, View.Polygon(Hull([.. under, .. upper])));
        dc.DrawGeometry(WheelSide, new Pen(BodyEdge, 1), View.Polygon(Vector3D.DotProduct(body(Z) - body(default), view.Camera.Toward) >= 0 ? upper : under));
    }
    /// <summary>
    /// A wheel as a ring with spokes: its edge, the face towards the viewer, the hole one can see through, and the
    /// spokes turned by <paramref name="spin"/> degrees. <paramref name="u"/> and <paramref name="v"/> span its plane.
    /// </summary>
    /// <summary>How far out the drive wheel's tyre still is at its two sides, as a share of its radius: it is round in section, like a small bicycle tyre.</summary>
    internal const double TyreShoulder = 0.82;

    private void DrawWheel(DrawingContext dc, View view, Func<Vector3D, Vector3D> body, Vector3D centre, Vector3D u, Vector3D v, double radius, double inner, double width, int spokes, double spin, double shoulder = 1)
    {
        var axis = Vector3D.CrossProduct(u, v);
        var facing = Vector3D.DotProduct(body(axis) - body(default), view.Camera.Toward) >= 0 ? 1 : -1;
        var (front, back) = (centre + (axis * (facing * width / 2)), centre - (axis * (facing * width / 2)));
        Point[] Loop(Vector3D c, double r) => [.. Ring(c, u, v, r).Select(p => view.At(body(p)))];

        // A flat wheel is a short cylinder. A tyre that is round in section is widest in the middle and falls away to both sides.
        var frontOuter = Loop(front, radius * shoulder);
        var frontInner = View.Polygon(Loop(front, radius * inner));
        var through = Geometry.Combine(frontInner, View.Polygon(Loop(back, radius * inner)), GeometryCombineMode.Intersect, null);
        Point[] outline = shoulder < 1 ? [.. frontOuter, .. Loop(centre, radius), .. Loop(back, radius * shoulder)] : [.. frontOuter, .. Loop(back, radius)];
        var solid = Geometry.Combine(View.Polygon(Hull(outline)), through, GeometryCombineMode.Exclude, null);
        dc.DrawGeometry(WheelSide, null, solid);
        dc.DrawGeometry(Wheel, null, Geometry.Combine(View.Polygon(frontOuter), frontInner, GeometryCombineMode.Exclude, null));

        var pen = Round(Wheel, Math.Max(1.5, radius * 0.09 * view.Scale));
        var hub = view.At(body(front));
        for (var i = 0; i < spokes; i++)
        {
            var angle = (spin + (i * 360.0 / spokes)) * Math.PI / 180;
            var rim = front + (((u * Math.Sin(angle)) + (v * Math.Cos(angle))) * (radius * (inner + 0.04)));
            dc.DrawLine(pen, hub, view.At(body(rim)));
        }

        dc.DrawGeometry(Wheel, null, View.Polygon(Loop(front, radius * 0.2)));
    }

    // ---- what the motors do: one arrow for each axis --------------------------------------------------------

    private void DrawArrows(DrawingContext dc, View view, Func<Vector3D, Vector3D> body)
    {
        var side = Y * (RobotShape.PlateHalfGap + 26); // outside the belt
        Arrow(dc, view, body, (Z * RobotShape.DriveWheelRadius) + side, Z, X, RobotShape.DriveWheelRadius + 15, _shown[3], Pitch, PitchSoft);
        Arrow(dc, view, body, Z * (RobotShape.PlateTop - 50), Z, Y, 64, _shown[2], Roll, RollSoft); // over the top of the plates
        Arrow(dc, view, body, Z * TurnHeight, view.Camera.Nearest, Vector3D.CrossProduct(Z, view.Camera.Nearest), TurnRadius, _shown[4], Yaw, YawSoft);
    }

    private const double TurnHeight = RobotShape.PlateTop + 30;
    private const double TurnRadius = 46;

    /// <summary>
    /// An arc about <paramref name="centre"/>, starting in the direction <paramref name="start"/> and turning towards
    /// <paramref name="positive"/>: its track, a tick at nothing, and the arrow as long as the push's share.
    /// </summary>
    private static void Arrow(DrawingContext dc, View view, Func<Vector3D, Vector3D> body, Vector3D centre, Vector3D start, Vector3D positive, double radius, double share, Brush colour, Brush soft)
    {
        Point On(double degrees, double r)
        {
            var a = degrees * Math.PI / 180;
            return view.At(body(centre + (((start * Math.Cos(a)) + (positive * Math.Sin(a))) * r)));
        }

        Point[] Arc(double from, double to)
        {
            var steps = Math.Max(2, (int)Math.Ceiling(Math.Abs(to - from) / 5));
            return [.. Enumerable.Range(0, steps + 1).Select(i => On(from + ((to - from) * i / steps), radius))];
        }

        var width = Math.Max(3, 3.3 * view.Scale);
        dc.DrawGeometry(null, Round(soft, width), View.Line(Arc(-FullSweep, FullSweep)));
        dc.DrawLine(Round(colour, 1.5), On(0, radius - 6), On(0, radius + 6));
        var sweep = share * FullSweep;
        if (Math.Abs(sweep) < SmallestSweep)
        {
            return;
        }

        var arc = Arc(0, sweep);
        dc.DrawGeometry(null, Round(colour, width), View.Line(arc));
        var (tip, before) = (arc[^1], arc[^2]);
        var along = tip - before;
        along.Normalize();
        var across = new Vector(-along.Y, along.X);
        var head = width * 2.1;
        dc.DrawGeometry(colour, null, View.Polygon([tip + (along * head), tip + (across * head * 0.8), tip - (across * head * 0.8)]));
    }

    // ---- names: every colour is said in words ---------------------------------------------------------------

    private void DrawNames(DrawingContext dc, View view, Func<Vector3D, Vector3D> body)
    {
        var size = LabelFontSize;
        var (forward, up) = (RobotShape.PlateHalfLength + 36, RobotShape.ReactionWheelHeight + 16); // outside the plates, level with each wheel's motor
        Centred("A", body((X * forward) + (Z * up)), Plumb, bold: true);
        Centred("B", body((X * -forward) + (Z * up)), Plumb, bold: true);
        Outward("Sideways", Y * (FloorRadius + 6), Roll);
        Outward("Front to back", X * ((FloorRadius + 6) * Math.Sign(view.Camera.Nearest.X)), Pitch); // at the near end of its line
        Centred("Turning", body(Z * (PlumbTop + 4)), Yaw, bold: true, lift: true);

        void Centred(string words, Vector3D where, Brush colour, bool bold, bool lift = false)
        {
            var text = view.Text(words, size, colour, this, bold);
            var at = view.At(where);
            dc.DrawText(text, new Point(Math.Clamp(at.X - (text.Width / 2), 0, Math.Max(0, RenderSize.Width - text.Width)), Math.Max(0, at.Y - (lift ? text.Height : text.Height / 2))));
        }

        void Outward(string words, Vector3D where, Brush colour)
        {
            var text = view.Text(words, size, colour, this, bold: true);
            var at = view.At(where);
            var x = at.X < RenderSize.Width / 2 ? at.X - text.Width : at.X;
            dc.DrawText(text, new Point(Math.Clamp(x, 0, Math.Max(0, RenderSize.Width - text.Width)), Math.Min(at.Y + 2, RenderSize.Height - text.Height)));
        }
    }

    // ---- geometry -------------------------------------------------------------------------------------------

    private static Pen Round(Brush brush, double width) => new(brush, width) { StartLineCap = PenLineCap.Round, EndLineCap = PenLineCap.Round, LineJoin = PenLineJoin.Round };

    /// <summary>A circle about <paramref name="centre"/> in the plane of <paramref name="u"/> and <paramref name="v"/>.</summary>
    private static IEnumerable<Vector3D> Ring(Vector3D centre, Vector3D u, Vector3D v, double radius, int points = 56)
    {
        for (var i = 0; i < points; i++)
        {
            var a = i * 2 * Math.PI / points;
            yield return centre + (((u * Math.Cos(a)) + (v * Math.Sin(a))) * radius);
        }
    }

    /// <summary>The outline round a set of points (Andrew's monotone chain).</summary>
    internal static Point[] Hull(Point[] points)
    {
        var sorted = points.OrderBy(p => p.X).ThenBy(p => p.Y).ToArray();
        if (sorted.Length < 3)
        {
            return sorted;
        }

        var hull = new List<Point>(sorted.Length * 2);
        for (var pass = 0; pass < 2; pass++)
        {
            var start = hull.Count;
            foreach (var p in pass == 0 ? sorted : sorted.Reverse())
            {
                while (hull.Count >= start + 2 && Cross(hull[^2], hull[^1], p) <= 0)
                {
                    hull.RemoveAt(hull.Count - 1);
                }

                hull.Add(p);
            }

            hull.RemoveAt(hull.Count - 1);
        }

        return [.. hull];

        static double Cross(Point o, Point a, Point b) => ((a.X - o.X) * (b.Y - o.Y)) - ((a.Y - o.Y) * (b.X - o.X));
    }

    /// <summary>The picture's space laid onto the element: millimetres to pixels, the floor's point below the middle.</summary>
    private readonly struct View(Camera camera, (Vector Offset, double Shrink) room, Size size, double pixelsPerDip)
    {
        public Camera Camera => camera;

        public Vector Offset => room.Offset;

        public double Scale { get; } = Math.Min(size.Width / ModelWidth, size.Height / ModelHeight) * room.Shrink;

        public Point At(Vector3D p)
        {
            var flat = camera.Flat(p);
            return new Point((size.Width / 2) + ((flat.X + room.Offset.X) * Scale), (size.Height / 2) + ((flat.Y + room.Offset.Y + ModelMiddle) * Scale));
        }

        public Geometry Loop(IEnumerable<Vector3D> points)
        {
            var view = this;
            return Polygon([.. points.Select(view.At)]);
        }

        public static Geometry Polygon(Point[] points) => Path(points, closed: true);

        public static Geometry Line(Point[] points) => Path(points, closed: false);

        public FormattedText Text(string words, double fontSize, Brush colour, FrameworkElement owner, bool bold = false)
        {
            var family = (FontFamily)owner.GetValue(System.Windows.Documents.TextElement.FontFamilyProperty);
            var face = new Typeface(family, FontStyles.Normal, bold ? FontWeights.SemiBold : FontWeights.Normal, FontStretches.Normal);
            return new FormattedText(words, CultureInfo.CurrentUICulture, FlowDirection.LeftToRight, face, fontSize, colour, pixelsPerDip);
        }

        private static Geometry Path(Point[] points, bool closed)
        {
            var geometry = new StreamGeometry();
            using (var context = geometry.Open())
            {
                context.BeginFigure(points[0], isFilled: closed, isClosed: closed);
                context.PolyLineTo(points[1..], isStroked: true, isSmoothJoin: true);
            }

            geometry.Freeze();
            return geometry;
        }
    }

    private sealed class Peer(RobotScene owner) : FrameworkElementAutomationPeer(owner)
    {
        protected override AutomationControlType GetAutomationControlTypeCore() => AutomationControlType.Image;

        protected override string GetClassNameCore() => nameof(RobotScene);

        protected override string GetNameCore() => base.GetNameCore() is { Length: > 0 } name ? name : "The robot, drawn";

        protected override string GetHelpTextCore() => owner.Axes?.Spoken ?? "No live readings.";

        protected override bool IsContentElementCore() => true;

        protected override bool IsControlElementCore() => true;
    }
}
