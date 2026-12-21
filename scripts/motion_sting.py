"""Video 1: kinetic-typography sting for "أتاي".

Every frame is drawn with Pillow; ffmpeg only encodes. The Arabic is shaped by
Pillow's Raqm engine with direction="rtl", so the letters join correctly instead
of being drawn letter by letter.
"""
import math
import os
import shutil
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motion_lib as ml  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")
FRAMES = os.path.join(OUT, "frames_sting")
DURATION = 8.0
FRAMES_TOTAL = int(DURATION * ml.FPS)

WORD = "أتاي"
SUB = "كارطون دارجة"
HANDLE = "@elmansourive2-oss"


def build():
    os.makedirs(FRAMES, exist_ok=True)
    bg = ml.background()
    steam = ml.Steam(count=34, seed=11)

    word_font = ml.font(os.path.join(ROOT, "assets/fonts/NotoNaskhArabic-Bold.ttf"), 430)
    sub_font = ml.font(os.path.join(ROOT, "assets/fonts/NotoSansArabic-Regular.ttf"), 78)
    handle_font = ml.font(os.path.join(ROOT, "assets/fonts/DejaVuSans-Bold.ttf"), 46)

    word = ml.text_layer(WORD, word_font, ml.INK + (255,))
    sub = ml.text_layer(SUB, sub_font, ml.MUTED + (255,))
    handle = ml.text_layer(HANDLE, handle_font, ml.MINT + (255,), direction="ltr", language="en")

    word_c = (ml.W / 2 + 16, ml.H * 0.44)
    sub_c = (ml.W / 2, ml.H * 0.44 + 330)
    handle_c = (ml.W / 2, ml.H * 0.80)

    for i in range(FRAMES_TOTAL):
        t = i / ml.FPS
        frame = bg.copy()
        steam.draw(frame, t, gain=ml.stage(t, 0.0, 0.8))

        grow = ml.ease_out_expo(ml.stage(t, 0.0, 1.4))
        half = 470 * grow
        if half > 1:
            fade = 1.0 - 0.55 * ml.stage(t, 2.2, 1.0)
            layer = Image.new("RGBA", (ml.W, ml.H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            y = ml.H * 0.44 + 232
            d.line([(ml.W / 2 - half, y), (ml.W / 2 + half, y)],
                   fill=ml.BRASS + (int(210 * fade),), width=3)
            for sx in (-1, 1):
                cx = ml.W / 2 + sx * half
                d.ellipse([cx - 5, y - 5, cx + 5, y + 5], fill=ml.BRASS + (int(230 * fade),))
            frame.alpha_composite(layer)

        for start in (2.30, 2.72):
            p = ml.stage(t, start, 1.30)
            if 0 < p < 1:
                r = 90 + 430 * ml.ease_out_cubic(p)
                a = int(70 * (1 - p) ** 1.6)
                ring = Image.new("RGBA", (ml.W, ml.H), (0, 0, 0, 0))
                ImageDraw.Draw(ring).ellipse(
                    [word_c[0] - r, word_c[1] - r, word_c[0] + r, word_c[1] + r],
                    outline=ml.MINT + (a,), width=4)
                frame.alpha_composite(ring)

        p = ml.ease_out_expo(ml.stage(t, 1.00, 1.30))
        if p > 0:
            lift = ml.ease_in_out_cubic(ml.stage(t, 5.00, 1.10))
            scale = ml.lerp(0.84, 1.0, p) * ml.lerp(1.0, 1.015, lift)
            breath = 1.0 + 0.006 * math.sin((t - 2.3) * 1.9) * ml.stage(t, 2.3, 1.0)
            ml.place(frame, word, (word_c[0], word_c[1] - 70 * lift),
                     scale=scale * breath, angle=ml.lerp(-2.4, 0.0, p), alpha=p)

        p = ml.ease_out_cubic(ml.stage(t, 3.30, 1.00))
        if p > 0:
            ml.place(frame, sub, (sub_c[0], sub_c[1] + 34 * (1 - p)), alpha=p)

        p = ml.ease_out_cubic(ml.stage(t, 5.10, 0.90))
        if p > 0:
            ml.place(frame, handle, (handle_c[0], handle_c[1] + 18 * (1 - p)), alpha=p)

        k = ml.stage(t, 0.0, 0.45) * (1.0 - ml.stage(t, DURATION - 0.45, 0.45))
        if k < 0.999:
            frame = Image.composite(frame, bg, Image.new("L", (ml.W, ml.H), int(255 * k)))

        frame.convert("RGB").save(os.path.join(FRAMES, f"f_{i:04d}.png"), compress_level=1)

    audio = os.path.join(OUT, "sting.wav")
    ml.write_wav(
        audio, DURATION,
        kicks=(1.00, 2.35, 5.05),
        ticks=(3.30, 4.10, 5.10),
        pads=((0.0, 8.0, (146.83, 220.00, 293.66), 0.16),
              (2.30, 5.7, (174.61, 261.63, 349.23), 0.13)),
    )
    mp4 = os.path.join(OUT, "sting.mp4")
    ml.encode(FRAMES, audio, mp4, DURATION, crf=24)
    shutil.rmtree(FRAMES, ignore_errors=True)
    print("sting:", mp4, os.path.getsize(mp4), "bytes")


if __name__ == "__main__":
    build()
