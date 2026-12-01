# "The Collapse" — Built Different → Morning Prayer transition

## Intent
Slide 1 of the Class 8-I assembly presentation is the 58 s animatic *Built Different*
(old stereotypes on a factory "assembly line" being broken; ends on "CLASS 8-I ASSEMBLY /
BUILT DIFFERENT" and a Holi colour burst). Slide 2 is the **Morning Prayer** — a real school
assembly starts with it. The transition must hand the film over to the prayer and feel
**surprising and professional** (Google/Pixel-ad cinematic: pure blacks, golden gradient light).

## Goals
- End of video: music fades out, picture dims to pure black.
- Gold dust appears in the dark, spirals into one white-hot point, half a second of silence,
  then a supernova burst (shockwave ring, light rays, sparks) fills the screen.
- Light settles into a black sky with a golden sunrise glow; "MORNING PRAYER" title + filler
  prayer lines appear and hold, so the screen shows the prayer before it starts.

## Non-goals / anti-goals
- No AI video models (no GPU here; can't guarantee pure black or frame-exact timing).
- Must not look like a stock PowerPoint effect, cheesy lens flare, or banded/blocky gradients.
- No real prayer text — filler only (user's call).

## Approaches considered
- A. The Lamp — diya flame flares into the wave. Calm, least surprising.
- **B. The Collapse — chosen.** Holi dust → gold → implodes to a point → silence → supernova.
  Surprise is the inhale + silence before the bang; grows out of the film's last shot.
- C. The Assembly — burst reveals peg-doll silhouettes in rows. Best story, but 2D silhouettes
  risk looking cheap next to the 3D film.

## Timing (24 fps, 1920×1080, after the video)
| Time | Beat | Picture | Sound |
|---|---|---|---|
| video 55.5–58 s | fade | picture dims to black | music fades out |
| 0.0–0.6 | black | pure black | silence |
| 0.6–2.2 | dust | gold specks drift in, then spiral to centre | low riser |
| 2.2–2.6 | point | one white-hot dot | dead silence |
| 2.6–4.0 | burst | shockwave ring + rays + sparks, fills frame | soft boom + shimmer |
| 4.0–5.5 | settle | black sky, gold sunrise glow at bottom | warm pad |
| 5.5–8.0+ | title | "MORNING PRAYER" spreads in, filler lines fade in, hold | pad fades |

## Deliverables
1. Preview: animatic + transition joined (1080p MP4).
2. Transition alone (1080p MP4) to append to the final render.
3. Slide 2 stills: with filler text and background-only (PNG).
4. The Python script (text/timing editable at the top).

## Left to the builder
Exact colours, easing curves, particle counts, font, sound synthesis details — tuned by eye
against the brief: pure black, smooth (dithered) gradients, filmic highlight roll-off.
