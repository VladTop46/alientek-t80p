#!/usr/bin/env python3
"""Regenerate the subset from a user-supplied GNU Unifont OTF (requires Pillow)."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("font", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
font = ImageFont.truetype(str(args.font), 16)
upper = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
out = bytearray()
for char in upper + upper.lower():
    im = Image.new("1", (8, 16))
    ImageDraw.Draw(im).text((0, 0), char, font=font, fill=1)
    out.extend(sum((1 << (7-x)) if im.getpixel((x, y)) else 0
                   for x in range(8)) for y in range(16))
with args.output.open("xb") as f:
    f.write(out)
print(f"{len(out)} bytes written to {args.output}")
