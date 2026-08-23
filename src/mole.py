"""
mole.py
=======
Mole state machine with pop-up / sink-down animations and multiple mole types.

STATES
──────
  idle      – invisible, waiting to be spawned
  rising    – animating upward (anim_t: 0→1)
  visible   – fully up, hittable
  sinking   – retreating after timeout or hit
  hit       – brief squash flash after successful hit

MOLE TYPES
──────────
  normal   – standard brown mole
  fast     – same as normal but shorter show_time (reduced in game.py)
  bonus    – golden mole, 3× points, shorter window
  danger   – red mole, costs a life if hit, safe to ignore

ANIMATION
─────────
Uses smoothstep easing (3t²-2t³) which is snappier than ease-out quad.
Squash-and-stretch: during rising the mole is slightly squashed vertically;
during sinking it's stretched.  The ui.py renderer reads `squash` and
`stretch` properties.

HIT COOLDOWN
────────────
`_hit_cooldown` prevents registering a second hit within 0.3 s on the same
mole (handles cases where the hand stays over the hole for multiple frames).
"""

import math
import random

from src.config import (
    MOLE_RADIUS, MOLE_SHOW_TIME_INITIAL,
    MOLE_RISE_TIME, MOLE_SINK_TIME,
)


def _smoothstep(t: float) -> float:
    """Smooth cubic easing: 3t²-2t³  (0→0, 1→1, zero derivative at both ends)."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class Mole:
    """One mole instance.  Bound to a Hole via hole.mole = self."""

    IDLE    = "idle"
    RISING  = "rising"
    VISIBLE = "visible"
    SINKING = "sinking"
    HIT     = "hit"

    HIT_COOLDOWN = 0.30   # seconds; prevents double-hit on same mole

    def __init__(self, hole, mole_type: str = "normal"):
        self.hole        = hole
        self.mole_type   = mole_type   # "normal" | "fast" | "bonus" | "danger"
        self.state       = self.IDLE
        self.anim_t      = 0.0
        self._timer      = 0.0
        self.show_time   = MOLE_SHOW_TIME_INITIAL
        self.was_hit     = False
        self._hit_cooldown_timer = 0.0   # counts down after a hit

        # Per-mole personality
        self.wobble_phase = random.uniform(0, math.pi * 2)
        self.eye_blink    = 0.0

        # Squash / stretch factor read by ui.py (1.0 = normal)
        self.scale_x = 1.0
        self.scale_y = 1.0

    # ── Activation ────────────────────────────────────────────────────────────

    def activate(self, show_time: float = None):
        """Start the mole rising from its hole."""
        self.state      = self.RISING
        self.anim_t     = 0.0
        self._timer     = 0.0
        self.was_hit    = False
        self.show_time  = show_time if show_time is not None else MOLE_SHOW_TIME_INITIAL
        self._hit_cooldown_timer = 0.0

    # ── Per-frame update ──────────────────────────────────────────────────────

    def update(self, dt: float) -> str:
        """
        Advance the state machine.
        Returns event: '' | 'miss' | 'done'
        """
        event = ""
        self._timer += dt

        # Tick hit cooldown
        if self._hit_cooldown_timer > 0:
            self._hit_cooldown_timer = max(0.0, self._hit_cooldown_timer - dt)

        if self.state == self.RISING:
            raw_t = min(self._timer / MOLE_RISE_TIME, 0.3)
            self.anim_t = raw_t
            # Squash during pop-up (wide & short → normal)
            self.scale_x = 1.0 + 0.25 * (1.0 - _smoothstep(raw_t))
            self.scale_y = 1.0 - 0.20 * (1.0 - _smoothstep(raw_t))
            if raw_t >= 0.3:
                self.scale_x = 1.0
                self.scale_y = 1.0
                self.state  = self.VISIBLE
                self._timer = 0.0

        elif self.state == self.VISIBLE:
            self.scale_x = 1.0
            self.scale_y = 1.0
            # Gentle blink
            self.eye_blink = max(0.0, self.eye_blink - dt * 4)
            if random.random() < dt * 0.4:
                self.eye_blink = 1.0

            if self._timer >= self.show_time:
                self._sink()
                event = "miss"

        elif self.state == self.HIT:
            # Stretch-out during hit sink
            raw_t = min(self._timer / MOLE_SINK_TIME, 1.0)
            self.anim_t  = max(0.0, 1.0 - raw_t)
            self.scale_x = 1.0 - 0.15 * _smoothstep(raw_t)
            self.scale_y = 1.0 + 0.20 * _smoothstep(raw_t)
            if raw_t >= 1.0:
                self.state = self.IDLE
                event = "done"

        elif self.state == self.SINKING:
            raw_t = min(self._timer / MOLE_SINK_TIME, 1.0)
            self.anim_t  = max(0.0, 1.0 - raw_t)
            self.scale_x = 1.0
            self.scale_y = 1.0
            if raw_t >= 1.0:
                self.state = self.IDLE
                event = "done"

        return event

    # ── Hit detection ─────────────────────────────────────────────────────────

    def check_hit(self, hx: float, hy: float) -> bool:
        """
        Circular collision. Only registers when:
          • mole is VISIBLE
          • hit cooldown has expired (prevents double-hit)
        """
        if self.state != self.VISIBLE:
            return False
        if self._hit_cooldown_timer > 0:
            return False
        dist = math.hypot(hx - self.hole.x, hy - self.hole.y)
        return dist <= MOLE_RADIUS

    def check_proximity(self, hx: float, hy: float, radius: float) -> bool:
        """True when hammer is within `radius` px of this mole's centre."""
        if self.state != self.VISIBLE:
            return False
        return math.hypot(hx - self.hole.x, hy - self.hole.y) <= radius

    # ── Trigger hit ───────────────────────────────────────────────────────────

    def hit(self):
        """Called by game.py when a hit is confirmed."""
        self.state   = self.HIT
        self._timer  = 0.0
        self.was_hit = True
        self._hit_cooldown_timer = self.HIT_COOLDOWN

    def _sink(self):
        self.state  = self.SINKING
        self._timer = 0.0

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def visible_fraction(self) -> float:
        """0=hidden, 1=fully up. Uses smoothstep easing."""
        if self.state == self.IDLE:
            return 0.0
        return _smoothstep(self.anim_t)

    @property
    def is_active(self) -> bool:
        return self.state != self.IDLE
