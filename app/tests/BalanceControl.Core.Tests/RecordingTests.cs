using System.Globalization;
using System.IO.Compression;
using System.Text;
using System.Text.Json;
using BalanceControl.Core.Conductor;
using BalanceControl.Core.Devices.Unicycle;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Protocol;
using BalanceControl.Core.Recording;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;

namespace BalanceControl.Core.Tests;

/// <summary>Recordings (protocol/recording-format.md): complete, never in the way, and an export that says nothing about anybody.</summary>
public sealed class RecordingTests : IDisposable
{
    private sealed class MemoryStore : IRecordingStore
    {
        public List<StringWriter> Files { get; } = [];

        public int Done { get; private set; }

        public bool Broken { get; set; }

        public TextWriter Open(DateTimeOffset began, bool demo)
        {
            if (Broken)
            {
                throw new IOException("full");
            }

            Files.Add(new StringWriter());
            return Files[^1];
        }

        public void Finished(DateTimeOffset began) => Done++;

        public List<RecordedLine> Lines(int file = 0) =>
            [.. RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(Files[file].ToString())))];
    }

    private static readonly string Example = Path.Combine(TestVectors.RepoRoot(), "protocol", "recording-example.jsonl");

    private readonly string _folder = Directory.CreateTempSubdirectory("bc-rec-").FullName;
    private readonly MemoryStore _store = new();
    private readonly Dictionary<string, object> _settings = new() { ["experimental_fw2"] = false };
    private bool _enabled = true;

    public void Dispose() => Directory.Delete(_folder, recursive: true);

    private SessionRecorder Record(UniRig rig) => new(rig.Telemetry, rig.Connection, rig.Safety, rig.Journal, rig.Time, _store, new RecorderOptions
    {
        Program = "0.6.2", Enabled = () => _enabled, Demo = () => true, Settings = () => new Dictionary<string, object>(_settings), People = ["Jo Doe", "WORKSHOP-PC"],
    });

    // ---- the recorder ---------------------------------------------------------------------------

    [Fact]
    public void A_whole_session_is_recorded_by_itself()
    {
        using var rig = new UniRig();
        using var recorder = Record(rig);
        rig.ReadyToStart();
        Assert.True(recorder.IsRecording);
        rig.Safety.RequestStart("Enter key");
        rig.Idle(1800);
        rig.Hold(new DriveIntent(1, 0), 400);
        recorder.Mark(new TestMark("u3", "fwd", "done", "Tap forward."));
        recorder.Voice(new VoiceEvent("heard", "done", 0.91234, true));
        recorder.Voice(new VoiceEvent("said", "Next.", null, false));
        recorder.Sound(new SoundCheckResult(true, TimeSpan.FromMilliseconds(183.4)));
        _settings["experimental_fw2"] = true;
        recorder.NoteSettings();
        rig.Safety.EmergencyStop("Space key");
        rig.Advance(1000);
        rig.Disconnect();
        rig.Advance(1000);

        Assert.False(recorder.IsRecording);
        Assert.Equal(1, _store.Done);
        var header = RecordingReader.Header(RecordingReader.FirstLine(new MemoryStream(Encoding.UTF8.GetBytes(_store.Files[0].ToString()))));
        Assert.Equal((1, "app", "0.6.2", "dual-reaction-wheel-unicycle", true), (header.Format, header.Source, header.Program, header.Robot, header.Demo));
        Assert.Equal("flywheel-unicycle", header.ProfileId);

        var lines = _store.Lines();
        Assert.Equal(lines.Count + 1, (int)lines[^1].Number("lines")!);
        Assert.Equal("disconnected", lines[^1].Text("why"));
        Assert.Equal(lines.Select(l => l.T).Order(), lines.Select(l => l.T));

        // Every frame the robot got, in its order, each with what became of it.
        var tx = lines.Where(l => l.Kind == "tx").ToList();
        var sent = rig.Frames.Concat(rig.Setup).OrderBy(f => f.Time).Count();
        Assert.Equal(sent, tx.Count);
        Assert.Equal(Enumerable.Range(1, tx.Count).Select(i => (double?)i), tx.Select(l => l.Number("n")));
        Assert.Equal(tx.Count, lines.Count(l => l.Kind == "ack" && l.Flag("ok") == true));
        var start = tx.Single(l => l.Text("name") == "start");
        Assert.Equal("7962010A0D", start.Text("hex"));
        Assert.Contains("Enter key", start.Text("why"), StringComparison.Ordinal);
        Assert.Contains(tx, l => l.Text("name") == "forward");
        Assert.Contains(tx, l => l.Text("name") == "gains_1");

        // The received bytes give the same readings again.
        var replay = new Telemetry.TelemetryMonitor(rig.Time);
        replay.Reset(Devices.Unicycle.UnicycleProfile.Instance);
        var seen = 0;
        replay.PacketDecoded += (_, p) => seen += p is Telemetry.FastPacket ? 1 : 0;
        lines.Where(l => l.Kind == "rx").ToList().ForEach(l => replay.Feed(l.Bytes("hex")));
        Assert.Equal(lines.Count(l => l.Kind == "s"), seen);

        Assert.Contains(lines, l => l.Kind == "state" && l.Flag("running") == true);
        Assert.Equal([(1.0, 0.0), (0.0, 0.0)], lines.Where(l => l.Kind == "input").Select(l => (l.Number("drive")!.Value, l.Number("turn")!.Value)));
        Assert.Equal([1.0, 2.0, 3.0, 4.0], lines.Where(l => l.Kind == "page").Select(l => l.Number("page")!.Value).Distinct().Order());
        Assert.Contains(lines, l => l.Kind == "fw");
        Assert.Contains(lines, l => l.Kind == "event" && l.Text("cat") == "safety" && l.Text("msg")!.StartsWith("Emergency stop", StringComparison.Ordinal));
        Assert.Contains(lines, l => l.Kind == "mark" && l.Text("step") == "fwd");
        Assert.Contains(lines, l => l.Kind == "voice" && l.Number("conf") == 0.912);
        Assert.Contains(lines, l => l.Kind == "sound" && l.Flag("heard") == true && l.Number("ms") == 183);
        Assert.Contains(lines, l => l.Kind == "set" && l.Text("name") == "experimental_fw2" && l.Flag("value") == true);

        // Not even the local file holds a name or an address.
        Assert.DoesNotContain("JDY", _store.Files[0].ToString(), StringComparison.Ordinal);
        Assert.DoesNotContain("••", _store.Files[0].ToString(), StringComparison.Ordinal);
    }

    [Fact]
    public void A_lost_link_ends_the_recording_with_what_the_app_did_about_it_and_the_next_one_begins()
    {
        using var rig = new UniRig();
        using var recorder = Record(rig);
        rig.ReadyToStart();
        rig.PowerCycle();
        rig.Advance(1000);
        Assert.Equal(2, _store.Files.Count);
        var first = _store.Lines(0);
        Assert.Equal("lost", first[^1].Text("why"));
        Assert.Contains(first, l => l.Text("msg") == "Disarmed: connection lost while armed");
        Assert.Contains(_store.Lines(1), l => l.Kind == "s");
        Assert.True(recorder.IsRecording);
        recorder.Close();
        Assert.Equal("closed", _store.Lines(1)[^1].Text("why"));
    }

    /// <summary>A full disk or a failing listener must never stand in the way of a stop.</summary>
    [Fact]
    public void A_disk_that_fails_changes_nothing_for_the_robot()
    {
        using var rig = new UniRig();
        _store.Broken = true;
        using var recorder = Record(rig);
        rig.Safety.FrameNoted += (_, _) => throw new InvalidOperationException("a broken listener");
        rig.ReadyToStart();
        Assert.False(recorder.IsRecording);
        Assert.NotNull(recorder.Problem);
        Assert.Contains(rig.Journal.Snapshot(), e => e.Message == "Recording failed");
        rig.Safety.EmergencyStop("test");
        rig.Advance(1000);
        Assert.Contains("stop", rig.Names);
        Assert.True(rig.Safety.Status.StopConfirmed);
    }

    [Fact]
    public void It_can_be_switched_off()
    {
        using var rig = new UniRig();
        _enabled = false;
        using var recorder = Record(rig);
        rig.Connect();
        Assert.False(recorder.IsRecording);
        Assert.Empty(_store.Files);
    }

    // ---- reading ----------------------------------------------------------------------------------

    [Fact]
    public void The_published_example_is_read()
    {
        var header = RecordingReader.ReadHeader(Example);
        Assert.Equal("dual-reaction-wheel-unicycle", header.Robot);
        var lines = RecordingReader.Read(Example).ToList();
        Assert.Equal(97, lines.Count + 1);
        Assert.Equal(97, lines[^1].Number("lines"));
        Assert.Contains(lines, l => l.Kind == "something_new"); // unknown kinds come through
        Assert.All(lines.Where(l => l.Kind == "rx"), l => Assert.NotNull(l.Bytes("hex")));
    }

    [Fact]
    public void What_is_no_recording_or_a_newer_one_is_refused_and_a_cut_line_left_out()
    {
        static List<RecordedLine> Read(string text) => [.. RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(text)))];
        const string head = """{"k":"recording","t":0,"format":1,"source":"app","robot":"x"}""";
        Assert.Throws<RecordingException>(() => Read(string.Empty));
        Assert.Throws<RecordingException>(() => Read("roll,pitch\n1,2\n"));
        Assert.Throws<RecordingException>(() => Read(head.Replace(":1,", ":2,", StringComparison.Ordinal)));
        Assert.Single(Read(head + "\n{\"k\":\"rx\",\"t\":1,\"hex\":\"20\"}\n{\"k\":\"rx\",\"t\":1.2,\"he"));
    }

    // ---- sanitising ---------------------------------------------------------------------------------

    [Theory]
    [InlineData("Connected to 12:34:56:AB:CD:EF now", "Connected to [address] now")]
    [InlineData("••:••:••:••:CD:EF, MTU 247", "[address], MTU 247")]
    [InlineData("address 0A5E00000B07", "address [address]")]
    [InlineData("BluetoothLE#BluetoothLE12:34:56:ab:cd:ef-11:22:33:44:55:66 gone", "[id] gone")]
    [InlineData("{0000fff1-0000-1000-8000-00805f9b34fb}", "[id]")]
    [InlineData("""cannot open C:\Users\Jo Doe\x\y.json""", "cannot open [path]")]
    [InlineData("see /home/jo/file", "see [path]")]
    [InlineData("""%APPDATA%\BalanceControl\settings.json""", "[path]")]
    [InlineData("port COM6 is busy", "port [port] is busy")]
    [InlineData("at 20:05:41.722 and 8:15 pm", "at [time] and [time]")]
    [InlineData("2026-12-16T21:04:05.123Z", "[time]")]
    [InlineData("jo.doe@example.org wrote", "[mail] wrote")]
    [InlineData("from 192.168.0.12", "from [ip]")]
    [InlineData("Jo Doe on workshop-pc with JDY-31-SPP", "[name] on [name] with [device]")]
    [InlineData("Step 3 of 12, ratio 0.5, firmware 2.0.0, 700 3 33 5 25", "Step 3 of 12, ratio 0.5, firmware 2.0.0, 700 3 33 5 25")]
    [InlineData("roll 3.0 -> 3.1; RAM only", "roll 3.0 -> 3.1; RAM only")]
    public void What_could_say_who_it_was_is_taken_out(string text, string expected)
    {
        var clean = new Sanitiser(["JDY-31-SPP"], ["Jo Doe", "WORKSHOP-PC"]);
        Assert.Equal(expected, clean.Clean(text));
        Assert.Equal(text != expected, clean.Find(text).Count > 0);
        Assert.Empty(clean.Find(expected));
    }

    // ---- export --------------------------------------------------------------------------------------

    private static string Unpack(string path)
    {
        using var zip = new GZipStream(File.OpenRead(path), CompressionMode.Decompress);
        using var text = new StreamReader(zip);
        return text.ReadToEnd();
    }

    [Fact]
    public void An_export_has_the_data_packs_form()
    {
        var result = new RecordingExport(new Sanitiser()).Write(Example, null, _folder);
        Assert.True(result.Success, result.Message);
        Assert.Equal(1, result.Runs);
        Assert.Matches(@"^2026-12-1[67]-a$", Path.GetFileName(result.Folder!)); // the local day

        var name = Path.GetFileName(result.Folder!);
        var csv = Unpack(Path.Combine(result.Folder!, "runs", $"{name}-00.csv.gz")).Split('\n');
        Assert.Equal("t,roll,pitch,yaw,gyro_roll,gyro_pitch,gyro_yaw,fly_a,fly_b,drive,pwm_a,pwm_b,pwm_c", csv[0]);
        Assert.Contains(csv, l => l == "0.112,3.000,1.000,,,,,0,0,0,,,"); // what Bluetooth does not carry stays empty

        var pack = File.ReadLines(Path.Combine(TestVectors.RepoRoot(), "docs", "research", "data-pack", "runs", "index.csv")).First();
        var index = File.ReadAllLines(Path.Combine(result.Folder!, "runs", "index.csv"));
        Assert.Equal(pack, index[0]);
        Assert.Contains("open 2.0.0", index[1], StringComparison.Ordinal);
        Assert.Contains("app (start (Enter key))", index[1], StringComparison.Ordinal);
        Assert.Contains("app (time limit)", index[1], StringComparison.Ordinal);

        var recording = Unpack(Path.Combine(result.Folder!, "recording.jsonl.gz"));
        Assert.DoesNotContain("start_utc", recording, StringComparison.Ordinal);
        Assert.DoesNotContain("something_new", recording, StringComparison.Ordinal);
        Assert.DoesNotContain("21:04", recording, StringComparison.Ordinal);

        // A second one gets the next letter and, name aside, the same bytes.
        var again = new RecordingExport(new Sanitiser()).Write(Example, null, _folder);
        Assert.EndsWith("-b", again.Folder!, StringComparison.Ordinal);
        Assert.Equal(File.ReadAllBytes(Path.Combine(result.Folder!, "recording.jsonl.gz")), File.ReadAllBytes(Path.Combine(again.Folder!, "recording.jsonl.gz")));
    }

    [Fact]
    public void Nothing_personal_gets_into_an_export_whatever_the_recording_holds()
    {
        var path = Path.Combine(_folder, "app.jsonl");
        string[] rows =
        [
            """{"k":"recording","t":0,"format":1,"source":"app","program":"0.6.2","robot":"dual-reaction-wheel-unicycle","demo":false,"start_utc":"2026-12-16T12:00:00Z","owner":"Jo Doe","settings":{"experimental_fw2":true,"Path C:":"x","note":"COM6"}}""",
            """{"k":"event","t":1,"cat":"app","sev":"info","msg":"Jo Doe on 12:34:56:AB:CD:EF","detail":"C:\\Users\\Jo Doe\\a.txt at 20:05","device":"JDY-31-SPP"}""",
            $$"""{"k":"rx","t":2,"hex":"{{Convert.ToHexString("  A:1.7B:-99.0C:24.60"u8)}}"}""",
            $$"""{"k":"rx","t":2,"hex":"{{Convert.ToHexString("Jo Doe"u8)}}"}""",
            $$"""{"k":"bad","t":2,"hex":"{{Convert.ToHexString("12:34:56:AB:CD:EF"u8)}}"}""",
            """{"k":"secret","t":3,"text":"Jo Doe"}""",
            """{"k":"set","t":3,"name":"exe path","value":"x"}""",
            """{"k":"mark","t":4,"script":"u1","step":"a","what":"note","text":"mail jo@doe.org","t2":"Jo Doe"}""",
        ];
        File.WriteAllLines(path, rows);
        var result = new RecordingExport(new Sanitiser(["JDY-31-SPP"], ["Jo Doe"])).Write(path, null, _folder);
        Assert.True(result.Success, result.Message);
        var text = Unpack(Path.Combine(result.Folder!, "recording.jsonl.gz"));
        Assert.DoesNotContain("Doe", text, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("JDY", text, StringComparison.Ordinal);
        Assert.DoesNotContain(Convert.ToHexString("Doe"u8), text, StringComparison.Ordinal);
        Assert.DoesNotContain(Convert.ToHexString("12:34"u8), text, StringComparison.Ordinal);
        Assert.Contains("[name] on [address]", text, StringComparison.Ordinal);
        Assert.Contains("[path] at [time]", text, StringComparison.Ordinal);
        Assert.Contains("\"note\":\"[port]\"", text, StringComparison.Ordinal);
        Assert.Equal(1, text.Split("\"rx\"").Length - 1);
        Assert.Equal(["end", "recording"], new[] { "recording", "end" }.Order()); // both kinds exist in the format
        Assert.Empty(new Sanitiser(["JDY-31-SPP"], ["Jo Doe"]).Find(text.Replace("\"hex\"", string.Empty, StringComparison.Ordinal)));
    }

    /// <summary>The robot id is kept as it is, so a name in it can only be caught by the last search.</summary>
    [Fact]
    public void The_last_search_deletes_an_export_that_is_not_clean()
    {
        var path = Path.Combine(_folder, "2026.jsonl");
        File.WriteAllText(path, """{"k":"recording","t":0,"format":1,"source":"app","robot":"x","settings":{"jo_doe":true}}""" + "\n" + """{"k":"end","t":1}""" + "\n");
        var export = new RecordingExport(new Sanitiser(null, ["README"])); // the one file name every export has
        var result = export.Write(path, null, _folder);
        Assert.False(result.Success);
        Assert.Contains("[name]", result.Message, StringComparison.Ordinal);
        Assert.Empty(Directory.EnumerateDirectories(_folder));
    }

    /// <summary>The 200 Hz stream is joined by its start time, and its run replaces the app's coarse one.</summary>
    [Fact]
    public void A_usb_recording_is_joined()
    {
        var usb = Path.Combine(_folder, "usb.jsonl");
        using (var w = new StreamWriter(usb))
        {
            w.WriteLine("""{"k":"recording","t":0,"format":1,"source":"usb","program":"0.6.2","robot":"dual-reaction-wheel-unicycle","demo":false,"start_utc":"2026-12-16T21:04:07.123Z"}""");
            for (var i = 0; i < 3000; i++)
            {
                var on = i is >= 2000 and < 2600 && i != 2100 ? 120 : 0; // begins 10 s in: 12 s in the app's recording
                w.WriteLine(string.Create(CultureInfo.InvariantCulture, $$"""{"k":"f1","t":{{i * 0.005:0.0000}},"v":[3.1,1.2,40,1,2,3,{{on / 10}},-4,2,{{on}},0,0]}"""));
                if (i % 200 == 0)
                {
                    w.WriteLine(string.Create(CultureInfo.InvariantCulture, $$"""{"k":"f2","t":{{i * 0.005:0.0000}},"layout":2,"version":200,"mode":0,"reason":{{(i >= 2600 ? 7 : 0)}},"flags":2,"zero_roll":3,"zero_pitch":1,"est_roll":3.1,"features":5,"battery_v":24.5}"""));
                }
            }
        }

        var result = new RecordingExport(new Sanitiser()).Write(Example, usb, _folder);
        Assert.True(result.Success, result.Message);
        var name = Path.GetFileName(result.Folder!);
        var index = File.ReadAllLines(Path.Combine(result.Folder!, "runs", "index.csv"));
        Assert.Equal(2, index.Length); // one run, not two
        var cells = index[1].Split(',');
        Assert.Equal(("12.000", "3.00", "7"), (cells[5], cells[6], cells[11]));
        Assert.Equal(("usb", "200"), (cells[^2], cells[^1]));
        var csv = Unpack(Path.Combine(result.Folder!, "runs", $"{name}-00.csv.gz")).TrimEnd('\n').Split('\n');
        Assert.Equal(1 + 400 + 600 + 400, csv.Length);
        Assert.StartsWith("-2.000,3.100,1.200,40.000,1,2,3,", csv[1], StringComparison.Ordinal);
        Assert.True(File.Exists(Path.Combine(result.Folder!, "states2", name + ".csv")));
        Assert.False(Directory.Exists(Path.Combine(result.Folder!, "states")));
        Assert.True(File.Exists(Path.Combine(result.Folder!, "usb.jsonl.gz")));
    }

    /// <summary>Alone, a USB recording still says which firmware it was, and a negative angle stays a number.</summary>
    [Fact]
    public void A_usb_recording_alone_names_the_firmware()
    {
        var usb = Path.Combine(_folder, "usb.jsonl");
        string[] rows =
        [
            """{"k":"recording","t":0,"format":1,"source":"usb","program":"0.6.2","robot":"dual-reaction-wheel-unicycle","demo":false}""",
            """{"k":"f2","t":0,"layout":1,"version":100,"mode":2,"reason":0,"flags":2,"features":7}""",
            """{"k":"f1","t":0.005,"v":[3.1,-0.28,40,1,2,3,4,-4,2,120,0,0]}""",
        ];
        File.WriteAllLines(usb, rows);
        var result = new RecordingExport(new Sanitiser()).Write(null, usb, _folder);
        var cells = File.ReadAllLines(Path.Combine(result.Folder!, "runs", "index.csv"))[1].Split(',');
        Assert.Equal(("rework 1.0.0", "3.10", "-0.28"), (cells[2], cells[7], cells[8]));
    }

    [Fact]
    public void A_damaged_file_leaves_no_half_export()
    {
        var path = Path.Combine(_folder, "x.jsonl");
        File.WriteAllText(path, "not a recording");
        Assert.False(new RecordingExport(new Sanitiser()).Write(path, null, _folder).Success);
        Assert.False(new RecordingExport(new Sanitiser()).Write(Path.Combine(_folder, "missing"), null, _folder).Success);
        Assert.Empty(Directory.EnumerateDirectories(_folder));
    }

    /// <summary>
    /// A run without the USB cable: the open firmware's fast data is recorded frame by frame, and the export makes a run of it in the data
    /// pack's columns, 50 rows a second, with the heading and the motor commands that the status line does not carry.
    /// </summary>
    [Fact]
    public void A_run_with_fast_data_is_exported_at_50_rows_a_second_with_its_heading()
    {
        using var rig = new UniRig();
        rig.Open(204);
        (rig.Pages[0], rig.Pages[1], rig.Pages[2]) = ([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25]);
        Assert.True(rig.Safety.SetFastData(true));
        Assert.True(rig.Safety.SetFastDataMost(50));
        using var recorder = Record(rig);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(3000);
        rig.Safety.RequestStart("Enter key");
        for (var i = 0; i < 10 && !rig.Safety.Status.IsRunning; i++)
        {
            rig.Idle(25);
        }

        (rig.WheelA, rig.WheelB) = (12, -12);
        for (var i = 0; i < 80; i++)
        {
            rig.Heading = -30 + (i * 4.5); // it turns through 360 degrees
            rig.Idle(100);
        }

        rig.Idle(3000); // the run limit ends it
        Assert.False(rig.Safety.Status.IsRunning);
        (rig.Roll, rig.Pitch, rig.WheelA, rig.WheelB) = (1.7, -95.0, 0, 0);
        rig.Advance(4000);
        rig.Disconnect();
        rig.Advance(1000);

        var lines = _store.Lines();
        var data = lines.Where(l => l.Kind == "fd").ToList();
        Assert.InRange(data.Count, 600, 900);
        Assert.All(data, l => Assert.Equal(4, l.Number("every")));
        Assert.All(data.Zip(data.Skip(1)), pair => Assert.Equal(4, pair.Second.Number("tick") - pair.First.Number("tick"))); // none missing
        Assert.Contains(data, l => l.Number("yaw") > 300);
        Assert.Contains(lines, l => l.Kind == "fs" && l.Number("mode") == 2 && l.Number("battery_v") == 24.9 && l.Number("est_roll") == 3.0);
        Assert.Contains(lines, l => l.Kind == "tx" && l.Text("name") == "show_flags" && l.Text("why")!.StartsWith("fast data", StringComparison.Ordinal));

        var path = Path.Combine(_folder, "20261221-190000-app.jsonl");
        File.WriteAllText(path, _store.Files[0].ToString());
        var result = new RecordingExport(new Sanitiser(["JDY-31-SPP"], ["Jo Doe", "WORKSHOP-PC"])).Write(path, null, _folder);
        Assert.True(result.Success, result.Message);
        Assert.Equal(1, result.Runs);
        var name = Path.GetFileName(result.Folder!);
        var index = File.ReadAllLines(Path.Combine(result.Folder!, "runs", "index.csv"));
        Assert.EndsWith(",fast,50", index[1], StringComparison.Ordinal);
        Assert.Contains("open 2.0.4", index[1], StringComparison.Ordinal);
        Assert.Contains("app (start (Enter key))", index[1], StringComparison.Ordinal);
        Assert.Contains("app (time limit)", index[1], StringComparison.Ordinal);

        var csv = Unpack(Path.Combine(result.Folder!, "runs", $"{name}-00.csv.gz")).Split('\n', StringSplitOptions.RemoveEmptyEntries);
        Assert.Equal("t,roll,pitch,yaw,gyro_roll,gyro_pitch,gyro_yaw,fly_a,fly_b,drive,pwm_a,pwm_b,pwm_c", csv[0]);
        var rows = csv.Skip(1).Select(r => r.Split(',')).ToList();
        var t = rows.Select(r => double.Parse(r[0], System.Globalization.CultureInfo.InvariantCulture)).ToList();
        Assert.All(t.Zip(t.Skip(1)), pair => Assert.Equal(0.02, pair.Second - pair.First, 6)); // the robot's own steps, 20 ms apart
        Assert.InRange(t[0], -2.001, -1.9); // two seconds before the motors came on
        Assert.InRange(t[^1], 11.9, 12.1); // and two after: the run was 10 s
        Assert.Contains(rows, r => r[0] == "0.000" && r[1] == "3.00" && r[2] == "1.00" && r[4].Length == 0 && r[7] == "12" && r[8] == "-12" && r[10] == "560" && r[11] == "-560" && r[12] == "96");
        Assert.Contains(rows, r => double.Parse(r[3], System.Globalization.CultureInfo.InvariantCulture) > 300);
        Assert.All(rows.Where(r => r[0].StartsWith('-')), r => Assert.Equal(("0", "0", "0"), (r[10], r[11], r[12])));

        // The same run from a link whose module overran: ten frames come after the ten behind them, and those come twice. It is still one run, every row in its place.
        var mixed = _store.Files[0].ToString().Split('\n').ToList();
        var frames = Enumerable.Range(0, mixed.Count).Where(i => mixed[i].Contains("\"k\":\"fd\"", StringComparison.Ordinal)).Skip(300).Take(20).ToList();
        var texts = frames.ConvertAll(i => mixed[i]);
        for (var i = 0; i < 20; i++)
        {
            mixed[frames[i]] = texts[(i + 10) % 20] + (i == 19 ? "\n" + string.Join('\n', texts.Skip(10)) : string.Empty);
        }

        var overrun = Path.Combine(_folder, "20261221-191000-app.jsonl");
        File.WriteAllText(overrun, string.Join('\n', mixed));
        var other = new RecordingExport(new Sanitiser(["JDY-31-SPP"], ["Jo Doe", "WORKSHOP-PC"])).Write(overrun, null, _folder);
        Assert.Equal(1, other.Runs);
        Assert.Equal(csv, Unpack(Path.Combine(other.Folder!, "runs", $"{Path.GetFileName(other.Folder!)}-00.csv.gz")).Split('\n', StringSplitOptions.RemoveEmptyEntries));

        // The notifications stay in the export, frames and all, so that it can be replayed; what the recorder wrote is all still there.
        var exported = RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(Unpack(Path.Combine(result.Folder!, "recording.jsonl.gz"))))).ToList();
        Assert.Equal(lines.Count(l => l.Kind == "rx"), exported.Count(l => l.Kind == "rx"));
        Assert.Equal(data.Count, exported.Count(l => l.Kind == "fd"));
        Assert.Contains("fast", File.ReadAllText(Path.Combine(result.Folder!, "README.txt")), StringComparison.Ordinal);
        Assert.DoesNotContain(lines, l => l.Kind == "fl");                               // 2.0.4 tells nothing of its law ...
        Assert.False(Directory.Exists(Path.Combine(result.Folder!, "law")));             // ... and its export is what it always was
    }

    /// <summary>
    /// Open firmware 2.3.0 (F7): after a run the app fetches the robot's black box, and its frames go into the recording as they came,
    /// one line each, with what the law told by itself. The export keeps both; a frame whose checksum is wrong would not get into it.
    /// </summary>
    [Fact]
    public void The_black_box_and_the_notes_of_the_law_are_recorded_and_exported()
    {
        using var rig = new UniRig();
        rig.Open(230);
        (rig.Pages[0], rig.Pages[1], rig.Pages[2]) = ([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25]);
        Assert.True(rig.Safety.SetFastData(true));
        using var recorder = Record(rig);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(3000);
        rig.Safety.RequestStart("Enter key");
        for (var i = 0; i < 10 && !rig.Safety.Status.IsRunning; i++)
        {
            rig.Idle(25);
        }

        (rig.WheelA, rig.WheelB) = (12, -12);
        rig.Idle(4000);
        rig.Tell(FastNoteFrame.WallFelt, -7, 1234);
        rig.Idle(8000); // the run limit ends it
        Assert.False(rig.Safety.Status.IsRunning);
        (rig.Roll, rig.Pitch, rig.WheelA, rig.WheelB) = (1.7, -95.0, 0, 0);
        rig.Advance(14_000);
        Assert.Equal(1, rig.Telemetry.Snapshot().Box?.Fetches);
        rig.Disconnect();
        rig.Advance(1000);

        var lines = _store.Lines();
        var box = lines.Where(l => l.Kind == "bb").ToList();
        Assert.Equal(12 + 96 + 48, box.Count);
        var frames = box.Select(l => Assert.IsType<FastBoxFrame>(UnicycleFastData.Decode(l.Bytes("hex")!))).ToList();
        Assert.Equal([1, 2, 3], frames.Select(f => f.Part).Distinct());
        Assert.Equal(90, frames.Where(f => f.Part == 1).Sum(f => f.Records));
        Assert.True(frames[^1] is { Part: 3, Slot: 5, Last: true });
        var first = Convert.FromHexString(string.Concat(frames.Skip(1).Take(96).Select(f => f.Hex[4..24])));
        Assert.Equal(Enumerable.Range(0, 960).Select(i => (byte)(i * 7)), first); // slot 0, byte for byte
        var note = Assert.Single(lines, l => l.Kind == "fn");
        Assert.Equal((2.0, -7.0, 1234.0), (note.Number("what"), note.Number("a"), note.Number("b")));
        Assert.Contains(lines, l => l.Kind == "tx" && l.Text("name") == "fetch_box");

        var path = Path.Combine(_folder, "20261224-090000-app.jsonl");
        File.WriteAllText(path, _store.Files[0].ToString().Replace(box[5].Text("hex")!, box[5].Text("hex")![..24] + "00", StringComparison.Ordinal)); // one frame damaged on the way to the file
        var result = new RecordingExport(new Sanitiser(["JDY-31-SPP"], ["Jo Doe", "WORKSHOP-PC"])).Write(path, null, _folder);
        Assert.True(result.Success, result.Message);
        var exported = RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(Unpack(Path.Combine(result.Folder!, "recording.jsonl.gz"))))).ToList();
        Assert.Equal(box.Count - 1, exported.Count(l => l.Kind == "bb"));
        Assert.Single(exported, l => l.Kind == "fn" && l.Number("what") == 2);
    }

    /// <summary>
    /// Open firmware 2.1.1 tells what its control law learned and is about, in every other state frame's place. The app records each such
    /// frame, and the export lists them with the run and the second they fell into.
    /// </summary>
    [Fact]
    public void What_the_control_law_tells_is_recorded_and_exported_with_its_run()
    {
        using var rig = new UniRig();
        rig.Open(211);
        (rig.Pages[0], rig.Pages[1], rig.Pages[2]) = ([720, 900, 600, 100, 10], [620, 560, 200, 250, 300], [60, 20, 10, 90, 25]);
        Assert.True(rig.Safety.SetFastData(true));
        Assert.True(rig.Safety.SetFastDataMost(50));
        using var recorder = Record(rig);
        rig.Connect();
        rig.MeasureBalancePoint();
        Assert.True(rig.Safety.SetSupervised(true, confirmed: true).Success);
        Assert.True(rig.Safety.SetRunLimit(TimeSpan.FromSeconds(10)));
        rig.Upright();
        rig.Advance(400);
        Assert.True(rig.Safety.Arm(DriveMode.Supervised, confirmed: true).Success);
        rig.Idle(3000);
        rig.Safety.RequestStart("Enter key");
        for (var i = 0; i < 10 && !rig.Safety.Status.IsRunning; i++)
        {
            rig.Idle(25);
        }

        rig.Idle(11000); // the run limit ends it
        Assert.False(rig.Safety.Status.IsRunning);
        rig.Advance(4000);
        rig.Disconnect();
        rig.Advance(1000);

        var lines = _store.Lines();
        var law = lines.Where(l => l.Kind == "fl").ToList();
        Assert.InRange(law.Count, 4, 12); // one in two seconds while the fast data was on
        Assert.All(law, l => Assert.Equal((1.0, 1.0, 1.29, 1.0, 6.0), (l.Number("grip"), l.Number("strength"), l.Number("stop_cost"), l.Number("gentle"), l.Number("steering"))));
        Assert.All(law, l => Assert.NotNull(l.Number("tick")));
        Assert.All(law.Zip(law.Skip(1)), pair => Assert.Equal(400, pair.Second.Number("tick") - pair.First.Number("tick")));
        Assert.Contains(lines, l => l.Kind == "fs"); // the state still comes, in the even seconds
        var data = lines.Where(l => l.Kind == "fd").ToList();
        Assert.All(data.Zip(data.Skip(1)), pair => Assert.Equal(4, pair.Second.Number("tick") - pair.First.Number("tick"))); // and no data frame gave way to it

        var path = Path.Combine(_folder, "20261223-100000-app.jsonl");
        File.WriteAllText(path, _store.Files[0].ToString());
        var result = new RecordingExport(new Sanitiser(["JDY-31-SPP"], ["Jo Doe", "WORKSHOP-PC"])).Write(path, null, _folder);
        Assert.True(result.Success, result.Message);
        Assert.Equal(1, result.Runs);
        var name = Path.GetFileName(result.Folder!);
        var csv = File.ReadAllLines(Path.Combine(result.Folder!, "law", name + ".csv"));
        Assert.Equal("rec_s,frame,run,t,phase,asked,phase_s,sweeps,to_go,plan_common,plan_speed,grip,creep,stop_cost,gentle,strength,steering,tyre", csv[0]);
        Assert.Equal(law.Count, csv.Length - 1);
        var rows = csv.Skip(1).Select(r => r.Split(',').Select(x => double.Parse(x, System.Globalization.CultureInfo.InvariantCulture)).ToArray()).ToList();
        Assert.All(rows, r => Assert.Equal(18, r.Length));
        var inRun = rows.Where(r => r[2] == 0).ToList();
        Assert.InRange(inRun.Count, 2, 8);                 // those of the run and of the two seconds before and after it; the rest belong to no run
        Assert.All(inRun, r => Assert.InRange(r[3], -2.1, 12.1));
        Assert.Contains(inRun, r => r[3] is > 0 and < 10);
        Assert.All(rows.Where(r => r[2] < 0), r => Assert.Equal((-1.0, 0.0), (r[2], r[3])));
        Assert.All(rows, r => Assert.Equal((1.0, 1.29, 1.0), (r[11], r[13], r[15])));

        // The lines themselves stay in the exported recording.
        var exported = RecordingReader.Read(new MemoryStream(Encoding.UTF8.GetBytes(Unpack(Path.Combine(result.Folder!, "recording.jsonl.gz"))))).ToList();
        Assert.Equal(law.Count, exported.Count(l => l.Kind == "fl"));
    }

    /// <summary>The recorder writes only kinds that the export knows, so nothing it records gets lost on the way.</summary>
    [Fact]
    public void Every_kind_the_recorder_writes_survives_the_export()
    {
        using var rig = new UniRig();
        using var recorder = Record(rig);
        rig.Connect();
        rig.Safety.ReportInput(new DriveIntent(1, 0));
        rig.Advance(100);
        rig.Disconnect();
        rig.Advance(600);
        var export = new RecordingExport(new Sanitiser());
        Assert.All(_store.Lines(), line =>
        {
            var kept = export.Sanitised(line);
            Assert.NotNull(kept);
            Assert.Equal(line.Fields.EnumerateObject().Select(p => p.Name).Order(), JsonDocument.Parse(kept).RootElement.EnumerateObject().Select(p => p.Name).Order());
        });
    }
}
