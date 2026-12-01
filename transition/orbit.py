"""Orbital sunrise: planet limb, glowing atmosphere, rising sun with flare, stars, drifting camera.

World coordinates are the same height-normalized units as the rest of the renderer; the
camera maps world -> screen with a slow push-in and roll around the sun, so the frame is
never completely still.
"""
import functools

import numpy as np

from . import config as C
from .particles import _develop, _empty, _splat, heat_colour, smooth

LIMB_TOP = 0.26                 # top of the planet's curve (76 % of frame height)
PLANET_R = 2.4                  # curvature: limb drops ~16 % of frame height at the edges
PLANET_CY = LIMB_TOP + PLANET_R
SUN_R = 0.018
PIVOT = (0.0, LIMB_TOP)

WHITE_HOT = np.array(C.WHITE_HOT, np.float32)
AMBER = np.array(C.AMBER, np.float32)
BLUE = np.array((0.25, 0.45, 1.0), np.float32)


# --- camera ------------------------------------------------------------------------

def camera(t):
    """(roll radians, zoom) — moves continuously from the settle to the last frame."""
    tau = max(0.0, t - C.T_FILL)
    return np.radians(-1.2 + 0.25 * tau), 1 + 0.006 * tau


def to_world(X, Y, t, parallax=1.0):
    roll, zoom = camera(t)
    roll, zoom = roll * parallax, 1 + (zoom - 1) * parallax
    dx, dy = X - PIVOT[0], Y - PIVOT[1]
    c, s = np.cos(roll), np.sin(roll)
    return (c * dx + s * dy) / zoom + PIVOT[0], (-s * dx + c * dy) / zoom + PIVOT[1]


def to_screen(xw, yw, t, parallax=1.0):
    roll, zoom = camera(t)
    roll, zoom = roll * parallax, 1 + (zoom - 1) * parallax
    dx, dy = xw - PIVOT[0], yw - PIVOT[1]
    c, s = np.cos(roll), np.sin(roll)
    return zoom * (c * dx - s * dy) + PIVOT[0], zoom * (s * dx + c * dy) + PIVOT[1]


# --- sun ---------------------------------------------------------------------------

def _rise(t):
    return float(smooth((t - C.T_SETTLE) / 5.0))


def sun_y(t):
    return LIMB_TOP + 0.04 - 0.05 * _rise(t)


def _visible(t):
    return float(np.clip((LIMB_TOP - (sun_y(t) - SUN_R)) / (2 * SUN_R), 0, 1))


@functools.lru_cache(maxsize=None)
def crest_time():
    lo, hi = C.T_SETTLE, C.T_SETTLE + 5.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if _visible(mid) > 0 else (mid, hi)
    return hi


# --- stars -------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def _stars():
    rng = np.random.default_rng(C.SEED + 4)
    n = 420
    tint = rng.random(n)[:, None]
    col = np.where(tint < 0.6, 1.0, np.where(tint < 0.8, BLUE * 0.5 + 0.5, (1.0, 0.85, 0.6)))
    return dict(
        x=rng.uniform(-1.1, 1.1, n), y=rng.uniform(-0.65, 0.5, n),
        b=0.04 + 0.9 * rng.random(n) ** 6, col=col.astype(np.float32),
        tf=rng.uniform(0.5, 2.5, n), tp=rng.uniform(0, 2 * np.pi, n),
        bucket=np.zeros(n, np.int64),
    )


def _star_layer(t, w, h):
    fade = float(smooth((t - C.T_FILL - 0.3) / 2.0))
    if fade <= 0:
        return _empty(w, h)
    s = _stars()
    tau = t - C.T_FILL
    sx, sy = to_screen(s["x"] - 0.004 * tau, s["y"], t, parallax=0.3)
    # hide stars behind the planet (planet tested in its own world space)
    pxw, pyw = to_world(sx, sy, t)
    behind = np.hypot(pxw, pyw - PLANET_CY) < PLANET_R + 0.004
    twinkle = 0.75 + 0.25 * np.sin(2 * np.pi * s["tf"] * t + s["tp"])
    amp = s["b"] * twinkle * fade * ~behind
    bufs = [_empty(w, h)]
    _splat(bufs, s["bucket"], sx, sy, s["col"] * amp[:, None], w, h)
    return _develop(bufs, (0.6,), h)


# --- the scene -----------------------------------------------------------------------

def orbit_layer(t, X, Y, h, img, weight=1.0):
    w = X.shape[1]
    xw, yw = to_world(X, Y, t)
    dr = np.hypot(xw, yw - PLANET_CY) - PLANET_R      # > 0 sky, < 0 planet
    phi = np.arctan2(xw, PLANET_CY - yw)               # 0 at the top of the limb
    edge = max(0.0015, 1.0 / h)
    outside = smooth(dr / edge + 0.5)

    rise, vis = _rise(t), _visible(t)
    light = 0.35 + 0.65 * vis
    spread = 0.10 + 0.30 * rise                        # sunlight sliding along the curve
    along = np.exp(-(phi / spread) ** 2)
    sky = np.maximum(dr, 0)

    # atmosphere: thin bright band + haze, gold near the sun, cooling to blue far away
    band = np.where(dr > 0, np.exp(-sky / 0.006), np.exp(np.minimum(dr, 0) / 0.0025))
    haze = np.where(dr > 0, np.exp(-sky / 0.045), 0)
    cool = smooth((np.abs(phi) / spread - 1.0) / 1.5)[..., None]
    warm = heat_colour(np.clip(np.abs(phi) / spread * 0.5 + sky / 0.06 * 0.5, 0, 1))
    atm = (2.2 * band + 0.5 * haze) * (0.06 + 1.6 * along * light)
    img += (weight * atm)[..., None] * (warm * (1 - cool) + BLUE * cool)

    # warm sky glow just above the limb near the sun
    glow = np.where(dr > 0, np.exp(-sky / 0.07), 0) * along * light
    img += (weight * 0.35 * glow)[..., None] * heat_colour(np.clip(0.4 + sky / 0.3, 0, 1))

    # faint sunlit sheen on the planet surface just inside the limb
    sheen = np.where(dr < 0, np.exp(np.minimum(dr, 0) / 0.025), 0) * along * light
    img += (weight * 0.12 * sheen)[..., None] * AMBER

    # sun disc (hidden behind the planet) and its glare
    ds = np.hypot(xw, yw - sun_y(t))
    disc = smooth((SUN_R - ds) / 0.002) * outside
    img += (weight * 12.0 * disc)[..., None] * WHITE_HOT
    g = 0.25 + 1.6 * vis
    glare = (g * np.exp(-ds / 0.05) + 0.4 * g * np.exp(-(ds / 0.16) ** 2)) * (0.12 + 0.88 * outside)
    img += (weight * glare)[..., None] * heat_colour(np.clip(ds / 0.3, 0, 1))

    # starburst when the sun crests: flat spikes so they never cross the text
    pulse = float(np.exp(-((t - crest_time() - 0.25) / 0.5) ** 2))
    flare = weight * (0.5 * vis + 1.5 * pulse)
    if flare > 1e-3:
        cx, cy = to_screen(0.0, sun_y(t), t)
        dx, dy = X - cx, Y - cy
        spikes = np.exp(-(dy / 0.0025) ** 2) * np.exp(-np.abs(dx) / 0.35)
        for a in (0.30, -0.30):
            al = dx * np.cos(a) + dy * np.sin(a)
            pe = -dx * np.sin(a) + dy * np.cos(a)
            spikes = spikes + 0.6 * np.exp(-(pe / 0.0018) ** 2) * np.exp(-np.abs(al) / 0.10)
        img += (flare * spikes)[..., None] * WHITE_HOT

    img += weight * _star_layer(t, w, h)
