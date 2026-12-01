#!/usr/bin/env python3
"""Compare identical left-eye pixels from the two calibrated MIX panel readbacks."""
import argparse
import gzip
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import subprocess

p = argparse.ArgumentParser()
p.add_argument("output", type=Path)
args = p.parse_args()
root = Path(__file__).resolve().parent
# Physical panel (column,row) centers for chart coordinates (800,266), (160,266), (800,390).
columns = [("中心文字", 1201, 953), ("边缘文字", 1169, 217), ("中心 1 px 线对", 1039, 953)]
rows = [("L3 双遍", "mix-two-pass"), ("L4 单遍", "mix-plane")]
font_path = subprocess.check_output(["fc-match", "-f", "%{file}", "Noto Sans CJK SC"], text=True)
font = ImageFont.truetype(font_path, 18)
figure = Image.new("RGB", (968, 330), "white")
draw = ImageDraw.Draw(figure)
for i, (title, cx, cy) in enumerate(columns):
    draw.text((108 + i*282, 10), title, font=font, fill="#101820")
for j, (title, file) in enumerate(rows):
    y = 45 + j*140
    draw.text((8, y+42), title, font=font, fill="#101820")
    image = Image.frombytes("RGBA", (1920, 3664), gzip.decompress((root/(file+".rgba.gz")).read_bytes()))
    for i, (_, cx, cy) in enumerate(columns):
        crop = image.crop((cx-30, cy-68, cx+30, cy+68)).transpose(Image.Transpose.ROTATE_90)
        crop = crop.resize((272, 120), Image.Resampling.NEAREST)
        figure.paste(crop.convert("RGB"), (108 + i*282, y))
figure.save(args.output)
