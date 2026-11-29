#!/usr/bin/env python3
"""World news, 29 November 2026 -- one-image newspaper front page.

Draws THE WORLD front page for Sunday 29 November 2026 with a tiny
5x7 bitmap font and a hand-built PNG writer. Standard library only,
no network, no clock, no randomness: running it twice writes the
exact same bytes to /output/entry.png.
"""

import binascii
import hashlib
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024
PAPER = (252, 250, 246)
INK = (22, 22, 22)
SOFT = (104, 104, 104)
EMBER = (178, 72, 24)
DARK = (28, 28, 30)

# 5x7 font. Each glyph is seven rows; each row is a 5-bit number whose
# most significant bit is the leftmost pixel. One line per glyph.
FONT = {
    "A": (14, 17, 17, 31, 17, 17, 17),
    "B": (30, 17, 17, 30, 17, 17, 30),
    "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 21, 19, 17, 17, 17),
    "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "Q": (14, 17, 17, 17, 21, 18, 13),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4),
    "W": (17, 17, 17, 21, 21, 27, 17),
    "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "Z": (31, 1, 2, 4, 8, 16, 31),
    "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 6, 8, 16, 31),
    "3": (31, 2, 4, 2, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 30, 1, 1, 17, 14),
    "6": (6, 8, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 2, 12),
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 12, 12),
    ",": (0, 0, 0, 0, 12, 4, 8),
    "-": (0, 0, 0, 14, 0, 0, 0),
    "'": (4, 4, 8, 0, 0, 0, 0),
    "!": (4, 4, 4, 4, 4, 0, 4),
    "?": (14, 17, 1, 2, 4, 0, 4),
    ":": (0, 12, 12, 0, 12, 12, 0),
    ";": (0, 12, 12, 0, 12, 4, 8),
    "(": (2, 4, 8, 8, 8, 4, 2),
    ")": (8, 4, 2, 2, 2, 4, 8),
    "/": (1, 2, 2, 4, 8, 8, 16),
    "%": (25, 26, 2, 4, 8, 11, 19),
    "&": (12, 18, 20, 8, 21, 18, 13),
    "$": (4, 15, 20, 14, 5, 30, 4),
    "#": (10, 10, 31, 10, 31, 10, 10),
    "+": (0, 4, 4, 31, 4, 4, 0),
    "=": (0, 0, 31, 0, 31, 0, 0),
    '"': (10, 10, 10, 0, 0, 0, 0),
    "*": (0, 4, 21, 14, 21, 4, 0),
    "_": (0, 0, 0, 0, 0, 0, 31),
    "<": (2, 4, 8, 16, 8, 4, 2),
    ">": (8, 4, 2, 1, 2, 4, 8),
}

BLANK = (0, 0, 0, 0, 0, 0, 0)


def glyph_rows(ch):
    return FONT.get(ch, BLANK)


def text_span(text, scale):
    return len(text) * 6 * scale


class Sheet:
    def __init__(self):
        self.buf = bytearray(W * H * 3)
        for i in range(0, len(self.buf), 3):
            self.buf[i] = PAPER[0]
            self.buf[i + 1] = PAPER[1]
            self.buf[i + 2] = PAPER[2]

    def dot(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            o = (y * W + x) * 3
            self.buf[o] = color[0]
            self.buf[o + 1] = color[1]
            self.buf[o + 2] = color[2]

    def block(self, x, y, w, h, color):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.dot(xx, yy, color)

    def rule(self, x, y, w, color=INK, thick=2):
        self.block(x, y, w, thick, color)

    def stamp(self, ch, x, y, scale, color):
        rows = glyph_rows(ch)
        for r in range(7):
            bits = rows[r]
            for c in range(5):
                if (bits >> (4 - c)) & 1:
                    self.block(x + c * scale, y + r * scale, scale, scale, color)

    def typeset(self, text, x, y, scale, color=INK):
        cx = x
        for ch in text.upper():
            self.stamp(ch, cx, y, scale, color)
            cx += 6 * scale
        return cx

    def centred(self, text, y, scale, color=INK):
        x = (W - text_span(text, scale)) // 2
        return self.typeset(text, x, y, scale, color)

    def wrap_lines(self, text, scale, max_w):
        words = text.upper().split(" ")
        lines = []
        cur = ""
        for wd in words:
            trial = wd if not cur else cur + " " + wd
            if text_span(trial, scale) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines

    def para(self, text, x, y, scale, max_w, color=INK, gap=4):
        for ln in self.wrap_lines(text, scale, max_w):
            self.typeset(ln, x, y, scale, color)
            y += 7 * scale + gap
        return y


def draw_dome(sheet, x0, y0, w, h):
    """Parliament dome inside the box (x0, y0, w, h)."""
    sheet.block(x0, y0, w, h, PAPER)
    sheet.block(x0, y0, w, 2, INK)
    sheet.block(x0, y0 + h - 2, w, 2, INK)
    sheet.block(x0, y0, 2, h, INK)
    sheet.block(x0 + w - 2, y0, 2, h, INK)
    cx = x0 + w // 2
    base = y0 + h - 46
    # Dome: filled semicircle, radius 132, sitting on the drum.
    radius = 132
    top = base - radius
    for yy in range(top, base):
        dy = base - yy
        half = int(math.sqrt(radius * radius - dy * dy))
        sheet.block(cx - half, yy, half * 2, 1, INK)
    # Dome ribs: thin paper lines over the dome.
    for off in (-88, -44, 0, 44, 88):
        for yy in range(top + 6, base):
            dy = base - yy
            half = int(math.sqrt(radius * radius - dy * dy))
            if abs(off) < half - 2:
                sheet.block(cx + off, yy, 2, 1, PAPER)
    # Flag pole and flag on the dome tip.
    sheet.block(cx - 1, top - 34, 2, 34, INK)
    sheet.block(cx + 1, top - 34, 26, 14, EMBER)
    # Drum under the dome.
    sheet.block(cx - 96, base - 34, 192, 34, PAPER)
    sheet.block(cx - 96, base - 34, 192, 2, INK)
    sheet.block(cx - 96, base, 192, 2, INK)
    # Colonnade: six columns across the front.
    col_w = 16
    col_h = 96
    col_y = base - 6
    span = 560
    start = cx - span // 2
    for i in range(6):
        col_x = start + i * (span // 5) - col_w // 2
        sheet.block(col_x, col_y - col_h, col_w, col_h, INK)
        sheet.block(col_x - 4, col_y - col_h - 6, col_w + 8, 6, INK)
    # Dark ground strip with the ember caption.
    sheet.block(x0 + 2, y0 + h - 44, w - 4, 42, DARK)
    sheet.centred("UNITY TALK IN JERUSALEM", y0 + h - 36, 2, EMBER)


def build_page():
    s = Sheet()
    mx = 36
    cw = W - 2 * mx

    # Masthead.
    s.centred("THE WORLD", 26, 7)
    s.rule(mx, 92, cw, INK, 3)
    s.centred("SUNDAY, 29 NOVEMBER 2026", 106, 2, SOFT)
    s.rule(mx, 128, cw, INK, 2)

    # Lead headline, two lines.
    y = 146
    for ln in s.wrap_lines(
        "NETANYAHU OFFERS EISENKOT FIRST TURN IN UNITY DEAL", 3, cw
    ):
        s.centred(ln, y, 3)
        y += 7 * 3 + 6

    # Lead picture.
    pic_y = y + 8
    draw_dome(s, mx, pic_y, cw, 296)
    y = pic_y + 296

    # Rule, then two columns of second stories.
    s.rule(mx, y + 12, cw, INK, 2)
    y += 28
    col_w = 460
    left_x = mx
    right_x = mx + 492
    row_y = y
    y = s.para(
        "GAZA: ISRAELI STRIKE KILLS TWO MSF STAFF",
        left_x, y, 2, col_w, INK, 5,
    )
    y = s.para(
        "TWO AID WORKERS DEAD AFTER A STRIKE IN GAZA, THE MEDICAL CHARITY SAYS.",
        left_x, y, 1, col_w, SOFT, 3,
    )
    y2 = s.para(
        "KYIV VOWS TO DEMOLISH KERCH BRIDGE",
        right_x, row_y, 2, col_w, INK, 5,
    )
    y2 = s.para(
        "UKRAINE CALLS THE SPAN A MILITARY TARGET AS DRONES HIT KYIV AND KREMENCHUK.",
        right_x, y2, 1, col_w, SOFT, 3,
    )
    y = max(y, y2) + 10

    # Second row of stories.
    s.rule(mx, y, cw, INK, 2)
    y += 16
    row_y = y
    y = s.para(
        "TAIWAN VOTES AS CHINA SENDS WARPLANES",
        left_x, y, 2, col_w, INK, 5,
    )
    y = s.para(
        "CHIANG WAN-AN RE-ELECTED TAIPEI MAYOR AS VOTERS GO TO THE POLLS.",
        left_x, y, 1, col_w, SOFT, 3,
    )
    y2 = s.para(
        "AFGHAN SCHOOL BLAST KILLS 7, HURTS 100",
        right_x, row_y, 2, col_w, INK, 5,
    )
    y2 = s.para(
        "AT LEAST SEVEN DEAD AND ABOUT 100 HURT IN KUNAR, OFFICIALS SAY.",
        right_x, y2, 1, col_w, SOFT, 3,
    )
    y = max(y, y2) + 10

    # Full-width market story.
    s.rule(mx, y, cw, INK, 2)
    y += 16
    s.centred("BLACK FRIDAY: US ONLINE SPEND HITS RECORD $13.1BN", y, 2)
    y += 7 * 2 + 8
    s.centred("AMERICANS SPENT $13.1BN ONLINE, UP 11% ON LAST YEAR.", y, 1, SOFT)
    y += 7 + 16

    # Briefs.
    s.rule(mx, y, cw, INK, 2)
    y += 14
    s.centred("ALSO TODAY", y, 2)
    y += 7 * 2 + 12
    briefs_l = [
        "TRUMP TOKEN DOWN 50%",
        "MAN UTD THRASHED 4-0 BY BRENTFORD",
        "AMAZON STAFF STRIKE IN 20 COUNTRIES",
        "SAUDIS DOWN HOUTHI MISSILE AT RIYADH",
    ]
    briefs_r = [
        "ARGENTINA FALKLANDS OIL BID REJECTED",
        "6.7 QUAKE HITS KAMCHATKA",
        "US SEIZES SHIP IN IRAN EMBARGO BUST",
        "MYANMAR STRIKES KILL AT LEAST 30",
    ]
    for i in range(4):
        s.typeset("- " + briefs_l[i], left_x, y, 1, INK)
        s.typeset("- " + briefs_r[i], right_x, y, 1, INK)
        y += 12

    # Footer.
    s.rule(mx, y + 8, cw, INK, 2)
    s.centred("THE WORLD - ONE IMAGE, ONE DAY", y + 20, 1, SOFT)
    return s


def _chunk(kind, data):
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
    )


def save_png(path, sheet):
    raw = bytearray()
    for yy in range(H):
        raw.append(0)
        raw += sheet.buf[yy * W * 3:(yy + 1) * W * 3]
    blob = zlib.compress(bytes(raw), 6)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", blob)
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = "/output"
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, "entry.png")
    page = build_page()
    size = save_png(target, page)
    with open(target, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    print("wrote %s (%d bytes) sha256=%s" % (target, size, digest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
