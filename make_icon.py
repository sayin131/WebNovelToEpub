#!/usr/bin/env python3
"""Draws the app icon (an open book) and saves it as PNG, ICO (Windows) and ICNS (macOS).
Needs Pillow. Used by build_app.py, or run it yourself:  python make_icon.py [output_folder]"""
import os
import sys

from PIL import Image, ImageDraw


def draw_icon(size=1024):
    s = size
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pad = s * 0.06
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=s * 0.22, fill=(31, 58, 108, 255))

    cx, top, bottom, w = s / 2, s * 0.27, s * 0.73, s * 0.35
    gap, dip = s * 0.012, s * 0.035
    left = [(cx - w, top + dip), (cx - gap, top), (cx - gap, bottom), (cx - w, bottom + dip)]
    right = [(cx + w, top + dip), (cx + gap, top), (cx + gap, bottom), (cx + w, bottom + dip)]
    shadow = s * 0.012
    for page in (left, right):                                     # soft shadow under the pages
        d.polygon([(x, y + shadow * 2) for x, y in page], fill=(15, 30, 60, 255))
    d.polygon(left, fill=(246, 246, 243, 255))
    d.polygon(right, fill=(236, 236, 232, 255))

    # lines of "text" on both pages
    for i in range(5):
        y = top + s * 0.075 + i * s * 0.075
        inset = s * 0.055
        wl = (s * 0.5 - gap - inset) - (cx - w + inset)
        d.line([(cx - w + inset, y + dip * 0.6), (cx - w + inset + wl * (0.95 if i != 4 else 0.55), y + dip * 0.15)],
               fill=(150, 160, 180, 255), width=max(2, int(s * 0.013)))
        d.line([(cx + gap + inset, y + dip * 0.15), (cx + gap + inset + wl * (0.95 if i != 4 else 0.7), y + dip * 0.6)],
               fill=(160, 168, 186, 255), width=max(2, int(s * 0.013)))

    # bookmark ribbon
    rx = cx + w * 0.55
    d.polygon([(rx, top + dip * 0.4), (rx + s * 0.07, top + dip * 0.5), (rx + s * 0.07, top + s * 0.19),
               (rx + s * 0.035, top + s * 0.15), (rx, top + s * 0.19)], fill=(214, 64, 64, 255))
    return im


def generate(out_dir):
    """Writes icon.png / icon.ico / icon.icns into out_dir and returns their paths."""
    os.makedirs(out_dir, exist_ok=True)
    big = draw_icon(1024)
    paths = {"png": os.path.join(out_dir, "icon.png"), "ico": os.path.join(out_dir, "icon.ico"),
             "icns": os.path.join(out_dir, "icon.icns")}
    big.save(paths["png"])
    big.save(paths["ico"], sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    big.save(paths["icns"], format="ICNS")
    return paths


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "icons")
    for kind, p in generate(out).items():
        print(f"{kind}: {p}")
