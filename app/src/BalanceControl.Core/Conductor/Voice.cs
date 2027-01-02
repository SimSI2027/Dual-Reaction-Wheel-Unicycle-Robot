namespace BalanceControl.Core.Conductor;

/// <summary>The words the app understands. Nothing else is listened for, and none of them can arm the robot or start a motor.</summary>
public enum VoiceCommand
{
    Ready,
    Done,
    Repeat,
    Skip,
    Back,

    /// <summary>An extra emergency stop. The Space key, the STOP button and the robot's own stops stay.</summary>
    Stop,

    /// <summary>Reads the angles aloud.</summary>
    Angle,

    /// <summary>Reads the wheel speeds aloud.</summary>
    Wheels,

    /// <summary>Reads the state aloud: connection, armed or not, battery, which step.</summary>
    Status,

    /// <summary>
    /// "Too close" (the owner's order F32, 2027-01-01: "One large key, or the word 'close', means TOO CLOSE"): while the robot walks its safe zone, it
    /// stops and that side of the zone comes in. It can only stop the robot and make its zone smaller.
    /// </summary>
    Close,
}

/// <summary>A word that was recognised, and how sure the recogniser is (0 to 1).</summary>
/// <param name="DuringSpeech">It began while the app itself was speaking: the microphone may have heard the app.</param>
public sealed record VoiceHeard(VoiceCommand Command, double Confidence, bool DuringSpeech);

/// <summary>Speech out and words in. Offline: the Windows speech engine on this PC, no service.</summary>
public interface IVoice
{
    /// <summary>The app can speak.</summary>
    bool CanSpeak { get; }

    /// <summary>The app can hear; otherwise <see cref="Problem"/> says why not, and the buttons do everything.</summary>
    bool CanHear { get; }

    string? Problem { get; }

    event EventHandler<VoiceHeard>? Heard;

    /// <summary>How loud the microphone is now, 0 to 100, while it listens. Nothing of the sound itself is kept.</summary>
    event EventHandler<int>? Loudness;

    /// <summary>Says it now. What was being said is cut off.</summary>
    void Say(string text);

    /// <summary>Opens or closes the microphone.</summary>
    void Listen(bool on);

    void Quiet();
}
