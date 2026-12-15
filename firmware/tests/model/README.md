# The simulation harness

The firmware's own files, compiled for the PC and called once per 5 ms tick, driving the plant model of the data pack
(`docs/research/data-pack/model/`). Nothing here touches a robot.

```
python firmware/tests/model/acceptance.py          # the model tests M1 to M12 and R5, R6
python firmware/tests/model/acceptance.py M7 M8    # some of them
```

| File | What it is |
|---|---|
| `shim.c` | the library's door: one tick in flat arrays; the control law alone for the replay tests |
| `fwcore.py` | builds the library and calls it; links `core/control*.c` and `core/attitude.c` once they exist, the stand-ins of `../stub/` until then |
| `world.py` | the plant, and the raw gyro and accelerometer made from its motion, with offset, noise and delay |
| `scenario.py` | the scenario file format (described at the top of the file) and the loop that plays one |
| `scenarios/*.json` | one file per test, and `example-every-action.json` |
| `acceptance.py` | the pass criteria of `docs/firmware-spec/08-acceptance.md` |

A test that needs a part that is not written yet runs against the stand-in and is reported **pending**, with what
happened. It can then neither pass nor fail.

## What the simulation assumes

- The plant's limits are those of its MODEL.md: sideways sway and the drive wheel's dead zone cannot be judged from it.
- Sensor height (0.15 m) and the distance of an encoder count (0.2 mm) are **assumptions** until open point O5 is measured.
- The axis convention is the simulation's own; the robot's is open point O6.
- Gyro offset (12, -8, 5 counts), accelerometer noise (30 counts) and the step time told to the firmware (400 µs) are
  assumptions too.
