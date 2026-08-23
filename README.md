# 🔨 BONK! — Whack-a-Mole with Hand Tracking

A live, webcam-powered Whack-a-Mole game built for college orientation demos.
Move your **real hand** to smash moles. No controllers needed.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![MediaPipe](https://img.shields.io/badge/MediaPipe-1.0+-green)
![Pygame](https://img.shields.io/badge/Pygame-2.6+-orange)

---

## 🗂️ Project Structure

```
BONK/
├── main.py                  # Entry point — run this!
├── requirements.txt         # Python dependencies
├── hand_landmarker.task     # MediaPipe model file
├── src/
│   ├── config.py            # All tunable constants (grid, timing, colours)
│   ├── camera.py            # Webcam pre-flight probe
│   ├── hand_tracker.py      # MediaPipe wrapper + coordinate conversion
│   ├── hole.py              # Hole data model + 3×3 grid builder
│   ├── mole.py              # Mole state machine + collision detection
│   ├── effects.py           # Particles, screen flash, floating text
│   ├── sound_manager.py     # Procedural audio synthesis (no audio files!)
│   ├── ui.py                # All Pygame drawing routines
│   └── game.py              # Core game loop + state machine
└── assets/
    ├── images/              # (empty — graphics drawn programmatically)
    ├── sounds/              # (empty — audio synthesised at runtime)
    └── fonts/               # (optional custom fonts)
```

---

## 🚀 Quick Start

```bash
# 1. Clone / navigate to the project
cd BONK

# 2. Create and activate a virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # macOS / Linux
# venv\Scripts\activate.bat     # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the game
python main.py
```

> **Needs `hand_landmarker.task`** in the project root.  
> Download from: https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task

---

## 🎮 How to Play

| Action | Effect |
|--------|--------|
| **Show open hand** | Activates hand tracking |
| **Make a FIST** | Start / Restart the game |
| **Move hand over a mole** | BONK it! |
| **M** | Toggle mute |
| **Q / SPACE** | Quit / keyboard start (for testing) |

The game lasts **60 seconds**. Hit as many moles as possible!

---

## 🏗️ Architecture

### How OpenCV and Pygame Work Together

These two libraries use **different rendering surfaces** — they can't share a window:

- **OpenCV** (`cv2`) handles **webcam I/O only**. It reads raw frames via `VideoCapture`, converts them to RGB, and feeds them to MediaPipe. It never opens its own window.
- **Pygame** owns the **game window** exclusively. The webcam frame is converted from a NumPy array to a `pygame.Surface` via `pygame.surfarray.make_surface()` and blitted onto the game canvas each frame.

```
Webcam → OpenCV (BGR frame) → numpy flip → MediaPipe → landmarks
                           ↘ pygame.surfarray.make_surface() → blit to screen
```

### MediaPipe Hand Tracking

We use the **new Tasks API** (`mp.tasks.vision.HandLandmarker`) in `VIDEO` mode:

```python
options = HandLandmarkerOptions(
    base_options=BaseOptions(model_asset_path="hand_landmarker.task"),
    running_mode=VisionRunningMode.VIDEO,   # VIDEO = timestamps, not realtime
    num_hands=1,
)
```

VIDEO mode requires a **monotonically-increasing timestamp** (in ms). We compute this from `time.monotonic()`. This is more reliable than LIVE_STREAM mode for single-threaded games.

The model returns **21 landmarks** per hand in **normalised coordinates** `[0, 1]`:

```
Landmark 0  = Wrist
Landmark 4  = Thumb tip
Landmark 8  = Index finger tip   ← used as hammer tip
Landmark 12 = Middle finger tip
Landmark 16 = Ring finger tip
Landmark 20 = Pinky tip
```

### Coordinate Conversion (Camera → Screen)

The webcam captures at `640×480` but the Pygame screen is `1280×720`. The camera feed is displayed on the **left** portion of the screen, but the moles live on the **right**. If we only mapped hand coords to the camera strip, players couldn't reach moles on the right.

**Solution:** Map the full normalised `[0,1]` range to the **full screen** width/height:

```python
def cam_to_screen(self, cam_x, cam_y):
    norm_x   = cam_x / CAM_W      # 0..1
    norm_y   = cam_y / CAM_H      # 0..1
    screen_x = int(norm_x * SCREEN_W)   # 0..1280
    screen_y = int(norm_y * SCREEN_H)   # 0..720
    return screen_x, screen_y
```

This means moving your hand left/right sweeps the **entire screen width**, not just the camera strip.

### Collision Detection

Simple **circular hit-box** — fast and accurate enough for a real-time game:

```python
def check_hit(self, hx, hy):
    if self.state != Mole.VISIBLE:
        return False
    dist = math.hypot(hx - self.hole.x, hy - self.hole.y)
    return dist <= MOLE_RADIUS      # default: 55 px
```

Only registered when the mole is fully visible (`state == VISIBLE`). The mole must have fully emerged from the hole — you can't hit a mole that's still rising.

### Fist Gesture (Start / Restart)

We measure the **mean Euclidean distance** from the wrist (landmark 0) to all five fingertips (4, 8, 12, 16, 20) in normalised coordinates. Open hand = large distance; closed fist = small distance:

```
FIST_THRESHOLD = 0.27   (normalised units)
FIST_FRAMES    = 8      (must hold fist for N consecutive frames)
```

A **hysteresis** mechanism (`OPEN_FRAMES = 10`) prevents accidental double-triggers.

### Procedural Audio (No Audio Files)

All sounds are synthesised at runtime using NumPy:

| Sound | Technique |
|-------|-----------|
| `hit` | Rising sine chirp (200→1000 Hz sweep) |
| `miss` | Descending sine tone with exp decay |
| `big_hit` | 4-note ascending arpeggio (C-E-G-C) |
| `game_over` | Descending minor arpeggio |
| `appear` | Frequency-decaying sine burst |
| `countdown` | Short 880 Hz sine pulse |

The NumPy float array is converted to a stereo int16 array and passed to `pygame.sndarray.make_sound()`.

---

## ⚙️ Configuration (src/config.py)

Key values you can tweak:

| Constant | Default | Description |
|----------|---------|-------------|
| `GAME_DURATION` | `60` | Game length in seconds |
| `MOLE_SHOW_TIME_INITIAL` | `2.5` | Starting mole visibility time |
| `MOLE_SHOW_TIME_MIN` | `0.9` | Minimum mole time at max difficulty |
| `DIFFICULTY_INCREASE_EVERY` | `10` | Hits before difficulty increases |
| `MOLE_RADIUS` | `55` | Hit detection radius (pixels) |
| `HAMMER_LANDMARK` | `8` | Index finger tip (change to `0` for wrist) |
| `CAM_INDEX` | `0` | Webcam index (try `1` or `2` if needed) |
| `FIST_THRESHOLD` | `0.27` | Fist sensitivity (lower = harder to trigger) |

---

## 🩹 Troubleshooting

| Problem | Fix |
|---------|-----|
| Black screen / no cam | Check `CAM_INDEX` in `config.py` |
| Hand not tracked | Make sure `hand_landmarker.task` is in project root |
| Hammer jumps around | Ensure good lighting; avoid dark backgrounds |
| Slow performance | Lower `FPS` in `config.py` or reduce `PARTICLE_COUNT` |
| Audio glitches | Run `pygame.mixer.quit()` then `init()` with larger `buffer` |
| "No module named X" | Re-run `pip install -r requirements.txt` inside the venv |

---

## 📦 Dependencies

| Package | Purpose |
|---------|---------|
| `mediapipe` | Hand landmark detection model |
| `opencv-python` | Webcam capture, image colour conversion |
| `pygame` | Window, rendering, event loop, audio |
| `numpy` | Array maths, audio synthesis, surface conversion |
