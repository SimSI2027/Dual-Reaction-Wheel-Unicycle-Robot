namespace BalanceControl.Core.Telemetry;

/// <summary>One decoded notification from the bike (FFF1).</summary>
public abstract record TelemetryPacket;

/// <summary>Fast packet, 25 per second: roll in degrees, raw gyro rate, reaction-wheel value.</summary>
public sealed record FastPacket(double Roll, int Gyro, int Wheel) : TelemetryPacket
{
    /// <summary>The second angle, for a device that balances in two directions.</summary>
    public double? Pitch { get; init; }

    /// <summary>The second balancing actuator (reaction wheel B), when there is one.</summary>
    public int? WheelB { get; init; }
}

/// <summary>Slow packet, about every 0.84 s per tag: a PID gain or the battery reading.</summary>
public sealed record SlowPacket(string Tag, string Raw, double? Value) : TelemetryPacket;

/// <summary>Anything that is neither; kept as hex for the log.</summary>
public sealed record MalformedPacket(string Hex) : TelemetryPacket;

/// <summary>
/// One frame of the open firmware's fast data (docs/firmware-spec/02-protocol.md, PR-19; from 2.0.4), sent between the status lines
/// when the app asked for it: what the USB cable carried, at 50 or 25 a second.
/// </summary>
public abstract record FastFramePacket : TelemetryPacket;

/// <summary>
/// A data frame. Angles in degrees as they were in the frame's control step; wheel speeds and commands are the mean since the frame
/// before. <see cref="Tick"/>, <see cref="Heading"/> and <see cref="Lost"/> are put together by the decoder from the state frame
/// before it: null until one was seen.
/// </summary>
public sealed record FastDataFrame(
    int Every, int Count, double Roll, double Pitch, double HeadingPart, double FlyA, double FlyB, double Drive, int PwmA, int PwmB, int PwmC)
    : FastFramePacket
{
    /// <summary>The robot's control step this frame was made in, counted from its switch-on (5 ms each).</summary>
    public int? Tick { get; init; }

    /// <summary>The heading in full, in degrees, positive = turned left; the frame itself carries it modulo 163.84°.</summary>
    public double? Heading { get; init; }

    /// <summary>Frames that are missing just before this one.</summary>
    public int Lost { get; init; }

    /// <summary>Frames a second at this rate.</summary>
    public int PerSecond => 200 / Every;
}

/// <summary>A state frame: once a second, and at once when the robot's mode changes.</summary>
public sealed record FastStateFrame(int Tick, int Mode, int Reason, double Battery, double Heading, double BalanceRoll, double BalancePitch, int Late)
    : FastFramePacket;

/// <summary>
/// A law frame (open firmware 2.1.1 and later): what the control law has learned and what it is about, in every other state frame's
/// place, so once every two seconds. Read and recorded only: no rule of the app acts on it. <see cref="Phase"/>: 0 holding, 1 a burst,
/// 2 coasting, 3 its let-down, 4 planning, 5 winding up, 6 sweeping, 7 easing, 8 letting down, 9 the last degrees. <see cref="Asked"/>:
/// bits, 8 a turn by angle, 4 a turn by key, 2 a drive is steered, 1 the heading hold's own burst.
/// </summary>
public sealed record FastLawFrame(
    int Phase, int Asked, double PhaseSeconds, int Sweeps, double ToGo, int PlanCommon, double PlanSpeed, double Grip, double Creep, double StopCost,
    double Gentle, double Strength, double Steering, double Tyre)
    : FastFramePacket
{
    /// <summary>The control step of the data frame before it; the frame itself carries no time and was made within the 4 or 8 steps after that.</summary>
    public int? Tick { get; init; }
}

/// <summary>
/// One frame of a black box being fetched (open firmware 2.3.0 on; firmware-spec PR-22): what the robot recorded of its last run at 200 a
/// second. <see cref="Part"/>: 1 the head of a slot, 2 ten bytes of its records, 3 its end. The app does not take it apart: the thirteen
/// bytes go into the recording as they came, and docs/research/data-pack/prep/fast_frames.py puts the slots together and checks them.
/// </summary>
/// <param name="Part">1 head, 2 data, 3 end.</param>
/// <param name="Slot">Which slot, 0 to 5; -1 for a data frame, which does not say.</param>
/// <param name="Records">Head: how many records the slot holds.</param>
/// <param name="Last">End: this was the last slot of what was asked for.</param>
/// <param name="Hex">The frame.</param>
public sealed record FastBoxFrame(int Part, int Slot, int Records, bool Last, string Hex) : FastFramePacket;

/// <summary>
/// What the control law tells at once (open firmware 2.3.0 on; firmware-spec PR-23), between the fast data: 1 the laws chosen, 2 a wall
/// felt, 3 rolled back from it, 4 the heading let go to keep the speed, 5 a drive ended because the reaction wheels were used up;
/// 2.5.0 (PR-24): 6 and 7 its place and direction from home, 8 home reached.
/// </summary>
public sealed record FastNoteFrame(int Tick, int What, int TurnLaw, int DriveLaw, int A, int B) : FastFramePacket
{
    public const int LawsChosen = 1;
    public const int WallFelt = 2;
    public const int RolledBack = 3;
    public const int HeadingLetGo = 4;
    public const int WheelsSpent = 5;

    /// <summary>2.5.0, twice a second in turn: where it stands from home, <see cref="A"/> cm ahead and <see cref="B"/> cm to the left, as home faces.</summary>
    public const int Place = 6;

    /// <summary>2.5.0: which way it faces from home's direction (<see cref="A"/>) and where its course is (<see cref="B"/>), 0.1°, positive = left.</summary>
    public const int Faces = 7;

    /// <summary>2.5.0: it has come home, or has given up: <see cref="A"/> mm from it and <see cref="B"/> 0.1° off its direction, by its own count.</summary>
    public const int HomeReached = 8;

    public string Text => What switch
    {
        LawsChosen => "laws chosen",
        WallFelt => "wall felt",
        RolledBack => "rolled back",
        HeadingLetGo => "heading let go",
        WheelsSpent => "reaction wheels used up",
        Place => "its place from home",
        Faces => "its direction from home's",
        HomeReached => "home",
        _ => "?",
    };
}

/// <summary>Thirteen bytes that began like a frame of fast data and whose checksum is wrong. Not a garbled status line.</summary>
public sealed record DamagedFramePacket(string Hex) : TelemetryPacket;
