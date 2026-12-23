"""Quarter turns on slippery floors: does a turn throw the robot down?

A sweep (2.1.0, CT-12) makes the drive wheel roll, a rolling tyre holds the body less, and on a floor of half the grip the body can then spin up and the drive
wheel run off. Of 1000 robots that made four turns there 2.4 were stopped with 2.0.4, 6.4 with sweeps alone, 3.2 since unasked turning is braked (S30-LOG).
Only such rates mean something: the motion is chaotic, and a change in the sixteenth decimal of the sensor's delay decides which robot it is.

    python firmware/scripts/turn_floors.py [--runs 700] [--first 5000] [--grips 0.5 0.7] [--most 4] [--library <build>]
"""
import argparse
import multiprocessing
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tests" / "model"), str(Path(__file__).resolve().parent)]
import delay_budget
import delay_proof
import fwcore
import monte_carlo
import scenario
import test_pattern

TURNS = (90, -90, 90, -90)


def play(task: tuple[int, float, float]) -> tuple[int, float, int]:
    """The robot's number, the floor and the reason of its stop; 0: it stood to the end, -1: it never started"""
    number, grip, late = task
    p, extra = monte_carlo.robot(number, monte_carlo.BELT[0])
    p["floor"] = grip
    go = test_pattern.GO
    script = {"title": "turns on a slippery floor", "duration_s": go + 220, "robot": {},
              "actions": [{"at": go, "do": "start"}, {"at": go, "do": "hold", "value": False}, {"at": go + 6, "do": "turns", "deg": list(TURNS), "then": 4.0}]}
    rec = scenario.play(monte_carlo.FIRMWARE[0], script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0],
                        pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    runs = rec.runs()
    return number, grip, -1 if not runs else 0 if runs[0][1] is None else runs[0][2]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--runs", type=int, default=700)
    parser.add_argument("--first", type=int, default=5000)
    parser.add_argument("--grips", type=float, nargs="+", default=[0.5, 0.7])
    parser.add_argument("--most", type=int, default=4, help="so many stops are allowed in all")
    parser.add_argument("--library", type=Path)
    args = parser.parse_args()
    late = delay_budget.budget()["gate_us"] / 1000
    library = args.library.resolve() if args.library else fwcore.build()
    tasks = [(args.first + n, grip, late) for grip in args.grips for n in range(args.runs)]
    with multiprocessing.Pool(initializer=delay_proof.prepare, initargs=(str(library), monte_carlo.SLACK)) as pool:
        results = pool.map(play, tasks, chunksize=4)
    for grip in args.grips:
        stopped = [(number, reason) for number, g, reason in results if g == grip and reason > 0]
        print(f"floor {grip}: {len(stopped)} of {args.runs} stopped while they turned (robot, reason): {stopped}")
    stops, idle = sum(r > 0 for *_, r in results), sum(r < 0 for *_, r in results)
    good = stops <= args.most and idle < len(results) / 50
    print(f"{'ok  ' if good else 'FAIL'} turns on slippery floors: {stops} stops in {len(results)} robots, {args.most} allowed; {idle} never started")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
