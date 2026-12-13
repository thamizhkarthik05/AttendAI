"""Regression tests for camera settings persistence, source parsing, and CameraWorker."""

from pathlib import Path
import time
import pytest

import main
from services.camera_service import CameraWorker
from services.settings_service import (
    CAMERA_DISPLAY_TO_TYPE,
    PROCESSING_WIDTH_OPTIONS,
    THEME_DISPLAY_TO_VALUE,
    AppSettings,
    SettingsService,
)


def test_display_name_mappings() -> None:
    assert CAMERA_DISPLAY_TO_TYPE["Built-in Webcam"] == "local"
    assert CAMERA_DISPLAY_TO_TYPE["External USB Camera"] == "local"
    assert CAMERA_DISPLAY_TO_TYPE["Smartphone / IP Camera (HTTP)"] == "ip_stream"
    assert CAMERA_DISPLAY_TO_TYPE["Network Camera (RTSP)"] == "ip_stream"
    assert PROCESSING_WIDTH_OPTIONS["640 pixels — Recommended"] == 640
    assert THEME_DISPLAY_TO_VALUE["Dark Mode"] == "Dark"


def test_rtsp_and_http_camera_source_parsing() -> None:
    assert main.parse_camera_source("0") == 0
    assert main.parse_camera_source("http://192.168.1.4:8080/video") == "http://192.168.1.4:8080/video"
    assert main.parse_camera_source("rtsp://192.168.1.10:554/stream") == "rtsp://192.168.1.10:554/stream"


def test_settings_persistence_and_no_webcam_fallback(tmp_path: Path) -> None:
    svc = SettingsService(settings_path=tmp_path / "local_settings.json")
    saved = AppSettings(
        camera_type="ip_stream",
        camera_index=0,
        camera_url="http://192.168.1.4:8080/video",
        target_frame_width=640,
    )
    svc.save(saved)

    reloaded = svc.load()
    assert reloaded.camera_type == "ip_stream"
    assert reloaded.get_camera_source() == "http://192.168.1.4:8080/video"

    invalid = AppSettings(camera_type="ip_stream", camera_url="")
    with pytest.raises(ValueError):
        invalid.get_camera_source()


def test_camera_worker_failure_and_repeated_start_stop(monkeypatch) -> None:
    def fail_open(source):
        raise RuntimeError(f"Cannot open {source}")

    monkeypatch.setattr("services.camera_service.open_camera", fail_open)
    worker = CameraWorker(source="http://127.0.0.1:8080/video")
    worker.start()
    time.sleep(0.1)
    packet = worker.frame_queue.get(timeout=1.0)
    assert packet.error is not None
    assert "Cannot open" in packet.error
    worker.stop()
    assert worker.is_running() is False

    # Repeated start/stop should not raise
    worker.start()
    worker.stop()
    assert worker.is_running() is False
