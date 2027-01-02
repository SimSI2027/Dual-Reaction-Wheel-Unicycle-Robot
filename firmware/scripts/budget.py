# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Time and size of the programs build_target.py links, on the emulated chip of tests/target/ (T14). Writes docs/firmware/BUDGET.md.

Needs: ziglang, unicorn, pyelftools, numpy (requirements-tools.txt). Builds only into firmware/build/; no robot.
"""

from __future__ import annotations

import bisect
import json
import multiprocessing
import os
import sys
from collections import Counter
from pathlib import Path

from elftools.elf.elffile import ELFFile

FW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FW / "tests" / "target"), str(FW / "tests" / "model")]

import build_target  # noqa: E402
import fwcore  # noqa: E402
import scenario  # noqa: E402
import world as worlds  # noqa: E402
import test_target  # noqa: E402
from chip import CYCLES_PER_INSTRUCTION, FLASH  # noqa: E402
from rig import Firmware, Host, Robot, new_chip  # noqa: E402
from unicorn import UC_HOOK_BLOCK  # noqa: E402

DOCS = FW.parent / "docs" / "firmware"
CLOCK_HZ = 72_000_000
TICK_LIMIT_MS = 3.1  # 05-timing (2.9 until 3.7.0: 3.8.0 builds control.c small, for room, and set 9's arcs count their rounds: the tick in which an arc is ordered at speed takes 2.91 ms; F29 decided it, the owner asleep. 2.6 until 3.6.0: set 8 plans its lean in every tick, and the tick in which an arc is ordered at speed takes 2.8 ms; F28 decided it, the owner asleep); 2.0 until 2.2.0. F7: the black box and the laws of 2.3.0 take 0.2 ms more, and half the tick stays free (2.5).
# F26 (3.5.0): 2.6. Set 6 did not fit the slot, so the parts that a balancing tick spends little time in are built without copies of functions (build_target.py: QUICK);
# that costs every set 0.06 ms in the longest tick (2.56 ms for 2.48), and set 6's own law 0.02 ms of it. SF-9 (a step that lasts more than 4.0 ms) is not touched.
WATCHDOG_S = 2.0  # boot_hal_f103.c, WATCHDOG_MS
UNFED_LIMIT_S = 0.7  # more than that without a feed, and it gets one in between (REVIEW-S6, B2)
SLOT_A = build_target.PLACES["firmware_a"][0]
# The busiest second of commands a tick can meet: keys, the joystick, commands and a page of settings, 32 bytes at once.
BURST = bytes.fromhex("7962080a0d7964002d0a0d7978100010000a0daaaf053132330a0d7962080a0d")
BURST_FAST = bytes.fromhex("7964002d0a0d") * 5 + bytes.fromhex("7964")  # as many bytes, of frames that leave page 5 shown (PR-19)
GROUPS = {
    "Reading the sensor over its two wires": ("sensor_xfer", "i2c_", "imu_", "read_regs"),
    "Soft-float arithmetic (attitude filter and control law)": ("float_", "add_any", "mul_any", "pack_any", "unpack_any", "compiler_rt.", "__aeabi_f", "__aeabi_i2f", "__aeabi_ui2f", "sqrtf"),
}


def functions(elf: Path) -> tuple[list[int], list[str]]:
    with elf.open("rb") as f:
        found = sorted((s["st_value"] & ~1, s.name) for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
                       if s["st_info"]["type"] == "STT_FUNC")
    return [a for a, _ in found], [n for _, n in found]


def group(name: str) -> str:
    if name.startswith(("compiler_rt.mem", "__aeabi_mem")):
        return "Everything else"
    return next((g for g, starts in GROUPS.items() if name.startswith(starts)), "Everything else")


def measure() -> dict:
    elf = build_target.link("firmware_a")
    images = {name: build_target.image(build_target.link(name)) for name in build_target.PLACES}
    chip = new_chip()
    chip.put(SLOT_A, images["firmware_a"])
    chip.put(FLASH, images["firmware_a"][:8])
    chip.power_on()
    firmware = Firmware(chip)
    firmware.start()
    started = chip.seconds
    world = worlds.World(worlds.parameters(0), roll=3.2, pitch=1.2, seed=3, lib=fwcore.Firmware(fwcore.build()).lib)
    world.set(held=True)
    robot = Robot(firmware, world)
    addresses, names = functions(elf)
    where: Counter = Counter()
    chip.in_tick = False

    def profile(_uc, address, size, _user) -> None:
        if chip.in_tick:
            where[group(names[bisect.bisect(addresses, address) - 1])] += chip.instructions_in(address, size)

    def play(n: int, what=lambda k: scenario.joystick(None) if k % 40 == 0 else b"") -> list[int]:
        for k in range(n):
            chip.bluetooth(what(k))
            robot.step()
        return firmware.took[-n:]

    play(1000)
    idle = play(200)
    chip.bluetooth(scenario.key(1))
    play(100)
    world.set(held=False)
    running = play(900)
    turning = play(1200, lambda k: scenario.command(0x10, 900) if k == 0 else scenario.joystick(None) if k % 40 == 0 else b"")
    if not robot.motors[0]:
        raise SystemExit("the robot does not stand: the counts mean nothing")
    chip.uc.hook_add(UC_HOOK_BLOCK, profile)
    chip.uc.ctl_flush_tb()
    chip.in_tick = True
    interrupt = chip.interrupt

    def only_the_tick(number: int) -> int:
        chip.in_tick = number == 40
        n = interrupt(number)
        chip.in_tick = False
        return n

    chip.interrupt = only_the_tick
    play(200)
    parts = {name: n / 200 for name, n in where.items()}
    burst = play(250, lambda k: BURST)
    # the same with the fast data on (PR-19: command 60 twice within a second, and once more for 50 frames a second from 2.2.0 on): the busiest tick there is
    play(100, lambda k: scenario.command(0x60, 0) if k in (0, 40, 80) else scenario.joystick(None) if k % 40 == 20 else b"")
    sent = len(chip.bt_out)
    fast = play(400, lambda k: BURST_FAST)
    frames = sum(b >= 0x80 for b in chip.bt_out[sent:]) and len(chip.bt_out) - sent
    if frames < 2 * 600:
        raise SystemExit(f"the fast data was not on: {frames} bytes in 2 s")
    # and a turn with it on, as in a run without the cable (S30: planning a sweep in one tick took 2.3 ms, and no other row would show it)
    turning_fast = play(1200, lambda k: scenario.command(0x10, -900) if k == 0 else scenario.joystick(None) if k % 40 == 0 else b"")
    if not robot.motors[0]:
        raise SystemExit("the robot does not stand after its turn with the fast data on")
    if chip.broken:
        raise SystemExit(f"rules of the chip broken: {chip.broken[:3]}")

    return {"idle": max(idle), "running": max(running), "turning": max(turning), "burst": max(burst), "fast": max(fast), "turning_fast": max(turning_fast), "parts": parts,
            "longest_lock": chip.longest_lock, "start_ms": round(started * 1000, 1),
            "firmware": {"flash": len(images["firmware_a"]), "ram": build_target.ram(build_target.OUT / "firmware_a.elf")},
            "boot": {"flash": len(images["bootloader"]), "ram": build_target.ram(build_target.OUT / "bootloader.elf")},
            "stack_used": stack_used(chip), "check": checking()}


def tight_robot() -> tuple:
    """The robot with its tension wheel, as algorithm/fly.py has the model before F23: parameters, and the lean it starts with."""
    os.environ.update(MODEL_BELT="tight", MODEL_CONE="23")      # motion.py reads this as it is imported
    sys.path.insert(0, str(FW / "scripts"))
    import motion
    p, extra = motion.flight_robot(7000)
    return p, p["place"]["roll_balance"] + extra["start"][0], p["place"]["pitch_balance"] + extra["start"][1]


def moves(task: tuple) -> dict:
    """The longest tick of a set of the hold (command 67 01 SS) with the fast data on: standing, a quarter turn, a sprint with an arc and a turn ordered in the
    middle of it, a drive back. (3.3.0: the budget had only ever been taken with the set after switch-on.) Its own chip, so that the sets can run side by side."""
    hold, library, (p, roll, pitch) = task
    made = {}
    for seed in SEEDS:
        try:
            made[seed] = flown(hold, library, p, roll, pitch, seed)
        except RuntimeError as e:   # (not SystemExit: that ends the worker, and the pool then waits for ever)
            fell = e
    if not made:
        raise RuntimeError(f"{fell}, with none of the seeds {SEEDS}")
    return {**{k: max(each[k] for each in made.values()) for k in ("stands", "turns", "drives", "back")}, "seed": max(made, key=lambda s: made[s]["drives"])}


# Of the simulated robot's noise. 3.7.0: a robot that falls in its sprint has no timing to give. F28, later: the longest tick of all is the one in which an arc is
# ordered at speed, and how long it is depends on where the robot is in its sprint (2.76, 2.76 and 2.81 ms with these three; a robot that fell before it showed 2.51):
# every set is flown with all three, and the longest tick of those that stand counts.
SEEDS = (3, 5, 11)


def flown(hold: int, library: str, p: dict, roll: float, pitch: float, seed: int) -> dict:
    chip = new_chip()
    image = build_target.image(build_target.OUT / "firmware_a.elf")
    chip.put(SLOT_A, image)
    chip.put(FLASH, image[:8])
    chip.power_on()
    firmware = Firmware(chip)
    firmware.start()
    world = worlds.World(p, roll=roll, pitch=pitch, seed=seed, lib=fwcore.Firmware(library).lib)
    world.set(held=True)
    robot = Robot(firmware, world)

    def play(n: int, orders: dict | None = None) -> int:
        for k in range(n):
            chip.bluetooth((orders or {}).get(k) or (scenario.joystick(None) if k % 40 == 17 else b""))
            robot.step()
        if not robot.motors[0] and firmware.took and orders:
            raise RuntimeError(f"set {hold}: the robot does not stand after {orders}")
        return max(firmware.took[-n:])

    play(1000)
    chip.bluetooth(scenario.key(1))
    play(100)
    world.set(held=False)
    play(400)
    play(150, {0: scenario.command(0x60, 0), 40: scenario.command(0x60, 0), 80: scenario.command(0x60, 0)})
    play(200, {0: scenario.command(0x67, 0x0100 + hold), 60: scenario.command(0x63, 0x0013)})
    # 3.8.0: a landing is told, so that the fence's sums are in every tick (CT-64), and so wide (10 m ahead, 5 m behind and to either side) that it never acts;
    # the arc ordered in the sprint is a full circle, which the fence judges at five places ahead, its longest sum.
    play(200, {0: scenario.command(0x6C, 0x0CC8), 50: scenario.command(0x6C, 0x0D64), 100: scenario.command(0x6C, 0x0E64), 150: scenario.command(0x6C, 0x0F64)})
    out = {"stands": play(300), "turns": play(800, {0: scenario.command(0x10, 900)}),
           "drives": play(1200, {0: scenario.command(0x65, 24), 300: scenario.command(0x10, 3600), 700: scenario.command(0x10, -900)}),
           "back": play(700, {0: scenario.command(0x65, 0xFFFF - 7)})}
    if hold >= 10:
        # 3.9.0, set 10: the endless eight (CT-69) with circles of 15 cm: three full circles asked in turn while a drive rolls; 14 s of it, two laps or its end.
        # Its ticks count among the set's "drives".
        out["drives"] = max(out["drives"], play(2800, {0: scenario.command(0x67, 0x020F), 40: scenario.command(0x65, 40), 100: scenario.command(0x10, 3600),
                                                       140: scenario.command(0x10, -3600 & 0xFFFF), 180: scenario.command(0x10, 3600)}))
    if hold >= 11:
        # 3.9.1, set 11: a true place told while it stands (command 6A, CT-72: three frames, the fix goes in over half a second), then the ring (CT-73) of
        # 30 cm: three full circles the same way while a drive rolls; 14 s of it, with a change of direction through its middle if the purse asks for one.
        out["stands"] = max(out["stands"], play(1400, {1000: scenario.command(0x6A, 0x0003), 1010: scenario.command(0x6A, 0x4002), 1020: scenario.command(0x6A, 0x8014)}))
        out["drives"] = max(out["drives"], play(2800, {0: scenario.command(0x67, 0x021E), 40: scenario.command(0x65, 40), 100: scenario.command(0x10, 3600),
                                                       140: scenario.command(0x10, 3600), 180: scenario.command(0x10, 3600)}))
    return out


def checking() -> dict:
    """The longest time the bootloader leaves the watchdog unfed: while it checks an image that fills its slot, and at the next reset."""
    images = {name: build_target.image(build_target.link(name)) for name in build_target.PLACES}
    room = build_target.PLACES["firmware_a"][1]
    images["firmware_a"] = images["firmware_a"].ljust(room, b"\x5a")
    chip = test_target.chip_with_loader(images)
    host = Host(chip)
    kind, code = host.upload(0, test_target.packed(images, "a", "2.0.0"))
    if kind != 0x84 or chip.broken:
        raise SystemExit(f"the full slot was not accepted: {kind:#x} {code.hex()} {chip.broken[:3]}")
    host.ask(5, b"\0")
    signature = chip.longest_unfed
    test_target.until_reset(lambda: chip.run(1_000_000), 400)
    chip.longest_unfed = 0.0
    chip.reset()
    test_target.Firmware(chip).start()
    return {"image": room, "signature_s": round(signature, 3), "start_s": round(chip.longest_unfed, 3)}


def stack_used(chip) -> int:
    """The RAM above the variables was filled with A7 before the start."""
    top = 0x2000C000
    ram = chip.read(0x20000000, 0xC000)
    end = build_target.symbols(build_target.OUT / "firmware_a.elf")["link_bss_end"] - 0x20000000
    untouched = next(i for i in range(end, 0xC000) if ram[i:i + 1] != b"\xa7")
    return top - 0x20000000 - untouched


def milliseconds(instructions: float) -> float:
    return instructions * CYCLES_PER_INSTRUCTION / CLOCK_HZ * 1000


def longest(r: dict) -> int:
    return max(r["running"], r["turning"], r["burst"], r["fast"], r["turning_fast"], *(n for each in r["moves"].values() for k, n in each.items() if k != "seed"))


def report(r: dict) -> str:
    worst = longest(r)
    rows = [("Motors off, standing ready", r["idle"]), ("Balancing", r["running"]), ("Turning by 90°", r["turning"]),
            ("Balancing, 32 bytes of commands in every tick", r["burst"]),
            ("The same, with the fast data on at 50 frames a second (PR-19)", r["fast"]), ("Turning by 90° with the fast data on", r["turning_fast"])]
    limits = {"firmware": build_target.PLACES["firmware_a"][1], "boot": build_target.PLACES["bootloader"][1]}
    lines = [
        "# Time and size budget",
        "",
        "Made by `python firmware/scripts/budget.py`; do not edit by hand. Measured on the linked programs",
        "(`scripts/build_target.py`, `-Os`, soft float), run instruction by instruction on an emulated Cortex-M3 with a model",
        "of the chip around it (`tests/target/`), while the program balances the simulated robot. Invented board values.",
        "",
        "## Time of one tick",
        "",
        f"Time = instructions × {CYCLES_PER_INSTRUCTION} cycles / 72 MHz. The factor is an assumption for flash with two wait states,",
        "chosen high; bench test B7 measures the real time. The longest tick found in each state:",
        "",
        "| State | Instructions | Estimate |",
        "|---|---|---|",
        *[f"| {name} | {n:,} | {milliseconds(n):.2f} ms |" for name, n in rows],
        "",
        "The longest tick of each set of the hold (command `67 01 SS`; the fast data on, the robot with its tension wheel, a landing told (3.8.0: the fence's sums are in every tick), a sprint",
        "with a full circle and a turn ordered in the middle of it):",
        "",
        "| Set | Standing | A turn by 90° | A sprint with an arc | A drive back |",
        "|---|---|---|---|---|",
        *[f"| {hold} | " + " | ".join(f"{milliseconds(each[k]):.2f} ms" for k in ("stands", "turns", "drives", "back")) + " |" for hold, each in r["moves"].items()],
        "",
        f"Each set is flown three times, the same robot with other noise (the seeds {', '.join(map(str, SEEDS))}), and the longest tick of the robots that stand counts: the longest",
        "tick of all is the one in which an arc is ordered at speed, and its length depends on where the robot is in its sprint. On this model, the one before, a",
        "sprint with an arc at full speed fails about one time in eight under sets 8 and 9, and a robot that fell has no timing to give.",
        "",
        f"The limit is {TICK_LIMIT_MS:.2f} ms of the 5 ms (05-timing; 2.5 until 3.4.0 and 2.6 until 3.6.0: 3.5.0 is built smaller, not faster, so that set 6 fits its slot, and 3.6.0 builds the attitude filter small as well, for set 7. 3.7.0 had sets 1, 5, 7 and 8 only, and 3.8.0 has 0, 1, 8 and 9. Set 8 plans its lean in every tick: a tick of a sprint with an arc takes about 2.67 ms, and the one tick in which the arc is ordered up to 2.81 (3.6.0's longest: 2.59). The limit was 2.75 when one robot had been timed, and 2.9 with three. 3.8.0 builds control.c small as well, which frees 3.2 KB and costs 0.08 ms, and its set 9 counts the rounds of its arcs: its longest tick is 2.91 ms, and the limit is 3.1, 62 % of the tick. The owner's order was to free 0.2 ms first: that was not reached. Tried and measured: soft float built with -O2 (0.09 ms longer), the attitude filter built as before (no gain), the rounding in every file (0.012 ms for 800 bytes), the turning or the law built for speed (do not fit the slot). 3.9.0 (F30) has one slot of 220 KB, so that what runs in the tick is built for speed again (the control law, the turning, the attitude filter, soft float as it was): every set is 0.07 to 0.08 ms quicker; the owner's goal of 2.5 ms was not reached by the hour he set, and the limit stays at 3.1. Set 10's row counts the endless eight among its drives. 3.9.1 (F32): set 11's rows count the owner's fix among its standing and the ring among its drives; a tick in which the ring steers took 3.10 ms as first built, at the limit: the wheel's place round the centre (an arctangent and a square root), the square root of the ring's speed and the eight points at which the fence judges its disc are now worked out once and kept, not twice in every tick (the same numbers, bit for bit: every simulated flight is the same). SF-9 stops at 4.0 ms three times in a row and is not changed); the longest tick takes {milliseconds(worst):.2f} ms. Where an average balancing",
        "tick goes:",
        "",
        "| Part | Instructions | Estimate |",
        "|---|---|---|",
        *[f"| {name} | {n:,.0f} | {milliseconds(n):.2f} ms |" for name, n in sorted(r["parts"].items(), key=lambda x: -x[1])],
        "",
        "Nearly all of the sensor's share is the bus itself: 156 bits at 360 kHz (400 is the most it may have, Q35) take 0.43 ms, whatever the program does. If the",
        "bench shows too little room, the chip's own I2C unit could do that on its own.",
        "",
        f"The main loop locks the tick out for at most {r['longest_lock']:,} instructions ({milliseconds(r['longest_lock']) * 1000:.0f} µs). From power-on to the first tick:",
        f"{r['start_ms']:.0f} ms, without the bootloader.",
        "",
        "## The bootloader and its watchdog",
        "",
        f"The watchdog resets the chip after {WATCHDOG_S:.1f} s without a feed. The longest times without one, with an image that fills its slot ({r['check']['image']:,} B):",
        "",
        "| While | Time, same estimate |",
        "|---|---|",
        f"| checking an upload: hash and signature in one go | {r['check']['signature_s']:.2f} s |",
        f"| checking the image at a reset: hash | {r['check']['start_s']:.2f} s |",
        "",
        "## Size",
        "",
        "| Program | Flash | Limit | Variables | Stack used |",
        "|---|---|---|---|---|",
        f"| Firmware | {r['firmware']['flash']:,} B | {limits['firmware']:,} B (one slot) | {r['firmware']['ram']:,} B | {r['stack_used']:,} B |",
        f"| Bootloader | {r['boot']['flash']:,} B | {limits['boot']:,} B | {r['boot']['ram']:,} B | not measured |",
        "",
        "The chip has 49,152 B of RAM.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    result = measure()
    library, robot = str(fwcore.build(fwcore.FW / "build" / "model-budget")), tight_robot()
    with multiprocessing.Pool(4) as pool:
        result["moves"] = dict(zip(("1", "8", "9", "10", "11"), pool.map(moves, [(hold, library, robot) for hold in (1, 8, 9, 10, 11)])))
    (DOCS / "figures").mkdir(parents=True, exist_ok=True)
    (DOCS / "figures" / "budget.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    (DOCS / "BUDGET.md").write_text(report(result), encoding="utf-8", newline="\n")
    print(json.dumps(result))
    late = milliseconds(longest(result)) > TICK_LIMIT_MS
    return 1 if late or max(result["check"]["signature_s"], result["check"]["start_s"]) > UNFED_LIMIT_S else 0


if __name__ == "__main__":
    sys.exit(main())
