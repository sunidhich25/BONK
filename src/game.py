"""
game.py
=======
Core game logic / state machine.

STATES
──────
  START      – start screen; fist or SPACE to advance to COUNTDOWN
  COUNTDOWN  – 3-2-1-WHACK! overlay; gameplay begins when done
  PLAYING    – active gameplay
  GAME_OVER  – results screen; fist or SPACE to restart

NEW IN THIS VERSION
───────────────────
• STATE_COUNTDOWN  – proper 3-2-1-WHACK! before gameplay
• Lives system     – start with LIVES; lose one on danger mole hit or
                     CONSECUTIVE_MISS_LIFE_LOSS consecutive misses
• Level table      – difficulty driven by config.LEVEL_TABLE keyed on score,
                     not just a hit counter
• Mole types       – normal / bonus / danger spawned per level table
• Screen shake     – triggered on hits and life loss
• Stats tracking   – moles_hit, moles_missed for game-over accuracy display
• BGM              – starts at gameplay, fades out on game over

FIST DETECTION (unchanged)
────────────────────────────
Mean normalised distance from wrist (LM 0) to fingertips (4,8,12,16,20).
< FIST_THRESHOLD for FIST_FRAMES consecutive frames → fist event.
Hysteresis: OPEN_FRAMES consecutive open frames unlock the next fist.
"""

import time
import random

import pygame

from src.config import (
    SCREEN_W, SCREEN_H, FPS,
    GAME_DURATION, COUNTDOWN_SECS, LIVES,
    MOLE_SHOW_TIME_INITIAL, MOLE_SPAWN_INTERVAL,
    DIFFICULTY_INCREASE_EVERY,  # kept for backward compat (unused in new path)
    MAX_CONCURRENT_MOLES,
    POINTS_HIT, POINTS_BONUS_MOLE, POINTS_COMBO_BONUS,
    COMBO_RESET_ON_MISS, COMBO_TIMEOUT,
    CONSECUTIVE_MISS_LIFE_LOSS,
    LEVEL_TABLE, LEVEL_SCORE_THRESHOLDS,
    C_SCORE_TEXT, C_COMBO, C_WHITE, C_DANGER_GLOW,
    HAMMER_OFFSET_X, HAMMER_OFFSET_Y,
    SCREEN_SHAKE_FRAMES,
)
from src.hole      import build_holes
from src.mole      import Mole
from src.effects   import EffectsManager
from src.sound_manager import SoundManager
import src.ui as ui

# ── Fist detection ────────────────────────────────────────────────────────────
FIST_THRESHOLD = 0.27
FIST_FRAMES    = 8
OPEN_FRAMES    = 10
FINGERTIP_IDS  = [4, 8, 12, 16, 20]
WRIST_ID       = 0


class Game:
    STATE_START     = "start"
    STATE_COUNTDOWN = "countdown"
    STATE_PLAYING   = "playing"
    STATE_GAMEOVER  = "gameover"

    def __init__(self, tracker):
        self.tracker = tracker

        pygame.init()
        pygame.mixer.init(frequency=44_100, size=-16, channels=2, buffer=512)
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("BONK! 🔨 Whack-a-Mole")
        self.clock  = pygame.time.Clock()

        self.sound   = SoundManager()
        self.sound.load()
        self.effects = EffectsManager()

        for fname in ("arialrounded", "arial", None):
            try:
                self.popup_font = pygame.font.SysFont(fname, 44, bold=(fname is not None))
                break
            except Exception:
                continue
        else:
            self.popup_font = pygame.font.Font(None, 44)

        # ── Persistent state ─────────────────────────────────────────────────
        self.high_score = 0
        self.state      = self.STATE_START

        # ── Per-game state (reset in _begin_game) ─────────────────────────────
        self._reset_game_state()

        # ── Fist detection ────────────────────────────────────────────────────
        self._fist_count  = 0
        self._open_count  = 0
        self._fist_locked = False

        self._sound_on = True

    def _reset_game_state(self):
        self.score            = 0
        self.combo            = 0
        self.combo_max        = 0
        self.lives            = LIVES
        self.last_hit_t       = time.monotonic()
        self.time_left        = GAME_DURATION
        self.level            = 1
        self._consecutive_miss = 0
        self.moles_hit        = 0
        self.moles_missed     = 0
        self._spawn_timer     = 0.0
        self._last_cd_tick    = -1

        # Set from level table
        self._apply_level(1)

        self.holes = build_holes()
        self.moles : list[Mole] = []
        self.effects = EffectsManager()

    # ═════════════════════════════════════════════════════════════════════════
    # MAIN LOOP
    # ═════════════════════════════════════════════════════════════════════════

    def run(self):
        running = True
        while running:
            dt  = self.clock.tick(FPS) / 1000.0
            now = time.monotonic()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_q:
                        running = False
                    if event.key == pygame.K_m:
                        self._sound_on = self.sound.toggle()
                    if event.key == pygame.K_SPACE:
                        self._keyboard_advance()

            self.tracker.update()
            cam_surf   = self.tracker.get_pygame_surface()
            hammer_pos = self.tracker.hammer_pos
            fist       = self._detect_fist()

            # Apply screen shake offset
            ox, oy = self.effects.shake.offset

            if self.state == self.STATE_START:
                self._update_start(fist)
                self._draw_start(cam_surf, now)

            elif self.state == self.STATE_COUNTDOWN:
                self._update_countdown(dt, now)
                self._draw_countdown(cam_surf, now)

            elif self.state == self.STATE_PLAYING:
                self._update_playing(dt, now, hammer_pos)
                self._draw_playing(cam_surf, hammer_pos, now, ox, oy)

            elif self.state == self.STATE_GAMEOVER:
                self._update_gameover(fist)
                self._draw_gameover(cam_surf, now)

            pygame.display.flip()

        pygame.quit()

    # ═════════════════════════════════════════════════════════════════════════
    # FIST DETECTION
    # ═════════════════════════════════════════════════════════════════════════

    def _detect_fist(self) -> bool:
        if not self.tracker.hand_visible:
            self._fist_count = 0
            return False
        from src.config import CAM_W, CAM_H
        lm = self.tracker.all_landmarks
        if len(lm) < 21:
            return False
        wx = lm[WRIST_ID][0] / CAM_W
        wy = lm[WRIST_ID][1] / CAM_H
        total = sum(((lm[t][0]/CAM_W - wx)**2 + (lm[t][1]/CAM_H - wy)**2)**0.5
                    for t in FINGERTIP_IDS)
        is_fist = (total / len(FINGERTIP_IDS)) < FIST_THRESHOLD
        if is_fist:
            self._fist_count += 1
            self._open_count  = 0
            if self._fist_count == FIST_FRAMES and not self._fist_locked:
                self._fist_locked = True
                return True
        else:
            self._open_count += 1
            if self._open_count >= OPEN_FRAMES:
                self._fist_locked = False
                self._fist_count  = 0
        return False

    def _keyboard_advance(self):
        if self.state == self.STATE_START:
            self._begin_countdown()
        elif self.state == self.STATE_GAMEOVER:
            self._restart()

    # ═════════════════════════════════════════════════════════════════════════
    # STATE: START
    # ═════════════════════════════════════════════════════════════════════════

    def _update_start(self, fist: bool):
        if fist:
            self._begin_countdown()

    def _draw_start(self, cam_surf, now):
        ui.draw_start_screen(self.screen, cam_surf, self.tracker, now)

    # ═════════════════════════════════════════════════════════════════════════
    # STATE: COUNTDOWN
    # ═════════════════════════════════════════════════════════════════════════

    def _begin_countdown(self):
        self._reset_game_state()
        self.state         = self.STATE_COUNTDOWN
        self._cd_start     = time.monotonic()
        self._cd_total     = COUNTDOWN_SECS + 1   # 3,2,1 + 0 ("WHACK!")
        self._cd_last_beep = -1

    def _update_countdown(self, dt: float, now: float):
        elapsed  = now - self._cd_start
        # Remaining integer seconds (3→2→1→0)
        remaining = max(0, COUNTDOWN_SECS - int(elapsed))
        if remaining != self._cd_last_beep:
            self._cd_last_beep = remaining
            if remaining > 0:
                self.sound.play("countdown", 0.9)
        if elapsed >= self._cd_total:
            self._begin_game()

    def _draw_countdown(self, cam_surf, now: float):
        elapsed   = now - self._cd_start
        count     = max(0, COUNTDOWN_SECS - int(elapsed))
        # Progress through the current second (0=start, 1=end)
        progress  = elapsed - int(elapsed)
        ui.draw_background(self.screen, now)
        ui.draw_grass(self.screen)
        ui.draw_camera_feed(self.screen, cam_surf, self.tracker)
        # Draw idle holes
        for hole in self.holes:
            ui.draw_hole_shadow(self.screen, hole)
            ui.draw_hole_top(self.screen, hole)
        ui.draw_countdown(self.screen, count, progress, now)

    # ═════════════════════════════════════════════════════════════════════════
    # STATE: PLAYING
    # ═════════════════════════════════════════════════════════════════════════

    def _begin_game(self):
        self.state        = self.STATE_PLAYING
        self.last_hit_t   = time.monotonic()
        self._spawn_timer = 0.0
        self._last_cd_tick = -1
        self.sound.start_bgm()
        self._spawn_mole()

    def _update_playing(self, dt: float, now: float, hammer_pos):
        # Timer
        self.time_left -= dt
        if self.time_left <= 0:
            self.time_left = 0
            self._end_game()
            return

        # Countdown ticks in final 10 s
        tick_val = int(self.time_left)
        if tick_val <= 10 and tick_val != self._last_cd_tick:
            self.sound.play("countdown", 0.7)
            self._last_cd_tick = tick_val

        # Combo timeout
        if self.combo > 0 and (now - self.last_hit_t) > COMBO_TIMEOUT:
            self.combo = 0

        # Check level-up via score thresholds
        self._check_level_up()

        # Spawn
        self._spawn_timer -= dt
        active = sum(1 for m in self.moles if m.is_active)
        if self._spawn_timer <= 0 and active < self._max_active:
            self._spawn_mole()
            self._spawn_timer = self._spawn_interval

        # Update moles
        for mole in self.moles:
            event = mole.update(dt)
            if event == "miss":
                self._on_miss(mole)
            elif event == "done":
                mole.hole.mole = None

        # Hit detection
        if hammer_pos:
            hx = hammer_pos[0] + HAMMER_OFFSET_X
            hy = hammer_pos[1] + HAMMER_OFFSET_Y + 44
            for mole in self.moles:
                if mole.check_hit(hx, hy):
                    self._on_hit(mole, hx, hy, now)

        self.effects.update(dt)

    def _check_level_up(self):
        """Advance level based on cumulative score thresholds."""
        for i in range(len(LEVEL_SCORE_THRESHOLDS) - 1, -1, -1):
            if self.score >= LEVEL_SCORE_THRESHOLDS[i]:
                new_level = i + 1
                if new_level > self.level:
                    self.level = new_level
                    self._apply_level(new_level)
                    self.sound.play("level_up")
                    self.effects.spawn_text(
                        f"LEVEL {new_level}!", SCREEN_W // 2, SCREEN_H // 2 - 80,
                        colour=(100, 220, 255), size=60
                    )
                break

    def _apply_level(self, level: int):
        """Set difficulty parameters from the level table."""
        # Clamp to last row
        idx = min(level - 1, len(LEVEL_TABLE) - 1)
        _, show_t, spawn_i, max_m, danger_ch, bonus_ch = LEVEL_TABLE[idx]
        self._show_time         = show_t
        self._spawn_interval    = spawn_i
        self._max_active        = max_m
        self._danger_chance     = danger_ch
        self._bonus_chance      = bonus_ch

    def _spawn_mole(self):
        free = [h for h in self.holes if not h.occupied]
        if not free:
            return
        hole = random.choice(free)

        # Determine mole type
        r = random.random()
        if r < self._danger_chance:
            mtype = "danger"
        elif r < self._danger_chance + self._bonus_chance:
            mtype = "bonus"
        else:
            mtype = "normal"

        # Bonus moles have shorter windows
        show = self._show_time * (0.7 if mtype == "bonus" else 1.0)

        mole = Mole(hole, mole_type=mtype)
        mole.activate(show)
        hole.mole = mole
        self.moles.append(mole)
        self.sound.play("appear", 0.45)

    def _on_hit(self, mole: Mole, hx: float, hy: float, now: float):
        if mole.state != Mole.VISIBLE:
            return

        if mole.mole_type == "danger":
            self._on_danger_hit(mole, hx, hy)
            return

        mole.hit()
        self.moles_hit     += 1
        self._consecutive_miss = 0
        self.combo         += 1
        self.combo_max      = max(self.combo_max, self.combo)
        self.last_hit_t     = now

        # Score
        if mole.mole_type == "bonus":
            points = POINTS_BONUS_MOLE
        else:
            bonus  = POINTS_COMBO_BONUS * (self.combo - 1)
            points = POINTS_HIT + bonus
        self.score += points

        # Effects
        is_bonus = mole.mole_type == "bonus"
        self.effects.spawn_hit(mole.hole.x, mole.hole.y, big=is_bonus)
        self.effects.spawn_shockwave(mole.hole.x, mole.hole.y,
                                     colour=(255, 220, 50) if is_bonus else (255, 240, 150))
        self.effects.spawn_flash_hit(alpha=90 if is_bonus else 60)
        self.effects.trigger_shake(SCREEN_SHAKE_FRAMES)

        # Score popup
        label = f"+{points} ✨" if is_bonus else f"+{points}"
        self.effects.spawn_text(label, mole.hole.x, mole.hole.y - 70, C_SCORE_TEXT)

        # Combo announcement
        announce = {2: "DOUBLE!", 3: "TRIPLE!", 5: "PENTA!", 10: "ULTRA!"}
        if self.combo in announce:
            self.effects.spawn_text(announce[self.combo],
                                    mole.hole.x, mole.hole.y - 130,
                                    colour=C_COMBO, size=52)
        elif self.combo > 3 and self.combo % 5 == 0:
            self.effects.spawn_text(f"x{self.combo} COMBO!",
                                    mole.hole.x, mole.hole.y - 130,
                                    colour=C_COMBO, size=52)

        # Sounds
        if is_bonus:
            self.sound.play("bonus")
        elif self.combo >= 3:
            self.sound.play("combo")
        else:
            self.sound.play("hit")

    def _on_danger_hit(self, mole: Mole, hx: float, hy: float):
        """Hitting a danger mole costs a life."""
        mole.hit()
        self.lives = max(0, self.lives - 1)
        self.combo = 0
        self.effects.spawn_flash(C_DANGER_GLOW, 0.5, alpha=120)
        self.effects.trigger_shake(SCREEN_SHAKE_FRAMES * 2)
        self.effects.spawn_text("OUCH! -1 ❤", mole.hole.x, mole.hole.y - 70,
                                colour=(255, 60, 60), size=46)
        self.sound.play("danger")
        if self.lives <= 0:
            self._end_game()

    def _on_miss(self, mole: Mole):
        self.moles_missed += 1
        self._consecutive_miss += 1
        if COMBO_RESET_ON_MISS:
            self.combo = 0
        self.effects.spawn_flash_miss()
        self.effects.spawn_text("MISS!", mole.hole.x, mole.hole.y - 65,
                                colour=(255, 80, 80), size=42)
        self.sound.play("miss", 0.65)
        # Lose a life on N consecutive misses
        if self._consecutive_miss >= CONSECUTIVE_MISS_LIFE_LOSS:
            self._consecutive_miss = 0
            self.lives = max(0, self.lives - 1)
            self.effects.spawn_flash(C_DANGER_GLOW, 0.4, alpha=80)
            self.effects.spawn_text("Careful! -1 ❤", SCREEN_W // 2, SCREEN_H // 2,
                                    colour=(255, 90, 90))
            if self.lives <= 0:
                self._end_game()

    def _end_game(self):
        self.state      = self.STATE_GAMEOVER
        self.high_score = max(self.high_score, self.score)
        self.sound.stop_bgm()
        self.sound.play("game_over")
        for mole in self.moles:
            if mole.is_active:
                mole._sink()

    def _draw_playing(self, cam_surf, hammer_pos, now: float, ox: int, oy: int):
        surf = self.screen

        # Shake offset: blit everything to a temp surface then shift it
        draw_surf = surf
        if ox or oy:
            draw_surf = pygame.Surface((SCREEN_W, SCREEN_H))

        ui.draw_background(draw_surf, now)
        ui.draw_camera_feed(draw_surf, cam_surf, self.tracker)
        ui.draw_grass(draw_surf)

        for hole in self.holes:
            ui.draw_hole_shadow(draw_surf, hole)
        for mole in self.moles:
            ui.draw_mole(draw_surf, mole, now)
        for hole in self.holes:
            ui.draw_hole_top(draw_surf, hole)

        self.effects.draw_particles(draw_surf)

        # Proximity rings
        if hammer_pos:
            hx = hammer_pos[0] + HAMMER_OFFSET_X
            hy = hammer_pos[1] + HAMMER_OFFSET_Y + 44
            ui.draw_proximity_rings(draw_surf, (hx, hy), self.moles, now)

        # Hammer
        near = any(m.check_proximity(
                       hammer_pos[0] + HAMMER_OFFSET_X,
                       hammer_pos[1] + HAMMER_OFFSET_Y + 44, 90)
                   for m in self.moles) if hammer_pos else False
        ui.draw_hammer(draw_surf, hammer_pos, near_mole=near)

        self.effects.draw_flashes(draw_surf)
        self.effects.draw_texts(draw_surf, self.popup_font)

        if ox or oy:
            surf.blit(draw_surf, (ox, oy))

        # HUD always drawn without shake
        ui.draw_hud(surf, self.score, self.combo, self.time_left,
                    self.level, self.lives, self._sound_on, now)
        ui.draw_combo_banner(surf, self.combo, now)

    # ═════════════════════════════════════════════════════════════════════════
    # STATE: GAME OVER
    # ═════════════════════════════════════════════════════════════════════════

    def _update_gameover(self, fist: bool):
        if fist:
            self._restart()
        self.effects.update(0.016)

    def _restart(self):
        """Return to start screen, keep high score."""
        for hole in self.holes:
            hole.mole = None
        self.state = self.STATE_START
        self._fist_count  = 0
        self._open_count  = 0
        self._fist_locked = False

    def _draw_gameover(self, cam_surf, now: float):
        ui.draw_game_over_screen(
            self.screen, self.score, self.high_score,
            self.combo_max, self.moles_hit, self.moles_missed,
            cam_surf, self.tracker, now
        )
        self.effects.draw_particles(self.screen)
        self.effects.draw_flashes(self.screen)
