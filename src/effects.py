"""
effects.py
==========
Particle effects, screen shake, screen flash, shockwave ring, floating text.

NEW IN THIS VERSION
───────────────────
• ScreenShake: offsets the render surface for N frames after a hit.
  game.py calls effects.shake(n_frames) and ui.py applies the offset.
• spawn_hit_big(): 48-particle burst for bonus moles.
• spawn_shockwave(): expanding translucent ring that fades out quickly.
• Particles slightly larger (4-12 px instead of 4-10).
• FloatingText now scales up on birth for a punchy entrance.
"""

import math
import random
import pygame

from src.config import (
    PARTICLE_COUNT, PARTICLE_COUNT_BIG, PARTICLE_LIFETIME,
    C_HIT_FLASH, C_MISS_FLASH, C_COMBO, C_WHITE,
    HIT_FLASH_DURATION, MISS_FLASH_DURATION,
    SCREEN_W, SCREEN_H,
    SCREEN_SHAKE_FRAMES, SCREEN_SHAKE_MAGNITUDE,
)

_PARTICLE_COLOURS = [
    (255, 220,  50),
    (255, 100, 100),
    (100, 220, 255),
    (150, 255, 100),
    (255, 140,  30),
    (200,  80, 255),
    (255, 255, 255),
    (255, 180,  60),
]


class Particle:
    def __init__(self, x, y, speed_min=100, speed_max=340, size_min=4, size_max=12):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(speed_min, speed_max)
        self.x  = float(x)
        self.y  = float(y)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - random.uniform(60, 160)
        self.radius   = random.randint(size_min, size_max)
        self.colour   = random.choice(_PARTICLE_COLOURS)
        self.life     = PARTICLE_LIFETIME
        self.max_life = PARTICLE_LIFETIME

    def update(self, dt):
        self.x   += self.vx * dt
        self.y   += self.vy * dt
        self.vy  += 420 * dt
        self.life -= dt

    @property
    def alive(self):
        return self.life > 0

    def draw(self, surf):
        alpha = max(0.0, self.life / self.max_life)
        r, g, b = self.colour
        pygame.draw.circle(surf, (int(r*alpha), int(g*alpha), int(b*alpha)),
                           (int(self.x), int(self.y)), self.radius)


class HitEffect:
    def __init__(self, x, y, count=None, big=False):
        n = count if count is not None else (PARTICLE_COUNT_BIG if big else PARTICLE_COUNT)
        spd = (150, 420) if big else (100, 340)
        self.particles = [Particle(x, y, *spd) for _ in range(n)]

    @property
    def alive(self):
        return any(p.alive for p in self.particles)

    def update(self, dt):
        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.alive]

    def draw(self, surf):
        for p in self.particles:
            p.draw(surf)


class ScreenFlash:
    def __init__(self, colour, duration, max_alpha=70):
        self.colour    = colour
        self.duration  = duration
        self.life      = duration
        self.max_alpha = max_alpha

    @property
    def alive(self):
        return self.life > 0

    def update(self, dt):
        self.life -= dt

    def draw(self, surf):
        alpha   = max(0.0, self.life / self.duration)
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        r, g, b = self.colour
        overlay.fill((r, g, b, int(self.max_alpha * alpha)))
        surf.blit(overlay, (0, 0))


class Shockwave:
    """Expanding translucent circle ring."""
    def __init__(self, x, y, colour=(255, 255, 200)):
        self.x      = x
        self.y      = y
        self.colour = colour
        self.radius = 20.0
        self.life   = 0.45
        self.max_life = 0.45
        self.speed  = 280.0   # px/s expansion

    @property
    def alive(self):
        return self.life > 0

    def update(self, dt):
        self.radius += self.speed * dt
        self.life   -= dt

    def draw(self, surf):
        alpha = max(0, self.life / self.max_life)
        r, g, b = self.colour
        colour  = (int(r*alpha), int(g*alpha), int(b*alpha))
        width   = max(1, int(4 * alpha))
        pygame.draw.circle(surf, colour, (int(self.x), int(self.y)),
                           int(self.radius), width)


class FloatingText:
    """Text label that floats upward, scales in, and fades out."""
    def __init__(self, text, x, y, colour=C_WHITE, size=44):
        self.text     = text
        self.x        = float(x)
        self.y        = float(y)
        self.vy       = -100.0
        self.colour   = colour
        self.size     = size
        self.life     = 0.85
        self.max_life = 0.85

    @property
    def alive(self):
        return self.life > 0

    def update(self, dt):
        self.y    += self.vy * dt
        self.life -= dt

    def draw(self, surf, font):
        alpha     = max(0.0, self.life / self.max_life)
        # Scale-in during first 20% of life
        birth_t   = 1.0 - self.life / self.max_life
        scale     = 1.0 + 0.3 * max(0, 0.2 - birth_t) / 0.2
        r, g, b   = self.colour
        col       = (int(r*alpha), int(g*alpha), int(b*alpha))
        base_surf = font.render(self.text, True, col)
        if scale != 1.0:
            w = int(base_surf.get_width() * scale)
            h = int(base_surf.get_height() * scale)
            base_surf = pygame.transform.scale(base_surf, (max(1,w), max(1,h)))
        rect = base_surf.get_rect(center=(int(self.x), int(self.y)))
        surf.blit(base_surf, rect)


class ScreenShake:
    """Applies a random pixel offset for a fixed number of frames."""
    def __init__(self):
        self._frames_left = 0
        self.offset       = (0, 0)

    def shake(self, frames: int = SCREEN_SHAKE_FRAMES):
        self._frames_left = max(self._frames_left, frames)

    def update(self):
        if self._frames_left > 0:
            mag = SCREEN_SHAKE_MAGNITUDE
            self.offset = (
                random.randint(-mag, mag),
                random.randint(-mag, mag),
            )
            self._frames_left -= 1
        else:
            self.offset = (0, 0)

    @property
    def active(self):
        return self._frames_left > 0


class EffectsManager:
    """Owns all active effects and drives their update/draw loops."""

    def __init__(self):
        self._hits       : list[HitEffect]    = []
        self._flashes    : list[ScreenFlash]  = []
        self._texts      : list[FloatingText] = []
        self._shockwaves : list[Shockwave]    = []
        self.shake       = ScreenShake()

    # ── Spawn helpers ─────────────────────────────────────────────────────────

    def spawn_hit(self, x, y, big=False):
        self._hits.append(HitEffect(x, y, big=big))

    def spawn_shockwave(self, x, y, colour=(255, 255, 200)):
        self._shockwaves.append(Shockwave(x, y, colour))

    def spawn_flash_hit(self, alpha=70):
        self._flashes.append(ScreenFlash(C_HIT_FLASH, HIT_FLASH_DURATION, alpha))

    def spawn_flash_miss(self):
        self._flashes.append(ScreenFlash(C_MISS_FLASH, MISS_FLASH_DURATION, 50))

    def spawn_flash(self, colour, duration, alpha=60):
        self._flashes.append(ScreenFlash(colour, duration, alpha))

    def spawn_text(self, text, x, y, colour=C_WHITE, size=44):
        self._texts.append(FloatingText(text, x, y, colour, size))

    def trigger_shake(self, frames=SCREEN_SHAKE_FRAMES):
        self.shake.shake(frames)

    # ── Update ────────────────────────────────────────────────────────────────

    def update(self, dt):
        self.shake.update()
        for fx in self._hits:       fx.update(dt)
        for fx in self._flashes:    fx.update(dt)
        for fx in self._texts:      fx.update(dt)
        for fx in self._shockwaves: fx.update(dt)
        self._hits       = [f for f in self._hits       if f.alive]
        self._flashes    = [f for f in self._flashes    if f.alive]
        self._texts      = [f for f in self._texts      if f.alive]
        self._shockwaves = [f for f in self._shockwaves if f.alive]

    # ── Draw ──────────────────────────────────────────────────────────────────

    def draw_particles(self, surf):
        for fx in self._hits:
            fx.draw(surf)
        for fx in self._shockwaves:
            fx.draw(surf)

    def draw_flashes(self, surf):
        for fx in self._flashes:
            fx.draw(surf)

    def draw_texts(self, surf, font):
        for fx in self._texts:
            fx.draw(surf, font)
