"""Bounded local picture sampling. Motion proposes candidates; it does not accept them."""

import base64
from pathlib import Path
import subprocess
import shutil
import re
import threading

import cv2
import numpy as np


def settings_screen(image: str) -> bool:
    """Reject recognizable calibration menus even when a VLM likes their background.

    Tesseract is an optional second check; the structured scene classifier also
    rejects menus. Ordinary gameplay HUD text alone does not trigger this gate.
    """
    binary = shutil.which("tesseract")
    if not binary:
        return False
    try:
        raw = base64.b64decode(image, validate=True)
        frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return False
        # VLM thumbnails make small menu headings too small for reliable OCR.
        frame = cv2.resize(frame, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        ok, encoded = cv2.imencode(".png", frame)
        if not ok:
            return False
        result = subprocess.run([binary, "stdin", "stdout", "--psm", "11"], input=encoded.tobytes(),
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return False
    if result.returncode:
        return False
    text = re.sub(r"[^a-z]", "", result.stdout.decode(errors="replace").lower())
    return ("hdrcalibration" in text or "uitextsize" in text
            or sum(label in text for label in ("maxbrightness", "blacklevels", "paperwhite")) >= 2)


def motion_samples(path: Path, duration: float) -> list[tuple[float, float]]:
    """Stream one tiny frame per two seconds without retaining source frames."""
    width, height = 160, 90
    process = subprocess.Popen([
        "ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-t", str(duration),
        "-an", "-vf", f"fps=1/2,scale={width}:{height},format=gray",
        "-f", "rawvideo", "-",
    ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    timer = threading.Timer(1800, process.kill)
    timer.daemon = True
    timer.start()
    samples: list[tuple[float, float]] = []
    previous = None
    try:
        assert process.stdout is not None
        while True:
            raw = process.stdout.read(width * height)
            if not raw:
                break
            if len(raw) != width * height:
                raise ValueError("Visual scan returned an incomplete frame.")
            frame = np.frombuffer(raw, dtype=np.uint8).astype(np.int16)
            score = float(np.abs(frame - previous).mean()) if previous is not None else 0.0
            samples.append((len(samples) * 2.0, score))
            previous = frame
        if process.wait() != 0:
            raise ValueError("Visual scan failed. Check that FFmpeg can decode this video.")
    finally:
        timer.cancel()
        if process.poll() is None:
            process.kill()
        process.wait()
        if process.stdout:
            process.stdout.close()
    if not samples:
        raise ValueError("Visual detection needs a video track, not audio alone.")
    return samples


def visual_proposals(samples: list[tuple[float, float]], duration: float, limit: int = 48) -> list[float]:
    """Spread attention across the source; include quieter moments as well as motion peaks."""
    if not samples or duration <= 0 or limit <= 0:
        return []
    # Two proposals per region: its motion peak and its midpoint. This avoids
    # spending the entire vision budget on one sustained chase or fast camera.
    regions = max(1, min(limit // 2, int(duration // 30) + 1))
    proposals: list[float] = []
    for index in range(regions):
        start, end = duration * index / regions, duration * (index + 1) / regions
        region = [(t, score) for t, score in samples if start <= t < end]
        for at in ([max(region, key=lambda item: item[1])[0]] if region else []) + [(start + end) / 2]:
            if all(abs(at - existing) >= 8 for existing in proposals):
                proposals.append(at)
    return sorted(proposals[:limit])


def moment_frames(path: Path, at: float, duration: float) -> tuple[list[str], list[float]]:
    """Six chronological JPEGs around an event, at most 512 pixels on the long side."""
    capture = cv2.VideoCapture(str(path))
    images: list[str] = []
    times = sorted({round(max(0, min(duration - 0.1, at + offset)), 2) for offset in (-6, -3, 0, 3, 6, 9)})
    try:
        for second in times:
            capture.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
            ok, frame = capture.read()
            if not ok:
                raise ValueError("Could not read a frame for visual detection.")
            height, width = frame.shape[:2]
            scale = min(1, 512 / max(width, height))
            frame = cv2.resize(frame, (max(1, round(width * scale)), max(1, round(height * scale))))
            ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if not ok:
                raise ValueError("Could not prepare a frame for visual detection.")
            images.append(base64.b64encode(encoded.tobytes()).decode("ascii"))
    finally:
        capture.release()
    return images, times
