import numpy as np

from transition import text, visuals

W, H = 960, 540


def rows(a, lo, hi):
    return a[int(lo * H): int(hi * H)]


def test_no_text_before_title():
    _, alpha = text.text_layer(5.4, W, H)
    assert alpha.max() == 0


def test_title_visible_at_hold():
    _, alpha = text.text_layer(10.0, W, H)
    assert rows(alpha, 0.30, 0.50).max() >= 0.99
    frame = visuals.render_frame(10.0, W, H)
    assert rows(frame, 0.35, 0.45).max() >= 220


def test_lines_fade_after_title():
    _, early = text.text_layer(6.2, W, H)
    _, late = text.text_layer(10.0, W, H)
    assert rows(early, 0.55, 0.70).sum() < 0.05 * rows(late, 0.55, 0.70).sum()


def test_long_text_stays_in_safe_area():
    _, alpha = text.text_layer(10.0, W, H, title="M" * 60, lines=["Long line " * 20] * 3)
    ys, xs = np.nonzero(alpha > 0.01)
    assert xs.min() >= 0.06 * W and xs.max() <= 0.94 * W
    assert ys.min() >= 0.06 * H and ys.max() <= 0.94 * H


def test_composite_keeps_black_outside_text():
    frame = np.zeros((H, W, 3), np.uint8)
    out = text.composite_text(frame, 10.0)
    assert out[: int(0.2 * H)].max() == 0
