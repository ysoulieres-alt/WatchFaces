#!/usr/bin/env python3
"""Generate crisp 4x-supersampled PNG assets and visual previews for Aviator 1.

Inspired by classic aviation slide-rule panda chronographs with an original
Aviator 1 winged emblem and clean Wear OS Watch Face Format (WFF) layering.
"""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DRAWABLE_NODPI = ROOT / "res" / "drawable-nodpi"
DRAWABLE = ROOT / "res" / "drawable"

SCALE = 4
SIZE = 450
S = SIZE * SCALE  # 1800x1800 supersampled canvas
CX = S // 2
CY = S // 2

# Layout constants in logical 450px units
R_BEZEL_OUT = 224.0
R_SILVER_OUT = 220.0
R_SILVER_IN = 185.0
R_BLACK_SLIDE_IN = 160.0
R_MIN_TICK_OUT = 158.0
R_MIN_TICK_IN = 151.0
R_BATON_OUT = 149.0
R_BATON_IN = 123.0

SUB_DIST = 87.0
SUB_R = 47.0
SUB_9 = (225.0 - SUB_DIST, 225.0)
SUB_3 = (225.0 + SUB_DIST, 225.0)
SUB_6 = (225.0, 225.0 + SUB_DIST)
DATE_CENTER = (225.0, 340.0)
DATE_W = 28.0
DATE_H = 22.0

FONT_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"

# Palette
CRIMSON = (206, 30, 36, 255)
CREAM = (242, 241, 234, 255)
ROSE_GOLD_LIGHT = (232, 182, 150, 255)
ROSE_GOLD_DARK = (158, 108, 78, 255)
LUME_WHITE = (247, 248, 243, 255)


def f(val: float) -> float:
    return val * SCALE


def fi(val: float) -> int:
    return int(round(val * SCALE))


def load_font(path: str, logical_size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, max(1, fi(logical_size)))


def polar(cx: float, cy: float, radius: float, deg_cw_from_12: float) -> tuple[float, float]:
    rad = math.radians(deg_cw_from_12 - 90.0)
    return (cx + radius * math.cos(rad), cy + radius * math.sin(rad))


def log_angle(value: float, ref: float = 60.0) -> float:
    """Return degrees clockwise from 12 o'clock on a base-10 circular slide rule."""
    return (math.log10(value / ref) * 360.0) % 360.0


def draw_rotated_text(
    base: Image.Image,
    text: str,
    font: ImageFont.FreeTypeFont,
    color: tuple[int, int, int, int],
    x: float,
    y: float,
    angle_deg: float,
) -> None:
    """Draw text centered at (x, y) rotated clockwise by angle_deg."""
    tmp_size = max(fi(40), int(font.size * max(2.2, len(text) * 1.1)))
    tmp = Image.new("RGBA", (tmp_size, tmp_size), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bbox = td.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (tmp_size - tw) / 2.0 - bbox[0]
    ty = (tmp_size - th) / 2.0 - bbox[1]
    td.text((tx, ty), text, font=font, fill=color)
    rot = tmp.rotate(-angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    rw, rh = rot.size
    base.alpha_composite(rot, (int(round(x - rw / 2.0)), int(round(y - rh / 2.0))))


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    color: tuple[int, int, int, int],
    cx: float,
    cy: float,
    tracking: float = 0.0,
) -> None:
    if tracking == 0.0:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((cx - tw / 2.0 - bbox[0], cy - th / 2.0 - bbox[1]), text, font=font, fill=color)
        return
    widths = []
    heights = []
    for ch in text:
        bb = draw.textbbox((0, 0), ch, font=font)
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1])
    total_w = sum(widths) + tracking * (len(text) - 1)
    max_h = max(heights) if heights else 0
    x = cx - total_w / 2.0
    for ch, w in zip(text, widths):
        bb = draw.textbbox((0, 0), ch, font=font)
        draw.text((x - bb[0], cy - max_h / 2.0 - bb[1]), ch, font=font, fill=color)
        x += w + tracking


def draw_radial_triangle(
    draw: ImageDraw.ImageDraw,
    angle_deg: float,
    r_base: float,
    r_tip: float,
    half_width: float,
    color: tuple[int, int, int, int],
) -> None:
    tip = polar(CX, CY, f(r_tip), angle_deg)
    rad_perp = math.radians(angle_deg)
    bcx, bcy = polar(CX, CY, f(r_base), angle_deg)
    dx = f(half_width) * math.cos(rad_perp)
    dy = f(half_width) * math.sin(rad_perp)
    p1 = (bcx - dx, bcy - dy)
    p2 = (bcx + dx, bcy + dy)
    draw.polygon([tip, p1, p2], fill=color)


def build_base_metallic_rings(canvas: Image.Image) -> None:
    """Render outer metallic chamfer, brushed silver E6B ring, and satin black dial."""
    # Generate smooth pixel shader at 2x then upscale to 4x for speed & smoothness
    gs = SIZE * 2
    gc = gs / 2.0
    r_pix = Image.new("RGBA", (gs, gs), (0, 0, 0, 0))
    px = r_pix.load()

    scale_g = 2.0
    for y in range(gs):
        dy = y - gc
        for x in range(gs):
            dx = x - gc
            r = math.hypot(dx, dy) / scale_g
            if r > 225.0:
                continue
            ang = math.atan2(dy, dx)

            if r >= 220.2:
                # Outer machined steel bezel edge with subtle light-angle glint
                sheen = 0.5 + 0.5 * math.cos(2.0 * (ang + 0.7))
                if r >= 223.2:
                    v = int(58 + 38 * sheen)
                else:
                    v = int(175 + 52 * sheen)
                px[x, y] = (v, v, min(255, v + 3), 255)
            elif r >= 185.0:
                # Silver-ivory E6B outer slide-rule ring with brushed radial sheen
                sheen = 0.5 + 0.5 * math.cos(2.0 * (ang + 0.9))
                inner_bevel = 1.0 - max(0.0, (186.5 - r) / 1.5) * 0.25 if r < 186.5 else 1.0
                outer_bevel = 1.0 - max(0.0, (r - 218.5) / 1.7) * 0.18 if r > 218.5 else 1.0
                edge_mod = min(inner_bevel, outer_bevel)
                base_r = (218 + 20 * sheen) * edge_mod
                base_g = (218 + 20 * sheen) * edge_mod
                base_b = (212 + 19 * sheen) * edge_mod
                px[x, y] = (int(base_r), int(base_g), int(base_b), 255)
            elif r >= 183.6:
                # Crisp dark recess step between silver ring and black dial
                px[x, y] = (20, 22, 26, 255)
            else:
                # Deep obsidian enamel-black dial with subtle satin center sheen
                t = max(0.0, 1.0 - (r / 183.6) ** 1.6)
                v_r = int(5 + 11 * t)
                v_g = int(6 + 12 * t)
                v_b = int(8 + 14 * t)
                px[x, y] = (v_r, v_g, v_b, 255)

    upscaled = r_pix.resize((S, S), Image.Resampling.BICUBIC)
    canvas.alpha_composite(upscaled)


def draw_slide_rules(canvas: Image.Image) -> None:
    """Draw outer silver and inner black circular E6B logarithmic slide rules."""
    draw = ImageDraw.Draw(canvas)

    # Fine outer & inner hairline divider circles
    for rad, col, width in [
        (220.0, (110, 112, 116, 255), 0.7),
        (195.8, (140, 142, 140, 180), 0.6),
        (185.0, (40, 42, 46, 255), 0.8),
        (183.3, (235, 236, 232, 170), 0.6),
        (160.2, (235, 236, 232, 190), 0.7),
    ]:
        rr = f(rad)
        draw.ellipse((CX - rr, CY - rr, CX + rr, CY + rr), outline=col, width=max(1, fi(width)))

    # Outer silver scale ticks (base-10 logarithmic, 60 at 12 o'clock)
    def outer_tick(val: float, length: float, width: float, color=(20, 22, 24, 255)):
        ang = log_angle(val)
        p1 = polar(CX, CY, f(185.5), ang)
        p2 = polar(CX, CY, f(185.5 + length), ang)
        draw.line([p1, p2], fill=color, width=max(1, fi(width)))

    # Major labeled values on outer ring
    outer_labels = [
        60, 65, 70, 75, 80, 85, 90, 95,
        10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25,
        30, 35, 40, 45, 50, 55,
    ]
    # Subdivisions
    for i in range(100, 150):
        v = i / 10.0
        if i % 10 == 0:
            outer_tick(v, 9.5, 1.15, CRIMSON if i == 100 else (18, 20, 22, 255))
        elif i % 5 == 0:
            outer_tick(v, 7.2, 0.85)
        else:
            outer_tick(v, 4.6, 0.55)
    for i in range(150, 300):
        v = i / 10.0
        if i % 10 == 0:
            outer_tick(v, 9.5, 1.1)
        elif i % 5 == 0:
            outer_tick(v, 6.8, 0.8)
        elif i % 2 == 0:
            outer_tick(v, 4.5, 0.5)
    for i in range(30, 60):
        if i % 5 == 0:
            outer_tick(i, 9.5, 1.1)
        else:
            outer_tick(i, 5.8, 0.65)
    for i in range(60, 100):
        if i % 5 == 0:
            outer_tick(i, 9.5, 1.15, CRIMSON if i == 60 else (18, 20, 22, 255))
        elif i % 1 == 0:
            outer_tick(i, 5.2, 0.55)

    f_outer = load_font(FONT_BOLD, 9.8)
    for val in outer_labels:
        ang = log_angle(val)
        col = CRIMSON if val in (60, 10) else (20, 22, 24, 255)
        x, y = polar(CX, CY, f(207.8), ang)
        # Keep top half upright relative to center, continuous around bezel like real slide rule
        draw_rotated_text(canvas, str(val), f_outer, col, x, y, ang)

    # Outer crimson reference triangles at 60 (12 o'clock), 10, and 36 (STAT)
    draw_radial_triangle(draw, log_angle(60), 200.6, 194.2, 3.0, CRIMSON)
    draw_radial_triangle(draw, log_angle(10), 200.6, 194.2, 2.7, CRIMSON)

    # Inner black slide-rule scale (white ticks mating directly against silver ring)
    def inner_tick(val: float, length: float, width: float, color=(236, 237, 232, 255)):
        ang = log_angle(val)
        p1 = polar(CX, CY, f(182.8), ang)
        p2 = polar(CX, CY, f(182.8 - length), ang)
        draw.line([p1, p2], fill=color, width=max(1, fi(width)))

    for i in range(100, 150):
        v = i / 10.0
        if i % 10 == 0:
            inner_tick(v, 8.8, 1.1, CRIMSON if i == 100 else (238, 239, 234, 255))
        elif i % 5 == 0:
            inner_tick(v, 6.2, 0.8)
        else:
            inner_tick(v, 4.0, 0.5)
    for i in range(150, 300):
        v = i / 10.0
        if i % 10 == 0:
            inner_tick(v, 8.8, 1.0)
        elif i % 5 == 0:
            inner_tick(v, 5.8, 0.7)
        elif i % 2 == 0:
            inner_tick(v, 3.4, 0.4)
    for i in range(30, 60):
        if i % 5 == 0:
            inner_tick(i, 8.8, 1.05)
        else:
            inner_tick(i, 5.0, 0.55)
    for i in range(60, 100):
        if i % 5 == 0:
            inner_tick(i, 8.8, 1.1)
        else:
            inner_tick(i, 4.4, 0.45)

    f_inner = load_font(FONT_REG, 8.0)
    inner_labels = [
        7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25,
        30, 35, 40, 45, 50, 55,
    ]
    for val in inner_labels:
        ang = log_angle(val)
        col = CRIMSON if val == 10 else (228, 230, 224, 255)
        x, y = polar(CX, CY, f(168.4), ang)
        draw_rotated_text(canvas, str(val), f_inner, col, x, y, ang)

    # Aviation unit markers on inner track (MPH / KM / STAT / NAUT)
    f_unit = load_font(FONT_BOLD, 6.4)
    mx, my = polar(CX, CY, f(169.0), 0.0)
    draw_rotated_text(canvas, "MPH", f_unit, LUME_WHITE, mx, my, 0.0)
    kx, ky = polar(CX, CY, f(169.0), 9.0)
    draw_rotated_text(canvas, "KM", f_unit, CRIMSON, kx, ky, 9.0)
    draw_radial_triangle(draw, 5.2, 175.8, 181.2, 1.9, CRIMSON)
    nx, ny = polar(CX, CY, f(168.6), log_angle(33.2))
    draw_rotated_text(canvas, "NAUT", f_unit, (220, 222, 216, 255), nx, ny, log_angle(33.2))
    sx, sy = polar(CX, CY, f(168.6), log_angle(38.1))
    draw_rotated_text(canvas, "STAT", f_unit, (220, 222, 216, 255), sx, sy, log_angle(38.1))
    draw_radial_triangle(draw, log_angle(36.0), 175.8, 181.2, 2.0, CRIMSON)


def draw_minute_track_and_batons(canvas: Image.Image, ambient: bool = False) -> None:
    """Draw 60-minute / quarter-second track and applied metallic baton indices."""
    draw = ImageDraw.Draw(canvas)

    if not ambient:
        # Fine outer minute track
        for i in range(240):
            ang = i * 1.5
            if i % 20 == 0:
                p1 = polar(CX, CY, f(151.0), ang)
                p2 = polar(CX, CY, f(158.8), ang)
                draw.line([p1, p2], fill=(242, 243, 238, 255), width=max(1, fi(1.3)))
            elif i % 4 == 0:
                p1 = polar(CX, CY, f(152.2), ang)
                p2 = polar(CX, CY, f(158.5), ang)
                draw.line([p1, p2], fill=(224, 226, 220, 240), width=max(1, fi(0.95)))
            else:
                p1 = polar(CX, CY, f(154.6), ang)
                p2 = polar(CX, CY, f(158.5), ang)
                draw.line([p1, p2], fill=(175, 178, 172, 180), width=max(1, fi(0.45)))

    shadow_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    baton_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    bd = ImageDraw.Draw(baton_layer)

    def add_baton(angle_deg: float, r_in: float, r_out: float, half_w: float, offset_perp: float = 0.0):
        rad = math.radians(angle_deg - 90.0)
        ux, uy = math.cos(rad), math.sin(rad)
        px_v, py_v = -uy, ux

        def pt(r: float, side: float):
            return (
                CX + ux * f(r) + px_v * f(offset_perp + side),
                CY + uy * f(r) + py_v * f(offset_perp + side),
            )

        poly = [pt(r_in, -half_w), pt(r_out, -half_w), pt(r_out, half_w), pt(r_in, half_w)]
        if ambient:
            # Muted OLED-safe baton outline + dim center fill
            bd.polygon(poly, fill=(68, 72, 78, 255), outline=(120, 126, 132, 255))
            inner = [
                pt(r_in + 2.2, -half_w * 0.55),
                pt(r_out - 2.2, -half_w * 0.55),
                pt(r_out - 2.2, half_w * 0.55),
                pt(r_in + 2.2, half_w * 0.55),
            ]
            bd.polygon(inner, fill=(104, 108, 114, 255))
            return

        # Soft drop shadow
        sh = [(x + f(1.2), y + f(1.6)) for x, y in poly]
        sd.polygon(sh, fill=(0, 0, 0, 185))

        # Metallic beveled silver frame (bright left facet, darker right facet)
        left_poly = [pt(r_in, -half_w), pt(r_out, -half_w), pt(r_out, 0.0), pt(r_in, 0.0)]
        right_poly = [pt(r_in, 0.0), pt(r_out, 0.0), pt(r_out, half_w), pt(r_in, half_w)]
        bd.polygon(left_poly, fill=(235, 237, 234, 255))
        bd.polygon(right_poly, fill=(154, 159, 165, 255))
        # Crisp bright luminous core
        lume = [
            pt(r_in + 2.2, -half_w * 0.56),
            pt(r_out - 2.2, -half_w * 0.56),
            pt(r_out - 2.2, half_w * 0.56),
            pt(r_in + 2.2, half_w * 0.56),
        ]
        bd.polygon(lume, fill=LUME_WHITE)
        # Tiny inner outline for jewel-like crispness
        bd.line(poly + [poly[0]], fill=(88, 92, 98, 170), width=max(1, fi(0.45)))

    for hour in range(12):
        ang = hour * 30.0
        if hour == 0:
            # Iconic double baton at 12 o'clock
            add_baton(ang, 123.0, 149.0, 3.2, -5.2)
            add_baton(ang, 123.0, 149.0, 3.2, 5.2)
        elif hour in (3, 6, 9):
            # Compact crisp baton outside the panda subdial rims
            add_baton(ang, 141.0, 150.0, 3.6)
        else:
            add_baton(ang, R_BATON_IN, R_BATON_OUT, 3.7)

    if not ambient:
        shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=f(1.8)))
        canvas.alpha_composite(shadow_layer)
    canvas.alpha_composite(baton_layer)


def draw_winged_emblem(canvas: Image.Image, ambient: bool = False) -> None:
    """Draw original symmetrical aviation wings emblem + AVIATOR 1 wordmark."""
    draw = ImageDraw.Draw(canvas)
    cy = f(121.0)

    if ambient:
        wing_col = (98, 102, 108, 220)
        text_col = (112, 116, 122, 230)
        sub_col = (84, 88, 94, 210)
    else:
        wing_col = ROSE_GOLD_LIGHT
        text_col = (242, 243, 238, 255)
        sub_col = (210, 212, 206, 255)

    # Original minimal swept delta wings (left + right symmetric)
    for sign in (-1.0, 1.0):
        # Upper main swept wing
        upper = [
            (CX + sign * f(7.5), cy - f(1.5)),
            (CX + sign * f(33.5), cy - f(5.0)),
            (CX + sign * f(27.0), cy + f(0.8)),
            (CX + sign * f(8.0), cy + f(1.6)),
        ]
        # Lower secondary feather
        lower = [
            (CX + sign * f(9.0), cy + f(2.8)),
            (CX + sign * f(23.5), cy + f(2.1)),
            (CX + sign * f(18.5), cy + f(5.2)),
            (CX + sign * f(8.5), cy + f(5.1)),
        ]
        draw.polygon(upper, fill=wing_col, outline=ROSE_GOLD_DARK if not ambient else None)
        draw.polygon(lower, fill=ROSE_GOLD_DARK if not ambient else wing_col)
        if not ambient:
            # Fine metallic wing highlight line
            draw.line(
                [(CX + sign * f(9.5), cy - f(0.8)), (CX + sign * f(29.0), cy - f(3.6))],
                fill=(252, 226, 202, 215),
                width=max(1, fi(0.65)),
            )

    # Center aviation diamond/chevron crest
    diamond = [
        (CX, cy - f(7.2)),
        (CX + f(6.4), cy + f(0.8)),
        (CX, cy + f(7.6)),
        (CX - f(6.4), cy + f(0.8)),
    ]
    draw.polygon(diamond, fill=wing_col, outline=ROSE_GOLD_DARK if not ambient else None)
    inner_d = [
        (CX, cy - f(4.0)),
        (CX + f(3.0), cy + f(0.8)),
        (CX, cy + f(4.4)),
        (CX - f(3.0), cy + f(0.8)),
    ]
    draw.polygon(inner_d, fill=(10, 11, 14, 255) if not ambient else (0, 0, 0, 255))

    # Original wordmark
    f_title = load_font(FONT_BOLD, 12.6)
    f_sub = load_font(FONT_BOLD, 9.2)
    draw_centered_text(draw, "AVIATOR", f_title, text_col, CX, f(143.0), tracking=f(2.4))
    # Subtle side rules flanking "1"
    draw.line([(CX - f(20.0), f(156.5)), (CX - f(8.0), f(156.5))], fill=sub_col, width=max(1, fi(0.65)))
    draw.line([(CX + f(8.0), f(156.5)), (CX + f(20.0), f(156.5))], fill=sub_col, width=max(1, fi(0.65)))
    draw_centered_text(draw, "1", f_sub, sub_col, CX, f(156.5))

    if not ambient:
        f_chrono = load_font(FONT_REG, 7.2)
        draw_centered_text(draw, "CHRONOGRAPH", f_chrono, (208, 210, 206, 245), CX, f(251.5), tracking=f(1.2))
        f_bottom = load_font(FONT_REG, 5.4)
        draw_centered_text(draw, "WEAR", f_bottom, (172, 175, 170, 225), CX - f(17.0), f(370.5), tracking=f(0.7))
        draw_centered_text(draw, "OS", f_bottom, (172, 175, 170, 225), CX + f(14.5), f(370.5), tracking=f(0.7))


def draw_snailed_subdial(
    canvas: Image.Image,
    center_logical: tuple[float, float],
    radius_logical: float,
    mode: str,
) -> None:
    """Render a cream-ivory panda subdial with concentric guilloche snailing."""
    cx_l, cy_l = center_logical
    r_l = radius_logical
    pad = 5.0
    box_s = fi((r_l + pad) * 2.0)
    sub = Image.new("RGBA", (box_s, box_s), (0, 0, 0, 0))
    sc = box_s / 2.0

    # Render cream snailed background per-pixel at half resolution for ultra-clean concentric rings
    gs = box_s // 2
    gc = gs / 2.0
    spix = Image.new("RGBA", (gs, gs), (0, 0, 0, 0))
    px = spix.load()
    for y in range(gs):
        dy = y - gc
        for x in range(gs):
            dx = x - gc
            r = math.hypot(dx, dy) / 2.0
            if r > r_l + 2.2:
                continue
            ang = math.atan2(dy, dx)
            if r > r_l:
                # Recessed machined metallic bevel rim
                bevel_t = (r - r_l) / 2.2
                sheen = 0.5 + 0.5 * math.cos(2.0 * (ang + 0.8))
                v = int((115 - 65 * bevel_t) + 38 * sheen)
                px[x, y] = (v, v, v + 2, 255)
            else:
                # Cream-ivory face with fine concentric circular snailing + subtle top-left sheen
                snailing = 3.2 * math.sin(r * 4.2) if r > 4.0 else 0.0
                sheen = 5.5 * math.cos(ang + 2.3) * (r / r_l)
                recess = -16.0 * max(0.0, (r - (r_l - 3.5)) / 3.5)
                vr = max(0, min(255, int(241 + snailing + sheen + recess)))
                vg = max(0, min(255, int(240 + snailing + sheen + recess)))
                vb = max(0, min(255, int(233 + snailing + sheen + recess)))
                px[x, y] = (vr, vg, vb, 255)

    sub.alpha_composite(spix.resize((box_s, box_s), Image.Resampling.BICUBIC))
    d = ImageDraw.Draw(sub)

    # Fine outer circular ring
    tr = f(r_l - 3.2)
    d.ellipse((sc - tr, sc - tr, sc + tr, sc + tr), outline=(28, 30, 32, 220), width=max(1, fi(0.55)))

    if mode in ("battery", "steps"):
        # 20 ticks (every 5%); major bold at 0, 25, 50, 75
        for i in range(20):
            ang = i * 18.0
            major = i % 5 == 0
            p1 = polar(sc, sc, f(r_l - 3.5), ang)
            p2 = polar(sc, sc, f(r_l - (10.0 if major else 7.2)), ang)
            d.line([p1, p2], fill=(18, 20, 22, 255), width=max(1, fi(1.4 if major else 0.8)))

        f_num = load_font(FONT_BOLD, 8.8)
        f_lbl = load_font(FONT_BOLD, 6.2)
        draw_centered_text(d, "100", f_num, (18, 20, 22, 255), sc, sc - f(r_l - 17.5))
        draw_centered_text(d, "25", f_num, (18, 20, 22, 255), sc + f(r_l - 17.5), sc)
        draw_centered_text(d, "50", f_num, (18, 20, 22, 255), sc, sc + f(r_l - 17.5))
        draw_centered_text(d, "75", f_num, (18, 20, 22, 255), sc - f(r_l - 17.5), sc)
        label = "BAT" if mode == "battery" else "STEP"
        draw_centered_text(d, label, f_lbl, (72, 74, 72, 235), sc, sc + f(14.0), tracking=f(0.9))

    elif mode == "24h_date":
        # 24 ticks (every hour); major at 0/6/12/18
        for i in range(24):
            ang = i * 15.0
            major = i % 6 == 0
            # Skip tick inside bottom date window cutout
            if 10 <= i <= 14:
                continue
            p1 = polar(sc, sc, f(r_l - 3.5), ang)
            p2 = polar(sc, sc, f(r_l - (10.0 if major else 7.0)), ang)
            d.line([p1, p2], fill=(18, 20, 22, 255), width=max(1, fi(1.4 if major else 0.75)))

        f_num = load_font(FONT_BOLD, 9.0)
        f_lbl = load_font(FONT_BOLD, 6.0)
        draw_centered_text(d, "24", f_num, (18, 20, 22, 255), sc, sc - f(r_l - 17.5))
        draw_centered_text(d, "6", f_num, (18, 20, 22, 255), sc + f(r_l - 16.5), sc)
        draw_centered_text(d, "18", f_num, (18, 20, 22, 255), sc - f(r_l - 17.5), sc)
        draw_centered_text(d, "24H", f_lbl, (72, 74, 72, 235), sc, sc - f(13.5), tracking=f(0.8))

        # Crisp recessed rectangular Date Window at bottom of 6 o'clock subdial
        dw_cx = sc
        dw_cy = sc + f(DATE_CENTER[1] - cy_l)
        hw = f(DATE_W / 2.0)
        hh = f(DATE_H / 2.0)
        # Outer bevel frame
        d.rectangle(
            (dw_cx - hw - f(1.6), dw_cy - hh - f(1.6), dw_cx + hw + f(1.6), dw_cy + hh + f(1.6)),
            fill=(152, 152, 148, 255),
            outline=(58, 60, 62, 255),
            width=max(1, fi(0.7)),
        )
        # Inner crisp white date plate
        d.rectangle(
            (dw_cx - hw, dw_cy - hh, dw_cx + hw, dw_cy + hh),
            fill=(252, 252, 248, 255),
            outline=(88, 90, 92, 255),
            width=max(1, fi(0.6)),
        )
        # Subtle top inner shadow inside date aperture
        d.rectangle(
            (dw_cx - hw + f(0.5), dw_cy - hh + f(0.5), dw_cx + hw - f(0.5), dw_cy - hh + f(2.8)),
            fill=(0, 0, 0, 26),
        )

    px_x = int(round(f(cx_l) - box_s / 2.0))
    px_y = int(round(f(cy_l) - box_s / 2.0))
    canvas.alpha_composite(sub, (px_x, px_y))


def make_dial_active() -> Image.Image:
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    build_base_metallic_rings(canvas)
    draw_slide_rules(canvas)
    draw_minute_track_and_batons(canvas, ambient=False)
    draw_winged_emblem(canvas, ambient=False)
    draw_snailed_subdial(canvas, SUB_9, SUB_R, "battery")
    draw_snailed_subdial(canvas, SUB_3, SUB_R, "steps")
    draw_snailed_subdial(canvas, SUB_6, SUB_R, "24h_date")
    return canvas.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def make_dial_ambient() -> Image.Image:
    """Minimal OLED-safe ambient layer (transparent background, dim indices & date frame)."""
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # Very faint outer dial ring for round-screen definition
    rr = f(158.0)
    draw.ellipse((CX - rr, CY - rr, CX + rr, CY + rr), outline=(42, 44, 48, 220), width=max(1, fi(0.8)))
    draw_minute_track_and_batons(canvas, ambient=True)
    draw_winged_emblem(canvas, ambient=True)

    # Subtle date frame outline at 6 o'clock
    dw_cx, dw_cy = f(DATE_CENTER[0]), f(DATE_CENTER[1])
    hw, hh = f(DATE_W / 2.0), f(DATE_H / 2.0)
    draw.rectangle(
        (dw_cx - hw, dw_cy - hh, dw_cx + hw, dw_cy + hh),
        outline=(78, 82, 88, 220),
        width=max(1, fi(0.9)),
    )
    return canvas.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def make_subdial_hand() -> Image.Image:
    """Tightly cropped glossy black lance subdial hand (pivot at center)."""
    w_l, h_l = 18, 96
    cw, ch = w_l * SCALE, h_l * SCALE
    cx, cy = cw / 2.0, ch / 2.0
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    # Subtle drop shadow
    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    hand_poly = [
        (cx, cy - f(38.0)),
        (cx + f(2.1), cy - f(2.0)),
        (cx + f(2.6), cy + f(10.0)),
        (cx, cy + f(12.2)),
        (cx - f(2.6), cy + f(10.0)),
        (cx - f(2.1), cy - f(2.0)),
    ]
    sd.polygon([(x + f(1.0), y + f(1.4)) for x, y in hand_poly], fill=(0, 0, 0, 100))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=f(1.0)))
    img.alpha_composite(sh)

    d = ImageDraw.Draw(img)
    # Glossy charcoal-black hand body with light edge highlight
    left = [
        (cx, cy - f(38.0)),
        (cx, cy + f(12.2)),
        (cx - f(2.6), cy + f(10.0)),
        (cx - f(2.1), cy - f(2.0)),
    ]
    right = [
        (cx, cy - f(38.0)),
        (cx + f(2.1), cy - f(2.0)),
        (cx + f(2.6), cy + f(10.0)),
        (cx, cy + f(12.2)),
    ]
    d.polygon(left, fill=(46, 48, 52, 255))
    d.polygon(right, fill=(14, 15, 18, 255))

    # Center cap
    r_cap = f(4.1)
    d.ellipse((cx - r_cap, cy - r_cap, cx + r_cap, cy + r_cap), fill=(175, 178, 182, 255), outline=(42, 44, 48, 255), width=max(1, fi(0.5)))
    r_in = f(1.9)
    d.ellipse((cx - r_in, cy - r_in, cx + r_in, cy + r_in), fill=(26, 28, 32, 255))
    return img.resize((w_l, h_l), Image.Resampling.LANCZOS)


def make_baton_hand(
    w_l: int,
    h_l: int,
    tip_len: float,
    tail_len: float,
    half_w: float,
    lume_w: float,
    ambient: bool = False,
) -> Image.Image:
    """Create a faceted brushed-silver Navitimer-style baton/syringe watch hand."""
    cw, ch = w_l * SCALE, h_l * SCALE
    cx, cy = cw / 2.0, ch / 2.0
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    shoulder = tip_len - 13.0
    poly = [
        (cx, cy - f(tip_len)),
        (cx + f(half_w * 0.92), cy - f(shoulder)),
        (cx + f(half_w), cy + f(tail_len - 3.0)),
        (cx + f(half_w * 0.65), cy + f(tail_len)),
        (cx - f(half_w * 0.65), cy + f(tail_len)),
        (cx - f(half_w), cy + f(tail_len - 3.0)),
        (cx - f(half_w * 0.92), cy - f(shoulder)),
    ]

    if ambient:
        d = ImageDraw.Draw(img)
        d.polygon(poly, fill=(28, 30, 34, 255), outline=(140, 146, 154, 255))
        lume = [
            (cx - f(lume_w), cy - f(shoulder + 2.0)),
            (cx + f(lume_w), cy - f(shoulder + 2.0)),
            (cx + f(lume_w), cy - f(12.0)),
            (cx - f(lume_w), cy - f(12.0)),
        ]
        d.polygon(lume, fill=(116, 122, 130, 255))
        r_hub = f(half_w + 3.2)
        d.ellipse((cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub), fill=(36, 38, 42, 255), outline=(136, 142, 148, 255), width=max(1, fi(0.8)))
        return img.resize((w_l, h_l), Image.Resampling.LANCZOS)

    # Drop shadow for crisp depth over black & cream panda subdials
    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.polygon([(x + f(2.0), y + f(2.8)) for x, y in poly], fill=(0, 0, 0, 145))
    r_sh_hub = f(half_w + 4.2)
    sd.ellipse((cx + f(2.0) - r_sh_hub, cy + f(2.8) - r_sh_hub, cx + f(2.0) + r_sh_hub, cy + f(2.8) + r_sh_hub), fill=(0, 0, 0, 145))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=f(2.2)))
    img.alpha_composite(sh)

    d = ImageDraw.Draw(img)
    left = [
        (cx, cy - f(tip_len)),
        (cx, cy + f(tail_len)),
        (cx - f(half_w * 0.65), cy + f(tail_len)),
        (cx - f(half_w), cy + f(tail_len - 3.0)),
        (cx - f(half_w * 0.92), cy - f(shoulder)),
    ]
    right = [
        (cx, cy - f(tip_len)),
        (cx + f(half_w * 0.92), cy - f(shoulder)),
        (cx + f(half_w), cy + f(tail_len - 3.0)),
        (cx + f(half_w * 0.65), cy + f(tail_len)),
        (cx, cy + f(tail_len)),
    ]
    d.polygon(left, fill=(242, 244, 240, 255))
    d.polygon(right, fill=(148, 154, 160, 255))
    d.line(poly + [poly[0]], fill=(72, 76, 82, 185), width=max(1, fi(0.55)))

    # Luminous white center strip
    lume = [
        (cx, cy - f(shoulder + 5.0)),
        (cx + f(lume_w), cy - f(shoulder - 1.0)),
        (cx + f(lume_w), cy - f(12.0)),
        (cx - f(lume_w), cy - f(12.0)),
        (cx - f(lume_w), cy - f(shoulder - 1.0)),
    ]
    d.polygon(lume, fill=LUME_WHITE, outline=(120, 124, 128, 120))

    # Brushed steel center hub base
    r_hub = f(half_w + 3.8)
    d.ellipse((cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub), fill=(215, 218, 220, 255), outline=(92, 96, 102, 255), width=max(1, fi(0.7)))
    return img.resize((w_l, h_l), Image.Resampling.LANCZOS)


def make_second_hand_layers() -> tuple[Image.Image, Image.Image]:
    """Return (tinted_needle_white_mask, untinted_arrow_tip_and_cap)."""
    w_l, h_l = 30, 356
    cw, ch = w_l * SCALE, h_l * SCALE
    cx, cy = cw / 2.0, ch / 2.0

    # Layer 1: Pure white needle + circular counterweight ring (tinted via WFF tintColor)
    needle = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    nd = ImageDraw.Draw(needle)
    # Main slender needle from tail counterweight to tip arrow base
    needle_poly = [
        (cx - f(0.95), cy - f(140.0)),
        (cx + f(0.95), cy - f(140.0)),
        (cx + f(1.35), cy + f(26.0)),
        (cx - f(1.35), cy + f(26.0)),
    ]
    nd.polygon(needle_poly, fill=(255, 255, 255, 255))
    # Tail needle past counterweight ring
    nd.rectangle((cx - f(1.0), cy + f(40.0), cx + f(1.0), cy + f(49.0)), fill=(255, 255, 255, 255))
    # Iconic hollow circular counterweight ring on tail (y = +33)
    cw_cy = cy + f(33.0)
    r_out = f(7.0)
    nd.ellipse((cx - r_out, cw_cy - r_out, cx + r_out, cw_cy + r_out), outline=(255, 255, 255, 255), width=max(1, fi(2.1)))
    # Hub circle base in accent color
    r_hub = f(6.4)
    nd.ellipse((cx - r_hub, cy - r_hub, cx + r_hub, cy + r_hub), fill=(255, 255, 255, 255))

    # Layer 2: Untinted crisp white triangular arrow tip + brushed silver center pinion cap
    tip = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    td = ImageDraw.Draw(tip)
    arrow = [
        (cx, cy - f(160.0)),
        (cx + f(4.3), cy - f(136.5)),
        (cx - f(4.3), cy - f(136.5)),
    ]
    td.polygon(arrow, fill=(255, 255, 255, 255), outline=(120, 124, 128, 160))
    # Silver center cap & dimple
    r_cap = f(5.4)
    td.ellipse((cx - r_cap, cy - r_cap, cx + r_cap, cy + r_cap), fill=(230, 232, 234, 255), outline=(88, 92, 98, 255), width=max(1, fi(0.6)))
    r_dim = f(1.8)
    td.ellipse((cx - r_dim, cy - r_dim, cx + r_dim, cy + r_dim), fill=(54, 58, 62, 255))

    return (
        needle.resize((w_l, h_l), Image.Resampling.LANCZOS),
        tip.resize((w_l, h_l), Image.Resampling.LANCZOS),
    )


def tint_image(img: Image.Image, color_rgb: tuple[int, int, int]) -> Image.Image:
    r, g, b = color_rgb
    _, _, _, a = img.split()
    colored = Image.new("RGBA", img.size, (r, g, b, 255))
    colored.putalpha(a)
    return colored


def paste_rotated(base: Image.Image, layer: Image.Image, cx: float, cy: float, angle_deg: float) -> None:
    rot = layer.rotate(-angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    rw, rh = rot.size
    base.alpha_composite(rot, (int(round(cx - rw / 2.0)), int(round(cy - rh / 2.0))))


def render_preview(
    dial: Image.Image,
    sub_hand: Image.Image,
    hour_hand: Image.Image,
    minute_hand: Image.Image,
    sec_needle: Image.Image | None,
    sec_tip: Image.Image | None,
    accent_rgb: tuple[int, int, int] = (223, 34, 41),
    ambient: bool = False,
    hour: int = 10,
    minute: int = 9,
    second: float = 34.0,
    battery_pct: float = 78.0,
    step_pct: float = 64.0,
    day: int = 29,
) -> Image.Image:
    out = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 255))
    out.alpha_composite(dial)
    draw = ImageDraw.Draw(out)

    # Date numeral inside recessed date window (logical 450px space)
    f_date = ImageFont.truetype(FONT_BOLD, 14)
    date_col = (128, 132, 138, 255) if ambient else (20, 22, 24, 255)
    draw_centered_text(draw, str(day), f_date, date_col, DATE_CENTER[0], DATE_CENTER[1])

    if not ambient:
        paste_rotated(out, sub_hand, SUB_9[0], SUB_9[1], battery_pct * 3.6)
        paste_rotated(out, sub_hand, SUB_3[0], SUB_3[1], step_pct * 3.6)
        paste_rotated(out, sub_hand, SUB_6[0], SUB_6[1], ((hour % 24) + minute / 60.0) * 15.0)

    hour_angle = ((hour % 12) + minute / 60.0 + second / 3600.0) * 30.0
    minute_angle = (minute + second / 60.0) * 6.0
    paste_rotated(out, hour_hand, 225.0, 225.0, hour_angle)
    paste_rotated(out, minute_hand, 225.0, 225.0, minute_angle)

    if not ambient and sec_needle is not None and sec_tip is not None:
        sec_angle = second * 6.0
        paste_rotated(out, tint_image(sec_needle, accent_rgb), 225.0, 225.0, sec_angle)
        paste_rotated(out, sec_tip, 225.0, 225.0, sec_angle)

    # Apply crisp circular watch mask
    mask = Image.new("L", (SIZE * 2, SIZE * 2), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((0, 0, SIZE * 2 - 1, SIZE * 2 - 1), fill=255)
    mask = mask.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    final = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    final.paste(out, (0, 0), mask)
    return final


def main() -> None:
    DRAWABLE_NODPI.mkdir(parents=True, exist_ok=True)
    DRAWABLE.mkdir(parents=True, exist_ok=True)

    print("Generating dial_bg.png...")
    dial_active = make_dial_active()
    dial_active.save(DRAWABLE_NODPI / "dial_bg.png", optimize=True)

    print("Generating dial_ambient.png...")
    dial_ambient = make_dial_ambient()
    dial_ambient.save(DRAWABLE_NODPI / "dial_ambient.png", optimize=True)

    print("Generating subdial_hand.png...")
    sub_hand = make_subdial_hand()
    sub_hand.save(DRAWABLE_NODPI / "subdial_hand.png", optimize=True)

    print("Generating main hands...")
    hour_hand = make_baton_hand(36, 268, tip_len=108.0, tail_len=21.0, half_w=5.8, lume_w=2.3, ambient=False)
    minute_hand = make_baton_hand(32, 344, tip_len=148.0, tail_len=25.0, half_w=4.8, lume_w=1.8, ambient=False)
    hour_hand_amb = make_baton_hand(36, 268, tip_len=108.0, tail_len=21.0, half_w=5.8, lume_w=2.0, ambient=True)
    minute_hand_amb = make_baton_hand(32, 344, tip_len=148.0, tail_len=25.0, half_w=4.8, lume_w=1.6, ambient=True)
    sec_needle, sec_tip = make_second_hand_layers()

    hour_hand.save(DRAWABLE_NODPI / "hour_hand.png", optimize=True)
    minute_hand.save(DRAWABLE_NODPI / "minute_hand.png", optimize=True)
    hour_hand_amb.save(DRAWABLE_NODPI / "hour_hand_ambient.png", optimize=True)
    minute_hand_amb.save(DRAWABLE_NODPI / "minute_hand_ambient.png", optimize=True)
    sec_needle.save(DRAWABLE_NODPI / "second_hand_needle.png", optimize=True)
    sec_tip.save(DRAWABLE_NODPI / "second_hand_tip.png", optimize=True)

    print("Generating preview.png (10:09:34, Classic Crimson)...")
    preview = render_preview(
        dial_active, sub_hand, hour_hand, minute_hand, sec_needle, sec_tip,
        accent_rgb=(223, 34, 41), ambient=False,
    )
    preview.save(DRAWABLE / "preview.png", optimize=True)

    # Also save inspection previews in build/previews/ (gitignored)
    previews_dir = ROOT / "build" / "previews"
    previews_dir.mkdir(parents=True, exist_ok=True)
    preview.save(previews_dir / "active_crimson.png")

    amb_preview = render_preview(
        dial_ambient, sub_hand, hour_hand_amb, minute_hand_amb, None, None,
        ambient=True,
    )
    amb_preview.save(previews_dir / "ambient.png")

    # 2x2 theme sheet
    themes = [
        ("Classic Crimson", (223, 34, 41)),
        ("Aviation Amber", (229, 160, 36)),
        ("Ice Blue", (57, 160, 255)),
        ("Racing Green", (45, 198, 83)),
    ]
    sheet = Image.new("RGBA", (940, 940), (14, 15, 18, 255))
    sd = ImageDraw.Draw(sheet)
    f_cap = load_font(FONT_BOLD, 4.0)  # tiny? use direct size below
    f_cap = ImageFont.truetype(FONT_BOLD, 18)
    for idx, (label, rgb) in enumerate(themes):
        col_i = idx % 2
        row_i = idx // 2
        ox = 15 + col_i * 460
        oy = 15 + row_i * 460
        tile = render_preview(
            dial_active, sub_hand, hour_hand, minute_hand, sec_needle, sec_tip,
            accent_rgb=rgb, ambient=False, second=34.0 + idx * 0.0,
        )
        tile_s = tile.resize((420, 420), Image.Resampling.LANCZOS)
        sheet.alpha_composite(tile_s, (ox + 15, oy))
        bb = sd.textbbox((0, 0), label, font=f_cap)
        tw = bb[2] - bb[0]
        sd.text((ox + 225 - tw / 2.0, oy + 425), label, font=f_cap, fill=(225, 227, 222, 255))
    sheet.save(previews_dir / "themes_grid.png")
    print("Done! Assets written to res/drawable-nodpi/ and res/drawable/preview.png")


if __name__ == "__main__":
    main()
