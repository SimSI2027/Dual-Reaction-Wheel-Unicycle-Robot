using System.Diagnostics;
using System.Globalization;
using System.Speech.Recognition;
using System.Speech.Synthesis;
using BalanceControl.Core.Conductor;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Services;

/// <summary>
/// Speech in and out with the engine that is part of Windows (System.Speech). Everything stays on this PC: no service, no account,
/// nothing recorded. It acts on a fixed list of words only, and listens only while a test or a countdown start runs, or while armed with
/// the bench day setting on.
/// <para>
/// With the words alone, the engine presses everything it hears into one of them: "lay it down" became "done", 98 % sure (tried
/// 2026-12-16). So a free dictation competes with the words and takes ordinary talk. What it takes is dropped at once, never shown,
/// logged or kept; only a "stop" in it counts. Without the dictation there is no listening at all.
/// </para>
/// </summary>
public sealed class WindowsVoice(ILogger<WindowsVoice> logger) : IVoice, IDisposable
{
    /// <summary>The room still rings for a moment after the app spoke.</summary>
    private static readonly TimeSpan Echo = TimeSpan.FromMilliseconds(250);

    private static readonly (string Words, VoiceCommand Command)[] Vocabulary =
    [
        ("ready", VoiceCommand.Ready),
        ("done", VoiceCommand.Done),
        ("repeat", VoiceCommand.Repeat),
        ("skip", VoiceCommand.Skip),
        ("back", VoiceCommand.Back),
        ("stop", VoiceCommand.Stop),
        ("stop stop", VoiceCommand.Stop),
        ("stop stop stop", VoiceCommand.Stop),
        ("angle", VoiceCommand.Angle),
        ("wheels", VoiceCommand.Wheels),
        ("status", VoiceCommand.Status),
        ("close", VoiceCommand.Close),
        ("too close", VoiceCommand.Close),
    ];

    private const string Words = "words";

    /// <summary>Low, so that a single clear word wins; tried with every script text and two voices.</summary>
    private const float TalkWeight = 0.1f;

    private readonly object _gate = new();
    private readonly object _queueGate = new();
    private volatile SpeechSynthesizer? _speaker;
    private volatile SpeechRecognitionEngine? _ear;
    private bool _prepared;
    private bool _listening;
    private volatile bool _wanted;
    private Task _queue = Task.CompletedTask;
    private int _latest;
    private bool _speaking;
    private long _spokeUntil;
    private bool _disposed;

    public event EventHandler<VoiceHeard>? Heard;

    public event EventHandler<int>? Loudness;

    // Read without the lock: opening the engine holds it for seconds, and the screen asks.
    public bool CanSpeak => _speaker is not null;

    public bool CanHear => _ear is not null;

    public string? Problem { get; private set; }

    /// <summary>
    /// Opens the speech engine, once, away from the user interface's thread: what it hears must not wait for the screen, above all
    /// not a "stop".
    /// </summary>
    public Task PrepareAsync() => Task.Run(Prepare);

    private void Prepare()
    {
        lock (_gate)
        {
            if (_prepared || _disposed)
            {
                return;
            }

            _prepared = true;
            OpenSpeaker();
            OpenEar();
            if (_wanted)
            {
                ListenLocked(true);
            }
        }
    }

    /// <summary>
    /// Returns at once: the safety controller's thread brings the countdown here. One after the other, and what a newer text has
    /// overtaken is not said at all, so a number never comes late.
    /// </summary>
    public void Say(string text)
    {
        var number = Interlocked.Increment(ref _latest);
        Enqueue(() =>
        {
            if (number == Volatile.Read(ref _latest))
            {
                SayNow(text);
            }
        });
    }

    public void Quiet()
    {
        lock (_gate)
        {
            _speaker?.SpeakAsyncCancelAll();
        }
    }

    public void Listen(bool on)
    {
        _wanted = on;
        Enqueue(() =>
        {
            lock (_gate)
            {
                ListenLocked(_wanted);
            }
        });
    }

    public void Dispose()
    {
        lock (_gate)
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            ListenLocked(false);
            _ear?.Dispose();
            _ear = null;
            _speaker?.Dispose();
            _speaker = null;
        }
    }

    private void Enqueue(Action action)
    {
        lock (_queueGate)
        {
            _queue = _queue.ContinueWith(
                _ =>
                {
                    Prepare();
                    action();
                },
                CancellationToken.None, TaskContinuationOptions.None, TaskScheduler.Default);
            _ = _queue.ContinueWith(
                t => logger.LogWarning(t.Exception, "Speech failed"), CancellationToken.None, TaskContinuationOptions.OnlyOnFaulted, TaskScheduler.Default);
        }
    }

    private void SayNow(string text)
    {
        lock (_gate)
        {
            if (_speaker is null)
            {
                return;
            }

            try
            {
                _speaker.SpeakAsyncCancelAll();
                _speaking = true;
                _speaker.SpeakAsync(text);
            }
            catch (Exception ex) when (ex is InvalidOperationException or System.Runtime.InteropServices.COMException)
            {
                _speaking = false;
                logger.LogWarning(ex, "Speaking failed");
            }
        }
    }

    private void OpenSpeaker()
    {
        try
        {
            var speaker = new SpeechSynthesizer { Rate = 0, Volume = 100 };
            speaker.SetOutputToDefaultAudioDevice();
            var english = speaker.GetInstalledVoices().FirstOrDefault(v => v.Enabled && v.VoiceInfo.Culture.TwoLetterISOLanguageName == "en");
            if (english is not null)
            {
                speaker.SelectVoice(english.VoiceInfo.Name);
            }

            speaker.SpeakCompleted += (_, _) =>
            {
                lock (_gate)
                {
                    _speaking = speaker.State == SynthesizerState.Speaking;
                    _spokeUntil = Stopwatch.GetTimestamp();
                }
            };
            _speaker = speaker;
        }
        catch (Exception ex) when (IsSpeechFailure(ex))
        {
            logger.LogWarning(ex, "No speech output");
            Problem = "Windows cannot speak here: no voice or no speaker. The text on the screen is all you get.";
        }
    }

    private void OpenEar()
    {
        try
        {
            var engine = SpeechRecognitionEngine.InstalledRecognizers().FirstOrDefault(r => r.Culture.TwoLetterISOLanguageName == "en");
            if (engine is null)
            {
                Problem = "Windows has no English speech recognition here. Add it in Windows Settings, Time & language, Speech. Until then use the buttons.";
                return;
            }

            var ear = CreateEar(engine);
            ear.SetInputToDefaultAudioDevice();
            ear.SpeechRecognized += OnRecognized;
            ear.AudioLevelUpdated += (_, e) => Loudness?.Invoke(this, e.AudioLevel);
            _ear = ear;
        }
        catch (Exception ex) when (IsSpeechFailure(ex))
        {
            logger.LogWarning(ex, "No speech input");
            Problem = "No microphone, or Windows does not let desktop apps use it (Settings, Privacy, Microphone). Use the buttons.";
        }
    }

    /// <summary>The recogniser with its words and the competing dictation, still without a microphone.</summary>
    internal static SpeechRecognitionEngine CreateEar(RecognizerInfo engine)
    {
        var ear = new SpeechRecognitionEngine(engine);
        try
        {
            var words = new Choices();
            foreach (var (text, command) in Vocabulary)
            {
                words.Add(new SemanticResultValue(text, (int)command));
            }

            ear.LoadGrammar(new Grammar(new GrammarBuilder(new SemanticResultKey("command", words)) { Culture = engine.Culture }) { Name = Words });
            ear.LoadGrammar(new DictationGrammar { Name = "talk", Weight = TalkWeight });
            return ear;
        }
        catch
        {
            ear.Dispose();
            throw;
        }
    }

    /// <summary>The command in what was heard; null for ordinary talk.</summary>
    internal static VoiceCommand? CommandIn(RecognitionResult result) =>
        result.Grammar?.Name == Words && result.Semantics.ContainsKey("command") && result.Semantics["command"].Value is int code ? (VoiceCommand)code
        : result.Words.Any(w => w.Text.Equals("stop", StringComparison.OrdinalIgnoreCase)) ? VoiceCommand.Stop
        : null;

    private void ListenLocked(bool on)
    {
        if (_ear is null || on == _listening)
        {
            return;
        }

        try
        {
            if (on)
            {
                _ear.RecognizeAsync(RecognizeMode.Multiple);
            }
            else
            {
                _ear.RecognizeAsyncCancel();
            }

            _listening = on;
        }
        catch (Exception ex) when (IsSpeechFailure(ex))
        {
            logger.LogWarning(ex, "Listening failed");
            Problem = "The microphone went away. Use the buttons.";
        }
    }

    private void OnRecognized(object? sender, SpeechRecognizedEventArgs e)
    {
        if (e.Result is not { } result || CommandIn(result) is not { } command)
        {
            return;
        }

        bool own;
        lock (_gate)
        {
            // When the word began: now, less the length of what was heard.
            var began = Stopwatch.GetTimestamp() - (long)(((result.Audio?.Duration ?? TimeSpan.Zero) + Echo).TotalSeconds * Stopwatch.Frequency);
            own = _speaking || began < _spokeUntil;
        }

        logger.LogInformation("Heard {Word}, confidence {Confidence}", command, result.Confidence.ToString("0.00", CultureInfo.InvariantCulture));
        Heard?.Invoke(this, new VoiceHeard(command, result.Confidence, own));
    }

    private static bool IsSpeechFailure(Exception ex) =>
        ex is InvalidOperationException or ArgumentException or PlatformNotSupportedException or UnauthorizedAccessException
            or System.IO.IOException or System.Runtime.InteropServices.COMException;
}

/// <summary>For screenshots: no sound, no microphone.</summary>
public sealed class SilentVoice : IVoice
{
    public bool CanSpeak => false;

    public bool CanHear => false;

    public string? Problem => "Speech is off while screenshots are taken.";

    public event EventHandler<VoiceHeard>? Heard
    {
        add { }
        remove { }
    }

    public event EventHandler<int>? Loudness
    {
        add { }
        remove { }
    }

    public void Say(string text)
    {
    }

    public void Listen(bool on)
    {
    }

    public void Quiet()
    {
    }
}
