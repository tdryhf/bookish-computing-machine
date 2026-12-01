"""Frame renderer: builds an HDR linear-light frame from analytic layers, then tonemaps.

Coordinates are height-normalized: (0, 0) is the frame centre, y points down,
1.0 = frame height. Times are transition-local seconds (see config).
"""
import functools

import cv2
import numpy as np

from . import config as C
from .particles import dust_layer, heat_colour, mote_layer, smooth, spark_layer
from .text import composite_text

WHITE_HOT = np.array(C.WHITE_HOT, np.float32)
GOLD = np.array(C.GOLD, np.float32)
AMBER = np.array(C.AMBER, np.float32)
EMBER = np.array((0.55, 0.12, 0.03), np.float32)

HORIZON_Y = 0.30           # 0.80 of frame height, in centre-relative units
RING_FRINGE = (1.0, 0.985, 0.97)


@functools.lru_cache(maxsize=4)
def _grid(w, h):
    x = ((np.arange(w, dtype=np.float32) + 0.5) - w / 2) / h
    y = ((np.arange(h, dtype=np.float32) + 0.5) - h / 2) / h
    X, Y = np.meshgrid(x, y)
    return X, Y, np.hypot(X, Y), np.arctan2(Y, X)


@functools.lru_cache(maxsize=None)
def _noise_coeffs():
    rng = np.random.default_rng(C.SEED + 3)
    ring = [(k, rng.uniform(0.3, 1.0) / k ** 0.5, rng.uniform(0, 2 * np.pi), rng.uniform(-1, 1))
            for k in range(3, 10)]
    rays = [(int(k), rng.uniform(0, 2 * np.pi)) for k in rng.integers(7, 41, 8)]
    return ring, rays


def _ease_out_cubic(x):
    x = np.clip(x, 0.0, 1.0)
    return 1 - (1 - x) ** 3


def _gauss(d2, sigma):
    return np.exp(-d2 / (2 * sigma * sigma))


def _px(h, px):
    """A length of `px` pixels in normalized units."""
    return px / h


# --- the collapse: core point ---------------------------------------------------

def _core(t, X, Y, R, h, img):
    if t < C.T_SPIRAL or t >= C.T_BURST:
        return
    if t < C.T_POINT:
        u = (t - C.T_SPIRAL) / (C.T_POINT - C.T_SPIRAL)
        inten, sigma = 30 * u ** 3, 0.006
    else:
        u = (t - C.T_POINT) / (C.T_BURST - C.T_POINT)
        inten = (30 + 30 * u) * (1 + 0.08 * np.sin(2 * np.pi * 30 * t))
        sigma = 0.006 + (0.0022 - 0.006) * u
    sigma = max(sigma, _px(h, 1.5))
    r2 = R * R
    img += (inten * _gauss(r2, sigma))[..., None] * WHITE_HOT
    halo = 0.25 * min(1.0, inten / 30)
    img += (halo * _gauss(r2, 0.04))[..., None] * GOLD
    streak_h = max(0.0015, _px(h, 0.8))
    streak = 0.6 * min(1.0, inten / 30) * _gauss(Y * Y, streak_h) * np.exp(-np.abs(X) / 0.35)
    img += streak[..., None] * GOLD


# --- the burst ---------------------------------------------------------------------

def _fill_params(s):
    rho = 0.03 + 1.7 * _ease_out_cubic(s / 1.1)
    amp = 1.7 * smooth(s / 0.45) * (1 - 0.3 * smooth((s - 0.8) / 0.6))
    return rho, amp


def _burst(t, X, Y, R, TH, h, img):
    s = t - C.T_BURST
    if s < 0:
        return
    ring_c, rays_c = _noise_coeffs()

    # flash core
    if s < 1.0:
        sig = 0.004 + 0.2 * s
        img += (50 * np.exp(-s / 0.10) * _gauss(R * R, sig))[..., None] * WHITE_HOT
        streak = 1.5 * np.exp(-s / 0.4) * _gauss(Y * Y, 0.002 + 0.01 * s) * np.exp(-np.abs(X) / 0.6)
        img += streak[..., None] * GOLD

    # shockwave ring with organic edge and a rose/gold colour fringe
    if s < 2.0:
        x = s / 1.4
        radius = 1.35 * _ease_out_cubic(x)
        width = 0.008 + 0.06 * min(x, 1.0)
        inten = 3.0 * np.exp(-s / 0.5) * smooth(s / 0.04)
        wobble = sum(a * np.sin(k * TH + p + 1.5 * w * s) for k, a, p, w in ring_c)
        rr = radius * (1 + 0.035 * wobble)
        col = np.array((1.0, 0.75, 0.45), np.float32)
        for c, f in enumerate(RING_FRINGE):
            img[..., c] += inten * col[c] * np.exp(-((R - rr * f) / width) ** 2)

    # god rays
    if s < 2.8:
        env = smooth(s / 0.08) * (1 - smooth((s - 0.6) / 2.2))
        ang = sum(np.sin(k * TH + p + 0.15 * s) for k, p in rays_c) / len(rays_c)
        rays = ((ang + 1) / 2) ** 6
        img += (1.5 * env * rays * np.exp(-R / 0.5) * smooth(R / 0.02))[..., None] * GOLD

    # the fill: light floods the frame, then settles into the horizon
    rho, amp = _fill_params(min(s, C.T_FILL - C.T_BURST))
    k = float(smooth((t - C.T_FILL) / (C.T_SETTLE - C.T_FILL)))
    if k < 1:
        cy = k * HORIZON_Y * 0.9
        sx = rho * (1 - k) + 0.8 * k
        sy = rho * (1 - k) + 0.10 * k
        q = np.sqrt((X / sx) ** 2 + ((Y - cy) / sy) ** 2)
        img += ((amp * (1 - k)) * np.exp(-q * q))[..., None] * heat_colour(np.clip(q * 1.7, 0, 1))
    if k > 0:
        _card(t, X, Y, h, img, k)


# --- the morning card: black sky, gold sunrise ---------------------------------------

def _card(t, X, Y, h, img, weight=1.0):
    d = HORIZON_Y - Y
    above = d >= 0
    glow_v = np.where(above, np.exp(-np.maximum(d, 0) / 0.075), np.exp(np.minimum(d, 0) / 0.012))
    glow = weight * 1.1 * glow_v * np.exp(-(X / 0.75) ** 2)
    q = np.clip(d / 0.25, 0, 1)
    sky = heat_colour(np.clip(q * 1.2 + 0.15, 0, 1))
    deep = smooth((q - 0.6) / 0.4)[..., None]
    img += glow[..., None] * (sky * (1 - deep) + EMBER * deep)

    line_w = max(0.0022, _px(h, 1.2))
    line = weight * 2.5 * np.exp(-((Y - HORIZON_Y) / line_w) ** 2) * np.exp(-(X / 0.55) ** 2)
    img += line[..., None] * WHITE_HOT

    rise = 0.04 * float(smooth((t - C.T_SETTLE) / 6.0))
    rs = np.hypot(X, Y - (HORIZON_Y + 0.06 - rise))
    mask = smooth(d / max(0.002, _px(h, 1.0)))
    disc = smooth((0.065 - rs) / 0.004) * mask
    img += (weight * 4.0 * disc)[..., None] * WHITE_HOT
    img += (weight * 1.0 * np.exp(-(rs / 0.14) ** 2) * mask)[..., None] * GOLD


# --- assembly + tonemap ---------------------------------------------------------------

def _bloom(img, h):
    w = img.shape[1]
    sw, sh = max(1, w // 4), max(1, h // 4)
    small = cv2.resize(img, (sw, sh), interpolation=cv2.INTER_AREA)
    b = 0.6 * cv2.GaussianBlur(small, (0, 0), max(0.5, 0.02 * sh)) \
        + 0.4 * cv2.GaussianBlur(small, (0, 0), max(0.5, 0.07 * sh))
    return cv2.resize(b, (w, h), interpolation=cv2.INTER_LINEAR)


def scene_linear(t, w, h):
    img = np.zeros((h, w, 3), np.float32)
    if t < C.T_DUST:
        return img
    X, Y, R, TH = _grid(w, h)
    img += dust_layer(t, w, h)
    img += spark_layer(t, w, h)
    img += mote_layer(t, w, h)
    _core(t, X, Y, R, h, img)
    _burst(t, X, Y, R, TH, h, img)
    img += 0.18 * _bloom(img, h)
    return img


def to_8bit(img, frame_index):
    x = np.maximum(img, 0)
    a = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
    srgb = np.where(a <= 0.0031308, 12.92 * a, 1.055 * np.power(a, 1 / 2.4) - 0.055)
    v = srgb * 255
    rng = np.random.default_rng(C.SEED * 100003 + frame_index)
    h, w = v.shape[:2]
    grain = 1 + 0.02 * (1 - 0.75 * a.max(axis=2, keepdims=True)) * rng.standard_normal((h, w, 1), dtype=np.float32)
    dither = (rng.random((h, w, 3), dtype=np.float32) - rng.random((h, w, 3), dtype=np.float32))
    v = v * grain + dither * np.clip(v, 0, 1)
    return np.clip(np.rint(v), 0, 255).astype(np.uint8)


def render_frame(t, w, h, show_text=True):
    frame = to_8bit(scene_linear(t, w, h), int(round(t * C.FPS)))
    if show_text:
        frame = composite_text(frame, t)
    return frame
