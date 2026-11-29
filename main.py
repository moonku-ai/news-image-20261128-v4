#!/usr/bin/env python3
"""news-image-20261128 v4 · "THE WORLD IN ONE DAY", Saturday 28 November 2026.

Pure Python standard library. Reads fonts.bin (built by tools/build_font.py,
format NI28V4) and draws one 1024x1024 broadsheet front page to
/output/entry.png (falls back to out/entry.png when /output is absent).

Design: oxblood broadsheet · burgundy #5E1F27 on warm paper, serif display
+ sans labels, 1 hero + 12 cards in 3 columns + 24 briefs + world map +
DATE CHECK. All 37 stories verified against Saturday 28 November 2026
reporting (see news-image-20261128-v4-progress.md).
"""
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (248, 243, 231)
CARD = (255, 253, 246)
INK = (34, 29, 24)
MUTED = (110, 98, 87)
BURG = (94, 31, 39)
BURG_DK = (74, 22, 29)
GOLD = (169, 123, 30)
GOLD_LT = (243, 234, 211)
RED = (169, 50, 38)
LINE = (216, 205, 180)
GREEN = (46, 107, 79)
BLUE = (47, 93, 138)
SLATE = (91, 107, 115)
SKY = (214, 226, 224)
SKY_DK = (178, 196, 198)
SEA = (203, 216, 210)
LAND = (232, 222, 196)
WHITE = (255, 255, 255)

# ---------------------------------------------------------------- PNG out
def write_png(path, rgb, w, h):
    """Write an RGB buffer (bytes, 3*w*h) as a PNG with Sub filtering."""
    raw = bytearray()
    stride = w * 3
    prev = bytearray(stride)
    for y in range(h):
        row = rgb[y * stride:(y + 1) * stride]
        sub = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            sub[i] = (row[i] - left) & 0xFF
        raw.append(1)
        raw.extend(sub)
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)
        for i in range(w * h):
            self.buf[3 * i] = bg[0]
            self.buf[3 * i + 1] = bg[1]
            self.buf[3 * i + 2] = bg[2]
        self.clip = (0, 0, w, h)

    def set_clip(self, x, y, w, h):
        x = max(0, x); y = max(0, y)
        self.clip = (x, y, min(self.w, x + w), min(self.h, y + h))

    def clear_clip(self):
        self.clip = (0, 0, self.w, self.h)

    def _in(self, x, y):
        cx, cy, cx2, cy2 = self.clip
        return cx <= x < cx2 and cy <= y < cy2

    def dot(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h and self._in(x, y):
            i = (y * self.w + x) * 3
            self.buf[i] = c[0]; self.buf[i + 1] = c[1]; self.buf[i + 2] = c[2]

    def rect(self, x, y, w, h, c):
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.w), min(y + h, self.h)
        cx, cy, cx2, cy2 = self.clip
        x0 = max(x0, cx); y0 = max(y0, cy)
        x1 = min(x1, cx2); y1 = min(y1, cy2)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.buf[i] = c[0]; self.buf[i + 1] = c[1]; self.buf[i + 2] = c[2]

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            self.dot(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy; x0 += sx
            if e2 < dx:
                err += dx; y0 += sy

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill:
                    if d <= r * r:
                        self.dot(xx, yy, c)
                else:
                    if r * r - r <= d <= r * r + r:
                        self.dot(xx, yy, c)

    def poly(self, pts, c):
        """Scanline-fill a polygon given as [(x, y), ...]."""
        if not pts:
            return
        pts = [(int(px), int(py)) for px, py in pts]
        ys = [p[1] for p in pts]
        for y in range(max(min(ys), 0), min(max(ys), self.h - 1) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(int(x0 + (y - y0) * (x1 - x0) / (y1 - y0)))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                for x in range(xs[j], xs[j + 1] + 1):
                    self.dot(x, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            for xx in range(cx - rx, cx + rx + 1):
                if ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1.0:
                    self.dot(xx, yy, c)

# ---------------------------------------------------------------- font atlas
F_SERIF, F_SERIF_B, F_SERIF_I, F_SANS, F_SANS_B = 0, 1, 2, 3, 4


class Atlas:
    def __init__(self, path):
        with open(path, "rb") as fh:
            data = fh.read()
        if data[:6] != b"NI28V4":
            raise ValueError("bad atlas magic")
        (n,) = struct.unpack_from("<I", data, 6)
        off = 10
        self.glyphs = {}
        for _ in range(n):
            fid, size, cp, bx, by, w, h, adv = struct.unpack_from(
                "<BBIb bBBB".replace(" ", ""), data, off)
            off += 11
            rowb = (w + 7) // 8
            bits = data[off:off + rowb * h]
            off += rowb * h
            self.glyphs[(fid, size, cp)] = (bx, by, w, h, adv, bits)

    def get(self, fid, size, ch):
        g = self.glyphs.get((fid, size, ord(ch)))
        if g is None:
            g = self.glyphs.get((fid, size, 0x3F))  # '?'
        return g

    def width(self, fid, size, text, tracking=0):
        total = 0
        for ch in text:
            g = self.get(fid, size, ch)
            total += g[4] + tracking
        return total - tracking if text else 0


ATLAS = None


def load_atlas():
    global ATLAS
    here = os.path.dirname(os.path.abspath(__file__))
    ATLAS = Atlas(os.path.join(here, "fonts.bin"))
    return ATLAS


def draw_text(cv, x, y, text, fid, size, color, tracking=0):
    """Draw text with its baseline at y. Returns width drawn."""
    cx = x
    for ch in text:
        g = ATLAS.get(fid, size, ch)
        if g is None:
            continue
        bx, by, w, h, adv, bits = g
        rowb = (w + 7) // 8
        for yy in range(h):
            for xx in range(w):
                if bits[yy * rowb + xx // 8] & (0x80 >> (xx % 8)):
                    cv.dot(cx + bx + xx, y - by + yy, color)
        cx += adv + tracking
    return cx - x - (tracking if text else 0)


def wrap_text(text, fid, size, maxw, tracking=0):
    """Greedy word wrap. Returns list of lines (each fits maxw).
    An explicit newline in the text forces a line break."""
    out = []
    for part in text.split("\n"):
        out.extend(_wrap_one(part, fid, size, maxw, tracking))
    return out


def _wrap_one(text, fid, size, maxw, tracking=0):
    words = text.split(" ")
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if ATLAS.width(fid, size, trial, tracking) <= maxw:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            # A single word too long: hard-break it.
            while ATLAS.width(fid, size, word, tracking) > maxw and len(word) > 1:
                cut = len(word)
                while cut > 1 and ATLAS.width(fid, size, word[:cut], tracking) > maxw:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- data
# tag: OFFICIAL = an authority's word; CONFIRMED = 2+ outlets;
#      REPORTED = witnesses or one outlet; CLAIM = one side, unverified
HERO = {
    "n": 1, "tag": "CONFIRMED", "region": "TAIPEI · EAST ASIA",
    "kicker": "LOCAL VOTE",
    "headline": "KMT keeps Taipei and 11 posts;\nDPP doubles to 10",
    "body": ("Chiang Wan-an is re-elected Taipei mayor with 53.7%; the DPP "
             "takes Taichung from the KMT. Voters also back restarting a "
             "nuclear plant: 7.43m yes to 4.56m no."),
    "source": "08:00 UTC · Focus Taiwan/CNA · AP · Reuters",
    "results": [("KMT 11", 11, BLUE), ("Indep. 1", 1, SLATE),
                ("DPP 10", 10, GREEN)],
    "results_note": "of 22 mayoralties · unofficial count",
}

# n, tag, region, place, headline, body, source, scene
CARDS = [
    (2, "CONFIRMED", "SOUTH ASIA · Asadabad, Kunar",
     "Blast beside an Afghan school kills 10",
     "A mining-explosives depot blows up beside a middle school; 110 hurt, "
     "most of them children.",
     "05:00 UTC approx. · AP · CNN · Reuters", "school"),
    (3, "CLAIM", "EUROPE · Moscow",
     "Russia says it downed 1,246 Ukrainian drones",
     "1,246 overnight, defence ministry says. Unverified: 400+ aimed at "
     "Moscow. Kyiv says Russia launched 162; it downed 141.",
     "05:00 UTC approx. · Reuters · Globe and Mail", "drones"),
    (4, "CONFIRMED", "OCEANIA · Melbourne",
     "Victoria's Coalition ends 12 years of Labor rule",
     "Landslide win makes Jess Wilson, 36, the first elected female premier. "
     "Premier Ben Carroll loses his own seat.",
     "09:30 UTC concession · ABC · AAP", "parliament"),
    (5, "CONFIRMED", "EUROPE · Crete, Greece",
     "About 1,000 migrants reach Crete in one day",
     "The coast guard brings about 1,000 people ashore in a dozen rescues; "
     "2 dead, 41 rescued off Gavdos islet.",
     "Sat · Reuters · AP", "boats"),
    (6, "REPORTED", "SE ASIA · Moe Bye",
     "Myanmar wedding airstrike kills 21",
     "A military strike hits a wedding venue; 21 dead, among them 5 "
     "children, and 40+ hurt, witnesses told AFP.",
     "12:00 UTC approx. · AFP · Al Jazeera", "wedding"),
    (7, "CONFIRMED", "MIDDLE EAST · Jerusalem",
     "Netanyahu offers rival Eisenkot first turn as PM",
     "A rotation deal: Eisenkot leads first, Netanyahu serves as alternate. "
     "Eisenkot holds the mandate to 6 Dec.",
     "18:00 UTC approx. · Reuters · CNN", "podium"),
    (8, "OFFICIAL", "NORTH AMERICA · Los Angeles",
     "M5.0 quake shakes Los Angeles; no injuries",
     "Strongest there in 12 years, USGS says. Off Manhattan Beach; 40+ "
     "aftershocks, the biggest M4.5.",
     "17:30 UTC · USGS · AP", "quake"),
    (9, "CONFIRMED", "NORTH AMERICA · New York",
     "Macy's 100th parade marches, 2 days late",
     "A first in 100 years: postponed by Thursday's storm, the parade steps "
     "off at 8:30am ET.",
     "13:30 UTC · AP · CNN", "parade"),
    (10, "OFFICIAL", "S. ATLANTIC · Falklands",
     "Sea court: Argentina cannot halt Falklands oil",
     "Tribunal rules 18-3 it has no say over sovereignty; Sea Lion drilling "
     "starts in March 2027.",
     "Sat · CNN · BBC", "rig"),
    (11, "OFFICIAL", "LATIN AMERICA · Montevideo",
     "Palmeiras 1-0 Estudiantes, win Libertadores",
     "4th title: Ramon Sosa header, minute 52. Final in Montevideo ends 1-0.",
     "20:00 UTC kick-off · FIFA · Reuters", "stadium"),
    (12, "OFFICIAL", "AFRICA · Eastern Cape",
     "South Africa buries Phumzile Mlambo-Ngcuka",
     "The first woman deputy president, 71, is laid to rest at a state "
     "funeral in eXesi; Ramaphosa gives the eulogy.",
     "08:00 UTC approx. · SAnews · Presidency", "wreath"),
    (13, "OFFICIAL", "N. AMERICA · BUSINESS",
     "Black Friday online spend hits record $13.1bn",
     "Adobe counts US online takings up 11.1% on last year, beating its "
     "$12.9bn forecast; electronics and toys lead.",
     "Sat · Reuters · Adobe Analytics", "shopping"),
]

# n, text, source
BRIEFS = [
    (14, "Kamchatka · Deep M6.7 quake, no damage", "USGS"),
    (15, "Albania · Student protest turns violent; 30+ hurt", "AP"),
    (16, "Kyiv · Russian drones kill 1, hurt 5", "UNN"),
    (17, "Bryansk · Russia says drone hit bus; 9 hurt", "Reuters"),
    (18, "Saudi Arabia · Says Houthi missile downed", "Reuters"),
    (19, "West Bank · Settler attacks wound 6", "Anadolu"),
    (20, "Paris · 8 nations urge a Palestinian vote", "France 24"),
    (21, "New Delhi · WHO urges measles action", "WHO"),
    (22, "Virginia · 51 measles cases since October", "Free Press"),
    (23, "Peru, Ecuador · El Niño rains bring floods", "AP"),
    (24, "Honduras · Bus crash kills at least 8", "La Prensa"),
    (25, "DR Congo · Families flee army–M23 clashes", "SABC"),
    (26, "Tokyo · Malinin wins NHK Trophy skating", "AP"),
    (27, "London · All Blacks beat England 26-8", "NZ Herald"),
    (28, "Bologna · Davis Cup semi: Spain beat GB 2-0", "LTA"),
    (29, "Christchurch · India 116/6 after NZ 356", "Cricinfo"),
    (30, "Kampala · Uganda starts Africa's first mRNA Ebola trial", "Reuters"),
    (31, "Mexico City · UN rapporteur Albanese lands after Costa Rica bars entry", "Reuters"),
    (32, "Donghae · South Korea breaks ground on Asia's largest AI data centre", "Yonhap"),
    (33, "California · OpenAI countersues Apple over trade secrets", "TechCrunch"),
    (34, "Bangkok · Thailand to ban mining-chemical exports to Myanmar", "Reuters"),
    (35, "Caracas · Venezuela to repeal opposition-ban law", "Al Jazeera"),
    (36, "Magway · Myanmar school strike kills 30, reported Saturday", "Reuters"),
    (37, "Shenzhou · China's space station crews hand over", "Xinhua"),
]

NUMBERS = [
    ("10", "dead in the Kunar school blast"),
    ("1,246", "drones Russia says it downed"),
    ("$13.1bn", "Black Friday online spend, a record"),
]

TIMELINE = [
    ("01:25", "Houthi missile downed"),
    ("05:00", "Kunar blast"),
    ("08:00", "Taiwan polls close"),
    ("09:30", "Victoria concession"),
    ("13:30", "Macy's parade"),
    ("17:30", "LA quake"),
    ("20:00", "Libertadores kick-off"),
]

DATE_CHECK = (
    "Other days' news, left out: German budget (Fri 27) · Kenya cult verdict "
    "(Fri 27) · MSF Gaza strike (Fri 27) · Peru helicopter crash (Thu 26) · "
    "UK energy bills +26% (Wed 25) · EU budget summit fails (Thu 26) · "
    "Nvidia server halt (Thu 26) · Argentina central-bank ban (Thu 26) · "
    "Zelensky BBC interview (Fri 27) · COP31 collapse (Sun 22) · Hanoi "
    "hot-pot blast (Tue 24) · Solomon Islands–Australia treaty (Wed 25). "
    "NOT YET: Spain votes (Sun 29) · Davis Cup final (Sun 29) · Qatar GP "
    "(Sun 29)."
)

SOURCES_LINE = ("SOURCES: Reuters · AP · AFP · BBC · CNA/CEC · ABC/AAP · USGS · "
                "Xinhua · SAnews · ITLOS · FIFA · F1 · Cricinfo · TechCrunch · Yonhap")

# map pins: (n, lon, lat) · picture numbers
PINS = [
    (1, 121, 25), (2, 71, 35), (3, 37.6, 55.8), (4, 145, -37.8),
    (5, 24, 35.3), (6, 97.1, 19.8), (7, 35.2, 31.8), (8, -118.4, 34),
    (9, -74, 40.7), (10, -58, -51.7), (11, -56.2, -34.9), (12, 27, -33),
]


# ---------------------------------------------------------------- scenes
# Every scene draws a small recognisable picture inside (x, y, w, h).
# Callers set the clip rect first, so nothing can bleed into a neighbour.

def _sky(cv, x, y, w, h, top, bottom):
    cv.rect(x, y, w, max(1, h // 2), top)
    cv.rect(x, y + h // 2, w, h - h // 2, bottom)


def _mountains(cv, x, y, w, h, c):
    cv.poly([(x, y + h), (x + w * 0.25, y + h * 0.25),
             (x + w * 0.5, y + h), (x + w * 0.7, y + h * 0.4),
             (x + w, y + h)], c)


def _tower101(cv, x, y, w, h, c):
    # Stepped Taipei 101 silhouette, centred in the box.
    cx = x + w // 2
    base = y + h
    step_w, step_h = w * 0.34, h * 0.13
    for i in range(5):
        sw = step_w * (1 - i * 0.14)
        sy = base - step_h * (i + 1)
        cv.rect(int(cx - sw / 2), int(sy), int(sw), int(step_h), c)
    cv.rect(int(cx - w * 0.02), int(base - h * 0.78), int(w * 0.04),
            int(h * 0.13), c)  # spire
    cv.rect(int(cx - w * 0.20), int(base - h * 0.08), int(w * 0.40),
            int(h * 0.08), c)  # podium


def _ballot_box(cv, x, y, w, h):
    cv.rect(x, y + h // 4, w, h * 3 // 4, CARD)
    cv.rect(x, y + h // 4, w, 2, BURG)
    cv.line(x + w // 4, y + h // 2, x + w // 2, y + h * 3 // 4, RED)
    cv.line(x + w // 2, y + h * 3 // 4, x + w * 3 // 4, y + h // 3, RED)


def scene_taipei(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (222, 232, 228), (238, 232, 210))
    cv.circle(x + int(w * 0.82), y + int(h * 0.20), max(4, h // 8), GOLD)
    _mountains(cv, x, y + h // 2, w, h // 2, (168, 182, 160))
    _tower101(cv, x + int(w * 0.08), y + int(h * 0.05), int(w * 0.55),
              int(h * 0.95), (70, 84, 92))
    _ballot_box(cv, x + int(w * 0.68), y + int(h * 0.55), int(w * 0.24),
                int(h * 0.38))


def scene_school(cv, x, y, w, h):
    _sky(cv, x, y, w, h, SKY, (240, 234, 214))
    cv.rect(x + int(w * 0.10), y + int(h * 0.38), int(w * 0.55),
            int(h * 0.55), (168, 148, 118))
    cv.poly([(x + int(w * 0.06), y + int(h * 0.38)),
             (x + int(w * 0.38), y + int(h * 0.14)),
             (x + int(w * 0.70), y + int(h * 0.38))], BURG)
    cv.rect(x + int(w * 0.32), y + int(h * 0.62), int(w * 0.10),
            int(h * 0.28), (90, 70, 60))
    for i in range(3):
        cv.rect(x + int(w * (0.16 + i * 0.18)), y + int(h * 0.52),
                int(w * 0.07), int(h * 0.14), (240, 238, 230))
    # explosion burst above the roof, right side
    bx, by = x + int(w * 0.78), y + int(h * 0.30)
    for ang in range(0, 360, 30):
        import math
        r1, r2 = h * 0.10, h * 0.30
        x1 = int(bx + r1 * math.cos(math.radians(ang)))
        y1 = int(by + r1 * math.sin(math.radians(ang)))
        x2 = int(bx + r2 * math.cos(math.radians(ang)))
        y2 = int(by + r2 * math.sin(math.radians(ang)))
        cv.line(x1, y1, x2, y2, (214, 120, 40))
    cv.circle(bx, by, max(2, h // 10), (230, 140, 50))
    cv.circle(bx - int(w * 0.08), by - int(h * 0.12), max(2, h // 12),
              (150, 150, 148))


def scene_drones(cv, x, y, w, h):
    cv.rect(x, y, w, h, (38, 46, 54))
    for sx, sy in [(0.12, 0.2), (0.3, 0.12), (0.55, 0.25), (0.8, 0.15),
                   (0.68, 0.35), (0.42, 0.3)]:
        cv.dot(x + int(w * sx), y + int(h * sy), (220, 220, 210))
    # skyline silhouette
    for i, bh in enumerate([0.30, 0.45, 0.25, 0.5, 0.35, 0.42]):
        bx = x + int(w * (0.05 + i * 0.16))
        cv.rect(bx, y + h - int(h * bh), int(w * 0.12), int(h * bh),
                (24, 30, 36))
    # three drones: small crosses with lights
    for dx, dy in [(0.25, 0.35), (0.5, 0.22), (0.75, 0.4)]:
        px, py = x + int(w * dx), y + int(h * dy)
        cv.line(px - 4, py, px + 4, py, (230, 230, 220))
        cv.line(px, py - 4, px, py + 4, (230, 230, 220))
        cv.dot(px, py, RED)


def scene_parliament(cv, x, y, w, h):
    _sky(cv, x, y, w, h, SKY, (240, 234, 214))
    cv.rect(x + int(w * 0.15), y + int(h * 0.40), int(w * 0.70),
            int(h * 0.50), (210, 198, 172))
    cv.ellipse(x + int(w * 0.5), y + int(h * 0.28), int(w * 0.16),
               int(h * 0.16), (150, 140, 120))
    for i in range(5):
        cv.rect(x + int(w * (0.22 + i * 0.12)), y + int(h * 0.48),
                int(w * 0.03), int(h * 0.38), CARD)
    # blue wave banner across the bottom
    cv.rect(x, y + int(h * 0.84), w, max(2, h // 8), BLUE)
    for i in range(9):
        cv.circle(x + int(w * (0.06 + i * 0.11)), y + int(h * 0.84),
                  max(2, h // 6), BLUE)
    _ballot_box(cv, x + int(w * 0.72), y + int(h * 0.55), int(w * 0.20),
                int(h * 0.32))


def scene_boats(cv, x, y, w, h):
    _sky(cv, x, y, w, h, SKY, (206, 222, 220))
    cv.circle(x + int(w * 0.85), y + int(h * 0.22), max(3, h // 8), GOLD)
    cv.rect(x, y + int(h * 0.55), w, int(h * 0.45), (90, 130, 150))
    for i in range(4):
        cv.hline(x, y + int(h * (0.62 + i * 0.09)), w, (120, 155, 170))
    # boat 1: hull + sail
    cv.poly([(x + int(w * 0.10), y + int(h * 0.72)),
             (x + int(w * 0.38), y + int(h * 0.72)),
             (x + int(w * 0.33), y + int(h * 0.82)),
             (x + int(w * 0.15), y + int(h * 0.82))], BURG)
    cv.poly([(x + int(w * 0.24), y + int(h * 0.72)),
             (x + int(w * 0.24), y + int(h * 0.38)),
             (x + int(w * 0.36), y + int(h * 0.70))], CARD)
    # boat 2, smaller
    cv.poly([(x + int(w * 0.55), y + int(h * 0.78)),
             (x + int(w * 0.72), y + int(h * 0.78)),
             (x + int(w * 0.69), y + int(h * 0.86)),
             (x + int(w * 0.58), y + int(h * 0.86))], (60, 70, 78))
    cv.circle(x + int(w * 0.85), y + int(h * 0.80), max(2, h // 10),
              (214, 120, 40), fill=False)


def scene_wedding(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (238, 226, 200), (244, 236, 214))
    # pavilion: arched roof + posts
    cv.poly([(x + int(w * 0.08), y + int(h * 0.45)),
             (x + int(w * 0.5), y + int(h * 0.18)),
             (x + int(w * 0.92), y + int(h * 0.45)),
             (x + int(w * 0.86), y + int(h * 0.52)),
             (x + int(w * 0.14), y + int(h * 0.52))], BURG)
    for px in (0.18, 0.38, 0.62, 0.82):
        cv.rect(x + int(w * px), y + int(h * 0.52), 2, int(h * 0.40),
                (120, 95, 70))
    cv.rect(x + int(w * 0.08), y + int(h * 0.90), int(w * 0.84), 2,
            (120, 95, 70))
    for lx, lc in [(0.30, RED), (0.5, GOLD), (0.70, RED)]:
        cv.circle(x + int(w * lx), y + int(h * 0.62), max(2, h // 11), lc)


def scene_podium(cv, x, y, w, h):
    _sky(cv, x, y, w, h, SKY, (240, 234, 214))
    cv.rect(x + int(w * 0.12), y + int(h * 0.42), int(w * 0.76),
            int(h * 0.48), (206, 194, 168))
    for i in range(4):
        cv.rect(x + int(w * (0.20 + i * 0.16)), y + int(h * 0.50),
                int(w * 0.04), int(h * 0.36), CARD)
    # two flags
    cv.rect(x + int(w * 0.22), y + int(h * 0.12), 2, int(h * 0.34), INK)
    cv.rect(x + int(w * 0.24), y + int(h * 0.12), int(w * 0.14),
            int(h * 0.12), BLUE)
    cv.rect(x + int(w * 0.62), y + int(h * 0.12), 2, int(h * 0.34), INK)
    cv.rect(x + int(w * 0.64), y + int(h * 0.12), int(w * 0.14),
            int(h * 0.12), GREEN)
    # two podiums
    cv.rect(x + int(w * 0.30), y + int(h * 0.62), int(w * 0.16),
            int(h * 0.28), BURG)
    cv.rect(x + int(w * 0.56), y + int(h * 0.62), int(w * 0.16),
            int(h * 0.28), (60, 70, 78))


def scene_quake(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (232, 224, 200), (240, 234, 214))
    for i, bh in enumerate([0.35, 0.55, 0.42, 0.62, 0.48, 0.38]):
        bx = x + int(w * (0.04 + i * 0.16))
        cv.rect(bx, y + h - int(h * bh) - int(h * 0.18),
                int(w * 0.12), int(h * bh), (140, 140, 132))
    cv.rect(x, y + int(h * 0.82), w, int(h * 0.18), (120, 110, 95))
    # seismograph zigzag in red
    pts = []
    for i in range(11):
        px = x + int(w * (0.05 + i * 0.09))
        py = y + int(h * 0.45) + (int(h * 0.18) if i % 2 else -int(h * 0.18))
        if i == 5:
            py = y + int(h * 0.45) - int(h * 0.28)
        pts.append((px, py))
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], RED)
    # ground crack
    cv.line(x + int(w * 0.55), y + int(h * 0.82), x + int(w * 0.62),
            y + h, INK)
    cv.line(x + int(w * 0.62), y + h, x + int(w * 0.58), y + h, INK)


def scene_parade(cv, x, y, w, h):
    _sky(cv, x, y, w, h, SKY, (240, 234, 214))
    # buildings at the bottom
    for i, bh in enumerate([0.30, 0.42, 0.26, 0.36]):
        bx = x + int(w * (0.04 + i * 0.24))
        cv.rect(bx, y + h - int(h * bh), int(w * 0.18), int(h * bh),
                (150, 140, 125))
    # three balloons with strings
    for bx, col in [(0.22, RED), (0.50, GOLD), (0.78, BLUE)]:
        cxp = x + int(w * bx)
        cv.ellipse(cxp, y + int(h * 0.30), int(w * 0.09), int(h * 0.24), col)
        cv.line(cxp, y + int(h * 0.54), cxp, y + int(h * 0.78), INK)
    for dx, dy in [(0.15, 0.15), (0.38, 0.1), (0.62, 0.18), (0.88, 0.12)]:
        cv.dot(x + int(w * dx), y + int(h * dy), GOLD)


def scene_rig(cv, x, y, w, h):
    _sky(cv, x, y, w, h, SKY, (216, 228, 224))
    cv.circle(x + int(w * 0.85), y + int(h * 0.22), max(3, h // 8), GOLD)
    cv.rect(x, y + int(h * 0.60), w, int(h * 0.40), (90, 130, 150))
    for i in range(3):
        cv.hline(x, y + int(h * (0.68 + i * 0.10)), w, (120, 155, 170))
    # derrick + platform
    cv.poly([(x + int(w * 0.42), y + int(h * 0.60)),
             (x + int(w * 0.58), y + int(h * 0.60)),
             (x + int(w * 0.52), y + int(h * 0.18))], (60, 70, 78))
    cv.rect(x + int(w * 0.30), y + int(h * 0.56), int(w * 0.40),
            int(h * 0.08), (60, 70, 78))
    cv.rect(x + int(w * 0.34), y + int(h * 0.64), 2, int(h * 0.26),
            (60, 70, 78))
    cv.rect(x + int(w * 0.64), y + int(h * 0.64), 2, int(h * 0.26),
            (60, 70, 78))


def scene_stadium(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (222, 232, 228), (238, 232, 210))
    # floodlights
    for fx in (0.12, 0.88):
        cv.rect(x + int(w * fx), y + int(h * 0.10), 2, int(h * 0.30), INK)
        cv.circle(x + int(w * fx) + 1, y + int(h * 0.10), max(2, h // 12),
                  GOLD)
    # stands bowl
    cv.ellipse(x + int(w * 0.5), y + int(h * 0.72), int(w * 0.44),
               int(h * 0.30), (120, 120, 112))
    cv.ellipse(x + int(w * 0.5), y + int(h * 0.72), int(w * 0.36),
               int(h * 0.22), GREEN)
    # goalposts + ball
    cv.rect(x + int(w * 0.20), y + int(h * 0.55), 2, int(h * 0.20), WHITE)
    cv.rect(x + int(w * 0.20), y + int(h * 0.55), int(w * 0.16), 2, WHITE)
    cv.circle(x + int(w * 0.68), y + int(h * 0.62), max(3, h // 9), WHITE)
    cv.dot(x + int(w * 0.68), y + int(h * 0.62), INK)


def scene_wreath(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (236, 230, 212), (242, 236, 220))
    cxp, cyp = x + int(w * 0.5), y + int(h * 0.52)
    for ang in range(0, 360, 12):
        import math
        lx = int(cxp + w * 0.30 * math.cos(math.radians(ang)))
        ly = int(cyp + h * 0.34 * math.sin(math.radians(ang)))
        cv.circle(lx, ly, max(2, h // 8), (52, 96, 66))
    cv.circle(cxp, cyp, max(2, h // 12), GOLD)
    # candle
    cv.rect(x + int(w * 0.82), y + int(h * 0.55), int(w * 0.05),
            int(h * 0.35), CARD)
    cv.ellipse(x + int(w * 0.845), y + int(h * 0.44), max(2, w // 40),
               max(2, h // 12), GOLD)


def scene_shopping(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (240, 234, 214), (246, 240, 226))
    # rising chart arrow
    pts = [(x + int(w * 0.08), y + int(h * 0.72)),
           (x + int(w * 0.32), y + int(h * 0.55)),
           (x + int(w * 0.50), y + int(h * 0.62)),
           (x + int(w * 0.78), y + int(h * 0.28))]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], GREEN)
    cv.line(pts[-1][0], pts[-1][1], pts[-1][0] - 6, pts[-1][1] + 1, GREEN)
    cv.line(pts[-1][0], pts[-1][1], pts[-1][0] - 1, pts[-1][1] + 6, GREEN)
    # three shopping bags
    for bx, col in [(0.16, RED), (0.44, GOLD), (0.70, BLUE)]:
        x0 = x + int(w * bx)
        cv.poly([(x0, y + int(h * 0.62)), (x0 + int(w * 0.18), y + int(h * 0.62)),
                 (x0 + int(w * 0.16), y + int(h * 0.92)),
                 (x0 + int(w * 0.02), y + int(h * 0.92))], col)
        cv.line(x0 + int(w * 0.05), y + int(h * 0.62),
                x0 + int(w * 0.09), y + int(h * 0.50), INK)
        cv.line(x0 + int(w * 0.13), y + int(h * 0.62),
                x0 + int(w * 0.09), y + int(h * 0.50), INK)


SCENES = {
    "taipei": scene_taipei, "school": scene_school, "drones": scene_drones,
    "parliament": scene_parliament, "boats": scene_boats,
    "wedding": scene_wedding, "podium": scene_podium, "quake": scene_quake,
    "parade": scene_parade, "rig": scene_rig, "stadium": scene_stadium,
    "wreath": scene_wreath, "shopping": scene_shopping,
}

TAG_COLOR = {"OFFICIAL": BURG, "CONFIRMED": GREEN, "REPORTED": SLATE,
             "CLAIM": RED}


def draw_scene(cv, name, x, y, w, h):
    cv.set_clip(x, y, w, h)
    SCENES[name](cv, x, y, w, h)
    cv.clear_clip()


# ---------------------------------------------------------------- world map
# Coarse continent outlines (lon, lat), drawn equirectangularly.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 71), (-110, 68), (-95, 69), (-85, 66),
     (-80, 73), (-75, 62), (-65, 60), (-55, 52), (-60, 47), (-70, 42),
     (-75, 35), (-80, 32), (-85, 30), (-90, 29), (-97, 26), (-105, 22),
     (-110, 24), (-115, 30), (-120, 34), (-125, 40), (-125, 48), (-130, 55),
     (-140, 60), (-155, 58), (-165, 60)],
    [(-80, 9), (-75, 11), (-70, 12), (-62, 10), (-55, 6), (-52, 4), (-50, 0),
     (-44, -3), (-38, -5), (-35, -9), (-40, -15), (-42, -22), (-48, -28),
     (-52, -33), (-58, -38), (-62, -41), (-66, -45), (-68, -50), (-70, -54),
     (-73, -50), (-73, -44), (-72, -37), (-71, -30), (-70, -23), (-75, -18),
     (-78, -12), (-80, -6), (-81, 0), (-80, 5)],
    [(-17, 15), (-16, 20), (-15, 27), (-10, 31), (-5, 35), (0, 36), (10, 37),
     (11, 34), (20, 32), (30, 31), (32, 31), (35, 28), (37, 22), (39, 18),
     (43, 12), (48, 11), (51, 10), (46, 5), (41, 0), (40, -5), (40, -10),
     (38, -15), (35, -20), (32, -26), (28, -33), (20, -35), (17, -32),
     (15, -27), (12, -18), (12, -10), (9, -1), (9, 4), (4, 6), (-8, 5),
     (-13, 8), (-17, 12)],
    [(-10, 36), (-9, 38), (-9, 43), (-2, 44), (-2, 48), (-5, 48), (-2, 50),
     (0, 51), (3, 53), (5, 55), (8, 57), (10, 59), (8, 62), (5, 60), (5, 58),
     (12, 56), (18, 56), (21, 55), (24, 59), (28, 60), (30, 62), (30, 60),
     (28, 58), (24, 56), (23, 54), (21, 54), (19, 54), (16, 54), (14, 54),
     (12, 54), (10, 54), (8, 53), (5, 53), (3, 51), (0, 50), (-2, 50),
     (-5, 49), (-8, 48), (-10, 46), (-12, 44), (-10, 43), (-9, 40),
     (-10, 37)],
    [(30, 62), (35, 64), (40, 66), (45, 68), (55, 68), (65, 69), (75, 70),
     (85, 72), (95, 73), (105, 74), (115, 73), (125, 72), (135, 72),
     (145, 72), (155, 70), (162, 66), (170, 66), (178, 65), (178, 62),
     (170, 60), (162, 58), (158, 52), (150, 59), (142, 55), (140, 50),
     (135, 43), (130, 40), (127, 38), (122, 38), (120, 35), (115, 30),
     (110, 25), (108, 20), (105, 15), (103, 10), (100, 8), (98, 12),
     (95, 16), (92, 20), (90, 22), (88, 22), (85, 19), (80, 15), (77, 10),
     (75, 12), (72, 20), (68, 23), (65, 25), (60, 25), (57, 26), (55, 26),
     (52, 27), (50, 29), (48, 30), (45, 30), (42, 28), (40, 25), (38, 22),
     (36, 20), (35, 22), (34, 28), (33, 31), (30, 32), (28, 35), (27, 38),
     (26, 40), (24, 42), (23, 45), (22, 48), (20, 50), (22, 52), (25, 55),
     (28, 58), (30, 60)],
    [(113, -22), (114, -28), (115, -33), (118, -35), (124, -33), (129, -32),
     (132, -32), (135, -35), (138, -35), (140, -38), (145, -38), (148, -40),
     (150, -37), (153, -32), (153, -27), (150, -22), (146, -19), (142, -15),
     (142, -11), (140, -17), (136, -15), (135, -12), (132, -11), (130, -13),
     (126, -14), (122, -17), (118, -20), (114, -21)],
    [(167, -45), (170, -42), (174, -40), (177, -38), (175, -36), (173, -35),
     (170, -40)],
]


def project(lon, lat, mx, my, mw, mh):
    px = mx + (lon + 180.0) / 360.0 * mw
    py = my + (75.0 - lat) / 130.0 * mh
    return int(px), int(py)


def draw_map(cv, mx, my, mw, mh):
    cv.rect(mx, my, mw, mh, SEA)
    for poly_ll in CONTINENTS:
        pts = [project(lon, lat, mx, my, mw, mh) for lon, lat in poly_ll]
        cv.poly(pts, LAND)
    # graticule: equator + a couple of meridians, faint
    _, eq_y = project(0, 0, mx, my, mw, mh)
    cv.hline(mx, eq_y, mw, (190, 200, 196))
    for lon in (-120, -60, 0, 60, 120):
        gx, _ = project(lon, 0, mx, my, mw, mh)
        cv.vline(gx, my, mh, (190, 200, 196))
    # pins (10 Falklands and 11 Montevideo sit close together on a
    # strip map, so nudge them apart or their circles merge)
    NUDGE = {10: (-9, 7), 11: (9, -5)}
    for n, lon, lat in PINS:
        px, py = project(lon, lat, mx, my, mw, mh)
        dx, dy = NUDGE.get(n, (0, 0))
        px, py = px + dx, py + dy
        r = 7 if n >= 10 else 6
        cv.circle(px, py, r, BURG)
        cv.circle(px, py, r, WHITE, fill=False)
        label = str(n)
        tw = ATLAS.width(F_SANS_B, 8, label)
        draw_text(cv, px - tw // 2, py + 3, label, F_SANS_B, 8, WHITE)


# ---------------------------------------------------------------- layout
M = 8                      # outer margin
X0, X1 = M, W - M          # content span
CW = X1 - X0               # 1008

Y_STRIP = 8
Y_MAST = 34
Y_TIME = 142
Y_HERO = 160
Y_GRID = 318
Y_ALSO_HDR = 718
Y_ALSO = 732
Y_BAND = 900
Y_FOOT = 996


def _chip(cv, x, y, text, bg, fg, size=8, pad=5, h=13):
    tw = ATLAS.width(F_SANS_B, size, text)
    cv.rect(x, y, tw + 2 * pad, h, bg)
    draw_text(cv, x + pad, y + h - 3, text, F_SANS_B, size, fg)
    return tw + 2 * pad


def _badge(cv, cx, cy, text, r=10, size=9):
    cv.circle(cx, cy, r, BURG)
    cv.circle(cx, cy, r, WHITE, fill=False)
    tw = ATLAS.width(F_SANS_B, size, text)
    draw_text(cv, cx - tw // 2, cy + size // 2 - 1, text, F_SANS_B, size,
              WHITE)


def draw_top_strip(cv):
    cv.rect(X0, Y_STRIP, CW, 26, BURG)
    draw_text(cv, X0 + 10, Y_STRIP + 18, "THE WORLD IN ONE DAY",
              F_SANS_B, 12, WHITE, tracking=1)
    right = ("37 STORIES · 13 REGIONS · 13 DRAWN SCENES · ALL HAPPENED OR "
             "FIRST REPORTED ON SAT 28 NOV 2026")
    tw = ATLAS.width(F_SANS_B, 10, right)
    draw_text(cv, X1 - 10 - tw, Y_STRIP + 18, right, F_SANS_B, 10, WHITE)


def draw_masthead(cv):
    draw_text(cv, X0, Y_MAST + 16, "SATURDAY", F_SANS_B, 12, BURG,
              tracking=2)
    draw_text(cv, X0, Y_MAST + 80, "28 November 2026", F_SERIF_B, 64, INK)
    deck = ("Taiwan and Victoria vote, a school blast kills 10, "
            "Black Friday hits $13.1bn")
    draw_text(cv, X0, Y_MAST + 102, deck, F_SERIF_I, 15, BURG)
    # numbers box, right
    bx, bw = 616, X1 - 616
    cv.rect(bx, Y_MAST + 4, bw, 100, GOLD_LT)
    cv.rect(bx, Y_MAST + 4, bw, 2, GOLD)
    cv.rect(bx, Y_MAST + 102, bw, 2, GOLD)
    cv.rect(bx, Y_MAST + 4, 2, 100, GOLD)
    cv.rect(bx + bw - 2, Y_MAST + 4, 2, 100, GOLD)
    draw_text(cv, bx + 12, Y_MAST + 20, "THE DAY IN NUMBERS",
              F_SANS_B, 10, BURG, tracking=1)
    for i, (num, label) in enumerate(NUMBERS):
        ry = Y_MAST + 30 + i * 26
        draw_text(cv, bx + 12, ry + 20, num, F_SERIF_B, 26, BURG)
        nw = ATLAS.width(F_SERIF_B, 26, num)
        draw_text(cv, bx + 12 + nw + 10, ry + 18, label, F_SANS, 10, INK)


def draw_timeline(cv):
    y = Y_TIME
    cv.hline(X0, y + 17, CW, LINE)
    x = X0
    x += draw_text(cv, x, y + 13, "SATURDAY IN UTC", F_SANS_B, 10, BURG,
                   tracking=1) + 12
    for i, (t, label) in enumerate(TIMELINE):
        if i:
            x += draw_text(cv, x, y + 13, "·", F_SANS, 10, MUTED) + 6
        x += draw_text(cv, x, y + 13, t, F_SANS_B, 10, BURG) + 4
        x += draw_text(cv, x, y + 13, label, F_SANS, 10, INK) + 10


def draw_hero(cv):
    y = Y_HERO
    tx, tw = X0, 640
    ix, iw = 656, X1 - 656
    # text side
    _chip(cv, tx, y + 6, HERO["kicker"], BURG, WHITE, size=10, h=15)
    kw = ATLAS.width(F_SANS_B, 10, HERO["kicker"]) + 10
    draw_text(cv, tx + kw + 8, y + 18, HERO["region"], F_SANS_B, 11, BURG)
    lines = wrap_text(HERO["headline"], F_SERIF_B, 30, tw)
    by = y + 54
    for ln in lines[:2]:
        draw_text(cv, tx, by, ln, F_SERIF_B, 30, INK)
        by += 34
    body = wrap_text(HERO["body"], F_SANS, 11, tw)
    by = y + 104
    for ln in body[:2]:
        draw_text(cv, tx, by, ln, F_SANS, 11, INK)
        by += 14
    # results bar: segmented, proportional to seats
    total = sum(v for _, v, _ in HERO["results"])
    bar_y = y + 126
    bx = tx
    for label, v, col in HERO["results"]:
        seg = int(tw * v / total)
        cv.rect(bx, bar_y, max(seg - 2, 4), 12, col)
        bx += seg
    legend = " · ".join(l for l, _, _ in HERO["results"])
    legend += " · " + HERO["results_note"]
    draw_text(cv, tx, y + 152, legend, F_SANS, 9, MUTED)
    sw = ATLAS.width(F_SANS, 8, HERO["source"])
    draw_text(cv, tx + tw - sw, y + 152, HERO["source"], F_SANS, 8, MUTED)
    # illustration side
    cv.rect(ix, y, iw, 158, CARD)
    draw_scene(cv, "taipei", ix + 1, y + 1, iw - 2, 156)
    cv.rect(ix, y, iw, 1, LINE)
    cv.rect(ix, y + 157, iw, 1, LINE)
    cv.rect(ix, y, 1, 158, LINE)
    cv.rect(ix + iw - 1, y, 1, 158, LINE)
    _badge(cv, ix + 16, y + 16, "1", r=11, size=10)
    tag = HERO["tag"]
    _chip(cv, ix + iw - 8 - ATLAS.width(F_SANS_B, 8, tag) - 10, y + 6,
          tag, TAG_COLOR[tag], WHITE)


def draw_card(cv, card, x, y, w, h):
    n, tag, region, headline, body, source, scene = card
    cv.rect(x, y, w, h, CARD)
    cv.rect(x, y, w, 1, LINE)
    cv.rect(x, y + h - 1, w, 1, LINE)
    cv.rect(x, y, 1, h, LINE)
    cv.rect(x + w - 1, y, 1, h, LINE)
    draw_scene(cv, scene, x + 1, y + 1, w - 2, 23)
    _badge(cv, x + 13, y + 12, str(n), r=9, size=8)
    tw = ATLAS.width(F_SANS_B, 8, tag)
    _chip(cv, x + w - 8 - tw - 10, y + 5, tag, TAG_COLOR[tag], WHITE)
    draw_text(cv, x + 6, y + 34, region, F_SANS_B, 9, BURG)
    cur = y + 48
    for ln in wrap_text(headline, F_SERIF_B, 15, w - 12)[:2]:
        draw_text(cv, x + 6, cur, ln, F_SERIF_B, 15, INK)
        cur += 15
    cur = y + 76
    for ln in wrap_text(body, F_SANS, 10, w - 12)[:2]:
        draw_text(cv, x + 6, cur, ln, F_SANS, 10, INK)
        cur += 11
    draw_text(cv, x + 6, y + 97, source, F_SANS, 8, MUTED)


def draw_grid(cv):
    gap = 6
    cw = (CW - 2 * gap) // 3
    for i, card in enumerate(CARDS):
        row, col = divmod(i, 3)
        x = X0 + col * (cw + gap)
        y = Y_GRID + row * 100
        draw_card(cv, card, x, y, cw, 100)


def draw_also(cv):
    y = Y_ALSO_HDR
    draw_text(cv, X0, y + 11, "ALSO ON SATURDAY 28 NOVEMBER",
              F_SANS_B, 11, BURG, tracking=1)
    right = "24 more stories, each with its source"
    tw = ATLAS.width(F_SANS, 9, right)
    draw_text(cv, X1 - tw, y + 11, right, F_SANS, 9, MUTED)
    colw = (CW - 12) // 2
    for i, (n, text, source) in enumerate(BRIEFS):
        row, col = divmod(i, 2)
        x = X0 + col * (colw + 12)
        ry = Y_ALSO + row * 14
        num = str(n)
        nw = ATLAS.width(F_SANS_B, 10, num)
        draw_text(cv, x, ry + 11, num, F_SANS_B, 10, BURG)
        sw = ATLAS.width(F_SANS, 8, source)
        draw_text(cv, x + colw - sw, ry + 10, source, F_SANS, 8, MUTED)
        avail = colw - nw - 8 - sw - 8
        lines = wrap_text(text, F_SANS, 10, avail)
        draw_text(cv, x + nw + 6, ry + 11, lines[0], F_SANS, 10, INK)


def draw_band(cv):
    y = Y_BAND
    # map, left
    mx, mw = X0, 560
    draw_text(cv, mx, y + 12, "WHERE IT HAPPENED", F_SANS_B, 10, BURG,
              tracking=1)
    note = "pins = picture numbers"
    tw = ATLAS.width(F_SANS, 8, note)
    draw_text(cv, mx + mw - tw, y + 12, note, F_SANS, 8, MUTED)
    draw_map(cv, mx, y + 16, mw, 78)
    cv.vline(mx + mw + 6, y + 4, 88, LINE)
    # date check, right
    dx, dw = 580, X1 - 580
    cv.rect(dx, y, dw, 16, RED)
    draw_text(cv, dx + 8, y + 12, "DATE CHECK", F_SANS_B, 10, WHITE,
              tracking=1)
    lines = wrap_text(DATE_CHECK, F_SANS, 9, dw - 16)
    ly = y + 28
    for ln in lines:
        draw_text(cv, dx + 8, ly, ln, F_SANS, 9, INK)
        ly += 11


def draw_footer(cv):
    y = Y_FOOT
    x = X0
    x += draw_text(cv, x, y + 9, "HOW SURE: ", F_SANS_B, 8, INK) + 2
    for tag, desc in [("OFFICIAL", "an authority's word"),
                      ("CONFIRMED", "2+ outlets"),
                      ("REPORTED", "witnesses or one outlet"),
                      ("CLAIM", "one side's word")]:
        x += draw_text(cv, x, y + 9, tag, F_SANS_B, 8, TAG_COLOR[tag]) + 3
        x += draw_text(cv, x, y + 9, desc, F_SANS, 8, MUTED) + 10
    draw_text(cv, X0, y + 18, SOURCES_LINE, F_SANS, 8, MUTED)


def render():
    load_atlas()
    cv = Canvas(W, H, PAPER)
    draw_top_strip(cv)
    draw_masthead(cv)
    draw_timeline(cv)
    draw_hero(cv)
    draw_grid(cv)
    draw_also(cv)
    draw_band(cv)
    draw_footer(cv)
    return cv


def main(argv):
    if len(argv) > 1:
        out = argv[1]
    elif os.path.isdir("/output"):
        out = "/output/entry.png"
    else:
        os.makedirs("out", exist_ok=True)
        out = "out/entry.png"
    cv = render()
    nbytes = write_png(out, bytes(cv.buf), W, H)
    import hashlib
    sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
    print(f"wrote {out}: {nbytes} bytes, sha256 {sha}")


if __name__ == "__main__":
    main(sys.argv)
