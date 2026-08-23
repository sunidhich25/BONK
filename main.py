#!/usr/bin/env python3

import sys
import traceback


def _fatal(msg: str):
    print("\n" + "*" * 10)
    print("  WHACKER! failed to start")
    print("*" * 10)
    print(msg)
    sys.exit(1)
try:
    import cv2           
    import mediapipe     
    import pygame        
    import numpy         
except ImportError as e:
    _fatal(
        f"Missing dependency: {e}\n"
        "Please install requirements:\n"
        "    pip install -r requirements.txt"
    )
from src.camera import probe_camera

cambool, camstr = probe_camera()
if not cambool:
    print(f"\n[WARNING] Webcam not available: {camstr}")
from src.hand_tracker import HandTracker

tracker = HandTracker()

if cambool:
    opened = tracker.open()
    if not opened:
        print("[WARNING] HandTracker.open() failed launching without hand tracking.")
else:
    opened = False   

from src.game import Game

try:
    game = Game(tracker)
    game.run()
except KeyboardInterrupt:
    print("\nInterrupted by user.")
except Exception:
    traceback.print_exc()
finally:
    tracker.close()
    print(" WHACKER!")
