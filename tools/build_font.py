#!/usr/bin/env python3
"""Build-time font atlas for news-image-20261128 v4 (format NI28V4).

Rasterizes Liberation Serif/Sans glyphs with PIL into fonts.bin.
Run once:  python3 tools/build_font.py
Writes:    fonts.bin  (next to this script's parent dir)

Format NI28V4 (all integers little-endian):
  magic      6 bytes  b"NI28V4"
  u32        number of glyph records
  per record:
    u8   font id   (0 Serif, 1 SerifBold, 2 SerifItalic, 3 Sans, 4 SansBold)
    u8   pixel size
    u32  codepoint
    i8   bearing x (pixels left of origin)
    i8   bearing y (pixels above baseline)
    u8   width, u8 height, u8 advance
    bitmap: ceil(width/8)*height bytes, 1 bit per pixel, MSB first
Only the glyphs the entry actually uses are stored (ASCII + Latin-1
supplement + a few punctuation marks), so the file stays small.
This file is build-time tooling only; the graded program (main.py)
reads fonts.bin with the Python standard library.
"""
import os
import struct
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "fonts.bin")

FONT_DIR = "/usr/share/fonts/truetype/liberation"
# font id -> (file, sizes rasterized)
FONTS = {
    0: ("LiberationSerif-Regular.ttf", [64, 30, 26, 20, 17, 15, 13]),
    1: ("LiberationSerif-Bold.ttf", [64, 30, 26, 20, 17, 15]),
    2: ("LiberationSerif-Italic.ttf", [17, 15, 14]),
    3: ("LiberationSans-Regular.ttf", [13, 12, 11, 10, 9, 8]),
    4: ("LiberationSans-Bold.ttf", [13, 12, 11, 10, 9, 8]),
}

# Printable ASCII + Latin-1 supplement + typographic punctuation used.
CHARS = list(range(0x20, 0x7F)) + list(range(0xA0, 0x100)) + [
    0x2013,  # en dash
    0x2014,  # em dash
    0x2018,  # left single quote
    0x2019,  # right single quote
    0x201C,  # left double quote
    0x201D,  # right double quote
    0x2022,  # bullet
    0x2026,  # ellipsis
    0x2248,  # almost equal
    0x00B7,  # middle dot (already in Latin-1, harmless duplicate)
]


def rasterize(font_path, size, codepoint):
    """Return (bx, by, w, h, advance, bitmap_bytes) for one glyph."""
    font = ImageFont.truetype(font_path, size)
    ch = chr(codepoint)
    # Advance from the font's own length measurement.
    advance = font.getlength(ch)
    # Bounding box of the drawn glyph.
    img = Image.new("L", (size * 2 + 8, size * 2 + 8), 0)
    draw = ImageDraw.Draw(img)
    draw.text((4, 4), ch, font=font, fill=255)
    bbox = img.getbbox()
    if bbox is None:
        return (0, 0, 0, 0, int(round(advance)), b"")
    x0, y0, x1, y1 = bbox
    w, h = x1 - x0, y1 - y0
    # Bearing: glyph's left edge relative to origin (origin at 4,4 in img).
    bx = x0 - 4
    # Bearing y: distance from baseline to glyph top. Baseline sits at
    # 4 + font.getmetrics()[0] (ascent) in the temp image.
    ascent, _descent = font.getmetrics()
    baseline = 4 + ascent
    by = baseline - y0
    # Pack bits, MSB first, row-major.
    row_bytes = (w + 7) // 8
    bits = bytearray(row_bytes * h)
    px = img.load()
    for yy in range(h):
        for xx in range(w):
            if px[x0 + xx, y0 + yy] >= 128:
                bits[yy * row_bytes + xx // 8] |= 0x80 >> (xx % 8)
    return (bx, by, w, h, int(round(advance)), bytes(bits))


def main():
    records = []
    for fid, (fname, sizes) in sorted(FONTS.items()):
        path = os.path.join(FONT_DIR, fname)
        for size in sizes:
            for cp in CHARS:
                try:
                    bx, by, w, h, adv, bits = rasterize(path, size, cp)
                except Exception as exc:  # missing glyph in this face
                    print(f"skip U+{cp:04X} in {fname}: {exc}", file=sys.stderr)
                    continue
                if w > 255 or h > 255 or adv > 255:
                    raise SystemExit(f"glyph too big: U+{cp:04X} {fname} {size}")
                records.append((fid, size, cp, bx, by, w, h, adv, bits))
    with open(OUT, "wb") as fh:
        fh.write(b"NI28V4")
        fh.write(struct.pack("<I", len(records)))
        for fid, size, cp, bx, by, w, h, adv, bits in records:
            fh.write(struct.pack("<BBIb bBBB", fid, size, cp, bx, by, w, h, adv))
            fh.write(bits)
    print(f"wrote {OUT}: {len(records)} glyphs, {os.path.getsize(OUT)} bytes")


if __name__ == "__main__":
    main()
