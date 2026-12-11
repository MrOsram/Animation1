#!/usr/bin/env python3
"""Extract inspected individual pose references and high-contrast cutouts.

The supplied sheet is never animated as one image. Each crop is separately
thresholded into a silhouette cutout for pose-reference use; these cutouts are
key poses only, not 48 unique hand-drawn drawings.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "images" / "26-06-samurai-chase-sequence.webp"
OUT = ROOT / "FINAL_DELIVERY" / "CHARACTER_ASSETS" / "SAMURAI_POSE_REFERENCES"
CUTOUTS = OUT / "CUTOUTS"
CONTACT = ROOT / "FINAL_DELIVERY" / "CONTACT_SHEETS" / "SAMURAI_INDIVIDUAL_POSES.jpg"
CUTOUT_CONTACT = ROOT / "FINAL_DELIVERY" / "CONTACT_SHEETS" / "SAMURAI_POSE_CUTOUTS.jpg"
# Coordinates were reviewed against the 1600 x 900 source. Lower-row crops stop
# above the shared black ground line; each box targets one principal silhouette.
POSES = [
    (1, (75, 92, 210, 294), "walk / draw"),
    (2, (252, 108, 414, 297), "ready stance"),
    (3, (432, 112, 630, 300), "low run"),
    (4, (628, 104, 847, 300), "forward slash"),
    (5, (860, 72, 1082, 301), "jump slash"),
    (6, (1082, 102, 1300, 300), "recovery run"),
    (7, (1326, 142, 1542, 301), "low attack"),
    (8, (28, 390, 260, 576), "sprint"),
    (9, (267, 413, 446, 575), "crouch"),
    (10, (452, 403, 716, 578), "lunge"),
    (11, (804, 403, 1035, 578), "running slash"),
    (12, (1152, 407, 1399, 577), "walk / guard"),
    (13, (0, 700, 257, 880), "low run"),
    (14, (319, 691, 621, 880), "ground slash"),
    (15, (604, 674, 891, 875), "leap"),
    (16, (875, 711, 1169, 880), "fall / roll"),
    (17, (1161, 720, 1473, 880), "landing / recovery"),
]


def get_font(size: int):
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(font_path, size=size) if Path(font_path).exists() else ImageFont.load_default()


def extract_cutout(crop: Image.Image, number: int) -> Image.Image:
    rgb = np.asarray(crop.convert("RGB"))
    # Silhouettes in the supplied key-pose sheet are near-black; a color ceiling
    # threshold retains their cloak/weapon shapes while excluding moonlit scenery.
    mask = (rgb.max(axis=2) < 50).astype(np.uint8)
    # The lower bands are the common ground/horizon, not character drawings.
    trim = 8 if number <= 7 else (18 if number <= 12 else 17)
    mask[max(0, mask.shape[0]-trim):, :] = 0
    count, labels, stats, centers = cv2.connectedComponentsWithStats(mask, 8)
    comps = []
    for label in range(1, count):
        x, y, w, h, area = [int(v) for v in stats[label]]
        if area >= 90 and h >= 22:
            comps.append((area, label, x, y, w, h))
    if not comps:
        raise RuntimeError(f"No silhouette found in pose {number}")
    comps.sort(reverse=True)
    area, main_label, x, y, w, h = comps[0]
    kept = np.zeros_like(mask, dtype=np.uint8)
    # Keep the main silhouette and nearby detached katana/cape elements; discard
    # unrelated figures at the edge of neighboring cells.
    for a, label, x2, y2, w2, h2 in comps:
        near = (x2 <= x+w+24 and x2+w2 >= x-24 and y2 <= y+h+24 and y2+h2 >= y-24)
        if label == main_label or (near and a >= 120):
            kept[labels == label] = 255
    # Slight antialiasing makes enlarged silhouette edges less stair-stepped.
    alpha = cv2.GaussianBlur(kept, (3, 3), 0.7)
    rgba = np.zeros((rgb.shape[0], rgb.shape[1], 4), dtype=np.uint8)
    rgba[:, :, :3] = np.array([8, 12, 20], dtype=np.uint8)
    rgba[:, :, 3] = alpha
    cutout = Image.fromarray(rgba, "RGBA")
    bbox = cutout.getbbox()
    if bbox:
        cutout = cutout.crop(bbox)
    return cutout


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CUTOUTS.mkdir(parents=True, exist_ok=True)
    CONTACT.parent.mkdir(parents=True, exist_ok=True)
    image = Image.open(SOURCE).convert("RGB")
    if image.size != (1600, 900):
        raise RuntimeError(f"Unexpected source size: {image.size}")
    thumb_w, thumb_h, label_h, cols = 360, 190, 40, 4
    rows = (len(POSES) + cols - 1) // cols
    original_sheet = Image.new("RGB", (cols*thumb_w, rows*(thumb_h+label_h)), (22,27,37))
    cutout_sheet = Image.new("RGB", (cols*thumb_w, rows*(thumb_h+label_h)), (22,27,37))
    for number, box, label in POSES:
        crop = image.crop(box)
        crop.save(OUT / f"pose_{number:02d}.png", optimize=True)
        cutout = extract_cutout(crop, number)
        cutout.save(CUTOUTS / f"pose_{number:02d}.png", optimize=True)
        thumb = ImageOps.contain(crop, (thumb_w-8, thumb_h-8), Image.Resampling.LANCZOS)
        alpha_thumb = cutout.copy()
        alpha_thumb.thumbnail((thumb_w-20, thumb_h-12), Image.Resampling.LANCZOS)
        col, row = (number-1)%cols, (number-1)//cols
        x, y = col*thumb_w, row*(thumb_h+label_h)
        original_sheet.paste(thumb,(x+(thumb_w-thumb.width)//2,y+(thumb_h-thumb.height)//2))
        checker=Image.new("RGB",alpha_thumb.size,(213,214,211))
        checker.paste(alpha_thumb,(0,0),alpha_thumb)
        cutout_sheet.paste(checker,(x+(thumb_w-checker.width)//2,y+(thumb_h-checker.height)//2))
        for target in (original_sheet,cutout_sheet):
            d=ImageDraw.Draw(target)
            d.rectangle((x,y+thumb_h,x+thumb_w-1,y+thumb_h+label_h-1),fill=(32,39,52))
            d.text((x+8,y+thumb_h+10),f"P{number:02d}  {label}",font=get_font(16),fill=(241,234,216))
    original_sheet.save(CONTACT,quality=90,optimize=True)
    cutout_sheet.save(CUTOUT_CONTACT,quality=90,optimize=True)
    print(f"Extracted {len(POSES)} individual crops and {len(POSES)} silhouette cutouts")
    print(f"Original pose reference crops: {OUT}")
    print(f"Transparent cutouts: {CUTOUTS}")
    print(f"Contacts: {CONTACT} / {CUTOUT_CONTACT}")


if __name__ == "__main__":
    main()
