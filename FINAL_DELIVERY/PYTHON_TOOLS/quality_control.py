#!/usr/bin/env python3
"""Audit rendered drawings, source mapping, WAV audio and final MP4."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import wave
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DELIVERY = ROOT / "FINAL_DELIVERY"
FRAMES_DIR = DELIVERY / "SOURCE_FRAMES" / "ANIMATED_12FPS"
VIDEO = DELIVERY / "VIDEO" / "ANIME_SHORT_FINAL_1080P24.mp4"
AUDIO = DELIVERY / "AUDIO" / "FINAL_MIX.wav"
INVENTORY = ROOT / "production" / "frame_inventory.csv"
SHOT_LIST = ROOT / "production" / "shot_list.csv"
ASSET_INVENTORY = ROOT / "production" / "asset_inventory.csv"
FFMPEG = ROOT / "production" / ".tools" / "npm" / "node_modules" / "@ffmpeg-installer" / "linux-x64" / "ffmpeg"
FFPROBE = ROOT / "production" / ".tools" / "npm" / "node_modules" / "@ffprobe-installer" / "linux-x64" / "ffprobe"
EXPECTED_SEQUENCE_COUNTS = {"S01": 48, "S02": 60, "S03": 72, "S04": 72, "S05": 60, "S06": 60, "S07": 96, "S08": 48, "S09": 60}
EXPECTED_DRAWINGS = sum(EXPECTED_SEQUENCE_COUNTS.values())
EXPECTED_FPS = 24
EXPECTED_DURATION = EXPECTED_DRAWINGS / 12


def file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def add_result(results: list[dict], name: str, ok: bool, details: str) -> None:
    results.append({"name": name, "status": "PASS" if ok else "FAIL", "details": details})


def main() -> None:
    results: list[dict] = []
    inventory_rows = list(csv.DictReader(INVENTORY.open(encoding="utf-8-sig", newline=""))) if INVENTORY.is_file() else []
    add_result(results, "Frame inventory", len(inventory_rows) == EXPECTED_DRAWINGS,
               f"{len(inventory_rows)} rows; expected {EXPECTED_DRAWINGS}")

    sequence_counts: Counter[str] = Counter()
    decoded_hashes: dict[str, set[str]] = defaultdict(set)
    expected_hashes: dict[str, set[str]] = defaultdict(set)
    frame_errors: list[str] = []
    for row in inventory_rows:
        path = ROOT / row["frame_path"]
        seq = row["sequence_id"]
        sequence_counts[seq] += 1
        if not path.is_file():
            frame_errors.append(f"missing {path}")
            continue
        try:
            with Image.open(path) as image:
                image.load()
                if image.size != (1920, 1080):
                    frame_errors.append(f"wrong size {path.name}: {image.size}")
                pixel_hash = hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()
                decoded_hashes[seq].add(pixel_hash)
            if file_sha(path) != row.get("sha256"):
                frame_errors.append(f"file hash mismatch {path.name}")
            if row.get("pixel_sha256") and pixel_hash != row["pixel_sha256"]:
                frame_errors.append(f"decoded pixel hash mismatch {path.name}")
            if row.get("drawing_is_unique") != "yes":
                frame_errors.append(f"not marked unique {path.name}")
            if row.get("pixel_sha256"):
                expected_hashes[seq].add(row["pixel_sha256"])
        except Exception as exc:
            frame_errors.append(f"cannot decode {path.name}: {exc}")
    add_result(results, "All frame files decode at 1920×1080", not frame_errors,
               f"checked {sum(sequence_counts.values())} entries; " + ("; ".join(frame_errors[:8]) or "no decode, size or SHA-256 errors"))

    distinct_errors = []
    for sequence, expected in EXPECTED_SEQUENCE_COUNTS.items():
        count = sequence_counts.get(sequence, 0)
        decoded = len(decoded_hashes.get(sequence, set()))
        indexed = len(expected_hashes.get(sequence, set()))
        if count != expected or decoded != expected or indexed != expected:
            distinct_errors.append(f"{sequence}: count={count}/{expected}, decoded={decoded}/{expected}, inventory={indexed}/{expected}")
    add_result(results, "At least 48 genuinely distinct renderings per sequence", not distinct_errors,
               "; ".join(distinct_errors) if distinct_errors else ", ".join(f"{sequence} {sequence_counts[sequence]} unique drawings" for sequence in EXPECTED_SEQUENCE_COUNTS))

    shot_rows = list(csv.DictReader(SHOT_LIST.open(encoding="utf-8-sig", newline=""))) if SHOT_LIST.is_file() else []
    mapping_ok = len(shot_rows) == 37
    if mapping_ok:
        opening, reprise, blade_insert = shot_rows[0], shot_rows[34], shot_rows[20]
        mapping_ok = (opening["reference_asset_order"] == "35" and reprise["reference_asset_order"] == "35"
                      and opening["render_plate_asset_order"] == "35" and reprise["render_plate_asset_order"] == "35"
                      and blade_insert["render_plate_asset_order"] == "32" and blade_insert["render_crop"] == "none")
    add_result(results, "Storyboard source mapping", mapping_ok,
               "37 shots; SH01 and storyboard position 35 use source item 35; SH21 is the item-32 blade-contact insert" if mapping_ok else "shot count or required source mapping is incorrect")

    asset_rows = list(csv.DictReader(ASSET_INVENTORY.open(encoding="utf-8-sig", newline=""))) if ASSET_INVENTORY.is_file() else []
    source_errors = [row.get("original_path", "unknown") for row in asset_rows
                     if not (ROOT / row["original_path"]).is_file() or file_sha(ROOT / row["original_path"]) != row.get("sha256")]
    add_result(results, "Original source artwork remains unchanged", len(asset_rows) == 36 and not source_errors,
               f"verified {len(asset_rows)} original SHA-256 digests" + (f"; mismatches: {source_errors[:6]}" if source_errors else ""))

    plate_details = []
    plate_ok = True
    for path in (DELIVERY / "BACKGROUND_ASSETS/CLEAN_PLATES/bridge_clean.jpg",
                 DELIVERY / "BACKGROUND_ASSETS/CLEAN_PLATES/patrol_clean.jpg"):
        try:
            with Image.open(path) as image:
                image.verify()
                plate_details.append(f"{path.name} {image.size[0]}×{image.size[1]}")
        except Exception as exc:
            plate_ok = False
            plate_details.append(f"{path.name}: {exc}")
    add_result(results, "Derived clean plates", plate_ok, ", ".join(plate_details))

    cutouts = sorted((DELIVERY / "CHARACTER_ASSETS/SAMURAI_POSE_REFERENCES/CUTOUTS").glob("pose_*.png"))
    alpha_ok = len(cutouts) == 17
    alpha_errors = []
    for path in cutouts:
        try:
            with Image.open(path) as image:
                if image.mode != "RGBA" or image.getchannel("A").getextrema() == (255, 255):
                    alpha_ok = False
                    alpha_errors.append(path.name)
        except Exception as exc:
            alpha_ok = False
            alpha_errors.append(f"{path.name}: {exc}")
    add_result(results, "Pose cutout alpha channels", alpha_ok,
               f"{len(cutouts)} RGBA cutouts" + (f"; flagged {alpha_errors[:8]}" if alpha_errors else "; all have non-opaque alpha ranges"))

    audio_ok = False
    audio_details = "missing audio master"
    if AUDIO.is_file():
        try:
            with wave.open(str(AUDIO), "rb") as reader:
                channels, rate = reader.getnchannels(), reader.getframerate()
                duration = reader.getnframes() / rate
            audio_ok = channels == 2 and rate == 48000 and abs(duration - EXPECTED_DURATION) < 0.02
            audio_details = f"PCM {channels} ch / {rate} Hz / {duration:.3f}s"
        except Exception as exc:
            audio_details = str(exc)
    add_result(results, "Audio master format/duration", audio_ok, audio_details)

    probe_ok = False
    probe_data: dict = {}
    video_details = "missing video or FFprobe"
    if VIDEO.is_file() and FFPROBE.is_file():
        try:
            result = subprocess.run([str(FFPROBE), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(VIDEO)],
                                   check=True, capture_output=True, text=True)
            probe_data = json.loads(result.stdout)
            streams = probe_data.get("streams", [])
            video = next(s for s in streams if s.get("codec_type") == "video")
            audio = next(s for s in streams if s.get("codec_type") == "audio")
            fmt = probe_data.get("format", {})
            duration = float(fmt.get("duration", 0))
            fps = video.get("avg_frame_rate", "0/1")
            numerator, denominator = (int(part) for part in fps.split("/", 1))
            frame_rate = numerator / max(1, denominator)
            frames = int(video.get("nb_frames", "0"))
            probe_ok = (video.get("codec_name") == "h264" and video.get("width") == 1920 and video.get("height") == 1080
                        and abs(frame_rate - EXPECTED_FPS) < 0.01 and frames == EXPECTED_DRAWINGS * 2
                        and audio.get("codec_name") == "aac" and audio.get("sample_rate") == "48000"
                        and audio.get("channels") == 2 and abs(duration - EXPECTED_DURATION) < 0.1)
            video_details = (f"{video.get('codec_name')} {video.get('width')}×{video.get('height')} @ {fps}; {frames} frames / {duration:.3f}s; "
                             f"audio {audio.get('codec_name')} {audio.get('sample_rate')} Hz, {audio.get('channels')} ch; "
                             f"{VIDEO.stat().st_size:,} bytes; SHA-256 {file_sha(VIDEO)}")
        except Exception as exc:
            video_details = f"FFprobe failed: {exc}"
    add_result(results, "Final MP4 streams/metadata", probe_ok, video_details)

    decode_ok = False
    decode_details = "missing video or FFmpeg"
    if VIDEO.is_file() and FFMPEG.is_file():
        try:
            subprocess.run([str(FFMPEG), "-hide_banner", "-v", "error", "-xerror", "-i", str(VIDEO), "-f", "null", "-"],
                           check=True, capture_output=True, text=True)
            decode_ok = True
            decode_details = "full video/audio decode completed with no FFmpeg errors"
        except subprocess.CalledProcessError as exc:
            decode_details = (exc.stderr or str(exc)).strip()[-1200:]
    add_result(results, "Full MP4 decode", decode_ok, decode_details)

    failures = [result for result in results if result["status"] != "PASS"]
    report_dir = DELIVERY / "REPORTS"
    report_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Delivery quality control",
        "",
        "- Title: *The Red Rift* / شکاف سرخ.",
        "- Target: 1920×1080, H.264/AAC, 24fps, 48 seconds.",
        "- Animation: 576 independently authored drawings at 12 drawings/s, held on twos in the 24fps MP4; no AI interpolation.",
        "", "## Automated results", "", "| Check | Status | Details |", "|---|---|---|"]
    for result in results:
        details = result["details"].replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {result['name']} | {result['status']} | {details} |")
    lines += [
        "", "## Visual review and limitations", "",
        "- Reviewed the all-sequences montage and selected S02/S04/S05/S06/S08/S09 sheets, the opening torii, three SH21 insert frames, and both clean plates. This was a spot-check, not a frame-by-frame art review.",
        "- The opening Persian line is ‘همه‌چیز از اون شب شروع شد’; SH01 and storyboard position 35 both use the Walking Past the Torii artwork.",
        "- The action uses a procedural silhouette rig and per-frame effects; this is not traditional hand-painted animation or a native Blender/OpenToonz project.",
        "", f"Overall automated status: **{'PASS' if not failures else 'FAIL'}** ({len(results)-len(failures)}/{len(results)} passed).", ""]
    (report_dir / "QC_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    (report_dir / "QC_REPORT.json").write_text(json.dumps({"results": results, "video_probe": probe_data}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"QC report: {report_dir / 'QC_REPORT.md'}")
    for result in results:
        print(f"{result['status']}: {result['name']} — {result['details']}")
    if failures:
        raise SystemExit(f"{len(failures)} quality-control checks failed")


if __name__ == "__main__":
    main()
