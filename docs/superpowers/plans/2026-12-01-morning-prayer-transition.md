# "The Collapse" Morning Prayer Transition Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Render a 12 s procedural "supernova" transition (black → gold dust → implosion → burst → sunrise horizon → MORNING PRAYER card) with synthesized sound, join it onto the *Built Different* animatic, and export slide-2 stills.

**Architecture:** Pure-function renderer: `render_frame(t, w, h)` builds an HDR linear-light frame from analytic layers (dust, point, ring, rays, sparks, horizon), tonemaps (ACES fit) to 8-bit with black-preserving dither, then composites a text layer. Frames stream as rawvideo into ffmpeg; audio is synthesized in numpy/scipy and muxed. A join step fades the source out and concatenates.

**Tech Stack:** Python 3, numpy, scipy (audio filters), opencv-python-headless (blur/resize), Pillow (text), ffmpeg, pytest. Fonts: Inter / Inter Display (installed in `/usr/share/fonts/opentype/inter/`), DejaVu fallback.

**Spec:** `docs/superpowers/specs/2026-12-01-morning-prayer-transition-design.md`

## Global Constraints
- 24 fps; final output 1920×1080; transition duration 12.0 s (title beat holds to the end).
- Beats (transition-local seconds): black 0.0–0.6, dust 0.6–2.2 (spiral starts 1.4), point 2.2–2.6, burst 2.6–4.0, settle 4.0–5.5, title 5.5→ (filler lines from 6.3).
- Source fade: picture and music fade out 55.5–58.0 s of the animatic.
- Pure black means RGB (0,0,0) in the 8-bit output, never lifted by dither or grain.
- Audio: 48 kHz stereo, peak ≤ 0.891 (−1 dBFS); silence in 0.0–0.6 and 2.2–2.6.
- Text is filler only: eyebrow `CLASS 8-I ASSEMBLY`, title `MORNING PRAYER`, lines `Prayer name goes here` / `First line of the prayer will appear here` / `Second line of the prayer will appear here`.
- Deterministic: all randomness from `config.SEED`.
- Outputs go to `output/` (gitignored); never commit rendered video.

## Review Focus
1. Banding in the dark gold gradients after 8-bit quantization → dither must break up flat steps (test in Task 2).
2. Dither/grain lifting pure black → black regions must stay exactly 0 (Task 2).
3. Clicks where sound cuts to silence at 2.2 s and restarts at 2.6 s → short fades at boundaries (Task 1).
4. Source with different audio format/fps (44.1 kHz mono, 30 fps) breaking the join or desyncing A/V → join normalizes both (Task 4).
5. Longer real prayer text overflowing the frame → text auto-shrinks to stay inside a 6% safe margin (Task 3).

---

### Task 1: Scaffold, config and sound

**Files:**
- Create: `transition/__init__.py`, `transition/config.py`, `transition/audio.py`, `requirements.txt`, `.gitignore`
- Test: `tests/test_audio.py`

**Interfaces:**
- Produces: `config` constants `FPS=24, WIDTH=1920, HEIGHT=1080, DURATION=12.0, SR=48000, SEED=8, T_DUST=0.6, T_SPIRAL=1.4, T_POINT=2.2, T_BURST=2.6, T_FILL=4.0, T_SETTLE=5.5, T_TITLE=5.5, T_LINES=6.3, STILL_T=10.0, SOURCE_FADE_START=55.5, EYEBROW, TITLE, LINES`, colour tuples `AMBER, GOLD, WHITE_HOT, ROSE` (linear RGB) and `CREAM` (sRGB 0–255).
- Produces: `audio.synth_audio(sr: int = SR, duration: float = DURATION) -> np.ndarray` float32 shape `(N, 2)`; `audio.write_wav(path, audio, sr) -> Path` (16-bit PCM).

- [ ] **Step 1: Write failing tests** in `tests/test_audio.py`:
  - `test_shape_and_length`: `a.shape == (int(12.0*48000), 2)`, dtype float32.
  - `test_peak_normalized`: `0.5 < abs(a).max() <= 0.891`.
  - `test_silent_windows`: `abs(a[:int(0.6*sr)]).max() < 1e-4` and `abs(a[int(2.22*sr):int(2.58*sr)]).max() < 1e-4`.
  - `test_burst_is_loudest`: RMS of 2.6–3.6 s > RMS of 0.6–2.2 s and > RMS of 8–12 s.
  - `test_no_clicks`: `abs(np.diff(a, axis=0)).max() < 0.08`.
  - `test_deterministic`: two calls are `np.array_equal`.
- [ ] **Step 2:** `pip install -r requirements.txt && pytest tests/test_audio.py -v` → FAIL (module missing).
- [ ] **Step 3: Implement** config and `synth_audio`. Layers: dust shimmer (random 2–6 kHz sine pings, 80 ms exp decay, panned) 0.6–2.2; riser (55→110 Hz sine + band-passed noise swell) 0.6–2.2 with 20 ms fade-out ending at 2.2; boom at 2.6 (80→35 Hz sine sweep, 1.5 s decay + low-passed noise burst 0.8 s); shimmer chord D (587, 740, 880, 1175 Hz, ±3 Hz detune, 3 s decay); warm pad from 4.0 (146.8, 220, 293.7, 370 Hz, 1.5 s attack, low-passed, fades out by 11.8); reverb = convolution with 2.5 s exponentially decaying noise IR on boom+shimmer; 10 ms fade-in at 2.6; hard-zero windows enforced last; normalize to 0.891.
- [ ] **Step 4:** `pytest tests/test_audio.py -v` → PASS.
- [ ] **Step 5: Commit** `feat: transition config and synthesized sound`.

### Task 2: Visual renderer

**Files:**
- Create: `transition/particles.py`, `transition/visuals.py`
- Test: `tests/test_visuals.py`

**Interfaces:**
- Consumes: `config` (Task 1).
- Produces: `particles.dust_layer(t, w, h) -> np.ndarray` float32 `(h, w, 3)` linear; `particles.spark_layer(t, w, h) -> np.ndarray` same.
- Produces: `visuals.scene_linear(t, w, h) -> np.ndarray` float32 HDR; `visuals.to_8bit(img, frame_index: int) -> np.ndarray` uint8; `visuals.render_frame(t, w, h, show_text=True) -> np.ndarray` uint8 `(h, w, 3)` (text hook calls `text.composite_text` once Task 3 exists; until then `show_text` is ignored).

- [ ] **Step 1: Write failing tests** at 480×270:
  - `test_black_beat_pure_black`: `render_frame(t)` for t in (0.0, 0.3, 0.55) has `.max() == 0`.
  - `test_point_small_and_hot`: at t=2.4, centre 3×3 mean ≥ 240 and fraction of pixels > 10 is < 0.05.
  - `test_burst_fills_screen`: at t=3.4, fraction of pixels with luma > 128 is > 0.75.
  - `test_card_black_sky_gold_horizon`: `render_frame(10.0, show_text=False)`: top 12% rows max ≤ 2; mean of bottom-centre patch (rows 72–82%, middle third) > 120 with R > G > B.
  - `test_no_banding`: in the card at 1920×1080, column `w//2` from row 40% to 78%: longest run of identical values (where 8 < v < 200) ≤ 12 px.
  - `test_deterministic`: two renders of t=1.8 are equal.
- [ ] **Step 2:** `pytest tests/test_visuals.py -v` → FAIL.
- [ ] **Step 3: Implement.** Coordinates normalized by height, centre (w/2, h/2). Dust: 1400 particles with polar start r∈[0.15,0.95], three depth buckets (blur σ 1.0/2.5/6.0 px at 1080p, scaled with h); first 0.5 s tinted Holi pink/green/blue then shift to gold; drift until 1.4, then spiral in (`r = r0·(1−easeInCubic(u))`, extra swirl `2.5·u³` rad) reaching centre at 2.2; motion streaks by 8 sub-sample bilinear splats. Point 2.2–2.6: gaussian core σ 6→2 px (at 1080p), rising intensity, thin horizontal anamorphic streak. Burst from 2.6: flash; shockwave ring radius `1.25·easeOutExpo` with angular noise ±4%, per-channel radii (R 1.0, G 0.985, B 0.97) for a rose/gold fringe; god-rays from summed angular sines, fading by 4.5; 500 sparks in 3D flying outward, some past camera; interior fill peaking ~3.4 to near full-frame warm white. Settle 4.0–5.5: glow flattens vertically and moves to horizon y=0.80h, becoming a wide elliptical sunrise glow + thin horizon line + small sun dome slowly rising; sky above pure black; ~40 slow ambient motes during the hold. Tonemap: ACES fit (Narkowicz) → sRGB gamma → triangular dither scaled by `clip(v·255, 0, 1)` so exact zero stays zero.
- [ ] **Step 4:** `pytest tests/test_visuals.py -v` → PASS.
- [ ] **Step 5: Commit** `feat: procedural supernova renderer`.

### Task 3: Title card text

**Files:**
- Create: `transition/text.py`
- Modify: `transition/visuals.py` (`render_frame` composites text)
- Test: `tests/test_text.py`

**Interfaces:**
- Consumes: `config` text + `T_TITLE, T_LINES, CREAM, GOLD`.
- Produces: `text.text_layer(t, w, h, eyebrow=EYEBROW, title=TITLE, lines=LINES) -> tuple[np.ndarray, np.ndarray]` (sRGB float 0–1 `(h,w,3)`, alpha `(h,w)`); `text.composite_text(frame_u8, t, **kw) -> np.ndarray` uint8.

- [ ] **Step 1: Write failing tests** at 960×540:
  - `test_no_text_before_title`: alpha at t=5.4 is all 0.
  - `test_title_visible_at_hold`: at t=10, alpha max ≥ 0.99 inside rows 30–50%; composited title region max ≥ 220.
  - `test_lines_fade_after_title`: alpha sum in rows 55–70% at t=6.2 is < 5% of its value at t=10.
  - `test_long_text_stays_in_safe_area`: with `title="M"*60` and a 200-char line, every alpha > 0.01 pixel lies within 6% margins.
- [ ] **Step 2:** `pytest tests/test_text.py -v` → FAIL.
- [ ] **Step 3: Implement.** Fonts: eyebrow Inter Medium, gold, tracking 0.45 em; title Inter Display Light, cream, tracking animates 0.60→0.28 em with ease-out over 1.6 s plus opacity 0→1 and blur σ 6→0 px; gold rule grows from centre under the title (5.9–7.0 s); filler lines Inter Display Light Italic (fallback DejaVu Sans), staggered fades at 6.3/6.6/6.9. `fit` shrinks font size until each line fits the safe width. Title block centred around y = 0.40h.
- [ ] **Step 4:** `pytest tests -v` → all PASS.
- [ ] **Step 5: Commit** `feat: morning prayer title card`.

### Task 4: Build pipeline (render, stills, join)

**Files:**
- Create: `transition/build.py`, `transition/README.md` (how to change text/timing and re-render)
- Test: `tests/test_build.py`

**Interfaces:**
- Consumes: `visuals.render_frame`, `audio.synth_audio`, `audio.write_wav`.
- Produces: `render_transition(out_mp4: Path, w: int, h: int, fps: int = FPS, duration: float = DURATION) -> Path`; `write_stills(out_dir: Path, w: int, h: int) -> tuple[Path, Path]` (`morning_prayer_slide.png`, `morning_prayer_background.png`, at `STILL_T`); `join_preview(source: Path, transition: Path, out_mp4: Path, w: int, h: int) -> Path`; CLI `python -m transition.build --source PATH --out DIR [--width --height]`.

- [ ] **Step 1: Write failing tests** (low res 320×180, duration 12):
  - `test_render_transition_streams`: output has one h264 video stream at 24 fps and one 48 kHz stereo audio stream; duration 12.0 ± 0.1.
  - `test_stills`: both PNGs are `(h, w)`; slide and background differ in title region.
  - `test_join_mismatched_source`: synthetic source via `ffmpeg testsrc2=size=640x360:rate=30` + `sine` 44.1 kHz mono, 4 s; joined duration = 16.0 ± 0.15; video and audio stream durations differ by < 0.1 s; frame at 3.95 s is near-black (mean < 8).
- [ ] **Step 2:** `pytest tests/test_build.py -v` → FAIL.
- [ ] **Step 3: Implement.** Encode `libx264 -preset slow -crf 14 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709`, AAC 256k. Join: source → `scale=w:h:flags=lanczos,fps=24,format=yuv420p,fade=t=out:st=<dur−2.5>:d=2.5`, audio `aresample=48000,aformat=channel_layouts=stereo,afade=t=out:st=<dur−2.5>:d=2.5:curve=qsin`, then `concat=n=2:v=1:a=1`. Fade start derives from source duration (55.5 for the 58 s animatic).
- [ ] **Step 4:** `pytest tests -v` → all PASS.
- [ ] **Step 5: Commit** `feat: build pipeline with preview join and stills`.

### Task 5: Full render, visual review, deliver

- [ ] **Step 1:** `python -m transition.build --source <animatic.mp4> --out output` at 1920×1080.
- [ ] **Step 2:** Extract frames (ffmpeg, 4 fps over the transition) into a contact sheet; review against the spec's beats (pure black, spiral, point, burst fills, horizon, title). Tune values in `config.py`/`visuals.py`; re-run tests after any change.
- [ ] **Step 3:** Send the user: preview MP4, transition MP4, both PNGs.
- [ ] **Step 4: Commit** tuning changes and push the branch.
