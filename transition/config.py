"""Everything you might want to change lives here: timing, colours, text.

Times are in seconds from the start of the transition (t=0 is the first black frame
after the animatic ends).
"""

FPS = 24
WIDTH, HEIGHT = 1920, 1080
DURATION = 12.0          # whole transition clip, title holds to the end
SR = 48000               # audio sample rate
SEED = 8                 # change for a different (but repeatable) particle layout

# --- beats -------------------------------------------------------------------
T_DUST = 0.6             # gold dust appears out of pure black
T_SPIRAL = 1.4           # dust starts spiralling into the centre
T_POINT = 2.2            # everything has collapsed into one white-hot point; silence
T_BURST = 2.6            # supernova
T_FILL = 4.0             # burst has filled the screen; light starts to settle
T_SETTLE = 5.5           # light has become the sunrise horizon
T_TITLE = 5.5            # "MORNING PRAYER" starts to appear
T_LINES = 6.3            # filler prayer lines start to appear
STILL_T = 10.0           # moment used for the slide-2 PNG stills

SOURCE_FADE = 2.5        # animatic picture + music fade out over its last 2.5 s

# --- text (filler — replace with the real prayer) ------------------------------
EYEBROW = "CLASS 8-I ASSEMBLY"
TITLE = "MORNING PRAYER"
LINES = [
    "Prayer name goes here",
    "First line of the prayer will appear here",
    "Second line of the prayer will appear here",
]

# --- colours -------------------------------------------------------------------
# Linear-light RGB (renderer works in HDR; values above 1 roll off to white).
AMBER = (1.0, 0.42, 0.08)
GOLD = (1.0, 0.70, 0.26)
WHITE_HOT = (1.0, 0.93, 0.80)
ROSE = (1.0, 0.30, 0.45)
# sRGB 0-255, used for text.
CREAM = (255, 244, 226)
TEXT_GOLD = (232, 182, 96)
