"""THE MORNING ATLAS — one page of Saturday 5 December 2026 world news.

Pure standard library: PNG via zlib/struct, text from embedded OFL
glyph outlines in fontdata.py, land polygons in mapdata.py. No network,
no randomness, no wall clock: two runs write identical bytes.

Run: python3 main.py  (writes $MAKEFUN_OUTPUT_DIR/entry.png, or
./entry.png when the variable is unset)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fontdata import FONTS  # noqa: E402
from mapdata import LAND  # noqa: E402

S = 2  # supersample factor: draw at 2048, downscale to 1024
W = H = 1024

# ---------------------------------------------------------------- palette
PAPER = (245, 244, 238)      # cool ivory page
PANEL = (251, 250, 246)      # ivory-white text panels
INK = (22, 24, 34)           # near-black ink
ACCENT = (46, 54, 120)       # deep indigo
ACCENT_DK = (34, 40, 92)     # dark indigo for rules on ivory
SAND = (198, 180, 140)       # map continents
COAST = (178, 158, 116)      # map coast shade
PIN_NAVY = (24, 38, 84)      # pin numerals
GREY = (105, 104, 98)        # secondary text
LINE = (200, 197, 188)       # hairline dividers
WHITE = (255, 255, 255)

REGION = {
    "NA": (34, 92, 138), "LA": (26, 128, 96), "EU": (104, 72, 152),
    "RU": (156, 54, 44), "AF": (186, 118, 28), "ME": (168, 84, 120),
    "SA": (204, 92, 44), "EA": (24, 140, 160), "SEA": (70, 150, 70),
    "OC": (110, 128, 44),
}
REGION_NAME = {
    "NA": "NORTH AMERICA", "LA": "LATIN AMERICA", "EU": "EUROPE",
    "RU": "RUSSIA & UKRAINE", "AF": "AFRICA", "ME": "MIDDLE EAST",
    "SA": "SOUTH ASIA", "EA": "EAST ASIA", "SEA": "SOUTHEAST ASIA",
    "OC": "OCEANIA",
}
REGION_CODE = {
    "NA": "NA", "LA": "LA", "EU": "EU", "RU": "RU", "AF": "AF",
    "ME": "ME", "SA": "SA", "EA": "EA", "SEA": "SEA", "OC": "OC",
}
# REGION_COUNT is NOT kept here: it is derived from STORIES below so the
# masthead, the count bar and the map pins can never disagree with the
# printed entries.
REGION_ORDER = ["NA", "LA", "EU", "RU", "AF", "ME", "SA", "EA", "SEA", "OC"]

CERT_COLOUR = {"OFFICIAL": (26, 96, 44), "CONFIRMED": (34, 92, 138),
               "REPORTED": (120, 96, 20), "CLAIM": (156, 54, 44)}

# ---------------------------------------------------------------- canvas
import math  # noqa: E402
import struct  # noqa: E402
import zlib  # noqa: E402


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def _row(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, colour):
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(self.w, int(x + w)), min(self.h, int(y + h))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(colour) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def hline(self, x0, x1, y, w, colour):
        self.rect(x0, y - w / 2, x1 - x0, w, colour)

    def vline(self, x, y0, y1, w, colour):
        self.rect(x - w / 2, y0, w, y1 - y0, colour)

    def circle(self, cx, cy, r, colour):
        r = abs(r)
        for yy in range(int(cy - r), int(cy + r) + 1):
            dy = yy - cy
            dx = math.sqrt(max(0.0, r * r - dy * dy))
            self._row(yy, int(cx - dx), int(cx + dx), colour)

    def ring(self, cx, cy, r, w, colour):
        for yy in range(int(cy - r - w), int(cy + r + w) + 1):
            dy = yy - cy
            outer = r + w / 2
            inner = r - w / 2
            if abs(dy) > outer:
                continue
            dxo = math.sqrt(max(0.0, outer * outer - dy * dy))
            dxi = math.sqrt(max(0.0, inner * inner - dy * dy)) if abs(dy) < inner else 0.0
            self._row(yy, int(cx - dxo), int(cx - dxi), colour)
            self._row(yy, int(cx + dxi), int(cx + dxo), colour)

    def polys(self, polys, colour):
        """Nonzero-winding scanline fill. Overlapping contours with
        consistent orientation stay filled; true counters (opposite
        orientation) stay open."""
        pts_all = [p for poly in polys for p in poly]
        if not pts_all:
            return
        y_min = max(0, int(min(p[1] for p in pts_all)))
        y_max = min(self.h - 1, int(max(p[1] for p in pts_all)))
        edges = []
        for poly in polys:
            n = len(poly)
            for i in range(n):
                x0, y0 = poly[i]
                x1, y1 = poly[(i + 1) % n]
                if y0 != y1:
                    edges.append((y0, y1, x0, x1))
        for yy in range(y_min, y_max + 1):
            yc = yy + 0.5
            cross = []
            for y0, y1, x0, x1 in edges:
                if y0 <= yc < y1:
                    cross.append((x0 + (yc - y0) * (x1 - x0) / (y1 - y0), 1))
                elif y1 <= yc < y0:
                    cross.append((x0 + (yc - y0) * (x1 - x0) / (y1 - y0), -1))
            if not cross:
                continue
            cross.sort()
            wind = 0
            for i in range(len(cross) - 1):
                wind += cross[i][1]
                if wind != 0:
                    self._row(yy, int(math.ceil(cross[i][0] - 0.5)),
                              int(cross[i + 1][0] - 0.5), colour)

    def line(self, x0, y0, x1, y1, w, colour):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length == 0:
            self.circle(x0, y0, w / 2, colour)
            return
        nx, ny = -dy / length * w / 2, dx / length * w / 2
        self.polys([[(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                     (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]], colour)
        self.circle(x0, y0, w / 2, colour)
        self.circle(x1, y1, w / 2, colour)

    def diamond(self, cx, cy, r, colour):
        self.polys([[(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]],
                   colour)

    # ------------------------------------------------------------ text
    def text_w(self, s, cap, font, spacing=1.0):
        f = FONTS[font]
        sc = cap / f["cap"]
        return sum(f["adv"].get(ch, f["adv"][" "]) for ch in s) * sc * spacing

    def text(self, x, y_top, cap, s, colour, font, spacing=1.0, align="left"):
        """Draw s with cap height `cap`, top of caps at y_top.
        Returns x just past the last glyph."""
        f = FONTS[font]
        sc = cap / f["cap"]
        w = self.text_w(s, cap, font, spacing)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        baseline = y_top + cap
        cx = x
        for ch in s:
            contours = f["g"].get(ch)
            if contours:
                polys = []
                for contour in contours:
                    poly = [(cx + contour[i] * sc,
                             baseline - contour[i + 1] * sc)
                            for i in range(0, len(contour), 2)]
                    if len(poly) >= 3:
                        polys.append(poly)
                if polys:
                    self.polys(polys, colour)
            cx += f["adv"].get(ch, f["adv"][" "]) * sc * spacing
        return cx

    def wrap(self, s, cap, max_w, font, spacing=1.0):
        words, lines, cur = s.split(), [], ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if self.text_w(t, cap, font, spacing) <= max_w or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines

    def fit_cap(self, s, cap, max_w, font, spacing=1.0):
        while cap > 5 and self.text_w(s, cap, font, spacing) > max_w:
            cap -= 0.5
        return cap

    def trunc(self, s, cap, max_w, font, spacing=1.0):
        if self.text_w(s, cap, font, spacing) <= max_w:
            return s
        while s and self.text_w(s + "…", cap, font, spacing) > max_w:
            s = s[:-1]
        return s.rstrip() + "…"

    # ------------------------------------------------------------ output
    def downscale2x(self):
        ow, oh = self.w // 2, self.h // 2
        out = Canvas.__new__(Canvas)
        out.w, out.h = ow, oh
        out.px = bytearray(ow * oh * 3)
        row = self.w * 3
        for y in range(oh):
            b0 = (2 * y) * row
            b1 = b0 + row
            ob = y * ow * 3
            for x in range(ow):
                i0, i1, o = b0 + 6 * x, b1 + 6 * x, ob + 3 * x
                for c in range(3):
                    out.px[o + c] = (self.px[i0 + c] + self.px[i0 + 3 + c]
                                     + self.px[i1 + c]
                                     + self.px[i1 + 3 + c]) >> 2
        return out

    def save_png(self, path):
        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        raw = b"".join(b"\x00" + bytes(self.px[y * self.w * 3:
                                               (y + 1) * self.w * 3])
                       for y in range(self.h))
        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(raw, 6))
                + chunk(b"IEND", b""))
        with open(path, "wb") as fh:
            fh.write(data)
        return len(data)


def sc(v):
    """Scale a final-size (1024) coordinate to the 2048 canvas."""
    return v * S


# ---------------------------------------------------------------- stories
# n: pin number. region: REGION key. lon/lat: map anchor. off: pin offset
# (final px) from the anchor for clustered pins. kind: hero/secondary/brief.
# Every story was read in Dec 5 reporting; see RESEARCH.md in prep.
STORIES = [
    # -- heroes (their briefs carry the hard numbers) --
    dict(n=1, region="SEA", kind="hero",
         headline="Asia floods kill more than 1,750",
         brief="Indonesia 867 dead, Sri Lanka 607, Thailand 276 — plus "
               "735 missing. Rescuers race to cut-off towns.",
         why="The deadliest Asian weather disaster in years, hitting "
             "three countries at once.",
         bignum="1,750+",
         source="Al Jazeera / BNPB", cert="CONFIRMED",
         pins=[(95.5, 4.5, -12, 22), (80.7, 7.0, -22, 18),
               (100.5, 13.75, 24, -22)]),
    dict(n=2, region="ME", kind="hero",
         headline="Iran says tankers hit Hormuz mines",
         brief="Iran's Guards say tankers hit mines in Hormuz — "
               "unverified. Riyadh hit back; a US F-16 fell, pilot "
               "rescued.",
         why="The strait carries a fifth of world seaborne oil — every "
             "incident moves prices.",
         bignum="3",
         source="IRGC via Reuters / CENTCOM", cert="CLAIM",
         pins=[(56.5, 26.6, 28, 3), (46.7, 24.6, 18, -22)]),
    dict(n=3, region="SA", kind="hero",
         headline="Gunmen storm a giant copper mine",
         brief="Gunmen stormed the Reko Diq camp; 950-plus rescued. "
               "Officials say 5 dead, attackers claim 50+.",
         why="An attack on a flagship foreign investment puts Pakistan's "
             "security on trial.",
         bignum="950+",
         source="AP / BBC", cert="CONFIRMED",
         pins=[(62.0, 29.0, 12, -37)]),
    # -- secondary (middle band, right) --
    dict(n=4, region="EA", kind="secondary",
         headline="Tunnel fire kills 26 in China",
         brief="Truck fire trapped 58 vehicles; 26 died.",
         source="CCTV via BBC", cert="CONFIRMED",
         pins=[(118.0, 26.0, 20, 4)]),
    dict(n=5, region="EU", kind="secondary",
         headline="MI6: Russia lost 1.6m in Ukraine",
         brief="MI6: 600,000 killed for 0.3% of land.",
         source="BBC / Reuters", cert="OFFICIAL",
         pins=[(-0.1, 51.5, -10, -28)]),
    dict(n=6, region="NA", kind="secondary",
         headline="Fort Hood gunman executed",
         brief="First military firing squad since 1945.",
         source="BBC / AP", cert="CONFIRMED",
         pins=[(-97.8, 31.1, -24, -14)]),
    dict(n=7, region="NA", kind="secondary",
         headline="Trump names Waltz press secretary",
         brief="UN ambassador starts on 1 January.",
         source="BBC / AP", cert="CONFIRMED",
         pins=[(-77.0, 38.9, -30, 6)]),
    dict(n=8, region="NA", kind="secondary",
         headline="Bolton jailed for six months",
         brief="Kept classified notes for his memoir.",
         source="AP / Reuters", cert="CONFIRMED",
         pins=[(-77.0, 38.9, 28, 20)]),
    dict(n=9, region="EU", kind="secondary",
         headline="Two die in Channel crossing",
         brief="A day after an 11-year-old girl died.",
         source="BBC / Guardian", cert="CONFIRMED",
         pins=[(1.3, 51.1, 36, -5)]),
    dict(n=10, region="ME", kind="secondary",
         headline="Rain floods 12 Gaza camps",
         brief="More than 4,000 displaced people hit.",
         source="UN / Arab News", cert="REPORTED",
         pins=[(34.45, 31.5, -31, 26)]),
    dict(n=11, region="AF", kind="secondary",
         headline="Gambia votes, Barrow seeks 3rd term",
         brief="About 1.15 million registered to vote.",
         source="AP / SCMP", cert="CONFIRMED",
         pins=[(-16.6, 13.45, -11, 7)]),
    # -- bottom briefs --
    dict(n=12, region="NA", kind="brief",
         headline="ICE agent shoots man",
         brief="Critically hurt in San Antonio.",
         source="AP", cert="REPORTED",
         pins=[(-98.5, 29.4, -22, 14)]),
    dict(n=13, region="NA", kind="brief",
         headline="Mangione seeks 25 years",
         brief="Plea cites family statements.",
         source="BBC", cert="REPORTED",
         pins=[(-74.0, 40.7, 34, 0)]),
    dict(n=14, region="NA", kind="brief",
         headline="Canada to miss 2030 goal",
         brief="Only ~25% cut, not 40–45%.",
         source="AP / CBC", cert="CONFIRMED",
         pins=[(-75.7, 45.4, -38, -24)]),
    dict(n=15, region="LA", kind="brief",
         headline="Leaflets over Havana",
         brief="Cuba: airspace violation.",
         source="BBC / France 24", cert="CONFIRMED",
         pins=[(-82.4, 23.1, 0, 0)]),
    dict(n=16, region="LA", kind="brief",
         headline="Stones at Machado convoy",
         brief="No injuries on pilgrimage route.",
         source="CNA / G1", cert="CONFIRMED",
         pins=[(-69.0, 9.0, 0, 0)]),
    dict(n=17, region="LA", kind="brief",
         headline="Mercosur split on tariffs",
         brief="Lula, Milei clash in Montevideo.",
         source="Estadão", cert="REPORTED",
         pins=[(-56.2, -34.9, 0, 0)]),
    dict(n=18, region="EU", kind="brief",
         headline="Greek tax site hacked",
         brief="Portal down nearly three hours.",
         source="BBC", cert="REPORTED",
         pins=[(23.7, 38.0, 11, 24)]),
    dict(n=19, region="EU", kind="brief",
         headline="21 more remains at Tuam",
         brief="Excavation adds to Irish inquiry.",
         source="ODAIT via BBC", cert="OFFICIAL",
         pins=[(-8.85, 53.5, -33, -17)]),
    dict(n=20, region="EU", kind="brief",
         headline="EU adopts sanctions",
         brief="Strikes hit Kyiv embassies.",
         source="Anadolu / Reuters", cert="CONFIRMED",
         pins=[(4.35, 50.85, 13, -29)]),
    dict(n=21, region="RU", kind="brief",
         headline="Strikes hit 13 regions",
         brief="Four killed; missiles hit Kyiv.",
         source="Ukr. Pravda", cert="CONFIRMED",
         pins=[(30.5, 50.45, 13, -26)]),
    dict(n=22, region="RU", kind="brief",
         headline="Drone hits tree crowd",
         brief="Five hurt, incl. toddler.",
         source="Kyiv Ind.", cert="CONFIRMED",
         pins=[(35.2, 47.85, 28, -15)]),
    dict(n=23, region="RU", kind="brief",
         headline="Allies press Russia",
         brief="Ukraine, EU, E5, NATO want a date.",
         source="AFP", cert="CONFIRMED",
         pins=[(2.35, 48.85, -30, 10)]),
    dict(n=24, region="AF", kind="brief",
         headline="Nigeria attacks kill 62",
         brief="Four guards among the dead.",
         source="Premium Times", cert="REPORTED",
         pins=[(8.9, 9.9, -15, 16)]),
    dict(n=25, region="AF", kind="brief",
         headline="Migrant boat sinks",
         brief="23 dead, four of them children.",
         source="AFP", cert="REPORTED",
         pins=[(11.05, 35.5, -25, 20)]),
    dict(n=26, region="AF", kind="brief",
         headline="Ebola cases pass 12,500",
         brief="Deaths 6,166; rate 49.3%.",
         source="Africa CDC", cert="OFFICIAL",
         pins=[(15.3, -4.3, 0, 0)]),
    dict(n=27, region="SA", kind="brief",
         headline="India rejects claim",
         brief="Calls the charge baseless.",
         source="The Hindu", cert="OFFICIAL",
         pins=[(77.2, 28.6, -21, 26)]),
    dict(n=28, region="SA", kind="brief",
         headline="Delhi air 'very poor'",
         brief="AQI 315, third straight day.",
         source="The Hindu", cert="OFFICIAL",
         pins=[(77.2, 28.6, 32, -2)]),
    dict(n=29, region="SA", kind="brief",
         headline="India name squads",
         brief="Gill to captain vs Sri Lanka.",
         source="BCCI", cert="OFFICIAL",
         pins=[(72.8, 19.1, 30, 16)]),
    dict(n=30, region="SA", kind="brief",
         headline="Modi to visit Canada",
         brief="First bilateral trip since 2015.",
         source="PMO / ANI", cert="OFFICIAL",
         pins=[(-79.4, 43.7, 30, -28)]),
    dict(n=31, region="EA", kind="brief",
         headline="Japan eyes ¥70trn budget",
         brief="Five-year plan from 2027.",
         source="Jiji Press", cert="REPORTED",
         pins=[(139.7, 35.7, 12, -12)]),
    dict(n=32, region="EA", kind="brief",
         headline="Yoon sentence cut",
         brief="Sentence cut 30 to 23 years.",
         source="Yonhap", cert="CONFIRMED",
         pins=[(127.0, 37.5, -20, -16)]),
    dict(n=33, region="EA", kind="brief",
         headline="China, Japan in cup final",
         brief="Mixed team final in Chengdu.",
         source="Xinhua", cert="OFFICIAL",
         pins=[(104.06, 30.57, -28, -18)]),
    dict(n=34, region="SEA", kind="brief",
         headline="Philippines ratifies deal",
         brief="ASEAN treaty adopted.",
         source="Manila Times", cert="OFFICIAL",
         pins=[(121.0, 14.6, 12, 14)]),
    dict(n=35, region="SEA", kind="brief",
         headline="Semeru erupts",
         brief="Ash 1,000 metres; flow ran 5 km.",
         source="Antara", cert="REPORTED",
         pins=[(112.9, -8.1, 0, 0)]),
    dict(n=36, region="OC", kind="brief",
         headline="Great Koala park opens",
         brief="478,000 hectares in NSW.",
         source="ABC", cert="OFFICIAL",
         pins=[(152.8, -31.1, 16, -12)]),
    dict(n=37, region="OC", kind="brief",
         headline="Sixers win WBBL",
         brief="Third title, by one wicket.",
         source="ABC", cert="OFFICIAL",
         pins=[(151.2, -33.8, -14, 12)]),
]

# Region counts are derived from the story data itself (single source of
# truth): the count bar, and the story total in the masthead, are computed
# from STORIES, never typed by hand.
REGION_COUNT = {r: sum(1 for s in STORIES if s["region"] == r)
                for r in REGION_ORDER}

# Timeline: (clock or "", place, event). Clock only where a wire stated one.
TIMELINE = [
    ("23:50", "Fujian", "Tunnel fire"),
    ("05:25", "Fujian", "Fire out"),
    ("09:00", "Delhi", "AQI 315"),
    ("AM", "Sumatra", "Toll 867"),
    ("13:17", "Fort Hood", "Hasan dead"),
    ("14:00", "Seoul", "Rival rallies"),
    ("PM", "Reko Diq", "950+ rescued"),
    ("EVE", "Doha", "MI6 speaks"),
    ("NIGHT", "Gaza", "Camps flood"),
    ("", "Abu Dhabi", "Hadjar on pole"),
]

DATE_CHECK = ("Flood tolls at Saturday; Channel deaths confirmed "
              "(BBC/Guardian); tanker mines an IRGC claim, unverified; "
              "F-16 cause unproven; Reko Diq disputed.")
LEGEND = ("OFFICIAL primary source · CONFIRMED 2+ wires · REPORTED one "
          "wire · CLAIM a party's claim, attributed")
CREDITS = ("Sources: AP, Reuters, BBC, Al Jazeera, AFP, The Hindu, "
           "Yonhap, ABC, CNA · THE MORNING ATLAS")


# ---------------------------------------------------------------- scenes
def _bands(cv, x, y, w, h, colours):
    """Horizontal sky bands, top to bottom."""
    n = len(colours)
    for i, c in enumerate(colours):
        cv.rect(x, y + i * h / n, w, h / n + 1, c)


def _figure(cv, x, y, s, skin, shirt, pants):
    """A small standing person, head ~1/7 of height, arms to mid-thigh."""
    head_r = 0.55 * s
    cv.circle(x, y - 6.4 * s, head_r, skin)
    cv.polys([[(x - 1.1 * s, y - 5.6 * s), (x + 1.1 * s, y - 5.6 * s),
               (x + 0.9 * s, y - 2.6 * s), (x - 0.9 * s, y - 2.6 * s)]],
             shirt)
    cv.polys([[(x - 0.9 * s, y - 2.6 * s), (x + 0.9 * s, y - 2.6 * s),
               (x + 0.7 * s, y), (x - 0.7 * s, y)]], pants)
    cv.line(x - 1.0 * s, y - 5.2 * s, x - 1.7 * s, y - 3.0 * s, 0.5 * s, shirt)
    cv.line(x + 1.0 * s, y - 5.2 * s, x + 1.7 * s, y - 3.0 * s, 0.5 * s, shirt)


def scene_floods(cv, x, y, w, h):
    sky = (96, 116, 138)
    _bands(cv, x, y, w, h * 0.52, [(96, 116, 138), (122, 140, 158),
                                   (148, 162, 176)])
    water_y = y + h * 0.52
    cv.rect(x, water_y, w, h * 0.48, (52, 84, 112))
    # rain streaks
    for i in range(46):
        rx = x + (i * 137) % int(w)
        ry = y + (i * 53) % int(h * 0.5)
        cv.line(rx, ry, rx - 6, ry + 16, 2, (190, 205, 218))
    # rooftops poking out of the water
    cv.polys([[(x + 0.06 * w, water_y + 0.30 * h),
               (x + 0.20 * w, water_y - 0.02 * h),
               (x + 0.34 * w, water_y + 0.30 * h)]], (168, 92, 58))
    cv.rect(x + 0.09 * w, water_y + 0.30 * h, 0.22 * w, 0.10 * h,
            (196, 172, 138))
    cv.polys([[(x + 0.42 * w, water_y + 0.34 * h),
               (x + 0.55 * w, water_y + 0.06 * h),
               (x + 0.68 * w, water_y + 0.34 * h)]], (122, 74, 52))
    cv.rect(x + 0.45 * w, water_y + 0.34 * h, 0.20 * w, 0.08 * h,
            (176, 152, 118))
    cv.polys([[(x + 0.74 * w, water_y + 0.28 * h),
               (x + 0.85 * w, water_y + 0.04 * h),
               (x + 0.96 * w, water_y + 0.28 * h)]], (150, 84, 60))
    # roof tile lines and ridge caps, so the roofs read as tiled
    for rx, ry, rw, tone in ((0.13, 0.16, 0.14, (140, 74, 46)),
                             (0.48, 0.22, 0.14, (100, 60, 42)),
                             (0.79, 0.18, 0.11, (126, 68, 48))):
        for t in (0.35, 0.65):
            cv.line(x + rx * w, water_y + (ry + 0.10 * t) * h,
                    x + (rx + rw) * w, water_y + (ry + 0.10 * t) * h,
                    2, tone)
    # floating debris: planks and a barrel riding the surface
    for dx, dy, dl, tone in ((0.10, 0.60, 0.05, (150, 116, 76)),
                             (0.66, 0.66, 0.04, (140, 106, 68)),
                             (0.88, 0.58, 0.045, (150, 116, 76))):
        cv.line(x + dx * w, y + dy * h, x + (dx + dl) * w,
                y + (dy + 0.015) * h, 4, tone)
    cv.circle(x + 0.30 * w, y + 0.90 * h, 0.018 * h, (122, 74, 52))
    # wave lines
    for i, wy in enumerate((0.60, 0.72, 0.84, 0.94)):
        yy = y + wy * h
        pts = []
        for k in range(9):
            px = x + k * w / 8
            py = yy + (6 if k % 2 else -6)
            pts.append((px, py))
        for k in range(8):
            cv.line(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1], 2,
                    (150, 178, 200) if i % 2 == 0 else (120, 152, 178))
    # rescue boat with two people
    bx, by = x + 0.52 * w, water_y + 0.16 * h
    cv.polys([[(bx - 0.16 * w, by), (bx + 0.16 * w, by),
               (bx + 0.12 * w, by + 0.09 * h),
               (bx - 0.12 * w, by + 0.09 * h)]], (214, 96, 40))
    cv.rect(bx - 0.16 * w, by - 0.02 * h, 0.32 * w, 0.02 * h, (168, 62, 26))
    _figure(cv, bx - 0.05 * w, by - 0.01 * h, 7, (196, 158, 120),
            (38, 72, 120), (40, 44, 52))
    _figure(cv, bx + 0.06 * w, by - 0.01 * h, 7, (176, 138, 104),
            (186, 172, 140), (52, 56, 66))
    cv.line(bx + 0.06 * w, by - 0.10 * h, bx + 0.13 * w, by + 0.06 * h, 3,
            (120, 88, 52))
    # wake trailing the boat and ripples at the hull
    for t in (0.0, 0.05, 0.10):
        cv.line(bx - 0.17 * w, by + (0.05 + t) * h,
                bx - (0.24 + t) * w, by + (0.08 + t) * h, 2,
                (150, 178, 200))
    cv.line(bx - 0.13 * w, by + 0.11 * h, bx + 0.13 * w, by + 0.11 * h,
            2, (170, 196, 214))


def scene_gulf(cv, x, y, w, h):
    _bands(cv, x, y, w, h * 0.55, [(232, 214, 178), (226, 202, 168),
                                   (214, 190, 164)])
    sea_y = y + h * 0.55
    cv.rect(x, sea_y, w, h * 0.45, (28, 74, 92))
    # low sun
    cv.circle(x + 0.82 * w, y + 0.16 * h, 0.09 * h, (240, 196, 120))
    # tanker: hull, deck, bridge tower, funnel with smoke
    hx, hy = x + 0.06 * w, sea_y + 0.10 * h
    hw, hh = 0.72 * w, 0.13 * h
    cv.polys([[(hx, hy), (hx + hw, hy), (hx + hw - 0.04 * w, hy + hh),
               (hx + 0.02 * w, hy + hh)]], (122, 52, 40))
    cv.rect(hx, hy + hh - 0.02 * h, hw - 0.02 * w, 0.02 * h, (30, 30, 34))
    cv.rect(hx + 0.05 * w, hy - 0.05 * h, 0.50 * w, 0.05 * h, (150, 142, 128))
    # deck cargo: container boxes and a pipe run along the deck
    for i, tone in enumerate(((168, 84, 60), (70, 110, 130),
                              (120, 128, 90))):
        cv.rect(hx + (0.08 + i * 0.13) * w, hy - 0.10 * h, 0.11 * w,
                0.05 * h, tone)
        cv.line(hx + (0.08 + i * 0.13) * w, hy - 0.075 * h,
                hx + (0.19 + i * 0.13) * w, hy - 0.075 * h, 2,
                (90, 84, 74))
    cv.line(hx + 0.05 * w, hy - 0.015 * h, hx + 0.55 * w, hy - 0.015 * h,
            3, (104, 96, 84))
    # portholes along the hull
    for i in range(9):
        cv.circle(hx + (0.06 + i * 0.075) * w, hy + 0.055 * h, 2.2,
                  (232, 214, 178))
    # bridge tower at the stern
    bx = hx + 0.60 * w
    cv.rect(bx, hy - 0.16 * h, 0.10 * w, 0.16 * h, (232, 228, 218))
    cv.rect(bx + 0.01 * w, hy - 0.14 * h, 0.08 * w, 0.03 * h, (46, 54, 120))
    cv.rect(bx + 0.01 * w, hy - 0.09 * h, 0.08 * w, 0.03 * h, (46, 54, 120))
    # funnel with smoke
    fx = hx + 0.30 * w
    cv.rect(fx, hy - 0.13 * h, 0.06 * w, 0.13 * h, (196, 160, 60))
    cv.rect(fx, hy - 0.13 * h, 0.06 * w, 0.03 * h, (40, 40, 44))
    for i, (sx, sy, sr) in enumerate(((0.0, -0.20, 0.030), (0.03, -0.27, 0.038),
                                      (-0.02, -0.34, 0.045), (0.04, -0.41, 0.05))):
        cv.circle(fx + 0.03 * w + sx * w, hy + sy * h, sr * h,
                  (150, 148, 142) if i % 2 == 0 else (168, 166, 160))
    # naval mines: spiked circles, one burning
    for mx, my, mr in ((0.86, 0.66, 0.045), (0.90, 0.82, 0.035)):
        cx, cy = x + mx * w, y + my * h
        for k in range(8):
            ang = k * math.pi / 4
            cv.line(cx + math.cos(ang) * mr * h * 0.8,
                    cy + math.sin(ang) * mr * h * 0.8,
                    cx + math.cos(ang) * mr * h * 1.5,
                    cy + math.sin(ang) * mr * h * 1.5, 3, (24, 26, 30))
        cv.circle(cx, cy, mr * h, (24, 26, 30))
    # flame on the nearer mine
    fx2, fy2 = x + 0.90 * w, y + 0.82 * h - 0.06 * h
    cv.polys([[(fx2 - 0.03 * w, fy2), (fx2, fy2 - 0.09 * h),
               (fx2 + 0.03 * w, fy2)]], (232, 120, 32))
    cv.polys([[(fx2 - 0.015 * w, fy2), (fx2, fy2 - 0.05 * h),
               (fx2 + 0.015 * w, fy2)]], (248, 196, 80))
    # sun glitter on the water under the low sun, and bow foam
    for i, (gx, gy, gl) in enumerate(((0.78, 0.62, 0.07), (0.80, 0.70, 0.10),
                                      (0.77, 0.79, 0.06), (0.81, 0.88, 0.09),
                                      (0.79, 0.95, 0.05))):
        cv.line(x + gx * w, y + gy * h, x + (gx + gl) * w, y + gy * h,
                2, (214, 190, 150) if i % 2 == 0 else (188, 168, 132))
    for t in (0.0, 0.03, 0.06):
        cv.line(hx + hw - 0.01 * w, hy + hh + (0.01 + t) * h,
                hx + hw + (0.03 + t) * w, hy + hh + (0.02 + t) * h, 2,
                (220, 230, 228))
    # wave lines
    for wy in (0.72, 0.86, 0.96):
        yy = y + wy * h
        for k in range(8):
            px = x + k * w / 8
            cv.line(px, yy + (5 if k % 2 else -5), px + w / 8,
                    yy + (-5 if k % 2 else 5), 2, (96, 138, 152))


def scene_mine(cv, x, y, w, h):
    _bands(cv, x, y, w, h * 0.45, [(216, 226, 232), (228, 222, 200),
                                   (236, 224, 196)])
    # asymmetric desert ridges (irregular, never symmetric triangles):
    # a far ridge, then a nearer ridge with a valley notch, then the plain
    cv.polys([[(x, y + 0.52 * h), (x + 0.10 * w, y + 0.30 * h),
               (x + 0.18 * w, y + 0.42 * h), (x + 0.30 * w, y + 0.22 * h),
               (x + 0.38 * w, y + 0.38 * h), (x + 0.52 * w, y + 0.30 * h),
               (x + 0.66 * w, y + 0.46 * h), (x + 0.80 * w, y + 0.34 * h),
               (x + w, y + 0.48 * h), (x + w, y + 0.62 * h),
               (x, y + 0.62 * h)]], (176, 140, 96))
    cv.polys([[(x, y + 0.62 * h), (x + 0.12 * w, y + 0.52 * h),
               (x + 0.20 * w, y + 0.60 * h), (x + 0.30 * w, y + 0.50 * h),
               (x + 0.36 * w, y + 0.58 * h), (x + 0.48 * w, y + 0.54 * h),
               (x + 0.60 * w, y + 0.60 * h), (x + 0.72 * w, y + 0.52 * h),
               (x + 0.84 * w, y + 0.59 * h), (x + w, y + 0.55 * h),
               (x + w, y + 0.68 * h), (x, y + 0.68 * h)]],
             (188, 152, 104))
    cv.rect(x, y + 0.62 * h, w, h * 0.38, (214, 186, 140))
    # open-pit terraces, right side, with a lit edge on each bench
    for i in range(4):
        ty = y + (0.66 + i * 0.07) * h
        cv.rect(x + (0.62 + i * 0.05) * w, ty, (0.38 - i * 0.05) * w,
                0.05 * h, (150, 112, 70) if i % 2 == 0 else (168, 128, 82))
        cv.line(x + (0.62 + i * 0.05) * w, ty,
                x + (1.0 - i * 0.0) * w, ty, 2, (226, 200, 156))
    # haul truck on the plain: loaded bed, cab, two wheels with hubs,
    # and a small dust plume behind it
    tx, ty = x + 0.44 * w, y + 0.90 * h
    cv.polys([[(tx - 0.09 * w, ty - 0.10 * h), (tx + 0.03 * w, ty - 0.10 * h),
               (tx + 0.02 * w, ty - 0.03 * h), (tx - 0.08 * w, ty - 0.03 * h)]],
             (176, 124, 62))
    cv.line(tx - 0.09 * w, ty - 0.10 * h, tx + 0.03 * w, ty - 0.10 * h, 3,
            (120, 84, 44))
    cv.polys([[(tx + 0.03 * w, ty - 0.075 * h), (tx + 0.075 * w, ty - 0.075 * h),
               (tx + 0.085 * w, ty - 0.03 * h), (tx + 0.03 * w, ty - 0.03 * h)]],
             (238, 232, 218))
    cv.rect(tx + 0.045 * w, ty - 0.068 * h, 0.022 * w, 0.02 * h,
            (46, 54, 120))
    cv.rect(tx - 0.095 * w, ty - 0.03 * h, 0.185 * w, 0.018 * h, (90, 66, 40))
    for wx in (-0.055, 0.055):
        cv.circle(tx + wx * w, ty - 0.008 * h, 0.020 * h, (36, 36, 40))
        cv.circle(tx + wx * w, ty - 0.008 * h, 0.008 * h, (168, 164, 156))
    for i, (dx, dy, dr) in enumerate(((-0.13, -0.05, 0.016),
                                      (-0.16, -0.035, 0.022),
                                      (-0.19, -0.02, 0.028))):
        cv.circle(tx + dx * w, ty + dy * h, dr * h,
                  (216, 196, 158) if i % 2 == 0 else (206, 186, 148))
    # mine camp: low buildings with windows and a door, containers
    cv.rect(x + 0.05 * w, y + 0.70 * h, 0.16 * w, 0.12 * h, (240, 234, 220))
    cv.rect(x + 0.05 * w, y + 0.70 * h, 0.16 * w, 0.025 * h, (120, 96, 66))
    cv.rect(x + 0.07 * w, y + 0.74 * h, 0.03 * w, 0.03 * h, (46, 54, 120))
    cv.rect(x + 0.12 * w, y + 0.74 * h, 0.03 * w, 0.03 * h, (46, 54, 120))
    cv.rect(x + 0.17 * w, y + 0.74 * h, 0.03 * w, 0.03 * h, (46, 54, 120))
    cv.rect(x + 0.24 * w, y + 0.74 * h, 0.12 * w, 0.08 * h, (226, 214, 196))
    cv.rect(x + 0.24 * w, y + 0.74 * h, 0.12 * w, 0.02 * h, (120, 96, 66))
    cv.rect(x + 0.26 * w, y + 0.77 * h, 0.025 * w, 0.025 * h, (46, 54, 120))
    cv.rect(x + 0.31 * w, y + 0.77 * h, 0.025 * w, 0.025 * h, (46, 54, 120))
    cv.rect(x + 0.40 * w, y + 0.78 * h, 0.10 * w, 0.05 * h, (156, 54, 44))
    cv.rect(x + 0.40 * w, y + 0.72 * h, 0.10 * w, 0.05 * h, (34, 92, 138))
    # helicopter, larger and clear of the big number: body, tail boom,
    # main rotor, tail rotor, skids
    hx, hy = x + 0.60 * w, y + 0.36 * h
    cv.polys([[(hx - 0.17 * w, hy), (hx + 0.12 * w, hy - 0.04 * h),
               (hx + 0.19 * w, hy + 0.01 * h), (hx + 0.03 * w, hy + 0.06 * h),
               (hx - 0.15 * w, hy + 0.06 * h)]], (232, 228, 220))
    cv.rect(hx - 0.16 * w, hy - 0.005 * h, 0.07 * w, 0.035 * h,
            (46, 54, 120))
    cv.line(hx + 0.12 * w, hy + 0.01 * h, hx + 0.36 * w, hy - 0.05 * h, 7,
            (200, 196, 188))
    cv.line(hx + 0.35 * w, hy - 0.09 * h, hx + 0.35 * w, hy - 0.01 * h, 5,
            (200, 196, 188))
    cv.line(hx - 0.12 * w, hy - 0.06 * h, hx + 0.19 * w, hy - 0.07 * h, 5,
            (40, 40, 44))
    cv.line(hx - 0.12 * w, hy + 0.06 * h, hx - 0.07 * w, hy + 0.12 * h, 5,
            (40, 40, 44))
    cv.line(hx + 0.12 * w, hy + 0.06 * h, hx + 0.07 * w, hy + 0.12 * h, 5,
            (40, 40, 44))
    # two figures on the ground, waving the helicopter in
    _figure(cv, x + 0.30 * w, y + 0.94 * h, 7, (196, 158, 120),
            (168, 84, 120), (52, 56, 66))
    _figure(cv, x + 0.36 * w, y + 0.94 * h, 7, (176, 138, 104),
            (204, 92, 44), (40, 44, 52))


SCENES = {1: scene_floods, 2: scene_gulf, 3: scene_mine}


# ---------------------------------------------------------------- map
def lonlat_to_map(lon, lat, mx, my, mw, mh):
    """Equirectangular: lon -180..180, lat 85..-60."""
    px = mx + (lon + 180.0) / 360.0 * mw
    py = my + (85.0 - lat) / 145.0 * mh
    return px, py


def draw_map(cv, mx, my, mw, mh):
    # LAND points are already normalized map coordinates (x 0..1 spans
    # lon -180..180, y 0..1 spans lat 85..-60), so they map straight onto
    # the map rectangle; running them through lonlat_to_map again would
    # squash every continent into a blob at the centre.
    for _name, pts in LAND:
        poly = [(mx + nx * mw, my + ny * mh) for nx, ny in pts]
        cv.polys([poly], SAND)
        for i in range(len(poly)):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % len(poly)]
            cv.line(x0, y0, x1, y1, 2, COAST)


def draw_pins(cv, mx, my, mw, mh, stories):
    """Two passes: (1) leader lines + anchor dots, (2) markers last.

    Each story number appears exactly once, on the story's first pin.
    Extra pins of the same story (a flood story spans three countries)
    are drawn as small filled markers in the region colour, no numeral,
    so a number can never be read as two different stories.
    """
    pin_list = []
    for st in stories:
        for j, (lon, lat, dx, dy) in enumerate(st["pins"]):
            ax, ay = lonlat_to_map(lon, lat, mx, my, mw, mh)
            px, py = ax + sc(dx), ay + sc(dy)
            pin_list.append((ax, ay, px, py, st, j == 0))
    for ax, ay, px, py, st, _first in pin_list:
        if abs(px - ax) > 2 or abs(py - ay) > 2:
            cv.line(ax, ay, px, py, 2, (90, 88, 80))
        cv.circle(ax, ay, 4, INK)
    for ax, ay, px, py, st, first in pin_list:
        if not first:
            cv.circle(px, py, sc(6.5), WHITE)
            cv.circle(px, py, sc(4.5), REGION[st["region"]])
            continue
        cv.circle(px, py, sc(10), WHITE)
        cv.ring(px, py, sc(10), sc(2.5), REGION[st["region"]])
        label = str(st["n"])
        cap = sc(11) if len(label) == 1 else sc(9)
        w = cv.text_w(label, cap, "inter_sb")
        cv.text(px - w / 2, py - cap / 2 - sc(1), cap, label, PIN_NAVY,
                "inter_sb")


def draw_count_bar(cv, x, y, w, h):
    total = sum(REGION_COUNT.values())
    # total chip first so the arithmetic is checkable
    chip_w = sc(64)
    cv.rect(x, y, chip_w, h, ACCENT_DK)
    cv.text(x + chip_w / 2, y + sc(2), sc(10), str(total), WHITE,
            "inter_sb", align="center")
    cv.text(x + chip_w / 2, y + sc(12), sc(6), "STORIES", WHITE,
            "inter_r", align="center")
    bx = x + chip_w
    bw = w - chip_w
    cx = bx
    for reg in REGION_ORDER:
        sw = bw * REGION_COUNT[reg] / total
        cv.rect(cx, y, sw, h, REGION[reg])
        cv.text(cx + sw / 2, y + sc(2), sc(10),
                str(REGION_COUNT[reg]), WHITE, "inter_sb", align="center")
        cv.text(cx + sw / 2, y + sc(12), sc(6), REGION_CODE[reg], WHITE,
                "inter_r", align="center")
        cx += sw


# ---------------------------------------------------------------- layout
def draw_frame(cv):
    cv.rect(sc(12), sc(12), sc(1000), sc(5), INK)
    cv.rect(sc(12), sc(1007), sc(1000), sc(5), INK)
    cv.rect(sc(12), sc(12), sc(5), sc(1000), INK)
    cv.rect(sc(1007), sc(12), sc(5), sc(1000), INK)
    cv.hline(sc(20), sc(1004), sc(20), sc(1.5), ACCENT_DK)
    cv.hline(sc(20), sc(1004), sc(1004), sc(1.5), ACCENT_DK)
    cv.vline(sc(20), sc(20), sc(1004), sc(1.5), ACCENT_DK)
    cv.vline(sc(1004), sc(20), sc(1004), sc(1.5), ACCENT_DK)
    for cx, cy in ((12, 12), (1012, 12), (12, 1012), (1012, 1012)):
        cv.diamond(sc(cx), sc(cy), sc(7), ACCENT_DK)


def draw_masthead(cv):
    name = "THE MORNING ATLAS"
    cap = cv.fit_cap(name, sc(44), sc(880), "bitter_b", spacing=1.12)
    cv.text(sc(512), sc(34), cap, name, INK, "bitter_b", spacing=1.12,
            align="center")
    # diamond-chain rule under the nameplate
    y = sc(88)
    cv.hline(sc(30), sc(994), y, sc(2), INK)
    for i in range(21):
        cv.diamond(sc(60 + i * 44), y, sc(4.5), ACCENT)
    cv.diamond(sc(512), y, sc(6), ACCENT_DK)
    cv.text(sc(30), sc(98), sc(19), "SATURDAY 5 DECEMBER 2026", INK,
            "bitter_b")
    cv.text(sc(994), sc(102), sc(10.5),
            "ONE PAGE · WORLD NEWS · " + str(len(STORIES)) + " STORIES",
            GREY, "inter_sb", align="right")


def draw_hero(cv, st, x, y, w):
    scene_h = sc(110)
    SCENES[st["n"]](cv, x, y, w, scene_h)
    num_colour = WHITE if st["n"] == 1 else ACCENT_DK
    cap = cv.fit_cap(st["bignum"], sc(30), sc(150), "bitter_b")
    cv.text(x + sc(10), y + sc(8), cap, st["bignum"], num_colour, "bitter_b")
    cap_label = {1: "DEAD ACROSS ASIA", 2: "TANKERS HIT MINES — IRAN SAYS",
                 3: "RESCUED AT THE MINE"}[st["n"]]
    cv.text(x + sc(10), y + sc(8) + cap + sc(4), sc(8), cap_label,
            num_colour, "inter_sb")
    # region / story chip overlaid on the scene's lower edge
    tag = REGION_NAME[st["region"]] + " · STORY " + str(st["n"])
    tw = cv.text_w(tag, sc(8.5), "inter_sb") + sc(16)
    cv.rect(x, y + scene_h - sc(18), tw, sc(18), REGION[st["region"]])
    cv.text(x + sc(8), y + scene_h - sc(14), sc(8.5), tag, WHITE, "inter_sb")
    hy = y + scene_h + sc(8)
    lines = cv.wrap(st["headline"], sc(18), w, "merriweather_b")
    for i, ln in enumerate(lines[:2]):
        cv.text(x, hy + i * sc(21), sc(18), ln, INK, "merriweather_b")
    by = hy + sc(46)
    blines = cv.wrap(st["brief"], sc(11.5), w, "inter_r")
    for i, ln in enumerate(blines[:3]):
        cv.text(x, by + i * sc(14), sc(11.5), ln, INK, "inter_r")
    wy = by + sc(46)
    cv.text(x, wy, sc(8.5), "WHY IT MATTERS", ACCENT, "inter_sb")
    wlines = cv.wrap(st["why"], sc(10.5), w, "inter_r")
    for i, ln in enumerate(wlines[:2]):
        cv.text(x, wy + sc(11) + i * sc(13), sc(10.5), ln, INK, "inter_r")
    sy = y + sc(252)
    cv.text(x, sy, sc(9), st["source"] + " · ", GREY, "inter_r")
    sw = cv.text_w(st["source"] + " · ", sc(9), "inter_r")
    cv.text(x + sw, sy, sc(9), st["cert"], CERT_COLOUR[st["cert"]],
            "inter_sb")
    return y + sc(270)


def draw_secondary(cv, stories, x, y, w):
    cv.text(x, y, sc(9), "ALSO TODAY", ACCENT, "inter_sb")
    yy = y + sc(14)
    pitch = sc(28)
    for i, st in enumerate(stories):
        iy = yy + i * pitch
        cv.circle(x + sc(9), iy + sc(7), sc(8.5), REGION[st["region"]])
        cv.text(x + sc(9), iy + sc(1.5), sc(9), str(st["n"]), WHITE,
                "inter_sb", align="center")
        # headline left, certainty right-aligned; brief + source on line 2
        cert_w = cv.text_w(st["cert"], sc(9.5), "inter_sb")
        cap = cv.fit_cap(st["headline"], sc(12.5),
                         w - sc(24) - cert_w - sc(8), "inter_sb")
        cv.text(x + sc(24), iy, cap, st["headline"], INK, "inter_sb")
        cv.text(x + w - cert_w, iy + sc(2), sc(9.5), st["cert"],
                CERT_COLOUR[st["cert"]], "inter_sb")
        src_w = cv.text_w(st["source"], sc(9), "inter_r")
        brief = cv.trunc(st["brief"], sc(10.5),
                         w - sc(24) - src_w - sc(8), "inter_r")
        cv.text(x + sc(24), iy + sc(14), sc(10.5), brief, INK, "inter_r")
        cv.text(x + w - src_w, iy + sc(14), sc(9), st["source"], GREY,
                "inter_r")
        if i < len(stories) - 1:
            cv.hline(x, x + w, iy + sc(24), sc(1), LINE)


def draw_bottom(cv, stories, cols_x, y, w):
    cv.hline(sc(30), sc(994), y, sc(1.5), INK)
    cv.text(sc(30), y + sc(5), sc(9), "MORE OF THE DAY", ACCENT, "inter_sb")
    yy = y + sc(20)
    pitch = sc(28)
    per = [9, 9, 8]
    idx = 0
    for c, cx in enumerate(cols_x):
        for i in range(per[c]):
            st = stories[idx]
            idx += 1
            iy = yy + i * pitch
            cv.rect(cx, iy + sc(1), sc(3), sc(20), REGION[st["region"]])
            # headline left, certainty right-aligned; brief + source on line 2
            cert_w = cv.text_w(st["cert"], sc(9), "inter_sb")
            cap = cv.fit_cap(str(st["n"]) + ". " + st["headline"], sc(12),
                             w - sc(10) - cert_w - sc(8), "merriweather_b")
            cv.text(cx + sc(10), iy, cap,
                    str(st["n"]) + ". " + st["headline"], INK,
                    "merriweather_b")
            cv.text(cx + w - cert_w, iy + sc(2), sc(9), st["cert"],
                    CERT_COLOUR[st["cert"]], "inter_sb")
            src_w = cv.text_w(st["source"], sc(9), "inter_r")
            brief = cv.trunc(st["brief"], sc(10),
                             w - sc(10) - src_w - sc(8), "inter_r")
            cv.text(cx + sc(10), iy + sc(14.5), sc(10), brief, INK,
                    "inter_r")
            cv.text(cx + w - src_w, iy + sc(14.5), sc(9), st["source"],
                    GREY, "inter_r")
            if i < per[c] - 1:
                cv.hline(cx, cx + w, iy + sc(26), sc(1), LINE)


def draw_footer(cv, y):
    cv.text(sc(30), y, sc(9), "THE DAY IN TIME", ACCENT, "inter_sb")
    for row in range(2):
        yy = y + sc(12) + row * sc(13)
        for col in range(5):
            t, place, ev = TIMELINE[row * 5 + col]
            tx = sc(30 + col * 193)
            if t:
                cv.text(tx, yy, sc(9.5), t, ACCENT_DK, "inter_sb")
                tw = cv.text_w(t, sc(9.5), "inter_sb")
                cv.text(tx + tw + sc(5), yy, sc(9.5),
                        place + " — " + ev, INK, "inter_r")
            else:
                cv.text(tx, yy, sc(9.5), place + " — " + ev, INK, "inter_r")
    fy = y + sc(38)
    cv.hline(sc(30), sc(994), fy, sc(1), LINE)
    cv.text(sc(30), fy + sc(5), sc(9), "DATE CHECK  " + DATE_CHECK, INK,
            "inter_r")
    ly = fy + sc(19)
    cv.text(sc(30), ly, sc(9), LEGEND, GREY, "inter_r")
    cv.text(sc(994), ly + sc(13), sc(9), CREDITS, GREY, "inter_r",
            align="right")


def build():
    # mechanical checks before drawing: numbers, counts and pins all
    # derive from STORIES, so assert the data itself is coherent.
    nums = [s["n"] for s in STORIES]
    assert nums == list(range(1, len(STORIES) + 1)), \
        "story numbers must run 1..N with no gaps or duplicates"
    assert sum(REGION_COUNT.values()) == len(STORIES), \
        "region counts must sum to the number of printed stories"
    assert all(len(s["pins"]) >= 1 for s in STORIES), \
        "every story needs at least one map pin"
    assert all(s["cert"] in CERT_COLOUR for s in STORIES)
    heroes = [s for s in STORIES if s["kind"] == "hero"]
    secondary = [s for s in STORIES if s["kind"] == "secondary"]
    briefs = [s for s in STORIES if s["kind"] == "brief"]
    assert len(heroes) == 3 and len(secondary) == 8 and len(briefs) == 26

    cv = Canvas(W * S, H * S, PAPER)
    draw_frame(cv)
    draw_masthead(cv)

    hx = [sc(30), sc(358), sc(686)]
    for st, x in zip(heroes, hx):
        draw_hero(cv, st, x, sc(126), sc(308))

    map_x, map_y, map_w, map_h = sc(30), sc(402), sc(536), sc(216)
    draw_map(cv, map_x, map_y, map_w, map_h)
    draw_pins(cv, map_x, map_y, map_w, map_h, STORIES)
    draw_count_bar(cv, map_x, sc(620), map_w, sc(20))
    draw_secondary(cv, secondary, sc(586), sc(402), sc(408))

    draw_bottom(cv, briefs, [sc(30), sc(358), sc(686)], sc(644), sc(308))
    draw_footer(cv, sc(918))
    return cv.downscale2x()


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", ".")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    img = build()
    n = img.save_png(path)
    print("wrote", path, n, "bytes,", img.w, "x", img.h)


if __name__ == "__main__":
    main()
