# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Generated pictures of the landing with the tag on the robot's top, for the tests of the camera tool. Nothing here opens a camera or writes a file.

The world: the floor is z = 0, x ahead of the start, y to its left, z up, in metres. The robot's wheel stands at (ahead, left, 0), the robot faces `heading`
degrees to the left of ahead, leans `pitch` forward and `roll` to its right; the tag lies on its top, `height` above the wheel's place along the robot's own
upright, its upper edge towards the robot's front. The camera hangs at `at` and looks at `towards`. What is drawn: a floor with a faint grain and a few dark
things lying about, the tag with its white margin, a soft lens (blur) and the sensor's noise.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

import truth


@dataclass
class Camera:
    width: int = 1920
    height: int = 1080
    f: float = 1400.0                                  # pixels: a webcam of about 69 degrees across
    at: tuple = (1.30, 0.05, 2.5)                      # m: under the ceiling, above the landing: it sees from 0.2 m behind the start to 2.8 m ahead
    towards: tuple = (1.38, 0.0, 0.0)                  # m: nearly straight down
    K: np.ndarray = field(init=False)
    R: np.ndarray = field(init=False)                  # world to camera
    t: np.ndarray = field(init=False)

    def __post_init__(self):
        self.K = truth.lens(self.f, self.width, self.height)
        z = np.subtract(self.towards, self.at).astype(float)
        z /= np.linalg.norm(z)
        x = np.cross(z, [0.0, 0.0, 1.0] if abs(z[2]) < 0.9 else [0.0, 1.0, 0.0])   # (a camera that looks straight down: the picture's width lies along the landing)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        self.R = np.vstack([x, y, z])
        self.t = -self.R @ np.asarray(self.at, float)

    def sees(self, world: np.ndarray) -> np.ndarray:
        p = (self.R @ np.atleast_2d(world).T).T + self.t
        uv = (self.K @ p.T).T
        return uv[:, :2] / uv[:, 2:3]


def attitude(heading: float, pitch: float, roll: float) -> np.ndarray:
    """The robot's own axes (ahead, left, up) in the world: turned by `heading` about the vertical, then leant `pitch` forward, then `roll` to its right."""
    h, p, r = np.radians([heading, pitch, roll])
    Rz = np.array([[np.cos(h), -np.sin(h), 0.0], [np.sin(h), np.cos(h), 0.0], [0.0, 0.0, 1.0]])
    Ry = np.array([[np.cos(p), 0.0, np.sin(p)], [0.0, 1.0, 0.0], [-np.sin(p), 0.0, np.cos(p)]])
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, np.cos(r), -np.sin(r)], [0.0, np.sin(r), np.cos(r)]])
    return Rz @ Ry @ Rx


def tag_corners(ahead: float, left: float, heading: float, pitch: float, roll: float, side: float, height: float, margin: float = 0.0) -> np.ndarray:
    """The tag's corners in the world (the order of `truth.square`); with `margin`, the paper's corners that many cells beyond the black square."""
    A = attitude(heading, pitch, roll)
    centre = np.array([ahead, left, 0.0]) + height * A[:, 2]
    T = A @ np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])   # the tag's x is the robot's right, its y the robot's front
    return centre + (truth.square(side * (1.0 + 2.0 * margin / truth.CELLS)) @ T.T)


def paper(pixels: int = 280, margin: int = 1, number: int = truth.NUMBER) -> np.ndarray:
    """The tag as printed: the black square with a white margin of `margin` cells."""
    cell = pixels // (truth.CELLS + 2 * margin)
    img = cv2.aruco.generateImageMarker(truth.dictionary(), number, cell * truth.CELLS)
    return cv2.copyMakeBorder(img, cell * margin, cell * margin, cell * margin, cell * margin, cv2.BORDER_CONSTANT, value=255)


def floor(cam: Camera, rng: np.random.Generator) -> np.ndarray:
    img = np.full((cam.height, cam.width), 128.0)
    img += cv2.GaussianBlur(rng.normal(0.0, 30.0, img.shape), (0, 0), 6.0)          # a grain
    for _ in range(6):                                                                # things lying about: dark and light patches
        x, y = int(rng.uniform(0, cam.width)), int(rng.uniform(0, cam.height))
        w, h = int(rng.uniform(20, 120)), int(rng.uniform(20, 120))
        cv2.rectangle(img, (x, y), (x + w, y + h), float(rng.uniform(30, 220)), -1)
    return img


def picture(cam: Camera, ahead: float, left: float, heading: float = 0.0, pitch: float = 0.0, roll: float = 0.0, side: float = 0.12, height: float = 0.30,
            seed: int = 0, blur: float = 0.8, noise: float = 4.0, number: int = truth.NUMBER, tag: bool = True) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = floor(cam, rng)
    if tag:
        tex = paper(number=number).astype(np.float64)
        n = tex.shape[0]
        src = np.array([[0, 0], [n, 0], [n, n], [0, n]], np.float32)
        dst = cam.sees(tag_corners(ahead, left, heading, pitch, roll, side, height, margin=1.0)).astype(np.float32)
        H = cv2.getPerspectiveTransform(src, dst)
        up = 3                                                                        # drawn three times as fine, then made small: no jagged edges
        S = np.diag([up, up, 1.0])
        big = cv2.warpPerspective(tex, S @ H, (cam.width * up, cam.height * up), flags=cv2.INTER_LINEAR, borderValue=-1.0)
        mask = cv2.warpPerspective(np.ones_like(tex), S @ H, (cam.width * up, cam.height * up), flags=cv2.INTER_LINEAR, borderValue=0.0)
        big = cv2.resize(big * mask, (cam.width, cam.height), interpolation=cv2.INTER_AREA)
        mask = cv2.resize(mask, (cam.width, cam.height), interpolation=cv2.INTER_AREA)
        img = img * (1.0 - mask) + (25.0 + 0.8 * big) * mask                          # paper: black 25, white 229
    img = cv2.GaussianBlur(img, (0, 0), blur) if blur > 0 else img
    img += rng.normal(0.0, noise, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)
