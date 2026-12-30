#!/usr/bin/env python3
"""Generate Android launcher mipmap icons and Google Play Store listing assets."""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))

import generate_assets as ga  # noqa: E402

RES = ROOT / "res"
PLAY_DIR = ROOT / "build" / "play-store"


def on_solid_bg(rgba: Image.Image, bg_rgb: tuple[int, int, int] = (0, 0, 0)) -> Image.Image:
    base = Image.new("RGBA", rgba.size, (*bg_rgb, 255))
    base.alpha_composite(rgba)
    return base.convert("RGB")


def draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    x: float,
    y: float,
    tracking: float = 0.0,
) -> float:
    cx = x
    for ch in text:
        draw.text((cx, y), ch, font=font, fill=fill)
        bb = draw.textbbox((0, 0), ch, font=font)
        cx += (bb[2] - bb[0]) + tracking
    return cx


def make_feature_graphic(hero_dial: Image.Image) -> Image.Image:
    w, h = 1024, 500
    canvas = Image.new("RGBA", (w, h), (9, 10, 14, 255))

    # Subtle radial spotlight behind hero watch face on the right
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    dial_cx, dial_cy = 748, 250
    for r in range(280, 0, -4):
        t = (1.0 - r / 280.0) ** 2.2
        alpha = int(48 * t)
        gd.ellipse((dial_cx - r, dial_cy - r, dial_cx + r, dial_cy + r), fill=(216, 162, 128, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=18))
    canvas.alpha_composite(glow)

    # Subtle diagonal hairline accents for aviation precision aesthetic
    ld = ImageDraw.Draw(canvas)
    ld.line([(56, 78), (470, 78)], fill=(64, 68, 76, 180), width=1)
    ld.line([(56, 422), (470, 422)], fill=(64, 68, 76, 180), width=1)

    # Soft drop shadow under hero dial
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    dial_size = 420
    sd.ellipse(
        (dial_cx - dial_size // 2 - 4, dial_cy - dial_size // 2 + 12,
         dial_cx + dial_size // 2 + 4, dial_cy + dial_size // 2 + 20),
        fill=(0, 0, 0, 200),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=18))
    canvas.alpha_composite(sh)

    hero_resized = hero_dial.resize((dial_size, dial_size), Image.Resampling.LANCZOS)
    canvas.alpha_composite(hero_resized, (dial_cx - dial_size // 2, dial_cy - dial_size // 2))

    # Original minimal rose-gold wing accent above title
    wd = ImageDraw.Draw(canvas)
    wx, wy = 92, 124
    wing_l = (232, 182, 150, 255)
    wing_d = (158, 108, 78, 255)
    for sign in (-1.0, 1.0):
        wd.polygon([
            (wx + sign * 8, wy - 2),
            (wx + sign * 36, wy - 6),
            (wx + sign * 29, wy + 1),
            (wx + sign * 9, wy + 2),
        ], fill=wing_l)
        wd.polygon([
            (wx + sign * 10, wy + 3),
            (wx + sign * 25, wy + 3),
            (wx + sign * 20, wy + 6),
            (wx + sign * 9, wy + 6),
        ], fill=wing_d)
    wd.polygon([(wx, wy - 8), (wx + 7, wy + 1), (wx, wy + 8), (wx - 7, wy + 1)], fill=wing_l)
    wd.polygon([(wx, wy - 4), (wx + 3, wy + 1), (wx, wy + 4), (wx - 3, wy + 1)], fill=(9, 10, 14, 255))

    # Typography
    f_title = ImageFont.truetype(ga.FONT_BOLD, 56)
    f_sub = ImageFont.truetype(ga.FONT_REG, 22)
    f_meta = ImageFont.truetype(ga.FONT_BOLD, 14)

    draw_tracked_text(wd, "AVIATOR 1", f_title, (245, 246, 242), 56, 154, tracking=4.0)
    wd.text((58, 232), "Circular Slide-Rule Chronograph", font=f_sub, fill=(214, 216, 210))
    wd.text((58, 264), "3 Customizable Complications  •  Wear OS", font=ImageFont.truetype(ga.FONT_REG, 19), fill=(156, 160, 168))

    # Accent theme swatch row
    swatches = [
        (223, 34, 41),
        (229, 160, 36),
        (57, 160, 255),
        (45, 198, 83),
    ]
    sx = 60
    sy = 338
    for rgb in swatches:
        wd.ellipse((sx - 3, sy - 3, sx + 25, sy + 25), outline=(92, 96, 104, 220), width=1)
        wd.ellipse((sx, sy, sx + 22, sy + 22), fill=(*rgb, 255))
        sx += 36
    wd.text((sx + 10, sy + 3), "4 ACCENT THEMES", font=f_meta, fill=(186, 188, 184))

    wd.text((58, 390), "WEAR OS 5 & 6  •  5 HZ SWEEP  •  OLED AOD", font=ImageFont.truetype(ga.FONT_BOLD, 13), fill=(120, 124, 132))
    return canvas.convert("RGB")


def main() -> None:
    PLAY_DIR.mkdir(parents=True, exist_ok=True)

    # Load existing crisp assets from res/drawable-nodpi/
    nd = RES / "drawable-nodpi"
    dial_active = Image.open(nd / "dial_bg.png").convert("RGBA")
    dial_ambient = Image.open(nd / "dial_ambient.png").convert("RGBA")
    hour_hand = Image.open(nd / "hour_hand.png").convert("RGBA")
    minute_hand = Image.open(nd / "minute_hand.png").convert("RGBA")
    hour_amb = Image.open(nd / "hour_hand_ambient.png").convert("RGBA")
    minute_amb = Image.open(nd / "minute_hand_ambient.png").convert("RGBA")
    sec_needle = Image.open(nd / "second_hand_needle.png").convert("RGBA")
    sec_tip = Image.open(nd / "second_hand_tip.png").convert("RGBA")

    crimson = ga.render_preview(dial_active, hour_hand, minute_hand, sec_needle, sec_tip, accent_rgb=(223, 34, 41))
    amber = ga.render_preview(dial_active, hour_hand, minute_hand, sec_needle, sec_tip, accent_rgb=(229, 160, 36))
    blue = ga.render_preview(dial_active, hour_hand, minute_hand, sec_needle, sec_tip, accent_rgb=(57, 160, 255))
    ambient = ga.render_preview(dial_ambient, hour_amb, minute_amb, None, None, ambient=True)

    # 1. Android launcher mipmap icons (full-bleed dark #090A0E backdrop)
    icon_512 = Image.new("RGBA", (512, 512), (9, 10, 14, 255))
    hero_468 = crimson.resize((468, 468), Image.Resampling.LANCZOS)
    icon_512.alpha_composite(hero_468, (22, 22))
    icon_512_rgb = icon_512.convert("RGB")

    mipmaps = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    for folder, px in mipmaps.items():
        d = RES / folder
        d.mkdir(parents=True, exist_ok=True)
        icon_512_rgb.resize((px, px), Image.Resampling.LANCZOS).save(d / "ic_launcher.png", optimize=True)

    # 2. Google Play Store 512x512 icon
    icon_512_rgb.save(PLAY_DIR / "play_icon_512.png", optimize=True)

    # 3. Google Play Store 1024x500 feature graphic
    fg = make_feature_graphic(crimson)
    fg.save(PLAY_DIR / "feature_graphic_1024x500.png", optimize=True)

    # 4. Wear OS square screenshots (450x450 RGB PNG, zero alpha)
    on_solid_bg(crimson).save(PLAY_DIR / "wear_screenshot_1_crimson.png", optimize=True)
    on_solid_bg(amber).save(PLAY_DIR / "wear_screenshot_2_amber.png", optimize=True)
    on_solid_bg(blue).save(PLAY_DIR / "wear_screenshot_3_blue.png", optimize=True)
    on_solid_bg(ambient).save(PLAY_DIR / "wear_screenshot_4_ambient.png", optimize=True)

    print("Generated mipmap launcher icons and Play Store assets:")
    for p in sorted(PLAY_DIR.iterdir()):
        im = Image.open(p)
        print(f"  {p.name}: {im.size[0]}x{im.size[1]} {im.mode} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
