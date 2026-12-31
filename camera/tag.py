# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Makes the tag to print: one A4 page, the AprilTag (family 25h9, number 0) with its white margin, an arrow for the robot's front and a bar of 100 mm.

    python camera/tag.py [--mm 120] [--out camera/print]

Writes `tag-25h9-0-<mm>mm.svg` and `.pdf`, both drawn in millimetres: print at 100 % ("actual size"), and the bar is 100 mm long. The tag goes flat on the
robot's top, the arrow towards the robot's front. The tag family is from the AprilTag project (BSD-2-Clause); its pattern is taken from OpenCV's table.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
import truth  # noqa: E402

A4 = (210.0, 297.0)


def cells() -> list[list[bool]]:
    """The black square cell by cell (True: black), upper row first."""
    img = cv2.aruco.generateImageMarker(truth.dictionary(), truth.NUMBER, truth.CELLS)
    return [[bool(img[r, c] < 128) for c in range(truth.CELLS)] for r in range(truth.CELLS)]


def layout(mm: float) -> dict:
    cell = mm / truth.CELLS
    x0, y0 = (A4[0] - mm) / 2.0, 70.0
    return {"cell": cell, "x0": x0, "y0": y0, "bar": ((A4[0] - 100.0) / 2.0, y0 + mm + cell + 22.0)}


def svg(mm: float) -> str:
    L = layout(mm)
    cell, x0, y0 = L["cell"], L["x0"], L["y0"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{A4[0]}mm" height="{A4[1]}mm" viewBox="0 0 {A4[0]} {A4[1]}">',
           f'<rect width="{A4[0]}" height="{A4[1]}" fill="#fff"/>',
           f'<rect x="{x0 - cell:.3f}" y="{y0 - cell:.3f}" width="{mm + 2 * cell:.3f}" height="{mm + 2 * cell:.3f}" fill="#fff" stroke="#bbb" stroke-width="0.2" stroke-dasharray="2 2"/>']
    for r, row in enumerate(cells()):
        for c, black in enumerate(row):
            if black:
                out.append(f'<rect x="{x0 + c * cell:.3f}" y="{y0 + r * cell:.3f}" width="{cell + 0.02:.3f}" height="{cell + 0.02:.3f}" fill="#000"/>')
    mid = A4[0] / 2.0
    out += [f'<path d="M {mid} {y0 - cell - 26} l -9 14 h 6 v 8 h 6 v -8 h 6 z" fill="#000"/>',
            f'<text x="{mid}" y="{y0 - cell - 30}" font-family="Arial, sans-serif" font-size="7" text-anchor="middle">THE ROBOT\'S FRONT</text>',
            f'<rect x="{L["bar"][0]}" y="{L["bar"][1]}" width="100" height="3" fill="#000"/>',
            f'<text x="{mid}" y="{L["bar"][1] + 10}" font-family="Arial, sans-serif" font-size="4.5" text-anchor="middle">'
            f'Print at 100 %: this bar is 100 mm, the black square {mm:g} mm. Cut along the dashed line; keep the white margin.</text>',
            f'<text x="{mid}" y="{L["bar"][1] + 17}" font-family="Arial, sans-serif" font-size="3.5" text-anchor="middle" fill="#555">'
            f'AprilTag 25h9, number 0 (AprilTag: BSD-2-Clause). Dual-Reaction-Wheel Unicycle Robot, camera tool.</text>',
            "</svg>"]
    return "\n".join(out) + "\n"


def pdf(mm: float, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.patches import Polygon, Rectangle
    L = layout(mm)
    cell, x0, y0 = L["cell"], L["x0"], L["y0"]
    fig = plt.figure(figsize=(A4[0] / 25.4, A4[1] / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, A4[0])
    ax.set_ylim(A4[1], 0)                                  # millimetres, from the top as in the SVG
    ax.axis("off")
    ax.add_patch(Rectangle((x0 - cell, y0 - cell), mm + 2 * cell, mm + 2 * cell, fill=False, edgecolor="#bbbbbb", linewidth=0.4, linestyle=(0, (4, 4))))
    for r, row in enumerate(cells()):
        for c, black in enumerate(row):
            if black:
                ax.add_patch(Rectangle((x0 + c * cell, y0 + r * cell), cell, cell, facecolor="black", edgecolor="black", linewidth=0.1))
    mid, top = A4[0] / 2.0, y0 - cell - 26
    ax.add_patch(Polygon([(mid, top), (mid - 9, top + 14), (mid - 3, top + 14), (mid - 3, top + 22), (mid + 3, top + 22), (mid + 3, top + 14), (mid + 9, top + 14)], facecolor="black"))
    ax.text(mid, top - 4, "THE ROBOT'S FRONT", ha="center", va="bottom", fontsize=16)
    ax.add_patch(Rectangle(L["bar"], 100, 3, facecolor="black"))
    ax.text(mid, L["bar"][1] + 10, f"Print at 100 %: this bar is 100 mm, the black square {mm:g} mm. Cut along the dashed line; keep the white margin.", ha="center", fontsize=9)
    ax.text(mid, L["bar"][1] + 17, "AprilTag 25h9, number 0 (AprilTag: BSD-2-Clause). Dual-Reaction-Wheel Unicycle Robot, camera tool.", ha="center", fontsize=7, color="#555555")
    fig.savefig(path, format="pdf", metadata={"Creator": "camera/tag.py", "Author": "ED", "Title": "AprilTag 25h9 number 0", "CreationDate": None, "ModDate": None, "Producer": None})
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mm", type=float, default=120.0, help="the black square's edge")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "print"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    name = f"tag-25h9-0-{args.mm:g}mm"
    (out / f"{name}.svg").write_text(svg(args.mm), encoding="utf-8", newline="\n")
    pdf(args.mm, out / f"{name}.pdf")
    print(f"wrote {name}.svg and {name}.pdf")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
