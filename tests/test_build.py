import json
import subprocess

import numpy as np
import pytest
from PIL import Image

from transition import build

W, H = 320, 180


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def stream(info, kind):
    return next(s for s in info["streams"] if s["codec_type"] == kind)


def frame_at(path, t, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3)


@pytest.fixture(scope="module")
def transition_mp4(tmp_path_factory):
    out = tmp_path_factory.mktemp("t") / "transition.mp4"
    return build.render_transition(out, W, H)


def make_source(path, audio=True):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=4"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=4", "-ac", "1"]
    subprocess.run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def test_render_transition_streams(transition_mp4):
    info = probe(transition_mp4)
    v, a = stream(info, "video"), stream(info, "audio")
    assert v["codec_name"] == "h264" and v["r_frame_rate"] == "24/1"
    assert (v["width"], v["height"]) == (W, H)
    assert a["sample_rate"] == "48000" and a["channels"] == 2
    assert abs(float(info["format"]["duration"]) - 12.0) < 0.1


def test_transition_starts_black(transition_mp4):
    assert frame_at(transition_mp4, 0.1, W, H).max() <= 2


def test_stills(tmp_path):
    slide, bg = build.write_stills(tmp_path, W, H)
    a, b = np.asarray(Image.open(slide)), np.asarray(Image.open(bg))
    assert a.shape == b.shape == (H, W, 3)
    region = slice(int(0.35 * H), int(0.45 * H))
    assert np.abs(a[region].astype(int) - b[region].astype(int)).max() > 100


@pytest.mark.parametrize("with_audio", [True, False])
def test_join_mismatched_source(tmp_path, transition_mp4, with_audio):
    src = make_source(tmp_path / "src.mp4", audio=with_audio)
    out = build.join_preview(src, transition_mp4, tmp_path / "joined.mp4", W, H)
    info = probe(out)
    v, a = stream(info, "video"), stream(info, "audio")
    assert abs(float(info["format"]["duration"]) - 16.0) < 0.15
    assert abs(float(v["duration"]) - float(a["duration"])) < 0.1
    assert v["r_frame_rate"] == "24/1" and (v["width"], v["height"]) == (W, H)
    assert frame_at(out, 3.95, W, H).mean() < 8
