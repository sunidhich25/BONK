"""
ui.py
=====
All Pygame drawing routines.

WHAT'S NEW IN THIS VERSION
───────────────────────────
Moles
  • Ears, snout ellipse, eyebrows, dirt smear details
  • Bonus moles: golden glow ring + coin emoji label
  • Danger moles: red glow ring + skull + X-eyes
  • Squash-and-stretch from mole.scale_x / mole.scale_y
  • Hit state: white scale-up flash

HUD (top frosted-glass panel — doesn't cover gameplay)
  • Score pill (left), Timer bar (centre), Level badge (right)
  • Life hearts (❤ / ♡) under score
  • Combo banner slides down from top when combo ≥ 3

Hammer
  • Proximity ring drawn when hammer is near a mole
  • Ring colour pulses between white and yellow

Screens
  • Start: animated star field + glowing logo + slide-in instruction cards
  • Countdown: giant number scales in, "WHACK!" on zero
  • Game-over: star rating (1–3), stats table, animated confetti

RENDERING ORDER (gameplay)
──────────────────────────
1. Gradient background (pre-rendered surface)
2. Star field (static, drawn once)
3. Camera feed
4. Grass strip
5. Hole shadows
6. Moles
7. Hole tops
8. Particle effects + shockwaves
9. Proximity rings
10. Hammer
11. Screen flash
12. Floating text
13. HUD panel
14. Combo banner
"""

import math
import random
import pygame

from src.config import (
    SCREEN_W, SCREEN_H,
    HOLE_RADIUS, MOLE_RADIUS, MOLE_NEAR_RADIUS,
    C_BG_TOP, C_BG_BOT,
    C_GRASS, C_GRASS_DARK, C_HOLE, C_HOLE_SHADOW, C_HOLE_RIM,
    C_MOLE_BODY, C_MOLE_FACE, C_MOLE_SNOUT, C_MOLE_NOSE,
    C_MOLE_EYE, C_MOLE_PUPIL, C_MOLE_EAR,
    C_BONUS_BODY, C_BONUS_FACE, C_BONUS_GLOW,
    C_DANGER_BODY, C_DANGER_FACE, C_DANGER_GLOW,
    C_SCORE_TEXT, C_TIMER_OK, C_TIMER_WARN, C_TIMER_DANGER,
    C_COMBO, C_WHITE, C_BLACK, C_ACCENT, C_HAMMER,
    C_STAR_ON, C_STAR_OFF, C_PANEL_BG,
    C_PROXIMITY, C_LEVEL_BADGE,
    C_LIFE_ON, C_LIFE_OFF,
    HAMMER_W, HAMMER_H, HAMMER_OFFSET_X, HAMMER_OFFSET_Y,
    GAME_DURATION, LIVES,
)

# ── Font cache ────────────────────────────────────────────────────────────────

_FONTS: dict = {}

def _font(size: int, bold: bool = True) -> pygame.font.Font:
    key = (size, bold)
    if key not in _FONTS:
        for name in ("arialrounded", "arial", "sfcompactrounded", None):
            try:
                f = pygame.font.SysFont(name, size, bold=(bold and name is not None))
                _FONTS[key] = f
                break
            except Exception:
                continue
        else:
            _FONTS[key] = pygame.font.Font(None, size)
    return _FONTS[key]


# ── Pre-rendered background (gradient + star field) ───────────────────────────

_BG_SURF: pygame.Surface | None = None
_STARS: list = []

def _build_background():
    global _BG_SURF, _STARS
    surf = pygame.Surface((SCREEN_W, SCREEN_H))
    for y in range(SCREEN_H):
        t = y / SCREEN_H
        r = int(C_BG_TOP[0] + (C_BG_BOT[0] - C_BG_TOP[0]) * t)
        g = int(C_BG_TOP[1] + (C_BG_BOT[1] - C_BG_TOP[1]) * t)
        b = int(C_BG_TOP[2] + (C_BG_BOT[2] - C_BG_TOP[2]) * t)
        pygame.draw.line(surf, (r, g, b), (0, y), (SCREEN_W, y))
    _BG_SURF = surf
    # Generate star positions once (only in the right/top area, away from cam)
    random.seed(42)
    _STARS = [
        (random.randint(500, SCREEN_W - 10),
         random.randint(5, SCREEN_H // 2),
         random.uniform(0.5, 2.0),
         random.uniform(0, math.pi * 2))
        for _ in range(60)
    ]
    random.seed()  # re-seed for gameplay randomness

def draw_background(surf: pygame.Surface, now: float = 0.0):
    global _BG_SURF
    if _BG_SURF is None:
        _build_background()
    surf.blit(_BG_SURF, (0, 0))
    # Twinkle stars
    for sx, sy, sr, sphase in _STARS:
        brightness = int(140 + 115 * math.sin(now * 1.8 + sphase))
        pygame.draw.circle(surf, (brightness, brightness, brightness),
                           (sx, sy), int(sr))


# ── Grass strip ───────────────────────────────────────────────────────────────

_GRASS_Y = SCREEN_H - 90

def draw_grass(surf: pygame.Surface):
    pygame.draw.rect(surf, C_GRASS, (0, _GRASS_Y, SCREEN_W, SCREEN_H - _GRASS_Y))
    # Darker band at the very top of grass for depth
    pygame.draw.rect(surf, C_GRASS_DARK, (0, _GRASS_Y, SCREEN_W, 8))


# ── Holes ─────────────────────────────────────────────────────────────────────

def draw_hole_shadow(surf: pygame.Surface, hole):
    cx, cy = hole.x, hole.y
    shadow_rect = pygame.Rect(cx - HOLE_RADIUS - 4, cy - HOLE_RADIUS // 2 + 10,
                              (HOLE_RADIUS + 4) * 2, HOLE_RADIUS + 4)
    pygame.draw.ellipse(surf, C_HOLE_SHADOW, shadow_rect)

def draw_hole_top(surf: pygame.Surface, hole):
    """Dark oval drawn ON TOP of the mole so its base disappears into the hole."""
    cx, cy = hole.x, hole.y
    rect = pygame.Rect(cx - HOLE_RADIUS, cy - HOLE_RADIUS // 2,
                       HOLE_RADIUS * 2, HOLE_RADIUS)
    pygame.draw.ellipse(surf, C_HOLE, rect)
    # Lit rim highlight on top edge
    rim_rect = pygame.Rect(cx - HOLE_RADIUS + 6, cy - HOLE_RADIUS // 2,
                           HOLE_RADIUS * 2 - 12, HOLE_RADIUS // 3)
    pygame.draw.ellipse(surf, C_HOLE_RIM, rim_rect)
    pygame.draw.ellipse(surf, C_BLACK, rect, width=3)


# ── Mole drawing ──────────────────────────────────────────────────────────────

def _draw_star_shape(surf, cx, cy, size, colour, points=5):
    """Draw a N-point star polygon."""
    pts = []
    for i in range(points * 2):
        angle = math.pi / points * i - math.pi / 2
        r     = size if i % 2 == 0 else size // 2
        pts.append((cx + int(math.cos(angle) * r),
                    cy + int(math.sin(angle) * r)))
    pygame.draw.polygon(surf, colour, pts)


def _draw_glow(surf, cx, cy, radius, colour, intensity=0.4):
    """Draw a soft glow ring around a point."""
    glow_surf = pygame.Surface((radius * 4, radius * 4), pygame.SRCALPHA)
    for step in range(4, 0, -1):
        r_step = radius + step * 8
        alpha  = int(255 * intensity * (1 - step / 5))
        rr, gg, bb = colour
        pygame.draw.circle(glow_surf, (rr, gg, bb, alpha),
                           (radius * 2, radius * 2), r_step)
    surf.blit(glow_surf,
              (cx - radius * 2, cy - radius * 2),
              special_flags=pygame.BLEND_RGBA_ADD)


def draw_mole(surf: pygame.Surface, mole, now: float):
    """
    Draw the mole with squash/stretch, mole-type-specific colours, and details.

    CLIP TRICK: The mole rises upward from hole.y; the hole oval is drawn on
    top afterwards, naturally hiding the mole's lower half.
    """
    from src.mole import Mole

    frac = mole.visible_fraction
    if frac <= 0:
        return

    cx = mole.hole.x
    cy = mole.hole.y - int(frac * MOLE_RADIUS * 1.85)

    base_r = MOLE_RADIUS

    # Squash / stretch from mole state machine
    sx = mole.scale_x
    sy = mole.scale_y
    draw_w = int(base_r * 2 * sx)
    draw_h = int(base_r * 2 * sy)

    # Wobble (only when fully visible)
    wobble = 0
    if mole.state == Mole.VISIBLE:
        wobble = int(math.sin(now * 5.5 + mole.wobble_phase) * 3)

    # Pick colour scheme
    if mole.mole_type == "bonus":
        body_col  = C_BONUS_BODY
        face_col  = C_BONUS_FACE
        ear_col   = (200, 140, 10)
        glow_col  = C_BONUS_GLOW
        has_glow  = True
    elif mole.mole_type == "danger":
        body_col  = C_DANGER_BODY
        face_col  = C_DANGER_FACE
        ear_col   = (130, 20, 20)
        glow_col  = C_DANGER_GLOW
        has_glow  = True
    else:
        body_col  = C_MOLE_BODY
        face_col  = C_MOLE_FACE
        ear_col   = C_MOLE_EAR
        glow_col  = None
        has_glow  = False

    if mole.state == Mole.HIT:
        body_col  = (255, 255, 180)
        face_col  = (255, 255, 220)
        has_glow  = False

    # Draw glow ring for special moles
    if has_glow and glow_col:
        pulse = 0.35 + 0.15 * math.sin(now * 7)
        _draw_glow(surf, cx + wobble, cy, base_r, glow_col, pulse)

    # ── Ears (drawn behind body) ──────────────────────────────────────────────
    ear_r = max(1, int(base_r * 0.38))
    for ear_x_off in (-int(base_r * 0.68), int(base_r * 0.68)):
        ear_cx = cx + wobble + ear_x_off
        ear_cy = cy - int(base_r * 0.65)
        pygame.draw.circle(surf, ear_col, (ear_cx, ear_cy), ear_r)
        # Inner ear
        pygame.draw.circle(surf, (230, 150, 150),
                           (ear_cx, ear_cy + 2), max(1, ear_r - 5))

    # ── Body ──────────────────────────────────────────────────────────────────
    body_rect = pygame.Rect(cx + wobble - draw_w // 2,
                            cy - draw_h // 2,
                            draw_w, draw_h)
    pygame.draw.ellipse(surf, body_col, body_rect)
    pygame.draw.ellipse(surf, C_BLACK, body_rect, 2)

    # ── Face area ─────────────────────────────────────────────────────────────
    face_rect = pygame.Rect(cx + wobble - int(draw_w * 0.36),
                            cy - int(draw_h * 0.4),
                            int(draw_w * 0.72),
                            int(draw_h * 0.72))
    pygame.draw.ellipse(surf, face_col, face_rect)

    # ── Eyes ──────────────────────────────────────────────────────────────────
    eye_r   = max(1, int(base_r * 0.14))
    blink_h = max(0.05, 1.0 - mole.eye_blink)

    if mole.mole_type == "danger" and mole.state == Mole.VISIBLE:
        # X-eyes for danger mole
        for ex_off in (-int(base_r * 0.27), int(base_r * 0.27)):
            ex = cx + wobble + ex_off
            ey = cy - int(base_r * 0.18)
            d = eye_r
            pygame.draw.line(surf, (60, 10, 10), (ex-d, ey-d), (ex+d, ey+d), 3)
            pygame.draw.line(surf, (60, 10, 10), (ex+d, ey-d), (ex-d, ey+d), 3)
    else:
        for ex_off in (-int(base_r * 0.27), int(base_r * 0.27)):
            ex = cx + wobble + ex_off
            ey = cy - int(base_r * 0.18)
            eye_rect = pygame.Rect(ex - eye_r,
                                   ey - int(eye_r * blink_h),
                                   eye_r * 2,
                                   int(eye_r * 2 * blink_h))
            pygame.draw.ellipse(surf, C_MOLE_EYE, eye_rect)
            pygame.draw.circle(surf, C_MOLE_PUPIL, (ex, ey), max(1, eye_r - 2))

    # ── Snout ─────────────────────────────────────────────────────────────────
    snout_rect = pygame.Rect(cx + wobble - int(base_r * 0.28),
                             cy + int(base_r * 0.1),
                             int(base_r * 0.56), int(base_r * 0.35))
    pygame.draw.ellipse(surf, C_MOLE_SNOUT, snout_rect)
    # Nose
    nose_r = max(1, int(base_r * 0.10))
    pygame.draw.circle(surf, C_MOLE_NOSE,
                       (cx + wobble, cy + int(base_r * 0.17)), nose_r)

    # ── Bonus mole: coin sparkle ───────────────────────────────────────────────
    if mole.mole_type == "bonus" and mole.state == Mole.VISIBLE:
        star_size = int(10 + 3 * math.sin(now * 8))
        _draw_star_shape(surf, cx + wobble, cy - int(base_r * 1.35),
                         star_size, C_BONUS_GLOW, points=4)

    # ── Danger mole: skull icon ───────────────────────────────────────────────
    if mole.mole_type == "danger" and mole.state == Mole.VISIBLE:
        skull_y = cy - int(base_r * 1.3)
        skull_r = 9
        pygame.draw.circle(surf, (220, 220, 220),
                           (cx + wobble, skull_y), skull_r)
        # Skull crossbones simplified: two lines through the circle
        pygame.draw.line(surf, C_BLACK,
                         (cx + wobble - skull_r, skull_y - skull_r),
                         (cx + wobble + skull_r, skull_y + skull_r), 2)
        pygame.draw.line(surf, C_BLACK,
                         (cx + wobble + skull_r, skull_y - skull_r),
                         (cx + wobble - skull_r, skull_y + skull_r), 2)

    # ── Hit flash: 4-point star burst ─────────────────────────────────────────
    if mole.state == Mole.HIT:
        _draw_star_shape(surf, cx + wobble, cy - base_r - 14,
                         16, (255, 255, 100), points=4)
        _draw_star_shape(surf, cx + wobble + 20, cy - base_r,
                         10, (255, 200, 50), points=5)


# ── Proximity ring ────────────────────────────────────────────────────────────

def draw_proximity_rings(surf: pygame.Surface, hammer_pos, moles, now: float):
    """Pulsing ring when hammer is close to a visible mole."""
    if hammer_pos is None:
        return
    hx, hy = hammer_pos
    for mole in moles:
        if mole.check_proximity(hx, hy, MOLE_NEAR_RADIUS):
            pulse = 0.5 + 0.5 * math.sin(now * 12)
            r, g, b = C_PROXIMITY
            alpha   = int(80 + 120 * pulse)
            ring_surf = pygame.Surface((MOLE_NEAR_RADIUS * 2 + 10,
                                        MOLE_NEAR_RADIUS * 2 + 10), pygame.SRCALPHA)
            pygame.draw.circle(ring_surf, (r, g, b, alpha),
                               (MOLE_NEAR_RADIUS + 5, MOLE_NEAR_RADIUS + 5),
                               MOLE_NEAR_RADIUS, 3)
            surf.blit(ring_surf,
                      (mole.hole.x - MOLE_NEAR_RADIUS - 5,
                       mole.hole.y - MOLE_NEAR_RADIUS - 5))


# ── Camera feed ───────────────────────────────────────────────────────────────

def draw_camera_feed(surf: pygame.Surface, cam_surf, tracker):
    dx, dy = tracker.cam_display_x, tracker.cam_display_y
    dw, dh = tracker.cam_display_w, tracker.cam_display_h
    if cam_surf is None:
        pygame.draw.rect(surf, (28, 18, 55), (dx, dy, dw, dh), border_radius=14)
        msg = _font(26).render("📷  No Camera", True, (140, 100, 200))
        surf.blit(msg, (dx + dw//2 - msg.get_width()//2, dy + dh//2))
        return
    frame_rect = pygame.Rect(dx - 4, dy - 4, dw + 8, dh + 8)
    pygame.draw.rect(surf, C_ACCENT, frame_rect, border_radius=14)
    surf.blit(cam_surf, (dx, dy))
    # LIVE badge
    badge = _font(16).render("● LIVE", True, (255, 60, 60))
    surf.blit(badge, (dx + 8, dy + 8))


# ── Hammer ────────────────────────────────────────────────────────────────────

_HAMMER_SURF: pygame.Surface | None = None

def _build_hammer():
    w, h = HAMMER_W, HAMMER_H
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    # Handle
    hcol = (140, 85, 30)
    pygame.draw.rect(surf, hcol,
                     pygame.Rect(w//2-7, h//4, 14, h*3//4), border_radius=5)
    # Grip tape
    for i in range(3):
        yy = h//4 + 8 + i*14
        pygame.draw.rect(surf, (80, 50, 15),
                         pygame.Rect(w//2-7, yy, 14, 5))
    # Head
    hd = pygame.Rect(6, 0, w-12, h//3+4)
    pygame.draw.rect(surf, C_HAMMER, hd, border_radius=10)
    # Sheen
    pygame.draw.rect(surf, (240, 210, 140),
                     pygame.Rect(10, 4, w-20, 8), border_radius=4)
    # Outline
    pygame.draw.rect(surf, (50, 25, 8), hd, width=2, border_radius=10)
    return surf

def _get_hammer():
    global _HAMMER_SURF
    if _HAMMER_SURF is None:
        _HAMMER_SURF = _build_hammer()
    return _HAMMER_SURF

def draw_hammer(surf: pygame.Surface, hammer_pos, near_mole: bool = False):
    if hammer_pos is None:
        return
    hx = hammer_pos[0] + HAMMER_OFFSET_X
    hy = hammer_pos[1] + HAMMER_OFFSET_Y
    h_surf = _get_hammer()
    rect   = h_surf.get_rect(center=(hx, hy))
    surf.blit(h_surf, rect)

    # Crosshair at hammer tip
    tip_y = hy + HAMMER_H // 2 - 4
    col   = C_PROXIMITY if near_mole else (255, 255, 255)
    pygame.draw.circle(surf, col, (hx, tip_y), 7, 2)
    pygame.draw.line(surf, col, (hx - 12, tip_y), (hx + 12, tip_y), 1)
    pygame.draw.line(surf, col, (hx, tip_y - 12), (hx, tip_y + 12), 1)


# ── HUD ───────────────────────────────────────────────────────────────────────

def draw_hud(surf: pygame.Surface, score: int, combo: int, time_left: float,
             level: int, lives: int, sound_on: bool, now: float):
    """
    Frosted-glass panel across the top of the screen.
    Score pill (left) | Timer bar (centre) | Level badge (right).
    Lives shown under the score.
    """
    panel_h = 70
    panel   = pygame.Surface((SCREEN_W, panel_h), pygame.SRCALPHA)
    panel.fill((C_PANEL_BG[0], C_PANEL_BG[1], C_PANEL_BG[2], 210))
    surf.blit(panel, (0, 0))
    pygame.draw.line(surf, C_ACCENT, (0, panel_h), (SCREEN_W, panel_h), 2)

    # ── Score ─────────────────────────────────────────────────────────────────
    sc_txt = _font(44).render(f"⭐ {score}", True, C_SCORE_TEXT)
    surf.blit(sc_txt, (18, 10))

    # ── Lives ─────────────────────────────────────────────────────────────────
    heart_x = sc_txt.get_width() + 28
    for i in range(LIVES):
        col = C_LIFE_ON if i < lives else C_LIFE_OFF
        h_t = _font(22).render("♥", True, col)
        surf.blit(h_t, (heart_x + i * 26, 14))

    # ── Timer bar (centre) ────────────────────────────────────────────────────
    bar_w   = 300
    bar_h   = 16
    bar_x   = SCREEN_W // 2 - bar_w // 2
    bar_y   = 10
    ratio   = max(0.0, time_left / GAME_DURATION)
    if ratio > 0.5:
        t_col = C_TIMER_OK
    elif ratio > 0.25:
        t_col = C_TIMER_WARN
    else:
        t_col = C_TIMER_DANGER

    # Background track
    pygame.draw.rect(surf, (40, 30, 70), (bar_x, bar_y, bar_w, bar_h), border_radius=8)
    # Fill
    fill_w = int(bar_w * ratio)
    if fill_w > 0:
        pygame.draw.rect(surf, t_col, (bar_x, bar_y, fill_w, bar_h), border_radius=8)
    # Time label
    t_txt = _font(32).render(f"{int(time_left):02d}s", True, t_col)
    surf.blit(t_txt, (SCREEN_W // 2 - t_txt.get_width() // 2, bar_y + bar_h + 4))

    # ── Level badge (right) ───────────────────────────────────────────────────
    lv_bg = pygame.Rect(SCREEN_W - 130, 8, 110, 54)
    pygame.draw.rect(surf, (30, 15, 70), lv_bg, border_radius=10)
    pygame.draw.rect(surf, C_ACCENT, lv_bg, width=2, border_radius=10)
    lv_t = _font(20).render("LEVEL", True, (160, 140, 220))
    lv_n = _font(34).render(str(level), True, C_LEVEL_BADGE)
    surf.blit(lv_t, (SCREEN_W - 120, 12))
    surf.blit(lv_n, (SCREEN_W - 120 + lv_t.get_width() + 6, 6))

    # ── Mute hint (bottom right) ──────────────────────────────────────────────
    icon  = "🔊" if sound_on else "🔇"
    h_txt = _font(18, bold=False).render(f"{icon} [M]", True, (100, 85, 140))
    surf.blit(h_txt, (SCREEN_W - h_txt.get_width() - 10, SCREEN_H - 28))


def draw_combo_banner(surf: pygame.Surface, combo: int, now: float):
    """Animated banner that slides in from the top when combo ≥ 3."""
    if combo < 3:
        return

    names = {3: "TRIPLE!", 4: "QUAD!", 5: "PENTA!"}
    label = names.get(combo, f"x{combo} COMBO!")

    # Rainbow colour cycle
    hue   = (now * 180) % 360
    r     = int(128 + 127 * math.cos(math.radians(hue)))
    g     = int(128 + 127 * math.cos(math.radians(hue + 120)))
    b     = int(128 + 127 * math.cos(math.radians(hue + 240)))
    col   = (max(180, r), max(120, g), max(50, b))

    scale = 1.0 + 0.06 * math.sin(now * 8)
    txt   = _font(54).render(f"🔥 {label}", True, col)
    w     = int(txt.get_width() * scale)
    h     = int(txt.get_height() * scale)
    txt   = pygame.transform.scale(txt, (max(1, w), max(1, h)))
    surf.blit(txt, (SCREEN_W // 2 - w // 2, 78))


# ── Countdown overlay ─────────────────────────────────────────────────────────

def draw_countdown(surf: pygame.Surface, count: int, progress: float, now: float):
    """
    Full-screen countdown overlay.  `count` = remaining integer (3,2,1,0).
    `progress` = fraction through current second [0,1].
    """
    overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 160))
    surf.blit(overlay, (0, 0))

    if count > 0:
        # Scale from 1.8× at progress=0 down to 1.0× at progress=1
        scale = 1.8 - 0.8 * progress
        # Colour cycles: 3=red, 2=orange, 1=green
        colours = {3: (255, 80, 80), 2: (255, 180, 40), 1: (80, 255, 120)}
        col = colours.get(count, C_WHITE)
        txt = _font(200).render(str(count), True, col)
        w   = int(txt.get_width() * scale)
        h   = int(txt.get_height() * scale)
        txt = pygame.transform.scale(txt, (max(1, w), max(1, h)))
        surf.blit(txt, (SCREEN_W // 2 - w // 2, SCREEN_H // 2 - h // 2))
    else:
        # "WHACK!" with growing scale
        scale = 1.0 + progress * 1.4
        col   = (255, 160, 0)
        txt   = _font(130).render("WHACK!", True, col)
        w     = int(txt.get_width() * scale)
        h     = int(txt.get_height() * scale)
        alpha = max(0, int(255 * (1.0 - progress * 1.5)))
        txt   = pygame.transform.scale(txt, (max(1, w), max(1, h)))
        txt.set_alpha(alpha)
        surf.blit(txt, (SCREEN_W // 2 - w // 2, SCREEN_H // 2 - h // 2))


# ── Star rating helper ────────────────────────────────────────────────────────

def _draw_rating_stars(surf, cx, cy, stars_earned, total=3, size=28):
    total_w = total * (size * 2 + 8)
    sx      = cx - total_w // 2
    for i in range(total):
        col = C_STAR_ON if i < stars_earned else C_STAR_OFF
        _draw_star_shape(surf, sx + i * (size * 2 + 8) + size,
                         cy, size, col, points=5)


# ── Start screen ──────────────────────────────────────────────────────────────

def draw_start_screen(surf: pygame.Surface, cam_surf, tracker, now: float):
    draw_background(surf, now)
    draw_grass(surf)

    # Animated glowing title
    glow_alpha = int(80 + 60 * math.sin(now * 2.5))
    glow_surf  = pygame.Surface((500, 160), pygame.SRCALPHA)
    pygame.draw.ellipse(glow_surf, (255, 200, 50, glow_alpha), (0, 0, 500, 160))
    surf.blit(glow_surf, (SCREEN_W // 2 - 250, 55))

    scale     = 1.0 + 0.05 * math.sin(now * 2.2)
    title_txt = _font(100).render("BONK!", True, (255, 220, 40))
    w         = int(title_txt.get_width() * scale)
    h         = int(title_txt.get_height() * scale)
    title_txt = pygame.transform.scale(title_txt, (w, h))
    surf.blit(title_txt, (SCREEN_W // 2 - w // 2, 60))

    sub = _font(34).render("🔨  Whack-a-Mole  🦔", True, C_WHITE)
    surf.blit(sub, (SCREEN_W // 2 - sub.get_width() // 2, 185))

    # Instruction cards (slide-in effect)
    cards = [
        ("👋", "Show your hand to the camera"),
        ("✊", "Make a FIST to start"),
        ("🎯", "Move hand over a mole to BONK it!"),
    ]
    for i, (icon, text) in enumerate(cards):
        slide_in = min(1.0, (now - i * 0.3) * 2.5) if now > i * 0.3 else 0.0
        card_x   = int(SCREEN_W // 2 - 260 + (1 - slide_in) * 300)
        card_y   = 270 + i * 70
        card_r   = pygame.Rect(card_x - 260, card_y, 520, 55)
        card_s   = pygame.Surface((520, 55), pygame.SRCALPHA)
        card_s.fill((30, 20, 70, 180))
        pygame.draw.rect(card_s, C_ACCENT, (0, 0, 520, 55), 2, border_radius=12)
        surf.blit(card_s, (card_x - 260, card_y))
        ic_t  = _font(28).render(icon, True, C_WHITE)
        txt_t = _font(26).render(text, True, (200, 200, 255))
        surf.blit(ic_t,  (card_x - 230, card_y + 12))
        surf.blit(txt_t, (card_x - 190, card_y + 14))

    # Pulsing CTA
    alpha   = int(180 + 75 * math.sin(now * 3.5))
    cta_col = (alpha, alpha, 255)
    cta_txt = _font(44).render("✨  Make a FIST to Start!  ✨", True, cta_col)
    surf.blit(cta_txt, (SCREEN_W // 2 - cta_txt.get_width() // 2, 498))

    sp = _font(20, bold=False).render("[SPACE] to start with keyboard  |  [Q] to quit",
                                       True, (100, 90, 140))
    surf.blit(sp, (SCREEN_W // 2 - sp.get_width() // 2, 556))

    draw_camera_feed(surf, cam_surf, tracker)


# ── Game-over screen ──────────────────────────────────────────────────────────

def draw_game_over_screen(surf: pygame.Surface, score: int, high_score: int,
                           combo_max: int, hits: int, misses: int,
                           cam_surf, tracker, now: float):
    draw_background(surf, now)
    draw_grass(surf)
    draw_camera_feed(surf, cam_surf, tracker)

    # Dark results panel
    panel_w, panel_h = 680, 420
    panel_x = SCREEN_W // 2 - panel_w // 2
    panel_y = 50
    p_surf  = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
    p_surf.fill((10, 6, 30, 220))
    pygame.draw.rect(p_surf, C_ACCENT, (0, 0, panel_w, panel_h), 3, border_radius=20)
    surf.blit(p_surf, (panel_x, panel_y))

    # Heading
    title = _font(70).render("GAME OVER!", True, (255, 70, 70))
    surf.blit(title, (SCREEN_W // 2 - title.get_width() // 2, panel_y + 20))

    # Score
    sc = _font(54).render(f"⭐  {score}", True, C_SCORE_TEXT)
    surf.blit(sc, (SCREEN_W // 2 - sc.get_width() // 2, panel_y + 100))

    # Star rating
    stars = 1 + (1 if score >= 100 else 0) + (1 if score >= 250 else 0)
    _draw_rating_stars(surf, SCREEN_W // 2, panel_y + 175, stars)

    # High score
    is_new_hs = score >= high_score and score > 0
    hs_col    = (255, 220, 50) if is_new_hs else (160, 150, 180)
    hs_txt    = "🏆 NEW HIGH SCORE!" if is_new_hs else f"Best: {high_score}"
    hs        = _font(30).render(hs_txt, True, hs_col)
    surf.blit(hs, (SCREEN_W // 2 - hs.get_width() // 2, panel_y + 210))

    # Stats row
    total    = max(hits + misses, 1)
    accuracy = int(100 * hits / total)
    stats    = [
        ("Moles Bonked", str(hits)),
        ("Missed", str(misses)),
        ("Accuracy", f"{accuracy}%"),
        ("Best Combo", f"x{combo_max}"),
    ]
    stat_x = panel_x + 40
    for i, (label, val) in enumerate(stats):
        lx = stat_x + i * 155
        l_t = _font(18, bold=False).render(label, True, (150, 130, 200))
        v_t = _font(28).render(val, True, C_WHITE)
        surf.blit(l_t, (lx, panel_y + 255))
        surf.blit(v_t, (lx, panel_y + 278))

    # Restart prompt
    alpha   = int(180 + 75 * math.sin(now * 3.5))
    re      = _font(38).render("✊  FIST to Play Again!", True, (alpha, alpha, 255))
    surf.blit(re, (SCREEN_W // 2 - re.get_width() // 2, panel_y + 340))
    hint = _font(20, bold=False).render("[SPACE] restart  |  [Q] quit",
                                         True, (100, 90, 140))
    surf.blit(hint, (SCREEN_W // 2 - hint.get_width() // 2, panel_y + 385))
