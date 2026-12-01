# Built Different → Morning Prayer transition

"The Collapse": the animatic fades out, gold dust spirals into one white-hot point,
half a second of silence, then a golden supernova settles into a sunrise horizon and
the MORNING PRAYER card appears. Everything is drawn with code (no AI model, no GPU).

## Render

```bash
pip install -r requirements.txt
python -m transition.build --source path/to/built_different.mp4 --out output
```

Outputs in `output/`:

| File | What it is |
|---|---|
| `built_different_with_transition.mp4` | your video + fade + transition, one clip |
| `transition_morning_prayer.mp4` | just the 12 s transition, to put after your final render |
| `morning_prayer_slide.png` | slide 2 picture with the (filler) text |
| `morning_prayer_background.png` | slide 2 picture with no text — type the real prayer on top in PowerPoint |

A full 1080p render takes a few minutes on 4 CPU cores. Use `--width 960 --height 540`
for a quick test.

## Change things

Everything editable is in `transition/config.py`:

- **Text** — `EYEBROW`, `TITLE`, `LINES` (swap the filler for the real prayer; long
  lines shrink automatically to fit).
- **Timing** — `T_DUST`, `T_SPIRAL`, `T_POINT`, `T_BURST`, `T_FILL`, `T_SETTLE`,
  `T_TITLE`, `T_LINES`, `DURATION`, and `SOURCE_FADE` (how long your video fades out).
- **Look** — the gold colours (`AMBER`, `GOLD`, `WHITE_HOT`, `ROSE`), text colours, and
  `SEED` for a different particle layout.

Run `python -m pytest` after changing anything — the tests check the pure-black beat,
the silence before the burst, the screen filling, the text staying on screen, and the join.
