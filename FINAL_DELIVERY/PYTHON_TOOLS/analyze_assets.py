#!/usr/bin/env python3
"""Read-only audit of the supplied artwork; copies exact originals into delivery."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[2]
IMAGE_DIR = ROOT / "images"
META = ROOT / "metadata.json"
INVENTORY = ROOT / "production" / "asset_inventory.csv"
ORIGINALS = ROOT / "FINAL_DELIVERY" / "SOURCE_FRAMES" / "ORIGINALS"
CONTACT = ROOT / "FINAL_DELIVERY" / "CONTACT_SHEETS" / "SOURCE_ASSET_INVENTORY.jpg"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def get_font(size: int):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def main() -> None:
    metadata = json.loads(META.read_text(encoding="utf-8"))
    items = metadata["images"]
    source_files = sorted(IMAGE_DIR.iterdir(), key=lambda p: int(p.name.split("-", 1)[0]))
    if len(items) != len(source_files):
        raise RuntimeError(f"metadata has {len(items)} entries, images/ has {len(source_files)} files")

    ORIGINALS.mkdir(parents=True, exist_ok=True)
    for support_file in (ROOT / "README.txt", ROOT / "metadata.csv", META):
        shutil.copy2(support_file, ORIGINALS / support_file.name)

    columns, cell_w, cell_h, label_h = 6, 320, 180, 42
    rows = (len(source_files) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_w, rows * (cell_h + label_h)), (16, 20, 30))
    draw = ImageDraw.Draw(sheet)
    font = get_font(18)
    small_font = get_font(12)
    fields = [
        "asset_id", "title_fa", "title_en", "chapter", "description", "tags",
        "original_path", "file_bytes", "format", "pixel_width", "pixel_height",
        "metadata_width", "metadata_height", "aspect_ratio", "mode", "sha256",
        "license_status",
    ]
    with INVENTORY.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for i, (item, source) in enumerate(zip(items, source_files), start=1):
            if not source.is_file():
                raise FileNotFoundError(source)
            shutil.copy2(source, ORIGINALS / source.name)
            with Image.open(source) as image:
                width, height = image.size
                fmt, mode = image.format or "unknown", image.mode
                preview = ImageOps.contain(image.convert("RGB"), (cell_w - 8, cell_h - 8), Image.Resampling.LANCZOS)
            x, y = ((i - 1) % columns) * cell_w, ((i - 1) // columns) * (cell_h + label_h)
            px, py = x + (cell_w - preview.width) // 2, y + (cell_h - preview.height) // 2
            sheet.paste(preview, (px, py))
            title = str(item.get("title_en", item.get("slug", source.name)))
            draw.rectangle((x, y + cell_h, x + cell_w - 1, y + cell_h + label_h - 1), fill=(24, 30, 42))
            draw.text((x + 8, y + cell_h + 5), f"{i:02d}  {title[:34]}", font=font, fill=(240, 235, 220))
            draw.text((x + 8, y + cell_h + 27), f"{source.name}  |  {width}×{height}", font=small_font, fill=(150, 170, 190))
            writer.writerow({
                "asset_id": f"A{i:02d}",
                "title_fa": item.get("title", ""),
                "title_en": item.get("title_en", ""),
                "chapter": item.get("chapter", ""),
                "description": item.get("description", ""),
                "tags": " | ".join(item.get("tags", [])) if isinstance(item.get("tags", []), list) else item.get("tags", ""),
                "original_path": f"images/{source.name}",
                "file_bytes": source.stat().st_size,
                "format": fmt,
                "pixel_width": width,
                "pixel_height": height,
                "metadata_width": item.get("width", ""),
                "metadata_height": item.get("height", ""),
                "aspect_ratio": f"{width / height:.6f}",
                "mode": mode,
                "sha256": digest(source),
                "license_status": "Repository-supplied; separate license not located in checkout",
            })
    CONTACT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(CONTACT, quality=88, optimize=True)
    print(f"Inventoried {len(source_files)} original images; copied without modification to {ORIGINALS}")
    print(f"Wrote {INVENTORY} and {CONTACT}")


if __name__ == "__main__":
    main()
