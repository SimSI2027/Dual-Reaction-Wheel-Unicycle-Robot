# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""push_runner.py against a made-up robot that answers as the bench program does, on soft and on hard cushions and with everything that can go wrong, and against the real bench program
on the emulated chip. No robot, no port.

    python firmware/scripts/test_push_runner.py            # both
    python firmware/scripts/test_push_runner.py --pc       # without the emulated chip (seconds)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import push_runner as pr
import sensor_delay as sd
import test_sensor_delay as bodies

FW = Path(__file__).resolve().parents[1]
sys.path.append(str(FW.parent / "toolkit" / "src"))  # stm32bc, where it is not installed


class FakeBench:
    """The words of firmware/bench/bench.c, and bodies from test_sensor_delay.py. 0.1 s a step."""

    def __init__(self, seed: int, late: float, support: tuple, trouble: str = "") -> None:
        self.rng, self.late, self.support, self.trouble = np.random.default_rng(seed), late, support, trouble
        self.t, self.bt, self.usb, self.typed, self.ready, self.later = 0.0, "", "", [], None, []
        self.running_out = self.battery = 0.0
        self.place = [0, 0, 0]
        self.battery = 18.0 if trouble == "battery low" else 24.6

    def tell(self, text: str) -> None:
        self.bt += text + "\r\n"
        self.usb += text + "\r\n"

    def send(self, text: str) -> None:
        self.typed.append((self.t, text))
        n = sum(x.startswith("go") for _, x in self.typed)
        if self.trouble == "deaf" and n >= 2:
            return
        if text == "enable 0":
            self.tell("This build has no motor code" if self.trouble == "look" else "The reaction wheels will be tried with enable = low")
        elif text.startswith("pulse"):
            _, wheel, pin, power, ms = text.split()
            self.ready = (wheel, int(pin))
            self.code = int(self.rng.integers(10, 100))
            shown = "b" if self.trouble == "other push" else wheel
            self.tell(f"READY: wheel {shown.upper()}, direction pin {pin}, power {power}, {ms} ms. Hands clear? Within 10 s: go {self.code}")
        elif text.startswith("go"):
            if not self.ready or int(text.split()[1]) != self.code:
                self.tell("Refused: nothing is ready, or another number. Send the pulse line again")
                return
            if self.running_out > 2.0 or (self.trouble == "nudged" and n % 4 == 2) or (self.trouble == "never still" and n >= 3):
                self.tell("Push over: not started, something was moving")
                return
            self.later.append((self.t + 0.6, *self.ready))
            self.ready = None
        elif text == "stop":
            self.later = []
            self.tell("Stopped")

    def over(self, wheel: str, pin: int) -> None:
        n = sum(x.startswith("go") for _, x in self.typed)
        hertz, damping, hard, rub, bounce = self.support
        first = {("a", 1): 0, ("b", 1): 1, ("a", 0): 2, ("b", 0): 3}[wheel, pin]
        text = bodies.pushes(self.rng, self.late, hertz, damping, bounce, hard=hard, rub=rub, count=1, first=first)
        rows = [line for line in text.splitlines() if line.startswith("T ")]
        if self.trouble == "wrong way" and n == 3:
            rows = [" ".join([*(w := line.split())[:5], *(str(-int(x)) for x in w[5:])]) for line in rows]
        if self.trouble == "lost rows" and n == 2:
            del rows[50:55]
        self.tell("Push over: the wheel got too fast, 300 ms, encoder 31000" if self.trouble == "too fast" and n == 2 else
                  f"Push over: its time was over, 400 ms, encoder {(26600, 35200)[wheel == 'b']}")
        if self.trouble == "dry run":
            self.tell("The battery is off: this was a dry run and says nothing")
        if self.trouble == "does not turn":
            self.tell("It did not turn. Try the other level: enable 0 or enable 1")
        self.usb += "\r\n".join(rows) + "\r\n"
        self.running_out = 9.0
        if self.trouble == "watchdog" and n == 4:
            self.tell("BENCH, build PUSH: single short pushes by command. It cannot balance. ? = help")
        if self.trouble == "switched off" and n == 3:
            self.battery = 4.9

    def step(self) -> tuple[str, str]:
        self.t += 0.1
        self.running_out = max(0.0, self.running_out - 0.1)
        for x in [x for x in self.later if x[0] <= self.t]:
            self.later.remove(x)
            self.over(*x[1:])
        self.place[0] += int(2000 * self.running_out / 9)
        if round(self.t * 10) % 2 == 0:
            rates = " ".join(f"{x:.1f}" for x in (-4.5, 0.2, 0.9) + self.rng.normal(0, 0.08 + self.running_out, 3))
            live = "A {} B {} drive {}".format(*self.place) + f" | deg/s {rates} | mg 4 -998 12 | 24.1 C | {self.battery:.1f} V"
            self.usb += live + "\r\n"
            if round(self.t * 10) % 20 == 0:
                self.bt += live + "\r\n"
        if self.trouble == "usb gone" and self.t > 30:
            self.usb = ""
        if self.trouble == "bluetooth gone" and self.t > 30:
            self.bt = ""
        out, self.bt, self.usb = (self.bt, self.usb), "", ""
        return out


def play(bench: FakeBench) -> tuple[str, pr.Runner, list[str]]:
    said: list[str] = []
    runner = pr.Runner(bench.send, bench.step, lambda: bench.t, said.append)
    try:
        return runner.run(), runner, said
    except pr.Stop as why:
        return f"STOP {why}", runner, said


def on_the_pc(check) -> None:
    from stm32bc.bench_push import bench_line

    for name, support in bodies.SOFT.items():
        for seed, (late, want) in enumerate(((3.5, "GOOD"), (8.5, "GOOD"), (13.0, "TOO LATE"))):
            bench = FakeBench(seed, late, support)
            answer, runner, _ = play(bench)
            for _, line in bench.typed:
                bench_line(line)               # raises if it could not be sent
            good = runner.good("A"), runner.good("B")
            told = sd.judge(sd.read(runner.usb), say=lambda _: None)
            check(answer == want and min(good) >= 8 and max(good) <= 9 and len(runner.results) <= 24 and told is not None and abs(told - late) <= 1.0,
                  f"{name}, {late:g} ms late: {answer}, {good} of {len(runner.results)} pushes, {told} ms, {bench.t / 60:.1f} minutes")
            check(sd.directions(runner.usb) == {("A", 1): {1}, ("A", 0): {-1}, ("B", 1): {1}, ("B", 0): {-1}}, "the recording says which way each wheel counted at both levels")
    for name in ("floor", "thin and hard"):
        answer, runner, said = play(FakeBench(1, 4.0, bodies.STIFF[name]))
        check(answer == "NO RESULT" and len(runner.results) <= 12 and any("MORE CUSHION" in x for x in said), f"{name}: {answer} after {len(runner.results)} pushes, more cushion")
    soft = bodies.SOFT["cushions"]
    answer, runner, _ = play(FakeBench(3, 4.0, soft, "nudged"))
    check(answer == "GOOD", f"somebody nudges the robot now and then: pushes that were not started are asked for again, {answer}")
    for trouble, words, most in (("look", "not the bench program with pushes", 0), ("battery low", "the battery has 18.0 V", 0), ("other push", "asked for a push, it says: READY: wheel B", 0),
                                 ("dry run", "dry run", 0), ("does not turn", "did not turn", 0), ("too fast", "ended otherwise: Push over: the wheel got too fast", 1), ("deaf", "nothing", 2),
                                 ("wrong way", "NO GO", 2), ("never still", "something keeps moving", 2), ("watchdog", "BENCH, build", 4), ("switched off", "the battery has 4.9 V", 3),
                                 ("usb gone", "USB has gone quiet", 4), ("bluetooth gone", "Bluetooth has gone quiet", 4)):
        bench = FakeBench(2, 4.0, soft, trouble)
        answer, runner, _ = play(bench)
        check(answer.startswith("STOP") and words in answer and len(runner.results) <= most, f"{trouble}: {answer} (after {len(runner.results)} pushes)")
    answer, runner, _ = play(FakeBench(2, 4.0, soft, "lost rows"))
    check(answer == "GOOD" and sum("rows are missing" in r for r in runner.results if isinstance(r, str)) == 1, "a push with lost USB rows does not count, the rest go on")

    board = (FW / "board" / "board_config.h").read_text(encoding="utf-8")
    import fill_and_build

    ways = fill_and_build.ways_of(board)
    check(all(ways[w, pin] == (1 if pin == up else -1) for w, up in pr.UP_AT.items() for pin in (0, 1)), "the ways it expects are board_config.h's")
    check(fill_and_build.re.search(r"#define BOARD_FLY_ENABLE_ACTIVE\s+(\d)", board)[1] == str(pr.ENABLE), "and the enable's level")


def on_the_chip(check) -> None:
    """The linked bench program itself, word for word, tick for tick."""
    sys.path[:0] = [str(FW / "tests" / "target"), str(FW / "tests" / "model")]
    import build_target
    import test_bench_day as day

    day.IMAGES["bench_push"] = build_target.image(build_target.link("bench_push"))
    robot = day.Robot(np.random.default_rng(790100))
    robot.truth.update(FLY_ENABLE_ACTIVE=0, FLY_A_ENCODER_SIGN=1, FLY_B_ENCODER_SIGN=1, FLY_A_DIR_POSITIVE=1, FLY_B_DIR_POSITIVE=1)
    robot.late, robot.battery = 6.0, True
    s = day.Session("bench_push", robot)
    s.chip.battery(24300)
    s.ticks(300)
    seen = [len(s.chip.bt_out), len(s.chip.usb_out)]

    def step() -> tuple[str, str]:
        s.ticks(20)
        new = [bytes(out[at:]).decode("ascii") for out, at in zip((s.chip.bt_out, s.chip.usb_out), seen)]
        seen[:] = len(s.chip.bt_out), len(s.chip.usb_out)
        return new[0], new[1]

    def send(line: str) -> None:
        s.busy = 10
        s.chip.bluetooth(line.encode() + b"\r")

    said: list[str] = []
    runner = pr.Runner(send, step, lambda: s.chip.seconds, said.append)
    try:
        answer = runner.run()
    except pr.Stop as why:
        answer = f"STOP {why}"
    told = sd.judge(sd.read(runner.usb), say=lambda _: None)
    check(answer == "GOOD" and told is not None and abs(told - robot.late) <= 1.5, f"the linked bench program: {answer}, {told} ms, {robot.late:g} in truth, {len(runner.results)} pushes; {said[-1]}")
    check(len(s.pushes) == len(runner.results) and all(p[0] in "ab" and p[1] <= 0.41 for p in s.pushes), "one wheel at a time, 0.4 s each, as many as it says")
    check(not s.chip.broken and not s.chip.flash_changes, f"rules of the chip: {s.chip.broken[:2]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pc", action="store_true")
    args = parser.parse_args()
    failed = 0

    def check(ok: bool, what: str) -> None:
        nonlocal failed
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}", flush=True)

    on_the_pc(check)
    if not args.pc:
        on_the_chip(check)
    print("ALL PASSED" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
