"""Particle layers: gold dust (collapse), sparks (burst), ambient motes (title hold).

Positions are in height-normalized units: (0, 0) is the frame centre, y points down,
and 1.0 equals the frame height. All randomness is seeded from config.SEED.
"""
import functools

import cv2
import numpy as np

from . import config as C

SHUTTER = 0.5 / C.FPS      # 180-degree shutter
NSUB = 6                   # motion-blur sub-samples per frame

HOLI = np.array([(1.0, 0.18, 0.50), (0.25, 0.95, 0.35), (0.20, 0.60, 1.00),
                 (1.0, 0.85, 0.10), (1.0, 0.35, 0.10)], np.float32)
GOLD = np.array(C.GOLD, np.float32)
WHITE_HOT = np.array(C.WHITE_HOT, np.float32)
AMBER = np.array(C.AMBER, np.float32)


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def heat_colour(q):
    """0 -> white-hot, 0.5 -> gold, 1 -> amber. q has any shape; returns (..., 3)."""
    q = np.asarray(q, np.float32)[..., None]
    a = smooth(q / 0.5)
    b = smooth((q - 0.5) / 0.5)
    return (WHITE_HOT * (1 - a) + GOLD * a) * (1 - b) + AMBER * b


def _empty(w, h):
    return np.zeros((h, w, 3), np.float32)


def _splat(bufs, bucket, x, y, val, w, h):
    """Bilinear-splat points (normalized coords) with RGB values into per-bucket buffers."""
    px = w / 2 + x * h - 0.5
    py = h / 2 + y * h - 0.5
    x0 = np.floor(px).astype(np.int64)
    y0 = np.floor(py).astype(np.int64)
    fx = (px - x0)[:, None]
    fy = (py - y0)[:, None]
    for dx, dy, wt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                       (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi, yi = x0 + dx, y0 + dy
        ok = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        for b, buf in enumerate(bufs):
            sel = ok & (bucket == b)
            if sel.any():
                np.add.at(buf, (yi[sel], xi[sel]), val[sel] * wt[sel])


def _develop(bufs, sigmas_1080, h):
    """Blur each bucket by its depth-of-field sigma and sum."""
    out = np.zeros_like(bufs[0])
    for buf, s in zip(bufs, sigmas_1080):
        sig = max(0.7, s * h / 1080)
        out += cv2.GaussianBlur(buf, (0, 0), sig) * (2 * np.pi * sig * sig)
    return out


# --- gold dust -------------------------------------------------------------------

DUST_SIGMAS = (1.0, 2.5, 6.0)


@functools.lru_cache(maxsize=None)
def _dust():
    rng = np.random.default_rng(C.SEED)
    n = 1400
    bucket = rng.choice(3, n, p=[0.7, 0.22, 0.08])
    return dict(
        r0=np.sqrt(rng.uniform(0.15 ** 2, 0.95 ** 2, n)),
        th0=rng.uniform(0, 2 * np.pi, n),
        om=0.10 + 0.08 * rng.random(n),
        bucket=bucket,
        t_in=C.T_DUST + rng.uniform(0, 0.6, n),
        delay=rng.uniform(0, 0.35, n),
        ff=rng.uniform(2, 6, n),
        fp=rng.uniform(0, 2 * np.pi, n),
        holi=HOLI[rng.integers(0, len(HOLI), n)],
        gold=heat_colour(rng.uniform(0.15, 0.7, n)),
        bright=rng.uniform(0.6, 1.4, n) * np.array([1.6, 0.9, 0.35])[bucket],
        wob=rng.uniform(0, 2 * np.pi, n),
    )


def _dust_pos(d, t):
    span = C.T_POINT - C.T_SPIRAL - d["delay"]
    u = np.clip((t - C.T_SPIRAL - d["delay"]) / span, 0, 1)
    r = d["r0"] * (1 - u ** 2) * (1 + 0.02 * np.sin(1.3 * t + d["wob"]))
    th = d["th0"] + d["om"] * (t - C.T_DUST) + 3.0 * u ** 3
    return r * np.cos(th), r * np.sin(th), u


def dust_layer(t, w, h):
    if not (C.T_DUST <= t < C.T_POINT + SHUTTER):
        return _empty(w, h)
    d = _dust()
    fade = smooth((t - d["t_in"]) / 0.3)
    tint = float(smooth((t - C.T_DUST - 0.25) / 0.5))
    col = d["holi"] * (1 - tint) + d["gold"] * tint
    flick = 0.75 + 0.25 * np.sin(2 * np.pi * d["ff"] * t + d["fp"])
    bufs = [_empty(w, h) for _ in DUST_SIGMAS]
    for ts in np.linspace(t - SHUTTER, t, NSUB):
        x, y, u = _dust_pos(d, ts)
        merge = 1 - smooth((u - 0.88) / 0.12)
        amp = d["bright"] * fade * flick * (1 + 2 * u) * merge / NSUB
        _splat(bufs, d["bucket"], x, y, col * amp[:, None], w, h)
    return _develop(bufs, DUST_SIGMAS, h)


# --- sparks ----------------------------------------------------------------------

SPARK_SIGMAS = (1.2, 5.0)


@functools.lru_cache(maxsize=None)
def _sparks():
    rng = np.random.default_rng(C.SEED + 1)
    n = 500
    near = rng.random(n) < 0.15
    v = rng.lognormal(np.log(0.7), 0.5, n)
    v[near] *= 2.5
    life = rng.uniform(0.5, 1.4, n)
    life[near] = rng.uniform(0.8, 1.6, near.sum())
    return dict(
        th=rng.uniform(0, 2 * np.pi, n), near=near, v=v, life=life,
        tau=rng.uniform(0.4, 0.9, n), I0=rng.uniform(1.5, 4.0, n),
        delay=rng.uniform(0, 0.08, n), bucket=near.astype(np.int64),
    )


def spark_layer(t, w, h):
    s = t - C.T_BURST
    if s < -SHUTTER or s > 2.4:
        return _empty(w, h)
    p = _sparks()
    bufs = [_empty(w, h) for _ in SPARK_SIGMAS]
    for ts in np.linspace(t - SHUTTER, t, NSUB):
        ss = ts - C.T_BURST - p["delay"]
        live = ss > 0
        ss = np.maximum(ss, 0)
        r = np.where(p["near"], p["v"] * ss * (1 + ss),
                     p["v"] * p["tau"] * (1 - np.exp(-ss / p["tau"])))
        heat = np.clip(ss / p["life"], 0, 1)
        amp = live * p["I0"] * np.exp(-3 * heat) * (1 - heat) / NSUB
        col = heat_colour(heat)
        _splat(bufs, p["bucket"], r * np.cos(p["th"]), r * np.sin(p["th"]),
               col * amp[:, None], w, h)
    return _develop(bufs, SPARK_SIGMAS, h)


# --- ambient motes during the title hold ------------------------------------------

MOTE_SIGMAS = (1.2, 3.0)


@functools.lru_cache(maxsize=None)
def _motes():
    rng = np.random.default_rng(C.SEED + 2)
    n = 40
    return dict(
        x0=rng.uniform(-0.85, 0.85, n), y0=rng.uniform(-0.05, 0.45, n),
        vy=-rng.uniform(0.005, 0.02, n), sway=rng.uniform(0.003, 0.01, n),
        sp=rng.uniform(0, 2 * np.pi, n), bright=rng.uniform(0.15, 0.5, n),
        bucket=rng.choice(2, n, p=[0.75, 0.25]), col=heat_colour(rng.uniform(0.3, 0.8, n)),
    )


def mote_layer(t, w, h):
    if t < C.T_FILL:
        return _empty(w, h)
    m = _motes()
    fade = float(smooth((t - C.T_FILL - 0.5) / 1.5))
    dt = t - C.T_FILL
    x = m["x0"] + m["sway"] * np.sin(0.6 * dt + m["sp"])
    y = m["y0"] + m["vy"] * dt
    flick = 0.8 + 0.2 * np.sin(1.7 * dt + m["sp"])
    bufs = [_empty(w, h) for _ in MOTE_SIGMAS]
    _splat(bufs, m["bucket"], x, y, m["col"] * (m["bright"] * flick * fade)[:, None], w, h)
    return _develop(bufs, MOTE_SIGMAS, h)
