using System.IO;
using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Recording;
using Microsoft.Extensions.Logging.Abstractions;

namespace BalanceControl.App.Tests;

/// <summary>The recordings' folder, and how the app wires the recorder.</summary>
public sealed class RecordingsUiTests : IDisposable
{
    private const string Head = """{"k":"recording","t":0,"format":1,"source":"app","program":"x","robot":"dual-reaction-wheel-unicycle","demo":false,"start_utc":"2026-12-16T12:00:00Z"}""";

    private readonly string _folder = Directory.CreateTempSubdirectory("bc-store-").FullName;
    private readonly RecordingStore _store;

    public RecordingsUiTests() => _store = new RecordingStore(NullLogger<RecordingStore>.Instance, _folder);

    public void Dispose() => Directory.Delete(_folder, recursive: true);

    private void Session(DateTimeOffset began, bool demo, string head = Head)
    {
        using (var writer = _store.Open(began, demo))
        {
            writer.Write(head + "\n");
        }

        _store.Finished(began);
    }

    [Fact]
    public void A_finished_session_is_one_packed_file()
    {
        var began = new DateTimeOffset(2026, 12, 16, 13, 0, 0, TimeSpan.Zero);
        Session(began, demo: false);
        Session(began, demo: false); // in the same second: another name, nothing overwritten
        Assert.Equal(["20261216-130000-app-2.jsonl.gz", "20261216-130000-app.jsonl.gz"], Directory.GetFiles(_folder).Select(Path.GetFileName).Order(StringComparer.Ordinal));
        Assert.Equal(2, _store.List().Count);
        Assert.Equal("app", _store.List()[0].Header.Source);
    }

    [Fact]
    public void What_a_crash_left_is_packed_at_the_next_start_and_the_toolkits_files_are_left_alone()
    {
        File.WriteAllText(Path.Combine(_folder, "20261216-120000-app.jsonl"), Head + "\n{\"k\":\"rx\",\"t\":1,\"he");
        File.WriteAllText(Path.Combine(_folder, "20261216-120000-usb.jsonl"), Head + "\n");
        using var open = _store.Open(DateTimeOffset.Now, demo: false); // the session of now
        _store.Tidy();
        Assert.True(File.Exists(Path.Combine(_folder, "20261216-120000-app.jsonl.gz")));
        Assert.False(File.Exists(Path.Combine(_folder, "20261216-120000-app.jsonl")));
        Assert.True(File.Exists(Path.Combine(_folder, "20261216-120000-usb.jsonl")));
        Assert.Single(Directory.GetFiles(_folder, "*-app.jsonl"));
    }

    [Fact]
    public void Only_the_last_simulated_sessions_stay_and_every_real_one_does()
    {
        for (var i = 0; i < 13; i++)
        {
            Session(new DateTimeOffset(2026, 12, 16, 13, i, 0, TimeSpan.Zero), demo: true, Head.Replace("\"demo\":false", "\"demo\":true", StringComparison.Ordinal));
            Session(new DateTimeOffset(2026, 12, 16, 13, i, 0, TimeSpan.Zero), demo: false);
        }

        Assert.Equal((10, 13), (_store.List().Count(f => f.Header.Demo), _store.List().Count(f => !f.Header.Demo)));
    }

    [Fact]
    public void The_usb_recording_of_the_same_time_is_found()
    {
        static RecordingFile File(string source, int minute, int length) => new(source, new RecordingHeader(1, source, "x", "r", false, null), new DateTime(2026, 12, 16, 12, minute, 0), TimeSpan.FromMinutes(length), 1);
        var app = File("app", 10, 5);
        Assert.Equal(11, RecordingStore.UsbOf(app, [app, File("usb", 1, 5), File("usb", 11, 2), File("usb", 16, 9)])!.Began.Minute);
        Assert.Null(RecordingStore.UsbOf(app, [app, File("usb", 1, 5)]));
    }

    [Fact]
    public void A_recording_says_nothing_about_the_settings_but_what_matters_for_driving()
    {
        Assert.True(new AppSettings().RecordSessions);
        Assert.Equal(["bench_day", "countdown_start", "experimental_fw2", "speed", "speed_limit", "test_conductor", "untested_speeds"], new AppSettings().ForRecording().Keys.Order());
        Assert.Contains(Environment.UserName, AppInfo.People);
        Assert.Contains("People = AppInfo.People", Sources.Read("App.xaml.cs"), StringComparison.Ordinal);
    }

    [Fact]
    public void A_replay_is_never_played_beside_a_real_robot()
    {
        var replay = Sources.Read("Services/ReplayService.cs");
        Assert.Contains("if (connection.IsConnected && !transports.DemoMode)", replay, StringComparison.Ordinal);
        Assert.True(replay.IndexOf("SetDemoModeAsync(true)", StringComparison.Ordinal) < replay.IndexOf("connection.ConnectAsync(", StringComparison.Ordinal));
    }

    [Fact]
    public void The_story_of_a_replay_is_told_in_words()
    {
        static string Tell(string json) => RecordingsViewModel.Tell(RecordingReader.Read(new MemoryStream(System.Text.Encoding.UTF8.GetBytes(Head + "\n" + json))).Single());
        Assert.EndsWith(" s: sent start (start (Enter key))", Tell("""{"k":"tx","t":12,"n":1,"name":"start","why":"start (Enter key)"}"""), StringComparison.Ordinal);
        Assert.EndsWith(" s: Armed", Tell("""{"k":"event","t":12,"msg":"Armed"}"""), StringComparison.Ordinal);
    }
}
