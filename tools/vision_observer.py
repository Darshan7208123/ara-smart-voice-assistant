"""
ARA On-Demand Vision Observer
Runs ONLY when explicitly asked by the user (never runs continuously):
- Finger counting ("how many fingers am I showing", "count my fingers")
  using MediaPipe HandLandmarker (offline & accurate for 1 or 2 hands) + Gemini Vision fallback.
- Activity & Object Observation ("what am I holding", "what am I doing")
  using Gemini Vision + MediaPipe hand/face context.
- Photo / Selfie Capture ("take a photo", "take a selfie").
"""

import math
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from config.settings import BASE_DIR, OUTPUT_DIR
from core.logger import ara_logger
from tools.camera_service import camera_service
from tools.gemini_agent import gemini_vision, is_available as is_gemini_available

HAND_MODEL_PATH = str(BASE_DIR / "models" / "hand_landmarker.task")
PHOTOS_DIR = OUTPUT_DIR / "photos"
PHOTOS_DIR.mkdir(parents=True, exist_ok=True)


def _dist(a, b) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


class VisionObserver:
    """Strict on-demand visual analyzer for hands, fingers, held objects, and activity."""

    def __init__(self):
        self._lock = threading.Lock()
        self._hand_detector = None

    def _get_hand_detector(self):
        if self._hand_detector is not None:
            return self._hand_detector
        with self._lock:
            if self._hand_detector is not None:
                return self._hand_detector
            try:
                if not os.path.exists(HAND_MODEL_PATH):
                    ara_logger.warning(f"VisionObserver: hand_landmarker.task missing at {HAND_MODEL_PATH}")
                    return None
                from mediapipe.tasks import python as mp_python
                from mediapipe.tasks.python import vision as mp_vision

                base_opts = mp_python.BaseOptions(model_asset_path=HAND_MODEL_PATH)
                opts = mp_vision.HandLandmarkerOptions(
                    base_options=base_opts,
                    num_hands=2,
                    min_hand_detection_confidence=0.20,
                    min_hand_presence_confidence=0.20,
                    min_tracking_confidence=0.20,
                )
                self._hand_detector = mp_vision.HandLandmarker.create_from_options(opts)
                ara_logger.info("VisionObserver: MediaPipe HandLandmarker loaded on-demand.")
                return self._hand_detector
            except Exception as e:
                ara_logger.warning(f"VisionObserver: HandLandmarker init note: {e}")
                return None

    def _grab_live_frame(self) -> Optional[np.ndarray]:
        """Get most recent webcam frame (without interfering with CameraService)."""
        if camera_service.last_frame is not None:
            return camera_service.last_frame.copy()
        try:
            from tools.face_recognizer import face_recognizer
            return face_recognizer.capture_frame()
        except Exception:
            return None

    def analyze_hands(self, frame: np.ndarray) -> Tuple[int, int, Optional[str]]:
        """
        Detect hands and count extended fingers across up to 2 hands.
        Returns (total_fingers, hands_detected, saved_annotated_filename_or_None).
        """
        detector = self._get_hand_detector()
        if detector is None or frame is None:
            return 0, 0, None

        try:
            import mediapipe as mp
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            res = detector.detect(mp_img)

            hands = getattr(res, "hand_landmarks", None) or []
            if not hands:
                # Retry once on contrast/brightness-boosted image for dim or backlit webcams
                boosted = cv2.convertScaleAbs(frame, alpha=1.35, beta=25)
                rgb_b = cv2.cvtColor(boosted, cv2.COLOR_BGR2RGB)
                res = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_b))
                hands = getattr(res, "hand_landmarks", None) or []
            if not hands:
                return 0, 0, None

            total_fingers = 0
            vis = frame.copy()
            h_img, w_img, _ = vis.shape

            for h_idx, lm in enumerate(hands):
                wrist = lm[0]
                mid_mcp = lm[9]
                palm_len = max(0.01, _dist(wrist, mid_mcp))

                fingers_up = 0

                # Orientation-invariant Thumb detection (handles facing palm, 5-finger upright thumb, thumbs-up, and folded-in 4 fingers):
                # Vector from pinky MCP (17) -> index MCP (5) points across the palm toward thumb side
                pw_x = lm[5].x - lm[17].x
                pw_y = lm[5].y - lm[17].y
                pw_norm = max(0.01, math.hypot(pw_x, pw_y))
                outward_proj = ((lm[4].x - lm[5].x) * (pw_x / pw_norm) + (lm[4].y - lm[5].y) * (pw_y / pw_norm)) / palm_len

                thumb_away_from_wrist = _dist(lm[4], wrist) > _dist(lm[3], wrist) * 1.05
                thumb_away_from_pinky = _dist(lm[4], lm[17]) > _dist(lm[2], lm[17]) * 0.98
                thumb_away_from_center = _dist(lm[4], lm[9]) > palm_len * 0.52

                if (outward_proj > 0.10 and thumb_away_from_wrist and thumb_away_from_pinky) or (
                    _dist(lm[4], lm[17]) > _dist(lm[3], lm[17]) * 1.12 and _dist(lm[4], lm[5]) > palm_len * 0.36
                ) or (thumb_away_from_center and thumb_away_from_wrist and _dist(lm[4], lm[5]) > palm_len * 0.48):
                    fingers_up += 1

                # Index (8 vs 6), Middle (12 vs 10), Ring (16 vs 14), Pinky (20 vs 18)
                for tip_i, pip_i in [(8, 6), (12, 10), (16, 14), (20, 18)]:
                    if _dist(lm[tip_i], wrist) > _dist(lm[pip_i], wrist) * 1.08 and _dist(lm[tip_i], wrist) > palm_len * 0.92:
                        fingers_up += 1

                total_fingers += fingers_up

                # Draw clean landmarks on snapshot
                for pt in lm:
                    cx, cy = int(pt.x * w_img), int(pt.y * h_img)
                    cv2.circle(vis, (cx, cy), 3, (0, 240, 255), -1)
                wx, wy = int(wrist.x * w_img), int(wrist.y * h_img)
                cv2.putText(
                    vis,
                    f"Hand {h_idx + 1}: {fingers_up}",
                    (max(10, wx - 40), min(h_img - 15, wy + 25)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 136),
                    2,
                )

            fn = f"ARA_HandObs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            cv2.imwrite(str(PHOTOS_DIR / fn), vis)
            return total_fingers, len(hands), fn
        except Exception as e:
            ara_logger.warning(f"VisionObserver hand analysis error: {e}")
            return 0, 0, None

    def count_fingers(self) -> Tuple[bool, str, str]:
        """
        Count fingers currently shown to the webcam (ONLY called when user asks).
        Returns (ok, short_reply, optional_photo_filename).
        """
        frame = self._grab_live_frame()
        if frame is None:
            return False, "Camera is offline, cannot see your hand.", ""

        total, hands_cnt, snap_fn = self.analyze_hands(frame)
        if hands_cnt > 0:
            word = "finger" if total == 1 else "fingers"
            if hands_cnt == 1:
                return True, f"You are showing {total} {word}.", (snap_fn or "")
            return True, f"You are showing {total} {word} across {hands_cnt} hands.", (snap_fn or "")

        # Gemini Vision fallback if MediaPipe didn't lock onto the hand
        if is_gemini_available():
            try:
                pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                ans = gemini_vision(
                    "Count the exact number of raised fingers the person is showing in this webcam photo. "
                    "Reply in ONE very short sentence (e.g., 'You are showing 3 fingers.'). If no hand is visible, say so.",
                    pil_img,
                )
                if ans and ans.strip():
                    return True, ans.strip(), ""
            except Exception as e:
                ara_logger.debug(f"Gemini finger fallback note: {e}")

        return True, "I don't see your hand clearly. Please hold your hand up in front of the camera.", ""

    def observe_user_activity(self, query: str = "") -> Tuple[bool, str, str]:
        """
        Observe what the user is holding or doing right now (ONLY called when asked).
        Uses Gemini Vision primary + MediaPipe/Face offline fallback.
        """
        frame = self._grab_live_frame()
        if frame is None:
            return False, "Camera is offline, cannot observe right now.", ""

        fn = f"ARA_Obs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        cv2.imwrite(str(PHOTOS_DIR / fn), frame)

        # Primary: Gemini Vision multimodal observation
        if is_gemini_available():
            try:
                pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                prompt = (
                    "Look at the person in this webcam image. "
                    f"User asked: '{query or 'What am I holding or doing?'}'. "
                    "Reply in ONE short, direct sentence (max 15 words) telling clearly what they are holding or doing."
                )
                ans = gemini_vision(prompt, pil_img)
                if ans and ans.strip():
                    return True, ans.strip(), fn
            except Exception as e:
                ara_logger.debug(f"Gemini activity observation fallback: {e}")

        # Offline fallback: combine hand detector + face presence
        total_f, hands_cnt, snap_fn = self.analyze_hands(frame)
        if hands_cnt > 0:
            w = "finger" if total_f == 1 else "fingers"
            return True, f"You have your hand raised showing {total_f} {w}.", (snap_fn or fn)

        faces = camera_service.current_faces or []
        if faces:
            return True, "I see you in front of the camera. Hold up your hand or ask again when AI vision is online.", fn
        return True, "I don't see anyone clearly in front of the camera.", fn

    def capture_photo(self) -> Tuple[bool, str, str]:
        """Capture and save a photo/selfie from the live camera feed."""
        frame = self._grab_live_frame()
        if frame is None:
            return False, "Camera is offline, couldn't take photo.", ""
        fn = f"ARA_Photo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        out_path = PHOTOS_DIR / fn
        cv2.imwrite(str(out_path), frame)
        return True, f"Photo saved.", fn


vision_observer = VisionObserver()
