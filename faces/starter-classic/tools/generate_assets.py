#!/usr/bin/env python3
"""Generate 4x-supersampled assets for the free Starter Classic default watch face."""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SCALE = 4
SIZE = 450
HS = SIZE * SCALE
CENTER = HS / 2.0

FACE_DIR = Path(__file__).resolve().parent.parent
RES_DIR = FACE_DIR / "res"
DRAWABLE_NODPI = RES_DIR / "drawable-nodpi"
DRAWABLE = RES_DIR / "drawable"

OBSIDIAN = (9, 10, 14, 255)
SLATE = (22, 25, 34, 255)
ROSE_GOLD = (232, 182, 150, 255)
ROSE_GOLD_DIM = (150, 118, 98, 255)
IVORY = (242, 241, 234, 255)
MUTED = (140, 146, 160, 255)
BLACK = (0, 0, 0, 255)


def radial_pt(r: float, deg_from_top: float) -> tuple[float, float]:
    rad = math.radians(deg_from_top - 90.0)
    return (CENTER + r * math.cos(rad), CENTER + r * math.sin(rad))


def draw_dial(ambient: bool = False) -> Image.Image:
    img = Image.new("RGBA", (HS, HS), BLACK if ambient else OBSIDIAN)
    draw = ImageDraw.Draw(img)

    if not ambient:
        # Subtle concentric vignette / chapter ring
        for i in range(42):
            frac = i / 42.0
            r = 216 * SCALE - i * 4 * SCALE
            shade = int(12 + (1.0 - frac) * 10)
            draw.ellipse(
                (CENTER - r, CENTER - r, CENTER + r, CENTER + r),
                fill=(shade, shade + 2, shade + 6, 255),
            )
        r_ring = 204 * SCALE
        draw.ellipse(
            (CENTER - r_ring, CENTER - r_ring, CENTER + r_ring, CENTER + r_ring),
            outline=(48, 52, 66, 255),
            width=int(1.6 * SCALE),
        )
        # Wordmark at 12 o'clock
        try:
            font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 12 * SCALE)
            font_xs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 9 * SCALE)
        except Exception:
            font_sm = ImageFont.load_default()
            font_xs = ImageFont.load_default()
        draw.text((CENTER, 128 * SCALE), "WATCHFACER", fill=ROSE_GOLD, font=font_sm, anchor="mm")
        draw.text((CENTER, 145 * SCALE), "CLASSIC", fill=MUTED, font=font_xs, anchor="mm")

    # 60 minute ticks and 12 hour batons
    for m in range(60):
        angle = m * 6.0
        is_hour = m % 5 == 0
        is_quarter = m % 15 == 0
        if ambient and not is_hour:
            continue
        if is_hour:
            r_out = 198 * SCALE
            r_in = (172 if is_quarter else 178) * SCALE
            w = int((4.8 if is_quarter else 3.2) * SCALE)
            color = ROSE_GOLD_DIM if ambient else ROSE_GOLD
            p1 = radial_pt(r_in, angle)
            p2 = radial_pt(r_out, angle)
            if m == 0 and not ambient:
                # Crisp twin baton index at 12 o'clock
                dx = 5 * SCALE
                draw.line(((p1[0] - dx, p1[1]), (p2[0] - dx, p2[1])), fill=color, width=int(2.6 * SCALE))
                draw.line(((p1[0] + dx, p1[1]), (p2[0] + dx, p2[1])), fill=color, width=int(2.6 * SCALE))
            else:
                draw.line((p1, p2), fill=color, width=w)
        else:
            p1 = radial_pt(189 * SCALE, angle)
            p2 = radial_pt(198 * SCALE, angle)
            draw.line((p1, p2), fill=(115, 120, 134, 255), width=int(1.2 * SCALE))

    # Minimal subtle date frame on active dial
    if not ambient:
        bx1, by1, bx2, by2 = 201 * SCALE, 300 * SCALE, 249 * SCALE, 330 * SCALE
        draw.rounded_rectangle(
            (bx1, by1, bx2, by2),
            radius=6 * SCALE,
            fill=(16, 18, 25, 255),
            outline=(70, 74, 90, 255),
            width=int(1.2 * SCALE),
        )

    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def draw_hour_hand(ambient: bool = False) -> Image.Image:
    img = Image.new("RGBA", (HS, HS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    fill = ROSE_GOLD_DIM if ambient else IVORY
    edge = ROSE_GOLD_DIM if ambient else ROSE_GOLD
    pts = [
        (CENTER - 7 * SCALE, CENTER + 18 * SCALE),
        (CENTER + 7 * SCALE, CENTER + 18 * SCALE),
        (CENTER + 5.5 * SCALE, CENTER - 112 * SCALE),
        (CENTER, CENTER - 126 * SCALE),
        (CENTER - 5.5 * SCALE, CENTER - 112 * SCALE),
    ]
    if ambient:
        draw.polygon(pts, outline=edge, width=int(2.2 * SCALE))
    else:
        draw.polygon(pts, fill=fill, outline=edge, width=int(1.2 * SCALE))
    r_hub = 10 * SCALE
    draw.ellipse((CENTER - r_hub, CENTER - r_hub, CENTER + r_hub, CENTER + r_hub), fill=edge if not ambient else BLACK, outline=edge, width=int(1.8 * SCALE))
    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def draw_minute_hand(ambient: bool = False) -> Image.Image:
    img = Image.new("RGBA", (HS, HS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    fill = ROSE_GOLD_DIM if ambient else IVORY
    edge = ROSE_GOLD_DIM if ambient else ROSE_GOLD
    pts = [
        (CENTER - 5.5 * SCALE, CENTER + 22 * SCALE),
        (CENTER + 5.5 * SCALE, CENTER + 22 * SCALE),
        (CENTER + 3.8 * SCALE, CENTER - 166 * SCALE),
        (CENTER, CENTER - 182 * SCALE),
        (CENTER - 3.8 * SCALE, CENTER - 166 * SCALE),
    ]
    if ambient:
        draw.polygon(pts, outline=edge, width=int(2.0 * SCALE))
    else:
        draw.polygon(pts, fill=fill, outline=edge, width=int(1.0 * SCALE))
    r_hub = 8 * SCALE
    draw.ellipse((CENTER - r_hub, CENTER - r_hub, CENTER + r_hub, CENTER + r_hub), fill=OBSIDIAN, outline=edge, width=int(2.0 * SCALE))
    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def draw_second_hand() -> Image.Image:
    img = Image.new("RGBA", (HS, HS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.line(
        (CENTER, CENTER + 38 * SCALE, CENTER, CENTER - 186 * SCALE),
        fill=ROSE_GOLD,
        width=int(2.2 * SCALE),
    )
    r_hub = 5.5 * SCALE
    draw.ellipse((CENTER - r_hub, CENTER - r_hub, CENTER + r_hub, CENTER + r_hub), fill=ROSE_GOLD)
    r_dot = 2.4 * SCALE
    draw.ellipse((CENTER - r_dot, CENTER - r_dot, CENTER + r_dot, CENTER + r_dot), fill=OBSIDIAN)
    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def make_preview(dial: Image.Image, hour: Image.Image, minute: Image.Image, second: Image.Image) -> Image.Image:
    base = dial.copy()
    # 10:09:35
    base.alpha_composite(hour.rotate(-304.5, resample=Image.Resampling.BICUBIC))
    base.alpha_composite(minute.rotate(-54.0, resample=Image.Resampling.BICUBIC))
    base.alpha_composite(second.rotate(-210.0, resample=Image.Resampling.BICUBIC))
    # Date numeral 2
    draw = ImageDraw.Draw(base)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    except Exception:
        font = ImageFont.load_default()
    draw.text((225, 315), "2", fill=ROSE_GOLD, font=font, anchor="mm")
    # Circular alpha mask
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, SIZE - 1, SIZE - 1), fill=255)
    out = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    out.paste(base, (0, 0), mask)
    return out


def make_mipmaps(preview: Image.Image) -> None:
    sizes = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    for folder, px in sizes.items():
        d = RES_DIR / folder
        d.mkdir(parents=True, exist_ok=True)
        preview.resize((px, px), Image.Resampling.LANCZOS).save(d / "ic_launcher.png")


def main() -> None:
    DRAWABLE_NODPI.mkdir(parents=True, exist_ok=True)
    DRAWABLE.mkdir(parents=True, exist_ok=True)

    dial_bg = draw_dial(ambient=False)
    dial_amb = draw_dial(ambient=True)
    hour_h = draw_hour_hand(ambient=False)
    hour_a = draw_hour_hand(ambient=True)
    min_h = draw_minute_hand(ambient=False)
    min_a = draw_minute_hand(ambient=True)
    sec_h = draw_second_hand()

    dial_bg.save(DRAWABLE_NODPI / "dial_bg.png")
    dial_amb.save(DRAWABLE_NODPI / "dial_ambient.png")
    hour_h.save(DRAWABLE_NODPI / "hour_hand.png")
    hour_a.save(DRAWABLE_NODPI / "hour_hand_ambient.png")
    min_h.save(DRAWABLE_NODPI / "minute_hand.png")
    min_a.save(DRAWABLE_NODPI / "minute_hand_ambient.png")
    sec_h.save(DRAWABLE_NODPI / "second_hand.png")

    preview = make_preview(dial_bg, hour_h, min_h, sec_h)
    preview.save(DRAWABLE / "preview.png")
    make_mipmaps(preview)
    print("[ok] Generated Starter Classic assets and preview.png")


if __name__ == "__main__":
    main()
