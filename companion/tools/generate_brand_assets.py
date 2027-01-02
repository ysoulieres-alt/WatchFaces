#!/usr/bin/env python3
"""Generate WatchFacerPro launcher icons (phone + wear) and Play Store graphics.

Outputs:
  - companion/phone/src/main/res/mipmap-*/ic_launcher.png
  - companion/wear/src/main/res/mipmap-*/ic_launcher.png
  - companion/store-listing/play_icon_512.png
  - companion/store-listing/feature_graphic_1024x500.png
"""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

COMPANION_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = COMPANION_ROOT.parent
STORE_DIR = COMPANION_ROOT / "store-listing"

OBSIDIAN = (9, 10, 14, 255)
SLATE = (22, 26, 36, 255)
ROSE_GOLD = (232, 182, 150, 255)
ROSE_GOLD_DARK = (176, 128, 96, 255)
IVORY = (242, 241, 234, 255)
MUTED = (160, 165, 177, 255)

MIPMAP_SIZES = {
    "mipmap-mdpi": 48,
    "mipmap-hdpi": 72,
    "mipmap-xhdpi": 96,
    "mipmap-xxhdpi": 144,
    "mipmap-xxxhdpi": 192,
}


def load_font(bold: bool, size: int) -> ImageFont.ImageFont:
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def generate_icon(px: int = 512) -> Image.Image:
    scale = 2
    s = px * scale
    cx = s / 2.0
    cy = s / 2.0
    img = Image.new("RGBA", (s, s), OBSIDIAN)
    draw = ImageDraw.Draw(img)

    # Subtle radial glow
    for i in range(60):
        r = (s * 0.48) * (1.0 - i / 60.0)
        shade = int(10 + (1.0 - i / 60.0) * 18)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(shade, shade + 2, shade + 8, 255))

    # Outer bezel ring
    r_outer = s * 0.41
    draw.ellipse(
        (cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer),
        outline=ROSE_GOLD,
        width=int(s * 0.022),
    )

    # Subtle inner chapter ring
    r_inner = s * 0.35
    draw.ellipse(
        (cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner),
        outline=(70, 75, 92, 255),
        width=int(s * 0.006),
    )

    # 12 tick marks
    for h in range(12):
        rad = math.radians(h * 30.0 - 90.0)
        is_q = h % 3 == 0
        r1 = s * (0.31 if is_q else 0.33)
        r2 = s * 0.38
        draw.line(
            (cx + r1 * math.cos(rad), cy + r1 * math.sin(rad), cx + r2 * math.cos(rad), cy + r2 * math.sin(rad)),
            fill=ROSE_GOLD if is_q else IVORY,
            width=int(s * (0.018 if is_q else 0.010)),
        )

    # Stylized watch hands forming a crisp V/W silhouette ("WatchFacer")
    def hand(deg: float, length: float, width: float, color: tuple[int, int, int, int]) -> None:
        rad = math.radians(deg - 90.0)
        tip = (cx + length * math.cos(rad), cy + length * math.sin(rad))
        tail = (cx - length * 0.14 * math.cos(rad), cy - length * 0.14 * math.sin(rad))
        draw.line((tail, tip), fill=color, width=int(width))

    hand(304.0, s * 0.22, s * 0.032, IVORY)
    hand(56.0, s * 0.28, s * 0.024, IVORY)
    hand(150.0, s * 0.26, s * 0.010, ROSE_GOLD)

    # Center hub
    r_hub = s * 0.032
    draw.ellipse((cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub), fill=ROSE_GOLD, outline=OBSIDIAN, width=int(s * 0.008))

    # Corner crown accent (play/push badge hint at 2 o'clock)
    crown_rad = math.radians(60.0 - 90.0)
    ccx = cx + s * 0.44 * math.cos(crown_rad)
    ccy = cy + s * 0.44 * math.sin(crown_rad)
    cr = s * 0.036
    draw.ellipse((ccx - cr, ccy - cr, ccx + cr, ccy + cr), fill=ROSE_GOLD_DARK, outline=ROSE_GOLD, width=int(s * 0.008))

    return img.resize((px, px), Image.Resampling.LANCZOS)


def generate_feature_graphic() -> Image.Image:
    w, h = 1024, 500
    img = Image.new("RGBA", (w, h), OBSIDIAN)
    draw = ImageDraw.Draw(img)

    # Subtle diagonal ambient gradient band
    for y in range(h):
        t = y / float(h)
        r = int(9 + t * 10)
        g = int(10 + t * 11)
        b = int(14 + t * 16)
        draw.line((0, y, w, y), fill=(r, g, b, 255))

    # Subtle rose-gold accent line along bottom
    draw.rectangle((0, h - 5, w, h), fill=ROSE_GOLD)

    # Left branding copy
    draw.text((52, 134), "WEAR OS 6+ COMPANION", fill=ROSE_GOLD, font=load_font(True, 16))
    draw.text((52, 168), "WatchFacerPro", fill=IVORY, font=load_font(True, 46))
    draw.text(
        (52, 236),
        "Browse, unlock & 1-tap push\nnative Watch Face Format dials\nstraight to your wrist.",
        fill=MUTED,
        font=load_font(False, 21),
        spacing=10,
    )

    # Pill badges
    pills = [("Watch Face Push", 52), ("Play Billing 9", 248)]
    for label, px in pills:
        pw = len(label) * 9 + 34
        draw.rounded_rectangle((px, 356, px + pw, 394), radius=19, fill=SLATE, outline=ROSE_GOLD_DARK, width=2)
        draw.text((px + pw // 2, 375), label, fill=ROSE_GOLD, font=load_font(True, 14), anchor="mm")

    # Right watch face previews: Starter Classic (behind) + Aviator 1 (hero)
    starter_path = REPO_ROOT / "faces" / "starter-classic" / "res" / "drawable" / "preview.png"
    aviator_path = REPO_ROOT / "faces" / "aviator-1" / "res" / "drawable" / "preview.png"

    if starter_path.is_file():
        starter = Image.open(starter_path).convert("RGBA").resize((200, 200), Image.Resampling.LANCZOS)
        draw.ellipse((782, 180, 992, 390), fill=(4, 5, 8, 190))
        img.alpha_composite(starter, (787, 174))

    if aviator_path.is_file():
        aviator = Image.open(aviator_path).convert("RGBA").resize((292, 292), Image.Resampling.LANCZOS)
        draw.ellipse((574, 108, 876, 410), fill=(4, 5, 8, 225))
        img.alpha_composite(aviator, (579, 102))

    return img


def main() -> None:
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    icon_512 = generate_icon(512)
    icon_512.save(STORE_DIR / "play_icon_512.png")

    for module in ("phone", "wear"):
        res_dir = COMPANION_ROOT / module / "src" / "main" / "res"
        for folder, px in MIPMAP_SIZES.items():
            d = res_dir / folder
            d.mkdir(parents=True, exist_ok=True)
            icon_512.resize((px, px), Image.Resampling.LANCZOS).save(d / "ic_launcher.png")

    feature = generate_feature_graphic()
    feature.save(STORE_DIR / "feature_graphic_1024x500.png")
    print("[ok] Generated WatchFacerPro icons (phone + wear) and Play Store graphics")


if __name__ == "__main__":
    main()
