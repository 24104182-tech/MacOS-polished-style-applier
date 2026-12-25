#!/usr/bin/env python3
"""Generate a sharp macOS Liquid Glass royal cobalt-blue silk-wave wallpaper."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


def _clamp(v: float, lo: float = 0.0, hi: float = 255.0) -> int:
    return int(max(lo, min(hi, round(v))))


def _wave_y(x_norm: float, width: float, height: float, offset_y: float = 0.0) -> float:
    """Smooth diagonal sculptural silk-wave crest inspired by the Liquid Glass reference."""
    # Sweeps from lower-left (0.0, 0.86) rising cleanly through center toward upper-right (0.85, 0.0).
    base = 0.86 - 1.04 * (x_norm ** 0.92) + 0.055 * math.sin(x_norm * math.pi * 2.2 - 0.5)
    return (base + offset_y) * height


def generate(output: Path, width: int = 1920, height: int = 1080) -> Path:
    # 1. Base deep midnight indigo-to-cobalt smooth vertical gradient
    bg = Image.new("RGBA", (width, height), (7, 15, 44, 255))
    bd = ImageDraw.Draw(bg, "RGBA")
    for y in range(0, height, 2):
        t = y / float(height)
        r = _clamp(6 + 18 * (t ** 1.15))
        g = _clamp(16 + 44 * (t ** 0.95) * (1.0 - 0.35 * t))
        b = _clamp(62 + 86 * (1.0 - 0.38 * t))
        bd.rectangle([(0, y), (width, y + 2)], fill=(r, g, b, 255))

    # 2. Broad deep royal-blue ambient lighting behind the diagonal wave
    amb = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ad = ImageDraw.Draw(amb, "RGBA")
    ad.ellipse([-width * 0.15, height * 0.05, width * 0.65, height * 0.78], fill=(28, 72, 198, 120))
    ad.ellipse([width * 0.20, -height * 0.25, width * 1.10, height * 0.68], fill=(26, 78, 224, 175))
    ad.ellipse([width * 0.15, height * 0.42, width * 0.95, height * 1.18], fill=(8, 28, 96, 190))
    # Subtle soft periwinkle-silver glow in the bottom-right corner like the reference
    ad.ellipse([width * 0.66, height * 0.38, width * 1.24, height * 1.28], fill=(162, 184, 232, 185))
    amb = amb.filter(ImageFilter.GaussianBlur(radius=int(width * 0.085)))
    canvas = Image.alpha_composite(bg, amb)

    # 3. Secondary upper translucent blue fold
    fold1 = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    f1d = ImageDraw.Draw(fold1, "RGBA")
    pts_upper = []
    steps = 120
    for i in range(steps + 1):
        xn = i / float(steps)
        pts_upper.append((xn * width, _wave_y(xn, width, height, offset_y=-0.02)))
    pts_upper += [(width, height), (0, height)]
    f1d.polygon(pts_upper, fill=(24, 62, 180, 175))
    fold1 = fold1.filter(ImageFilter.GaussianBlur(radius=18))
    canvas = Image.alpha_composite(canvas, fold1)

    # 4. Sculpted dark-navy shadow trough tucked directly beneath the sweeping crest
    trough = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(trough, "RGBA")
    pts_shadow = []
    for i in range(steps + 1):
        xn = i / float(steps)
        pts_shadow.append((xn * width, _wave_y(xn, width, height, offset_y=0.025)))
    for i in range(steps, -1, -1):
        xn = i / float(steps)
        extra = 0.24 + 0.14 * math.sin(xn * math.pi)
        pts_shadow.append((xn * width, _wave_y(xn, width, height, offset_y=extra)))
    td.polygon(pts_shadow, fill=(5, 16, 62, 225))
    trough = trough.filter(ImageFilter.GaussianBlur(radius=int(width * 0.028)))
    canvas = Image.alpha_composite(canvas, trough)

    # 5. Vibrant royal sapphire sweep directly hugging the upper side of the crest
    sweep = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sweep, "RGBA")
    pts_sweep = []
    for i in range(steps + 1):
        xn = i / float(steps)
        pts_sweep.append((xn * width, _wave_y(xn, width, height, offset_y=0.0)))
    for i in range(steps, -1, -1):
        xn = i / float(steps)
        lift = -0.18 - 0.16 * math.sin(xn * math.pi * 1.1)
        pts_sweep.append((xn * width, _wave_y(xn, width, height, offset_y=lift)))
    sd.polygon(pts_sweep, fill=(46, 102, 240, 170))
    sweep = sweep.filter(ImageFilter.GaussianBlur(radius=int(width * 0.024)))
    canvas = Image.alpha_composite(canvas, sweep)

    # 6. Lower sweeping soft blue-slate silk ridge (bottom-right curve)
    lower = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lower, "RGBA")
    pts_low = []
    for i in range(steps + 1):
        xn = i / float(steps)
        y = (1.16 - 0.62 * (max(0.0, xn - 0.42) ** 0.72) + 0.06 * math.sin(xn * 5.0)) * height
        pts_low.append((xn * width, y))
    pts_low += [(width, height), (0, height)]
    ld.polygon(pts_low, fill=(138, 162, 218, 170))
    lower = lower.filter(ImageFilter.GaussianBlur(radius=int(width * 0.020)))
    canvas = Image.alpha_composite(canvas, lower)

    # 7. Crisp luminous ice-blue silk specular edge along the main crest
    crest_pts = [((i / float(steps)) * width, _wave_y(i / float(steps), width, height, offset_y=0.0)) for i in range(steps + 1)]
    glow_edge = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_edge, "RGBA")
    gd.line(crest_pts, fill=(142, 184, 255, 195), width=max(12, int(width * 0.011)), joint="curve")
    glow_edge = glow_edge.filter(ImageFilter.GaussianBlur(radius=14))
    canvas = Image.alpha_composite(canvas, glow_edge)

    sharp_edge = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sed = ImageDraw.Draw(sharp_edge, "RGBA")
    sed.line(crest_pts, fill=(224, 236, 255, 225), width=max(4, int(width * 0.0032)), joint="curve")
    sharp_edge = sharp_edge.filter(ImageFilter.GaussianBlur(radius=2.8))
    canvas = Image.alpha_composite(canvas, sharp_edge)

    # 8. Subtle secondary light sheen on the upper cobalt silk surface
    mid_pts = [((i / float(steps)) * width, _wave_y(i / float(steps), width, height, offset_y=0.14 + 0.03 * math.sin(i * 0.09))) for i in range(steps + 1)]
    mid_glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    mgd = ImageDraw.Draw(mid_glow, "RGBA")
    mgd.line(mid_pts, fill=(72, 128, 250, 95), width=max(24, int(width * 0.032)), joint="curve")
    mid_glow = mid_glow.filter(ImageFilter.GaussianBlur(radius=38))
    canvas = Image.alpha_composite(canvas, mid_glow)

    # 9. Very light top & bottom atmospheric shading so white glass text pops cleanly
    shade = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shade, "RGBA")
    shd.rectangle([(0, 0), (width, int(height * 0.09))], fill=(4, 10, 32, 85))
    shd.rectangle([(0, int(height * 0.88)), (width, height)], fill=(4, 10, 32, 60))
    shade = shade.filter(ImageFilter.GaussianBlur(radius=28))
    final = Image.alpha_composite(canvas, shade).convert("RGB")

    output.parent.mkdir(parents=True, exist_ok=True)
    final.save(output, format="PNG", optimize=True)
    return output


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "kalios-sonoma-dark.png"
    w = int(sys.argv[2]) if len(sys.argv) > 2 else 1920
    h = int(sys.argv[3]) if len(sys.argv) > 3 else 1080
    out = generate(dest, w, h)
    print(f"Generated Liquid Glass wallpaper: {out}")
