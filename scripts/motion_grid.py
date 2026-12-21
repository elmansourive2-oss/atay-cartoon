"""Video 2: the six styles snapping in on a beat, then one camera push.

Six elements landing on exact frame numbers, one shared easing curve, and the
whole group scaling as a single camera move. This is the kind of timing that is
tedious by hand and trivial in code.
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
FRAMES = os.path.join(OUT, "frames_grid")
DURATION = 9.5
FRAMES_TOTAL = int(DURATION * ml.FPS)

TILE_W, TILE_H = 300, 372
GAP = 26
TITLE = "ستة ستايلات"
HANDLE = "@elmansourive2-oss"


def tiles():
    sheet = Image.open(os.path.join(ROOT, "assets/styles.png")).convert("RGB")
    w, h = sheet.size
    cw, ch = w // 3, h // 2
    out = []
    for r in range(2):
        for c in range(3):
            x0, y0 = c * cw + 52, r * ch + 52
            out.append(sheet.crop((x0, y0, x0 + 522, y0 + 648)).convert("RGBA"))
    return out


def build():
    os.makedirs(FRAMES, exist_ok=True)
    bg = ml.background()
    steam = ml.Steam(count=26, seed=5)

    title_font = ml.font(os.path.join(ROOT, "assets/fonts/NotoNaskhArabic-Bold.ttf"), 132)
    handle_font = ml.font(os.path.join(ROOT, "assets/fonts/DejaVuSans-Bold.ttf"), 46)
    title = ml.text_layer(TITLE, title_font, ml.INK + (255,))
    handle = ml.text_layer(HANDLE, handle_font, ml.MINT + (255,), direction="ltr", language="en")

    src = tiles()
    shadow = ml.shadow((TILE_W, TILE_H), radius=18, blur=22, alpha=80)
    snaps = [0.70 + 0.50 * i for i in range(6)]

    grid_w = 3 * TILE_W + 2 * GAP
    grid_h = 2 * TILE_H + GAP
    gx = (ml.W - grid_w) / 2
    gy = ml.H * 0.53 - grid_h / 2

    for i_frame in range(FRAMES_TOTAL):
        t = i_frame / ml.FPS
        frame = bg.copy()
        steam.draw(frame, t, gain=ml.stage(t, 0.0, 0.9) * 0.9)

        cam = ml.ease_in_out_cubic(ml.stage(t, 3.3, 2.2))
        gscale = ml.lerp(1.0, 1.055, cam) + 0.004 * math.sin(t * 1.4) * ml.stage(t, 5.4, 1.0)
        drift = -18 * cam

        # empty slots first, so the grid reads as a grid being filled
        ghost = ml.stage(t, 0.15, 0.6) * 0.30
        if ghost > 0.01:
            g = Image.new("RGBA", (ml.W, ml.H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(g)
            for idx in range(6):
                if ml.stage(t, snaps[idx], 0.22) > 0.5:
                    continue
                col, row = idx % 3, idx // 3
                cx = gx + col * (TILE_W + GAP)
                cy = gy + row * (TILE_H + GAP)
                gd.rounded_rectangle([cx, cy, cx + TILE_W, cy + TILE_H], 16,
                                     outline=ml.INK + (int(90 * ghost),), width=3)
            frame.alpha_composite(g)

        for idx, tile in enumerate(src):
            p = ml.ease_out_back(ml.stage(t, snaps[idx], 0.46), s=1.7)
            a = ml.stage(t, snaps[idx], 0.22)
            if a <= 0.01:
                continue
            col, row = idx % 3, idx // 3
            cx = gx + col * (TILE_W + GAP) + TILE_W / 2
            cy = gy + row * (TILE_H + GAP) + TILE_H / 2
            cx = ml.W / 2 + (cx - ml.W / 2) * gscale
            cy = ml.H * 0.53 + (cy - ml.H * 0.53) * gscale + drift
            w = int(TILE_W * gscale)
            h = int(TILE_H * gscale)
            s = ml.lerp(0.62, 1.0, p)

            body = ml.rounded(tile.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS), 16)
            pos = (int(cx - body.width / 2), int(cy - body.height / 2))

            sh = shadow.resize((max(1, int(shadow.width * s * gscale)),
                                max(1, int(shadow.height * s * gscale))), Image.LANCZOS)
            if a < 0.999:
                sh = sh.copy()
                sh.putalpha(sh.getchannel("A").point(lambda v: int(v * a)))
                body = body.copy()
                body.putalpha(body.getchannel("A").point(lambda v: int(v * a)))
            frame.alpha_composite(sh, (pos[0] - 44, pos[1] - 44))
            frame.alpha_composite(body, pos)

            f = ml.stage(t, snaps[idx], 0.42)
            if 0 < f < 1:
                pad = int(6 + 26 * ml.ease_out_cubic(f))
                ring = Image.new("RGBA", (ml.W, ml.H), (0, 0, 0, 0))
                ImageDraw.Draw(ring).rounded_rectangle(
                    [pos[0] - pad, pos[1] - pad, pos[0] + body.width + pad, pos[1] + body.height + pad],
                    radius=18 + pad, outline=ml.MINT + (int(150 * (1 - f)),), width=4)
                frame.alpha_composite(ring)

        p = ml.ease_out_back(ml.stage(t, 3.75, 0.80), s=2.1)
        if p > 0:
            ml.place(frame, title, (ml.W / 2, ml.H * 0.255 - 26 * (1 - p)),
                     scale=ml.lerp(0.9, 1.0, p), alpha=ml.stage(t, 3.75, 0.45))
        p = ml.ease_out_cubic(ml.stage(t, 4.70, 0.70))
        if p > 0:
            ml.place(frame, handle, (ml.W / 2, ml.H * 0.845 + 16 * (1 - p)), alpha=p)

        k = ml.stage(t, 0.0, 0.4) * (1.0 - ml.stage(t, DURATION - 0.5, 0.5))
        if k < 0.999:
            frame = Image.composite(frame, bg, Image.new("L", (ml.W, ml.H), int(255 * k)))

        frame.convert("RGB").save(os.path.join(FRAMES, f"f_{i_frame:04d}.png"), compress_level=1)

    audio = os.path.join(OUT, "grid.wav")
    ml.write_wav(
        audio, DURATION,
        kicks=tuple(snaps),
        ticks=tuple(0.70 + 0.25 + 0.50 * i for i in range(6)),
        pads=((0.0, 5.0, (110.00, 164.81, 220.00), 0.15),
              (3.6, 5.9, (146.83, 220.00, 329.63), 0.14)),
    )
    mp4 = os.path.join(OUT, "grid.mp4")
    ml.encode(FRAMES, audio, mp4, DURATION, crf=24)
    shutil.rmtree(FRAMES, ignore_errors=True)
    print("grid:", mp4, os.path.getsize(mp4), "bytes")


if __name__ == "__main__":
    build()
