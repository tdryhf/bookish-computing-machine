import numpy as np
import pytest

from transition import audio

SR = 48000


@pytest.fixture(scope="module")
def a():
    return audio.synth_audio(sr=SR, duration=12.0)


def rms(x):
    return float(np.sqrt(np.mean(x.astype(np.float64) ** 2)))


def test_shape_and_length(a):
    assert a.shape == (int(12.0 * SR), 2)
    assert a.dtype == np.float32


def test_peak_normalized(a):
    assert 0.5 < np.abs(a).max() <= 0.891


def test_silent_windows(a):
    assert np.abs(a[: int(0.6 * SR)]).max() < 1e-4
    assert np.abs(a[int(2.22 * SR): int(2.58 * SR)]).max() < 1e-4


def test_burst_is_loudest(a):
    burst = rms(a[int(2.6 * SR): int(3.6 * SR)])
    assert burst > rms(a[int(0.6 * SR): int(2.2 * SR)])
    assert burst > rms(a[int(8.0 * SR): int(12.0 * SR)])


def test_no_clicks(a):
    assert np.abs(np.diff(a, axis=0)).max() < 0.08


def test_deterministic(a):
    assert np.array_equal(a, audio.synth_audio(sr=SR, duration=12.0))
