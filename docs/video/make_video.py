"""25-second introductory video of the live SwaraVeda website.

Takes the screenshots made by capture.js (real pages of swara-veda.vercel.app,
captured at 2x), moves a camera over them inside a browser window, explains each
feature with on-screen captions (no voice-over), and lays the original music
from make_music.py underneath. Scene changes fall on the music's beats (96 BPM).

usage: python make_video.py SHOTS_DIR MUSIC.wav OUT.mp4 [--preview T1,T2,...]
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SHOTS, MUSIC, OUT = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
PREVIEW = [float(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 and sys.argv[4] == "--preview" else None

W, H, FPS, DUR = 1920, 1080, 30, 25.0
BEAT = 60 / 96
NAVY, BLUE, SAFFRON, INK, GREY = (31, 58, 104), (35, 64, 176), (200, 105, 28), (27, 27, 31), (85, 86, 92)
OTHER_BAR = (84, 104, 168)  # validated against the cream surface with the chosen saffron bar

INTER = "/usr/share/fonts/opentype/inter/"
CAL = "/usr/share/fonts/truetype/crosextra/"


def font(name, size):
    return ImageFont.truetype(name, size)


F_KICK = font(INTER + "Inter-SemiBold.otf", 21)
F_TITLE = font(INTER + "InterDisplay-Bold.otf", 52)
F_SUB = font(INTER + "Inter-Regular.otf", 27)
F_URL = font(INTER + "Inter-Medium.otf", 19)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def spaced(draw, xy, text, f, fill, spacing=3):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + spacing
    return x


def spaced_len(draw, text, f, spacing=3):
    return sum(draw.textlength(ch, font=f) + spacing for ch in text) - spacing


def shadowed(size, radius, blur, alpha, offset=(0, 12), pad=60):
    """RGBA image: a soft shadow of a rounded rectangle of `size`, padded by `pad`."""
    w, h = size
    img = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((pad + offset[0], pad + offset[1], pad + w + offset[0], pad + h + offset[1]), radius, fill=int(255 * alpha))
    m = m.filter(ImageFilter.GaussianBlur(blur))
    img.putalpha(m)
    return img


# ---------------------------------------------------------------- background
def make_background():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.zeros((H, W, 3), np.float32)
    top, bottom = np.array([246, 241, 233], np.float32), np.array([234, 227, 216], np.float32)
    k = (y / H)[..., None]
    base[:] = top * (1 - k) + bottom * k
    for (cx, cy, r, col, a) in ((180, 120, 700, SAFFRON, 0.10), (1780, 980, 800, BLUE, 0.07)):
        d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / r
        g = (np.clip(1 - d, 0, 1) ** 2 * a)[..., None]
        base = base * (1 - g) + np.array(col, np.float32) * g
    noise = np.random.default_rng(3).normal(0, 2.2, (H, W, 1)).astype(np.float32)
    return Image.fromarray(np.clip(base + noise, 0, 255).astype(np.uint8))


BG = make_background()

# ---------------------------------------------------------------- browser window
CW, CH, BAR = 1520, 855, 46
WX, WY = (W - CW) // 2, 34
RADIUS = 16
WIN_SHADOW = shadowed((CW, CH + BAR), RADIUS, 30, 0.28, (0, 16), 80)
CHROME = Image.new("RGBA", (CW, BAR), (0, 0, 0, 0))
d = ImageDraw.Draw(CHROME)
d.rounded_rectangle((0, 0, CW, BAR + RADIUS), RADIUS, fill=(236, 231, 223))
d.line((0, BAR - 1, CW, BAR - 1), fill=(214, 207, 196), width=1)
for i, c in enumerate(((236, 106, 94), (244, 190, 79), (98, 197, 84))):
    d.ellipse((22 + i * 24, 16, 36 + i * 24, 30), fill=c)
CONTENT_MASK = Image.new("L", (CW, CH), 0)
ImageDraw.Draw(CONTENT_MASK).rounded_rectangle((0, -RADIUS, CW, CH), RADIUS, fill=255)
_url_cache = {}


def url_bar(path):
    if path not in _url_cache:
        img = CHROME.copy()
        dr = ImageDraw.Draw(img)
        pw = 700
        x0 = (CW - pw) // 2
        dr.rounded_rectangle((x0, 9, x0 + pw, BAR - 9), 14, fill=(250, 248, 244), outline=(222, 216, 206))
        # padlock
        lx, ly = x0 + 20, 16
        dr.rounded_rectangle((lx, ly + 6, lx + 11, ly + 15), 2, fill=(110, 112, 118))
        dr.arc((lx + 1, ly, lx + 10, ly + 11), 180, 360, fill=(110, 112, 118), width=2)
        host = "swara-veda.vercel.app"
        dr.text((lx + 22, 13), host, font=F_URL, fill=(40, 40, 46))
        dr.text((lx + 22 + dr.textlength(host, font=F_URL), 13), path, font=F_URL, fill=(128, 128, 134))
        _url_cache[path] = img
    return _url_cache[path]


_img_cache = {}


def shot(name):
    if name not in _img_cache:
        _img_cache[name] = Image.open(SHOTS / f"{name}.png").convert("RGB")
    return _img_cache[name]


def camera(img, a, b, p):
    """Crop rect eased from a to b; rects are (cx, cy, width) in 1600x900 page units."""
    p = ease(p)
    cx, cy, w = (a[i] + (b[i] - a[i]) * p for i in range(3))
    s = img.width / 1600
    h = w * 9 / 16
    x0 = min(max(cx - w / 2, 0), 1600 - w)
    y0 = min(max(cy - h / 2, 0), 900 - h)
    return img.resize((CW, CH), Image.BICUBIC, box=(x0 * s, y0 * s, (x0 + w) * s, (y0 + h) * s))


def window(content, path):
    frame = BG.copy()
    frame.paste(WIN_SHADOW, (WX - 80, WY - 80), WIN_SHADOW)
    bar = url_bar(path)
    frame.paste(bar, (WX, WY), bar)
    frame.paste(content, (WX, WY + BAR), CONTENT_MASK)
    return frame


# ---------------------------------------------------------------- captions
def caption_card(kicker, title, sub):
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    pad, gap = 34, 12
    tw = max(spaced_len(probe, kicker, F_KICK), probe.textlength(title, font=F_TITLE), probe.textlength(sub, font=F_SUB))
    cw, ch = int(tw + 2 * pad + 14), 196
    card = shadowed((cw, ch), 22, 22, 0.20, (0, 10), 50)
    dr = ImageDraw.Draw(card)
    o = 50
    dr.rounded_rectangle((o, o, o + cw, o + ch), 22, fill=(255, 255, 255, 248))
    dr.rounded_rectangle((o + 16, o + 30, o + 22, o + ch - 30), 3, fill=SAFFRON)
    x = o + pad + 14
    spaced(dr, (x, o + 30), kicker, F_KICK, SAFFRON, 3)
    dr.text((x, o + 30 + 21 + gap), title, font=F_TITLE, fill=INK)
    dr.text((x, o + 30 + 21 + gap + 62 + 6), sub, font=F_SUB, fill=GREY)
    return card


def put_caption(frame, card, local, length):
    """Slide up and fade in at the start of a scene, fade out at its end."""
    a = ease_out((local - 0.12) / 0.4) * (1 - ease((local - (length - 0.22)) / 0.2))
    if a <= 0:
        return frame
    dy = int(26 * (1 - ease_out((local - 0.12) / 0.4)))
    c = card.copy()
    c.putalpha(c.getchannel("A").point(lambda v: int(v * a)))
    frame = frame.convert("RGBA")
    frame.alpha_composite(c, (WX - 170, H - card.height - 8 + dy))  # card has a 50 px shadow margin
    return frame.convert("RGB")


# ---------------------------------------------------------------- scenes
# (name, first beat, last beat, caption, shots); a shot is (image, start, end, rect_a, rect_b, url)
SCENES = [
    ("intro", 0, 5, ("INTRODUCING", "SwaraVeda", "A community archive for India's endangered dialects"),
     [("flip", 0, 99, (800, 450, 1600), (640, 400, 1380), "/")]),
    ("home", 5, 9, ("01   HOME AND ARCHIVE", "Every voice, kept with consent", "Live counts of recordings, verified passages and 140 dialects"),
     [("home", 0, 1.35, (800, 450, 1600), (780, 400, 1400), "/"),
      ("archive", 1.35, 99, (800, 450, 1500), (800, 480, 1330), "/recordings")]),
    ("record", 9, 15, ("02   RECORD", "Add a voice in three steps", "Record or upload, describe it, then give two separate consents"),
     [("new1", 0, 1.25, (800, 450, 1500), (800, 400, 1150), "/recordings/new"),
      ("new2", 1.25, 2.5, (800, 420, 1150), (800, 440, 1080), "/recordings/new"),
      ("new3", 2.5, 99, (800, 440, 1100), (800, 470, 1040), "/recordings/new")]),
    ("vani", 15, 20, ("03   VANI, OUR SPEECH AI", "A timed transcript, drafted by AI", "Native script, transliteration and English, synced to the audio"),
     [("rec", 0, 1.3, (800, 450, 1600), (800, 440, 1300), "/recordings/4a25ece8"),
      ("rec_play", 1.3, 99, (800, 470, 1250), (800, 520, 1000), "/recordings/4a25ece8")]),
    ("review", 20, 23, ("04   REVIEW", "Native speakers correct, verifiers approve", "Every passage is checked by people before it counts"),
     [("review", 0, 99, (800, 450, 1500), (800, 470, 1240), "/review")]),
    ("search", 23, 27, ("05   SEARCH", "Find any word, in any script", "Each result plays just that passage"),
     [("search", 0, 99, (800, 450, 1500), (800, 450, 1060), "/search")]),
    ("shelf", 27, 32, ("06   DIALECTS", "140 dialects on the shelf", "Browse by region, then open one to record in it"),
     [("shelf1", 0, 1.0, (800, 450, 1600), (800, 450, 1500), "/dialects"),
      ("shelf2", 1.0, 2.0, (800, 450, 1500), (800, 450, 1440), "/dialects"),
      ("shelf3", 2.0, 99, (800, 450, 1600), (760, 440, 1450), "/dialects")]),
    ("proxy", 32, 37, None, None),
    ("outro", 37, 40, None, None),
]
CARDS = {s[0]: caption_card(*s[3]) for s in SCENES if s[3]}
XF = 0.28  # crossfade between shots and between scenes


def flip(local):
    """Sign-in page: the logo cycles through scripts (real frames, 0.6 s apart)."""
    f = 8 + local / 0.6
    i = min(int(f), 13)
    j = min(i + 1, 13)
    a, b = shot(f"login_{i:02d}"), shot(f"login_{j:02d}")
    return a if i == j else Image.blend(a, b, ease((f - i - 0.35) / 0.65))


def render_shots(shots, local):
    out = None
    for k, (name, s, e, ra, rb, url) in enumerate(shots):
        if local < s - XF / 2 or local > e + XF / 2:
            continue
        nxt_start = shots[k + 1][1] if k + 1 < len(shots) else 99
        length = min(e, nxt_start) - s if e < 99 else 3.2
        img = flip(local) if name == "flip" else shot(name)
        fr = window(camera(img, ra, rb, (local - s) / max(length, 0.1)), url)
        if out is None:
            out = fr
        else:
            out = Image.blend(out, fr, ease((local - (s - XF / 2)) / XF))
    return out


# --- proxy chart panel (an infographic, not a page of the site) ---
F_PK = font(INTER + "Inter-SemiBold.otf", 22)
F_PT = font(INTER + "InterDisplay-Bold.otf", 64)
F_PS = font(INTER + "Inter-Regular.otf", 28)
F_LAB = font(INTER + "Inter-Medium.otf", 30)
F_VAL = font(INTER + "Inter-SemiBold.otf", 30)
F_AX = font(INTER + "Inter-Regular.otf", 20)
F_BADGE = font(INTER + "Inter-SemiBold.otf", 20)
F_NOTE = font(INTER + "Inter-Medium.otf", 25)
BARS = [("Hindi", 37.7, True), ("Bengali", 44.5, False), ("Automatic detection", 44.6, False), ("Assamese", 60.7, False)]
PW, PH = 1600, 860
PX, PY = (W - PW) // 2, (H - PH) // 2
PANEL_SHADOW = shadowed((PW, PH), 28, 30, 0.22, (0, 16), 80)


def proxy(local):
    frame = BG.copy().convert("RGBA")
    frame.alpha_composite(PANEL_SHADOW, (PX - 80, PY - 80))
    dr = ImageDraw.Draw(frame)
    dr.rounded_rectangle((PX, PY, PX + PW, PY + PH), 28, fill=(255, 255, 255))
    x = PX + 90
    head = ease_out(local / 0.45)
    hy = int(18 * (1 - head))
    col = lambda c, a: tuple(int(255 + (v - 255) * a) for v in c)
    spaced(dr, (x, PY + 70 + hy), "07   OUR RESEARCH", F_PK, col(SAFFRON, head), 3)
    dr.text((x, PY + 108 + hy), "Vani picks the best stand-in language", font=F_PT, fill=col(INK, head))
    dr.text((x, PY + 192 + hy), "Character error rate on 100 Odia utterances (FLEURS). Lower is better.", font=F_PS, fill=col(GREY, head))
    # chart
    x0, x1, top, row, thick = PX + 430, PX + 1380, PY + 300, 104, 52
    scale = (x1 - x0) / 70
    for v in (0, 20, 40, 60):
        gx = x0 + v * scale
        dr.line((gx, top - 16, gx, top + row * 4 - 30), fill=(232, 228, 221), width=2)
        dr.text((gx, top + row * 4 - 20), f"{v}%", font=F_AX, fill=col((120, 120, 126), head), anchor="mt")
    for i, (name, val, chosen) in enumerate(BARS):
        y = top + i * row
        g = ease_out((local - 0.35 - 0.1 * i) / 0.8)
        dr.text((x0 - 26, y + thick / 2), name, font=F_LAB, fill=col(INK, head), anchor="rm")
        if g > 0:
            xe = x0 + val * scale * g
            c = SAFFRON if chosen else OTHER_BAR
            dr.rounded_rectangle((x0, y, xe, y + thick), 4, fill=c)
            dr.rectangle((x0, y, min(x0 + 6, xe), y + thick), fill=c)  # square at the baseline
            va = ease((local - 0.9 - 0.1 * i) / 0.3)
            if va > 0:
                tx = dr.text((xe + 18, y + thick / 2), f"{val:.1f}%", font=F_VAL, fill=col(INK, va), anchor="lm")
                if chosen:
                    bx = xe + 18 + dr.textlength(f"{val:.1f}%", font=F_VAL) + 18
                    label = "CHOSEN BY CORRECTION EFFORT"
                    bw = spaced_len(dr, label, F_BADGE, 2) + 32
                    dr.rounded_rectangle((bx, y + 9, bx + bw, y + thick - 9), 17, outline=col(SAFFRON, va), width=2, fill=col((253, 243, 233), va))
                    spaced(dr, (bx + 16, y + 15), label, F_BADGE, col(INK, va), 2)
    dr.line((x0, top - 20, x0, top + row * 4 - 34), fill=(60, 60, 66), width=2)
    na = ease((local - 1.6) / 0.4)
    if na > 0:
        dr.text((x, PY + PH - 92), "6.9 points lower than automatic language detection (95% CI 4.2 to 9.6)", font=F_NOTE, fill=col(NAVY, na))
    return frame.convert("RGB")


# --- end card ---
def make_logo():
    src = shot("login_13").crop((330, 170, 980, 560))
    a = np.asarray(src).astype(np.float32)
    sat = a.max(2) - a.min(2)
    alpha = np.clip((sat - 28) * 255 / 45, 0, 255).astype(np.uint8)
    img = src.convert("RGBA")
    img.putalpha(Image.fromarray(alpha))
    return img.resize((int(img.width * 0.95), int(img.height * 0.95)), Image.LANCZOS)


LOGO = make_logo()
F_TAG = font(CAL + "Caladea-Regular.ttf", 58)
F_TAGI = font(CAL + "Caladea-Italic.ttf", 58)
F_PILL = font(INTER + "Inter-SemiBold.otf", 30)
F_CRED = font(INTER + "Inter-Regular.otf", 23)


def outro(local):
    frame = BG.copy().convert("RGBA")
    a1 = ease_out(local / 0.5)
    lg = LOGO.copy()
    s = 0.94 + 0.06 * a1
    lg = lg.resize((int(lg.width * s), int(lg.height * s)), Image.LANCZOS)
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * a1)))
    frame.alpha_composite(lg, ((W - lg.width) // 2, 150 + (LOGO.height - lg.height) // 2))
    dr = ImageDraw.Draw(frame)
    col = lambda c, a: tuple(int(240 + (v - 240) * a) for v in c)
    a2 = ease_out((local - 0.25) / 0.5)
    t1, t2 = "Every voice you record keeps a language ", "alive."
    tw = dr.textlength(t1, font=F_TAG) + dr.textlength(t2, font=F_TAGI)
    tx, ty = (W - tw) / 2, 560 + int(16 * (1 - a2))
    dr.text((tx, ty), t1, font=F_TAG, fill=col(INK, a2))
    dr.text((tx + dr.textlength(t1, font=F_TAG), ty), t2, font=F_TAGI, fill=col(BLUE, a2))
    a3 = ease_out((local - 0.5) / 0.5)
    if a3 > 0:
        pill = "swara-veda.vercel.app"
        pw = dr.textlength(pill, font=F_PILL) + 70
        px = (W - pw) / 2
        py = 690 + int(12 * (1 - a3))
        dr.rounded_rectangle((px, py, px + pw, py + 66), 33, fill=col(NAVY, a3))
        dr.text((W / 2, py + 33), pill, font=F_PILL, fill=col((255, 255, 255), a3) if a3 > 0.5 else col(NAVY, a3), anchor="mm")
        cred = "Mini Project (BCS586)  ·  Department of CSE  ·  RV Institute of Technology and Management  ·  2026-27"
        dr.text((W / 2, 820 + int(10 * (1 - a3))), cred, font=F_CRED, fill=col(GREY, a3), anchor="mm")
    return frame.convert("RGB")


def scene_frame(idx, t):
    name, b0, b1, cap, shots = SCENES[idx]
    t0, t1 = b0 * BEAT, b1 * BEAT
    local = t - t0
    if name == "proxy":
        return proxy(local)
    if name == "outro":
        return outro(local)
    fr = render_shots(shots, local)
    return put_caption(fr, CARDS[name], local, t1 - t0)


def frame_at(t):
    for i, (_, b0, b1, _, _) in enumerate(SCENES):
        t0, t1 = b0 * BEAT, b1 * BEAT
        if t0 <= t < t1 or (i == len(SCENES) - 1 and t >= t0):
            fr = scene_frame(i, t)
            if i + 1 < len(SCENES) and t > t1 - XF / 2:
                fr = Image.blend(fr, scene_frame(i + 1, t), ease((t - (t1 - XF / 2)) / XF))
            elif i > 0 and t < t0 + XF / 2:
                fr = Image.blend(scene_frame(i - 1, t), fr, ease((t - (t0 - XF / 2)) / XF))
            if t < 0.45:  # fade in from the background colour
                fr = Image.blend(BG, fr, ease(t / 0.45))
            return fr
    raise ValueError(t)


if PREVIEW:
    for t in PREVIEW:
        frame_at(t).save(f"{OUT}_{t:05.2f}.jpg", quality=90)
    sys.exit()

ff = subprocess.Popen([
    "ffmpeg", "-y", "-loglevel", "error",
    "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
    "-i", MUSIC,
    "-filter:a", "loudnorm=I=-16:TP=-2:LRA=11,alimiter=limit=0.75:level=false", "-ar", "48000",
    "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-tune", "stillimage",
    "-c:a", "aac", "-b:a", "192k", "-t", str(DUR), "-movflags", "+faststart", OUT,
], stdin=subprocess.PIPE)
n = int(DUR * FPS)
for k in range(n):
    ff.stdin.write(frame_at(k / FPS).tobytes())
    if k % 150 == 0:
        print(f"frame {k}/{n}", flush=True)
ff.stdin.close()
ff.wait()
print("wrote", OUT)
