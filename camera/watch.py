# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The camera tool: a webcam above the landing reads the tag on the robot's top and tells the app, on this PC, where the robot truly is.

    python camera/watch.py [--camera 0] [--width 1920 --height 1080] [--tag-mm 120] [--top-cm 30] [--focal PIXELS] [--quiet]

It never talks to the robot. Each picture is looked at in memory and dropped: **no picture is ever saved, shown or sent**; what leaves this program is one
line of numbers per picture to the app on the same PC (UDP, 127.0.0.1, port 47012: `truth.line`). The app may tell the robot with the frame `6A` (the true
place and heading: firmware 3.7.0, PR-34); without this tool, or while the tag is out of sight, it sends nothing and everything works as before.

The setup takes a minute and is spoken (Windows' own offline voice; `--quiet` prints instead):
  1. hold the robot upright under the camera, at the start, facing ahead;
  2. tilt it slowly forward, back, left and right (the lens's focal length comes from these views; `--focal` skips this);
  3. stand it upright at the start again and hold it still: that is the origin, "ahead" and the floor.
Put the camera as high above the landing as it goes, looking down. `--tag-mm` is the black square's edge as printed (camera/print), `--top-cm` the tag's
height above the floor when the robot stands.
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import truth  # noqa: E402

SEEN = 10            # pictures in a row with the tag before a step of the setup begins
VIEWS = 45           # tilted views for the lens
SPREAD = 10.0        # deg: the tilted views must reach this far to each of the four sides (as the first guess of the lens sees them)
STILL = 15           # pictures in a row within STILL_PX of each other: it is held still
STILL_PX = 1.5
PATIENCE = 30.0      # s for each step, then the setup gives up


def speak(text: str, quiet: bool = False) -> None:
    print(text, flush=True)
    if quiet or sys.platform != "win32":
        return
    said = text.replace("'", "''")
    subprocess.Popen(["powershell", "-NoProfile", "-Command", f"Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{said}')"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Webcam:
    """Grey pictures from a webcam, one at a time, in memory only."""

    def __init__(self, index: int, width: int, height: int):
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)          # the newest picture, not one that waited
        if not self.cap.isOpened():
            raise RuntimeError(f"no camera {index}")

    def read(self) -> np.ndarray | None:
        ok, frame = self.cap.read()
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if ok else None

    def close(self) -> None:
        self.cap.release()


def setup(source, say, side: float, top: float, focal: float | None = None, clock=time.monotonic) -> truth.Floor | None:
    """The spoken setup. `source.read()` gives a grey picture or None. Returns the floor, or None if a step ran out of time."""
    det = truth.detector()

    def wait_for(done, what: str):
        say(what)
        began = clock()
        while clock() - began < PATIENCE:
            grey = source.read()
            if grey is None:
                continue
            got = done(truth.find(grey, det), grey.shape)
            if got is not None:
                return got
        say("I cannot see the tag well enough. The setup is not done.")
        return None

    state = {"n": 0}

    def seen(c, shape):
        state["n"] = state["n"] + 1 if c is not None else 0
        return shape if state["n"] >= SEEN else None

    shape = wait_for(seen, "Hold the robot upright under the camera, at the start, facing ahead.")
    if shape is None:
        return None
    height, width = shape
    if focal is None:
        views, reach = [], np.zeros(4)
        guess = truth.lens(0.9 * width, width, height)

        def tilted(c, _):
            if c is None:
                return None
            n = min(truth.poses(c, guess, side), key=lambda p: p[2])[0][:, 2]
            lean = np.degrees(np.arcsin(np.clip([n[0], -n[0], n[1], -n[1]], -1.0, 1.0)))
            np.maximum(reach, lean, out=reach)
            views.append(c)
            return views if len(views) >= VIEWS and reach.min() >= SPREAD else None

        if wait_for(tilted, "Now tilt it slowly forward, back, left and right.") is None:
            return None
        focal, err = truth.focal(views[::max(1, len(views) // 80)], width, height, side)
        print(f"the lens: {focal:.0f} pixels ({np.degrees(2 * np.arctan(width / 2 / focal)):.0f} degrees across), from {len(views)} views, fit {err:.2f} pixels", flush=True)
    K = truth.lens(focal, width, height)
    last: list[np.ndarray] = []

    def still(c, _):
        if c is None or (last and np.abs(c - last[-1]).max() > STILL_PX):
            last.clear()
        if c is not None:
            last.append(c)
        return list(last) if len(last) >= STILL else None

    views = wait_for(still, "Stand it upright at the start again, facing ahead, and hold it still.")
    if views is None:
        return None
    floor = truth.floor_from(views, K, side, top)
    say("Done. The camera knows the start.")
    return floor


def run(source, floor: truth.Floor, send, clock=time.monotonic, pictures: int | None = None, report=print) -> dict:
    """Picture after picture: find the tag, read it, send the line. Returns what it counted (for the tests and the report every five seconds)."""
    det, tracker = truth.detector(), truth.Tracker(floor)
    began = last = clock()
    count = {"pictures": 0, "read": 0, "sent": 0}
    while pictures is None or count["pictures"] < pictures:
        grey = source.read()
        if grey is None:
            continue
        now = clock()
        count["pictures"] += 1
        r = tracker.read(truth.find(grey, det), now)
        del grey                                           # the picture is gone; only numbers are left
        if r is not None:
            count["read"] += 1
            send(truth.line(count["read"], int(1000 * (now - began)), r))
            count["sent"] += 1
        if now - last >= 5.0:
            report(f"{count['pictures'] / max(1e-9, now - began):.0f} pictures a second, the tag in {100 * count['read'] / count['pictures']:.0f} of 100"
                   + (f"; now {r['ahead_cm']:.0f} cm ahead, {r['left_cm']:.0f} left, facing {r['heading_deg']:.0f} deg, quality {r['quality']}" if r else "; not in sight"))
            last = now
    return count


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--tag-mm", type=float, default=120.0, help="the black square's edge as printed")
    ap.add_argument("--top-cm", type=float, default=30.0, help="the tag above the floor when the robot stands upright")
    ap.add_argument("--focal", type=float, help="the lens's focal length in pixels, if known: the tilting is left out")
    ap.add_argument("--port", type=int, default=truth.PORT)
    ap.add_argument("--quiet", action="store_true", help="print, do not speak")
    args = ap.parse_args()
    cam = Webcam(args.camera, args.width, args.height)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        floor = setup(cam, lambda text: speak(text, args.quiet), args.tag_mm / 1000.0, args.top_cm / 100.0, args.focal)
        if floor is None:
            return 1
        run(cam, floor, lambda data: out.sendto(data, ("127.0.0.1", args.port)))
    except KeyboardInterrupt:
        pass
    finally:
        cam.close()
        out.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
