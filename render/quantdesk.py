#!/usr/bin/env python3
"""QUANT·DESK — animated terminal dashboard (portrait 1080x1440, 30 fps).

Deterministic frame sequence -> ffmpeg MP4. All figures are simulated
(the status bar says so). Visual language: phosphor-green CRT terminal.
"""
import math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, DUR = 1080, 1440, 30, 9.0
NFRAMES = int(FPS * DUR)
OUT = "/home/albert/.hermes/cache/scratch/desk"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONOB = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
MARGIN = 46
CHARW = 0.6018  # DejaVu Sans Mono advance per pt

GREEN = (57, 255, 136)
GREEN_D = (26, 112, 66)
GREEN_M = (92, 206, 146)
AMBER = (255, 178, 26)
RED = (255, 74, 62)
WHITE = (216, 246, 230)
DIM = (118, 148, 134)
FAINT = (62, 84, 74)
BG = (5, 8, 10)

f_hdr = ImageFont.truetype(MONOB, 25)
f_big = ImageFont.truetype(MONOB, 68)
f_md = ImageFont.truetype(MONOB, 24)
f_sm = ImageFont.truetype(MONO, 20)
f_xs = ImageFont.truetype(MONO, 17)

BASE = 352.46
START = 352.46


# ---------------------------------------------------------------- timeline
def build_equity():
    """Dollar equity curve, one point per frame-ish step (240 samples)."""
    rng = random.Random(11)
    v, pts = START, []
    for i in range(240):
        v += 0.34 + rng.gauss(0, 2.4)
        if 120 <= i < 133:
            v += 4.6                      # warm run
        if i == 133:
            v += 62.0                     # the big fill
        if i == 176:
            v -= 19.5                     # the VETO cost
        pts.append(v)
    return pts


EQ = build_equity()
LO, HI = min(EQ), max(EQ)


def pnl_at(t):
    i = min(239, int(t / DUR * 239))
    return EQ[i] - START


def eq_at(t):
    i = min(239, int(t / DUR * 239))
    return EQ[i]


LOG = [
    (0.30, "scout",    "scan  #4128  +118 pairs  lp>25k ok", GREEN_M),
    (0.85, "filter",   "drop  7  dev_hold 41%  mint_auth on", AMBER),
    (1.40, "analyst",  "score 82  flow z=3.1  holders 1.2k", GREEN_M),
    (1.95, "risk",     "gates  ok  liq 68k  slip<=0.8%", GREEN),
    (2.50, "executor", "open  LONG  $120  @ 0.00413  jito", GREEN),
    (3.15, "scout",    "scan  #4151  +143 pairs  skip 2", GREEN_M),
    (3.75, "logger",   "row   119  pnl +1.8%  hold 84s", DIM),
    (4.35, "executor", "close LONG  +$28.64  fill 0.00426", GREEN),
    (5.05, "analyst",  "score 94  flow z=4.8  top100 31%", GREEN_M),
    (5.55, "risk",     "warn  top10 hold 31%  size 0.5x", AMBER),
    (6.10, "executor", "open  LONG  $60  @ 0.00982  jito", GREEN),
    (6.65, "risk",     "VETO  mint freeze auth  ->  drop", RED),
    (7.20, "scout",    "scan  #4203  +161 pairs  dev_new 12", GREEN_M),
    (7.80, "logger",   "session  9 trades  6w/3l  fees $4.1", DIM),
]

AGENTS = [
    ("scout",    lambda t: f"{338 + int(t * 17)} pairs",  "12 ms"),
    ("filter",   lambda t: f"{41 + int(t * 1.6)} passed", "8 ms"),
    ("analyst",  lambda t: f"{7 + int(t * 0.6)} scored",  "41 ms"),
    ("executor", lambda t: f"{2 + (1 if 2.5 < t < 4.5 else 0)} open", "3 ms"),
    ("risk",     lambda t: f"{1 if t > 6.6 else 0} veto", "2 ms"),
    ("logger",   lambda t: f"{118 + int(t * 2.2)} rows",  "1 ms"),
]

TAPE = [("SOL", "214.82", "+2.41%", True), ("BTC", "96,412", "+1.12%", True),
        ("ETH", "3,846.5", "+0.84%", True), ("JUP", "0.9213", "-1.37%", False),
        ("WIF", "2.418", "+6.92%", True), ("BONK", "0.0000312", "-2.05%", False),
        ("PYTH", "0.4187", "+0.61%", True), ("RAY", "5.284", "+3.15%", True)]


def fmt_clock(t):
    s = 7 + t
    return f"12:41:{int(s):02d}" if s < 60 else "12:42:00"


def rule(d, y, c=GREEN_D, w=1, dotted=False):
    if dotted:
        for x in range(MARGIN, W - MARGIN, 4):
            d.line([(x, y), (x + 1, y)], fill=c, width=w)
    else:
        d.line([(MARGIN, y), (W - MARGIN, y)], fill=c, width=w)


def spark(d, x0, y0, w, h, series, upto, color):
    n = len(series)
    k = max(2, int(n * upto))
    vals = series[:k]
    lo, hi = min(vals), max(vals)
    rng = max(1.0, hi - lo)
    step = w / (n - 1)
    pts = [(x0 + i * step, y0 + h - (v - lo) / rng * h) for i, v in enumerate(vals)]
    poly = pts + [(pts[-1][0], y0 + h), (pts[0][0], y0 + h)]
    d.polygon(poly, fill=(9, 30, 20))
    d.line(pts, fill=color, width=3, joint="curve")
    d.ellipse([pts[-1][0] - 5, pts[-1][1] - 5, pts[-1][0] + 5, pts[-1][1] + 5], fill=color)


def bar(d, x, y, w, h, frac, color, bg=(15, 28, 23)):
    d.rectangle([x, y, x + w, y + h], fill=bg)
    d.rectangle([x, y, x + max(0, int(w * frac)), y + h], fill=color)


def render(t):
    img = Image.new("RGB", (W, H), BG)
    glow = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    g = ImageDraw.Draw(glow)
    dx, dy = int(1.4 * math.sin(t * 0.9)), int(1.1 * math.sin(t * 1.3 + 1))

    def T(xy, s, font, fill, anchor="la", gcol=None):
        d.text((xy[0] + dx, xy[1] + dy), s, font=font, fill=fill, anchor=anchor)
        if gcol:
            g.text((xy[0] + dx, xy[1] + dy), s, font=font, fill=gcol, anchor=anchor)

    # ---------- header
    T((MARGIN, 38), "▌ QUANT·DESK", f_hdr, GREEN, gcol=(18, 88, 48))
    T((MARGIN + 248, 43), "sol-perp · six agents · hard handoffs", f_xs, DIM)
    T((W - MARGIN, 41), "sim · illustrative", f_xs, AMBER, anchor="ra")
    rule(d, 90)

    blink = int(t * 2) % 2 == 0
    T((MARGIN, 106), "●", f_sm, GREEN if blink else GREEN_D)
    T((MARGIN + 24, 105), "live", f_xs, DIM)
    T((MARGIN + 92, 106), "●", f_sm, GREEN)
    T((MARGIN + 116, 105), "jito", f_xs, DIM)
    T((MARGIN + 186, 106), "●", f_sm, AMBER if t > 6.6 else GREEN)
    T((MARGIN + 210, 105), "rpc 18ms", f_xs, DIM)
    T((W - MARGIN, 102), fmt_clock(t), f_md, WHITE, anchor="ra")
    rule(d, 140, (17, 38, 29), dotted=True)

    # ---------- P&L
    p = pnl_at(t)
    up = p >= 0
    col = GREEN if up else RED
    T((MARGIN, 164), "NET P&L · SESSION", f_xs, DIM)
    T((MARGIN, 186), f"{'+' if up else '-'}${abs(p):,.2f}", f_big, col,
      gcol=(22, 116, 66) if up else (104, 24, 20))
    T((MARGIN, 264), f"{p / BASE * 100:+.2f}%   vs ${BASE:,.2f} start", f_sm, GREEN_M)
    T((W - MARGIN, 196), f"24h  +{18.4 + p * 0.06:,.2f}%", f_md, GREEN, anchor="ra")
    T((W - MARGIN, 228), f"eq ${eq_at(t):,.2f}", f_xs, DIM, anchor="ra")

    spark(d, MARGIN, 306, W - 2 * MARGIN, 118, EQ, min(1.0, 0.16 + t / DUR * 0.96), col)
    T((MARGIN, 434), "equity · last 60 min", f_xs, FAINT)
    T((W - MARGIN, 434), f"{len([l for l in LOG if t >= l[0]])} events", f_xs, FAINT, anchor="ra")
    rule(d, 466)

    # ---------- agents
    T((MARGIN, 480), "AGENTS", f_sm, WHITE)
    T((W - MARGIN, 482), "6 / 6 up", f_xs, GREEN, anchor="ra")
    y = 516
    for i, (name, val, lat) in enumerate(AGENTS):
        active = (int(t * 3.0 + i) % 6 == 0)
        c = AMBER if active else GREEN
        T((MARGIN, y), "●", f_sm, c)
        T((MARGIN + 26, y - 2), name.ljust(9), f_sm, AMBER if active else WHITE)
        T((MARGIN + 186, y - 2), val(t), f_sm, GREEN_M)
        T((MARGIN + 400, y - 2), lat, f_xs, FAINT)
        bar(d, MARGIN + 480, y + 4, 460, 6,
            0.16 + 0.72 * abs(math.sin(t * 1.7 + i * 0.9)), GREEN_D if not active else AMBER)
        y += 33
    rule(d, 726)

    # ---------- log
    T((MARGIN, 740), "LOG", f_sm, WHITE)
    T((W - MARGIN, 742), "agent handoffs", f_xs, FAINT, anchor="ra")
    vis = [l for l in LOG if t >= l[0]][-8:]
    y = 776
    for tt, who, msg, c in vis:
        T((MARGIN, y), fmt_clock(tt), f_xs, FAINT)
        T((MARGIN + 92, y), who.ljust(9), f_xs, RED if c is RED else GREEN_M)
        T((MARGIN + 200, y), msg, f_xs, c)
        y += 29
    if vis:
        last = vis[-1]
        typed = last[2][: max(0, int((t - last[0]) * 95))]
        if len(typed) < len(last[2]):
            yl = 776 + 29 * (len(vis) - 1)
            T((MARGIN + 200, yl), typed, f_xs, last[3])
            if int(t * 6) % 2 == 0:
                wpx = int(len(typed) * f_xs.size * CHARW)
                d.rectangle([MARGIN + 201 + wpx, yl + 2, MARGIN + 209 + wpx, yl + 19], fill=GREEN)
    rule(d, 1024, (17, 38, 29), dotted=True)

    # ---------- market tape
    T((MARGIN, 1038), "TAPE", f_xs, FAINT)
    tape_y = 1064
    off = int(t * 46) % 1400
    x = MARGIN - off
    for _ in range(2):
        for sym, px, ch, good in TAPE:
            if -260 < x < W:
                T((x, tape_y), sym.ljust(5), f_xs, WHITE)
                T((x + 74, tape_y), px, f_xs, GREEN_M)
                T((x + 196, tape_y), ch, f_xs, GREEN if good else RED)
            x += 268
    # second tape row, opposite direction
    off2 = int(t * 34) % 1400
    x = MARGIN - 1400 + off2
    tape_y2 = 1094
    for _ in range(2):
        for sym, px, ch, good in reversed(TAPE):
            if -260 < x < W:
                T((x, tape_y2), sym.ljust(5), f_xs, FAINT)
                T((x + 74, tape_y2), px, f_xs, FAINT)
                T((x + 196, tape_y2), ch, f_xs, (40, 120, 80) if good else (120, 46, 40))
            x += 268

    # ---------- exposure gauge
    rule(d, 1140)
    T((MARGIN, 1156), "EXPOSURE", f_xs, FAINT)
    expo = 0.28 + 0.42 * abs(math.sin(t * 0.55))
    bar(d, MARGIN + 120, 1158, 780, 10, expo, GREEN_D)
    T((W - MARGIN, 1156), f"{expo * 100:.0f}% of book", f_xs, GREEN_M, anchor="ra")

    T((MARGIN, 1192), "gross  $182", f_xs, FAINT)
    T((MARGIN + 190, 1192), "net  $118", f_xs, FAINT)
    T((MARGIN + 360, 1192), "max dd  -3.6%", f_xs, FAINT)
    T((W - MARGIN, 1192), "slip avg 0.42%", f_xs, FAINT, anchor="ra")

    # ---------- footer
    rule(d, 1240)
    trades = 6 + (1 if t > 4.35 else 0) + (1 if t > 6.10 else 0) + (1 if t > 7.8 else 0)
    hit = 75 - (5 if t > 6.7 else 0)
    T((MARGIN, 1262), f"trades {trades}", f_xs, DIM)
    T((MARGIN + 140, 1262), f"hit {hit}%", f_xs, GREEN_M)
    T((MARGIN + 262, 1262), "avg hold 4.2m", f_xs, DIM)
    T((MARGIN + 432, 1262), "fees $4.10", f_xs, DIM)
    T((W - MARGIN, 1262), "paper", f_xs, AMBER, anchor="ra")

    T((MARGIN, 1300), "session", f_xs, FAINT)
    T((W - MARGIN, 1300), f"{int(t / DUR * 100)}%", f_xs, FAINT, anchor="ra")
    bar(d, MARGIN, 1322, W - 2 * MARGIN, 4, t / DUR, GREEN_D)

    T((MARGIN, 1362), "QUANT·DESK  v0.4.1  ·  local  ·  read-only feed  ·  no keys", f_xs, (34, 48, 42))

    # ---------- CRT post
    a = np.asarray(img, dtype=np.int16)
    a[::3] = (a[::3] * 0.84).astype(np.int16)
    img = Image.fromarray(a.clip(0, 255).astype(np.uint8))

    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.30, -H * 0.22, W * 1.30, H * 1.22], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(170))
    img = Image.composite(img, Image.new("RGB", (W, H), (0, 0, 0)), vig)

    bloom = glow.filter(ImageFilter.GaussianBlur(6))
    arr = np.asarray(img, dtype=np.int16) + (np.asarray(bloom, dtype=np.int16) * 0.55).astype(np.int16)
    img = Image.fromarray(arr.clip(0, 255).astype(np.uint8))

    f = 0.975 + 0.025 * math.sin(t * 19.0)
    return img.point(lambda v: int(v * f))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        for tt in (0.6, 3.0, 6.9):
            render(tt).save(f"{OUT}/test_{tt:.1f}.png")
        print("test frames ok")
    else:
        for i in range(NFRAMES):
            render(i / FPS).save(f"{OUT}/f{i:04d}.png")
            if i % 45 == 0:
                print("frame", i, flush=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                        "-i", f"{OUT}/f%04d.png", "-c:v", "libx264", "-preset", "slow",
                        "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        "/home/albert/.hermes/cache/scratch/quantdesk.mp4"], check=True)
        print("done")
