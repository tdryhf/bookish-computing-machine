import numpy as np

from transition import visuals

W, H = 960, 540


def luma(img):
    return img.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def card(t):
    return visuals.render_frame(t, W, H, show_text=False)


def limb_row(frame, col):
    """Row of the brightest atmosphere pixel in a column (search the lower 60 %)."""
    lo = int(0.4 * H)
    return lo + int(np.argmax(luma(frame)[lo:, col]))


def test_limb_is_curved():
    f = card(10.0)
    assert limb_row(f, W // 2) < limb_row(f, int(0.06 * W)) - 0.08 * H
    assert limb_row(f, W // 2) < limb_row(f, int(0.94 * W)) - 0.08 * H


def test_sky_black_with_stars():
    top = card(10.0)[: int(0.30 * H)]
    assert (top.max(axis=2) > 2).mean() < 0.01      # pure black between stars
    assert top.max() > 30                           # but there are stars


def test_sun_rises():
    def glow(t):
        f = luma(card(t))
        return f[int(0.66 * H): int(0.755 * H), int(0.47 * W): int(0.53 * W)].mean()
    assert glow(10.0) > 1.5 * glow(6.0)


def test_camera_keeps_moving():
    """The limb rolls: its height at the left edge changes during the hold."""
    col = int(0.10 * W)
    assert abs(limb_row(card(6.0), col) - limb_row(card(11.5), col)) >= 3


def test_planet_body_dark():
    f = card(10.0)
    assert f[int(0.92 * H):, W // 3: 2 * W // 3].mean() < 25
