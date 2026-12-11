#!/usr/bin/env python3
"""Package the rendered animation source, inventories and reproducibility notes."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DELIVERY = ROOT / "FINAL_DELIVERY"
PROJECT = DELIVERY / "PROJECT_FILES"
REPORTS = DELIVERY / "REPORTS"
TOOLS = DELIVERY / "PYTHON_TOOLS"


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    shot_rows = rows(ROOT / "production/shot_list.csv")
    frame_rows = rows(ROOT / "production/frame_inventory.csv")
    asset_rows = rows(ROOT / "production/asset_inventory.csv")
    for directory in (PROJECT, REPORTS, TOOLS, DELIVERY / "WORKFLOWS"):
        directory.mkdir(parents=True, exist_ok=True)

    for script in (ROOT / "production/scripts").glob("*.py"):
        shutil.copy2(script, TOOLS / script.name)
        shutil.copy2(script, PROJECT / script.name)
    shutil.copy2(ROOT / "production/requirements.txt", PROJECT / "requirements.txt")
    for source, target in (
        (ROOT / "production/shot_list.csv", REPORTS / "shot_list.csv"),
        (ROOT / "production/frame_inventory.csv", REPORTS / "frame_inventory.csv"),
        (ROOT / "production/asset_inventory.csv", REPORTS / "asset_inventory.csv"),
        (ROOT / "production/environment/install_report.md", REPORTS / "INSTALL_REPORT.md"),
    ):
        shutil.copy2(source, target)

    sequence_counts: Counter[str] = Counter(row["sequence_id"] for row in frame_rows)
    shots_by_id: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in frame_rows:
        shots_by_id[row["shot_id"]].append(row)
    shot_manifest = []
    for shot in shot_rows:
        drawings = shots_by_id[shot["shot_id"]]
        first = int(drawings[0]["frame_index"])
        last = int(drawings[-1]["frame_index"])
        shot_manifest.append({
            "shot_id": shot["shot_id"],
            "storyboard_position": int(shot["storyboard_position"]),
            "sequence_id": shot["sequence_id"],
            "title": shot["title"],
            "reference_asset_order": int(shot["reference_asset_order"]),
            "render_plate_asset_order": int(shot["render_plate_asset_order"]),
            "drawings": len(drawings),
            "first_drawing": first,
            "last_drawing": last,
            "output_first_frame_24fps": (first - 1) * 2 + 1,
            "output_last_frame_24fps": last * 2,
            "narrative_purpose": shot["narrative_purpose"],
            "continuity_requirements": shot["continuity_requirements"],
        })
    video = DELIVERY / "VIDEO/ANIME_SHORT_FINAL_1080P24.mp4"
    manifest = {
        "project_title_fa": "شکاف سرخ",
        "project_title_en": "The Red Rift",
        "project_type": "procedural 2D animation source and image sequence",
        "resolution": {"width": 1920, "height": 1080},
        "output_frame_rate": 24,
        "unique_drawing_rate": 12,
        "duration_seconds": len(frame_rows) / 12,
        "total_unique_drawings": len(frame_rows),
        "animation_method": "Python/Pillow vector pose rig plus independently authored frame effects; frames held on twos; no AI interpolation",
        "opening_caption_fa": "همه‌چیز از اون شب شروع شد",
        "video": {
            "path": "VIDEO/ANIME_SHORT_FINAL_1080P24.mp4",
            "sha256": file_sha(video) if video.is_file() else None,
            "bytes": video.stat().st_size if video.is_file() else None,
        },
        "audio": ["AUDIO/FINAL_MIX.wav", "AUDIO/PROCEDURAL_SCORE.wav", "AUDIO/PROCEDURAL_SFX.wav"],
        "source_artwork_count": len(asset_rows),
        "source_artwork_directory": "../images/ (original gallery; unchanged)",
        "sequence_counts": dict(sequence_counts),
        "frame_inventory": "../REPORTS/frame_inventory.csv",
        "shot_inventory": "../REPORTS/shot_list.csv",
        "asset_inventory": "../REPORTS/asset_inventory.csv",
        "shots": shot_manifest,
    }
    (PROJECT / "project_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    readme = """# The Red Rift — editable production source

This is a locally rendered 2D frame-by-frame short. The source gallery remains in the checkout's `images/` directory. `produce_film.py` is the design/render source; `shot_list.csv` preserves the 37-shot board and `frame_inventory.csv` records every authored drawing.

## Rebuild

From the repository root, install `production/requirements.txt`, provide the FFmpeg/FFprobe binaries described in `../REPORTS/INSTALL_REPORT.md`, then run:

```bash
TERM=dumb production/.venv/bin/python production/scripts/produce_film.py
TERM=dumb production/.venv/bin/python production/scripts/assemble_delivery.py
TERM=dumb production/.venv/bin/python production/scripts/package_project.py
TERM=dumb production/.venv/bin/python production/scripts/quality_control.py
```

There are 576 authored 1920×1080 drawings at 12 drawings per second. The 24-fps MP4 holds each drawing for two frames. No AI frame interpolation is used. The 36 supplied source images are not overwritten.

## Native editing applications

No `.blend` or `.tnz` project is included. Blender's Python module could not import in the available environment due missing X11/GL libraries; OpenToonz was not installed. The editable source is the Python renderer, shot/frame manifests, images and audio stems. This is not a traditional hand-painted cel project.
"""
    (PROJECT / "README.md").write_text(readme, encoding="utf-8")

    seq_lines = [
        "# Production report", "", "*The Red Rift* / شکاف سرخ", "",
        f"- Duration: {len(frame_rows) / 12:.3f} seconds.",
        f"- Shots: {len(shot_rows)}; unique drawings: {len(frame_rows)} at 12/s; output: 24fps.",
        f"- Source images: {len(asset_rows)}; original images remain unchanged.",
        f"- MP4: {'present' if video.is_file() else 'not encoded'}" + (f" ({video.stat().st_size:,} bytes)" if video.is_file() else ""),
        "- Audio: procedural score and SFX, plus stereo final mix at 48 kHz.",
        "- Opening caption: «همه‌چیز از اون شب شروع شد».", "", "## Drawings by sequence", "",
        "| Sequence | Drawings | Output frame range at 24fps |", "|---|---:|---:|",
    ]
    first = 1
    for sequence, count in sequence_counts.items():
        seq_lines.append(f"| {sequence} | {count} | {2 * first - 1}–{2 * (first + count - 1)} |")
        first += count
    seq_lines += ["", "## Native application status", "",
                  "No native Blender `.blend` or OpenToonz `.tnz` was built in this environment; see `INSTALL_REPORT.md`.", ""]
    (REPORTS / "PRODUCTION_REPORT.md").write_text("\n".join(seq_lines), encoding="utf-8")
    print(f"Packaged production source and reports under {DELIVERY}")


if __name__ == "__main__":
    main()
