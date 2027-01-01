# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The pictures of docs/ALGORITHM.md, the README and the web page, each for a light and a dark page: docs/assets/algorithm/<name>-light.svg and -dark.svg.

    python algorithm/pictures.py            # all nine, about half a minute
    python algorithm/pictures.py lean cost  # only these: axes, lean, blocks, predicted, cost, stability, limits, catch, flight11

Nothing in them is drawn by eye that has a number: the robot comes from model/dimensions.json, the flown points from the recordings in docs/research/data-pack,
the poles and margins from law.py, the predictions from predict.py. What is only a drawing (the angles of the first picture) says so.
Plain SVG, written by hand here: no plotting library, text stays text, and nothing in the files names the PC that made them.
"""
from __future__ import annotations

import json
import math
import sys
from html import escape
from pathlib import Path

import numpy as np

import law
import model
import planner

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "assets" / "algorithm"
MM = {k: v["value"] for k, v in json.loads((ROOT / "model" / "dimensions.json").read_text(encoding="utf-8"))["dimensions"].items()}

# docs/design/BRAND.md: ink for words, one colour for each axis (sideways blue, front to back violet, turning teal)
THEMES = {
    "light": {"ground": "#FFFFFF", "card": "#F6F7F9", "edge": "#CDD1D8", "ink": "#1B1B1B", "soft": "#565C66", "grey": "#8A919C", "roll": "#0B6BD3", "pitch": "#4A1FA8", "yaw": "#00766C", "metal": "#DDE1E7", "glass": "#A9C6DE", "tyre": "#1B1B1B"},
    "dark": {"ground": "#1D2026", "card": "#262A31", "edge": "#3A404A", "ink": "#F2F2F2", "soft": "#B4BAC4", "grey": "#8B93A0", "roll": "#7CCBFF", "pitch": "#9B7CFF", "yaw": "#2FD5C0", "metal": "#4A515D", "glass": "#5E7F99", "tyre": "#0C0E11"},
}
FONT = "'Segoe UI', system-ui, -apple-system, 'Helvetica Neue', Arial, sans-serif"
MATHS = "'Cambria Math', Cambria, 'STIX Two Math', 'Times New Roman', serif"


class Svg:
    def __init__(self, theme: str, width: int, height: int, title: str, says: str):
        self.c, self.w, self.h = THEMES[theme], width, height
        self.out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="t d" font-family="{FONT}">',
                    f'<title id="t">{escape(title)}</title><desc id="d">{escape(says)}</desc>', f'<rect width="{width}" height="{height}" rx="10" fill="{self.c["ground"]}"/>']

    def colour(self, name: str) -> str:
        return self.c.get(name, name)

    def add(self, text: str) -> None:
        self.out.append(text)

    def text(self, x, y, words, size=17, fill="ink", anchor="start", weight=400, maths=False, turn=0, halo=False) -> None:
        more = f' transform="rotate({turn} {x:.1f} {y:.1f})"' if turn else ""
        font = f' font-family="{MATHS}"' if maths else ""
        if halo:                                             # over dots: the ground round the letters
            more += f' stroke="{self.c["ground"]}" stroke-width="5" stroke-linejoin="round" paint-order="stroke"'
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{self.colour(fill)}" text-anchor="{anchor}" font-weight="{weight}"{font}{more}>{words if "<" in words else escape(words)}</text>')

    def lines(self, x, y, rows, size=17, fill="soft", anchor="start", step=1.35, **kw) -> None:
        for i, row in enumerate(rows):
            self.text(x, y + i * step * size, row, size, fill, anchor, **kw)

    def line(self, x1, y1, x2, y2, stroke="edge", width=1.0, dash="", cap="round") -> None:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{self.colour(stroke)}" stroke-width="{width}" stroke-linecap="{cap}"{d}/>')

    def path(self, points, stroke="ink", width=2.0, fill="none", close=False, dash="", opacity=1.0) -> None:
        d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + ("Z" if close else "")
        more = (f' stroke-dasharray="{dash}"' if dash else "") + (f' opacity="{opacity}"' if opacity != 1.0 else "")
        self.add(f'<path d="{d}" fill="{self.colour(fill)}" stroke="{self.colour(stroke)}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"{more}/>')

    def circle(self, x, y, r, fill="ink", stroke="none", width=0.0, opacity=1.0) -> None:
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{self.colour(fill)}" stroke="{self.colour(stroke)}" stroke-width="{width}"' + (f' opacity="{opacity}"' if opacity != 1.0 else "") + "/>")

    def dust(self, points, r=1.6, fill="grey", opacity=0.5) -> None:
        """Many small dots as one path: whole tenths of a unit, each spot once."""
        seen = sorted({(round(x, 1), round(y, 1)) for x, y in points})
        self.add(f'<path d="{"".join(f"M{x:g} {y:g}h0" for x, y in seen)}" fill="none" stroke="{self.colour(fill)}" stroke-width="{2 * r}" stroke-linecap="round" opacity="{opacity}"/>')

    def rect(self, x, y, w, h, fill="card", stroke="edge", width=1.0, r=8, dash="") -> None:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{self.colour(fill)}" stroke="{self.colour(stroke)}" stroke-width="{width}"{d}/>')

    def arrow(self, points, stroke="ink", width=3.0, head=11.0, dash="") -> None:
        """A line through the points with a head at its end."""
        (x1, y1), (x2, y2) = points[-2], points[-1]
        a = math.atan2(y2 - y1, x2 - x1)
        base = (x2 - 0.8 * head * math.cos(a), y2 - 0.8 * head * math.sin(a))
        self.path([*points[:-1], base], stroke, width, dash=dash)
        wing = [(x2 - head * math.cos(a + s), y2 - head * math.sin(a + s)) for s in (0.42, -0.42)]
        self.path([(x2, y2), *wing], stroke, 1.0, fill=stroke, close=True)

    def arc(self, cx, cy, r, a0, a1, stroke="ink", width=3.0, head=11.0) -> None:
        """An arrow round a centre, degrees counted as on paper (counter-clockwise from the right)."""
        n = max(8, int(abs(a1 - a0) / 4))
        self.arrow([(cx + r * math.cos(math.radians(a)), cy - r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)], stroke, width, head)

    def save(self, name: str, theme: str) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{name}-{theme}.svg").write_text("\n".join([*self.out, "</svg>"]) + "\n", encoding="utf-8", newline="\n")


def sub(word: str, small: str) -> str:
    return f'{escape(word)}<tspan dy="0.28em" font-size="72%">{escape(small)}</tspan><tspan dy="-0.2em">\u200a</tspan>'


# ---- the robot from its sizes (mm), seen from its right side, from behind and from above ----------------------------------------------------------------------

def side_plate() -> list[tuple[float, float]]:
    """x forward, z up."""
    L, lo, hi, cut, fl, fh, nl, nd = (MM[k] for k in ("plate_half_length", "plate_bottom", "plate_top", "plate_corner_cut", "plate_foot_cut_length", "plate_foot_cut_height", "plate_notch_length", "plate_notch_depth"))
    return [(-L + fl, lo), (L - fl, lo), (L, lo + fh), (L, hi - cut), (L - cut, hi), (-L + nl, hi), (-L + nl, hi - nd), (-L, hi - nd), (-L, lo + fh)]


def seen_from_side(s: Svg, put) -> None:
    r = MM["drive_wheel_radius"]
    x, y = put(0, r)
    k = math.dist(put(0, 0), put(0, 100)) / 100
    s.circle(x, y, r * k, "tyre", "soft", 1)
    s.circle(x, y, MM["drive_rim_radius"] * k, "metal", "edge", 1)
    s.path([put(*p) for p in side_plate()], "soft", 1.6, "metal", True, opacity=0.93)
    for way, name in ((1, "A"), (-1, "B")):                   # edge on: a disc whose plane leans, tops together
        t, R, w = math.radians(MM["reaction_wheel_tilt"]), MM["reaction_wheel_radius"], MM["reaction_wheel_width"] / 2
        cx, cz = way * MM["reaction_wheel_offset"], MM["reaction_wheel_height"]
        along, across = (-way * math.sin(t), math.cos(t)), (math.cos(t), way * math.sin(t))
        s.path([put(cx + a * R * along[0] + b * w * across[0], cz + a * R * along[1] + b * w * across[1]) for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1))], "roll", 1.6, "glass", True)
        s.text(*put(cx + way * 21, cz + 26), name, 17, "ink", "middle", 600)


def seen_from_behind(s: Svg, put, k: float, turn: float) -> None:
    """y to the robot's left is to the left on paper: put takes (to the right, up)."""
    w, r = MM["drive_wheel_width"] / 2, MM["drive_wheel_radius"]
    s.path([put(a, b) for a, b in ((-w, 5), (-w + 4, 0), (w - 4, 0), (w, 5), (w, 2 * r - 5), (w - 4, 2 * r), (-w + 4, 2 * r), (-w, 2 * r - 5))], "soft", 1, "tyre", True)
    x, y = put(0, MM["reaction_wheel_height"])
    R = MM["reaction_wheel_radius"] * k
    s.add(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{R:.1f}" ry="{R * math.cos(math.radians(MM["reaction_wheel_tilt"])):.1f}" transform="rotate({turn:.2f} {x:.1f} {y:.1f})" fill="{s.c["glass"]}" stroke="{s.c["roll"]}" stroke-width="1.8"/>')
    for g in (-1, 1):
        a, b = g * MM["plate_half_gap"] - MM["plate_thickness"] / 2, g * MM["plate_half_gap"] + MM["plate_thickness"] / 2
        s.path([put(a, MM["plate_bottom"]), put(b, MM["plate_bottom"]), put(b, MM["plate_top"]), put(a, MM["plate_top"])], "soft", 1, "metal", True)
    s.path([put(-28, 150), put(28, 150), put(28, 156), put(-28, 156)], "soft", 1, "metal", True)


def leaning(cx, floor, k, lean):
    """(right, up) in mm of the robot -> paper, tipped `lean` degrees about the point where the wheel stands; plus = to the right on paper."""
    c, n = math.cos(math.radians(lean)), math.sin(math.radians(lean))
    return lambda a, b: (cx + k * (a * c + b * n), floor - k * (b * c - a * n))


def axes(theme: str) -> None:
    s = Svg(theme, 960, 610, "The robot, its axes, signs and forces", "Three views of the robot drawn from its sizes. From its right side: pitch, positive forward. From behind: roll, positive to the left. From above: heading, positive to the left.")
    k, floor, tip, m = 1.24, 386, 11.0, MM["weight_height"]
    P = model.load()
    for i, (head, small) in enumerate((("Front to back", "seen from its right side"), ("Sideways", "seen from behind"), ("Turning", "seen from above"))):
        s.text(34 + 312 * i, 44, head, 22, "ink", weight=600)
        s.text(34 + 312 * i, 68, small, 16, "soft")
        if i:
            s.line(12 + 312 * i, 26, 12 + 312 * i, 584)
    # front to back
    cx = 150
    s.line(34, floor, 296, floor, "soft", 1.5)
    s.line(cx, floor, cx, 96, "grey", 1.5, "6 4")
    put = leaning(cx, floor, k, tip)
    seen_from_side(s, put)
    s.arc(cx, floor, 270, 90, 90 - tip, "pitch", 3)
    s.text(cx + 58, 124, "θ", 24, "pitch", maths=True)
    x, y = put(0, m)
    s.circle(x, y, 6, "ink", "ground", 2)
    s.arrow([(x, y), (x, y + 74)], "ink", 3)
    s.text(x - 9, y + 70, "weight", 16, anchor="end")
    s.arrow([(cx + 58, floor + 20), (cx + 128, floor + 20)], "pitch", 3.5)
    s.text(cx + 50, floor + 26, "v", 22, "ink", "end", maths=True)
    # sideways
    cx = 468
    s.line(346, floor, 608, floor, "soft", 1.5)
    s.line(cx, floor, cx, 96, "grey", 1.5, "6 4")
    put = leaning(cx, floor, k, -tip)
    seen_from_behind(s, put, k, -tip)
    s.arc(cx, floor, 270, 90, 90 + tip, "roll", 3)
    s.text(cx - 58, 124, "φ", 24, "roll", "end", maths=True)
    x, y = put(0, m)
    s.circle(x, y, 6, "ink", "ground", 2)
    s.arrow([(x, y), (x, y + 74)], "ink", 3)
    s.text(x - 9, y + 88, "weight", 16, anchor="end")
    x, y = put(0, MM["reaction_wheel_height"])
    s.arc(x, y, 82, 18, 66, "roll", 3.5)
    s.text(x + 88, y - 26, "A − B", 17)
    s.text(x + 88, y - 6, "grows", 16, "soft")
    s.arrow([(x + 30, y + 24), (x + 104, y + 24)], "yaw", 3)
    s.lines(x + 66, y + 48, ["the curve", "pushes out"], 16)
    # turning
    cx, cy, k2 = 780, 236, 1.24
    up = lambda left, ahead: (cx - k2 * left, cy - k2 * ahead)  # noqa: E731
    s.line(cx, 356, cx, 96, "grey", 1.5, "6 4")
    s.path([up(a, b) for a, b in ((-8, 33), (8, 33), (8, -33), (-8, -33))], "soft", 1, "tyre", True)
    for way, name in ((1, "A"), (-1, "B")):
        x, y = up(0, way * MM["reaction_wheel_offset"])
        s.add(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{47.5 * k2:.1f}" ry="{47.5 * k2 * math.sin(math.radians(MM["reaction_wheel_tilt"])):.1f}" fill="{s.c["glass"]}" stroke="{s.c["yaw"]}" stroke-width="1.8" opacity="0.9"/>')
        s.text(x + 47.5 * k2 + 8, y + 6, name, 17, "ink", weight=600)
    for g in (-1, 1):
        s.path([up(g * 14 + a, b) for a, b in ((-1.5, 77), (1.5, 77), (1.5, -77), (-1.5, -77))], "soft", 1, "metal", True)
    s.path([up(a, b) for a, b in ((-28, -24), (28, -24), (28, -74), (-28, -74))], "soft", 1, "metal", True, opacity=0.9)
    s.text(cx, cy + 66, "board", 16, "soft", "middle")
    s.text(cx + 8, 108, "front", 16, "soft")
    s.arc(cx, cy, 122, 98, 140, "yaw", 3.5)
    s.text(cx - 80, cy - 104, "ψ", 24, "yaw", "end", maths=True)
    s.arc(cx, cy, 122, -40, -82, "yaw", 3.5)
    s.text(cx + 66, cy + 118, "A + B grows", 16)
    # what it is in one line each
    col = [34, 346, 658]
    top = floor + 76
    s.text(col[0], top, f"{sub('θ″ = w', 'θ')} sin θ + c v′", 22, maths=True)
    s.lines(col[0], top + 30, ["It falls like a broom on a hand;", "the wheel rolls under it.", f"Without help the lean grows", f"2.7 times in {1000 / math.sqrt(P['w2']):.0f} ms."], 16)
    s.text(col[1], top, f"{sub('φ″ = w', 'φ')}(sin φ − vψ′/g cos φ) + k d′", 17.5, maths=True)
    s.lines(col[1], top + 30, ["Nothing can roll sideways: only", "a change of d = A − B pushes.", "Without help the lean grows", f"2.7 times in {1000 / math.sqrt(P['w2r']):.0f} ms."], 16)
    s.text(col[2], top, f"ψ′ = v φ / r", 22, maths=True)
    s.lines(col[2], top + 30, ["Rolling, a leaning wheel steers", "itself like a cone. Standing, only", "a change of A + B turns it, against", "the tyre's friction on the floor."], 16)
    s.text(34, 596, "Drawn from the robot's sizes (model/dimensions.json). The lean of 11° is only for the drawing: standing, it stays within a degree or two.", 14, "soft")
    s.save("axes", theme)


# ---- the lean of a curve -------------------------------------------------------------------------------------------------------------------------------------

STANDS_AT = 2.4      # deg of roll: the robot's balance point in the recordings (the middle of the windows in which it stands)


def curves_flown() -> tuple[np.ndarray, np.ndarray, float]:
    """The steady flown curves: planner.flown()'s ten windows. Needed lean, flown lean (from the balance point), the balance point: deg."""
    vm, vs, w, dw, _, roll = planner.windows().T
    stands = float(np.median(roll[(np.abs(vm) < 0.03) & (np.abs(w) < 5)]))
    sel = (np.abs(vm) > 0.2) & (vs < 0.06) & (np.abs(w) > 20) & (dw < 0.4 * np.abs(w))
    return np.degrees(np.arctan(vm[sel] * np.radians(w[sel]) / model.G)), roll[sel] - stands, stands


def axis(s: Svg, x0, x1, y0, y1, xs, ys, xmap, ymap, xname, yname, xform="{:g}", yform="{:g}") -> None:
    for v in ys:
        s.line(x0, ymap(v), x1, ymap(v), "edge", 1)
        s.text(x0 - 9, ymap(v) + 5, yform.format(v).replace("-", "−"), 15, "soft", "end")
    for v in xs:
        s.text(xmap(v), y1 + 22, xform.format(v).replace("-", "−"), 15, "soft", "middle")
    s.line(x0, y1, x1, y1, "soft", 1)
    s.text((x0 + x1) / 2, y1 + 46, xname, 16, "ink", "middle")
    s.text(x0 - 40, y0 - 16, yname, 16, "ink")


def lean(theme: str) -> None:
    needed, had, stands = curves_flown()
    s = Svg(theme, 960, 586, "Leaning into a curve: tan φ = v ψ′ / g",
            f"Left: the robot from behind in a left curve, its weight and the push of the curve add up along its body. Right: {len(needed)} steady curves flown by the real robot, the lean it had against the lean the equation asks for.")
    s.text(34, 44, "What a curve asks", 22, weight=600)
    s.text(34, 68, "seen from behind, in a left curve", 16, "soft")
    cx, floor, k, tip = 236, 452, 1.5, 14.0
    s.line(34, floor, 420, floor, "soft", 1.5)
    s.line(cx, floor, cx, 116, "grey", 1.5, "6 4")
    put = leaning(cx, floor, k, -tip)
    seen_from_behind(s, put, k, -tip)
    s.arc(cx, floor, 318, 90, 90 + tip, "roll", 3)
    s.text(cx - 34, 118, "φ", 26, "roll", "middle", maths=True)
    x, y = put(0, MM["weight_height"])
    g = 150.0
    out = g * math.tan(math.radians(tip))
    s.line(x, y + g, x + out, y + g, "yaw", 1.5, "5 4")
    s.line(x + out, y, x + out, y + g, "ink", 1.5, "5 4")
    s.arrow([(x, y), (x, y + g)], "ink", 3.5)
    s.arrow([(x, y), (x + out, y)], "yaw", 3.5)
    s.arrow([(x, y), (x + out, y + g)], "roll", 4.5, 13)
    s.circle(x, y, 6.5, "ink", "ground", 2)
    s.text(x - 10, y + g - 30, "g", 26, "ink", "end", maths=True)
    s.text(x + out + 44, y - 4, "vψ′", 24, "ink", maths=True)
    s.text(x + out + 44, y + 18, "outwards", 16, "soft")
    s.lines(284, 366, ["Together they point", "through the wheel:", "it neither falls in", "nor tips out."], 16)
    s.text(34, 498, "tan φ = v ψ′ / g", 28, maths=True)
    s.text(256, 498, "= v² / (g R) on a circle", 20, "soft", maths=True)
    s.line(452, 26, 452, 520)
    # flown
    s.text(484, 44, "What the real robot did", 22, weight=600)
    s.text(484, 68, f"FLOWN: {len(needed)} steady curves of a second each, flights 6 to 8", 16, "soft")
    x0, x1, y0, y1, lo, hi = 536, 924, 126, 444, -3.0, 5.0
    X, Y = (lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)), (lambda v: y1 - (v - lo) / (hi - lo) * (y1 - y0))
    axis(s, x0, x1, y0, y1, range(-2, 6, 1), range(-3, 6, 1), X, Y, "lean the equation asks for, degrees (plus: to the left)", "lean it had, degrees")
    s.line(X(lo), Y(lo), X(hi), Y(hi), "soft", 1.5, "6 4")
    s.text(X(1.0) - 10, Y(1.0) - 18, "exactly as asked", 16, "soft", "end")
    for a, b in zip(needed, had):
        s.circle(X(a), Y(b), 6.5, "roll", "ground", 2)
    off = np.abs(had - needed)
    s.text(484, 518, f"Half within {np.median(off):.1f}°, the farthest {off.max():.1f}° off; 0.28 to 0.48 m/s.", 16)
    s.lines(34, 550, [f"The arrows are drawn for {tip:.0f}°. The robot stands at {stands:.1f}° on its own sensor, and leans are counted from there. Flown with firmware",
                      "before the algorithm, which asked for this lean too: the picture tests the model's equation, not the new law."], 14)
    s.save("lean", theme)


# ---- the block diagram ---------------------------------------------------------------------------------------------------------------------------------------

def box(s: Svg, x, y, w, h, head, rows, stroke="edge", width=1.5, dash="", fill="card", size=15) -> None:
    s.rect(x, y, w, h, fill, stroke, width, 8, dash)
    s.text(x + 14, y + 27, head, 18, "ink", weight=600)
    s.lines(x + 14, y + 50, rows, size)


def blocks(theme: str) -> None:
    s = Svg(theme, 960, 690, "One tick of 5 ms: sensors, observer, law, motors", "Block diagram. Sensors feed the observer, the observer the law, the law the motors. The guard and the old law stand beside them; the stops stand above all.")
    s.text(34, 44, "One tick, 200 times a second", 22, weight=600)
    s.text(34, 68, "Coloured frames: the algorithm. Broken frames: what stands beside it and is older.", 16, "soft")
    # the main line
    top = 236
    box(s, 34, top, 176, 150, "Sensors", ["gyro, accelerometer", "3 wheel encoders", "→ lean, rate, speeds", "4.3 ms old"])
    box(s, 262, top, 214, 150, "Observer", ["what the sensors show,", "cleaned, and what none", "shows: friction, driver lag,", "balance point"], "yaw", 2.5)
    box(s, 528, top, 196, 150, "Law", [], "pitch", 2.5)
    s.text(542, top + 62, f"u = {sub('u', 'ref')} − K (x̂ − {sub('x', 'ref')})", 19, maths=True)
    s.lines(542, top + 92, ["6 gains front to back,", "8 sideways, computed", "from the model"], 15)
    box(s, 786, top, 140, 150, "Motors", ["drive wheel", "A − B", "act in the", "next tick"])
    s.arrow([(210, top + 60), (260, top + 60)], "ink", 2.5, 10)
    s.arrow([(476, top + 60), (526, top + 60)], "ink", 2.5, 10)
    s.text(501, top + 50, "x̂", 19, "ink", "middle", maths=True)
    s.arrow([(724, top + 60), (784, top + 60)], "ink", 2.5, 10)
    s.text(752, top + 50, "u", 19, "ink", "middle", maths=True)
    # what was applied goes back to the observer
    s.arrow([(752, top + 60), (752, top + 176), (369, top + 176), (369, top + 152)], "ink", 2, 10)
    s.text(560, top + 170, "the command as it was given", 15, "soft", "middle")
    # the robot closes the loop
    s.arrow([(926, top + 75), (944, top + 75), (944, 640), (122, 640), (122, top + 152)], "soft", 2, 10)
    s.rect(368, 616, 224, 48, "card", "edge", 1.5)
    s.text(480, 646, "the robot and the floor", 17, "ink", "middle", 600)
    # planner above
    box(s, 528, 98, 196, 98, "Orders → plan", ["speed, lean of a curve:", "the references"])
    s.arrow([(626, 196), (626, top - 2)], "ink", 2.5, 10)
    # stops
    box(s, 786, 98, 140, 98, "The stops", ["fall, wheel speed,", "battery, link, stop"], "soft", 1.5)
    s.arrow([(856, 196), (856, top - 2)], "ink", 2.5, 10)
    # beside: guard, old law, turning
    low = 458
    box(s, 262, low, 214, 126, "The guard", ["Does the body shake?", "Then the old law has the", "robot for a second; after", "the third time for good."], "soft", 1.5, "6 4")
    box(s, 528, low, 196, 126, "The old law", ["rules set by hand, as", "flown until 3.1.1; it runs", "after switch-on"], "soft", 1.5, "6 4")
    box(s, 786, low, 140, 126, "Turning", ["A + B: heading,", "arcs, spins. Older", "rules, not in the", "algorithm yet."], "soft", 1.5, "6 4")
    s.arrow([(856, low), (856, top + 152)], "soft", 2, 10, "6 4")
    s.arrow([(476, low + 60), (526, low + 60)], "soft", 2, 10)
    s.arrow([(724, low + 60), (768, low + 60), (768, top + 112), (784, top + 112)], "soft", 2, 10, "6 4")
    s.save("blocks", theme)


# ---- predicted against flown -----------------------------------------------------------------------------------------------------------------------------------

_ahead: dict = {}


def ahead() -> dict:
    """Median error of the three forecasts at every fifth of a tenth of a second, on the runs no fit saw."""
    if _ahead:
        return _ahead
    import predict
    predict.AHEAD = tuple(range(2, 101, 2))
    w, bal = predict.stretches("test")
    P = model.load()
    predict.stretches, keep = predict.stretches, predict.AHEAD
    new, old, base = predict.new_model(P, w, bal), predict.todays_model(w, bal), predict.baseline(w)
    _ahead.update(n=len(w["roll"]), t=np.array(keep) * predict.T, runs=len({(a, int(b)) for a, b in zip(w["session"], w["run"])}),
                  **{name: np.array([np.median(np.abs(pred[a] - predict.flown(w, predict.WARM + a)), axis=1) for a in keep]) for name, pred in (("new", new), ("old", old), ("base", base))})
    return _ahead


def predicted(theme: str) -> None:
    d = ahead()
    s = Svg(theme, 960, 726, "Predicted against flown, on flights the model never saw",
            "Six small charts, one for each quantity: the median error of the forecast against how far ahead it looks. The new model is below the model before it at every quantity.")
    s.text(34, 44, "Predicted against flown, on flights no fit saw", 22, weight=600)
    s.text(34, 70, f"FLOWN: {d['n']} stretches of {d['runs']} runs. Each model gets the recorded motor commands, nothing else.", 16, "soft")
    s.text(34, 92, "The lines are the median error of what it says, up to half a second ahead.", 16, "soft")
    y = 122
    for x, stroke, width, dash, words in ((34, "ink", 3, "", "this model (in its axis' colour)"), (330, "grey", 2.5, "", "the model before it"), (570, "soft", 2, "2 6", "no model: rates and speeds stay as they were")):
        if stroke == "ink":
            for i, c in enumerate(("roll", "pitch", "yaw")):
                s.line(x + 11 * i, y, x + 11 * i + 8, y, c, width)
        else:
            s.line(x, y, x + 30, y, stroke, width, dash)
        s.text(x + 40, y + 6, words, 16)
    order = ((0, "Sideways lean", "°", "roll", (0, 2, 4, 6, 8)), (1, "Lean front to back", "°", "pitch", (0, 5, 10, 15, 20)), (2, "Heading", "°", "yaw", (0, 0.5, 1.0, 1.5)),
             (4, "A − B", "units", "roll", (0, 2, 4, 6, 8)), (3, "Drive wheel", "counts a tick", "pitch", (0, 1, 2, 3)), (5, "A + B", "units", "yaw", (0, 1, 2, 3, 4, 5)))
    for n, (j, name, unit, colour, ticks) in enumerate(order):
        x0, y0 = 72 + 306 * (n % 3), 192 + 256 * (n // 3)
        x1, y1 = x0 + 226, y0 + 158
        most = ticks[-1]
        X, Y = (lambda t: x0 + t / 0.5 * (x1 - x0)), (lambda v: y1 - v / most * (y1 - y0))  # noqa: B023
        s.text(x0 - 38, y0 - 18, f'{escape(name)}<tspan dx="8" font-size="15" font-weight="400" fill="{s.c["soft"]}">{escape(unit)}</tspan>', 18, weight=600)
        
        for v in ticks:
            s.line(x0, Y(v), x1, Y(v), "edge" if v else "soft", 1)
            s.text(x0 - 8, Y(v) + 5, f"{v:g}", 14, "soft", "end")
        for v in (0, 0.2, 0.5):
            s.text(X(v), y1 + 20, f"{v:g}" + (" s" if v == 0.5 else ""), 14, "soft", "middle")
        for key, stroke, width, dash in (("base", "soft", 2, "2 6"), ("old", "grey", 2.5, ""), ("new", colour, 3.5, "")):
            line = d[key][:, j]
            points = [(X(t), Y(v)) for t, v in zip(d["t"], line) if v <= most]
            cut = len(points) < len(line)
            s.path(points, stroke, width, dash=dash)
            if cut and line[-1] > most:                                          # it leaves the chart: say where it is at the end
                s.text(points[-1][0] + 6, y0 + 9, f"to {line[-1]:.0f} ↑", 14, "soft")
        v = d["new"][-1, j]
        s.circle(X(0.5), Y(v), 5, colour, "ground", 2)
        s.text(X(0.5) + 9, Y(v) + (18 if j in (0,) else 5), f"{v:.1f}" if v >= 1 else f"{v:.2f}", 15, "ink", weight=600)
    s.lines(34, 662, ["The two leans fall by themselves, and an error of the start grows about 28 times in half a second whatever the model: there", "“no model” is better than both. In the four others this model has the smallest error, and against the model before it in all six.",
                      "(In flight the observer corrects itself with the sensors every 5 ms; nothing in the robot looks half a second ahead.)"], 15)
    s.save("predicted", theme)


# ---- what a turn costs --------------------------------------------------------------------------------------------------------------------------------------------

def cost(theme: str) -> None:
    f = planner.flown()
    vm, vs, w, dw, cr, _ = planner.windows().T
    spot = (np.abs(vm) < 0.03) & (np.abs(w) > 40) & (dw < 0.5 * np.abs(w))
    roll = (np.abs(vm) > 0.2) & (vs < 0.06) & (np.abs(w) > 20) & (dw < 0.4 * np.abs(w))
    a, per, pull = f["spot"]["a_second"], f["rolling"]["per_deg"], f["pull"]["a_second"]
    s = Svg(theme, 960, 610, "What a turn costs, on the spot and rolling", f"Flown seconds: on the spot a turn takes about {a:.0f} units of A + B a second at any turn rate; rolling it takes {per:.2f} units for each degree.")
    s.text(34, 44, "What a turn costs the reaction wheels", 22, weight=600)
    s.text(34, 70, f"FLOWN: every dot is a second of steady turning, flights 6 to 8 ({int(spot.sum())} on the spot, {int(roll.sum())} rolling)", 16, "soft")
    x0, x1, y0, y1, most, top = 84, 590, 128, 470, 250.0, 200.0
    X, Y = (lambda v: x0 + v / most * (x1 - x0)), (lambda v: y1 - v / top * (y1 - y0))
    axis(s, x0, x1, y0, y1, (0, 50, 100, 150, 200, 250), (0, 50, 100, 150, 200), X, Y, "turn rate, degrees a second", "units of A + B a second")
    out = 0
    for r, c in zip(np.abs(w[spot]), -cr[spot] * np.sign(w[spot])):
        if 0 <= c <= top and r <= most:
            s.circle(X(r), Y(c), 4.5, "grey", "ground", 1, 0.85)
        else:
            out += 1
    s.line(X(40), Y(a), X(most), Y(a), "ink", 2.5)
    s.line(X(0), Y(0), X(100), Y(100 * per), "yaw", 3)
    for v, r, c in zip(vm[roll], w[roll], cr[roll]):        # the pull taken out: its share has the sign of the speed
        s.circle(X(abs(r)), Y(-(c - pull * np.sign(v)) * np.sign(r)), 6.5, "yaw", "ground", 2)
    s.text(X(most), Y(a) + 26, f"on the spot: {a:.0f} a second", 17, "ink", "end", 600, halo=True)
    s.text(X(100) + 34, Y(100 * per) + 34, f"rolling: {per:.2f} a degree", 17, "ink", weight=600)
    s.line(626, 98, 626, 520)
    # a quarter turn, both ways
    s.text(652, 116, "A quarter turn", 20, weight=600)
    left = planner.circle(per, pull, 63, 90, True)["units"]
    right = planner.circle(per, pull, 63, 90, False)["units"]
    purse = 2 * planner.SWING_EACH
    for i, (name, small, value, colour) in enumerate((("on the spot", "120 °/s, 0.75 s", a * 0.75, "grey"), ("rolling, to the left", "63 °/s, 1.4 s", left, "yaw"), ("rolling, to the right", "63 °/s, 1.4 s", right, "yaw"))):
        y = 158 + 84 * i
        s.text(652, y, f'{escape(name)}<tspan dx="8" font-size="15" fill="{s.c["soft"]}">{escape(small)}</tspan>', 17)
        s.rect(652, y + 12, 212 * value / 100, 20, colour, "none", 0, 4)
        s.text(652 + 212 * value / 100 + 10, y + 28, f"{value:.0f}", 17, weight=600)
    s.lines(652, 420, [f"From rest the plan may spend {purse:.0f} units,", f"{2 * purse:.0f} if the wheels begin wound to the", "other side. Then the wheels are spent.", "Left is cheaper: rolling forward pulls", f"the robot to the left, worth {pull:.0f} a second."], 15)
    s.lines(34, 548, ["On the spot the tyre slides on the floor (Coulomb friction): a turn costs time, and a quick one is cheap.",
                      "Rolling it does not slide: a turn costs angle. The teal dots have the pull taken out, so that left and right lie on one line.",
                      f"The rolling price rests on {int(roll.sum())} seconds only, between 0.28 and 0.48 m/s." + (f" {out} of the grey dots lie outside the chart." if out else "")], 15)
    s.save("cost", theme)


# ---- stability -------------------------------------------------------------------------------------------------------------------------------------------------------

_poles: dict = {}


def poles() -> dict:
    if _poles:
        return _poles
    P = model.load()
    D = law.design_all(P)
    rng = np.random.default_rng(1)
    robots = [law.off_robot(P, rng) for _ in range(400)]
    stands = {"pitch": {**D["pitch"], "forward": {}}, "roll": D["roll"]}
    for name, names, col in (("pitch", law.PITCH, 0), ("roll", law.ROLL, 1)):
        cloud = [np.linalg.eigvals(law.loop(stands[name], *law.discrete(*law.part(Q, names, [col])))) for Q in robots]
        _poles[name] = {"own": np.linalg.eigvals(law.loop(stands[name])), "cloud": np.concatenate(cloud), "largest": law.spectral(law.loop(stands[name]))}
    m = law.margins_standing(P, D["pitch"], D["roll"])
    for name in ("pitch", "roll"):
        extra = 0
        while extra < 12 and law.spectral(law.loop(stands[name], extra_delay=extra + 1)) < 1.0:
            extra += 1
        _poles[name].update(bears=5 * extra, unstable=m[name]["unstable"], robots=m[name]["robots"], gain=law.gain_margin(D[name]))
    return _poles


def stability(theme: str) -> None:
    d = poles()
    s = Svg(theme, 960, 640, "Stability: the poles, and the robots 20 % off", "Two charts of the closed loop's poles in the complex plane, front to back and sideways. All lie inside the unit circle, also for robots whose numbers are up to 20 % off.")
    s.text(34, 44, "Every pole inside the circle, also for robots 20 % off", 22, weight=600)
    s.text(34, 70, "COMPUTED: the fitted model with its delay, the observer and the law. Inside the unit circle a disturbance dies away.", 16, "soft")
    s.circle(44, 98, 7, "ink", "ground", 2)
    s.text(60, 104, "the model as fitted", 16)
    s.circle(250, 98, 4, "grey")
    s.text(264, 104, "400 robots, each number up to 20 % off, each its own way", 16)
    for i, (name, head, colour) in enumerate((("pitch", "Front to back", "pitch"), ("roll", "Sideways", "roll"))):
        e = d[name]
        cx, cy, R = 130 + 466 * i, 330, 176.0
        s.text(cx - 96, 142, head, 19, weight=600)
        s.add(f'<clipPath id="half{i}"><rect x="{cx - 60:.0f}" y="150" width="{R + 76:.0f}" height="360"/></clipPath><g clip-path="url(#half{i})">')
        s.circle(cx, cy, R, "card", colour, 2)
        s.add("</g>")
        s.line(cx - 60, cy, cx + R + 14, cy, "edge")
        s.line(cx, cy - R - 8, cx, cy + R + 8, "edge")
        s.dust([(cx + R * z.real, cy - R * z.imag) for z in e["cloud"] if z.real > -0.33])
        for z in e["own"]:
            s.circle(cx + R * z.real, cy - R * z.imag, 5, "ink", "ground", 1.6)
        s.text(cx + R + 4, cy + 22, "1", 15, "soft")
        # the corner by 1, eight times larger
        wx, wy, W, k = cx + 204, 232, 128, 1100.0
        a0, b0 = 0.892, 0.0
        s.line(cx + R, cy - 4, wx, wy + 60, "edge")
        s.add(f'<clipPath id="corner{i}"><rect x="{wx}" y="{wy}" width="{W}" height="196" rx="6"/></clipPath>')
        s.rect(wx, wy, W, 196, "ground", "soft", 1, 6)
        mx, my = (lambda re: wx + (re - a0) * k), (lambda im: wy + 98 - (im - b0) * 640)  # noqa: B023
        s.add(f'<g clip-path="url(#corner{i})">')
        s.path([(mx(math.cos(t)), my(math.sin(t))) for t in np.linspace(-0.17, 0.17, 60)], colour, 2.5)
        s.dust([(mx(z.real), my(z.imag)) for z in e["cloud"] if z.real > a0 and abs(z.imag) < 0.16])
        for z in e["own"]:
            if z.real > a0:
                s.circle(mx(z.real), my(z.imag), 5, "ink", "ground", 1.6)
        s.add("</g>")
        s.text(wx, wy - 10, "near 1, larger", 15, "soft")
        s.text(cx - 96, 540, f"largest {e['largest']:.4f}; bears {e['bears']} ms more delay", 16, weight=600)
        s.text(cx - 96, 563, f"unstable with 0, 5, 10 ms more delay: {', '.join(str(e['unstable'][q]) for q in (0, 1, 2))} of {e['robots']:,}", 16)
    s.lines(34, 600, ["Standing. The slowest pole, next to 1, is the observer learning the balance point, which takes seconds. Stable is not yet smooth, and the",
                      "model is not the robot: friction, play and limits are in the simulated flights, not in this picture."], 15)
    s.save("stability", theme)


# ---- how far it leans, and from which shove it can be caught (algorithm/catch.py) ---------------------------------------------------------------------------

FLIGHT_11 = ROOT / "docs" / "research" / "data-pack" / "incoming" / "2026-12-30-b" / "recording.jsonl.gz"
FLIGHT_12 = ROOT / "docs" / "research" / "data-pack" / "incoming" / "2026-12-31-a" / "recording.jsonl.gz"
FLIGHT_13 = [FLIGHT_12.parents[1] / s / "recording.jsonl.gz" for s in ("2027-01-01-a", "2027-01-01-b")]
MPS_COUNT = 200 * 6.652e-5      # m/s for one count a tick of the drive wheel (lean_map.py)
STYLE = {"flown": (None, 4.0, ""), "plan": (None, 1.8, "2 6"), "physics": ("yaw", 3.0, ""), "stop": ("ink", 1.8, "9 6"), "limit": ("ink", 1.8, "9 6")}   # colour (None: the axis's), width, dashes


def defined(name: str, file: str) -> float:
    """A number of the firmware, from its source."""
    for line in (ROOT / "firmware" / "core" / file).read_text(encoding="utf-8").splitlines():
        words = line.split()
        if words[:2] == ["#define", name]:
            return float(words[2].rstrip("fu"))
    raise KeyError(name)


def leans_flown() -> tuple[float, float]:
    """Flights 12 and 13: the largest lean from which the robot stood on (no stop of its own in the two seconds after), front to back and sideways: deg (lean_map.py)."""
    sys.path[:0] = [str(ROOT / "firmware" / "scripts")]
    import lean_map
    front = side = 0.0
    for _, lines in lean_map.flight_report.recordings_of([FLIGHT_12, *FLIGHT_13]):
        rows, stops = lean_map.flown(lines)
        ends = sorted(at for at, reason in stops if reason)
        for t, a, b, _ in rows:
            if not any(0.0 <= at - t <= lean_map.BEFORE_S for at in ends):
                front, side = max(front, abs(a)), max(side, abs(b))
    return front, side


def fan(s: Svg, cx, floor, R, rays, colour, most, robot) -> None:
    """Rays from where the wheel stands, each at its true angle from upright. rays: (deg, kind); the flown wedge is filled, up to `most` it is shaded.
    robot() draws the robot between the wedges and the rays."""
    at = lambda deg, r=R: (cx + r * math.sin(math.radians(deg)), floor - r * math.cos(math.radians(deg)))  # noqa: E731
    flown = max(deg for deg, kind in rays if kind == "flown")
    wedge = lambda a, b: [(cx, floor), *[at(x) for x in np.linspace(a, b, max(4, int(b - a) * 2))]]  # noqa: E731
    s.path(wedge(flown, most), "none", 0, colour, True, opacity=0.14)
    s.path(wedge(0, flown), "none", 0, colour, True, opacity=0.5)
    robot()
    s.line(cx, floor, cx, floor - R - 14, "grey", 1.5, "6 4")
    for deg, kind in rays:
        x, y = at(deg, R + (10 if kind == "flown" else 0))
        tint, width, dash = STYLE[kind]
        s.line(cx, floor, x, y, tint or colour, width, dash)


def limits(theme: str) -> None:
    front, side = leans_flown()
    still = {(x["axis"], x["m/s"], x["stop"]): x["deg"] for x in json.loads((ROOT / "algorithm" / "catch-map.json").read_text(encoding="utf-8"))["still"]}
    stop, brake = defined("SF1_TILT_CD", "fw_defs.h") / 100, defined("SF1_BRAKE_CD", "fw_defs.h") / 100
    wide = defined("SF1_LIMIT_PITCH_CD", "fw_defs.h") / 100, defined("SF1_LIMIT_ROLL_CD", "fw_defs.h") / 100
    plan = defined("LEAN_PLAN", "control.c"), defined("LEAN_SIDE", "control.c")
    caught = still[("pitch", 0.0, wide[0])], still[("roll", 0.0, wide[1])], still[("roll", 0.5, wide[1])]
    s = Svg(theme, 1060, 616, "How far can it lean?", f"Two fans of angles, each drawn as large as it is. Front to back: flown {front:.1f} degrees, the robot's stop at {stop:.0f}, "
            f"physics up to {caught[0]:.0f}. Sideways: flown {side:.1f} degrees, planned {plan[1]:.0f}, physics {caught[1]:.0f} standing and {caught[2]:.1f} rolling.")
    s.text(34, 46, "How far can it lean?", 26, weight=600)
    s.text(34, 72, "Every angle is drawn as large as it is. Filled: flown. Shaded: not flown yet, and physics says it can be done.", 16, "soft")
    panels = (("Front to back", "pitch", front, 34, True,
               [(front, "flown", f"{front:.1f}°", "FLOWN on flight 12; it stood on"),
                (plan[0], "plan", f"{plan[0]:g}°", "planned by 3.7.0 in starts and stops"),
                (stop, "stop", f"{stop:.0f}°", f"its own stop ({brake:.0f}° while it brakes)"),
                (caught[0], "physics", f"{caught[0]:.0f}°", "let go still: a law can still catch it"),
                (wide[0], "limit", f"{wide[0]:.0f}°", "its stop in a limit run (flight 12)")]),
              ("Sideways", "roll", side, 560, False,
               [(side, "flown", f"{side:.1f}°", "FLOWN on flight 13, in a circle; it stood on"),
                (plan[1], "plan", f"{plan[1]:g}°", "planned by 3.7.0 into a curve"),
                (caught[1], "physics", f"{caught[1]:.0f}°", "let go still: the two wheels catch it"),
                (stop, "stop", f"{stop:.0f}°", "its own stop"),
                (caught[2], "physics", f"{caught[2]:.1f}°", "at 0.5 m/s, steering under the fall"),
                (wide[1], "limit", f"{wide[1]:.0f}°", "its stop in a limit run")]))
    for head, colour, flown, x0, from_side, rays in panels:
        cx, floor, R, k = x0 + (104 if from_side else 64), 524, 372, 1.15
        s.text(x0, 116, head, 21, weight=600)
        s.line(x0, floor, x0 + 250, floor, "soft", 1.5)
        put = leaning(cx, floor, k, flown)
        fan(s, cx, floor, R, [(deg, kind) for deg, kind, _, _ in rays], colour, max(deg for deg, kind, _, _ in rays if kind == "physics"),
            (lambda put=put: seen_from_side(s, put)) if from_side else (lambda put=put, k=k, flown=flown: seen_from_behind(s, put, k, flown)))
        s.text(cx + R * math.sin(math.radians(flown)) + 18, floor - R - 18, f"{flown:.1f}°", 30, colour, "middle", 600, halo=True)
        for i, (_, kind, number, words) in enumerate(sorted(rays, key=lambda ray: ray[0])):
            x, y = x0 + (236 if from_side else 204), (318 if from_side else 286) + 42 * i
            tint, width, dash = STYLE[kind]
            s.line(x, y - 5, x + 30, y - 5, tint or colour, width, dash)
            s.text(x + 40, y, number, 17, "ink", weight=600)
            s.text(x + 40, y + 18, words, 14, "soft")
    s.line(536, 100, 536, 540)
    s.lines(34, 562, ["Flown: the app's recordings of flights 12 and 13 (firmware 3.7.0 and 3.8.0): the largest leans from which it came upright again.",
                      "Physics: a linear program on the model fitted to flight 11, with the wheels' speed stops as bounds (algorithm/catch.py). A model is not the robot:",
                      "front to back it fell from 12 to 16° at speed, because the real motor tops out at 0.75 m/s and the model's at 0.9."], 14, step=1.3)
    s.save("limits", theme)


def catch(theme: str) -> None:
    m = json.loads((ROOT / "algorithm" / "catch-map.json").read_text(encoding="utf-8"))
    sets = json.loads((ROOT / "algorithm" / "live" / "catch-map.json").read_text(encoding="utf-8"))
    s = Svg(theme, 960, 664, "The catch map: from which shove can the robot still be caught?",
            "Two charts. The largest shove that any law can catch, by speed, front to back and sideways, and what set 8 of firmware 3.7.0 catches of it.")
    s.text(34, 44, "From which shove can it still be caught?", 22, weight=600)
    s.text(34, 70, "SIMULATED on the model fitted to flight 11. A shove lasts 0.1 s; its size is the tipping rate it leaves behind.", 16, "soft")
    key = ((34, "line", "the most ANY law can catch"), (300, "dot", "set 8 of 3.7.0: the fitted robot"), (576, "ring", "nine in ten of 16 robots, each 20 % off"), (34, "seven", "set 7 (3.6.0), the fitted robot"))
    for i, (x, kind, words) in enumerate(key):
        y = 100 if i < 3 else 124
        if kind == "line":
            s.line(x, y - 5, x + 28, y - 5, "ink", 3)
        else:
            s.circle(x + 14, y - 5, 6 if kind == "dot" else 5, {"dot": "ink", "ring": "ground", "seven": "grey"}[kind], "ink" if kind == "ring" else "ground", 1.8)
        s.text(x + 38, y, words, 15)
    cross = lambda x, y: s.add(f'<path d="M{x - 6:.1f} {y:.1f}h12M{x:.1f} {y - 6:.1f}v12" stroke="{s.c["ink"]}" stroke-width="2" stroke-linecap="round"/>')  # noqa: E731
    for i, (name, head, colour, lo, hi, top, xs, ys) in enumerate((("pitch", "Front to back: a shove forward", "pitch", -0.6, 0.6, 400.0, (-0.6, -0.3, 0, 0.3, 0.6), range(0, 401, 100)),
                                                                   ("roll", "Sideways", "roll", 0.0, 0.6, 240.0, (0, 0.2, 0.4, 0.6), range(0, 241, 60)))):
        x0, x1, y0, y1 = 96 + 474 * i, 96 + 474 * i + 340, 190, 500
        X, Y = (lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)), (lambda v: y1 - min(v, top) / top * (y1 - y0))  # noqa: B023
        s.text(x0 - 62, 158, head, 19, weight=600)
        axis(s, x0, x1, y0, y1, xs, ys, X, Y, "rolling at, m/s" + (" (minus: backwards, away from the shove)" if name == "pitch" else ""), "deg/s")
        if name == "pitch":
            physics = list(zip(m["speeds"], m["pitch"]["slow"]))
            s.path([(X(v), Y(q)) for v, q in zip(m["speeds"], m["pitch"]["quick"])], "grey", 1.8, dash="5 5")
            s.text(X(0.14), Y(380), "if the belt had no play", 14, "soft")
            s.path([(X(v), Y(q)) for v, q in physics], colour, 3.5)
            for v, q in zip(m["flown"]["speeds"], m["flown"]["pitch"]):
                cross(X(v), Y(q))
        else:
            physics = list(zip(m["roll"]["speeds"], m["roll"]["steer, left"]))
            s.path([(X(v), Y(q)) for v, q in zip(m["roll"]["speeds"], m["roll"]["wheels, left"])], "grey", 1.8, dash="5 5")
            s.text(X(0.6), Y(m["roll"]["wheels, left"][0]) + 20, "the two wheels alone", 14, "soft", "end")
            s.text(X(0.42), Y(196), "steering under the fall", 14, "soft", "end")
            s.path([(X(v), Y(q)) for v, q in physics], colour, 3.5)
            cross(X(0), Y(m["flown"]["roll"][0]))
        allowed = lambda v: float(np.interp(v, [a for a, _ in physics], [b for _, b in physics]))  # noqa: B023, E731
        shares = {"standing": [], "rolling": []}
        for which, fill, edge, r, value in (("7", "grey", "ground", 5, "limit"), ("8", "ground", "ink", 5, "nine"), ("8", "ink", "ground", 6, "limit")):
            for row in sets[which]:
                if row["axis"] != name or row["speed"] < 0:      # (rolling backwards it is the same robot the other way round: left out, for a picture that can be read)
                    continue
                v = row["speed"] * row["side"] if name == "pitch" else abs(row["speed"])
                s.circle(X(v), Y(row[value]), r, fill, edge, 1.8)
                if which == "8" and value == "limit":
                    shares["standing" if row["law"] == 0 else "rolling"].append(row[value] / allowed(v))
        s.text(x0 - 62, 578, f"Set 8 catches {100 * np.mean(shares['standing']):.0f} % of what any law can, standing,", 16, weight=600)
        s.text(x0 - 62, 600, f"and {100 * np.mean(shares['rolling']):.0f} % on average while it rolls.", 16, weight=600)
    s.line(486, 140, 486, 606)
    s.lines(34, 630, ["The line: linear programs on the model, with the firmware's stops as bounds. Crosses: the limit flown on the whole model, with the belt's play,",
                      "by a law that plans again every 10 ms. Points left of zero: the same shove with the robot rolling the other way."], 14)
    s.save("catch", theme)


def flight_flown() -> list[dict]:
    """Flight 11's runs while the motors were on, second by second: the least and the most of the speed (m/s) and of both leans (deg, from where it stood)."""
    import csv
    import gzip
    out = []
    for file in sorted((FLIGHT_11.parent / "runs").glob("*.csv.gz")):
        with gzip.open(file, "rt", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        a = np.array([[float(r[k] or 0) for k in ("t", "roll", "pitch", "yaw", "drive", "pwm_c", "pwm_a")] for r in rows])
        a = a[(a[:, 5] != 0) | (a[:, 6] != 0)]
        still = np.abs(a[:, 4]) < 2
        lean = np.column_stack([a[:, 2] - np.median(a[still, 2]), a[:, 1] - np.median(a[still, 1])])
        v = a[:, 4] * MPS_COUNT
        dt = float(np.median(np.diff(a[:, 0])))
        turned = np.abs((np.diff(a[:, 3]) + 180) % 360 - 180)
        whole = len(a) // round(1 / dt)
        cut = lambda x: x[:whole * round(1 / dt)].reshape(whole, -1)  # noqa: E731
        half = np.convolve(np.abs(v), np.ones(round(0.5 / dt)) / round(0.5 / dt), "valid")
        out.append({"s": len(a) * dt, "m": float(np.sum(np.abs(v)) * dt), "turns": float(turned[turned < 30].sum() / 360), "top": float(half.max()),
                    "v": (cut(v).min(1), cut(v).max(1)), "front": (cut(lean[:, 0]).min(1), cut(lean[:, 0]).max(1)), "side": (cut(lean[:, 1]).min(1), cut(lean[:, 1]).max(1))})
    return out


def flight11(theme: str) -> None:
    runs = flight_flown()
    total = sum(r["s"] for r in runs)
    s = Svg(theme, 1060, 470, "Flight 11: 43 minutes on one wheel", f"Three strips over {total / 60:.0f} minutes: the speed, the lean front to back and the lean sideways of every second the robot stood on its wheel.")
    s.text(34, 46, f"Flight 11: {total / 60:.0f} minutes on one wheel, no fall", 26, weight=600)
    s.text(34, 72, "FLOWN, 30 December 2026, firmware 3.6.0: every second its motors were on, seven recordings end to end.", 16, "soft")
    x0, x1 = 196, 1026
    X = lambda sec: x0 + sec / total * (x1 - x0)  # noqa: E731
    strips = (("v", "speed", "m/s", "ink", 0.7, (-0.5, 0, 0.5)), ("front", "lean, front to back", "degrees", "pitch", 14.0, (-10, 0, 10)), ("side", "lean, sideways", "degrees", "roll", 14.0, (-10, 0, 10)))
    for i, (key, name, unit, colour, most, marks) in enumerate(strips):
        mid, half = 150 + 104 * i, 44
        Y = lambda q: mid - max(-most, min(most, q)) / most * half  # noqa: B023, E731
        s.text(34, mid - 6, name, 15, weight=600)
        s.text(34, mid + 13, unit, 14, "soft")
        for q in marks:
            s.line(x0, Y(q), x1, Y(q), "edge", 1)
            s.text(x0 - 8, Y(q) + 5, f"{q:g}".replace("-", "−"), 13, "soft", "end")
        at = 0.0
        for r in runs:
            lo, hi = r[key]
            xs = [X(at + k + 0.5) for k in range(len(lo))]
            s.path([*[(x, Y(q)) for x, q in zip(xs, hi)], *[(x, Y(q)) for x, q in zip(xs[::-1], lo[::-1])]], colour, 0.6, colour, True)
            at += r["s"]
    at = 0.0
    for r in runs:
        s.line(X(at), 96, X(at), 410, "grey", 1, "3 4")
        at += r["s"]
    s.line(x1, 96, x1, 410, "grey", 1, "3 4")
    for minute in range(0, int(total / 60) + 1, 5):
        s.text(X(60 * minute), 428, f"{minute} min", 13, "soft", "middle")
    s.text(34, 456, f"{sum(r['m'] for r in runs):.0f} m rolled, {sum(r['turns'] for r in runs):.0f} full turns turned, top speed {max(r['top'] for r in runs):.2f} m/s (the mean of half a second). "
           "It touched a wall twice: where the second and the fifth recording end.", 15)
    s.save("flight11", theme)


PICTURES = {"axes": axes, "lean": lean, "blocks": blocks, "predicted": predicted, "cost": cost, "stability": stability, "limits": limits, "catch": catch, "flight11": flight11}

if __name__ == "__main__":
    for name in sys.argv[1:] or PICTURES:
        for theme in THEMES:
            PICTURES[name](theme)
        print(f"{name}: " + ", ".join(f"{(OUT / f'{name}-{t}.svg').stat().st_size / 1024:.0f} KB" for t in THEMES))
