"""Small render kit for the code-rendered videos.

Pure Pillow + the standard library: easing curves, a warm gradient background,
soft steam particles, correctly shaped Arabic text (Pillow's Raqm layout engine,
which does real RTL shaping and bidi) and a tiny WAV synth for the sound bed.

No GUI, no numpy, no ffmpeg text drawing: every pixel here is drawn by code and
ffmpeg only encodes the frames.
"""
import math
import random
import subprocess
import wave
from array import array

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30

SAND = (248, 241, 228)
INK = (42, 28, 18)
MINT = (47, 125, 91)
BRASS = (176, 134, 60)
CREAM = (255, 253, 248)
MUTED = (107, 86, 69)


# ---------------------------------------------------------------- easing
def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def ease_out_expo(t):
    t = clamp(t)
    return 1.0 if t >= 1.0 else 1.0 - 2.0 ** (-10.0 * t)


def ease_in_out_cubic(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def ease_out_back(t, s=1.9):
    t = clamp(t)
    c3 = s + 1
    return 1 + c3 * (t - 1) ** 3 + s * (t - 1) ** 2


def ease_out_cubic(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


def stage(t, start, dur):
    """0..1 progress of a beat that starts at `start` and lasts `dur` seconds."""
    if dur <= 0:
        return 1.0 if t >= start else 0.0
    return clamp((t - start) / dur)


# ---------------------------------------------------------------- background
def _soft_glow(cx, cy, rx, ry, colour, alpha):
    mask = Image.new("L", (54, 96), 0)
    ImageDraw.Draw(mask).ellipse(
        [cx - rx, cy - ry, cx + rx, cy + ry], fill=alpha
    )
    mask = mask.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(90))
    layer = Image.new("RGB", (W, H), colour)
    return layer, mask


def background():
    """Warm sand gradient, two glows and a soft vignette, built once."""
    small = Image.new("RGB", (54, 96))
    d = ImageDraw.Draw(small)
    for y in range(96):
        d.line([(0, y), (53, y)], fill=mix((252, 247, 238), (236, 226, 210), y / 95))
    bg = small.resize((W, H), Image.BICUBIC)

    for args in ((-6, -14, 34, 30, MINT, 70), (-8, 74, 36, 40, BRASS, 55)):
        layer, mask = _soft_glow(*args)
        bg.paste(layer, (0, 0), mask)

    vig = Image.new("L", (54, 96), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-16, -22, 70, 118], fill=255)
    vig = vig.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(120))
    vignette = Image.new("RGB", (W, H), (120, 96, 70))
    bg.paste(vignette, (0, 0), vig.point(lambda v: int((255 - v) * 0.28)))
    return bg.convert("RGBA")


# ---------------------------------------------------------------- particles
_SPRITES = {}


def _sprite(radius, colour, alpha):
    key = (radius, colour, alpha)
    if key not in _SPRITES:
        d = 2 * radius + 2
        img = Image.new("RGBA", (d, d), (0, 0, 0, 0))
        ImageDraw.Draw(img).ellipse([0, 0, d - 1, d - 1], fill=colour + (alpha,))
        _SPRITES[key] = img.filter(ImageFilter.GaussianBlur(radius * 0.45))
    return _SPRITES[key]


class Steam:
    """A slow upward drift of soft dots, the way steam leaves a glass."""

    def __init__(self, count=38, seed=7, colour=(255, 255, 255), band=(0, H)):
        r = random.Random(seed)
        self.colour = colour
        self.band = band
        self.dots = [
            {
                "x": r.uniform(0, W),
                "y": r.uniform(band[0], band[1]),
                "r": r.uniform(2.5, 8.0),
                "vy": r.uniform(18, 46),
                "amp": r.uniform(6, 26),
                "freq": r.uniform(0.10, 0.32),
                "phase": r.uniform(0, math.tau),
                "alpha": r.randint(26, 70),
            }
            for _ in range(count)
        ]

    def draw(self, base, t, gain=1.0):
        lo, hi = self.band
        for d in self.dots:
            y = d["y"] - d["vy"] * t
            span = hi - lo
            y = lo + (y - lo) % span
            x = d["x"] + math.sin(d["phase"] + t * d["freq"] * math.tau) * d["amp"]
            a = int(d["alpha"] * gain)
            if a <= 2:
                continue
            spr = _sprite(int(d["r"]), self.colour, a)
            base.alpha_composite(spr, (int(x - spr.width / 2), int(y - spr.height / 2)))


# ---------------------------------------------------------------- text
def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def text_layer(text, fnt, fill, direction="rtl", language="ar"):
    """Render shaped Arabic onto its own transparent layer."""
    probe = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    box = probe.textbbox((0, 0), text, font=fnt, direction=direction, language=language)
    pad = 6
    img = Image.new(
        "RGBA", (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), (0, 0, 0, 0)
    )
    ImageDraw.Draw(img).text(
        (pad - box[0], pad - box[1]),
        text,
        font=fnt,
        fill=fill,
        direction=direction,
        language=language,
    )
    return img


def place(base, layer, center, scale=1.0, angle=0.0, alpha=1.0):
    if alpha <= 0.004 or scale <= 0.004:
        return
    im = layer
    if abs(scale - 1.0) > 0.001:
        im = im.resize(
            (max(1, int(im.width * scale)), max(1, int(im.height * scale))),
            Image.LANCZOS,
        )
    if abs(angle) > 0.01:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(im, (int(center[0] - im.width / 2), int(center[1] - im.height / 2)))


def rounded(img, radius):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def shadow(size, radius=28, blur=26, alpha=70):
    w, h = size
    pad = blur * 2
    img = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle(
        [pad, pad, pad + w, pad + h], radius, fill=(40, 26, 14, alpha)
    )
    return img.filter(ImageFilter.GaussianBlur(blur))


# ---------------------------------------------------------------- audio
def write_wav(path, seconds, kicks=(), ticks=(), pads=(), sr=44100, peak=0.42):
    """Tiny synth: soft kick, high tick, and slow sine pads. 16-bit stereo."""
    n = int(seconds * sr)
    left = [0.0] * n
    right = [0.0] * n
    rnd = random.Random(3)

    for t0 in kicks:
        start = int(t0 * sr)
        for i in range(int(0.38 * sr)):
            j = start + i
            if j >= n:
                break
            tt = i / sr
            freq = 48 + 120 * math.exp(-tt * 7)
            v = 0.62 * math.exp(-tt * 8.5) * math.sin(math.tau * freq * tt)
            left[j] += v
            right[j] += v

    for t0 in ticks:
        start = int(t0 * sr)
        for i in range(int(0.07 * sr)):
            j = start + i
            if j >= n:
                break
            tt = i / sr
            noise = rnd.uniform(-1, 1) * 0.45
            v = 0.20 * math.exp(-tt * 55) * (noise + math.sin(math.tau * 3200 * tt))
            left[j] += v * 0.9
            right[j] += v

    for start_s, dur, freqs, amp in pads:
        start = int(start_s * sr)
        length = int(dur * sr)
        for i in range(length):
            j = start + i
            if j >= n:
                break
            tt = i / sr
            env = min(1.0, tt / 0.35) * min(1.0, (dur - tt) / 0.5)
            v = 0.0
            for f in freqs:
                v += math.sin(math.tau * f * tt + f)
            v = v / len(freqs) * amp * env
            left[j] += v * 0.95
            right[j] += v * 1.05

    top = max(max(abs(v) for v in left), max(abs(v) for v in right), 1e-9)
    gain = peak / top
    data = array("h")
    for i in range(n):
        data.append(int(max(-1.0, min(1.0, left[i] * gain)) * 32767))
        data.append(int(max(-1.0, min(1.0, right[i] * gain)) * 32767))
    with wave.open(path, "wb") as fh:
        fh.setnchannels(2)
        fh.setsampwidth(2)
        fh.setframerate(sr)
        fh.writeframes(data.tobytes())


# ---------------------------------------------------------------- encode
def encode(frames_dir, audio, out_path, seconds, crf=24):
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-framerate", str(FPS), "-i", f"{frames_dir}/f_%04d.png",
            "-i", audio,
            "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            "-movflags", "+faststart",
            out_path,
        ],
        check=True,
    )
