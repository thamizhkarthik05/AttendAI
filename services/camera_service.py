"""Background camera capture and recognition worker with bounded queue."""

from dataclasses import dataclass
import logging
import queue
import threading
import time
import cv2
import numpy as np

import config
from face_recognition_engine import FaceMatchResult, FaceRecognitionEngine
from main import open_camera, resize_frame

logger = logging.getLogger(__name__)


@dataclass
class FramePacket:
    """A processed or preview frame delivered from the camera worker to the GUI."""

    frame_bgr: np.ndarray
    matches: list[FaceMatchResult]
    fps: float
    error: str | None = None
    source_size: tuple[int, int] | None = None
    processed_size: tuple[int, int] | None = None
    connect_time_ms: float | None = None


class CameraWorker:
    """Runs VideoCapture (and optional recognition) in a background thread."""

    def __init__(
        self,
        source: int | str,
        target_width: int = config.TARGET_FRAME_WIDTH,
        engine: FaceRecognitionEngine | None = None,
        process_every_n: int = config.PROCESS_EVERY_N_FRAMES,
        open_timeout_ms: int = config.CAMERA_OPEN_TIMEOUT_MS,
        read_timeout_ms: int = config.CAMERA_READ_TIMEOUT_MS,
    ) -> None:
        self.source = source
        self.target_width = target_width
        self.engine = engine
        self.process_every_n = max(1, process_every_n)
        self.open_timeout_ms = open_timeout_ms
        self.read_timeout_ms = read_timeout_ms

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.frame_queue: queue.Queue[FramePacket] = queue.Queue(maxsize=2)
        self._lock = threading.Lock()
        self._running = False

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def start(self) -> None:
        """Start the background capture thread."""
        with self._lock:
            if self._running:
                raise RuntimeError("Camera worker is already running.")
            self._stop_event.clear()
            self._running = True
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 3.0) -> None:
        """Signal the worker to stop and wait up to timeout seconds."""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        with self._lock:
            self._running = False
            self._thread = None

    def _put_latest(self, packet: FramePacket) -> None:
        """Insert packet into bounded queue, dropping oldest if full."""
        while self.frame_queue.full():
            try:
                self.frame_queue.get_nowait()
            except queue.Empty:
                break
        try:
            self.frame_queue.put_nowait(packet)
        except queue.Full:
            pass

    def _run(self) -> None:
        cap: cv2.VideoCapture | None = None
        try:
            t0 = time.monotonic()
            cap = open_camera(self.source)
            connect_ms = (time.monotonic() - t0) * 1000.0
            frame_idx = 0
            last_matches: list[FaceMatchResult] = []
            fps_start = time.monotonic()
            fps_frames = 0
            current_fps = 0.0

            while not self._stop_event.is_set():
                ret, raw_frame = cap.read()
                if not ret or raw_frame is None:
                    self._put_latest(
                        FramePacket(
                            frame_bgr=np.zeros((10, 10, 3), dtype=np.uint8),
                            matches=[],
                            fps=0.0,
                            error="Camera disconnected or failed to deliver frame.",
                        )
                    )
                    break

                raw_h, raw_w = raw_frame.shape[:2]
                frame = resize_frame(raw_frame, self.target_width)
                proc_h, proc_w = frame.shape[:2]
                frame_idx += 1
                fps_frames += 1
                elapsed = time.monotonic() - fps_start
                if elapsed >= 1.0:
                    current_fps = fps_frames / elapsed
                    fps_frames = 0
                    fps_start = time.monotonic()

                if self.engine is not None and (frame_idx % self.process_every_n == 0):
                    last_matches = self.engine.detect_and_recognize(frame)

                self._put_latest(
                    FramePacket(
                        frame_bgr=frame,
                        matches=list(last_matches),
                        fps=current_fps,
                        source_size=(raw_w, raw_h),
                        processed_size=(proc_w, proc_h),
                        connect_time_ms=connect_ms,
                    )
                )
        except Exception as exc:
            logger.error("Camera worker error: %s", exc)
            self._put_latest(
                FramePacket(
                    frame_bgr=np.zeros((10, 10, 3), dtype=np.uint8),
                    matches=[],
                    fps=0.0,
                    error=str(exc),
                )
            )
        finally:
            if cap is not None:
                cap.release()
            with self._lock:
                self._running = False
