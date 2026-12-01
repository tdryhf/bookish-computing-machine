"""MORNING PRAYER title card: eyebrow, tracked title, gold rule, filler prayer lines."""
import functools
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config as C
from .particles import smooth

FONT_DIR = Path("/usr/share/fonts/opentype/inter")
FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SAFE = 0.06


def _font_path(name):
    p = FONT_DIR / name
    return str(p) if p.exists() else FALLBACK


@functools.lru_cache(maxsize=64)
def _font(name, size):
    return ImageFont.truetype(_font_path(name), max(4, int(size)))


def _ease_out(x):
    x = np.clip(x, 0.0, 1.0)
    return 1 - (1 - x) ** 3


def _measure(s, font, tracking):
    widths = [font.getlength(ch) for ch in s]
    return sum(widths) + tracking * max(0, len(s) - 1), widths


def _fit(s, name, size, tracking_em, max_w):
    """Largest font size <= size whose tracked width fits max_w."""
    while size > 4:
        font = _font(name, size)
        if _measure(s, font, tracking_em * size)[0] <= max_w:
            break
        size *= 0.92
    return _font(name, size), size


def _draw_line(alpha, s, font, size, tracking_em, cx, cy, opacity, blur=0.0):
    """Draw tracked text centred on (cx, cy) into the float alpha canvas (max-combined)."""
    if opacity <= 0 or not s:
        return
    tracking = tracking_em * size
    total, widths = _measure(s, font, tracking)
    asc, desc = font.getmetrics()
    pad = int(3 * blur) + 4
    img = Image.new("L", (int(np.ceil(total)) + 2 * pad, asc + desc + 2 * pad), 0)
    draw = ImageDraw.Draw(img)
    x = pad
    for ch, cw in zip(s, widths):
        draw.text((x, pad), ch, font=font, fill=255)
        x += cw + tracking
    a = np.asarray(img, np.float32) / 255
    if blur > 0.3:
        a = cv2.GaussianBlur(a, (0, 0), blur)
    a *= opacity
    h, w = alpha.shape
    x0 = int(round(cx - img.width / 2))
    y0 = int(round(cy - (asc + desc) / 2 - pad))
    xs, ys = max(0, x0), max(0, y0)
    xe, ye = min(w, x0 + img.width), min(h, y0 + img.height)
    if xe <= xs or ye <= ys:
        return
    sub = a[ys - y0: ye - y0, xs - x0: xe - x0]
    np.maximum(alpha[ys:ye, xs:xe], sub, out=alpha[ys:ye, xs:xe])


def text_layer(t, w, h, eyebrow=C.EYEBROW, title=C.TITLE, lines=C.LINES):
    rgb = np.zeros((h, w, 3), np.float32)
    alpha = np.zeros((h, w), np.float32)
    if t < C.T_TITLE:
        return rgb, alpha
    max_w = w * (1 - 2 * SAFE) - 8
    cx = w / 2
    layers = []   # (alpha, colour) pairs, composited in order

    # eyebrow
    a = np.zeros_like(alpha)
    font, size = _fit(eyebrow, "Inter-Medium.otf", 0.022 * h, 0.45, max_w)
    _draw_line(a, eyebrow, font, size, 0.45, cx, 0.315 * h, float(smooth((t - C.T_TITLE) / 0.8)))
    layers.append((a, C.TEXT_GOLD))

    # title: tracking closes in while it focuses
    a = np.zeros_like(alpha)
    u = float(_ease_out((t - C.T_TITLE) / 1.6))
    tracking = 0.60 + (0.28 - 0.60) * u
    font, size = _fit(title, "InterDisplay-Light.otf", 0.075 * h, 0.60, max_w)
    _draw_line(a, title, font, size, tracking, cx, 0.40 * h, float(smooth((t - C.T_TITLE) / 1.2)),
               blur=6 * (h / 1080) * (1 - u))
    layers.append((a, C.CREAM))

    # gold rule grows from the centre
    a = np.zeros_like(alpha)
    g = float(_ease_out((t - (C.T_TITLE + 0.4)) / 1.1))
    if g > 0:
        half = 0.06 * w * g
        th = max(1, int(round(0.002 * h)))
        y = int(0.465 * h)
        a[y: y + th, int(cx - half): int(cx + half)] = 0.9
    layers.append((a, C.TEXT_GOLD))

    # filler prayer lines, staggered
    specs = [("InterDisplay-LightItalic.otf", 0.040, 0.535, 1.0),
             ("InterDisplay-Light.otf", 0.030, 0.595, 0.8),
             ("InterDisplay-Light.otf", 0.030, 0.645, 0.8)]
    for i, (s, (name, rel, y, op)) in enumerate(zip(lines, specs)):
        a = np.zeros_like(alpha)
        k = float(smooth((t - (C.T_LINES + 0.3 * i)) / 0.8))
        font, size = _fit(s, name, rel * h, 0.02, max_w)
        _draw_line(a, s, font, size, 0.02, cx, (y + 0.012 * (1 - k)) * h, op * k)
        layers.append((a, C.CREAM))

    for a, col in layers:
        c = np.array(col, np.float32) / 255
        rgb = rgb * (1 - a[..., None]) + c * a[..., None]
        alpha = alpha + a * (1 - alpha)
    rgb = np.where(alpha[..., None] > 0, rgb / np.maximum(alpha[..., None], 1e-6), 0)
    return np.clip(rgb, 0, 1), alpha


def composite_text(frame_u8, t, **kw):
    h, w = frame_u8.shape[:2]
    rgb, alpha = text_layer(t, w, h, **kw)
    if alpha.max() == 0:
        return frame_u8
    a = alpha[..., None]
    out = frame_u8.astype(np.float32) * (1 - a) + rgb * 255 * a
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)
