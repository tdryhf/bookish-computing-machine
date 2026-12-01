"""Render the transition, export slide-2 stills, and join the transition onto the animatic.

Usage:
    python -m transition.build --source built_different_animatic.mp4 --out output
"""
import argparse
import json
import multiprocessing as mp
import os
import subprocess
from pathlib import Path

from PIL import Image

from . import config as C
from .audio import synth_audio, write_wav
from .visuals import render_frame

def _x264(crf):
    return ["-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


MASTER_CRF = 14    # transition clip: near-lossless, for putting on the final render
PREVIEW_CRF = 18   # joined preview: visually clean, much smaller file
AAC = ["-c:a", "aac", "-b:a", "256k"]


def _probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _frame(args):
    t, w, h = args
    return render_frame(t, w, h).tobytes()


def render_transition(out_mp4, w, h, fps=C.FPS, duration=C.DURATION):
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    wav = write_wav(out_mp4.with_suffix(".wav"), synth_audio(C.SR, duration))
    n = int(round(duration * fps))
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
           "-i", str(wav),
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           *_x264(MASTER_CRF), *AAC, "-t", f"{duration}", "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    jobs = [(i / fps, w, h) for i in range(n)]
    with mp.get_context("spawn").Pool(os.cpu_count() or 1) as pool:
        for buf in pool.imap(_frame, jobs, chunksize=2):
            proc.stdin.write(buf)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding the transition")
    wav.unlink()
    return out_mp4


def write_stills(out_dir, w, h):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    slide = out_dir / "morning_prayer_slide.png"
    bg = out_dir / "morning_prayer_background.png"
    Image.fromarray(render_frame(C.STILL_T, w, h)).save(slide)
    Image.fromarray(render_frame(C.STILL_T, w, h, show_text=False)).save(bg)
    return slide, bg


def join_preview(source, transition, out_mp4, w, h, crf=PREVIEW_CRF):
    """Fade the source's picture and sound out over its last SOURCE_FADE seconds, then
    append the transition. Normalizes size, fps and audio format; adds silence if the
    source has no audio track."""
    info = _probe(source)
    vstream = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    dur = float(vstream.get("duration") or info["format"]["duration"])
    st = max(0.0, dur - C.SOURCE_FADE)
    afmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    inputs = ["-i", str(source), "-i", str(transition)]
    if has_audio:
        src_audio = "[0:a]"
    else:
        inputs += ["-f", "lavfi", "-t", f"{dur}", "-i", "anullsrc=r=48000:cl=stereo"]
        src_audio = "[2:a]"
    graph = (
        f"[0:v]scale={w}:{h}:flags=lanczos,fps={C.FPS},format=yuv420p,setsar=1,"
        f"trim=0:{dur},setpts=PTS-STARTPTS,fade=t=out:st={st}:d={C.SOURCE_FADE}[v0];"
        f"{src_audio}{afmt},apad,atrim=0:{dur},asetpts=PTS-STARTPTS,"
        f"afade=t=out:st={st}:d={C.SOURCE_FADE}:curve=qsin[a0];"
        f"[1:v]scale={w}:{h}:flags=lanczos,fps={C.FPS},format=yuv420p,setsar=1[v1];"
        f"[1:a]{afmt}[a1];"
        f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    )
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph,
                    "-map", "[v]", "-map", "[a]", *_x264(crf), *AAC, "-movflags", "+faststart",
                    str(out_mp4)], check=True)
    return out_mp4


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path, help="the animatic / final render to put the transition on")
    ap.add_argument("--out", type=Path, default=Path("output"))
    ap.add_argument("--width", type=int, default=C.WIDTH)
    ap.add_argument("--height", type=int, default=C.HEIGHT)
    args = ap.parse_args(argv)

    trans = render_transition(args.out / "transition_morning_prayer.mp4", args.width, args.height)
    print("transition:", trans)
    for p in write_stills(args.out, args.width, args.height):
        print("still:", p)
    if args.source:
        joined = join_preview(args.source, trans, args.out / "built_different_with_transition.mp4",
                              args.width, args.height)
        print("preview:", joined)


if __name__ == "__main__":
    main()
