using BalanceControl.Core.Devices.Unicycle;

namespace BalanceControl.Simulator;

/// <summary>
/// What the open firmware has from 2.9.3 on, as far as the app can see it: the gyro's scale told by command 66 (PR-26), said again at the beginning of a
/// run (note 13), and a half turn that goes round the way its wheels pay for once a scale was told (CT-34). And the owner's hands that turn it at a
/// wall, with a gyro that is off, so that the calibration can be tried without a robot.
/// </summary>
public sealed partial class SimulatedUnicycle
{
    private GyroScale? _scale; // told since it was switched on
    private double _byHand; // degrees the hands still turn it, positive = left
    private double _handRate; // degrees a second

    /// <summary>How much of a turn its gyro misses, to the left and to the right: 0.014 reads 1.4 per cent too little. Made up; the real one's is not known.</summary>
    public (double Left, double Right) GyroMisses { get; set; } = (0.014, 0.014);

    /// <summary>Degrees a second its direction creeps while it stands in the hands.</summary>
    public double GyroCreeps { get; set; } = 0.004;

    /// <summary>
    /// Flight 7: in a run, too, its turns are what its gyro counts, and the floor sees more or less (by <see cref="GyroMisses"/> and the scale it was
    /// told). Off: a run's direction is the truth, as every rehearsal before flight 7 has it.
    /// </summary>
    public bool GyroMissesInRuns { get; set; }

    private double _trulyMore; // degrees the truth is ahead of what its gyro counted in this run

    /// <summary>How it faces by the floor in a run, in degrees to the left of where the run began.</summary>
    public double FacesTruly
    {
        get
        {
            lock (_gate)
            {
                return Wrapped(_heading + _trulyMore);
            }
        }
    }

    private void TurnedInRunLocked(double counted)
    {
        if (GyroMissesInRuns)
        {
            var (misses, told) = counted >= 0 ? (GyroMisses.Left, _scale?.Left ?? 0) : (GyroMisses.Right, _scale?.Right ?? 0);
            _trulyMore += (counted / ((1 - misses) * (1 + ((double)told / GyroScale.StepsPerOne)))) - counted;
        }
    }

    /// <summary>The scale it was told since it was switched on; null: none.</summary>
    public GyroScale? Scale
    {
        get
        {
            lock (_gate)
            {
                return _scale;
            }
        }
    }

    /// <summary>The hands turn it, held upright, by so much in truth, positive = to the left, in so many seconds.</summary>
    public void TurnByHand(double degrees, double seconds)
    {
        lock (_gate)
        {
            if (_posture == UnicyclePosture.Held && !_started)
            {
                (_byHand, _handRate) = (degrees, Math.Abs(degrees) / Math.Max(0.1, seconds));
            }
        }
    }

    /// <summary>The hands are turning it.</summary>
    public bool IsTurnedByHand
    {
        get
        {
            lock (_gate)
            {
                return _byHand != 0;
            }
        }
    }

    /// <summary>For tests: its memory lost what it was told, with the link held.</summary>
    public void Forgets()
    {
        lock (_gate)
        {
            _scale = null;
        }
    }

    /// <summary>Command 66: with the motors off only, never -128.</summary>
    private void TakeScaleLocked(int left, int right)
    {
        var scale = new GyroScale(left, right);
        _refused = _version < UnicycleFirmware.FirstWithGyroScale || _started || !scale.Allowed;
        if (!_refused)
        {
            _scale = scale;
        }
    }

    private void StepHandsLocked(double dt)
    {
        if (_posture != UnicyclePosture.Held || _started || !_powered)
        {
            _byHand = 0;
            return;
        }

        var turned = Math.Sign(_byHand) * Math.Min(Math.Abs(_byHand), _handRate * dt);
        _byHand -= turned;
        var (misses, told) = turned >= 0 ? (GyroMisses.Left, _scale?.Left ?? 0) : (GyroMisses.Right, _scale?.Right ?? 0);
        _heading += (turned * (1 - misses) * (1 + ((double)told / GyroScale.StepsPerOne))) + (GyroCreeps * dt);
    }

    /// <summary>A half turn, once a scale was told: with its reaction wheels wound up it goes the way round that takes them down. A turn to the left drives them down from above.</summary>
    private double WayRoundLocked(double degrees) =>
        _scale is not null && Math.Abs(degrees) is > 179 and < 181 && Math.Abs(2 * _turn) >= 10 ? Math.Sign(_turn) * Math.Abs(degrees) : degrees;
}
