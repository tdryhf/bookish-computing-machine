import numpy as np
import pytest

from transition import visuals

W, H = 480, 270


def luma(img):
    return img.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)


@pytest.mark.parametrize("t", [0.0, 0.3, 0.55])
def test_black_beat_pure_black(t):
    assert visuals.render_frame(t, W, H).max() == 0


def test_point_small_and_hot():
    f = visuals.render_frame(2.4, W, H)
    cy, cx = H // 2, W // 2
    assert f[cy - 1: cy + 2, cx - 1: cx + 2].mean() >= 240
    assert (f.max(axis=2) > 10).mean() < 0.05


def test_burst_fills_screen():
    f = visuals.render_frame(3.4, W, H)
    assert (luma(f) > 128).mean() > 0.75


def test_card_black_sky_gold_horizon():
    f = visuals.render_frame(10.0, W, H, show_text=False)
    assert f[: int(0.12 * H)].max() <= 2
    patch = f[int(0.72 * H): int(0.82 * H), W // 3: 2 * W // 3].astype(np.float32)
    assert patch.mean() > 120
    r, g, b = patch[..., 0].mean(), patch[..., 1].mean(), patch[..., 2].mean()
    assert r > g > b


def _longest_run(values):
    best = run = 1
    for a, b in zip(values[:-1], values[1:]):
        run = run + 1 if (a == b and 8 < a < 200) else 1
        best = max(best, run)
    return best


def test_no_banding():
    w, h = 1920, 1080
    f = visuals.render_frame(10.0, w, h, show_text=False)
    col = f[int(0.40 * h): int(0.78 * h), w // 2, 1]
    assert _longest_run(col.tolist()) <= 12


def test_deterministic():
    assert np.array_equal(visuals.render_frame(1.8, W, H), visuals.render_frame(1.8, W, H))


def test_dust_moves_inward():
    """Dust spirals into the centre between the spiral start and the point."""
    def spread(t):
        f = luma(visuals.render_frame(t, W, H)).astype(np.float64)
        yy, xx = np.mgrid[:H, :W]
        rr = np.hypot(xx - W / 2, yy - H / 2)
        return (f * rr).sum() / max(f.sum(), 1e-6)
    assert spread(1.0) > 2 * spread(2.1)
