using System.Globalization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Automation.Peers;
using System.Windows.Documents;
using System.Windows.Media;
using System.Windows.Threading;
using BalanceControl.Core.Devices;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.App.Controls;

/// <summary>
/// The robot's wheels as an engineering drawing that lives: one true side view, and beside it each reaction wheel in its real shape.
/// <para>
/// <b>What is drawn.</b> In the middle the robot from its left side, the belt's side, the front on the left, to the scale of <see cref="RobotShape"/>: the
/// side plate with its openings, the two clear reaction wheels edge-on, leaning together like a roof, a motor at each hub, the drive wheel
/// with its round tyre between the plates (seen through the plate, as a drawing may), the belt from the small pulley on the drive motor
/// down to the white pulley on the wheel's axle, the control board in the step at the back. A clear wheel seen edge-on shows nothing of
/// its turning, so each one is drawn again beside the robot as one sees it along its axle, from its motor's side: wheel A from the front,
/// wheel B from behind. Our own drawing, made of lines in code.
/// </para>
/// <para>
/// <b>What moves, and only by the data</b> (<see cref="WheelMotion"/>): each wheel turns the way the real one does (a positive reading turns
/// a reaction wheel anticlockwise seen from its motor, and rolls the drive wheel forward) at its real speed; a fast wheel smears, as
/// it does to the eye. The belt, both pulleys and the marks on the floor run with the drive wheel. The body leans front to back with
/// the reading, drawn larger, and the drawing says by how much. The ring round a reaction wheel and the scale under the floor are the
/// speed; the arrow at each motor is its push. Between two pieces of data the picture glides; without data nothing moves.
/// </para>
/// <list type="bullet">
/// <item>the dashed part of a ring or scale is the warning band, the solid part beyond it is where the run is stopped, small ticks
/// outside are the firmware's own limits, and a tick across holds the peak;</item>
/// <item>with reduced motion (or while screenshots are taken) nothing turns: the arrows and the numbers say the same;</item>
/// <item>bands differ by dash and width as well as by colour, so high contrast loses nothing;</item>
/// <item>the clock that moves the picture runs only while the drawing is visible and the data has something that moves.</item>
/// </list>
/// </summary>
public sealed class WheelSchematic : FrameworkElement
{
    public static readonly DependencyProperty FrameProperty = DependencyProperty.Register(
        nameof(Frame), typeof(WheelsFrame), typeof(WheelSchematic), new FrameworkPropertyMetadata(null, OnFrameChanged));

    public static readonly DependencyProperty FeedProperty = DependencyProperty.Register(
        nameof(Feed), typeof(WheelMotion), typeof(WheelSchematic), new FrameworkPropertyMetadata(null, (d, _) => ((WheelSchematic)d).UpdateClock()));

    public static readonly DependencyProperty BodyProperty = Brush(nameof(Body), Brushes.Gray);
    public static readonly DependencyProperty SurfaceProperty = Brush(nameof(Surface), Brushes.WhiteSmoke);
    public static readonly DependencyProperty RotorProperty = Brush(nameof(Rotor), Brushes.RoyalBlue);
    public static readonly DependencyProperty TrackProperty = Brush(nameof(Track), Brushes.LightGray);
    public static readonly DependencyProperty WarnProperty = Brush(nameof(Warn), Brushes.Orange);
    public static readonly DependencyProperty StopProperty = Brush(nameof(Stop), Brushes.Firebrick);
    public static readonly DependencyProperty InkProperty = Brush(nameof(Ink), Brushes.Black);
    public static readonly DependencyProperty SubtleProperty = Brush(nameof(Subtle), Brushes.DimGray);

    public static readonly DependencyProperty ValueFontSizeProperty = DependencyProperty.Register(
        nameof(ValueFontSize), typeof(double), typeof(WheelSchematic), new FrameworkPropertyMetadata(20.0, FrameworkPropertyMetadataOptions.AffectsMeasure, OnLookChanged));

    public static readonly DependencyProperty LabelFontSizeProperty = DependencyProperty.Register(
        nameof(LabelFontSize), typeof(double), typeof(WheelSchematic), new FrameworkPropertyMetadata(12.0, OnLookChanged));

    /// <summary>The drawing is laid out on this grid and scaled to the width it gets; under it one line of text keeps its own size.</summary>
    internal const double DesignWidth = 780;
    internal const double DesignHeight = 420;

    /// <summary>Grid units for a millimetre of the robot.</summary>
    internal const double PerMillimetre = 1.3;

    /// <summary>Degrees from the top of a ring to its end, on each side.</summary>
    internal const double Sweep = 135;

    /// <summary>Half the length of the drive wheel's scale under the floor, in grid units: its full scale.</summary>
    internal const double FloorScale = 150;

    /// <summary>The body's lean is drawn this many times larger, and never further than <see cref="MostLean"/> degrees: the views beside it keep their room.</summary>
    internal const double LeanGain = LeanDrawing.Gain;
    internal const double MostLean = 16;

    /// <summary>A push's arrow reaches this many degrees at the full push; shorter ones grow with the square root, so that a small push still shows.</summary>
    internal const double PushSweep = 110;

    /// <summary>Copies of a reaction wheel's arms behind it: its smear when it is fast.</summary>
    internal const int Ghosts = 6;

    /// <summary>The smear is as long as the wheel's way in this many seconds: about two pictures.</summary>
    internal const double Exposure = 0.035;

    /// <summary>From here on (turns a second) the arms can no longer be told apart from picture to picture; by <see cref="Blurred"/> they are an even ring.</summary>
    internal const double Blurring = 6;
    internal const double Blurred = 12;

    /// <summary>The lean's scale is an arc about the drive wheel's axle, this far from it in grid units: just above the robot.</summary>
    private const double LeanRadius = 206;

    private const double MiddleX = DesignWidth / 2;
    private const double FloorY = 380;
    private const double FloorHalf = 165;
    private const double MarkEvery = 22;
    private const double NoDataOpacity = 0.45;
    private const double PlateOpacity = 0.8;
    private const double MotorRadius = 18;
    private const double MotorLength = 26;
    private const double WheelPulley = 16;
    private const double MotorPulley = 8;
    private const double DriveMotorHeight = 89;
    private const double DriveMotorRadius = 19;
    private const double PulleyRatio = WheelPulley / MotorPulley;
    private const double SlowEase = WheelSpin.Ease;
    private const double FastEase = 0.05;

    /// <summary>Wheel A's own view (in front, so on the left), wheel B's, and the drive wheel's axle in the side view, in grid units.</summary>
    internal static readonly Point[] Centres = [new(116, 134), new(664, 134), new(MiddleX, FloorY - (RobotShape.DriveWheelRadius * PerMillimetre))];

    /// <summary>Which way a positive reading turns each wheel as it is drawn: 1 clockwise. A and B are seen from their motors, the drive wheel from the robot's left.</summary>
    internal static readonly int[] Way = [-1, -1, -1];

    private static readonly string[] SeenFrom = ["seen from the front", "seen from behind"];

    private readonly VisualCollection _visuals;
    private readonly DrawingVisual _back = new();
    private readonly ContainerVisual _floorWindow = new();
    private readonly DrawingVisual _floor = new();
    private readonly ContainerVisual _body = new();
    private readonly DrawingVisual _inside = new();
    private readonly DrawingVisual _driveWheel = new();
    private readonly DrawingVisual _plate = new();
    private readonly DrawingVisual _bodyLive = new();
    private readonly DrawingVisual _pulley = new();
    private readonly DrawingVisual _motorPulley = new();
    private readonly DrawingVisual[][] _ghosts = [new DrawingVisual[Ghosts], new DrawingVisual[Ghosts]];
    private readonly RotateTransform[][] _ghostTurns = [new RotateTransform[Ghosts], new RotateTransform[Ghosts]];
    private readonly DrawingVisual[] _blurs = [new(), new()];
    private readonly DrawingVisual[] _arms = [new(), new()];
    private readonly DrawingVisual[] _tapes = [new(), new()];
    private readonly DrawingVisual _caps = new();
    private readonly DrawingVisual _live = new();
    private readonly DrawingVisual _text = new();
    private readonly RotateTransform[] _turns = [new(), new(), new()];
    private readonly RotateTransform _motorTurn = new();
    private readonly RotateTransform _leanTurn = new();
    private readonly TranslateTransform _floorSlide = new();
    private readonly WheelGlide[] _glides = [new(), new(), new()];
    private readonly double[] _push = new double[3];
    private readonly double[] _own = new double[3]; // without a feed: the way by the frame's own speeds
    private readonly List<Rect> _labels = [];
    private readonly DispatcherTimer _watch;
    private WheelMoment? _followed;
    private WheelMoment? _stood;
    private double _lean;
    private double? _leanRead;
    private string _leanText = string.Empty;
    private TimeSpan? _lastRender;
    private bool _ticking;
    private Size _size;
    private double _scale = 1;

    public WheelSchematic()
    {
        _visuals = new VisualCollection(this) { _back, _floorWindow, _body };
        _floorWindow.Children.Add(_floor);
        _floor.Transform = _floorSlide;
        foreach (var part in (Visual[])[_inside, _driveWheel, _plate, _bodyLive, _pulley, _motorPulley])
        {
            _body.Children.Add(part);
        }

        _body.Transform = _leanTurn;
        _driveWheel.Transform = _pulley.Transform = _turns[2];
        _motorPulley.Transform = _motorTurn;
        for (var wheel = 0; wheel < 2; wheel++)
        {
            _blurs[wheel].Opacity = 0;
            _visuals.Add(_blurs[wheel]);
            for (var ghost = Ghosts - 1; ghost >= 0; ghost--)
            {
                _ghosts[wheel][ghost] = new DrawingVisual { Transform = _ghostTurns[wheel][ghost] = new RotateTransform(), Opacity = 0 };
                _visuals.Add(_ghosts[wheel][ghost]);
            }

            _arms[wheel].Transform = _tapes[wheel].Transform = _turns[wheel];
            _visuals.Add(_arms[wheel]);
            _visuals.Add(_tapes[wheel]);
        }

        _visuals.Add(_caps);
        _visuals.Add(_live);
        _visuals.Add(_text);

        // While the picture stands, this looks now and then whether the data has begun to move: the fast data can, between two equal status lines.
        _watch = new DispatcherTimer(DispatcherPriority.Background) { Interval = TimeSpan.FromMilliseconds(200) };
        _watch.Tick += (_, _) =>
        {
            UpdateClock();
            if (!_ticking && !ReferenceEquals(Feed?.Now, _stood))
            {
                Stand(); // nothing turns, but a number on the drawing may have changed: the lean of a robot that lies
            }
        };
        Loaded += (_, _) => UpdateClock();
        Unloaded += (_, _) => StopClock(watch: false);
        IsVisibleChanged += (_, _) => UpdateClock();
    }

    public WheelsFrame? Frame { get => (WheelsFrame?)GetValue(FrameProperty); set => SetValue(FrameProperty, value); }

    /// <summary>Where the wheels are, by the data; without it the drawing goes by <see cref="Frame"/> alone.</summary>
    public WheelMotion? Feed { get => (WheelMotion?)GetValue(FeedProperty); set => SetValue(FeedProperty, value); }

    /// <summary>Outlines of the body.</summary>
    public Brush Body { get => (Brush)GetValue(BodyProperty); set => SetValue(BodyProperty, value); }

    /// <summary>The fill of the body.</summary>
    public Brush Surface { get => (Brush)GetValue(SurfaceProperty); set => SetValue(SurfaceProperty, value); }

    /// <summary>The reaction wheels, and the filled part of a ring or scale while calm.</summary>
    public Brush Rotor { get => (Brush)GetValue(RotorProperty); set => SetValue(RotorProperty, value); }

    /// <summary>The empty part of a ring or scale.</summary>
    public Brush Track { get => (Brush)GetValue(TrackProperty); set => SetValue(TrackProperty, value); }

    public Brush Warn { get => (Brush)GetValue(WarnProperty); set => SetValue(WarnProperty, value); }

    public Brush Stop { get => (Brush)GetValue(StopProperty); set => SetValue(StopProperty, value); }

    /// <summary>Numbers, arrows, ticks, the tyre and the belt.</summary>
    public Brush Ink { get => (Brush)GetValue(InkProperty); set => SetValue(InkProperty, value); }

    /// <summary>Names, peaks and centre lines.</summary>
    public Brush Subtle { get => (Brush)GetValue(SubtleProperty); set => SetValue(SubtleProperty, value); }

    public double ValueFontSize { get => (double)GetValue(ValueFontSizeProperty); set => SetValue(ValueFontSizeProperty, value); }

    public double LabelFontSize { get => (double)GetValue(LabelFontSizeProperty); set => SetValue(LabelFontSizeProperty, value); }

    /// <summary>True while the clock that moves the picture runs.</summary>
    internal bool IsAnimating => _ticking;

    /// <summary>The angle a wheel is drawn at, in degrees, clockwise: 0 reaction wheel A, 1 reaction wheel B, 2 the drive wheel.</summary>
    internal double RotorAngle(int wheel) => _turns[wheel].Angle;

    /// <summary>How fast a wheel is drawn turning, in turns a second, clockwise positive.</summary>
    internal double RotorRate(int wheel) => _glides[wheel].Rate * Way[wheel];

    /// <summary>How many copies of a reaction wheel's arms show behind it now.</summary>
    internal int Smear(int wheel) => _ghosts[wheel].Count(g => g.Opacity > 0.01);

    /// <summary>The body's lean as drawn, in degrees, positive towards the front: anticlockwise, to the left.</summary>
    internal double DrawnLean => -_leanTurn.Angle;

    /// <summary>How far the floor's marks have slid, in grid units: to the right while the wheel rolls forward.</summary>
    internal double FloorSlide => _scale > 0 ? _floorSlide.X / _scale : 0;

    /// <summary>Each motor's push as drawn, −1 to 1, in the direction of a positive reading.</summary>
    internal double DrawnPush(int wheel) => _push[wheel];

    /// <summary>Where each piece of text was drawn, for the test that none touches another.</summary>
    internal IReadOnlyList<Rect> Labels => _labels;

    /// <summary>How many pictures the clock has drawn, and what they cost on the screen's thread, in all and at most, in milliseconds: measured, not assumed.</summary>
    internal (long Pictures, double TotalMs, double MostMs) Cost { get; private set; }

    internal void ResetCost() => Cost = default;

    /// <summary>The motion setting changed (the screenshot run switches it): look again.</summary>
    internal void RefreshMotion() => UpdateClock();

    /// <summary>Where a reading sits on a ring, in degrees from the top, clockwise for positive readings; <see cref="Way"/> turns it for a wheel drawn the other way.</summary>
    internal static double DialAngle(double speed, int fullScale) =>
        fullScale <= 0 ? 0 : Math.Clamp(speed / fullScale, -1, 1) * Sweep;

    /// <summary>Where a reading sits on the scale under the floor, in grid units from its middle: forward to the left.</summary>
    internal static double FloorOffset(double speed, int fullScale) =>
        fullScale <= 0 ? 0 : Math.Clamp(speed / fullScale, -1, 1) * -FloorScale;

    /// <summary>A lean in degrees as the body is drawn.</summary>
    internal static double LeanShown(double lean) => Math.Clamp(lean * LeanGain, -MostLean, MostLean);

    /// <summary>How long an arrow is drawn for a push of −1 to 1, in degrees, with its sign.</summary>
    internal static double PushAngle(double push) => Math.CopySign(Math.Sqrt(Math.Min(Math.Abs(push), 1)), push) * PushSweep;

    /// <summary>The length of a wheel's smear in degrees, and how even it is (0: sharp arms with a tail, 1: a ring), for its turns a second.</summary>
    internal static (double Length, double Even) SmearOf(double turnsPerSecond)
    {
        var rate = Math.Abs(turnsPerSecond);
        var even = Math.Clamp((rate - Blurring) / (Blurred - Blurring), 0, 1);
        var tail = Math.Min(rate * 360 * Exposure, 110);
        return (tail + (((120.0 * Ghosts / (Ghosts + 1)) - tail) * even), even);
    }

    /// <summary>One step of the clock, as the screen's refresh calls it.</summary>
    internal void Step(double seconds)
    {
        seconds = Math.Clamp(seconds, 0, WheelSpin.LongestStep);
        var frame = Frame;
        var live = frame is { Live: true };
        var moment = live ? Feed?.Now : null;
        double[] turns = [_glides[0].Turns, _glides[1].Turns, _glides[2].Turns]; // without data a wheel stays where it is
        double[] speeds = [0, 0, 0];
        double[] push = [0, 0, 0];
        var ease = SlowEase;
        if (moment is not null)
        {
            var age = Feed!.Since(moment);
            var (at, speed) = (moment.TurnsAfter(age), moment.SpeedAfter(age));
            var fresh = age <= moment.Hold;
            ease = moment.Fast ? FastEase : SlowEase;
            for (var i = 0; i < 3; i++)
            {
                (turns[i], speeds[i], push[i]) = (at[i], speed[i], fresh ? moment.Push[i] : 0);
            }

            if (moment.Pitch is { } pitch)
            {
                _leanRead = BalanceRules.AngleChange(pitch, Feed.ZeroPitch);
            }
        }
        else if (live)
        {
            // No feed: the frame's own readings, and the way they add up to.
            double?[] read = [frame!.A.Speed, frame.B.Speed, frame.Drive.Speed];
            for (var i = 0; i < 3; i++)
            {
                speeds[i] = read[i] ?? 0;
                _own[i] += speeds[i] * (i == 2 ? Core.Recording.RunTrack.DriveTurnsPerUnit : Core.Recording.RunTrack.ReactionTurnsPerUnit) * seconds;
                turns[i] = _own[i];
            }
        }

        var first = !ReferenceEquals(moment, _followed) && (_followed is null || moment is null);
        _followed = moment;
        var blend = seconds > 0 ? 1 - Math.Exp(-seconds / ease) : 0;
        for (var i = 0; i < 3; i++)
        {
            // The feed began again, or the picture was away while the wheel went on: there at once. Catching up would be a turn the wheel never made.
            var perUnit = i == 2 ? Core.Recording.RunTrack.DriveTurnsPerUnit : Core.Recording.RunTrack.ReactionTurnsPerUnit;
            var behind = Math.Abs(turns[i] - _glides[i].Turns);
            if (first || behind > 2 + (3 * ease * perUnit * Math.Abs(speeds[i])))
            {
                _glides[i].Jump(turns[i], _glides[i].Speed);
            }

            _glides[i].Follow(turns[i], speeds[i], seconds, ease);
            _push[i] += (push[i] - _push[i]) * blend;
            if (Math.Abs(push[i] - _push[i]) < 0.004)
            {
                _push[i] = push[i];
            }
        }

        var lean = LeanShown(_leanRead ?? 0);
        _lean += (lean - _lean) * blend;
        if (Math.Abs(lean - _lean) < 0.01)
        {
            _lean = lean;
        }

        Show();
    }

    protected override int VisualChildrenCount => _visuals.Count;

    protected override Visual GetVisualChild(int index) => _visuals[index];

    protected override AutomationPeer OnCreateAutomationPeer() => new Peer(this);

    protected override Size MeasureOverride(Size availableSize)
    {
        var width = double.IsInfinity(availableSize.Width) ? DesignWidth : availableSize.Width;
        if (!double.IsInfinity(availableSize.Height))
        {
            width = Math.Min(width, Math.Max(0, availableSize.Height - LineBelow) * DesignWidth / DesignHeight);
        }

        return new Size(width, (width * DesignHeight / DesignWidth) + LineBelow);
    }

    protected override Size ArrangeOverride(Size finalSize)
    {
        // Here, and not when the size change is told later: the drawing is right in the first picture, and without a window too.
        if (finalSize != _size)
        {
            _size = finalSize;
            Redraw();
        }

        return finalSize;
    }

    /// <summary>The height of the line of text under the drawing: the drive wheel's name, number and peak.</summary>
    internal double LineBelow => Math.Ceiling(ValueFontSize * 1.4) + 6;

    private static DependencyProperty Brush(string name, Brush fallback) => DependencyProperty.Register(
        name, typeof(Brush), typeof(WheelSchematic), new FrameworkPropertyMetadata(fallback, OnLookChanged));

    private static void OnLookChanged(DependencyObject d, DependencyPropertyChangedEventArgs e) => ((WheelSchematic)d).Redraw();

    private static void OnFrameChanged(DependencyObject d, DependencyPropertyChangedEventArgs e)
    {
        var self = (WheelSchematic)d;
        var (before, now) = ((WheelsFrame?)e.OldValue, (WheelsFrame?)e.NewValue);
        if (before is null || now is null || before.A.Scale != now.A.Scale || before.Drive.Scale != now.Drive.Scale || before.Live != now.Live)
        {
            self.DrawBack();
            self.DrawTurning();
        }

        self.DrawText();
        self.UpdateClock();
        if (!self._ticking)
        {
            self.Stand();
        }

        if (UIElementAutomationPeer.FromElement(self) is { } peer && before?.Worst != now?.Worst)
        {
            // Only when a wheel changes its band: the numbers move all the time.
            peer.RaisePropertyChangedEvent(AutomationElementIdentifiers.HelpTextProperty, before?.Spoken ?? string.Empty, now?.Spoken ?? string.Empty);
        }
    }

    // ---- the clock ----------------------------------------------------------------------------------

    /// <summary>Whether the data has anything that moves, or the picture has not yet come to where the data is.</summary>
    private bool Moving()
    {
        if (_glides.Any(g => g.Moving))
        {
            return true;
        }

        if (Frame is not { Live: true } frame)
        {
            return _push.Any(p => p != 0);
        }

        if (Feed?.Now is not { } moment)
        {
            return frame.All.Any(w => w.Speed is not (null or 0));
        }

        var fresh = Feed.Since(moment) <= moment.Hold;
        var lean = moment.Pitch is { } pitch ? LeanShown(BalanceRules.AngleChange(pitch, Feed.ZeroPitch)) : _lean;
        return Math.Abs(lean - _lean) > 0.01
            || Enumerable.Range(0, 3).Any(i => (fresh && (moment.Speed[i] != 0 || Math.Abs(moment.Push[i] - _push[i]) > 0.004)) || (!fresh && _push[i] != 0));
    }

    private void UpdateClock()
    {
        if (!Motion.Enabled)
        {
            // Reduced motion: nothing turns. The arrows and numbers carry the direction and the speed.
            StopClock(watch: false);
            Stand();
            return;
        }

        var shown = IsLoaded && IsVisible;
        var wanted = shown && Moving();
        if (wanted && !_ticking)
        {
            _ticking = true;
            _lastRender = null;
            _watch.Stop();
            CompositionTarget.Rendering += OnRendering;
        }
        else if (!wanted)
        {
            StopClock(watch: shown);
        }
    }

    private void StopClock(bool watch)
    {
        if (_ticking)
        {
            _ticking = false;
            CompositionTarget.Rendering -= OnRendering;
        }

        _watch.IsEnabled = watch && Feed is not null;
    }

    private void OnRendering(object? sender, EventArgs e)
    {
        var at = ((RenderingEventArgs)e).RenderingTime;
        if (_lastRender == at)
        {
            return; // the event can come twice for one picture
        }

        var seconds = _lastRender is { } last ? (at - last).TotalSeconds : 0;
        _lastRender = at;
        var began = System.Diagnostics.Stopwatch.GetTimestamp();
        Step(seconds);
        var took = System.Diagnostics.Stopwatch.GetElapsedTime(began).TotalMilliseconds;
        Cost = (Cost.Pictures + 1, Cost.TotalMs + took, Math.Max(Cost.MostMs, took));
        if (!Moving())
        {
            StopClock(watch: true);
        }
    }

    /// <summary>Without the clock: every wheel stands at the angle it has, and the ring, the lean and the push are the data's, at once.</summary>
    private void Stand()
    {
        var frame = Frame;
        var live = frame is { Live: true };
        var moment = live ? Feed?.Now : null;
        var fresh = moment is not null && Feed!.Since(moment) <= moment.Hold;
        double?[] read = live ? [frame!.A.Speed, frame.B.Speed, frame.Drive.Speed] : [null, null, null];
        for (var i = 0; i < 3; i++)
        {
            _glides[i].Jump(_glides[i].Turns, read[i] ?? 0);
            _push[i] = fresh ? moment!.Push[i] : 0;
        }

        if (moment?.Pitch is { } pitch)
        {
            _leanRead = BalanceRules.AngleChange(pitch, Feed!.ZeroPitch);
        }

        _lean = LeanShown(_leanRead ?? 0);
        (_followed, _stood) = (null, Feed?.Now);
        Show();
    }

    // ---- what a picture shows -----------------------------------------------------------------------

    /// <summary>Puts every moving part where the numbers have it. Only this is done sixty times a second.</summary>
    private void Show()
    {
        var still = !Motion.Enabled;
        _leanTurn.Angle = -_lean;
        var drive = still ? 0 : _glides[2].Turns;
        _turns[2].Angle = Degrees(drive * Way[2]);
        _motorTurn.Angle = Degrees(drive * PulleyRatio * Way[2]);
        var travel = drive * 2 * Math.PI * RobotShape.DriveWheelRadius * PerMillimetre;
        _floorSlide.X = Wrap(travel, MarkEvery * 5) * _scale;
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var angle = Degrees(still ? 0 : _glides[wheel].Turns * Way[wheel]);
            _turns[wheel].Angle = angle;
            var rate = still ? 0 : _glides[wheel].Rate * Way[wheel];
            var (length, even) = SmearOf(rate);
            var strength = Math.Clamp(length / 40, 0, 1);

            // Slow: sharp arms. Faster: a soft tail behind each arm. Too fast for the eye: the arms go, and an even haze is left, as on the real wheel.
            _arms[wheel].Opacity = 1 - (0.5 * Math.Clamp(length / 110, 0, 1)) - (0.38 * even);
            _blurs[wheel].Opacity = even;
            _tapes[wheel].Opacity = Math.Clamp(1 - ((Math.Abs(rate) - 1.5) / 4.5), 0, 1);
            for (var ghost = 0; ghost < Ghosts; ghost++)
            {
                var share = (ghost + 1.0) / (Ghosts + 1);
                _ghostTurns[wheel][ghost].Angle = angle - (Math.Sign(rate) * length * (ghost + 1) / Ghosts);
                var tail = 0.7 * strength * (1 - share);
                _ghosts[wheel][ghost].Opacity = length < 2 ? 0 : tail + ((0.35 - tail) * even);
            }
        }

        DrawBodyLive();
        DrawLive();
    }

    private static double Degrees(double turns) => Wrap(turns, 1) * 360;

    private static double Wrap(double value, double period) => ((value % period) + period) % period;

    // ---- drawing --------------------------------------------------------------------------------------

    private void Redraw()
    {
        _scale = _size.Width / DesignWidth;
        if (_scale <= 0)
        {
            return;
        }

        var axle = At(Centres[2]);
        (_turns[2].CenterX, _turns[2].CenterY) = (axle.X, axle.Y);
        (_leanTurn.CenterX, _leanTurn.CenterY) = (axle.X, axle.Y);
        var shaft = Side(0, DriveMotorHeight);
        (_motorTurn.CenterX, _motorTurn.CenterY) = (shaft.X, shaft.Y);
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var c = At(Centres[wheel]);
            (_turns[wheel].CenterX, _turns[wheel].CenterY) = (c.X, c.Y);
            foreach (var turn in _ghostTurns[wheel])
            {
                (turn.CenterX, turn.CenterY) = (c.X, c.Y);
            }
        }

        _floorWindow.Clip = new RectangleGeometry(new Rect(At(MiddleX - FloorHalf, FloorY), At(MiddleX + FloorHalf, FloorY + 16)));
        DrawBack();
        DrawFloor();
        DrawInside();
        DrawPlate();
        DrawTurning();
        DrawCaps();
        DrawText();
        Show();
    }

    private Point At(Point design) => new(design.X * _scale, design.Y * _scale);

    private Point At(double x, double y) => new(x * _scale, y * _scale);

    /// <summary>A point of the robot in the side view, millimetres: forward to the left, up from the floor.</summary>
    private Point Side(double forward, double up) => At(MiddleX - (forward * PerMillimetre), FloorY - (up * PerMillimetre));

    /// <summary>Millimetres of the robot as a length in the picture.</summary>
    private double Mm(double millimetres) => millimetres * PerMillimetre * _scale;

    private Pen Line(Brush brush, double width, bool round = true)
    {
        var pen = new Pen(brush, Math.Max(0.75, width * _scale));
        if (round)
        {
            pen.StartLineCap = pen.EndLineCap = PenLineCap.Round;
            pen.LineJoin = PenLineJoin.Round;
        }

        pen.Freeze();
        return pen;
    }

    /// <summary>A centre line, as a drawing has them: long dash, short dash.</summary>
    private Pen Chain()
    {
        var pen = new Pen(Subtle, Math.Max(0.75, 0.9 * _scale)) { DashStyle = new DashStyle([11, 3.5, 2, 3.5], 0) };
        pen.Freeze();
        return pen;
    }

    /// <summary>One brush a share of the way to another: a shade made of the page's own two colours.</summary>
    private static Brush Shade(Brush from, Brush to, double share)
    {
        if (from is not SolidColorBrush a || to is not SolidColorBrush b)
        {
            return from;
        }

        byte Mix(byte x, byte y) => (byte)Math.Round(x + ((y - x) * share));
        var brush = new SolidColorBrush(Color.FromArgb(Mix(a.Color.A, b.Color.A), Mix(a.Color.R, b.Color.R), Mix(a.Color.G, b.Color.G), Mix(a.Color.B, b.Color.B)));
        brush.Freeze();
        return brush;
    }

    /// <summary>A round part seen from its side: lighter along its middle, darker towards both edges.</summary>
    private Brush Round(Point from, Point to)
    {
        if (Surface is not SolidColorBrush || Body is not SolidColorBrush)
        {
            return Surface;
        }

        Color At(double share) => ((SolidColorBrush)Shade(Surface, Body, share)).Color;
        var brush = new LinearGradientBrush { MappingMode = BrushMappingMode.Absolute, StartPoint = from, EndPoint = to };
        brush.GradientStops.Add(new GradientStop(At(0.34), 0));
        brush.GradientStops.Add(new GradientStop(At(0.02), 0.34));
        brush.GradientStops.Add(new GradientStop(At(0.1), 0.62));
        brush.GradientStops.Add(new GradientStop(At(0.42), 1));
        brush.Freeze();
        return brush;
    }

    private static Geometry Polygon(IEnumerable<Point> points, bool closed = true)
    {
        var geometry = new StreamGeometry();
        using (var g = geometry.Open())
        {
            var first = true;
            foreach (var p in points)
            {
                if (first)
                {
                    g.BeginFigure(p, true, closed);
                    first = false;
                }
                else
                {
                    g.LineTo(p, true, true);
                }
            }
        }

        geometry.Freeze();
        return geometry;
    }

    private void DrawBack()
    {
        using var dc = _back.RenderOpen();
        if (_scale <= 0)
        {
            return;
        }

        // The whole area takes the mouse (a tooltip) and gives the layout its size.
        dc.DrawRectangle(Brushes.Transparent, null, new Rect(0, 0, _size.Width, _size.Height));

        // The floor, and above the robot the scale its lean is read on: a tick for every degree, drawn as much larger as the body's lean is.
        dc.DrawLine(Line(Body, 1.6), At(MiddleX - FloorHalf, FloorY), At(MiddleX + FloorHalf, FloorY));
        var axle = At(Centres[2]);
        var most = (int)(MostLean / LeanGain);
        dc.DrawGeometry(null, Line(Track, 1.2), Arc(axle, LeanRadius * _scale, -MostLean, MostLean));
        for (var degree = -most; degree <= most; degree++)
        {
            var reach = degree == 0 ? 7 : 3.5;
            dc.DrawLine(Line(Body, degree == 0 ? 1.4 : 1), Polar(axle, (LeanRadius - reach) * _scale, degree * LeanGain), Polar(axle, (LeanRadius + reach) * _scale, degree * LeanGain));
        }

        var frame = Frame;
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var c = At(Centres[wheel]);
            var r = Mm(RobotShape.ReactionWheelRadius);
            DrawDial(dc, c, r, frame?.A.Scale);

            // Behind the clear wheel: the two side plates it passes through, seen on edge.
            dc.PushClip(new EllipseGeometry(c, r, r));
            dc.PushOpacity(0.55);
            foreach (var side in (ReadOnlySpan<int>)[-1, 1])
            {
                var x = c.X + (side * Mm(RobotShape.PlateHalfGap));
                dc.DrawRectangle(Surface, Line(Body, 0.9), new Rect(x - (Mm(RobotShape.PlateThickness) / 2), c.Y - r, Mm(RobotShape.PlateThickness), 2 * r));
            }

            dc.Pop();
            dc.Pop();

            // What looks the same at every angle: the clear rim with its two cut edges, and the middle.
            var (outer, inner) = (r - Mm(0.6), r * 0.8);
            var rim = new CombinedGeometry(GeometryCombineMode.Exclude, new EllipseGeometry(c, outer, outer), new EllipseGeometry(c, inner, inner));
            dc.PushOpacity(frame is { Live: true } ? 1 : NoDataOpacity);
            dc.PushOpacity(0.1);
            dc.DrawGeometry(Rotor, null, rim);
            dc.Pop();
            dc.DrawEllipse(null, Line(Rotor, 1.7), c, outer, outer);
            dc.DrawEllipse(null, Line(Rotor, 1), c, inner, inner);
            dc.DrawEllipse(null, Line(Rotor, 0.8), c, r * 0.25, r * 0.25);
            dc.Pop();
        }

        DrawFloorScale(dc, frame?.Drive.Scale);
    }

    /// <summary>The fixed part of a ring: the track, the bands on both sides and the limit ticks.</summary>
    private void DrawDial(DrawingContext dc, Point c, double r, WheelScale? scale)
    {
        var (inner, outer) = (r + (9 * _scale), r + (16 * _scale));
        dc.DrawGeometry(null, Line(Track, 5, round: false), Arc(c, inner, -Sweep, Sweep));
        dc.DrawLine(Line(Body, 1), Polar(c, inner - (5 * _scale), 0), Polar(c, inner + (5 * _scale), 0)); // nothing
        if (scale is not { Stop: { } stop })
        {
            return;
        }

        var warn = scale.Warning ?? stop;
        var dashed = new Pen(Warn, Math.Max(1.5, 3.5 * _scale)) { DashStyle = new DashStyle([1.1, 1.1], 0), DashCap = PenLineCap.Flat };
        dashed.Freeze();
        var solid = Line(Stop, 3.5, round: false);
        var tick = Line(Ink, 1.6);
        foreach (var side in (ReadOnlySpan<int>)[1, -1])
        {
            double Angle(int speed) => side * DialAngle(speed, scale.FullScale);
            if (warn < stop)
            {
                dc.DrawGeometry(null, dashed, Arc(c, outer, Math.Min(Angle(warn), Angle(stop)), Math.Max(Angle(warn), Angle(stop))));
            }

            dc.DrawGeometry(null, solid, Arc(c, outer, Math.Min(Angle(stop), side * Sweep), Math.Max(Angle(stop), side * Sweep)));
            dc.DrawLine(tick, Polar(c, inner - (4 * _scale), Angle(stop)), Polar(c, outer + (4 * _scale), Angle(stop)));

            // The firmware's own limits, when it has said so: short ticks outside the bands.
            foreach (var limit in scale.Firmware.Where(f => f.Speed != stop))
            {
                dc.DrawLine(tick, Polar(c, outer + (3 * _scale), Angle(limit.Speed)), Polar(c, outer + (8 * _scale), Angle(limit.Speed)));
            }
        }
    }

    /// <summary>The drive wheel's scale, straight, under the floor it rolls on: nothing in the middle under the wheel, forward to the left.</summary>
    private void DrawFloorScale(DrawingContext dc, WheelScale? scale)
    {
        var (track, band) = (FloorY + 23, FloorY + 30);
        dc.DrawLine(Line(Track, 5, round: false), At(MiddleX - FloorScale, track), At(MiddleX + FloorScale, track));
        dc.DrawLine(Line(Body, 1), At(MiddleX, track - 5), At(MiddleX, track + 5));
        if (scale is not { Stop: { } stop })
        {
            return;
        }

        var warn = scale.Warning ?? stop;
        var dashed = new Pen(Warn, Math.Max(1.5, 3.5 * _scale)) { DashStyle = new DashStyle([1.1, 1.1], 0), DashCap = PenLineCap.Flat };
        dashed.Freeze();
        var solid = Line(Stop, 3.5, round: false);
        var tick = Line(Ink, 1.6);
        foreach (var side in (ReadOnlySpan<int>)[1, -1])
        {
            double X(int speed) => MiddleX + (side * FloorOffset(speed, scale.FullScale));
            if (warn < stop)
            {
                dc.DrawLine(dashed, At(X(warn), band), At(X(stop), band));
            }

            dc.DrawLine(solid, At(X(stop), band), At(X(scale.FullScale), band));
            dc.DrawLine(tick, At(X(stop), track - 4), At(X(stop), band + 4));
            foreach (var limit in scale.Firmware.Where(f => f.Speed != stop))
            {
                dc.DrawLine(tick, At(X(limit.Speed), band + 3), At(X(limit.Speed), band + 8));
            }
        }
    }

    /// <summary>The marks on the floor: they slide by as the wheel rolls. Every fifth is longer, so that the eye can follow one.</summary>
    private void DrawFloor()
    {
        using var dc = _floor.RenderOpen();
        var (thin, strong) = (Line(Body, 1), Line(Body, 1.6));
        var count = (int)Math.Ceiling(((2 * FloorHalf) + (MarkEvery * 10)) / MarkEvery) + 2;
        for (var i = 0; i < count; i++)
        {
            var x = MiddleX - FloorHalf - (MarkEvery * 5) + (i * MarkEvery);
            var fifth = i % 5 == 0;
            dc.DrawLine(fifth ? strong : thin, At(x, FloorY + 2), At(x - (fifth ? 10 : 6), FloorY + (fifth ? 13 : 9)));
        }
    }

    /// <summary>Between the plates, behind the near one: the battery at the top front and the flat drive motor under the roof of the two wheels.</summary>
    private void DrawInside()
    {
        using var dc = _inside.RenderOpen();
        var thin = Line(Body, 1);
        var top = RobotShape.PlateTop - 7;
        dc.DrawRoundedRectangle(Shade(Surface, Body, 0.12), thin, new Rect(Side(RobotShape.PlateHalfLength - 15, top), Side(RobotShape.PlateHalfLength - 75, top - 34)), Mm(3), Mm(3));
        var shaft = Side(0, DriveMotorHeight);
        dc.DrawEllipse(Shade(Surface, Body, 0.12), thin, shaft, Mm(DriveMotorRadius), Mm(DriveMotorRadius));
        dc.DrawEllipse(null, thin, shaft, Mm(DriveMotorRadius - 4), Mm(DriveMotorRadius - 4));
    }

    /// <summary>What turns, drawn once and then only turned: the drive wheel, the two pulleys, and each reaction wheel's arms with their copies.</summary>
    private void DrawTurning()
    {
        var live = Frame is { Live: true };
        using (var dc = _driveWheel.RenderOpen())
        {
            if (_scale > 0)
            {
                DrawDriveWheel(dc, At(Centres[2]), live);
            }
        }

        using (var dc = _pulley.RenderOpen())
        {
            if (_scale > 0)
            {
                DrawPulley(dc, At(Centres[2]), WheelPulley, live);
            }
        }

        using (var dc = _motorPulley.RenderOpen())
        {
            if (_scale > 0)
            {
                DrawPulley(dc, Side(0, DriveMotorHeight), MotorPulley, live);
            }
        }

        for (var wheel = 0; wheel < 2; wheel++)
        {
            foreach (var visual in _ghosts[wheel].Append(_arms[wheel]))
            {
                using var dc = visual.RenderOpen();
                if (_scale > 0)
                {
                    DrawArms(dc, At(Centres[wheel]), live, edges: ReferenceEquals(visual, _arms[wheel])); // a copy is a smear: it has no edge
                }
            }

            using (var dc = _blurs[wheel].RenderOpen())
            {
                if (_scale > 0)
                {
                    // The haze of arms too fast to see: an even ring where they sweep.
                    var (c, r) = (At(Centres[wheel]), Mm(RobotShape.ReactionWheelRadius));
                    dc.PushOpacity(live ? 0.13 : 0);
                    dc.DrawGeometry(Rotor, null, new CombinedGeometry(GeometryCombineMode.Exclude, new EllipseGeometry(c, r * 0.8, r * 0.8), new EllipseGeometry(c, r * 0.25, r * 0.25)));
                    dc.Pop();
                }
            }

            using var tape = _tapes[wheel].RenderOpen();
            if (_scale > 0)
            {
                DrawTape(tape, At(Centres[wheel]), live);
            }
        }
    }

    /// <summary>A round tyre with a light tread on a rim with five hollows, and a mark on the rim: the plates hide most of it, the tread shows under them.</summary>
    private void DrawDriveWheel(DrawingContext dc, Point c, bool live)
    {
        var r = Mm(RobotShape.DriveWheelRadius);
        var rim = Mm(RobotShape.DriveRimRadius);
        dc.PushOpacity(live ? 1 : NoDataOpacity);
        var tyre = new CombinedGeometry(GeometryCombineMode.Exclude, new EllipseGeometry(c, r, r), new EllipseGeometry(c, rim, rim));
        dc.PushOpacity(0.88);
        dc.DrawGeometry(Ink, null, tyre);
        dc.Pop();
        var groove = Line(Surface, 1.5, round: false);
        for (var a = 0; a < 360; a += 15)
        {
            dc.DrawLine(groove, Polar(c, r - Mm(3.2), a + 5), Polar(c, r + Mm(0.3), a)); // slanted, as a tread is cut
        }

        dc.DrawEllipse(null, Line(Surface, 0.8), c, r - Mm(4.4), r - Mm(4.4)); // where the tread ends and the wall begins
        dc.DrawEllipse(Shade(Surface, Body, 0.08), Line(Body, 1.2), c, rim, rim);
        dc.DrawEllipse(null, Line(Body, 0.8), c, rim - Mm(2.5), rim - Mm(2.5));
        for (var a = 0; a < 360; a += 72)
        {
            dc.DrawEllipse(Shade(Surface, Body, 0.3), Line(Body, 0.8), Polar(c, Mm(13.2), a), Mm(3.6), Mm(3.6));
        }

        dc.DrawEllipse(Ink, null, Polar(c, rim - Mm(5), 36), Mm(1.4), Mm(1.4));
        dc.Pop();
    }

    /// <summary>A pulley with its two rims and one mark: the plates hide the drive wheel's hub, so its turning shows here.</summary>
    private void DrawPulley(DrawingContext dc, Point c, double radius, bool live)
    {
        var r = Mm(radius);
        dc.DrawEllipse(Surface, Line(Body, 1.3), c, r + Mm(2.4), r + Mm(2.4));
        dc.DrawEllipse(null, Line(Body, 0.8), c, r, r);
        dc.PushOpacity(live ? 1 : NoDataOpacity);
        dc.DrawLine(Line(Ink, 2), Polar(c, r * 0.3, 0), Polar(c, r * 0.9, 0));
        dc.Pop();
        dc.DrawEllipse(Shade(Surface, Body, 0.35), Line(Body, 0.9), c, Mm(2.6), Mm(2.6));
    }

    /// <summary>The three arms of a clear wheel, like a Y while it rests: one down, two up. The motor in front hides where they meet.</summary>
    private void DrawArms(DrawingContext dc, Point c, bool live, bool edges)
    {
        var r = Mm(RobotShape.ReactionWheelRadius);
        var (from, to, half) = (r * 0.25, r * 0.8, r * 0.075);
        dc.PushOpacity(live ? 1 : NoDataOpacity);
        var edge = Line(Rotor, 1);
        for (var a = 180; a < 540; a += 120)
        {
            dc.PushTransform(new RotateTransform(a, c.X, c.Y));
            var arm = new Rect(c.X - half, c.Y - to, 2 * half, to - from);
            dc.PushOpacity(0.2);
            dc.DrawRectangle(Rotor, null, arm);
            dc.Pop();
            if (edges)
            {
                dc.DrawLine(edge, arm.TopLeft, arm.BottomLeft);
                dc.DrawLine(edge, arm.TopRight, arm.BottomRight);
            }

            dc.Pop();
        }

        dc.Pop();
    }

    /// <summary>The strip of tape on one arm, half light and half dark: it shows which way a clear wheel turns.</summary>
    private void DrawTape(DrawingContext dc, Point c, bool live)
    {
        var r = Mm(RobotShape.ReactionWheelRadius);
        var (from, to, wide) = ((r * 0.25) + Mm(2), (r * 0.8) - Mm(2), r * 0.063);
        dc.PushOpacity(live ? 1 : NoDataOpacity);
        dc.PushTransform(new RotateTransform(180, c.X, c.Y));
        dc.DrawRectangle(Ink, null, new Rect(c.X - wide, c.Y - to, wide, to - from));
        dc.DrawRectangle(Surface, Line(Ink, 0.7), new Rect(c.X, c.Y - to, wide, to - from));
        dc.Pop();
        dc.Pop();
    }

    /// <summary>
    /// The near side plate with its openings, drawn so that what is behind it still shows; on it the screws, the body's own centre line,
    /// the two reaction wheel motors in their windows, the control board in the step at the back, and the track of the drive motor's push.
    /// </summary>
    private void DrawPlate()
    {
        using var dc = _plate.RenderOpen();
        const double L = RobotShape.PlateHalfLength, Low = RobotShape.PlateBottom, Top = RobotShape.PlateTop, Cut = RobotShape.PlateCornerCut;
        const double Foot = RobotShape.PlateFootCutLength, Rise = RobotShape.PlateFootCutHeight, Step = RobotShape.PlateNotchLength, Depth = RobotShape.PlateNotchDepth;
        (double X, double Z)[] outline = [(L - Foot, Low), (-L + Foot, Low), (-L, Low + Rise), (-L, Top - Depth), (-L + Step, Top - Depth), (-L + Step, Top), (L - Cut, Top), (L, Top - Cut), (L, Low + Rise)];
        var plate = Polygon(outline.Select(p => Side(p.X, p.Z)));
        foreach (var side in (ReadOnlySpan<int>)[1, -1])
        {
            plate = Geometry.Combine(plate, Polygon(RobotScene.Opening(side).Select(p => Side(p.X, p.Z))), GeometryCombineMode.Exclude, null);
        }

        plate.Freeze();
        dc.PushOpacity(PlateOpacity);
        dc.DrawGeometry(Surface, null, plate);
        dc.Pop();
        dc.DrawGeometry(null, Line(Body, 1.6), plate);

        // The screws that hold the two plates apart, and the axle's end.
        var thin = Line(Body, 0.9);
        foreach (var (x, z) in ((double, double)[])[(L - 11, Low + 39), (-L + 11, Low + 39), (L - 9, Top - 29), (-L + Step + 8, Top - 7), (-L + 9, Top - Depth - 9)])
        {
            var at = Side(x, z);
            dc.DrawEllipse(Surface, thin, at, Mm(3), Mm(3));
            dc.DrawLine(thin, new Point(at.X - Mm(1.7), at.Y - Mm(1.7)), new Point(at.X + Mm(1.7), at.Y + Mm(1.7)));
        }

        // The body's own centre line: it leans with the body, and its end is the pointer on the lean's scale.
        dc.DrawLine(Chain(), Side(0, DriveMotorHeight + 24), Side(0, 180));
        var tip = Side(0, RobotShape.DriveWheelRadius + ((LeanRadius - 9) / PerMillimetre));
        dc.DrawGeometry(Ink, null, Polygon([tip, new Point(tip.X - (3.5 * _scale), tip.Y + (9 * _scale)), new Point(tip.X + (3.5 * _scale), tip.Y + (9 * _scale))]));

        // Each reaction wheel's motor: a can at its hub on the wheel's outer side, in a window of the plate, with its end cap.
        var tilt = RobotShape.ReactionWheelTilt * Math.PI / 180;
        foreach (var side in (ReadOnlySpan<int>)[1, -1])
        {
            var (hubX, hubZ) = (side * RobotShape.ReactionWheelOffset, RobotShape.ReactionWheelHeight);
            var (alongX, alongZ) = (-side * Math.Sin(tilt), Math.Cos(tilt)); // up the wheel
            var (outX, outZ) = (side * Math.Cos(tilt), Math.Sin(tilt)); // along its axle, away from the middle
            Point P(double along, double outward) => Side(hubX + (along * alongX) + (outward * outX), hubZ + (along * alongZ) + (outward * outZ));
            var start = (RobotShape.ReactionWheelWidth / 2) + 2;
            var can = Polygon([P(-MotorRadius, start), P(MotorRadius, start), P(MotorRadius, start + MotorLength), P(-MotorRadius, start + MotorLength)]);
            dc.DrawGeometry(Round(P(-MotorRadius, start), P(MotorRadius, start)), Line(Body, 1.3), can);
            foreach (var at in (double[])[start + 4, start + MotorLength - 4])
            {
                dc.DrawLine(thin, P(-MotorRadius, at), P(MotorRadius, at));
            }

            var capped = MotorRadius * 0.9;
            var cap = Polygon([P(-capped, start + MotorLength), P(capped, start + MotorLength), P(capped, start + MotorLength + 4), P(-capped, start + MotorLength + 4)]);
            dc.DrawGeometry(Shade(Surface, Body, 0.45), Line(Body, 1), cap);
            dc.DrawLine(Chain(), P(0, -6), P(0, start + MotorLength + 12)); // the axle
        }

        DrawBoard(dc);

        // Where the drive motor's push is shown: a faint arc round the small pulley, with a tick at nothing.
        var shaft = Side(0, DriveMotorHeight);
        var reach = Mm(MotorPulley + 7);
        dc.DrawGeometry(null, Line(Track, 1.2), Arc(shaft, reach, -PushSweep, PushSweep));
        dc.DrawLine(Line(Body, 1), Polar(shaft, reach - (3 * _scale), 0), Polar(shaft, reach + (3 * _scale), 0));
    }

    /// <summary>The control board in the step at the back: two boards one above the other on posts, the rows of pins between them, the display on top.</summary>
    private void DrawBoard(DrawingContext dc)
    {
        const double Middle = -RobotShape.PlateHalfLength + (RobotShape.PlateNotchLength / 2), Half = 25, Upper = 164, Lower = 151;
        const double Seat = RobotShape.PlateTop - RobotShape.PlateNotchDepth;
        var thin = Line(Body, 0.9);
        var post = Line(Body, 2);
        foreach (var x in (double[])[Middle - Half + 6, Middle + Half - 6])
        {
            dc.DrawLine(post, Side(x, Seat), Side(x, Lower - 1.6));
        }

        // The pins, as a comb between the two boards.
        dc.DrawRectangle(Shade(Surface, Body, 0.3), thin, new Rect(Side(Middle - 18, Upper - 1.6), Side(Middle + 18, Lower)));
        for (var x = Middle - 15; x <= Middle + 15; x += 3)
        {
            dc.DrawLine(thin, Side(x, Upper - 1.6), Side(x, Lower));
        }

        foreach (var z in (double[])[Upper, Lower])
        {
            dc.DrawRectangle(Shade(Surface, Body, 0.7), null, new Rect(Side(Middle - Half, z), Side(Middle + Half, z - 1.6)));
        }

        // On top: two buttons, the processor, and the display on its posts.
        dc.DrawRectangle(Surface, thin, new Rect(Side(Middle + 19.5, Upper + 3.4), Side(Middle + 14.5, Upper)));
        dc.DrawRectangle(Shade(Surface, Body, 0.5), null, new Rect(Side(Middle + 3.5, Upper + 1.4), Side(Middle - 7.5, Upper)));
        dc.DrawLine(thin, Side(Middle - 5, Upper), Side(Middle - 5, Upper + 6));
        dc.DrawRectangle(Shade(Surface, Body, 0.7), null, new Rect(Side(Middle - 3.5, Upper + 7.6), Side(Middle - 20.5, Upper + 6)));
        dc.DrawRectangle(Ink, null, new Rect(Side(Middle - 6.5, Upper + 9.2), Side(Middle - 19.5, Upper + 7.6)));
    }

    /// <summary>In each wheel's own view, in front of the wheel: its motor seen on its end, and round it the track of its push.</summary>
    private void DrawCaps()
    {
        using var dc = _caps.RenderOpen();
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var c = At(Centres[wheel]);
            var r = Mm(MotorRadius);
            dc.DrawEllipse(Round(new Point(c.X - r, c.Y - r), new Point(c.X + r, c.Y + r)), Line(Body, 1.4), c, r, r);
            dc.DrawEllipse(null, Line(Body, 0.9), c, r * 0.9, r * 0.9);
            dc.DrawEllipse(Shade(Surface, Body, 0.4), Line(Body, 0.9), c, r * 0.3, r * 0.3);
            for (var a = 45; a < 360; a += 90)
            {
                dc.DrawEllipse(Body, null, Polar(c, r * 0.64, a), Mm(1.1), Mm(1.1));
            }

            var reach = PushRadius;
            dc.DrawGeometry(null, Line(Track, 1.2), Arc(c, reach, -PushSweep, PushSweep));
            dc.DrawLine(Line(Body, 1), Polar(c, reach - (3 * _scale), 0), Polar(c, reach + (3 * _scale), 0));
        }
    }

    private double PushRadius => Mm(MotorRadius + 5.5);

    /// <summary>What moves with the body and changes with every picture: the belt, the two wheels seen on edge with their arms passing, and the drive motor's push.</summary>
    private void DrawBodyLive()
    {
        using var dc = _bodyLive.RenderOpen();
        if (_scale <= 0)
        {
            return;
        }

        var live = Frame is { Live: true };
        DrawBelt(dc);

        var tilt = RobotShape.ReactionWheelTilt * Math.PI / 180;
        const double R = RobotShape.ReactionWheelRadius, Half = RobotShape.ReactionWheelWidth / 2;
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var side = wheel == 0 ? 1 : -1;
            var (hubX, hubZ) = (side * RobotShape.ReactionWheelOffset, RobotShape.ReactionWheelHeight);
            var (alongX, alongZ) = (-side * Math.Sin(tilt), Math.Cos(tilt));
            var (outX, outZ) = (side * Math.Cos(tilt), Math.Sin(tilt));
            Point P(double along, double outward) => Side(hubX + (along * alongX) + (outward * outX), hubZ + (along * alongZ) + (outward * outZ));
            var disc = Polygon([P(-R, -Half), P(R, -Half), P(R, Half), P(-R, Half)]);
            dc.PushOpacity(live ? 1 : NoDataOpacity);
            dc.PushOpacity(0.14);
            dc.DrawGeometry(Rotor, null, disc);
            dc.Pop();
            dc.DrawGeometry(null, Line(Rotor, 1.2), disc);

            // Its three arms as they pass, seen through the clear disc: each lies where its own view has it, measured up the wheel.
            // In A's view the right is the robot's left, the near side here; in B's it is the far side.
            var rate = Math.Abs(_glides[wheel].Rate);
            var sharp = Math.Clamp(1 - ((rate - 1.5) / 4.5), 0, 1);
            if (sharp > 0)
            {
                var angle = _turns[wheel].Angle;
                for (var arm = 0; arm < 3; arm++)
                {
                    var a = (angle + 180 + (arm * 120)) * Math.PI / 180;
                    var near = Math.Sin(a) * side > 0;
                    dc.PushOpacity(sharp * (near ? 0.9 : 0.35));
                    dc.DrawLine(Line(Rotor, 2.6, round: false), P(R * 0.25 * Math.Cos(a), 0), P(R * 0.8 * Math.Cos(a), 0));
                    dc.Pop();
                }
            }

            dc.DrawEllipse(Shade(Surface, Body, 0.5), Line(Body, 0.9), P(0, 0), Mm(2.2), Mm(2.2));
            dc.Pop();
        }

        if (live)
        {
            DrawPush(dc, Side(0, DriveMotorHeight), Mm(MotorPulley + 7), _push[2] * Way[2]);
        }
    }

    /// <summary>The toothed belt round both pulleys. Its teeth run with the drive wheel: down on the front side while it rolls forward.</summary>
    private void DrawBelt(DrawingContext dc)
    {
        const double Low = RobotShape.DriveWheelRadius, High = DriveMotorHeight, Big = WheelPulley + 0.9, Small = MotorPulley + 0.9;
        var lean = Math.Asin((Big - Small) / (High - Low)); // both straight runs leave the pulleys this far above the level
        var points = new List<Point>(64);
        for (var a = lean; a <= Math.PI - lean + 0.001; a += (Math.PI - (2 * lean)) / 14)
        {
            points.Add(Side(Small * Math.Cos(a), High + (Small * Math.Sin(a)))); // over the small pulley, from the front to the back
        }

        for (var a = Math.PI - lean; a <= (2 * Math.PI) + lean + 0.001; a += (Math.PI + (2 * lean)) / 28)
        {
            points.Add(Side(Big * Math.Cos(a), Low + (Big * Math.Sin(a)))); // under the large one, from the back to the front
        }

        var belt = Polygon(points);
        dc.DrawGeometry(null, Line(Ink, 1.3), belt);
        var wide = Math.Max(2.2, 3.4 * _scale);
        var travel = _glides[2].Turns * 2 * Math.PI * Mm(WheelPulley); // the path runs from the front over the top to the back, against a forward roll
        var teeth = new Pen(Ink, wide) { DashStyle = new DashStyle([0.55, 0.75], Wrap(travel / wide, 1.3)), DashCap = PenLineCap.Flat }; // WPF's own cap is half a width longer at each end: a solid band
        teeth.Freeze();
        dc.DrawGeometry(null, teeth, belt);
    }

    /// <summary>A motor's push: an arrow from the tick at nothing round the motor, as long as the push's share and pointing the way it pushes.</summary>
    private void DrawPush(DrawingContext dc, Point c, double radius, double clockwise)
    {
        var sweep = PushAngle(clockwise);
        if (Math.Abs(sweep) < 6)
        {
            return;
        }

        var head = 13 * Math.Sign(sweep) * Math.Min(1, 26 * _scale / radius);
        var body = sweep - head;
        dc.DrawGeometry(null, Line(Ink, 2.6, round: false), Arc(c, radius, Math.Min(0, body), Math.Max(0, body)));
        var reach = Math.Max(3, 4.2 * _scale);
        dc.DrawGeometry(Ink, null, Polygon([Polar(c, radius - reach, body), Polar(c, radius + reach, body), Polar(c, radius, sweep)]));
    }

    /// <summary>What changes with every picture outside the body: the filled part of each ring and of the floor's scale, the peaks, the direction arrows, each motor's push, and the lean in words.</summary>
    private void DrawLive()
    {
        using var dc = _live.RenderOpen();
        if (_scale <= 0)
        {
            return;
        }

        var frame = Frame;
        var live = frame is { Live: true };

        // From each hub in the side view to its own view: the line along which the wheel is seen there.
        var chain = Chain();
        var lean = -_lean * Math.PI / 180; // clockwise in the picture
        var axle = At(Centres[2]);
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var hub = Side((wheel == 0 ? 1 : -1) * RobotShape.ReactionWheelOffset, RobotShape.ReactionWheelHeight);
            var (dx, dy) = (hub.X - axle.X, hub.Y - axle.Y);
            hub = new Point(axle.X + (dx * Math.Cos(lean)) - (dy * Math.Sin(lean)), axle.Y + (dx * Math.Sin(lean)) + (dy * Math.Cos(lean)));
            var c = At(Centres[wheel]);
            var way = c - hub;
            var from = hub + (way * (Mm(46) / way.Length));
            var to = c - (way * ((Mm(RobotShape.ReactionWheelRadius) + (27 * _scale)) / way.Length));
            dc.DrawLine(chain, from, to);
        }

        if (live)
        {
            WheelReading[] readings = [frame!.A, frame.B, frame.Drive];
            for (var wheel = 0; wheel < 2; wheel++)
            {
                DrawReading(dc, wheel, At(Centres[wheel]), readings[wheel]);
                DrawPush(dc, At(Centres[wheel]), PushRadius, _push[wheel] * Way[wheel]);
            }

            DrawFloorReading(dc, readings[2]);
        }

        // The lean in words, above the plumb line: the picture enlarges it, and says so.
        var text = live && _leanRead is { } read
            ? string.Create(CultureInfo.CurrentCulture, $"lean {(Math.Round(read, 1) == 0 ? string.Empty : read < 0 ? "−" : "+")}{Math.Abs(read):0.0}°")
            : string.Empty;
        if (text != _leanText)
        {
            _leanText = text;
            DrawText();
        }
    }

    private Brush BandBrush(WheelBand band) => band switch
    {
        WheelBand.Limit => Stop,
        WheelBand.Warning => Warn,
        _ => Rotor,
    };

    private void DrawReading(DrawingContext dc, int wheel, Point c, WheelReading reading)
    {
        var scale = reading.Scale;
        var inner = Mm(RobotShape.ReactionWheelRadius) + (9 * _scale);
        var speed = _glides[wheel].Speed;
        if (Math.Abs(speed) >= 0.2)
        {
            var to = DialAngle(speed, scale.FullScale) * Way[wheel];
            dc.DrawGeometry(null, Line(BandBrush(reading.Band), 5, round: false), Arc(c, inner, Math.Min(0, to), Math.Max(0, to)));

            // Which way it turns, without watching it turn: an arrow in the gap under the wheel.
            var clockwise = speed * Way[wheel] > 0;
            var (from, tip) = clockwise ? (152.0, 208.0) : (208.0, 152.0);
            var pen = Line(Ink, 2);
            dc.DrawGeometry(null, pen, Arc(c, inner, Math.Min(from, tip), Math.Max(from, tip)));
            var head = Polar(c, inner, tip);
            var back = clockwise ? tip - 14 : tip + 14;
            dc.DrawLine(pen, head, Polar(c, inner + (6 * _scale), back));
            dc.DrawLine(pen, head, Polar(c, inner - (6 * _scale), back));
        }

        if (reading.Peak is { } peak && peak != 0)
        {
            var at = DialAngle(peak, scale.FullScale) * Way[wheel];
            dc.DrawLine(Line(Ink, 2.4), Polar(c, inner - (5 * _scale), at), Polar(c, inner + (5 * _scale), at));
        }
    }

    private void DrawFloorReading(DrawingContext dc, WheelReading reading)
    {
        var track = FloorY + 23;
        var speed = _glides[2].Speed;
        if (Math.Abs(speed) >= 0.2)
        {
            var to = MiddleX + FloorOffset(speed, reading.Scale.FullScale);
            dc.DrawLine(Line(BandBrush(reading.Band), 5, round: false), At(MiddleX, track), At(to, track));

            // Which way it rolls: an arrow's head at the end of the bar.
            var ahead = speed > 0 ? -1 : 1; // forward is to the left
            dc.DrawGeometry(Ink, null, Polygon([At(to, track - 6), At(to, track + 6), At(to + (ahead * 9), track)]));
        }

        if (reading.Peak is { } peak && peak != 0)
        {
            var at = MiddleX + FloorOffset(peak, reading.Scale.FullScale);
            dc.DrawLine(Line(Ink, 2.4), At(at, track - 6), At(at, track + 6));
        }
    }

    // ---- words ------------------------------------------------------------------------------------------

    /// <summary>Every word on the drawing, in the page's own font and size. Each piece keeps clear of the others; what has no room is left out.</summary>
    private void DrawText()
    {
        using var dc = _text.RenderOpen();
        _labels.Clear();
        if (_scale <= 0)
        {
            return;
        }

        var frame = Frame;
        var live = frame is { Live: true };
        var family = TextElement.GetFontFamily(this);
        var dpi = VisualTreeHelper.GetDpi(this).PixelsPerDip;
        var culture = CultureInfo.CurrentCulture;
        FormattedText Text(string text, double size, Brush brush, bool strong = false, TextAlignment align = TextAlignment.Left) =>
            new(text, culture, FlowDirection.LeftToRight, new Typeface(family, FontStyles.Normal, strong ? FontWeights.SemiBold : FontWeights.Normal, FontStretches.Normal), size, brush, dpi)
            {
                TextAlignment = align,
            };

        void Put(FormattedText text, double x, double y)
        {
            dc.DrawText(text, new Point(x, y));
            _labels.Add(new Rect(text.TextAlignment == TextAlignment.Center ? x + ((text.MaxTextWidth - text.Width) / 2) : x, y, text.Width, text.Height));
        }

        // What explains the picture gives way to what says a number: it is drawn only where it touches nothing that is there already.
        bool Free(FormattedText text, double x, double y)
        {
            var box = new Rect(x - 3, y - 1, text.Width + 6, text.Height + 2);
            return box.Left >= 0 && box.Top >= -1 && box.Right <= _size.Width && box.Bottom <= _size.Height + 1 && !_labels.Any(box.IntersectsWith);
        }

        void PutIfFree(FormattedText text, double x, double y)
        {
            if (Free(text, x, y))
            {
                Put(text, x, y);
            }
        }

        double Fit(double x, double width) => Math.Clamp(x, 2, Math.Max(2, _size.Width - width - 2));

        // Each reaction wheel: where it is seen from above its ring; its name, number and peak under it, in the ring's open end.
        var ring = Mm(RobotShape.ReactionWheelRadius) + (25 * _scale);
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var c = At(Centres[wheel]);
            if ((wheel == 0 ? frame?.A : frame?.B) is not { } reading)
            {
                continue;
            }

            // "Reaction wheel A" in one line where it fits; otherwise "wheel A" below, so that A and B are always readable.
            var room = Math.Min(2 * Math.Min(c.X, _size.Width - c.X), 190 * _scale) - 4;
            var name = Text(reading.Name, LabelFontSize, Subtle);
            if (name.Width > room)
            {
                name = Text(TwoLines(reading.Name), LabelFontSize, Subtle, align: TextAlignment.Center);
                name.MaxTextWidth = Math.Max(1, name.Width + 1);
            }

            var value = Text(live ? reading.SpeedText : "—", ValueFontSize, Ink, strong: true);
            var peak = Text(reading.PeakText.Length > 0 ? reading.PeakText : " ", LabelFontSize, Subtle);
            var y = c.Y + ring - (9 * _scale) + 4;
            foreach (var line in (FormattedText[])[name, value, peak])
            {
                var wide = line.MaxTextWidth > 0 ? line.MaxTextWidth : line.Width;
                Put(line, Fit(c.X - (wide / 2), wide), y);
                y += line.Height;
            }
        }

        // Where each wheel is seen from, above its ring.
        for (var wheel = 0; wheel < 2; wheel++)
        {
            var c = At(Centres[wheel]);
            var seen = Text(SeenFrom[wheel], LabelFontSize, Subtle);
            PutIfFree(seen, Fit(c.X - (seen.Width / 2), seen.Width), Math.Max(0, c.Y - ring - seen.Height - 1));
        }

        // The lean, above its scale, between the two rings.
        var top = At(Centres[2]).Y - ((LeanRadius + 9) * _scale);
        var between = At(Centres[1]).X - At(Centres[0]).X - (2 * ring) - 16;
        var note = Math.Abs(_leanRead ?? 0) * LeanGain > MostLean ? "more than is drawn" : string.Create(culture, $"drawn {LeanGain:0}× larger");
        var said = _leanText.Length > 0 ? Text($"{_leanText} · {note}", LabelFontSize, Subtle) : Text($"lean {note}", LabelFontSize, Subtle);
        if (said.Width <= between && Free(said, (_size.Width - said.Width) / 2, top - said.Height - 2))
        {
            Put(said, (_size.Width - said.Width) / 2, top - said.Height - 2);
        }
        else
        {
            var first = Text(_leanText.Length > 0 ? _leanText : "lean", LabelFontSize, Subtle);
            var second = Text(note, LabelFontSize, Subtle);
            PutIfFree(first, (_size.Width - first.Width) / 2, top - first.Height - second.Height - 2);
            PutIfFree(second, (_size.Width - second.Width) / 2, top - second.Height - 2);
        }

        // Under the drawing, on one line: the drive wheel's name, number and peak; at the sides, where there is room, how to read the picture.
        var below = (DesignHeight * _scale) + 2;
        var (left, right) = (MiddleX * _scale, MiddleX * _scale);
        if (frame?.Drive is { } drive)
        {
            var name = Text(drive.Name, LabelFontSize, Subtle);
            var value = Text(live ? drive.SpeedText : "—", ValueFontSize, Ink, strong: true);
            var peak = Text(drive.PeakText, LabelFontSize, Subtle);
            const double Gap = 8;
            var width = name.Width + Gap + value.Width + (peak.Width > 0 ? Gap + peak.Width : 0);
            var x = (_size.Width - width) / 2;
            (left, right) = (x, x + width);
            Put(name, x, below + value.Baseline - name.Baseline);
            Put(value, x + name.Width + Gap, below);
            if (peak.Width > 0)
            {
                Put(peak, x + name.Width + Gap + value.Width + Gap, below + value.Baseline - peak.Baseline);
            }
        }

        var baseline = below + Text("0", ValueFontSize, Ink, strong: true).Baseline;
        // The ends of the drive wheel's scale.
        var scaleY = (FloorY + 23) * _scale;
        var back = Text("back", LabelFontSize, Subtle);
        var forward = Text("forward", LabelFontSize, Subtle);
        PutIfFree(forward, ((MiddleX - FloorScale - 8) * _scale) - forward.Width, scaleY - (forward.Height / 2));
        PutIfFree(back, (MiddleX + FloorScale + 8) * _scale, scaleY - (back.Height / 2));

        var told = live ? Feed?.Now : null;
        var rate = told is null ? string.Empty : told.Fast ? string.Create(culture, $", {1 / told.Interval:0} readings a second") : ", 5 readings a second";
        var view = Text("From its left" + rate, LabelFontSize, Subtle);
        if (view.Width + 14 > left)
        {
            view = Text("From its left", LabelFontSize, Subtle);
        }

        if (view.Width + 14 <= left)
        {
            PutIfFree(view, 3, baseline - view.Baseline);
        }

        // What the arrow at a motor is: the command the firmware reports, or, from the status lines alone, the change of speed.
        var key = Text(told is { Commanded: true } ? "Arrow at a motor: its command" : "Arrow at a motor: its push, worked out", LabelFontSize, Subtle);
        if (_size.Width - key.Width - 14 < right)
        {
            key = Text(told is { Commanded: true } ? "Arrow: command" : "Arrow: push", LabelFontSize, Subtle);
        }

        if (_size.Width - key.Width - 14 >= right)
        {
            PutIfFree(key, _size.Width - key.Width - 3, baseline - key.Baseline);
        }
    }

    internal static string TwoLines(string name)
    {
        var words = name.Split(' ', 2);
        return string.Join('\n', words);
    }

    /// <summary>A point at <paramref name="degrees"/> from the top, clockwise.</summary>
    private static Point Polar(Point c, double radius, double degrees)
    {
        var a = degrees * Math.PI / 180;
        return new Point(c.X + (radius * Math.Sin(a)), c.Y - (radius * Math.Cos(a)));
    }

    private static Geometry Arc(Point c, double radius, double from, double to)
    {
        var geometry = new StreamGeometry();
        using (var g = geometry.Open())
        {
            g.BeginFigure(Polar(c, radius, from), false, false);
            g.ArcTo(Polar(c, radius, to), new Size(radius, radius), 0, to - from > 180, SweepDirection.Clockwise, true, false);
        }

        geometry.Freeze();
        return geometry;
    }

    /// <summary>What a screen reader gets: a picture with a name, and every wheel's reading as its description.</summary>
    private sealed class Peer(WheelSchematic owner) : FrameworkElementAutomationPeer(owner)
    {
        protected override AutomationControlType GetAutomationControlTypeCore() => AutomationControlType.Image;

        protected override string GetClassNameCore() => nameof(WheelSchematic);

        protected override string GetNameCore() => base.GetNameCore() is { Length: > 0 } name ? name : "Wheel speeds";

        protected override string GetHelpTextCore() => owner.Frame?.Spoken ?? "No readings.";

        protected override bool IsControlElementCore() => true;

        protected override bool IsContentElementCore() => true;
    }
}
