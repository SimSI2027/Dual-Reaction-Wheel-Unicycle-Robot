using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using BalanceControl.App.Controls;
using BalanceControl.App.Views.Pages;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// <c>--screenshots &lt;folder&gt; --shot watch-light</c> (or <c>watch-dark</c>, <c>watchslow-light</c>, <c>measure-light</c>): the wheel drawing
/// watched through a whole test pattern, against the simulator only.
/// <list type="bullet">
/// <item><c>watch</c>: the simulated robot has the open firmware with its fast data (50 a second). The Wheels panel is saved as a picture about
/// once a second, with three in quick succession when the robot begins to drive or to turn, and beside every picture one line of numbers:
/// what the data said and what the drawing showed.</item>
/// <item><c>watchslow</c>: the same with the status lines alone, 5 a second.</item>
/// <item><c>measure</c>: no pictures. One whole pattern with the drawing on the screen, then a run with it taken away, and stops by the
/// keyboard's path with and without it: pictures a second, what the drawing costs, and how long a command, a stop and the telemetry wait.</item>
/// </list>
/// Here the drawing moves (the screenshot run otherwise holds every animation still).
/// </summary>
public sealed partial class ScreenshotRunner
{
    private static readonly JsonSerializerOptions Lines = new() { WriteIndented = false };
    private bool _fast;

    private async Task Watch(string mode, SimulatedUnicycle unicycle)
    {
        var telemetry = (TelemetryMonitor)App.Services.GetService(typeof(TelemetryMonitor))!;
        var fast = mode != "watchslow";
        Motion.Suppressed = false;
        settingsPage.OpenFirmware = true;
        settingsPage.FastData = fast;
        unicycle.SetFirmware(204);
        unicycle.LayDown();
        await Settle(2000);
        await dashboard.FindBikeCommand.ExecuteAsync(null);
        await WaitFor(() => dashboard.Devices.Any(d => d.Name == unicycle.Name), 5);
        await dashboard.ConnectCommand.ExecuteAsync(dashboard.Devices.First(d => d.Name == unicycle.Name));
        await WaitFor(() => safety.WhyNoBelt() is null, 30);
        navigator.Navigate(typeof(DrivePage));
        await Settle(500);
        safety.SetSupervised(true, confirmed: true);
        for (var i = 0; i < BalancePointCheck.Needed; i++)
        {
            unicycle.HoldAtBalancePoint();
            await Settle(11000);
            drive.Run.RecordPointCommand.Execute(null);
        }

        unicycle.LayDown();
        _fast = fast;
        await ScrollTo<WheelsPanel>();
        var panel = Find<WheelsPanel>(Application.Current.MainWindow!) ?? throw new InvalidOperationException("No Wheels panel on the Drive page.");
        var drawing = Find<WheelSchematic>(panel) ?? throw new InvalidOperationException("No wheel drawing in the Wheels panel.");
        logger.LogInformation("Watch: the drawing is {Width:0} x {Height:0}, fast data {Fast}", drawing.ActualWidth, drawing.ActualHeight, live.HasFastData);

        if (mode is "measure" or "compare")
        {
            // "compare" leaves the pattern out and takes the two cases twice, the other way round: what comes second must not look slower for being second.
            await Measure(unicycle, telemetry, panel, drawing, pattern: mode == "measure", mode == "measure" ? [true, false] : [false, true, false, true]);
            return;
        }

        // ---- one whole pattern, as a sequence of pictures ----
        await using var numbers = new StreamWriter(Path.Combine(_folder, $"{_variant}.jsonl"));
        await CapturePart(panel, $"{_variant}-000-lying");
        await StartRun(unicycle, pattern: true);
        var clock = Stopwatch.StartNew();
        var shot = 0;
        var (wasDriving, wasTurning) = (false, false);
        var next = 0.0;
        while (safety.Status.IsRunning && clock.Elapsed.TotalSeconds < 200)
        {
            var status = safety.Status;
            var (driving, turning) = (status.Current.Speed != 0, status.Turning);
            var began = (driving && !wasDriving) || (turning && !wasTurning);
            (wasDriving, wasTurning) = (driving, turning);
            if (began)
            {
                await Task.Delay(350); // let it get going
                for (var i = 0; i < 3; i++)
                {
                    await Note(numbers, panel, drawing, telemetry, ++shot, clock.Elapsed.TotalSeconds, "burst");
                }

                next = clock.Elapsed.TotalSeconds + 1;
            }
            else if (clock.Elapsed.TotalSeconds >= next)
            {
                await Note(numbers, panel, drawing, telemetry, ++shot, clock.Elapsed.TotalSeconds, "watch");
                next = clock.Elapsed.TotalSeconds + (clock.Elapsed.TotalSeconds < 62 ? 1 : 4);
            }

            await Task.Delay(15);
        }

        await Settle(600);
        await Note(numbers, panel, drawing, telemetry, ++shot, clock.Elapsed.TotalSeconds, "ended");
        unicycle.LayDown();
        await Settle(2500);
        await Note(numbers, panel, drawing, telemetry, ++shot, clock.Elapsed.TotalSeconds, "lying");
        logger.LogInformation("Watch: {Shots} pictures of a run of {Seconds:0.0} s, ended by {End}", shot, clock.Elapsed.TotalSeconds, safety.Status.LastRun?.Why);
    }

    /// <summary>Arms and starts a supervised run as the screenshot run does: held at its zeros, started, let go.</summary>
    private async Task StartRun(SimulatedUnicycle unicycle, bool pattern, TimeSpan? limit = null)
    {
        await WaitFor(() => safety.CheckReadiness(DriveMode.Supervised).CanArm, 40);
        drive.Run.PlayPattern = pattern;
        if (limit is { } length)
        {
            safety.SetRunLimit(length);
        }

        unicycle.HoldAtZeros();
        await Settle(1000);
        ArmSimulated();
        await WaitFor(() => live.CanStart, 10);
        if (_fast)
        {
            await WaitFor(() => live.HasFastData, 20); // the app asks for it once armed
        }

        input.RequestStart("watch");
        await Settle(400);
        unicycle.Release();
        await WaitFor(() => safety.Status.IsRunning, 5);
    }

    /// <summary>One picture of the Wheels panel, and one line of numbers that says what the data and the drawing had at that moment.</summary>
    private async Task Note(StreamWriter numbers, WheelsPanel panel, WheelSchematic drawing, TelemetryMonitor telemetry, int shot, double seconds, string kind)
    {
        var status = safety.Status;
        var snapshot = telemetry.Snapshot();
        var moment = live.WheelMotion.Now;
        var name = string.Create(CultureInfo.InvariantCulture, $"{_variant}-{shot:000}-{seconds:000.0}");
        await numbers.WriteLineAsync(JsonSerializer.Serialize(
            new
            {
                shot,
                t = Math.Round(seconds, 2),
                kind,
                pattern = status.PatternText,
                sent = new { speed = status.Current.Speed, steer = status.Current.Steering, turning = status.Turning },
                line = new { a = snapshot.Wheel, b = snapshot.WheelB, drive = snapshot.Gyro, pitch = snapshot.Pitch },
                data = moment is null ? null : new
                {
                    fast = moment.Fast,
                    a = moment.Speed.A,
                    b = moment.Speed.B,
                    drive = moment.Speed.Drive,
                    pushA = Math.Round(moment.Push.A, 3),
                    pushB = Math.Round(moment.Push.B, 3),
                    pushDrive = Math.Round(moment.Push.Drive, 3),
                    pitch = moment.Pitch,
                    zero = live.WheelMotion.ZeroPitch,
                },
                drawn = new
                {
                    clockwiseTurnsA = Math.Round(drawing.RotorRate(0), 2),
                    clockwiseTurnsB = Math.Round(drawing.RotorRate(1), 2),
                    clockwiseTurnsDrive = Math.Round(drawing.RotorRate(2), 3),
                    angleA = Math.Round(drawing.RotorAngle(0), 1),
                    angleB = Math.Round(drawing.RotorAngle(1), 1),
                    angleDrive = Math.Round(drawing.RotorAngle(2), 1),
                    smearA = drawing.Smear(0),
                    smearB = drawing.Smear(1),
                    lean = Math.Round(drawing.DrawnLean, 2),
                    floor = Math.Round(drawing.FloorSlide, 1),
                    pushA = Math.Round(drawing.DrawnPush(0), 3),
                    pushB = Math.Round(drawing.DrawnPush(1), 3),
                    pushDrive = Math.Round(drawing.DrawnPush(2), 3),
                    moving = drawing.IsAnimating,
                },
            },
            Lines));
        await CapturePart(panel, name);
    }

    /// <summary>One element as a picture, as it is on the screen now.</summary>
    private async Task CapturePart(FrameworkElement part, string name)
    {
        const double Finer = 1.5;
        var (width, height) = (part.ActualWidth, part.ActualHeight);
        var picture = new DrawingVisual();
        using (var dc = picture.RenderOpen())
        {
            var ground = Application.Current.TryFindResource("ApplicationBackgroundBrush") as Brush ?? Brushes.White;
            dc.DrawRectangle(ground, null, new Rect(0, 0, width, height));
            dc.DrawRectangle(new VisualBrush(part) { Stretch = Stretch.None }, null, new Rect(0, 0, width, height));
        }

        var bitmap = new RenderTargetBitmap((int)Math.Ceiling(width * Finer), (int)Math.Ceiling(height * Finer), 96 * Finer, 96 * Finer, PixelFormats.Pbgra32);
        bitmap.Render(picture);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bitmap));
        await using var stream = File.Create(Path.Combine(_folder, name + ".png"));
        encoder.Save(stream);
    }

    // ---- the measurement ---------------------------------------------------------------------------------

    /// <summary>What one stretch of time was like: pictures a second, how long the screen's thread kept a key waiting, how evenly commands and telemetry went.</summary>
    private sealed class Probe : IDisposable
    {
        private readonly Dispatcher _dispatcher = Application.Current.Dispatcher;
        private readonly List<double> _pictures = [];
        private readonly List<double> _waits = [];
        private readonly List<double> _commands = [];
        private readonly List<double> _notifications = [];
        private readonly Timer _timer;
        private readonly SimulatedUnicycle _unicycle;
        private readonly TelemetryMonitor _telemetry;
        private readonly Stopwatch _clock = Stopwatch.StartNew();
        private TimeSpan? _picture;
        private long _command;
        private long _notification;
        private int _waiting;

        public Probe(SimulatedUnicycle unicycle, TelemetryMonitor telemetry)
        {
            (_unicycle, _telemetry) = (unicycle, telemetry);
            CompositionTarget.Rendering += OnPicture;
            unicycle.FrameReceived += OnCommand;
            telemetry.Received += OnNotification;

            // A key press reaches the app as an input message on the screen's thread: this asks, twenty times a second, how long one would wait.
            _timer = new Timer(_ =>
            {
                if (Interlocked.Exchange(ref _waiting, 1) == 1)
                {
                    return;
                }

                var asked = Stopwatch.GetTimestamp();
                _dispatcher.BeginInvoke(DispatcherPriority.Input, () =>
                {
                    lock (_waits)
                    {
                        _waits.Add(Stopwatch.GetElapsedTime(asked).TotalMilliseconds);
                    }

                    Volatile.Write(ref _waiting, 0);
                });
            }, null, 50, 50);
        }

        public void Dispose()
        {
            _timer.Dispose();
            CompositionTarget.Rendering -= OnPicture;
            _unicycle.FrameReceived -= OnCommand;
            _telemetry.Received -= OnNotification;
        }

        public object Result(WheelSchematic drawing)
        {
            var seconds = _clock.Elapsed.TotalSeconds;
            var cost = drawing.Cost;
            lock (_waits)
            {
                return new
                {
                    seconds = Math.Round(seconds, 1),
                    pictures = new { perSecond = Math.Round(_pictures.Count / seconds, 1), between = Spread(_pictures), over25ms = _pictures.Count(p => p > 25), over50ms = _pictures.Count(p => p > 50) },
                    drawing = new { pictures = cost.Pictures, meanMs = cost.Pictures == 0 ? 0 : Math.Round(cost.TotalMs / cost.Pictures, 3), mostMs = Math.Round(cost.MostMs, 2) },
                    keyWaitMs = Spread(_waits),
                    commandEveryMs = Spread(_commands),
                    telemetryEveryMs = Spread(_notifications),
                };
            }
        }

        private static object Spread(List<double> values)
        {
            if (values.Count == 0)
            {
                return new { count = 0 };
            }

            var sorted = values.Order().ToList();
            double At(double share) => Math.Round(sorted[Math.Min(sorted.Count - 1, (int)(share * sorted.Count))], 2);
            return new { count = sorted.Count, mean = Math.Round(sorted.Average(), 2), median = At(0.5), p99 = At(0.99), most = Math.Round(sorted[^1], 2) };
        }

        private void OnPicture(object? sender, EventArgs e)
        {
            var at = ((RenderingEventArgs)e).RenderingTime;
            if (_picture is { } last && at != last)
            {
                _pictures.Add((at - last).TotalMilliseconds);
            }

            _picture = at;
        }

        private void OnCommand(string hex)
        {
            var now = Stopwatch.GetTimestamp();
            var before = Interlocked.Exchange(ref _command, now);
            if (before != 0)
            {
                lock (_waits)
                {
                    _commands.Add(Stopwatch.GetElapsedTime(before, now).TotalMilliseconds);
                }
            }
        }

        private void OnNotification(object? sender, NotificationReceived e)
        {
            var now = Stopwatch.GetTimestamp();
            var before = Interlocked.Exchange(ref _notification, now);
            if (before != 0)
            {
                lock (_waits)
                {
                    _notifications.Add(Stopwatch.GetElapsedTime(before, now).TotalMilliseconds);
                }
            }
        }
    }

    private async Task Measure(SimulatedUnicycle unicycle, TelemetryMonitor telemetry, WheelsPanel panel, WheelSchematic drawing, bool pattern, bool[] order)
    {
        var results = new Dictionary<string, object>();

        // The whole pattern with the drawing on the screen, to its planned end.
        if (pattern)
        {
            await StartRun(unicycle, pattern: true);
            drawing.ResetCost();
            using (var probe = new Probe(unicycle, telemetry))
            {
                var clock = Stopwatch.StartNew();
                while (safety.Status.IsRunning && clock.Elapsed.TotalSeconds < 200)
                {
                    await Task.Delay(100);
                }

                results["pattern, drawing shown"] = probe.Result(drawing);
            }

            results["pattern ended by"] = safety.Status.LastRun?.Why ?? "?";
            unicycle.LayDown();
            await Settle(3000);
        }

        // Half a minute of a plain run, with the drawing and without it.
        var turn = 0;
        foreach (var shown in order)
        {
            var which = $"{(shown ? "shown" : "hidden")}{(order.Length > 2 ? $", turn {++turn}" : string.Empty)}";
            panel.Visibility = shown ? Visibility.Visible : Visibility.Hidden;
            await StartRun(unicycle, pattern: false, TimeSpan.FromSeconds(60));
            drawing.ResetCost();
            using (var probe = new Probe(unicycle, telemetry))
            {
                await Task.Delay(30000);
                results[$"standing 30 s, drawing {which}"] = probe.Result(drawing);
            }

            // The stop as the keyboard brings it: an input message on the screen's thread, then the stop frame at the robot.
            var stops = new List<double>();
            long asked = 0;
            var arrived = new TaskCompletionSource<double>(TaskCreationOptions.RunContinuationsAsynchronously);
            void OnFrame(string hex)
            {
                if (Volatile.Read(ref asked) is var from and not 0 && hex.Replace(" ", string.Empty, StringComparison.Ordinal).StartsWith("796202", StringComparison.OrdinalIgnoreCase))
                {
                    arrived.TrySetResult(Stopwatch.GetElapsedTime(from).TotalMilliseconds);
                }
            }

            unicycle.FrameReceived += OnFrame;
            _ = Task.Run(() =>
            {
                Volatile.Write(ref asked, Stopwatch.GetTimestamp());
                Application.Current.Dispatcher.BeginInvoke(DispatcherPriority.Input, () => safety.EmergencyStop("watch"));
            });
            var done = await Task.WhenAny(arrived.Task, Task.Delay(3000));
            unicycle.FrameReceived -= OnFrame;
            results[$"stop: key to frame at the robot, drawing {which}, ms"] =
                done == arrived.Task ? Math.Round(arrived.Task.Result, 2) : "no stop frame within 3 s";
            await Settle(1500);
            unicycle.LayDown();
            await Settle(3000);
        }

        panel.Visibility = Visibility.Visible;
        await File.WriteAllTextAsync(Path.Combine(_folder, $"{_variant}.json"), JsonSerializer.Serialize(results, new JsonSerializerOptions { WriteIndented = true }));
        logger.LogInformation("Measured: {File}", $"{_variant}.json");
    }
}
