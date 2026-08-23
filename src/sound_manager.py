"""
sound_manager.py
================
Hybrid audio system: tries to load real audio files first, falls back to
procedurally synthesised sounds if files are missing.

HOW TO USE YOUR OWN SOUNDS
───────────────────────────
Drop any of the following files into  assets/sounds/ :

    hit.wav            – normal mole hit
    miss.wav           – mole escaped
    combo.wav          – combo ≥ 3 hits
    bonus.wav          – golden mole hit
    danger.wav         – danger mole hit (life lost)
    level_up.wav       – level advance
    game_over.wav      – end of game
    countdown.wav      – tick bip during final 10 s
    appear.wav         – mole pops up
    background_music.wav  – looping BGM during gameplay (optional)

Supported formats: .wav, .mp3, .ogg (tried in that order).
Any missing file silently falls back to the synthesised version.
Volume can be set per-call: sound.play("hit", volume=0.8)
"""

import os
import numpy as np
import pygame

from src.config import SOUNDS_DIR


_SAMPLE_RATE = 44_100
_DTYPE       = np.int16
_MAX_AMP     = 32_000

# ── Numpy synthesis helpers ───────────────────────────────────────────────────

def _make_sound(samples: np.ndarray) -> pygame.mixer.Sound:
    clipped = np.clip(samples, -1.0, 1.0)
    stereo  = np.column_stack([clipped, clipped])
    int_arr = (_MAX_AMP * stereo).astype(_DTYPE)
    return pygame.sndarray.make_sound(int_arr)

def _time_axis(duration: float) -> np.ndarray:
    n = int(_SAMPLE_RATE * duration)
    return np.linspace(0, duration, n, endpoint=False)

def _adsr(n, ar=0.05, dr=0.1, sustain=0.7, rr=0.2):
    a = int(n * ar); d = int(n * dr); r = int(n * rr)
    s = max(n - a - d - r, 0)
    return np.concatenate([np.linspace(0,1,a), np.linspace(1,sustain,d),
                           np.full(s,sustain), np.linspace(sustain,0,r)])[:n]

# ── Individual synthesizers (fallback) ───────────────────────────────────────

def _synth_hit():
    """Rising chirp boing."""
    dur = 0.18; t = _time_axis(dur)
    freq = 220 + 900*(t/dur)**1.5
    wave = np.sin(2*np.pi*np.cumsum(freq)/_SAMPLE_RATE)
    return _make_sound(wave * _adsr(len(t),0.01,0.4,0.3,0.55) * 0.8)

def _synth_miss():
    """Descending whomp."""
    dur = 0.38; t = _time_axis(dur)
    freq = 420 - 380*(t/dur)
    wave = np.sin(2*np.pi*np.cumsum(freq)/_SAMPLE_RATE)
    return _make_sound(wave * np.exp(-5*t/dur) * 0.6)

def _synth_combo():
    """Short upward arpeggio for combo."""
    notes = [330, 440, 550, 660]; dur = 0.08; out = []
    for f in notes:
        t = _time_axis(dur)
        out.append(np.sin(2*np.pi*f*t) * _adsr(len(t),0.05,0.3,0.5,0.4))
    return _make_sound(np.concatenate(out) * 0.7)

def _synth_bonus():
    """Bright sparkle for golden mole."""
    notes = [523, 659, 784, 1047]; dur = 0.07; out = []
    for f in notes:
        t = _time_axis(dur)
        out.append(np.sin(2*np.pi*f*t) * np.exp(-8*t/dur))
    return _make_sound(np.concatenate(out) * 0.75)

def _synth_danger():
    """Harsh buzz for danger mole penalty."""
    dur = 0.4; t = _time_axis(dur)
    freq = 80 + 40*np.sin(2*np.pi*6*t)
    wave = np.sign(np.sin(2*np.pi*np.cumsum(freq)/_SAMPLE_RATE))
    return _make_sound(wave * np.exp(-3*t/dur) * 0.5)

def _synth_level_up():
    """Ascending fanfare for level advance."""
    notes = [261.63, 329.63, 392.0, 523.25, 659.25]; dur = 0.11; out = []
    for f in notes:
        t = _time_axis(dur)
        w = np.sin(2*np.pi*f*t) + 0.3*np.sin(2*np.pi*f*2*t)
        out.append(w * _adsr(len(t),0.05,0.3,0.6,0.35))
    return _make_sound(np.concatenate(out) * 0.65)

def _synth_game_over():
    """Descending sad fanfare."""
    notes = [392, 349, 330, 261]; dur = 0.24; out = []
    for f in notes:
        t = _time_axis(dur)
        w = 0.7*np.sin(2*np.pi*f*t) + 0.3*np.sin(2*np.pi*f*2*t)
        out.append(w * np.exp(-4*t/dur))
    return _make_sound(np.concatenate(out) * 0.75)

def _synth_appear():
    """Quick pop when mole appears."""
    dur = 0.12; t = _time_axis(dur)
    freq = 700 + 400*np.exp(-25*t)
    wave = np.sin(2*np.pi*np.cumsum(freq)/_SAMPLE_RATE)
    return _make_sound(wave * np.exp(-15*t/dur) * 0.5)

def _synth_countdown():
    """Single 880 Hz bip for final-10 countdown."""
    dur = 0.15; t = _time_axis(dur)
    wave = np.sin(2*np.pi*880*t)
    return _make_sound(wave * np.exp(-10*t/dur) * 0.6)

# ── Synthesiser registry ──────────────────────────────────────────────────────

_SYNTH_MAP = {
    "hit":       _synth_hit,
    "miss":      _synth_miss,
    "combo":     _synth_combo,
    "bonus":     _synth_bonus,
    "danger":    _synth_danger,
    "level_up":  _synth_level_up,
    "game_over": _synth_game_over,
    "appear":    _synth_appear,
    "countdown": _synth_countdown,
    # "background_music" has no synth — it's file-only
}

# ── Public manager class ──────────────────────────────────────────────────────

class SoundManager:
    """
    Hybrid sound system.

    Priority order for each slot:
      1. assets/sounds/<name>.wav   (or .mp3 / .ogg)
      2. Synthesised fallback (if a synth exists)
      3. Silent (no crash)

    Call  sound.play("hit")  exactly as before — nothing in game.py changes.
    Background music is handled separately via  sound.start_bgm() / stop_bgm().
    """

    def __init__(self):
        self._sounds: dict[str, pygame.mixer.Sound | None] = {}
        self._enabled    = True
        self._bgm_chan   = None   # dedicated channel for background music
        self._bgm_sound  = None

    # ── Loading ───────────────────────────────────────────────────────────────

    def load(self):
        """Load all sounds.  Must be called after pygame.mixer.init()."""
        for name in list(_SYNTH_MAP.keys()) + ["background_music"]:
            self._sounds[name] = self._load_one(name)

        # Reserve a dedicated channel for BGM (channel 0)
        pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
        self._bgm_chan  = pygame.mixer.Channel(0)
        self._bgm_sound = self._sounds.get("background_music")

    def _load_one(self, name: str) -> "pygame.mixer.Sound | None":
        """Try file first, then synth, then None."""
        # 1. Try file
        for ext in (".wav", ".mp3", ".ogg"):
            path = os.path.join(SOUNDS_DIR, name + ext)
            if os.path.isfile(path):
                try:
                    snd = pygame.mixer.Sound(path)
                    print(f"[SoundManager] Loaded file: {os.path.basename(path)}")
                    return snd
                except Exception as e:
                    print(f"[SoundManager] Could not load '{path}': {e}")

        # 2. Try synth
        fn = _SYNTH_MAP.get(name)
        if fn:
            try:
                return fn()
            except Exception as e:
                print(f"[SoundManager] Could not synthesise '{name}': {e}")

        return None

    # ── Playback ──────────────────────────────────────────────────────────────

    def play(self, name: str, volume: float = 1.0):
        if not self._enabled:
            return
        snd = self._sounds.get(name)
        if snd:
            try:
                snd.set_volume(min(1.0, max(0.0, volume)))
                snd.play()
            except Exception:
                pass

    def start_bgm(self, volume: float = 0.35):
        """Start looping background music on the dedicated channel."""
        if self._bgm_sound and self._bgm_chan and self._enabled:
            self._bgm_sound.set_volume(volume)
            self._bgm_chan.play(self._bgm_sound, loops=-1, fade_ms=1500)

    def stop_bgm(self, fade_ms: int = 1500):
        """Fade out background music."""
        if self._bgm_chan:
            self._bgm_chan.fadeout(fade_ms)

    def toggle(self) -> bool:
        self._enabled = not self._enabled
        if not self._enabled:
            self.stop_bgm(200)
        return self._enabled
