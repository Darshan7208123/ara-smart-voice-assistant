"""
ARA Dedicated Live Camera & Real-Time Face Recognition Service
Runs independently of the web dashboard.
Automatically initializes laptop webcam, performs real-time face detection with OpenCV YuNet,
extracts SFace embeddings, matches against enrolled multi-user profiles,
and renders real-time colored bounding boxes:
- GOLD: DARSHAN - ADMIN
- GREEN: [NAME] - USER
- RED: UNKNOWN PERSON - GUEST
Encodes optimized MJPEG video stream for live HUD display.
"""

import os
import cv2
import json
import time
import threading
import numpy as np
from typing import Dict, Any, List, Optional, Tuple

from config.settings import BASE_DIR
from storage.database import Database
from core.permissions import security_manager
from core.logger import ara_logger

YUNET_PATH = str(BASE_DIR / "models" / "face_detection_yunet.onnx")
SFACE_PATH = str(BASE_DIR / "models" / "face_recognition_sface.onnx")
COSINE_SIMILARITY_THRESHOLD = 0.36

# Color definitions in BGR (OpenCV format)
COLOR_ADMIN = (0, 215, 255)   # Gold / Yellow
COLOR_USER  = (0, 255, 136)   # Neon Green
COLOR_GUEST = (68, 51, 255)   # Crimson Red

class CameraService:
    """Dedicated background service for webcam capture, face detection, and HUD video streaming."""

    def __init__(self):
        self.db = Database()
        self.detector = None
        self.recognizer = None
        self._init_models()

        self._running = False
        self._camera_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        self.cap = None
        self.is_camera_available = False
        self.camera_error: Optional[str] = None
        
        self.current_faces: List[Dict[str, Any]] = []
        self.last_frame: Optional[np.ndarray] = None
        self._latest_jpeg: Optional[bytes] = None
        self.fps = 0.0
        self.frame_count = 0
        self.last_enrolled_profiles_check = 0.0
        self.cached_profiles: List[Dict[str, Any]] = []

    def _init_models(self):
        """Initialize OpenCV YuNet and SFace ONNX models."""
        try:
            if os.path.exists(YUNET_PATH) and os.path.exists(SFACE_PATH):
                self.detector = cv2.FaceDetectorYN_create(
                    model=YUNET_PATH,
                    config='',
                    input_size=(320, 240),
                    score_threshold=0.6,
                    nms_threshold=0.3,
                    top_k=5000
                )
                self.recognizer = cv2.FaceRecognizerSF_create(
                    model=SFACE_PATH,
                    config=''
                )
                ara_logger.info("CameraService: YuNet & SFace neural network models loaded.")
            else:
                ara_logger.error("CameraService: Face detection/recognition model files missing.")
        except Exception as e:
            ara_logger.error(f"CameraService: Error loading models: {e}")

    def start(self):
        """Start the dedicated camera service thread."""
        with self._lock:
            if self._running:
                return
            self._running = True
            self._camera_thread = threading.Thread(
                target=self._capture_loop,
                daemon=True,
                name="ARA_Camera_Service_Worker"
            )
            self._camera_thread.start()
            ara_logger.info("CameraService: Background service thread started.")

    def stop(self):
        """Stop camera service and release hardware."""
        self._running = False
        if self._camera_thread and self._camera_thread.is_alive():
            self._camera_thread.join(timeout=1.5)
        self._release_camera()

    def retry(self) -> bool:
        """Retry camera connection if it failed previously."""
        self._release_camera()
        return self._open_camera()

    def _is_frame_valid(self, frame: Optional[np.ndarray]) -> bool:
        """Reject dead all-black frames or corrupted RGB static noise from driver contention."""
        if frame is None or not isinstance(frame, np.ndarray) or frame.ndim != 3 or frame.shape[0] < 60 or frame.shape[1] < 60:
            return False
        try:
            # Downsample for fast static/noise sanity check (<0.5 ms)
            small = cv2.resize(frame, (160, 120), interpolation=cv2.INTER_NEAREST)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            std_val = float(gray.std())
            if std_val < 1.8:
                return False
            g_i16 = gray.astype(np.int16)
            h_diff = float(np.abs(np.diff(g_i16, axis=1)).mean())
            v_diff = float(np.abs(np.diff(g_i16, axis=0)).mean())
            # Uncorrelated planar RGB static snow exhibits >45 average pixel-to-pixel jump in both axes
            if h_diff > 45.0 and v_diff > 45.0:
                return False
            return True
        except Exception:
            return False

    def _open_camera(self) -> bool:
        """Attempt to open hardware camera cleanly across Windows backends and validate real frames."""
        self._release_camera()
        candidates = [
            (0, cv2.CAP_DSHOW, None, "DSHOW idx=0"),
            (0, cv2.CAP_DSHOW, cv2.VideoWriter_fourcc(*'MJPG'), "DSHOW idx=0 MJPG"),
            (0, cv2.CAP_MSMF, None, "MSMF idx=0"),
            (0, cv2.CAP_ANY, None, "ANY idx=0"),
            (1, cv2.CAP_DSHOW, None, "DSHOW idx=1"),
        ]
        try:
            for idx, backend, fourcc, label in candidates:
                cap = None
                try:
                    cap = cv2.VideoCapture(idx) if backend == cv2.CAP_ANY else cv2.VideoCapture(idx, backend)
                    if not cap or not cap.isOpened():
                        if cap:
                            cap.release()
                        continue

                    if fourcc is not None:
                        cap.set(cv2.CAP_PROP_FOURCC, fourcc)
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    cap.set(cv2.CAP_PROP_FPS, 30)
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

                    # Warm up and verify actual valid non-static imagery
                    valid_frame = None
                    for _ in range(5):
                        ok, f = cap.read()
                        if ok and self._is_frame_valid(f):
                            valid_frame = f
                            break
                        time.sleep(0.05)

                    if valid_frame is not None:
                        self.cap = cap
                        self.is_camera_available = True
                        self.camera_error = None
                        ara_logger.info(f"CameraService: Laptop webcam initialized cleanly via {label}.")
                        return True
                    else:
                        ara_logger.warning(f"CameraService: Candidate {label} yielded empty/corrupt frames; trying fallback.")
                        cap.release()
                except Exception as cand_err:
                    ara_logger.debug(f"CameraService: Candidate {label} failed: {cand_err}")
                    try:
                        if cap:
                            cap.release()
                    except Exception:
                        pass

            self.is_camera_available = False
            self.camera_error = "Webcam busy (close duplicate ARA/camera app) or unavailable."
            ara_logger.warning("CameraService: All webcam backend candidates failed or returned corrupt frames.")
            return False
        except Exception as e:
            self.is_camera_available = False
            self.camera_error = str(e)
            ara_logger.error(f"CameraService: Error opening camera: {e}")
            return False

    def _release_camera(self):
        """Release hardware webcam safely."""
        try:
            if self.cap:
                self.cap.release()
                self.cap = None
        except Exception:
            pass
        self.is_camera_available = False

    def _get_enrolled_profiles(self) -> List[Dict[str, Any]]:
        """Cache enrolled face profiles (single or multi-photo samples) for fast comparison."""
        now = time.time()
        if now - self.last_enrolled_profiles_check < 3.0 and self.cached_profiles:
            return self.cached_profiles

        profiles = []
        try:
            from tools.face_recognizer import parse_embedding_vectors
            raw_profiles = self.db.get_face_profiles()
            for p in raw_profiles:
                try:
                    vectors = parse_embedding_vectors(p.get("embedding_json", ""))
                    if vectors:
                        profiles.append({
                            "name": p["name"],
                            "role": p["role"].upper(),
                            "embeddings": vectors
                        })
                except Exception:
                    continue
            self.cached_profiles = profiles
            self.last_enrolled_profiles_check = now
        except Exception as e:
            ara_logger.error(f"CameraService: Error reading enrolled profiles: {e}")
        return profiles

    def _capture_loop(self):
        """Continuous video capture, detection, labeling, and MJPEG encoding loop."""
        self._open_camera()

        fps_start = time.time()
        fps_counter = 0
        corrupt_streak = 0

        while self._running:
            if not self.is_camera_available:
                # Generate HUD standby placeholder frame
                frame = self._render_standby_frame()
                self._encode_frame(frame)
                time.sleep(0.5)
                # Try reconnecting every 5 seconds
                if time.time() - fps_start > 5.0:
                    fps_start = time.time()
                    self._open_camera()
                    corrupt_streak = 0
                continue

            try:
                ret, frame = self.cap.read()
                if not ret or frame is None or not self._is_frame_valid(frame):
                    corrupt_streak += 1
                    if corrupt_streak >= 8:
                        ara_logger.warning("CameraService: Corrupt/dropped frame streak detected; resetting camera device.")
                        self.camera_error = "Reinitializing camera stream..."
                        self._release_camera()
                        corrupt_streak = 0
                    time.sleep(0.15)
                    continue
                corrupt_streak = 0

                # Flip horizontally for natural mirror display
                frame = cv2.flip(frame, 1)
                h, w, _ = frame.shape

                # Face detection and recognition
                annotated_frame = self._process_frame_detections(frame, w, h)
                self.last_frame = frame.copy()

                # FPS calculation
                fps_counter += 1
                if time.time() - fps_start >= 1.0:
                    self.fps = round(fps_counter / (time.time() - fps_start), 1)
                    fps_counter = 0
                    fps_start = time.time()

                # Overlay HUD telemetry banner
                self._render_hud_overlay(annotated_frame, w, h)

                # Encode to JPEG for MJPEG stream
                self._encode_frame(annotated_frame)

                # Regulate to ~30 FPS
                time.sleep(0.015)

            except Exception as e:
                ara_logger.error(f"CameraService: Frame processing error: {e}", exc_info=True)
                time.sleep(0.1)

        self._release_camera()

    def _process_frame_detections(self, frame: np.ndarray, w: int, h: int) -> np.ndarray:
        """Run YuNet face detection and draw real-time colored bounding boxes."""
        display_frame = frame.copy()
        if self.detector is None or self.recognizer is None:
            return display_frame

        try:
            # Resize detector input size to match frame dimensions
            self.detector.setInputSize((w, h))
            _, faces = self.detector.detect(frame)

            detected_list = []
            enrolled = self._get_enrolled_profiles()

            if faces is not None and len(faces) > 0:
                for face in faces:
                    x, y, box_w, box_h = int(face[0]), int(face[1]), int(face[2]), int(face[3])
                    # Ensure coordinates are inside frame boundaries
                    x = max(0, x)
                    y = max(0, y)
                    box_w = min(w - x, box_w)
                    box_h = min(h - y, box_h)

                    if box_w < 20 or box_h < 20:
                        continue

                    # Extract face feature embedding via SFace
                    aligned = self.recognizer.alignCrop(frame, face)
                    feat = self.recognizer.feature(aligned)
                    feat_norm = np.linalg.norm(feat)
                    if feat_norm > 0:
                        feat /= feat_norm

                    # Compare against all enrolled profiles using cosine similarity
                    best_match_name = "UNKNOWN PERSON"
                    best_match_role = "GUEST"
                    best_score = -1.0

                    for p in enrolled:
                        for emb in p.get("embeddings", []):
                            sim = float(self.recognizer.match(feat, emb, cv2.FaceRecognizerSF_FR_COSINE))
                            if sim > best_score:
                                best_score = sim
                                if sim >= COSINE_SIMILARITY_THRESHOLD:
                                    best_match_name = p["name"]
                                    best_match_role = p["role"]

                    # Determine box color based on role
                    if best_match_role == "ADMIN":
                        box_color = COLOR_ADMIN # Gold
                    elif best_match_role == "USER":
                        box_color = COLOR_USER  # Green
                    else:
                        box_color = COLOR_GUEST # Red

                    # Draw futuristic styled bounding box with corner accents
                    self._draw_futuristic_box(display_frame, x, y, box_w, box_h, box_color, best_match_name, best_match_role)

                    detected_list.append({
                        "name": best_match_name,
                        "role": best_match_role,
                        "confidence": float(best_score) if best_score > 0 else 0.0,
                        "box": [x, y, box_w, box_h]
                    })

            self.current_faces = detected_list

            # Update active user session in security_manager
            self._update_session_user(detected_list)

        except Exception as e:
            ara_logger.debug(f"CameraService: Detection note: {e}")

        return display_frame

    def _draw_futuristic_box(self, img: np.ndarray, x: int, y: int, w: int, h: int, color: Tuple[int, int, int], name: str, role: str):
        """Draw bounding box with corner brackets and futuristic ARA name/role badge."""
        # 1. Main outer border
        cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)

        # 2. Corner brackets (futuristic HUD look)
        corner_len = min(22, w // 4, h // 4)
        thickness = 4
        # Top-Left
        cv2.line(img, (x, y), (x + corner_len, y), color, thickness)
        cv2.line(img, (x, y), (x, y + corner_len), color, thickness)
        # Top-Right
        cv2.line(img, (x + w, y), (x + w - corner_len, y), color, thickness)
        cv2.line(img, (x + w, y), (x + w, y + corner_len), color, thickness)
        # Bottom-Left
        cv2.line(img, (x, y + h), (x + corner_len, y + h), color, thickness)
        cv2.line(img, (x, y + h), (x, y + h - corner_len), color, thickness)
        # Bottom-Right
        cv2.line(img, (x + w, y + h), (x + w - corner_len, y + h), color, thickness)
        cv2.line(img, (x + w, y + h), (x + w, y + h - corner_len), color, thickness)

        # 3. Name & Role Header Pill above or below bounding box
        label_name = name.upper()
        label_role = role.upper()
        
        banner_h = 38
        banner_y1 = max(0, y - banner_h)
        banner_y2 = y if y >= banner_h else y + banner_h

        # Semi-transparent dark background for text readability
        overlay = img.copy()
        cv2.rectangle(overlay, (x, banner_y1), (x + max(160, w), banner_y2), (5, 15, 30), -1)
        cv2.addWeighted(overlay, 0.75, img, 0.25, 0, img)

        # Top border on banner
        cv2.line(img, (x, banner_y1), (x + max(160, w), banner_y1), color, 1)

        # Name text (White)
        cv2.putText(img, label_name, (x + 8, banner_y1 + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 2)
        # Role text (Color-coded)
        cv2.putText(img, label_role, (x + 8, banner_y1 + 32), cv2.FONT_HERSHEY_SIMPLEX, 0.44, color, 2)

    def _render_hud_overlay(self, img: np.ndarray, w: int, h: int):
        """Draw HUD status watermark and telemetry data."""
        # Top status banner
        people_count = len(self.current_faces)
        status_text = f"CAM: ACTIVE | {self.fps} FPS | DETECTED: {people_count}"
        cv2.putText(img, status_text, (14, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 240, 255), 1)

        # If anyone is detected, display their name in top-right
        if self.current_faces:
            lead = self.current_faces[0]
            lead_text = f"TARGET: {lead['name']} [{lead['role']}]"
            cv2.putText(img, lead_text, (w - 240, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 136), 1)

    def _render_standby_frame(self) -> np.ndarray:
        """Generate futuristic standby graphics when physical camera is unavailable."""
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # Background cyber grid lines
        for y in range(0, 480, 40):
            cv2.line(frame, (0, y), (640, y), (10, 30, 50), 1)
        for x in range(0, 640, 40):
            cv2.line(frame, (x, 0), (x, 480), (10, 30, 50), 1)

        # Central scanning circle
        cv2.circle(frame, (320, 210), 80, (0, 180, 240), 1)
        cv2.circle(frame, (320, 210), 50, (0, 120, 180), 1)
        cv2.circle(frame, (320, 210), 4, (0, 240, 255), -1)

        # Warning / Info text
        cv2.putText(frame, "ARA OPTICAL CORE — STANDBY", (175, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 240, 255), 2)
        cv2.putText(frame, "CAMERA HARDWARE CONNECTING / RETRYING...", (115, 230), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 255, 136), 1)
        
        err_msg = self.camera_error or "DirectShow device initialization pending."
        cv2.putText(frame, f"STATUS: {err_msg[:50]}", (120, 340), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (100, 160, 200), 1)
        return frame

    def _encode_frame(self, frame: np.ndarray):
        """Encode frame to JPEG bytes for MJPEG streaming."""
        try:
            _, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            self._latest_jpeg = buffer.tobytes()
        except Exception:
            pass

    def _update_session_user(self, detected_faces: List[Dict[str, Any]]):
        """Update active session identity in security_manager based on visual presence."""
        if not detected_faces:
            return

        # If ONLY 1 person is recognized, automatically track that person
        recognized = [f for f in detected_faces if f["role"] in ("ADMIN", "USER")]
        if len(recognized) == 1:
            f = recognized[0]
            security_manager.set_current_user(f["name"], f["role"], "camera_live")
            u = self.db.get_user_by_name(f["name"])
            uid = u["user_id"] if u else ("user_darshan" if f["role"] == "ADMIN" else None)
            if uid:
                self.db.update_user_activity(uid)
            return

        # If multiple people (e.g., Admin + User) are visible on screen simultaneously:
        # keep the current explicit/prior speaker if they are still on screen, else Admin -> User.
        if len(recognized) > 1:
            cur_name = (security_manager.current_name or "").lower()
            for f in recognized:
                if f["name"].lower() == cur_name:
                    return
            for f in recognized:
                if f["role"] == "ADMIN":
                    security_manager.set_current_user(f["name"], "ADMIN", "camera_live")
                    self.db.update_user_activity("user_darshan")
                    return
            f = recognized[0]
            security_manager.set_current_user(f["name"], f["role"], "camera_live")
            return

        # Only unrecognized faces visible: do not demote active console admin
        if security_manager.current_role != "ADMIN":
            security_manager.set_current_user("Unknown Person", "GUEST", "camera_unrecognized")

    def get_visible_identity_summary(self) -> Dict[str, Any]:
        """Return detailed multi-user awareness of everyone currently visible on screen."""
        faces = list(self.current_faces or [])
        recognized = [f for f in faces if f.get("role") in ("ADMIN", "USER")]
        guests = [f for f in faces if f.get("role") == "GUEST"]
        return {
            "total": len(faces),
            "recognized": recognized,
            "guests": guests,
            "multiple_users": len(faces) > 1,
            "active_user": security_manager.get_current_user(),
        }

    def capture_face_embedding(self) -> Tuple[bool, Optional[np.ndarray], str]:
        """Capture facial embedding from current frame for immediate voice registration."""
        if self.last_frame is None or self.detector is None or self.recognizer is None:
            return False, None, "No active camera frame available."

        try:
            frame = self.last_frame.copy()
            h, w, _ = frame.shape
            self.detector.setInputSize((w, h))
            _, faces = self.detector.detect(frame)
            if faces is None or len(faces) == 0:
                return False, None, "No face detected in front of camera."

            face = faces[0]
            aligned = self.recognizer.alignCrop(frame, face)
            feat = self.recognizer.feature(aligned)
            norm = np.linalg.norm(feat)
            if norm > 0:
                feat /= norm
            return True, feat, "Face embedding captured successfully."
        except Exception as e:
            return False, None, f"Biometric capture error: {e}"

    def get_status(self) -> Dict[str, Any]:
        """Return real-time camera telemetry and detected people."""
        return {
            "is_active": self.is_camera_available,
            "fps": self.fps,
            "error": self.camera_error,
            "detected_count": len(self.current_faces),
            "faces": self.current_faces
        }

    def generate_mjpeg(self):
        """Yield MJPEG multipart stream chunks for HTTP response."""
        while self._running:
            if self._latest_jpeg:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + self._latest_jpeg + b'\r\n')
            time.sleep(0.033) # ~30 FPS

# Singleton instance
camera_service = CameraService()
