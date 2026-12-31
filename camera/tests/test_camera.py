# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The camera tool on generated pictures: the setup, the place and heading over the landing, a robot that leans, the line the app reads, the tag to print,
and that no picture is ever saved. No camera, no robot."""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

cv2 = pytest.importorskip("cv2")
import pictures  # noqa: E402
import tag  # noqa: E402
import truth  # noqa: E402
import watch  # noqa: E402

SIDE, TOP = 0.12, 0.30


class Played:
    """A camera that plays generated pictures, one robot pose after another; once the list is over it shows the last one again."""

    def __init__(self, cam, poses):
        self.cam, self.poses, self.at = cam, list(poses), 0
        self.clock = 0.0

    def read(self):
        pose = self.poses[min(self.at, len(self.poses) - 1)]
        self.at += 1
        self.clock += 1.0 / 30.0
        return pictures.picture(self.cam, *pose, side=SIDE, height=TOP, seed=self.at) if pose is not None else pictures.picture(self.cam, 0, 0, tag=False, seed=self.at)

    def now(self):
        return self.clock


def setup_poses(rng):
    upright = [(0.0, 0.0, rng.normal(0, 0.5), rng.normal(0, 0.5), rng.normal(0, 0.5)) for _ in range(watch.SEEN + 2)]
    tilted = [(0.02 * np.sin(k / 9), 0.02 * np.cos(k / 7), 3 * np.sin(k / 11), 22 * np.sin(2 * np.pi * k / 30), 22 * np.cos(2 * np.pi * k / 30)) for k in range(70)]
    still = [(0.0, 0.0, 0.0, 0.0, 0.0)] * (watch.STILL + 6)
    return upright + tilted + still


@pytest.fixture(scope="module")
def world():
    cam = pictures.Camera()
    said = []
    played = Played(cam, setup_poses(np.random.default_rng(3)))
    floor = watch.setup(played, said.append, SIDE, TOP, clock=played.now)
    return cam, floor, said


def test_the_setup_is_spoken_and_finds_the_lens(world):
    cam, floor, said = world
    assert floor is not None
    assert [s.split()[0] for s in said] == ["Hold", "Now", "Stand", "Done."]
    assert abs(floor.K[0, 0] - cam.f) < 0.03 * cam.f          # the lens within 3 in 100, from tilting the one tag


def test_the_setup_gives_up_when_nothing_is_seen():
    cam = pictures.Camera()
    played = Played(cam, [None])
    played.read_real = played.read

    def read():
        played.clock += 1.0                                  # each picture a second: the patience runs out
        return played.read_real()
    played.read = read
    said = []
    assert watch.setup(played, said.append, SIDE, TOP, clock=played.now) is None
    assert said[-1].startswith("I cannot see the tag")


def test_place_and_heading_over_the_landing(world):
    cam, floor, _ = world
    det = truth.detector()
    off, turned, missed, n = [], [], 0, 0
    for ahead in (0.1, 0.5, 1.0, 1.5, 2.0, 2.5, 2.7):                  # (at 0.0 a robot that leans back is cut by the picture's edge)
        for left in (-0.55, 0.0, 0.55):
            for heading, pitch, roll in ((0, 0, 0), (90, 0, 0), (180, 4, 0), (-45, 0, 4), (30, -5, -3)):
                n += 1
                c = truth.find(pictures.picture(cam, ahead, left, heading, pitch, roll, side=SIDE, height=TOP, seed=1000 + n), det)
                if c is None:
                    missed += 1
                    continue
                r = floor.read(c)
                off.append(np.hypot(r["ahead_cm"] - 100 * ahead, r["left_cm"] - 100 * left))
                turned.append(abs((r["heading_deg"] - heading + 180) % 360 - 180))
                assert truth.quality(r) >= 60
    assert missed <= 0.05 * n                                 # the tag is found in 95 of 100 pictures where the camera sees it whole
    assert np.median(off) < 3.0 and max(off) < 8.0            # cm
    assert np.median(turned) < 1.5 and max(turned) < 4.0      # deg


def test_a_leaning_robot_is_followed(world):
    """A slalom with leans up to 25 degrees, 30 pictures a second: the wheel's place, not the tag's, and the lean never flips."""
    cam, floor, _ = world
    det, tracker = truth.detector(), truth.Tracker(floor)
    off, flips = [], 0
    for k in range(150):
        s = k / 30.0
        ahead, left = 0.3 + 0.45 * s, 0.3 * np.sin(1.3 * s)
        heading, pitch, roll = 35 * np.cos(1.3 * s), 12 * np.sin(2.0 * s), 25 * np.sin(1.3 * s)
        r = tracker.read(truth.find(pictures.picture(cam, ahead, left, heading, pitch, roll, side=SIDE, height=TOP, seed=k), det), s)
        if r is None:
            continue
        err = np.hypot(r["ahead_cm"] - 100 * ahead, r["left_cm"] - 100 * left)
        off.append(err)
        flips += err > 12.0                                   # the other answer would put the wheel 2 h sin(lean) away: up to 25 cm
    assert len(off) >= 140
    assert flips == 0
    assert np.median(off) < 3.0 and max(off) < 9.0


def test_no_tag_and_another_tag_give_nothing(world):
    cam, _, _ = world
    assert truth.find(pictures.picture(cam, 1.0, 0.0, tag=False)) is None
    assert truth.find(pictures.picture(cam, 1.0, 0.0, number=7)) is None


def test_the_line_the_app_reads():
    r = {"ahead_cm": 123.44, "left_cm": -7.06, "heading_deg": -91.26, "quality": 88}
    data = truth.line(5, 1234, r)
    assert data == b"DRWT1 5 1234 123.4 -7.1 -913 88\n"
    assert truth.parse(data) == {"seq": 5, "ms": 1234, "ahead_cm": 123.4, "left_cm": -7.1, "heading_deg": -91.3, "quality": 88}
    assert truth.parse(b"junk") is None and truth.parse(b"DRWT2 1 2 3 4 5 6\n") is None and truth.parse(b"\xff\xfe") is None


def test_the_loop_sends_a_line_a_picture_and_is_fast_enough(world):
    cam, floor, _ = world
    played = Played(cam, [(0.5 + 0.02 * k, 0.1, 10.0, 0.0, 0.0) for k in range(20)] + [None] * 5)
    sent = []
    count = watch.run(played, floor, sent.append, clock=played.now, pictures=25, report=lambda _: None)
    assert count == {"pictures": 25, "read": 20, "sent": 20}
    got = [truth.parse(s) for s in sent]
    assert [g["seq"] for g in got] == list(range(1, 21))
    assert abs(got[-1]["ahead_cm"] - 88.0) < 4.0 and abs(got[-1]["heading_deg"] - 10.0) < 2.0
    det, img = truth.detector(), pictures.picture(cam, 1.0, 0.2, 30.0, side=SIDE, height=TOP)
    tracker = truth.Tracker(floor)
    began = time.perf_counter()
    for k in range(10):
        tracker.read(truth.find(img, det), k / 30.0)
    assert (time.perf_counter() - began) / 10 < 0.050         # 20 a second or more, on a full picture of 1920 by 1080


def test_the_tag_to_print_is_the_tag_that_is_read():
    cells = tag.cells()
    assert len(cells) == truth.CELLS and all(len(row) == truth.CELLS for row in cells)
    assert all(cells[0]) and all(cells[-1]) and all(row[0] and row[-1] for row in cells)     # the black border
    text = tag.svg(120.0)
    assert text.count('fill="#000"/>') == sum(map(sum, cells)) + 1 + 1                        # every black cell, the arrow and the bar
    assert 'width="210.0mm"' in text and 'width="100" height="3"' in text
    # drawn from the page's own cells and read back by the detector
    scale = 6
    img = np.full((int(297 * scale), int(210 * scale)), 255, np.uint8)
    for m in re.finditer(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" fill="#000"/>', text):
        x, y, w, h = (float(v) * scale for v in m.groups())
        img[int(round(y)):int(round(y + h)), int(round(x)):int(round(x + w))] = 0
    c = truth.find(img)
    assert c is not None
    assert abs(np.linalg.norm(c[1] - c[0]) / scale - 120.0) < 1.0                             # the black square is 120 mm on the page
    assert c[0][1] < c[3][1] and c[0][0] < c[1][0]                                            # its upper edge is at the top, where the arrow is


def test_no_picture_is_ever_saved():
    """The tool looks at pictures in memory and drops them: nothing in it can write, show or send one."""
    banned = ("imwrite", "imencode", "VideoWriter", "imshow", "np.save", "savez", ".tofile(", "tobytes", "pickle", "write_bytes", "write_text")
    for name in ("truth.py", "watch.py", "pictures.py"):
        text = (HERE / name).read_text(encoding="utf-8")
        for word in banned:
            assert word not in text, f"{name} has {word}"
        assert not re.search(r"(?<![A-Za-z_.])open\(", text), f"{name} opens a file"
    text = (HERE / "watch.py").read_text(encoding="utf-8")
    assert text.count("sendto(") == 1 and '("127.0.0.1", args.port)' in text                  # one way out: numbers, to this PC only
