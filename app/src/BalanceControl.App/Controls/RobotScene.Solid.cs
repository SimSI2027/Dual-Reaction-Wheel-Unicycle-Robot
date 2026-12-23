using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Media3D;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Controls;

/// <summary>
/// The same picture with the robot as a solid model (<see cref="RobotModel"/>) between the floor and the arrows: two side plates, clear reaction wheels like a roof, the belt, the board.
/// It is seen through the same camera as the lines, so everything drawn round it fits. Each wheel turns as fast as the real one, and what is faster
/// than an eye or a screen can follow is smeared as a camera would smear it. A contrast theme keeps the lines.
/// </summary>
public sealed partial class RobotScene
{
    public static readonly DependencyProperty SolidProperty = DependencyProperty.Register(
        nameof(Solid), typeof(bool), typeof(RobotScene), new FrameworkPropertyMetadata(false, (d, _) => ((RobotScene)d).UseSolid()));

    public static readonly DependencyProperty MomentProperty = DependencyProperty.Register(
        nameof(Moment), typeof(TrackMoment), typeof(RobotScene), new FrameworkPropertyMetadata(null, (d, e) => ((RobotScene)d).Show((TrackMoment?)e.NewValue)));

    /// <summary>The smear is made of this many pictures of the marks, one beside the other over the way they went in one picture's time.</summary>
    internal const int Ghosts = 10;

    /// <summary>Marks that went less far than this in one picture are drawn once.</summary>
    private const double SharpWithin = 5;

    private const double PictureTime = 1 / 60.0;

    /// <summary>The two pulleys: the motor's turns twice for each turn of the wheel (16 and 8 mm in model/dimensions.json).</summary>
    private const double PulleyRatio = 2;

    private static readonly Vector3D OwnAxis = new(0, 0, 1);

    private readonly DrawingVisual _over = new();
    private SolidRobot? _solid;

    /// <summary>The robot as a solid model instead of lines.</summary>
    public bool Solid { get => (bool)GetValue(SolidProperty); set => SetValue(SolidProperty, value); }

    /// <summary>A moment of a recorded run: the wheels then stand at the angles they had, whatever happened between two pictures. Null: live readings.</summary>
    public TrackMoment? Moment { get => (TrackMoment?)GetValue(MomentProperty); set => SetValue(MomentProperty, value); }

    /// <summary>The angle a wheel of the solid model stands at, in degrees: 0 reaction wheel A, 1 reaction wheel B, 2 the drive wheel.</summary>
    internal double SolidAngle(int wheel) => _solid?.Angles[wheel] ?? 0;

    /// <summary>Where the model is in the picture, corner by corner: WPF itself only knows a box round it.</summary>
    internal Rect SolidBounds() => _solid?.Bounds() ?? Rect.Empty;

    /// <summary>How many pictures of a reaction wheel's marks are drawn now: 1 while it is slow enough to see them.</summary>
    internal int SmearOf(int wheel) => _solid?.Smear[wheel] ?? 0;

    protected override int VisualChildrenCount => _solid is null ? 0 : 2;

    protected override Visual GetVisualChild(int index) => _solid is null ? throw new ArgumentOutOfRangeException(nameof(index)) : index == 0 ? _solid.Visual : _over;

    private void UseSolid()
    {
        if (Solid == _solid is not null)
        {
            return;
        }

        if (Solid)
        {
            _solid = new SolidRobot(RobotModel.Shared);
            AddVisualChild(_solid.Visual);
            AddVisualChild(_over);
        }
        else
        {
            RemoveVisualChild(_solid!.Visual);
            RemoveVisualChild(_over);
            _solid = null;
        }

        InvalidateVisual();
    }

    private void Show(TrackMoment? moment)
    {
        if (moment is null)
        {
            Follow(Axes);
            return;
        }

        StopClock();
        Aim(moment.Axes);
        _target.CopyTo(_shown, 0); // a recording is asked for any moment: nothing glides towards it
        if (_solid is not null && Motion.Enabled)
        {
            _solid.Turn([moment.Turns.A * 360, moment.Turns.B * 360, moment.Turns.Drive * 360], [moment.Rates.A, moment.Rates.B, moment.Rates.Drive]);
        }

        InvalidateVisual();
    }

    /// <summary>Live: the readings come five times a second, so each wheel goes on at the eased speed it was last seen at.</summary>
    private void TurnSolid(double seconds)
    {
        if (_solid is null)
        {
            return;
        }

        double[] rates = [_spins[0].Shown * RunTrack.ReactionTurnsPerUnit, _spins[1].Shown * RunTrack.ReactionTurnsPerUnit, _spins[2].Shown * RunTrack.DriveTurnsPerUnit];
        var step = Math.Clamp(seconds, 0, WheelSpin.LongestStep);
        _solid.Turn([.. rates.Select((rate, i) => _solid.Angles[i] + (rate * 360 * step))], rates);
    }

    /// <summary>The model with its lamps and its camera, and the few numbers that move it.</summary>
    private sealed class SolidRobot
    {
        private readonly Viewport3DVisual _view = new();
        private readonly OrthographicCamera _camera = new() { NearPlaneDistance = 1, FarPlaneDistance = 4000 };
        private readonly MatrixTransform3D _lean = new();
        private readonly Dictionary<string, AxisAngleRotation3D> _turns = [];
        private readonly AxisAngleRotation3D[][] _ghostTurns = [new AxisAngleRotation3D[Ghosts], new AxisAngleRotation3D[Ghosts]];
        private readonly ScaleTransform3D[][] _ghostSizes = [new ScaleTransform3D[Ghosts], new ScaleTransform3D[Ghosts]];
        private readonly List<(SolidColorBrush Brush, int Ghost)>[] _markBrushes = [[], []];
        private readonly Model3DGroup _clear = new();
        private readonly Model3DGroup[] _discs = [new(), new()];

        private readonly IReadOnlyList<RobotModel.Part> _parts;
        private readonly IReadOnlyDictionary<string, Matrix3D> _rest;

        public SolidRobot(RobotModel model)
        {
            (_parts, _rest) = (model.Parts, model.Rest);
            var body = new Model3DGroup { Transform = _lean };
            foreach (var name in RobotModel.Turning)
            {
                _turns[name] = new AxisAngleRotation3D(OwnAxis, 0);
            }

            foreach (var part in model.Parts.Where(p => !p.IsMark))
            {
                var seen = new GeometryModel3D(part.Mesh, Surface(new SolidColorBrush(part.Colour), part.IsMetal || part.Colour.A < 255));
                if (part.Owner.Length > 0)
                {
                    seen.Transform = Placed(new RotateTransform3D(_turns[part.Owner]), model.Rest[part.Owner]);
                }

                if (part.Colour.A < 255)
                {
                    seen.BackMaterial = seen.Material;
                    _discs[part.Owner == RobotModel.Turning[0] ? 0 : 1].Children.Add(seen); // clear: drawn last, the far wheel first
                }
                else
                {
                    body.Children.Add(seen);
                }
            }

            var marks = new Model3DGroup();
            for (var wheel = 0; wheel < 2; wheel++)
            {
                var owner = RobotModel.Turning[wheel];
                var parts = model.Parts.Where(p => p.IsMark && p.Owner == owner).ToList();
                for (var ghost = 0; ghost < Ghosts; ghost++)
                {
                    _ghostTurns[wheel][ghost] = new AxisAngleRotation3D(OwnAxis, 0);
                    _ghostSizes[wheel][ghost] = new ScaleTransform3D(ghost == 0 ? 1 : 0, ghost == 0 ? 1 : 0, ghost == 0 ? 1 : 0);
                    var one = new Model3DGroup();
                    foreach (var part in parts)
                    {
                        var brush = new SolidColorBrush(part.Colour); // each picture of the marks has brushes of its own: it fades by itself
                        _markBrushes[wheel].Add((brush, ghost));
                        one.Children.Add(new GeometryModel3D(part.Mesh, Surface(brush, part.IsMetal)));
                    }

                    one.Transform = Placed(new Transform3DGroup { Children = { _ghostSizes[wheel][ghost], new RotateTransform3D(_ghostTurns[wheel][ghost]) } }, model.Rest[owner]);
                    marks.Children.Add(one);
                }
            }

            body.Children.Add(marks);
            body.Children.Add(_clear);
            var all = new Model3DGroup();
            all.Children.Add(new AmbientLight(Color.FromRgb(0x66, 0x68, 0x6C)));
            all.Children.Add(new DirectionalLight(Color.FromRgb(0xC4, 0xC4, 0xC4), new Vector3D(-0.45, -0.55, -0.75)));
            all.Children.Add(new DirectionalLight(Color.FromRgb(0x4C, 0x52, 0x5C), new Vector3D(-0.6, 0.7, 0.1)));
            all.Children.Add(body);
            _view.Camera = _camera;
            _view.Children.Add(new ModelVisual3D { Content = all });
        }

        public Visual Visual => _view;

        /// <summary>Degrees since the picture began, not cut at 360: reaction wheel A, B, the drive wheel.</summary>
        public double[] Angles { get; private set; } = new double[3];

        public int[] Smear { get; } = [1, 1];

        public void Turn(double[] degrees, double[] turnsPerSecond)
        {
            Angles = degrees;
            for (var wheel = 0; wheel < 2; wheel++)
            {
                _turns[RobotModel.Turning[wheel]].Angle = degrees[wheel] % 360;
                var way = Math.Min(Math.Abs(turnsPerSecond[wheel]) * 360 * PictureTime, 360) * Math.Sign(turnsPerSecond[wheel]);
                var count = Math.Clamp((int)Math.Ceiling(Math.Abs(way) / SharpWithin), 1, Ghosts);
                Smear[wheel] = count;
                for (var ghost = 0; ghost < Ghosts; ghost++)
                {
                    _ghostTurns[wheel][ghost].Angle = (degrees[wheel] - (way * ghost / count)) % 360;
                    var size = ghost < count ? 1 : 0;
                    var scale = _ghostSizes[wheel][ghost];
                    (scale.ScaleX, scale.ScaleY, scale.ScaleZ) = (size, size, size);
                }

                // The picture where the wheel is now is the strongest and the ones behind it fade: the smear has a head, which shows the way it turns.
                // Together they stay a little stronger than one: a smear that can still be seen.
                foreach (var (brush, ghost) in _markBrushes[wheel])
                {
                    brush.Opacity = ghost < count ? Math.Pow(count, 0.3) * 2 * (count - ghost) / (count * (count + 1)) : 0;
                }
            }

            _turns[RobotModel.Turning[2]].Angle = degrees[2] % 360;
            _turns[RobotModel.Turning[3]].Angle = degrees[2] * PulleyRatio % 360;
        }

        /// <summary>The body as it leans, seen as the lines are seen.</summary>
        public void Place(in View view, Size size, double sideways, double frontToBack, bool live)
        {
            var (x, y, z) = (Lean(X, sideways, frontToBack), Lean(Y, sideways, frontToBack), Lean(Z, sideways, frontToBack));
            _lean.Matrix = new Matrix3D(x.X, x.Y, x.Z, 0, y.X, y.Y, y.Z, 0, z.X, z.Y, z.Z, 0, 0, 0, 0, 1);
            var middle = (view.Camera.Right * -view.Offset.X) + (view.Camera.Up * (view.Offset.Y + ModelMiddle));
            _camera.Position = (Point3D)(middle + (view.Camera.Toward * 2000));
            _camera.LookDirection = -view.Camera.Toward;
            _camera.UpDirection = view.Camera.Up;
            _camera.Width = size.Width / view.Scale;
            _view.Viewport = new Rect(size);
            _view.Opacity = live ? 1 : NoDataOpacity;

            // Light goes through both clear wheels only if the far one is drawn first. A is the one in front of the middle.
            var farFirst = Vector3D.DotProduct(x, view.Camera.Toward) >= 0 ? 1 : 0;
            if (_clear.Children.Count == 0 || !ReferenceEquals(_clear.Children[0], _discs[farFirst]))
            {
                _clear.Children = [_discs[farFirst], _discs[1 - farFirst]];
            }
        }

        public Rect Bounds()
        {
            var bounds = Rect.Empty;
            var right = Vector3D.CrossProduct(_camera.LookDirection, _camera.UpDirection);
            var scale = _view.Viewport.Width / _camera.Width;
            foreach (var part in _parts)
            {
                var place = part.Owner.Length == 0 ? Matrix3D.Identity : _rest[part.Owner];
                place.Append(_lean.Matrix);
                foreach (var corner in part.Mesh.Positions)
                {
                    var seen = place.Transform(corner) - _camera.Position;
                    bounds.Union(new Point(
                        (_view.Viewport.Width / 2) + (Vector3D.DotProduct(seen, right) * scale),
                        (_view.Viewport.Height / 2) - (Vector3D.DotProduct(seen, _camera.UpDirection) * scale)));
                }
            }

            return bounds;
        }

        private static Transform3DGroup Placed(Transform3D own, Matrix3D rest) => new() { Children = { own, new MatrixTransform3D(rest) } };

        private static MaterialGroup Surface(SolidColorBrush brush, bool shines)
        {
            var material = new MaterialGroup { Children = { new DiffuseMaterial(brush) } };
            if (shines)
            {
                material.Children.Add(new SpecularMaterial(new SolidColorBrush(Color.FromArgb(0x70, 0xFF, 0xFF, 0xFF)), 28));
            }

            return material;
        }
    }
}
