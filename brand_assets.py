"""NARAKA MIDI MASTER visual identity and Windows application icon."""
from __future__ import annotations
import os
import sys


def app_icon_path() -> str:
    """Resolve the bundled icon in source and PyInstaller one-file builds."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", "naraka.ico")


def create_app_icon(path: str | None = None) -> str:
    """Create a crisp multi-resolution ICO without requiring external art files."""
    from PIL import Image, ImageDraw
    target = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "naraka.ico")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    size = 256
    im = Image.new("RGBA", (size, size), (9, 19, 28, 255))
    px = im.load()
    for y in range(size):
        t = y / (size - 1)
        color = (int(10 - 2*t), int(27 + 25*t), int(39 + 25*t), 255)
        for x in range(size):
            px[x, y] = color
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((9, 9, 247, 247), radius=54, outline=(48, 211, 190, 255), width=7)
    d.rounded_rectangle((27, 27, 229, 229), radius=42, fill=(14, 47, 59, 210), outline=(39, 117, 124, 255), width=3)
    d.rounded_rectangle((48, 154, 208, 205), radius=9, fill=(224, 241, 241, 255))
    for x in (80, 112, 144, 176):
        d.line((x, 155, x, 204), fill=(31, 65, 75, 255), width=3)
    for x in (72, 104, 168, 200):
        d.rounded_rectangle((x-8, 153, x+8, 181), radius=3, fill=(11, 27, 39, 255))
    d.line((54, 122, 78, 87, 103, 126, 130, 72, 157, 113, 184, 91, 202, 119),
           fill=(120, 250, 225, 255), width=10, joint="curve")
    d.ellipse((183, 58, 213, 88), fill=(231, 186, 101, 255))
    d.ellipse((191, 66, 205, 80), fill=(14, 47, 59, 255))
    im.save(target, format="ICO", sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    return target


if __name__ == "__main__":
    print(create_app_icon())
