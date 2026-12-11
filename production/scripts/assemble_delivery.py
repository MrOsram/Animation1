#!/usr/bin/env python3
"""Encode the approved 12-drawing/s WebP sequence and WAV mix as 24-fps MP4."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DELIVERY = ROOT / "FINAL_DELIVERY"
FRAME_DIR = DELIVERY / "SOURCE_FRAMES" / "ANIMATED_12FPS"
AUDIO = DELIVERY / "AUDIO" / "FINAL_MIX.wav"
VIDEO_DIR = DELIVERY / "VIDEO"
VIDEO = VIDEO_DIR / "ANIME_SHORT_FINAL_1080P24.mp4"
PROBE_JSON = VIDEO_DIR / "VIDEO_PROBE.json"
FFMPEG = ROOT / "production" / ".tools" / "npm" / "node_modules" / "@ffmpeg-installer" / "linux-x64" / "ffmpeg"
FFPROBE = ROOT / "production" / ".tools" / "npm" / "node_modules" / "@ffprobe-installer" / "linux-x64" / "ffprobe"
DRAW_FPS = 12
OUTPUT_FPS = 24
DRAWINGS = 576
OUTPUT_FRAMES = DRAWINGS * (OUTPUT_FPS // DRAW_FPS)
DURATION = DRAWINGS / DRAW_FPS


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    frames = sorted(FRAME_DIR.glob("frame_*.webp"))
    if len(frames) != DRAWINGS:
        raise RuntimeError(f"Expected {DRAWINGS} WebP drawings; found {len(frames)}")
    if not AUDIO.is_file():
        raise FileNotFoundError(AUDIO)
    if not FFMPEG.is_file() or not FFPROBE.is_file():
        raise FileNotFoundError("Install @ffmpeg-installer/linux-x64 and @ffprobe-installer/linux-x64 under production/.tools/npm")
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    command = [
        str(FFMPEG), "-hide_banner", "-y", "-loglevel", "warning",
        "-framerate", str(DRAW_FPS), "-start_number", "1",
        "-i", str(FRAME_DIR / "frame_%06d.webp"), "-i", str(AUDIO),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", f"fps={OUTPUT_FPS}:start_time=0:round=near",
        "-frames:v", str(OUTPUT_FRAMES), "-vsync", "1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-profile:v", "high", "-level:v", "4.1", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-t", f"{DURATION:.3f}", "-movflags", "+faststart",
        "-metadata", "title=The Red Rift — Moon over the Sleeping City",
        "-metadata", "comment=12 authored drawings per second, held on twos at 24 fps; no AI interpolation",
        str(VIDEO),
    ]
    print("Encoding final MP4 with local FFmpeg...")
    subprocess.run(command, check=True)
    probe = subprocess.run(
        [str(FFPROBE), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(VIDEO)],
        check=True, capture_output=True, text=True,
    )
    data = json.loads(probe.stdout)
    PROBE_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Video: {VIDEO}")
    print(f"Bytes: {VIDEO.stat().st_size}; SHA-256: {sha256(VIDEO)}")
    print(f"Expected: {OUTPUT_FRAMES} frames at {OUTPUT_FPS} fps, {DURATION:.3f} seconds")


if __name__ == "__main__":
    main()
