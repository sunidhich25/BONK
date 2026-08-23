
import time
import cv2
import mediapipe as mp
import numpy as np

from src.config import (
    MODEL_PATH, CAM_INDEX, CAM_W, CAM_H,
    MIRROR_CAM, HAMMER_LANDMARK,
    SCREEN_W, SCREEN_H,
    HAMMER_SMOOTH_ALPHA,
    GRID_LEFT,
)


class HandTracker:

    def __init__(self):
        self.cap          = None
        self.landmarker   = None
        self._frame_count = 0
        self._start_ts    = None

        
        self.hand_visible    = False
        self.hammer_pos      = None   
        self.hammer_pos_raw  = None   
        self.all_landmarks   = []     
        self.cam_frame_bgr   = None

        
        self._ema_x: float | None = None
        self._ema_y: float | None = None

        
        self.cam_display_x = 0
        self.cam_display_y = (SCREEN_H - CAM_H) // 2
        self.cam_display_w = CAM_W
        self.cam_display_h = CAM_H

    def open(self) -> bool:
        self.cap = cv2.VideoCapture(CAM_INDEX)
        if not self.cap.isOpened():
            return False
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_W)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        import time as _time
        for _ in range(20):
            ret, frame = self.cap.read()
            if ret and frame is not None and frame.size > 0:
                break
            _time.sleep(0.05)

        BaseOptions           = mp.tasks.BaseOptions
        HandLandmarker        = mp.tasks.vision.HandLandmarker
        HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
        VisionRunningMode     = mp.tasks.vision.RunningMode

        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=VisionRunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        try:
            self.landmarker = HandLandmarker.create_from_options(options)
        except Exception as e:
            print(f"[HandTracker] MediaPipe init failed: {e}")
            self.cap.release()
            self.cap = None
            return False

        self._start_ts    = time.monotonic()
        self._frame_count = 0
        return True

    def close(self):
        if self.cap:
            self.cap.release()
        if self.landmarker:
            self.landmarker.close()

    def update(self) -> bool:
        if self.cap is None or not self.cap.isOpened():
            return False

        ret, frame = self.cap.read()
        if not ret:
            return False

        if MIRROR_CAM:
            frame = cv2.flip(frame, 1)

        self.cam_frame_bgr = frame
        h, w = frame.shape[:2]

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image  = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

        elapsed_ms = int((time.monotonic() - self._start_ts) * 1000)
        result     = self.landmarker.detect_for_video(mp_image, elapsed_ms)
        self._frame_count += 1

        # Reset
        self.hand_visible   = False
        self.hammer_pos_raw = None
        self.all_landmarks  = []

        if result.hand_landmarks:
            self.hand_visible = True
            hand = result.hand_landmarks[0]

            for lm in hand:
                self.all_landmarks.append((int(lm.x * w), int(lm.y * h)))

            tip   = hand[HAMMER_LANDMARK]
            cam_x = int(tip.x * w)
            cam_y = int(tip.y * h)
            sx, sy = self.cam_to_screen(cam_x, cam_y)

            self.hammer_pos_raw = (sx, sy)

            # ── EMA smoother ──────────────────────────────────────────────────
            # New position = α * raw + (1-α) * previous
            α = HAMMER_SMOOTH_ALPHA
            if self._ema_x is None:
                self._ema_x, self._ema_y = float(sx), float(sy)
            else:
                self._ema_x = α * sx + (1 - α) * self._ema_x
                self._ema_y = α * sy + (1 - α) * self._ema_y

            self.hammer_pos = (int(self._ema_x), int(self._ema_y))
        else:
            # Hand lost — reset EMA so it doesn't drift when hand reappears
            self._ema_x = None
            self._ema_y = None
            self.hammer_pos = None

        return True


    def cam_to_screen(self, cam_x: int, cam_y: int):
        norm_x   = cam_x / CAM_W
        norm_y   = cam_y / CAM_H
        screen_x = int(norm_x * SCREEN_W)
        screen_y = int(norm_y * SCREEN_H)
        return screen_x, screen_y
    def get_pygame_surface(self):
        if self.cam_frame_bgr is None:
            return None
        import pygame
        frame_rgb = cv2.cvtColor(self.cam_frame_bgr, cv2.COLOR_BGR2RGB)
        if frame_rgb.shape[1] != self.cam_display_w or frame_rgb.shape[0] != self.cam_display_h:
            frame_rgb = cv2.resize(frame_rgb, (self.cam_display_w, self.cam_display_h))
        return pygame.surfarray.make_surface(np.transpose(frame_rgb, (1, 0, 2)))
