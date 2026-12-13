"""Automated tests for camera source parsing, connection handling, and frame resizing."""

import numpy as np
import pytest

import main


class _FakeCapture:
    """Minimal mock of cv2.VideoCapture for testing camera initialization and cleanup."""

    def __init__(self, opened: bool, read_ok: bool) -> None:
        self._opened = opened
        self._read_ok = read_ok
        self.released = False

    def isOpened(self) -> bool:
        return self._opened

    def set(self, prop_id: int, value: float) -> bool:
        return True

    def read(self):
        if self._read_ok:
            return True, np.zeros((1080, 1920, 3), dtype=np.uint8)
        return False, None

    def release(self) -> None:
        self.released = True


def test_parse_integer_camera_source() -> None:
    """Integer camera index string is parsed to int."""
    assert main.parse_camera_source("0") == 0
    assert main.parse_camera_source(" 1 ") == 1


def test_parse_url_camera_source() -> None:
    """HTTP/RTSP stream URL is preserved as a string."""
    url = "http://192.168.1.50:8080/video"
    assert main.parse_camera_source(url) == url


def test_parse_invalid_camera_source() -> None:
    """Invalid camera source raises ValueError."""
    with pytest.raises(ValueError):
        main.parse_camera_source("not_a_camera")


def test_camera_connection_failure_and_cleanup(monkeypatch) -> None:
    """Failed camera open or failed initial read raises RuntimeError and releases resource."""
    fake_unopened = _FakeCapture(opened=False, read_ok=False)
    monkeypatch.setattr(main.cv2, "VideoCapture", lambda *args, **kwargs: fake_unopened)

    with pytest.raises(RuntimeError):
        main.open_camera("http://127.0.0.1:8080/video")
    assert fake_unopened.released is True

    fake_no_frame = _FakeCapture(opened=True, read_ok=False)
    monkeypatch.setattr(main.cv2, "VideoCapture", lambda *args, **kwargs: fake_no_frame)

    with pytest.raises(RuntimeError):
        main.open_camera(0)
    assert fake_no_frame.released is True


def test_resize_frame_preserves_aspect_ratio() -> None:
    """1920x1080 frame resizes to 640x360."""
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    resized = main.resize_frame(frame, target_width=640)
    assert resized.shape == (360, 640, 3)
