# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Where the robot truly is: an AprilTag on its top, seen by a webcam. Pure sums on pictures in memory; nothing here opens a camera, a file or a link.

The tag (family 25h9, number 0; AprilTag is BSD-2, read here by OpenCV's detector) lies flat on the robot's top, its upper edge towards the robot's front.
From its four corners and its printed size comes its place and attitude before the camera (a square of known size: `cv2.solvePnP`). The floor's own axes are
taken once, in the setup: the robot stands upright at the start, facing ahead; where its wheel touches the floor then is the origin, the tag's normal is "up",
its upper edge "ahead". After that every picture gives

    ahead, left   cm of the wheel's place on the floor from the start (the tag's centre, taken down along the tag's own normal by its height: a lean
                  moves the tag, not the wheel)
    heading       degrees to the left of "ahead", the way the tag's upper edge points on the floor

The lens is taken as one without distortion, its middle in the picture's middle; its focal length comes from the setup too (`focal`: many views of the one
square, tilted this way and that).
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

FAMILY = cv2.aruco.DICT_APRILTAG_25h9
NUMBER = 0
CELLS = 7                      # across the black square: five of data and the black border


def dictionary():
    return cv2.aruco.getPredefinedDictionary(FAMILY)


def detector():
    p = cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    p.cornerRefinementWinSize = 4
    p.minMarkerPerimeterRate = 0.012        # a tag of 12 cm, 3.5 m away, is 25 pixels wide in a picture of 1280
    p.adaptiveThreshWinSizeMin, p.adaptiveThreshWinSizeMax, p.adaptiveThreshWinSizeStep = 5, 35, 10
    return cv2.aruco.ArucoDetector(dictionary(), p)


def find(grey: np.ndarray, det=None) -> np.ndarray | None:
    """The tag's four corners in the picture (pixels; upper left, upper right, lower right, lower left of the tag itself), or None."""
    corners, ids, _ = (det or detector()).detectMarkers(grey)
    if ids is None:
        return None
    for c, i in zip(corners, ids.ravel()):
        if int(i) == NUMBER:
            return c.reshape(4, 2).astype(np.float64)
    return None


def square(side: float) -> np.ndarray:
    """The tag's corners in its own axes (x to its right, y to its upper edge, z out of the paper), in the order `find` gives them."""
    h = side / 2.0
    return np.array([[-h, h, 0.0], [h, h, 0.0], [h, -h, 0.0], [-h, -h, 0.0]])


def lens(f: float, width: int, height: int) -> np.ndarray:
    return np.array([[f, 0.0, width / 2.0], [0.0, f, height / 2.0], [0.0, 0.0, 1.0]])


def poses(corners: np.ndarray, K: np.ndarray, side: float) -> list[tuple[np.ndarray, np.ndarray, float]]:
    """Both attitudes a flat square can have for the same four corners (it is seen nearly as well tipped the other way), each with its error in pixels."""
    _, rvecs, tvecs, errs = cv2.solvePnPGeneric(square(side), corners.reshape(4, 1, 2), K, None, flags=cv2.SOLVEPNP_IPPE_SQUARE)
    return [(cv2.Rodrigues(r)[0], t.ravel(), float(e)) for r, t, e in zip(rvecs, tvecs, np.ravel(errs))]


def focal(views: list[np.ndarray], width: int, height: int, side: float, guess: float | None = None) -> tuple[float, float]:
    """The lens's focal length in pixels from many views of the tag, and the error of the fit (pixels). The views must differ in tilt: a square seen
    flat-on from one distance looks the same through every lens."""
    K0 = lens(guess or 0.9 * width, width, height)
    flags = (cv2.CALIB_USE_INTRINSIC_GUESS | cv2.CALIB_FIX_PRINCIPAL_POINT | cv2.CALIB_FIX_ASPECT_RATIO | cv2.CALIB_ZERO_TANGENT_DIST
             | cv2.CALIB_FIX_K1 | cv2.CALIB_FIX_K2 | cv2.CALIB_FIX_K3)
    obj = [square(side).astype(np.float32)] * len(views)
    img = [v.reshape(4, 1, 2).astype(np.float32) for v in views]
    err, K, *_ = cv2.calibrateCamera(obj, img, (width, height), K0, None, flags=flags)
    return float(K[0, 0]), float(err)


@dataclass
class Floor:
    """The floor's axes as the camera sees them, from the setup: the origin (where the wheel stood) and three unit vectors."""
    origin: np.ndarray
    ahead: np.ndarray
    left: np.ndarray
    up: np.ndarray
    K: np.ndarray
    side: float       # m: the black square's edge
    height: float     # m: the tag above the floor when the robot stands upright

    def pick(self, corners: np.ndarray, like: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, float]:
        """Of the two attitudes the one whose normal is nearest `like` (the reading before: a body cannot flip from one picture to the next), or, with
        nothing before, the one that leans less: a robot on its wheel is within 35 degrees of upright."""
        both = poses(corners, self.K, self.side)
        towards = self.up if like is None else like
        return max(both, key=lambda p: float(p[0][:, 2] @ towards) - 0.02 * p[2])

    def read(self, corners: np.ndarray, like: np.ndarray | None = None) -> dict:
        R, t, err = self.pick(corners, like)
        normal = R[:, 2]
        wheel = t - self.height * normal
        d = wheel - self.origin
        front = R[:, 1] - (R[:, 1] @ self.up) * self.up
        tilt = float(np.degrees(np.arccos(np.clip(normal @ self.up, -1.0, 1.0))))
        wide = float(np.mean([np.linalg.norm(corners[k] - corners[(k + 1) % 4]) for k in range(4)]))
        return {"normal": normal, "ahead_cm": 100.0 * float(d @ self.ahead), "left_cm": 100.0 * float(d @ self.left), "off_floor_cm": 100.0 * float(d @ self.up),
                "heading_deg": float(np.degrees(np.arctan2(front @ self.left, front @ self.ahead))), "tilt_deg": tilt, "pixels": wide, "error_px": err}


def floor_from(views: list[np.ndarray], K: np.ndarray, side: float, height: float) -> Floor:
    """The floor from the setup's last views: the robot upright at the start, facing ahead. The mean of them (hands shake)."""
    if not views:
        raise ValueError("no view of the tag: the floor cannot be set up")
    Rs, ts = [], []
    for v in views:
        both = poses(v, K, side)
        # upright before a camera that looks down from above: the tag's normal points towards the camera rather than away, and up in the picture
        R, t, _ = min(both, key=lambda p: p[2] - 0.5 * float(-(p[0][:, 2] @ (p[1] / np.linalg.norm(p[1])))))
        Rs.append(R)
        ts.append(t)
    up = np.mean([R[:, 2] for R in Rs], axis=0)
    up /= np.linalg.norm(up)
    front = np.mean([R[:, 1] for R in Rs], axis=0)
    ahead = front - (front @ up) * up
    ahead /= np.linalg.norm(ahead)
    left = np.cross(up, ahead)
    origin = np.mean(ts, axis=0) - height * up
    return Floor(origin, ahead, left, up, K, side, height)


def quality(reading: dict) -> int:
    """0 to 100: how far to trust one reading. A tag of 20 pixels or one that fits badly is worth nothing; from 45 pixels on it is as good as it gets."""
    size = float(np.clip((reading["pixels"] - 20.0) / 25.0, 0.0, 1.0))
    fit = float(np.clip(1.0 - reading["error_px"] / 2.0, 0.0, 1.0))
    sane = 1.0 if reading["tilt_deg"] < 40.0 and abs(reading["off_floor_cm"]) < 12.0 else 0.0
    return int(round(100.0 * size * fit * sane))


class Tracker:
    """One reading after another. A flat square seen from straight above looks nearly the same leant one way as the other, and the two answers put the wheel
    2 h sin(lean) apart (25 cm at 25 degrees); the body cannot flip between two pictures, so the answer nearest the one before is taken. After `forgets`
    seconds without the tag it begins again from "the one that leans less"."""

    def __init__(self, floor: Floor, forgets: float = 0.5):
        self.floor, self.forgets = floor, forgets
        self.normal: np.ndarray | None = None
        self.seen = -1e9

    def read(self, corners: np.ndarray | None, now: float) -> dict | None:
        if now - self.seen > self.forgets:
            self.normal = None
        if corners is None:
            return None
        r = self.floor.read(corners, self.normal)
        fresh = self.normal is None
        self.normal, self.seen = r["normal"], now
        r["quality"] = quality(r) if not (fresh and r["tilt_deg"] > 6.0) else min(quality(r), 30)   # leant, and nothing before to tell which way: not trusted yet
        return r


PORT = 47012          # on this PC only (127.0.0.1): the app listens here


def line(seq: int, ms: int, r: dict) -> bytes:
    """One reading as the app takes it: `DRWT1 seq ms ahead_cm left_cm heading_tenths quality`, whole numbers but the place (tenths of a cm)."""
    return f"DRWT1 {seq} {ms} {r['ahead_cm']:.1f} {r['left_cm']:.1f} {round(10.0 * r['heading_deg']):d} {int(r['quality'])}\n".encode("ascii")


def parse(datagram: bytes) -> dict | None:
    try:
        tag, seq, ms, ahead, left, heading, q = datagram.decode("ascii").split()
        if tag != "DRWT1":
            return None
        return {"seq": int(seq), "ms": int(ms), "ahead_cm": float(ahead), "left_cm": float(left), "heading_deg": int(heading) / 10.0, "quality": int(q)}
    except (ValueError, UnicodeDecodeError):
        return None
