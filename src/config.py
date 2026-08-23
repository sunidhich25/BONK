import os

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR  = os.path.join(BASE_DIR, "assets")
IMAGES_DIR  = os.path.join(ASSETS_DIR, "images")
SOUNDS_DIR  = os.path.join(ASSETS_DIR, "sounds")   # drop your .wav files here
FONTS_DIR   = os.path.join(ASSETS_DIR, "fonts")
MODEL_PATH  = os.path.join(BASE_DIR, "hand_landmarker.task")

# ── Window / Display ──────────────────────────────────────────────────────────
SCREEN_W    = 1280
SCREEN_H    = 720
FPS         = 60
TITLE       = "BONK!  🔨  Whack-a-Mole"

# ── Webcam ────────────────────────────────────────────────────────────────────
CAM_INDEX   = 0          # Change to 1, 2 … if default cam not working
CAM_W       = 640
CAM_H       = 480

# ── Hand tracking ─────────────────────────────────────────────────────────────
MIRROR_CAM      = True
HAMMER_LANDMARK = 8      # INDEX_FINGER_TIP
# EMA smoothing alpha for hammer position (0=frozen, 1=raw). 0.35 is a good balance.
HAMMER_SMOOTH_ALPHA = 0.35

# ── Hole layout ───────────────────────────────────────────────────────────────
HOLE_ROWS    = 3
HOLE_COLS    = 3
HOLE_RADIUS  = 70        # visual radius of the hole ellipse
MOLE_RADIUS  = 60        # collision radius for hit detection (slightly larger)
MOLE_NEAR_RADIUS = 90    # show proximity ring when hammer is within this distance

# Grid layout (right 60% of screen; left 40% = camera feed)
GRID_LEFT    = 520
GRID_TOP     = 130
GRID_COL_GAP = 240
GRID_ROW_GAP = 190

# ── Mole timing (seconds) ─────────────────────────────────────────────────────
MOLE_SHOW_TIME_INITIAL  = 2.5
MOLE_SHOW_TIME_MIN      = 0.9
MOLE_RISE_TIME          = 0.22
MOLE_SINK_TIME          = 0.18
MOLE_SPAWN_INTERVAL     = 1.1
MOLE_SPAWN_INTERVAL_MIN = 0.5

# Legacy constants (kept for import compatibility; actual values come from LEVEL_TABLE)
DIFFICULTY_INCREASE_EVERY = 10
MAX_CONCURRENT_MOLES      = 4

# ── Lives ─────────────────────────────────────────────────────────────────────
LIVES = 3                # starting lives; lost when danger mole hit or 3 consecutive misses

# ── Scoring ───────────────────────────────────────────────────────────────────
POINTS_HIT           = 10
POINTS_BONUS_MOLE    = 30   # golden/bonus mole hit
POINTS_COMBO_BONUS   = 5    # extra per hit when combo > 1
COMBO_RESET_ON_MISS  = True
COMBO_TIMEOUT        = 3.0  # seconds of no-hit resets combo
CONSECUTIVE_MISS_LIFE_LOSS = 3   # how many consecutive misses costs a life

# ── Game timer ────────────────────────────────────────────────────────────────
GAME_DURATION   = 60     # seconds
COUNTDOWN_SECS  = 3      # 3-2-1-WHACK! before gameplay starts

# ── Difficulty level table ────────────────────────────────────────────────────
# Each entry: (show_time, spawn_interval, max_moles, danger_chance, bonus_chance)
# danger_chance / bonus_chance = probability [0,1] that a newly spawned mole is that type
LEVEL_TABLE = [
    # lvl  show_t  spawn_i  max  danger  bonus
    (1,    2.5,    1.1,     1,   0.00,   0.00),
    (2,    2.0,    1.0,     1,   0.00,   0.00),
    (3,    1.7,    0.85,    2,   0.00,   0.05),
    (4,    1.4,    0.70,    2,   0.00,   0.10),
    (5,    1.1,    0.60,    3,   0.10,   0.10),
    (6,    0.9,    0.50,    4,   0.20,   0.15),
]
# Points threshold to advance a level (cumulative)
LEVEL_SCORE_THRESHOLDS = [0, 50, 120, 220, 350, 520]

# ── Visual effects ────────────────────────────────────────────────────────────
HIT_FLASH_DURATION   = 0.30
MISS_FLASH_DURATION  = 0.20
PARTICLE_COUNT       = 28     # normal hit
PARTICLE_COUNT_BIG   = 48     # bonus hit
PARTICLE_LIFETIME    = 0.65
SCREEN_SHAKE_FRAMES  = 6      # frames to shake on a hit
SCREEN_SHAKE_MAGNITUDE = 8    # pixels

# ── Colours (R, G, B) ─────────────────────────────────────────────────────────
C_BG_TOP        = (12,   8,  32)
C_BG_BOT        = (35,  18,  75)
C_GRASS         = (28, 120,  28)
C_GRASS_DARK    = (18,  90,  18)
C_HOLE          = (20,  12,  45)
C_HOLE_SHADOW   = ( 8,   4,  18)
C_HOLE_RIM      = (50,  30,  90)

# Normal mole
C_MOLE_BODY     = (130,  82,  38)
C_MOLE_FACE     = (200, 148,  80)
C_MOLE_SNOUT    = (180, 130,  70)
C_MOLE_NOSE     = (210,  70,  70)
C_MOLE_EYE      = (255, 255, 255)
C_MOLE_PUPIL    = (20,   20,  20)
C_MOLE_EAR      = (110,  60,  28)

# Bonus (golden) mole
C_BONUS_BODY    = (255, 200,  20)
C_BONUS_FACE    = (255, 230, 100)
C_BONUS_GLOW    = (255, 240, 120)

# Danger mole
C_DANGER_BODY   = (180,  30,  30)
C_DANGER_FACE   = (220,  80,  80)
C_DANGER_GLOW   = (255,  60,  60)

# HUD / UI
C_HIT_FLASH     = (255, 220,   0)
C_MISS_FLASH    = (200,  40,  40)
C_SCORE_TEXT    = (255, 240, 100)
C_TIMER_OK      = ( 80, 255, 140)
C_TIMER_WARN    = (255, 200,  50)
C_TIMER_DANGER  = (255,  70,  70)
C_COMBO         = (255, 155,  20)
C_STAR_ON       = (255, 220,  40)
C_STAR_OFF      = ( 80,  60,  40)
C_WHITE         = (255, 255, 255)
C_BLACK         = (  0,   0,   0)
C_ACCENT        = (110,  65, 240)
C_PANEL_BG      = ( 15,  10,  40)
C_PROXIMITY     = (255, 255, 100)  # ring near mole
C_LEVEL_BADGE   = ( 80, 200, 255)
C_LIFE_ON       = (255,  80,  80)
C_LIFE_OFF      = ( 60,  30,  30)

# ── Hammer graphic ────────────────────────────────────────────────────────────
HAMMER_W         = 96
HAMMER_H         = 96
HAMMER_OFFSET_X  = 0
HAMMER_OFFSET_Y  = -22
C_HAMMER         = (190, 120,  45)
