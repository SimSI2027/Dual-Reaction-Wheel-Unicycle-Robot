# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The delay test by itself: the robot lies on the cushions, this program asks the bench program for one push after the other until eight count with each reaction wheel.

    python firmware/scripts/push_runner.py <robot's outgoing Bluetooth port> <robot's USB port> --record build/bench-day-3/delay.txt

It needs bench_push.bin on the chip (BENCH-GUIDE, part F), the battery on, all hands off, and the owner's hand on the power switch. It types only over Bluetooth, only the lines that
stm32bc/bench_push.py allows, and only listens on USB. Space is not needed: Ctrl+C sends "stop" and ends it, and the bench program ends every push by itself after 0.4 s.

Before each push it waits until the reaction wheels stand and the body is quiet. After each it looks at the push with sensor_delay.py, and at which way the wheel counted. It ends at once, with
"stop", if anything is not as expected: a wheel that turns the other way, another wheel that turns, no answer, USB or Bluetooth gone quiet, the battery low, a watchdog reset, an unknown word.
It also ends early when the support is no good, after four pushes instead of forty: then more cushion, and once more. Exit code 0 only for GOOD.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

import sensor_delay

POWER, MS, ENABLE = 300, 400, 0                # as on bench day 1; the level is measured (BOARD_FLY_ENABLE_ACTIVE)
UP_AT = {"A": 1, "B": 1}                       # the level of the direction pin at which each wheel's encoder counts up (bench day 1, held by test_push_runner.py)
MOST = 40                                      # pushes
LIVE = re.compile(r"A (-?\d+) B (-?\d+) drive (-?\d+) \| deg/s (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) \| mg .* \| (\d+\.\d) V(, NO SENSOR)?")
BATTERY_V = 22.0
STILL_COUNTS, STILL_DEG_S, STILL_LINES = 60, 1.0, 8   # from one live line to the next (0.2 s); 1.4 s long
REST_S, ANSWER_S, USB_QUIET_S, BT_QUIET_S = 60.0, 4.0, 2.0, 8.0
AGAIN = 5                                      # tries of one push that the bench program did not start because something still moved


class Stop(Exception):
    """Something is not as it should be. No more pushes."""


class Runner:
    """send(text): types one line. step(): waits a moment, gives what came in since: (Bluetooth, USB). now(): seconds. Nothing in here knows about ports."""

    def __init__(self, send: Callable[[str], None], step: Callable[[], tuple[str, str]], now: Callable[[], float], say: Callable[[str], None] = print) -> None:
        self.send, self.step, self.now, self.say = send, step, now, say
        self.bt = self.usb = ""                # all that came in
        self.live: list[tuple[float, ...]] = []
        self.part = ""                         # of a USB line
        self.heard_usb = self.heard_bt = now()
        self.results: list = []

    # ---- listening ----

    def listen(self) -> None:
        bt, usb = self.step()
        if bt:
            self.bt, self.heard_bt = self.bt + bt, self.now()
        if usb:
            self.usb, self.heard_usb = self.usb + usb, self.now()
            *lines, self.part = (self.part + usb).split("\n")
            for line in lines:
                if "watchdog" in line.lower() or "FAULT" in line or "BENCH, build" in line:
                    raise Stop(f"the bench program says: {line.strip()}")
                if found := LIVE.search(line):
                    if found[8]:
                        raise Stop("the angle sensor does not answer")
                    self.live.append(tuple(float(x) for x in found.groups()[:7]))
        if self.now() - self.heard_usb > USB_QUIET_S:
            raise Stop("USB has gone quiet")
        if self.now() - self.heard_bt > BT_QUIET_S:
            raise Stop("Bluetooth has gone quiet")

    def answer(self, at: int, wanted: str, seconds: float = ANSWER_S) -> re.Match | None:
        """The first of these words that came over Bluetooth since `at`, with its whole line."""
        until = self.now() + seconds
        while self.now() < until:
            if found := re.compile(rf"[^\r\n]*(?:{wanted})[^\r\n]*[\r\n]").search(self.bt, at):
                return found
            self.listen()
        return None

    def rest(self) -> None:
        """Until the wheels stand and the body is quiet."""
        until, since = self.now() + REST_S, len(self.live)
        while self.now() < until:
            self.listen()
            seen = self.live[since:][-STILL_LINES:]
            if len(seen) < STILL_LINES:
                continue
            if seen[-1][6] < BATTERY_V:
                raise Stop(f"the battery has {seen[-1][6]:.1f} V: switched off, or to be charged")
            if all(abs(a[i] - b[i]) <= STILL_COUNTS for a, b in zip(seen, seen[1:]) for i in range(3)) and all(max(x[i] for x in seen) - min(x[i] for x in seen) <= STILL_DEG_S for i in (3, 4, 5)):
                return
        raise Stop("it does not come to rest")

    # ---- pushing ----

    def push(self, wheel: str, pin: int) -> None:
        for _ in range(AGAIN):
            self.rest()
            at = len(self.bt)
            self.send(f"pulse {wheel.lower()} {pin} {POWER} {MS}")
            said = self.answer(at, "READY:|Refused|no motor code|Not understood")
            if said and "Refused: one second of rest" in said[0]:
                continue
            ready = said and re.search(rf"READY: wheel {wheel}, direction pin {pin}, power {POWER}, {MS} ms\. Hands clear\? Within 10 s: go (\d\d)\b", said[0])
            if not ready:
                raise Stop(f"asked for a push, it says: {said[0].strip() if said else 'nothing'}")
            at, usb_at = len(self.bt), len(self.usb)
            self.send(f"go {ready[1]}")
            over = self.answer(at, "Push over:|Refused")
            if over and "not started, something was moving" in over[0]:
                continue
            if not over or not re.search(rf"its time was over, {MS} ms, encoder -?\d+", over[0]):
                raise Stop(f"the push ended otherwise: {over[0].strip() if over else 'nothing'}")
            return self.look(wheel, pin, at, usb_at)
        raise Stop(f"{AGAIN} times not started: something keeps moving")

    def look(self, wheel: str, pin: int, at: int, usb_at: int) -> None:
        until = self.now() + ANSWER_S
        while self.now() < until and not re.search(rf"^T {MS // 5 + 20} .*\n", self.usb[usb_at:], re.MULTILINE):
            self.listen()
        for word in ("dry run", "It did not turn", "OTHER wheel"):
            if word in self.bt[at:]:
                raise Stop(f"after the push it says: {next(x for x in self.bt[at:].splitlines() if word in x)}")
        pushes = sensor_delay.read(self.usb[usb_at:])
        if len(pushes) != 1:
            raise Stop(f"{len(pushes)} pushes in the USB lines instead of one")
        way, wanted = sensor_delay.counted(pushes[0]), (wheel, 1 if pin == UP_AT[wheel] else -1)
        if way != wanted:
            raise Stop(f"wheel {wheel} at direction {pin}: expected {wanted}, counted {way}. NO GO until this is understood")
        result = sensor_delay.one(pushes[0])
        self.results.append(result)
        good = sensor_delay.counts(result)
        told = result if isinstance(result, str) else f"{result[1]:.1f} ms, {100 * result[2]:.0f} % explained"
        self.say(f"push {len(self.results)}: wheel {wheel}, direction {pin}: {told}{'' if good else ' (does not count)'}. So far A {self.good('A')}, B {self.good('B')} of {sensor_delay.EACH}")

    def good(self, wheel: str) -> int:
        return sum(sensor_delay.counts(r) and r[0] == wheel for r in self.results)

    def run(self) -> str:
        """"GOOD", "TOO LATE" or "NO RESULT", or Stop."""
        self.rest()                            # also: is USB there, is the battery on
        at = len(self.bt)
        self.send(f"enable {ENABLE}")
        if not (said := self.answer(at, "will be tried with|no motor code|Not understood")) or "enable = low" not in said[0]:
            raise Stop(f"this is not the bench program with pushes: {said[0].strip() if said else 'no answer'}")
        tried = {"A": 0, "B": 0}
        while min(self.good("A"), self.good("B")) < sensor_delay.EACH:
            n, good = len(self.results), self.good("A") + self.good("B")
            if (n == 4 and good == 0) or (n >= 8 and 2 * good < n) or n >= MOST:
                self.say(f"Only {good} of {n} pushes count: the support is too hard. MORE CUSHION under the frame, then start this again")
                break
            wheel = min("AB", key=lambda w: (self.good(w) >= sensor_delay.EACH, tried[w]))
            self.push(wheel, 1 - tried[wheel] % 2)
            tried[wheel] += 1
        answer, _, why = sensor_delay.weigh(self.results)
        self.say(f"{answer}: {why}")
        return answer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("bluetooth", help="the robot's outgoing Bluetooth port")
    parser.add_argument("usb", help="the robot's USB port, listened to only")
    parser.add_argument("--record", type=Path, required=True, help="where the USB lines go; fill_and_build.py reads the delay from it")
    args = parser.parse_args(argv)
    from stm32bc import bench_push
    from stm32bc.robot_lock import robot_lock
    from stm32bc.safety import ListenOnlyPort

    bench_push.require_kind(args.bluetooth, "bluetooth-outgoing")
    bench_push.require_kind(args.usb, "ch340")
    if args.record.exists():
        parser.error(f"{args.record} is there already: another name, so that no set is lost")
    args.record.parent.mkdir(parents=True, exist_ok=True)
    with robot_lock(args.bluetooth), ListenOnlyPort(args.usb, bench_push.USB_BAUD, 0.05) as usb, bench_push.PushPort(args.bluetooth, bench_push.BAUD, 0.05) as bt, \
            args.record.open("x", encoding="ascii", errors="replace", newline="") as record:

        def send(text: str) -> None:
            bt.transmit(bench_push.bench_line(text))

        def step() -> tuple[str, str]:
            heard, lines = (port.read().decode("ascii", "replace") for port in (bt, usb))
            record.write(lines)
            return heard, lines

        ends = time.monotonic() + 3.0          # opening USB can reset the board: let it start, and forget its greeting
        while time.monotonic() < ends:
            step()
        runner = Runner(send, step, time.monotonic)
        try:
            return 0 if runner.run() == "GOOD" else 1
        except KeyboardInterrupt:
            print("STOPPED by hand")
        except Stop as why:
            print(f"STOPPED: {why}")
        finally:
            send("stop")
    return 2


if __name__ == "__main__":
    sys.exit(main())
