"""Finishes what build_robot.py rendered: one animated picture from the turntable's frames, the demo page's preview, and no metadata in any picture.

    python model/finish_pictures.py

Needs Pillow. The turntable's frames are not committed; the animation is.
Blender writes the date, the render time and its settings into each PNG; they are removed here, the pixels stay as they are.
"""

import glob
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SECONDS_A_TURN = 6


def turntable():
    paths = sorted(glob.glob(os.path.join(HERE, "renders", "turntable", "frame-*.png")))
    if not paths:
        print("No turntable frames: run build_robot.py with --what turntable for a new animation.")
        return
    frames = [Image.open(path).convert("RGB") for path in paths]
    out = os.path.join(HERE, "renders", "robot-turntable.webp")
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=round(1000 * SECONDS_A_TURN / len(frames)), loop=0, quality=88, method=6, kmin=1, kmax=1)  # every frame whole: no smearing between frames
    print(f"{len(frames)} frames, {os.path.getsize(out) // 1024} KB: {os.path.relpath(out, HERE)}")


def preview():
    path = os.path.join(HERE, "renders", "preview.png")
    if os.path.exists(path):
        with Image.open(path) as picture:
            picture.convert("RGB").save(os.path.join(HERE, "..", "web", "site", "preview.jpg"), quality=88, optimize=True)
        os.remove(path)
        print("web/site/preview.jpg")


def without_metadata():
    paths = glob.glob(os.path.join(HERE, "renders", "*.png")) + glob.glob(os.path.join(HERE, "export", "app", "*.png"))
    for path in sorted(paths):
        with Image.open(path) as picture:
            picture.load()
            if not set(picture.info) - {"dpi", "gamma", "srgb"}:
                continue
            clean = Image.frombytes(picture.mode, picture.size, picture.tobytes())
        clean.save(path, optimize=True)
        print("cleaned", os.path.relpath(path, HERE))


if __name__ == "__main__":
    turntable()
    preview()
    without_metadata()
