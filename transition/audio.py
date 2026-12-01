"""Synthesized sound for the transition: shimmer + riser, silence, boom + shimmer, warm pad."""
from pathlib import Path
import wave

import numpy as np
from scipy import signal

from . import config as C

PEAK = 0.89


def _smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _sweep(t, f0, f1, dur):
    """Phase of an exponential sine sweep from f0 to f1 over dur seconds."""
    k = np.log(f1 / f0) / dur
    return 2 * np.pi * f0 * (np.exp(k * t) - 1) / k


def _filt(x, kind, freq, sr, order=2):
    sos = signal.butter(order, freq, btype=kind, fs=sr, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def synth_audio(sr: int = C.SR, duration: float = C.DURATION) -> np.ndarray:
    rng = np.random.default_rng(C.SEED)
    n = int(duration * sr)
    t = np.arange(n) / sr
    out = np.zeros((n, 2))

    # 1. gold-dust shimmer pings, getting denser as the dust spirals in
    for _ in range(46):
        u = rng.random() ** 0.6
        t0 = C.T_DUST + 0.05 + u * (C.T_POINT - C.T_DUST - 0.12)
        f = rng.uniform(2000, 6000)
        amp = rng.uniform(0.012, 0.03)
        pan = rng.uniform(0.15, 0.85)
        i0 = int(t0 * sr)
        dt = t[i0:] - t0
        env = (1 - np.exp(-dt / 0.003)) * np.exp(-dt / 0.08)
        tone = amp * env * np.sin(2 * np.pi * f * dt)
        out[i0:, 0] += tone * (1 - pan)
        out[i0:, 1] += tone * pan

    # 2. riser: rising sub tone + noise swell, the "inhale"
    m = (t >= C.T_DUST) & (t < C.T_POINT)
    dur = C.T_POINT - C.T_DUST
    tr = t[m] - C.T_DUST
    u = tr / dur
    out[m] += (0.35 * u ** 2 * np.sin(_sweep(tr, 55, 110, dur)))[:, None]
    noise = _filt(rng.standard_normal((m.sum(), 2)), "bandpass", [300, 2500], sr)
    out[m] += 0.10 * (u ** 3)[:, None] * noise

    # 3. the burst
    boom = np.zeros((n, 2))
    i0 = int(C.T_BURST * sr)
    dt = t[i0:] - C.T_BURST
    attack = 1 - np.exp(-dt / 0.004)
    sub_f = 35 + 45 * np.exp(-dt / 0.15)
    sub = np.sin(2 * np.pi * np.cumsum(sub_f) / sr) * np.exp(-dt / 0.6)
    boom[i0:] += (0.9 * attack * sub)[:, None]
    burst_noise = _filt(rng.standard_normal((n - i0, 2)), "lowpass", 900, sr)
    boom[i0:] += 0.35 * (attack * np.exp(-dt / 0.25))[:, None] * burst_noise
    # shimmer chord (D major, detuned pairs for width)
    for f, a in ((587.33, 0.10), (739.99, 0.08), (880.0, 0.08), (1174.66, 0.06), (2349.3, 0.02)):
        env = (1 - np.exp(-dt / 0.03)) * np.exp(-dt / 1.2)
        boom[i0:, 0] += a * env * np.sin(2 * np.pi * (f - 1.5) * dt)
        boom[i0:, 1] += a * env * np.sin(2 * np.pi * (f + 1.5) * dt + 0.7)
    # reverb: exponentially decaying noise impulse response
    ir_t = np.arange(int(2.5 * sr)) / sr
    ir = rng.standard_normal((ir_t.size, 2)) * np.exp(-ir_t / 0.6)[:, None]
    ir /= np.sqrt((ir ** 2).sum(axis=0))
    wet = np.stack([signal.fftconvolve(boom[:, c], ir[:, c])[:n] for c in range(2)], axis=1)
    out += boom + 0.6 * wet

    # 4. warm pad under the title
    pad = np.zeros((n, 2))
    env = _smoothstep((t - C.T_FILL) / 1.5) * (1 - _smoothstep((t - 9.5) / 2.3))
    trem = 1 + 0.1 * np.sin(2 * np.pi * 0.25 * t)
    for f in (146.83, 220.0, 293.66, 369.99):
        for c, det in ((0, -0.7), (1, 0.7)):
            ph = 2 * np.pi * (f + det) * t + c
            pad[:, c] += np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)
    pad = _filt(pad, "lowpass", 2000, sr)
    out += 0.03 * (env * trem)[:, None] * pad

    # 5. enforce silence windows with short fades so nothing clicks
    gate = np.ones(n)
    gate[t < C.T_DUST] = 0
    fade_out = (t >= C.T_POINT - 0.02) & (t < C.T_POINT)
    gate[fade_out] = (C.T_POINT - t[fade_out]) / 0.02
    gate[(t >= C.T_POINT) & (t < C.T_BURST)] = 0
    fade_in = (t >= C.T_BURST) & (t < C.T_BURST + 0.01)
    gate[fade_in] = (t[fade_in] - C.T_BURST) / 0.01
    out *= gate[:, None]

    out *= PEAK / np.abs(out).max()
    return out.astype(np.float32)


def write_wav(path, audio: np.ndarray, sr: int = C.SR) -> Path:
    path = Path(path)
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return path
