using System.Windows;
using System.Windows.Media;
using System.Windows.Threading;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Telemetry;
using ScottPlot.WPF;

namespace BalanceControl.App.Views.Pages;

/// <summary>Full-size live charts (ScottPlot), redrawn at 20 Hz while visible and not paused.</summary>
public partial class TelemetryPage
{
    private readonly TelemetryViewModel _viewModel;
    private readonly TelemetryMonitor _telemetry;
    private readonly DispatcherTimer _timer;

    public TelemetryPage(TelemetryViewModel viewModel, TelemetryMonitor telemetry)
    {
        _viewModel = viewModel;
        _telemetry = telemetry;
        DataContext = viewModel;
        InitializeComponent();
        foreach (var plot in new[] { RollPlot, GyroPlot, WheelPlot })
        {
            plot.UserInputProcessor.Disable();
        }

        _timer = new DispatcherTimer(DispatcherPriority.Render) { Interval = TimeSpan.FromMilliseconds(50) };
        _timer.Tick += (_, _) => Redraw();
        IsVisibleChanged += (_, e) =>
        {
            if ((bool)e.NewValue)
            {
                Redraw();
                _timer.Start();
            }
            else
            {
                _timer.Stop();
            }
        };
        viewModel.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName == nameof(TelemetryViewModel.IsPaused))
            {
                PauseText.Text = viewModel.IsPaused ? "Resume" : "Pause";
                PauseGlyph.Text = (string)FindResource(viewModel.IsPaused ? "Glyph.Play" : "Glyph.Pause");
                PauseButton.SetValue(System.Windows.Automation.AutomationProperties.NameProperty, viewModel.IsPaused ? "Resume charts" : "Pause charts");
            }
        };
        viewModel.Recorder.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName == nameof(Services.TelemetryRecorder.IsRecording))
            {
                Dispatcher.BeginInvoke(() => RecordText.Text = viewModel.Recorder.IsRecording ? "Stop recording" : "Record to CSV");
            }
        };
    }

    /// <summary>The second chart: a robot on one wheel has its drive wheel there, which works front to back. The other keeps its gyro's own colour.</summary>
    internal static string RateColour(bool threeAxes) => threeAxes ? "Brush.Axis.Pitch" : "Brush.Chart.Gyro";

    /// <summary>The third chart: the reaction wheels, which hold such a robot sideways.</summary>
    internal static string ActuatorColour(bool threeAxes) => threeAxes ? "Brush.Axis.Roll" : "Brush.Chart.Wheel";

    /// <summary>Draws once now (screenshots).</summary>
    public void RedrawNow() => Redraw(force: true);

    private void Redraw(bool force = false)
    {
        if (_viewModel.IsPaused && !force)
        {
            return;
        }

        var window = _viewModel.SelectedWindow.Seconds;
        var history = _telemetry.History(TimeSpan.FromSeconds(window));
        var now = _telemetry.Now;
        var step = Math.Max(1, history.Count / 1500);
        var n = history.Count / step;
        var xs = new double[n];
        var roll = new double[n];
        var gyro = new double[n];
        var wheel = new double[n];
        var second = _viewModel.Live.HasStart ? new double[n] : null;
        for (var i = 0; i < n; i++)
        {
            var s = history[i * step];
            xs[i] = s.Time - now;
            roll[i] = s.Roll;
            gyro[i] = s.Gyro;
            wheel[i] = s.Wheel;
            if (second is not null)
            {
                second[i] = s.WheelB ?? 0;
            }
        }

        var bands = _viewModel.Live.Profile.Rules.Bands;
        Draw(RollPlot, xs, roll, "Brush.Axis.Roll", window, (bands.UprightMin, bands.UprightMax), minSpan: 20, timeLabel: false, fit: _viewModel.FitToData);
        var axes = _viewModel.Live.HasAxes;
        Draw(GyroPlot, xs, gyro, RateColour(axes), window, null, minSpan: 40, timeLabel: false);
        Draw(WheelPlot, xs, wheel, ActuatorColour(axes), window, null, minSpan: 40, timeLabel: true, second: second);
    }

    private void Draw(WpfPlot control, double[] xs, double[] ys, string brushKey, int window, (double Min, double Max)? band, double minSpan, bool timeLabel, bool fit = false, double[]? second = null)
    {
        var plot = control.Plot;
        plot.Clear();
        var axis = Colour("Brush.Chart.Axis");
        var grid = Colour("Brush.Chart.Grid");
        plot.FigureBackground.Color = ScottPlot.Colors.Transparent;
        plot.DataBackground.Color = ScottPlot.Colors.Transparent;
        plot.Axes.Color(axis);
        plot.Axes.FrameWidth(0);
        plot.Grid.MajorLineColor = grid;
        plot.Font.Set("Segoe UI");

        // The type ramp's caption size and the secondary text colour, and few, evenly spaced ticks.
        var caption = (float)(double)FindResource("FontSize.Caption");
        plot.Axes.Bottom.TickLabelStyle.FontSize = caption;
        plot.Axes.Left.TickLabelStyle.FontSize = caption;
        plot.Axes.Bottom.Label.FontSize = caption;
        plot.Axes.Bottom.Label.Bold = false;
        plot.Axes.Bottom.TickGenerator = new ScottPlot.TickGenerators.NumericAutomatic { TargetTickCount = 6 };
        plot.Axes.Left.TickGenerator = new ScottPlot.TickGenerators.NumericAutomatic { TargetTickCount = 4 };

        if (band is { } b)
        {
            // VerticalSpan covers a range of Y (the upright band).
            var span = plot.Add.VerticalSpan(b.Min, b.Max);
            span.FillColor = Colour("Brush.Chart.Band");
            span.LineWidth = 0;
        }

        double min = 0, max = 0;
        if (xs.Length > 1)
        {
            var line = plot.Add.SignalXY(xs, ys);
            line.Color = Colour(brushKey);
            line.LineWidth = 1.5f;
            line.MarkerSize = 0;
            min = ys.Min();
            max = ys.Max();
            if (second is not null)
            {
                var other = plot.Add.SignalXY(xs, second);
                other.Color = Colour(brushKey); // the same axis, so the same colour; the dashes tell B from A, also without colour
                other.LinePattern = ScottPlot.LinePattern.Dashed;
                other.LineWidth = 1.5f;
                other.MarkerSize = 0;
                min = Math.Min(min, second.Min());
                max = Math.Max(max, second.Max());
            }
        }

        if (band is { } b2 && !(fit && xs.Length > 1))
        {
            min = xs.Length > 1 ? Math.Min(min, b2.Min) : b2.Min;
            max = xs.Length > 1 ? Math.Max(max, b2.Max) : b2.Max;
        }

        if (max - min < minSpan)
        {
            var mid = (max + min) / 2;
            min = mid - (minSpan / 2);
            max = mid + (minSpan / 2);
        }

        var pad = (max - min) * 0.08;
        plot.Axes.SetLimits(-window, 0, min - pad, max + pad);
        // One time caption under the last chart; minor ticks off to keep the axes quiet.
        plot.Axes.Bottom.Label.Text = timeLabel ? "Seconds (0 = now)" : string.Empty;
        plot.Axes.Bottom.MinorTickStyle.Length = 0;
        plot.Axes.Left.MinorTickStyle.Length = 0;
        control.Refresh();
    }

    private ScottPlot.Color Colour(string key) =>
        TryFindResource(key) is SolidColorBrush brush
            ? new ScottPlot.Color(brush.Color.R, brush.Color.G, brush.Color.B, brush.Color.A)
            : ScottPlot.Colors.Gray;
}
