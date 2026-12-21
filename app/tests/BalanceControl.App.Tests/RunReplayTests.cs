using System.Windows;
using System.Windows.Media;
using BalanceControl.App.Controls;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Telemetry;
using BalanceControl.Simulator;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.App.Tests;

/// <summary>A recorded run on the Robot page: the picture, the cards and the charts show one moment, and nothing in it can send.</summary>
public sealed class RunReplayTests : IDisposable
{
    private readonly FakeTimeProvider _time = new();
    private readonly SimulatedTransport _transport;
    private readonly ConnectionManager _connection;
    private readonly RunReplayViewModel _replay;

    public RunReplayTests()
    {
        _transport = new SimulatedTransport(_time, new SimulatorOptions { Quiet = true, ScanDelay = TimeSpan.Zero, ConnectDelay = TimeSpan.Zero, WriteLatency = TimeSpan.Zero });
        _connection = new ConnectionManager(new Provider(_transport), new TelemetryMonitor(_time), new EventJournal(_time), _time);
        _replay = new RunReplayViewModel(_time, _connection, NullLogger<RunReplayViewModel>.Instance);
    }

    public void Dispose() => _transport.Dispose();

    [Fact]
    public async Task The_built_in_run_plays_at_real_speed_from_just_before_its_start()
    {
        await _replay.PlayExampleAsync();
        Assert.True(_replay.IsOpen && _replay.IsPlaying);
        Assert.Null(_replay.Message);
        Assert.StartsWith("Run 1 · 1", _replay.Stretch!.Label, StringComparison.Ordinal);
        Assert.Equal("Whole recording", _replay.Stretches[^1].Label);
        var began = _replay.Moment!.T;
        _time.Advance(TimeSpan.FromSeconds(10));
        _replay.Tick();
        Assert.Equal(began + 10, _replay.Moment!.T, 6);

        _replay.PlayOrPause();
        Assert.Equal((false, "Play"), (_replay.IsPlaying, _replay.PlayText));
        _time.Advance(TimeSpan.FromSeconds(10));
        _replay.Tick();
        Assert.Equal(began + 10, _replay.Moment!.T, 6);

        _replay.Pace = ReplayPace.All.Single(p => p.Times == 0.1);
        _replay.PlayOrPause();
        _time.Advance(TimeSpan.FromSeconds(10));
        _replay.Tick();
        Assert.Equal(began + 11, _replay.Moment!.T, 6);

        _replay.Pace = ReplayPace.All[0];
        _time.Advance(TimeSpan.FromMinutes(5));
        _replay.Tick();
        Assert.Equal((false, "Play again", _replay.Stretch.To), (_replay.IsPlaying, _replay.PlayText, _replay.Moment!.T));
        _replay.Close();
        Assert.Equal((false, null), (_replay.IsOpen, _replay.Moment));
    }

    [Fact]
    public async Task A_file_that_is_no_recording_says_so()
    {
        var path = Path.Combine(Path.GetTempPath(), Path.GetRandomFileName());
        await File.WriteAllTextAsync(path, "hello", TestContext.Current.CancellationToken);
        try
        {
            Assert.False(await _replay.OpenAsync(path, "x"));
            Assert.Equal("This file is no recording.", _replay.Message);
            Assert.False(await _replay.OpenAsync(path + "-gone", "x"));
            Assert.Equal("The recording could not be read.", _replay.Message);
            Assert.False(_replay.IsOpen);
        }
        finally
        {
            File.Delete(path);
        }
    }

    /// <summary>The line in the charts is where the picture is, and the numbers beside the traces are that moment's.</summary>
    [Fact]
    public async Task The_charts_and_the_picture_show_the_same_moment()
    {
        await _replay.PlayExampleAsync();
        await OnUiThread(ChartsAndPicture);
    }

    private void ChartsAndPicture()
    {
        _replay.Seek(_replay.Stretch!.Origin + 41);
        var moment = _replay.Moment!;
        var chart = new TrackChart { Track = _replay.Track, From = _replay.Stretch.From, To = _replay.Stretch.To, Origin = _replay.Stretch.Origin, Moment = moment };
        chart.Measure(new Size(900, 320));
        chart.Arrange(new Rect(0, 0, 900, 320));
        chart.UpdateLayout();
        Assert.Equal(["Sideways", "Front to back", "Wheel A", "Wheel B", "Drive wheel", "Heading"], chart.Lanes.Select(l => l.Name));
        Assert.Equal(moment.Rates.A, chart.Lanes[2].Now(moment));
        Assert.Equal(chart.Lanes[2].Range, chart.Lanes[3].Range); // the two reaction wheels on one scale
        Assert.Equal(moment.T, chart.SecondAt(chart.X(moment.T)), 6);
        Assert.StartsWith("At 41.0 seconds: sideways ", chart.Spoken(), StringComparison.Ordinal);
        var line = VisualTreeHelper.GetDrawing((Visual)VisualTreeHelper.GetChild(chart, 0)).Bounds;
        Assert.InRange(chart.X(moment.T), line.Left, line.Right);

        var scene = new RobotScene { Solid = true, Moment = moment };
        Assert.Equal(moment.Turns.A * 360, Motion.Enabled ? scene.SolidAngle(0) : moment.Turns.A * 360, 6);
        Assert.Equal(LeanDrawing.Shown(moment.Axes.Roll.Lean!.Value), scene.DrawnLean.Sideways, 6);
    }

    /// <summary>What looks live must be live: beside a real robot there is no replay, and it ends when one is connected.</summary>
    [Fact]
    public void Never_beside_a_real_robot_and_nothing_in_it_can_send()
    {
        var model = Sources.Read("ViewModels/RunReplayViewModel.cs");
        Assert.Contains("_connection.Bike is { IsSimulated: false }", model, StringComparison.Ordinal);
        Assert.Equal(3, model.Split("if (BesideARobot)").Length); // before the file is read, and after it
        Assert.Contains("if (IsOpen && BesideARobot)", model, StringComparison.Ordinal);
        foreach (var file in new[] { "ViewModels/RunReplayViewModel.cs", "ViewModels/RobotViewModel.cs", "Controls/RunReplayPanel.xaml.cs", "Controls/RunReplayPanel.xaml", "Controls/RunReplayChart.xaml", "Controls/RunReplayChart.xaml.cs", "Controls/TrackChart.cs" })
        {
            var code = Sources.Read(file);
            foreach (var word in new[] { "SafetyController", "InputService", "WriteFrame", "ITransport", "ConnectAsync", "IBikeLink" })
            {
                Assert.DoesNotContain(word, code, StringComparison.Ordinal);
            }
        }
    }

    private static async Task OnUiThread(Action test)
    {
        var done = new TaskCompletionSource();
        var thread = new Thread(() =>
        {
            try
            {
                test();
                done.SetResult();
            }
            catch (Exception ex)
            {
                done.SetException(ex);
            }
        });
        thread.SetApartmentState(ApartmentState.STA);
        thread.Start();
        await done.Task.WaitAsync(TimeSpan.FromSeconds(60));
    }

    private sealed class Provider(SimulatedTransport transport) : ITransportProvider
    {
        public IReadOnlyList<IBikeTransport> Current => [transport];
    }
}
