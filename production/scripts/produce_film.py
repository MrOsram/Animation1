#!/usr/bin/env python3
"""Render a compact, source-led 2D anime short from locally available material.

The source plates remain untouched. Motion is authored as a deterministic 2D
pose rig plus per-frame FX (not AI interpolation). The rig is deliberately
silhouette-led to stay close to the repository's samurai/chiaroscuro references.
Run --preview first, then run with no arguments for the full 12-drawing/s output.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[2]
IMG_DIR = ROOT / "images"
META_PATH = ROOT / "metadata.json"
DELIVERY = ROOT / "FINAL_DELIVERY"
FRAMES_DIR = DELIVERY / "SOURCE_FRAMES" / "ANIMATED_12FPS"
CONTACT_DIR = DELIVERY / "CONTACT_SHEETS"
AUDIO_DIR = DELIVERY / "AUDIO"
CHAR_DIR = DELIVERY / "CHARACTER_ASSETS"
WORK = ROOT / "production" / "work"
W, H = 1920, 1080
DRAW_FPS = 12
OUTPUT_FPS = 24

# Source-gallery item number -> board order. Item 35 is deliberately used twice:
# shot 01 is the requested opening motif; shot 35 is the required reprise.
# The source chase sheet (item 26) is a pose reference only; the rendered plate
# for that shot is item 25 and the character is newly drawn by the pose rig.
SHOT_ROWS = [
    (35, "Opening threshold", "A lone ronin passes the torii; establish the moon, water and red maple motif.", "Torii path", "Ronin", "wide, eye-level", "slow lateral walk; camera drifts left", "held profile; cloak and hem respond to wind", "maple leaves cross foreground; water rings expand", "cold moon blue with a narrow warm rim", "leaves, mist, water ripples", "weight on back foot; gaze toward gate", "weight transfers to front foot; exits frame-left", "Keep the original torii composition legible; do not add a logo or title card."),
    (14, "The rift opens", "Two separated figures reach across a red dimensional wound.", "Rift / broken plain", "Boy, girl", "wide, low angle", "slow push toward the rift", "boy braces and reaches; girl leans back against the pull", "vortex arcs rotate; stones begin to lift", "crimson backlight against near-black silhouettes", "rift rings, debris, red afterimage", "hands separated by a small gap", "fingertips nearly meet", "Keep left/right screen direction: the boy stays left, the girl and rift stay right."),
    (15, "Pulled into the void", "The girl is drawn into the vortex; the rescue becomes urgent.", "Rift / void", "Girl, boy", "medium-wide, canted", "short accelerating push", "girl's torso and hair stream toward the rift; boy reaches after her", "shards spiral inward; smoke curls reverse direction", "red edge light, blacks retained", "spinning fragments, turbulence, light streaks", "girl's arm reaches back", "hand disappears into the red aperture", "Use the supplied image as reference; do not invent a rescue outcome here."),
    (17, "System awakening", "The boy's fear shifts into a supernatural interface awakening.", "Black / red void", "Boy", "extreme close-up", "subtle push-in", "eye tracks; breath catches; shoulders tense", "screen-space scan sweeps across the face", "red eye pulse over black", "eye glow, scanline, controlled glitch", "unfocused eye", "eye locks toward the off-screen signal", "Preserve the source face and text; no face replacement."),
    (18, "Unknown dimension", "The system diagnoses an unknown dimension.", "System warning", "Boy / interface", "graphic insert", "brief impact shake", "interface flickers in three beats", "horizontal noise bands slide at unequal speeds", "red warning on black", "glitch slices, chromatic offsets", "stable warning frame", "signal tears, then resolves", "Retain the original system wording; do not invent extra UI copy."),
    (19, "The first red signal", "A red eye confirms that something is watching from the other side.", "Broken moon plain", "Boy", "close-up", "short rack-like push", "pupil contracts; head turns toward the threat", "embers and dust drift behind", "cold blue-grey with a small red core", "eye flare, suspended grit", "profile in shadow", "chin lifts; eye catches the red light", "Keep the single red eye consistent with the reference frame."),
    (20, "Save her", "A quest arrives, turning shock into a clear objective.", "System alert", "Boy / interface", "insert", "locked composition with one micro-jolt", "the alert frame snaps into focus", "red scanlines travel behind the panel", "black, red and restrained white", "alert glow, scanline", "panel dark", "panel peaks at full intensity", "Use only wording already visible in the source asset."),
    (13, "The reach", "The boy commits to the rescue, reaching into the burning distance.", "Burning temple / smoke", "Boy", "medium, over-shoulder", "small forward track", "arm extends; knees flex; torso pitches forward", "embers move against the smoke", "orange fire behind a dark figure", "arm echo, embers, smoke", "hand drawn back", "fingers open at full reach", "This is a rescue intention, not proof that the girl is saved."),
    (21, "A warrior beneath the red moon", "The rescue objective is echoed by a lone warrior facing the fortress.", "Moon ridge", "Ronin", "extreme wide, low angle", "slow tilt toward the moon", "cape settles; the warrior squares his shoulders", "clouds slide below the fortress", "red moon rim, deep charcoal", "mist, drifting standards", "still silhouette", "ready stance", "The boy/ronin identity is not explicitly established in the source; preserve ambiguity."),
    (22, "An eye in the shadows", "The entity watches through a narrow slit of darkness.", "Maple-shadowed temple", "Entity", "extreme close-up", "controlled push to the visible eye", "lid narrows; eye glints once", "maple fragments drift through the slit", "gold reflection against black", "eye glint, hair tendrils", "eye half hidden", "eye fully visible for one beat", "Use one eye only in this insert; reserve the full face for the reveal."),
    (9, "The red-eyed entity", "Reveal the antagonist's face and connect it to the rift's red energy.", "Dead red mountains", "Entity", "close-up, slightly low", "slow push, then hold", "eyes pulse; grin remains unnervingly still", "smoke and root-like strands move", "red backlight, face in shadow", "tendrils, eye glow, ash", "face concealed by hair", "both red rings catch light", "Keep the two-ring eye design and jagged hair stable."),
    (21, "Across the bridge", "The ronin enters the moon bridge and begins the pursuit.", "Moon bridge", "Ronin", "wide, central perspective", "tracking forward", "measured walk becomes a run", "gates and maple leaves layer in depth", "silver moon with blue fog", "leaves, cloth, mist", "heel planted", "stride lengthens", "The bridge remains the same route in the following fortress shots."),
    (23, "Approach to the fortress", "The target fortress is established before the fight.", "Fortress ridge", "Ronin", "wide, low angle", "slow push on the cliff edge", "head lifts; hand settles on the hilt", "flags sway; fog layers drift", "gold moon behind dark roofs", "flag motion, fog", "back to camera", "weight forward on the cliff", "Keep fortress and moon screen positions consistent with the preceding bridge."),
    (24, "Katana and castle", "The blade becomes a visual line toward the castle.", "Fortress overlook", "Ronin", "over-the-shoulder", "short blade-led pan", "wrist rotates; katana catches a thin highlight", "maple branch moves at frame edge", "cool steel / warm moon", "blade glint, falling leaves", "katana low", "blade levels toward the keep", "Do not change blade hand or direction across the ensuing action."),
    (26, "The chase poses", "Translate the supplied chase sheet into an actual animated action, using its individual poses as references.", "Moon bridge / ground", "Ronin", "wide tracking", "fast lateral track", "run, draw, lunge, jump and land; cape overlaps the body", "leaves sweep across lens; distant moon remains stable", "gold sky against black silhouette", "pose-rig, cape follow-through, dust", "ready stance", "low landing recovery", "The 17 individual crops are references only; the full contact sheet is never animated as one picture."),
    (27, "The patrol", "The ronin reads the opposing line before striking.", "Shallow lake", "Ronin, patrol", "wide, eye-level", "slow push through negative space", "ronin advances; guards set their spears", "reflection ripples; banners sway", "blue-silver moonlight", "ripples, banners, mist", "two lines hold distance", "ronin closes one body-length", "Preserve the left-to-right approach and keep the patrol on the right."),
    (28, "Hunter walking toward patrol", "The hunter accepts the risk and closes the gap.", "Patrol approach", "Ronin, patrol", "over-the-shoulder", "tracking in behind the ronin", "coat and hair trail; sword remains low", "flags move in one wind direction", "cold blue-grey", "coat overlap, wind, distant embers", "measured step", "forward foot plants", "Use the same hat, coat silhouette and blade hand as the previous shots."),
    (29, "First lunge", "A clear anticipation-to-attack beat begins the combat.", "Shallow lake", "Ronin, guard", "medium-wide, low", "rapid lateral push", "compress, push off, extend the blade", "water lifts from the front foot", "moon-blue key with white blade edge", "anticipation, splash, speed lines", "weight compressed", "blade reaches the attack line", "Readability first: one attack direction, one target, stable screen axis."),
    (30, "Low stance blade arc", "The ronin's low sweep opens the guard line.", "Shallow lake", "Ronin, patrol", "low wide", "pan with the blade", "hips rotate; knees stay bent; robe follows late", "water spray trails the arc", "cold blue with a narrow white arc", "sword arc, spray, maple", "blade pulled back", "arc completes; shoulders continue past hips", "The body follows the blade; no teleporting or instant pose swap."),
    (31, "Clash beneath the moon", "A second blade blocks the slash and produces a readable impact.", "Moon lake / torii", "Ronin, guard", "wide two-shot", "brief camera jolt at contact", "guard braces; ronin absorbs impact through the shoulder", "water rings expand from both stances", "white spark against misty grey", "impact spark, recoil, ripples", "blades approaching", "arms recoil from contact", "Maintain the same left/right combat axis as SH18-SH19."),
    (32, "Blades meet", "The impact is isolated in an extreme action insert.", "Blade close-up", "Ronin, guard", "extreme close-up", "micro push at impact", "hands flex; blades vibrate and separate", "sparks arc out and fade", "silver-white flash, red leaf accent", "spark burst, blade vibration", "one frame before contact", "blades separate by a hand-width", "This is a cutaway, not a replacement for the larger combat beat."),
    (33, "Leaping strike", "A patrol fighter jumps; the ronin evades and turns beneath the attack.", "Torii / lake", "Ronin, guard", "wide, low angle", "tilt up then recover", "guard rises; ronin drops and turns", "maple leaves cross the jump path", "moon backlight, dark silhouettes", "jump, cape overlap, leaves", "guard loads knees", "guard reaches apex; ronin pivots", "The airborne sword stays clear of the ronin's head and hands."),
    (34, "Full-moon slash", "The ronin's full rotation resolves as a bright circular blade trail.", "Open lake", "Ronin", "wide, centered", "short arc-follow", "torso turns through; sword and coat follow through", "circle of spray/embers completes behind the blade", "white crescent against red-grey moon", "circular trail, sparks", "shoulders pre-turn", "feet settle; sword lowers", "Use one continuous circular arc, not random slashes."),
    (36, "Aftermath", "Violence falls away; the ronin stands alone among the fallen banners.", "Battlefield", "Ronin", "wide, low", "slow pull back", "breathing settles; blade drops to a safe low guard", "mist drifts across still water", "desaturated moonlight", "fog, small residual sparks", "blade down; knees soft", "still silhouette", "Do not imply graphic injury; preserve the source's quiet aftermath."),
    (1, "Moon over the sleeping city", "Establish the cold, mostly quiet city before the first interior light appears.", "Sleeping city", "Environment", "ultra-wide", "slow pan across skyline", "no new character action", "low smoke creeps along the roofs", "cold blue night with isolated warm points", "haze, sparse embers", "city cool and still", "first hint of warmth in the skyline", "Keep image order 1→2→3→4→5→6 without reversing the fire progression."),
    (2, "One window lit", "The fire begins from within a home, not as a city-wide blast.", "Sleeping city", "Environment", "wide insert", "short pan toward the lit tower", "no new character action", "window light flickers; one ember drifts", "cool night / warm interior", "window flicker, ember", "single warm window", "warmth reaches the roofline", "Keep the moon and skyline anchor consistent."),
    (3, "Flames climb the pagoda", "Flames travel upward through the middle pagoda.", "Pagoda district", "Environment", "wide", "tilt from lower roof to upper roof", "no new character action", "flame tongues rise; smoke thickens", "blue recedes as orange grows", "flame cels, smoke columns", "lower fire", "upper eaves catch", "This is the first sustained exterior fire; do not jump ahead to total destruction."),
    (4, "Burning from within", "Interior fire reaches the roofline and begins to spread.", "Right-hand tower", "Environment", "wide", "pan toward the right tower", "no new character action", "windows pulse; roof fire advances", "orange windows against smoky red", "window light, embers", "interior glow", "roof edge catches", "Continue the same city damage pattern from SH26."),
    (5, "Columns of smoke", "Smoke obscures the moon and interrupts the skyline.", "City center", "Environment", "ultra-wide", "slow pull back", "no new character action", "smoke columns rise at different rates", "moon dims behind smoke", "layered smoke, ash", "moon still visible", "moon mostly occluded", "Keep buildings fixed; smoke layers animate independently."),
    (6, "The city consumed", "The fire reaches its peak and the city is almost entirely obscured.", "Burning city", "Environment", "ultra-wide", "gentle shake under the collapse beat", "no new character action", "embers cross lens; flame light pulses", "fire becomes the dominant source", "embers, flame flicker, debris", "silhouettes readable", "foreground darkens under smoke", "Final stage of the ordered six-image fire progression."),
    (7, "Companions in the burning city", "The boy and girl face the destruction; grief becomes a decision to return.", "Overlook above city", "Boy, girl", "medium-wide, rear three-quarter", "slow push toward the fire", "shoulders drop; one head turns toward the other", "flags and hair move in the same wind", "red moon and orange fire, figures near-black", "embers, torn banner", "both face the city", "their silhouettes settle side-by-side", "Use the source as the emotional endpoint of the fire passage."),
    (8, "Burning castle", "The fortress is now fully consumed, tying the combat to the city's collapse.", "Fortress / torii", "Boy, girl", "wide, low", "slow tilt from silhouettes to roofline", "the pair hold their ground", "flames climb roofs; moon filters through smoke", "high orange / black contrast", "fire, smoke, torn flags", "castle lit from below", "smoke hides the upper roof", "Keep the red moon as the visual bridge to the following emotional close-ups."),
    (10, "Girl in tears", "The girl reacts to the loss and danger without cutting away from her face.", "Smoke-lit close-up", "Girl", "close-up", "micro push-in", "breath trembles; tear rolls; gaze loses focus", "hair and ash move in wind", "warm fire key, cool tear highlights", "tear, hair strands, ash", "eyes wide", "gaze drops slightly", "Do not redraw or replace facial features; motion is limited to subtle overlays."),
    (11, "The giant hand", "The entity reaches into the foreground, making the threat immediate.", "Void / smoke", "Entity, girl", "extreme close-up, foreshortened", "fast push toward the hand then hold", "fingers curl; tendrils pull back", "smoke folds around the hand", "red rim against black", "hand echo, tendrils, eye flare", "hand open", "fingers close around empty air", "The source does not show a confirmed grasp; keep contact ambiguous."),
    (35, "Torii reprise — storyboard position 35", "Return to the opening torii image as a visual bookend; the danger has changed the meaning of the path.", "Torii path", "Ronin / companions", "wide, eye-level", "match the opening composition; slow pull back", "ronin walks away; cloak settles", "maple leaves thin out; water calms", "cold moon returns with a fading red edge", "leaves, mist, one ripple", "same opening silhouette", "figure becomes small against gate", "This MUST remain storyboard shot 35, as requested in README.txt."),
    (12, "Girl — final close-up", "The girl's final look carries the unresolved rescue question.", "Smoke-lit close-up", "Girl", "extreme close-up", "very slow push", "one blink; tear catches the last warm light", "hair strands settle", "firelight falls to a faint ember", "tear highlight, last ash flecks", "mouth open in shock", "eyes remain fixed beyond camera", "No invented dialogue or subtitle."),
    (16, "Boy — final close-up", "The boy's response closes on resolve rather than a false rescue resolution.", "Fire / smoke close-up", "Boy", "extreme close-up", "slow push to a hold", "breath steadies; eyes lock forward", "smoke and firelight recede", "warm edge light over cool shadows", "subtle eye glint, smoke", "shocked expression", "determined gaze", "End on character acting; no title card, logo or promotional screen."),
]

# Sequence frame budgets; all exceed the requested minimum of 48 unique drawings.
SEQUENCES = [
    ("S01", "Torii opening", 48, 0, 1),
    ("S02", "Rift and separation", 60, 1, 3),
    ("S03", "Awakening and entity", 72, 3, 8),
    ("S04", "The moon route", 72, 8, 14),
    ("S05", "Chase and first attacks", 60, 14, 19),
    ("S06", "Clash and resolution", 60, 19, 24),
    ("S07", "City fire progression", 96, 24, 32),
    ("S08", "Grief and the hand", 48, 32, 34),
    ("S09", "Torii reprise and close-ups", 60, 34, 37),
]

@dataclass
class Shot:
    board_no: int
    asset_no: int
    title: str
    purpose: str
    location: str
    characters: str
    camera: str
    camera_move: str
    action: str
    face: str
    background_move: str
    lighting: str
    effects: str
    start_pose: str
    end_pose: str
    continuity: str
    seq_id: str = ""
    seq_name: str = ""
    frames: int = 0
    plate_no: int = 0
    kind: str = ""
    image_path: Path | None = None
    crop_variant: str = ""


def load_metadata() -> tuple[list[dict[str, Any]], list[Path]]:
    metadata = json.loads(META_PATH.read_text(encoding="utf-8"))
    paths = sorted(IMG_DIR.iterdir(), key=lambda p: int(p.name.split("-", 1)[0]))
    if len(paths) != len(metadata["images"]):
        raise RuntimeError("Source gallery count changed; recheck mapping before rendering")
    return metadata["images"], paths


FACE_ACTING = {
    1: "profile stays quiet; gaze softens toward the gate",
    2: "eyes widen; brow lifts as the hands reach",
    3: "mouth open; eyes search for the boy as she is pulled away",
    4: "wide eye settles into a locked stare; breath catches",
    5: "no face change; interface flicker carries the beat",
    6: "pupil contracts; chin turns toward the red signal",
    7: "shock becomes intent; jaw sets behind the alert",
    8: "mouth open in a shout; gaze fixed on the unseen girl",
    9: "back view; no face visible, shoulders square",
    10: "one visible eye narrows and then catches the moon reflection",
    11: "the grin stays fixed; both eye rings pulse once",
    12: "face hidden by hat; head tips toward the moon",
    13: "face hidden; head angle rises toward the keep",
    14: "face hidden; eyes implied along the blade line",
    15: "face hidden under the kasa; head follows the target",
    16: "patrol masks remain still; stance communicates resolve",
    17: "face obscured; head tracks the spear line",
    18: "eyes narrow during anticipation; head stays on target",
    19: "face obscured; torso rotation carries the sweep",
    20: "guard braces; ronin's head turns into impact",
    21: "faces out of frame; hands and blade vibration carry emotion",
    22: "faces hidden; opponent's silhouette sells the attack",
    23: "faces hidden; guard commits while ronin watches the blade",
    24: "head lowers; breathing slows after combat",
    25: "no characters; city remains calm",
    26: "no characters; the lit window flickers",
    27: "no characters; fire is the acting subject",
    28: "no characters; firelight pulses through the windows",
    29: "no characters; smoke gradually veils the moon",
    30: "no characters; the city vanishes behind smoke",
    31: "heads dip; one companion turns slightly toward the other",
    32: "faces remain silhouetted; stillness counters the fire",
    33: "eyes wet; breath trembles; gaze drops a fraction",
    34: "entity's eye stays fixed; fingers curl without confirmed contact",
    35: "face obscured; gait slows as the figure leaves the gate",
    36: "one blink; tear catches the last warm light",
    37: "eyes lock forward; shock resolves into determination",
}


def allocate_shots() -> list[Shot]:
    metadata, paths = load_metadata()
    shots: list[Shot] = []
    for board_no, row in enumerate(SHOT_ROWS, start=1):
        asset_no, title, purpose, location, chars, camera, cam_move, action, bg_move, lighting, effects, start, end, continuity = row
        face = FACE_ACTING[board_no]
        plate_no = asset_no
        crop_variant = ""
        if board_no in (12, 15):  # source 26 is a pose sheet; render on a clean bridge crop
            plate_no, crop_variant = 25, "bridge_clean"
        elif 16 <= board_no <= 23 and board_no != 21:  # action refs guide choreography over a clean patrol plate
            plate_no, crop_variant = 27, "patrol_clean"
        elif board_no == 21:  # retain the source blade-contact insert; it is a deliberate cutaway
            plate_no, crop_variant = 32, ""
        kind = {
            35: "torii", 14: "rift", 15: "rift_pull", 17: "awakening", 18: "glitch",
            19: "red_signal", 20: "quest", 13: "rescue", 21: "warrior_moon", 22: "stalker",
            9: "entity", 25: "bridge", 23: "fortress", 24: "katana", 26: "chase_reference",
            27: "patrol", 28: "hunter", 29: "lunge", 30: "low_sweep", 31: "clash",
            32: "blade_insert", 33: "leap", 34: "moon_slash", 36: "aftermath",
            1: "fire_01", 2: "fire_02", 3: "fire_03", 4: "fire_04", 5: "fire_05", 6: "fire_06",
            7: "companions", 8: "burning_castle", 10: "girl_tear", 11: "giant_hand",
            12: "girl_close", 16: "boy_close",
        }.get(asset_no, "plate")
        shots.append(Shot(board_no, asset_no, title, purpose, location, chars, camera, cam_move, action,
                          face, bg_move, lighting, effects, start, end, continuity, plate_no=plate_no,
                          kind=kind, image_path=paths[plate_no - 1], crop_variant=crop_variant))
    for seq_id, seq_name, total_frames, start, stop in SEQUENCES:
        n_shots = stop - start
        base, extra = divmod(total_frames, n_shots)
        for offset, shot in enumerate(shots[start:stop]):
            shot.seq_id, shot.seq_name = seq_id, seq_name
            shot.frames = base + (1 if offset < extra else 0)
    return shots


def get_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def make_background_plates() -> None:
    """Create non-destructive clean environment plates by cropping away the
    source character while preserving the moon-bridge and patrol settings."""
    target = DELIVERY / "BACKGROUND_ASSETS" / "CLEAN_PLATES"
    target.mkdir(parents=True, exist_ok=True)
    _, paths = load_metadata()
    bridge = Image.open(paths[24]).convert("RGB")  # gallery item 25
    patrol = Image.open(paths[26]).convert("RGB")  # gallery item 27
    # These are separate derived plates; original paintings remain unchanged.
    bridge.crop((690, 0, bridge.width, bridge.height)).save(target / "bridge_clean.jpg", quality=95, optimize=True)
    patrol.crop((600, 0, patrol.width, patrol.height)).save(target / "patrol_clean.jpg", quality=95, optimize=True)


@lru_cache(maxsize=12)
def plate_image(asset_no: int, crop_variant: str = "") -> Image.Image:
    _, paths = load_metadata()
    variant_path = DELIVERY / "BACKGROUND_ASSETS" / "CLEAN_PLATES" / f"{crop_variant}.jpg" if crop_variant else None
    source_path = variant_path if variant_path and variant_path.exists() else paths[asset_no - 1]
    source = Image.open(source_path).convert("RGB")
    sw, sh = source.size
    ratio = sw / sh
    out_ratio = W / H
    if abs(ratio - out_ratio) < 0.05:
        return source.resize((W, H), Image.Resampling.LANCZOS)
    cover = ImageOps.fit(source, (W, H), method=Image.Resampling.LANCZOS, centering=(0.5, 0.46))
    cover = cover.filter(ImageFilter.GaussianBlur(32))
    cover = ImageEnhance.Brightness(cover).enhance(0.32)
    cover = ImageEnhance.Color(cover).enhance(0.7)
    foreground = ImageOps.contain(source, (W, H), method=Image.Resampling.LANCZOS)
    cover.paste(foreground, ((W - foreground.width) // 2, (H - foreground.height) // 2))
    return cover


def camera_move(base: Image.Image, p: float, shot: Shot) -> Image.Image:
    # Very restrained drift; character/FX animation carries the motion.
    zoom = 1.005 + 0.022 * p
    nw, nh = int(W * zoom), int(H * zoom)
    enlarged = base.resize((nw, nh), Image.Resampling.LANCZOS)
    sway = math.sin((p * 0.8 + shot.board_no * 0.17) * math.pi * 2)
    dx = max(0, (nw - W) // 2 + int(sway * 10))
    dy = max(0, (nh - H) // 2 + int(math.cos(p * math.pi * 2) * 4))
    return enlarged.crop((dx, dy, dx + W, dy + H))


def _pt(root_x: float, root_y: float, scale: float, x: float, y: float, angle: float) -> tuple[int, int]:
    ca, sa = math.cos(angle), math.sin(angle)
    return (int(root_x + scale * (x * ca - y * sa)), int(root_y + scale * (x * sa + y * ca)))


def tapered(draw: ImageDraw.ImageDraw, a: tuple[int, int], b: tuple[int, int], w1: int, w2: int,
            fill, outline=None, outline_width: int = 1):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length
    pts = [
        (int(a[0] + nx * w1 / 2), int(a[1] + ny * w1 / 2)),
        (int(b[0] + nx * w2 / 2), int(b[1] + ny * w2 / 2)),
        (int(b[0] - nx * w2 / 2), int(b[1] - ny * w2 / 2)),
        (int(a[0] - nx * w1 / 2), int(a[1] - ny * w1 / 2)),
    ]
    draw.polygon(pts, fill=fill)
    if outline:
        draw.line(pts + [pts[0]], fill=outline, width=outline_width, joint="curve")


def person(draw: ImageDraw.ImageDraw, x: float, baseline: float, height: float, phase: float,
           pose: str = "walk", style: str = "ronin", opacity: int = 248,
           accent=(100, 130, 166), facing: int = 1, action: float = 0.0):
    """Small pose-rig drawing: body silhouette, articulated limbs, cloth and blade."""
    s = height / 530.0
    if pose in ("run", "walk", "lunge", "sweep", "jump", "brace", "reach", "recover", "pull"):
        pass
    else:
        pose = "walk"
    stride = math.sin(2 * math.pi * phase)
    bob = (abs(math.sin(2 * math.pi * phase)) * 9 if pose in ("run", "walk") else 0)
    jump = -65 * max(0.0, math.sin(math.pi * phase)) if pose == "jump" else 0
    lean = {
        "walk": 0.01, "run": 0.12, "lunge": 0.36, "sweep": 0.22,
        "jump": 0.16, "brace": -0.08, "reach": 0.24, "recover": -0.02, "pull": -0.26,
    }.get(pose, 0.0)
    if pose == "sweep":
        lean += 0.12 * math.sin(math.pi * action)
    if pose == "lunge":
        lean += 0.1 * math.sin(math.pi * action)
    angle = lean * facing
    root_y = baseline + bob + jump
    # Filled graphic-silhouette palette: the body reads as a shape, not a
    # visible skeleton/rig overlay. Rim and fold lines stay deliberately muted.
    if style in ("boy", "girl"):
        dark = (24, 9, 17, opacity)
        dark2 = (40, 16, 25, opacity)
    else:
        dark = (13, 18, 29, opacity)
        dark2 = (21, 29, 42, opacity)
    edge = (max(18, accent[0]//3), max(22, accent[1]//3), max(30, accent[2]//3), min(62, opacity))
    hi = (max(40, accent[0] - 18), max(45, accent[1] - 12), max(65, accent[2] - 4), min(90, opacity))

    def p(x0, y0):
        return _pt(x, root_y, s * facing, x0, y0, angle)

    # Legs and boots, drawn behind the skirt. The pose curves keep a stable pelvis.
    swing = stride * (86 if pose in ("walk", "run", "recover") else 38)
    if pose in ("lunge", "reach", "pull", "brace"):
        swing = 24 * math.sin(math.pi * action)
    if pose == "jump":
        swing = 45 * math.sin(math.pi * phase)
    hip_l, hip_r = p(-23, -198), p(25, -198)
    knee_l, knee_r = p(-39 + swing * 0.55, -106), p(38 - swing * 0.48, -102)
    foot_l, foot_r = p(-60 + swing, -7), p(61 - swing, -7)
    tapered(draw, hip_l, knee_l, int(38*s), int(25*s), dark)
    tapered(draw, hip_r, knee_r, int(38*s), int(25*s), dark)
    tapered(draw, knee_l, foot_l, int(24*s), int(17*s), dark2)
    tapered(draw, knee_r, foot_r, int(24*s), int(17*s), dark2)
    for ankle, direction in ((foot_l, -1), (foot_r, 1)):
        toe = (ankle[0] + int(direction * 27*s), ankle[1] + int(2*s))
        draw.line([ankle, toe], fill=dark, width=max(3, int(17*s)))
        draw.line([ankle, toe], fill=edge, width=max(1, int(2*s)))

    # Trailing cloak / hakama panels. Wind lags behind root movement (overlap).
    wind = math.sin(2 * math.pi * phase + 1.1) * 32
    if pose in ("lunge", "run", "jump", "sweep"):
        wind -= 38
    cape = [p(-39, -372), p(-103, -350), p(-150 + wind, -280), p(-214 + wind, -115),
            p(-160 + wind * .45, -44), p(-103, -106), p(-48, -222)]
    draw.polygon(cape, fill=dark, outline=edge)
    cape_hi = [p(-94, -327), p(-137 + wind, -253), p(-181 + wind, -147)]
    draw.line(cape_hi, fill=hi, width=max(2, int(4*s)), joint="curve")

    # Torso / layered robe. The broad triangular silhouette echoes the source.
    torso = [p(-50, -386), p(-37, -363), p(42, -363), p(64, -313), p(53, -222),
             p(0, -180), p(-64, -222), p(-77, -312)]
    draw.polygon(torso, fill=dark)
    draw.line([p(-50, -340), p(-24, -298), p(-4, -213)], fill=hi, width=max(1, int(2*s)), joint="curve")
    draw.line([p(39, -341), p(17, -294), p(4, -224)], fill=(36, 46, 64, min(85,opacity)), width=max(1, int(2*s)), joint="curve")
    # Obi and two restrained cloth folds.
    draw.line([p(-48, -236), p(44, -236)], fill=(57, 69, 88, min(100,opacity)), width=max(2, int(4*s)))
    draw.line([p(-48, -214), p(-84, -84)], fill=hi, width=max(1, int(2*s)))
    draw.line([p(24, -210), p(63, -104)], fill=(40, 50, 67, min(80,opacity)), width=max(1, int(2*s)))

    # Arms change at the shoulder, elbow and wrist rather than translating as a block.
    left_sh, right_sh = p(-44, -344), p(45, -344)
    if pose in ("reach", "pull"):
        reach_sign = 1 if pose == "reach" else -1
        l_el, l_wr = p(-82, -285), p(-112, -255)
        r_el, r_wr = p(96 + 60*action*reach_sign, -376), p(177 + 70*action*reach_sign, -398)
    elif pose in ("lunge", "sweep"):
        l_el, l_wr = p(-95, -274), p(-124, -236)
        armx = 95 + 48 * action
        army = -330 + 38 * math.sin(action * math.pi)
        r_el, r_wr = p(armx, army), p(158 + 55*action, army - 18)
    elif pose == "jump":
        l_el, l_wr = p(-98, -432), p(-129, -458)
        r_el, r_wr = p(87, -429), p(116, -467)
    else:
        pump = stride * (28 if pose in ("run", "walk") else 12)
        l_el, l_wr = p(-80 - pump, -282 + pump*.25), p(-93 - pump, -229 + pump*.45)
        r_el, r_wr = p(82 + pump, -285 - pump*.25), p(98 + pump, -225 - pump*.45)
    for sh, el, wr in ((left_sh, l_el, l_wr), (right_sh, r_el, r_wr)):
        tapered(draw, sh, el, int(39*s), int(27*s), dark)
        tapered(draw, el, wr, int(27*s), int(17*s), dark2)
        rr = max(3, int(10*s))
        draw.ellipse((wr[0]-rr, wr[1]-rr, wr[0]+rr, wr[1]+rr), fill=dark)

    # Head, hair and broad conical kasa. Faces stay in silhouette for identity consistency.
    head_c = p(0, -438)
    r = int(38*s)
    draw.ellipse((head_c[0]-r, head_c[1]-r, head_c[0]+r, head_c[1]+r), fill=dark, outline=edge, width=max(1, int(2*s)))
    if style in ("ronin", "guard"):
        brim_left, brim_right = p(-92, -473), p(92, -473)
        peak = p(4, -548)
        hat = [brim_left, p(-54, -489), peak, p(47, -486), brim_right]
        draw.polygon(hat, fill=(7, 11, 21, opacity), outline=edge)
        draw.line([brim_left, brim_right], fill=(145, 151, 157, opacity), width=max(2, int(4*s)))
        draw.line([p(-30, -476), p(4, -532), p(38, -477)], fill=hi, width=max(1, int(2*s)), joint="curve")
        # Short neck cloth and tied sash.
        draw.line([p(-24, -398), p(10, -376), p(35, -398)], fill=(94, 45, 45, opacity), width=max(3, int(9*s)), joint="curve")
    else:
        # Messy hair silhouette; wind-driven strands are separate drawings.
        hair_pts = [p(-39, -455), p(-44, -500), p(-12, -529), p(20, -512), p(43, -490),
                    p(39, -452), p(63, -414), p(42, -405), p(24, -438), p(4, -412), p(-14, -438), p(-47, -411)]
        draw.polygon(hair_pts, fill=dark, outline=edge)
        for j in range(4):
            yy = -467 - j*9
            endx = -110 - 18*math.sin(phase*2*math.pi+j)
            draw.line([p(-25, yy), p(endx, yy+24+j*7)], fill=edge, width=max(1, int(3*s)))

    # Blade is a single continuous, tapered line; orientation follows wrist/torso.
    if style == "ronin":
        hand = r_wr
        if pose == "walk":
            blade_angle = 0.92 + 0.10*math.sin(phase*2*math.pi)
        elif pose == "run":
            blade_angle = 0.16 + 0.12*math.sin(phase*2*math.pi)
        elif pose == "lunge":
            blade_angle = -0.10 + 0.10*action
        elif pose == "sweep":
            blade_angle = -1.2 + action * 2.3
        elif pose == "jump":
            blade_angle = -1.0 + 0.25*math.sin(math.pi*phase)
        elif pose == "brace":
            blade_angle = -0.55
        else:
            blade_angle = 0.2
        blade_len = int(220*s)
        tip = (int(hand[0] + facing * blade_len * math.cos(blade_angle)),
               int(hand[1] + blade_len * math.sin(blade_angle)))
        hilt = (int(hand[0] - facing * 36*s * math.cos(blade_angle)),
                int(hand[1] - 36*s * math.sin(blade_angle)))
        draw.line([hilt, hand], fill=(74, 43, 39, opacity), width=max(3, int(10*s)))
        draw.line([hand, tip], fill=(172, 189, 210, opacity), width=max(2, int(5*s)))
        draw.line([hand, tip], fill=(236, 241, 238, min(230, opacity)), width=max(1, int(2*s)))
        guard = (int(hand[0] - 8*s), int(hand[1] - 12*s))
        draw.line([(guard[0]-int(12*s), guard[1]+int(10*s)), (guard[0]+int(12*s), guard[1]-int(10*s))],
                  fill=(122, 93, 76, opacity), width=max(2, int(5*s)))


def leaf(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float, angle: float, color):
    ca, sa = math.cos(angle), math.sin(angle)
    coords = [(-1,0),(-0.25,-0.58),(0.1,-0.18),(0.86,-0.48),(0.58,0.02),(1,0.18),(0.12,0.34),(-0.34,0.72)]
    pts = [(int(cx + size*(u*ca-v*sa)), int(cy + size*(u*sa+v*ca))) for u,v in coords]
    draw.polygon(pts, fill=color)
    draw.line([pts[0], pts[4]], fill=(210, 101, 82, 170), width=max(1, int(size*.08)))


def moving_leaves(draw: ImageDraw.ImageDraw, frame: int, count: int = 17, warm: bool = True):
    palette = [(176, 41, 36, 208), (208, 69, 47, 205), (133, 29, 38, 194), (224, 122, 61, 190)]
    if not warm:
        palette = [(181, 196, 212, 125), (123, 154, 177, 110), (193, 130, 110, 135)]
    for i in range(count):
        phase = frame * (0.044 + (i % 4)*0.004) + i * 1.73
        x = (i * 271 + 420 * math.sin(phase * .43) + frame * (3 + i % 5)) % (W + 80) - 40
        y = (i * 193 + frame * (4 + i % 6)) % (H + 90) - 45
        size = 10 + (i % 5) * 4
        leaf(draw, x, y, size, phase, palette[i % len(palette)])


def embers(draw: ImageDraw.ImageDraw, frame: int, count: int = 42, intensity: float = 1.0):
    for i in range(count):
        phase = i * 2.399 + frame * 0.061
        x = (i * 149 + 74 * math.sin(phase) + frame * (1 + i % 4)) % W
        y = H - ((i * 83 + frame * (4 + i % 7)) % (H + 120))
        r = 2 + i % 4
        a = int((90 + 120 * (0.5 + 0.5 * math.sin(phase * 1.7))) * intensity)
        col = (255, 176 + (i % 4)*12, 80, min(245, a))
        draw.ellipse((x-r, y-r, x+r, y+r), fill=col)
        if i % 4 == 0:
            draw.line((x-1, y+8, x+2, y-9), fill=(255, 196, 96, min(180,a)), width=2)


def mist(draw: ImageDraw.ImageDraw, frame: int, ybase: int = 860, strength: int = 80):
    for i in range(6):
        y = ybase + i*32 + int(12*math.sin(frame*.08+i))
        pts = []
        for j in range(12):
            x = j * (W/11)
            yy = y + 12 * math.sin(x/170 + frame*.055 + i*1.4)
            pts.append((int(x), int(yy)))
        draw.line(pts, fill=(176, 196, 212, max(10, strength-i*8)), width=8 if i<2 else 5, joint="curve")


def glow_dot(image: Image.Image, cx: int, cy: int, radius: int, color: tuple[int,int,int], alpha: int = 120):
    pad = max(12, radius * 2)
    size = pad * 2 + 1
    tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.ellipse((pad-radius, pad-radius, pad+radius, pad+radius), fill=(*color, alpha))
    tile = tile.filter(ImageFilter.GaussianBlur(max(4, radius * .65)))
    x, y = int(cx - pad), int(cy - pad)
    image.alpha_composite(tile, (x, y))


def vortex_fx(draw: ImageDraw.ImageDraw, frame: int, center=(1500, 465), progress: float = 0.5):
    cx, cy = center
    pulse = math.sin(frame * .19)
    for i in range(6):
        r = 105 + i*42 + 14*pulse
        start = (frame*9 + i*54) % 360
        end = start + 132 + i*17
        color = (255, 30 + i*4, 40, 70 + (i%2)*35)
        draw.arc((cx-r, cy-r*.72, cx+r, cy+r*.72), start=start, end=end, fill=color, width=5 + (i%2)*2)
    for i in range(11):
        ang = frame*.14 + i*2*math.pi/11
        r = 90 + (i%5)*46 + 18*math.sin(frame*.08+i)
        x, y = cx + math.cos(ang)*r, cy + math.sin(ang)*r*.70
        draw.line((x, y, x+math.cos(ang+1)*32, y+math.sin(ang+1)*28), fill=(255,80,69,150), width=3)
    if progress > .55:
        a = int(80 * (0.5 + 0.5*math.sin(frame*.7)))
        draw.ellipse((cx-70,cy-70,cx+70,cy+70), fill=(255,25,32,a))


def glitch_fx(draw: ImageDraw.ImageDraw, frame: int, strength: float = 1.0):
    rng = random.Random(711 + frame * 19)
    for i in range(7):
        y = int((i*139 + frame*31) % H)
        h = rng.randint(2, 13)
        x = rng.randint(-80, W-100)
        w = rng.randint(90, 620)
        a = int(rng.randint(28, 100) * strength)
        color = (255, 29, 48, a) if i%2 else (79, 183, 236, int(a*.5))
        draw.rectangle((x,y,x+w,y+h), fill=color)
    if frame % 8 in (0,1):
        y = (frame*23) % H
        draw.rectangle((0,y,W,y+3), fill=(250,90,80,95))


def sword_arc(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, start: float, end: float, alpha: int = 180):
    # Multi-width arcs create a cel-style streak; the centerline advances each drawing.
    box = (cx-radius, cy-radius, cx+radius, cy+radius)
    draw.arc(box, start=start, end=end, fill=(141,191,231,max(25,alpha//2)), width=28)
    draw.arc(box, start=start+1, end=end-1, fill=(231,244,248,alpha), width=9)
    draw.arc(box, start=start+3, end=end-3, fill=(255,255,255,min(235,alpha+35)), width=3)


def action_pose(draw: ImageDraw.ImageDraw, shot: Shot, p: float, frame: int, seq_progress: float):
    kind = shot.kind
    if kind in ("torii", "warrior_moon", "bridge", "fortress", "katana", "chase_reference", "patrol", "hunter", "lunge", "low_sweep", "clash", "blade_insert", "leap", "moon_slash", "aftermath"):
        if kind in ("torii", "aftermath", "warrior_moon", "fortress"):
            pose = "walk" if kind == "torii" else "recover" if kind == "aftermath" else "brace"
            x = 270 + 210*p if kind == "torii" else 940 + 60*math.sin(p*math.pi) if kind == "aftermath" else 720
            y, h = H-72, 460 if kind == "torii" else 550
        elif kind in ("lunge", "low_sweep", "clash", "blade_insert", "leap", "moon_slash"):
            pose = {"lunge":"lunge", "low_sweep":"sweep", "clash":"brace", "blade_insert":"sweep", "leap":"jump", "moon_slash":"sweep"}[kind]
            x = 610 + 290*p if kind != "clash" else 710 + 100*math.sin(p*math.pi)
            y = H-90 - (70*math.sin(math.pi*p) if kind == "leap" else 0)
            h = 600
        elif kind == "chase_reference":
            pose = ("walk", "run", "lunge", "jump", "recover")[min(4, int(p*5))]
            x = 450 + 650*p
            y, h = H-95 - (50*math.sin(math.pi*p) if pose == "jump" else 0), 510
        elif kind in ("bridge", "katana", "hunter"):
            pose = "walk" if p < .55 else "run"
            x = 470 + 270*p
            y, h = H-80, 500
        else:  # patrol
            pose = "walk" if p < .5 else "brace"
            x = 440 + 170*p
            y, h = H-80, 500
        if kind not in ("katana", "blade_insert", "aftermath"):
            person(draw, x, y, h, phase=p + shot.board_no*.16, pose=pose, style="ronin", action=p)
        elif kind == "katana":
            # The source close-up is a blade-led insert; animate only the steel glint.
            blade_y = 565 + int(14*math.sin(frame*.18))
            draw.line((150,blade_y+18,1510,blade_y-125),fill=(228,239,244,115),width=12)
            draw.line((150,blade_y+18,1510,blade_y-125),fill=(255,255,255,205),width=3)
        if kind in ("lunge", "low_sweep", "clash", "blade_insert", "leap", "moon_slash"):
            if kind == "moon_slash":
                sword_arc(draw, 1050, 610, 410, 210-210*p, 210+110*p, int(90+130*math.sin(math.pi*p)))
            elif kind == "blade_insert":
                sword_arc(draw, 1020, 500, 220, 195-100*p, 205+120*p, 210)
            elif kind == "low_sweep":
                sword_arc(draw, 930, 740, 480, 195-100*p, 270+85*p, 175)
            elif kind == "clash" and .25 < p < .68:
                x, y = 1160, 535
                for i in range(12):
                    ang = (i*math.pi/6) + frame*.07
                    length = 42 + (i%3)*18
                    draw.line((x,y,x+math.cos(ang)*length,y+math.sin(ang)*length), fill=(255,242,205,220), width=3)
                glow_dot_for_draw(draw, x, y, 24, (255,225,163), 160)
            elif kind == "lunge":
                for j in range(4):
                    yy = H-220-j*34
                    draw.line((160+frame*12%240, yy, 540+frame*12%240, yy-18), fill=(202,224,235,90-j*13), width=3)
            elif kind == "leap":
                for i in range(9):
                    x = (i*201 + frame*12) % W
                    y = (420 + i*58 + int(34*math.sin(frame*.11+i))) % H
                    leaf(draw,x,y,12,frame*.17+i,(178,47,38,190))
        moving_leaves(draw, frame, 12, warm=(kind in ("torii", "bridge", "katana", "chase_reference", "leap", "moon_slash")))
        mist(draw, frame, 890, 48)
        if kind in ("lunge", "low_sweep", "clash", "leap", "moon_slash"):
            embers(draw, frame, 18, .7)
    elif kind in ("rift", "rift_pull"):
        # Motion echo: original silhouettes remain intact; the new articulated
        # drawings are offset and translucent to show reach/pull across the rift.
        vortex_fx(draw, frame, (1510, 475), p)
        if kind == "rift":
            person(draw, 390 + 16*math.sin(p*6), H-70, 610, p, pose="reach", style="boy", opacity=185, accent=(196,48,52), action=p)
            person(draw, 1510 + 85*p, H-92, 455, p+.3, pose="pull", style="girl", opacity=155, accent=(207,57,66), facing=-1, action=p)
        else:
            person(draw, 420 + 40*p, H-75, 590, p, pose="reach", style="boy", opacity=190, accent=(209,40,50), action=1-p)
            person(draw, 1510 + 210*p, H-80 + 50*math.sin(p*math.pi), 470, p+.45, pose="pull", style="girl", opacity=175, accent=(229,63,62), facing=-1, action=p)
        for i in range(27):
            ang = frame*.09 + i*2.399
            rad = 140 + ((i*53 + frame*7) % 520)
            cx, cy = 1505, 470
            xx, yy = cx+math.cos(ang)*rad, cy+math.sin(ang)*rad*.68
            length = 8 + i%17
            pts = [(xx,yy),(xx+math.cos(ang+1.2)*length,yy+math.sin(ang+1.2)*length),(xx+math.cos(ang+2.2)*length*.5,yy+math.sin(ang+2.2)*length*.5)]
            draw.polygon(pts, fill=(188,37,49,110+i%70))
        embers(draw, frame, 24, .75)
    elif kind in ("awakening", "glitch", "red_signal", "quest", "rescue"):
        if kind in ("awakening", "red_signal"):
            x, y = (1110, 430) if kind == "awakening" else (1030, 470)
            glow_dot_for_draw(draw, x, y, 48 + int(10*math.sin(frame*.3)), (255,18,35), 115)
            pulse = 1 + .1*math.sin(frame*.25)
            r = int((54 + 9*math.sin(frame*.23))*pulse)
            draw.ellipse((x-r,y-r,x+r,y+r), outline=(255,53,61,175), width=4)
            draw.line((x-86,y,x-52,y), fill=(255,95,80,210), width=4)
            draw.line((x+52,y,x+86,y), fill=(255,95,80,210), width=4)
        if kind in ("glitch", "quest", "awakening", "red_signal"):
            glitch_fx(draw, frame, .8 if kind == "awakening" else 1.0)
        if kind == "rescue":
            person(draw, 360 + 120*p, H-60, 550, p, pose="reach", style="boy", opacity=205, accent=(174,49,44), action=p)
            for j in range(6):
                draw.line((100+j*78, 615+j*27, 325+j*104, 580+j*33), fill=(241,118,72,100-j*11), width=3)
            embers(draw, frame, 28, .8)
    elif kind in ("stalker", "entity", "giant_hand"):
        centers = [(1250, 475)] if kind == "stalker" else [(940, 370), (1100, 370)]
        for j,(cx,cy) in enumerate(centers):
            rr = 20 + int(5*math.sin(frame*.2+j))
            glow_dot_for_draw(draw, cx, cy, rr*2, (255,18,27), 140)
            draw.ellipse((cx-rr,cy-rr,cx+rr,cy+rr), outline=(255,43,43,235), width=4)
            draw.ellipse((cx-4,cy-4,cx+4,cy+4), fill=(255,190,175,250))
        # Hair/root tendrils flex with overlapping curves.
        for i in range(8):
            side = -1 if i%2==0 else 1
            start = (920 + side*70, 150 + i*48)
            end = (700 + side*250 + 70*math.sin(frame*.07+i), 680 + i*31)
            pts = [start]
            for j in range(1,7):
                q = j/7
                xx = start[0]*(1-q)+end[0]*q + math.sin(frame*.08+i+q*5)*48
                yy = start[1]*(1-q)+end[1]*q + math.cos(frame*.06+i+q*3)*23
                pts.append((int(xx),int(yy)))
            pts.append((int(end[0]),int(end[1])))
            draw.line(pts, fill=(12,4,11,220), width=16-(i%3)*3, joint="curve")
            draw.line(pts, fill=(181,22,35,135), width=3, joint="curve")
        if kind == "giant_hand":
            # Oversized foreshortened hand echo: palm + five individually moving fingers.
            hx, hy = 450 + int(42*math.sin(frame*.12)), 750
            palm = [(hx-140,hy+210),(hx-110,hy-30),(hx-50,hy-210),(hx+40,hy-220),(hx+90,hy-55),(hx+170,hy-155),(hx+230,hy-95),(hx+190,hy+30),(hx+150,hy+150),(hx+65,hy+235)]
            draw.polygon(palm, fill=(5,5,11,92), outline=(214,41,49,170))
            for i in range(4):
                fx = hx-93 + i*70
                curl = 25*math.sin(frame*.11+i*.6)
                draw.line((fx,hy+2,fx-30+curl,hy-165,fx+10+curl,hy-340), fill=(5,5,11,135), width=45-i*4, joint="curve")
                draw.line((fx,hy+2,fx-30+curl,hy-165,fx+10+curl,hy-340), fill=(220,47,54,160), width=4, joint="curve")
        embers(draw, frame, 17, .45)
    elif kind.startswith("fire_") or kind in ("companions", "burning_castle"):
        fire_index = int(kind[-2:]) if kind.startswith("fire_") else 5
        fire_growth = min(1.0, .18 + fire_index*.12 + .08*math.sin(frame*.17))
        # Flame tongues are drawn as distinct deforming cels over the exact source progression.
        baseline = int(H*(.82 - .10*fire_growth))
        for i in range(24):
            x = (i*91 + (frame*5 if i%2 else -frame*2)) % (W+80) - 40
            height = int((24 + (i*19)%104) * fire_growth * (0.65 + .35*math.sin(frame*.14+i)))
            width = 15 + i%5*5
            tipx = x + int(18*math.sin(frame*.19+i))
            pts = [(x-width,baseline),(x-int(width*.55),baseline-height*.55),(tipx,baseline-height),(x+int(width*.42),baseline-height*.48),(x+width,baseline)]
            draw.polygon(pts, fill=(255,83+(i%4)*16,18,45+(i%3)*12))
            inner = [(x-int(width*.55),baseline),(x-int(width*.22),baseline-height*.38),(tipx,baseline-height*.68),(x+int(width*.42),baseline)]
            draw.polygon(inner, fill=(255,189,68,38+(i%4)*9))
        # Layered smoke columns drift up at unequal rates.
        for i in range(9):
            x = 150 + i*205 + int(65*math.sin(frame*.07+i))
            y = H - ((frame*(2+i%3) + i*142) % 650)
            rx, ry = 72 + (i%3)*22, 115 + (i%4)*18
            draw.ellipse((x-rx,y-ry,x+rx,y+ry), fill=(25,31,43,24 + int(20*fire_growth)))
            draw.ellipse((x-rx*.55,y-ry*.5,x+rx*.55,y+ry*.55), fill=(25,29,39,28))
        embers(draw, frame, 52, .9)
        if kind in ("companions", "burning_castle"):
            person(draw, 800, H-80, 400, p, pose="recover", style="boy", opacity=225, accent=(121,53,49))
            person(draw, 1035, H-80, 360, p+.2, pose="brace", style="girl", opacity=205, accent=(144,63,58), facing=-1)
            moving_leaves(draw, frame, 8, True)
    elif kind in ("girl_tear", "girl_close", "boy_close"):
        # Facial plates stay intact; tear and wind drawings provide restrained acting cues.
        x0 = 1015 if kind != "boy_close" else 1025
        y0 = 560 if kind == "girl_tear" else 520
        wiggle = 8*math.sin(frame*.16)
        for j in range(2 if kind != "boy_close" else 1):
            x = x0 + j*74 + int(wiggle*(1 if j==0 else -1))
            y = y0 + int((frame*2+j*60)%160)
            draw.line((x,y,x-4,y+38,x+2,y+58), fill=(222,235,242,185), width=5, joint="curve")
            draw.ellipse((x-5,y+52,x+5,y+66), fill=(227,238,241,210))
        for i in range(10):
            sx = (i*271 + frame*(2+i%3)) % (W+150) - 75
            sy = 190 + i*71 + int(18*math.sin(frame*.12+i))
            draw.arc((sx,sy,sx+130,sy+54), start=190, end=345, fill=(221,175,151,80), width=3)
        if kind == "boy_close":
            glow_dot_for_draw(draw, 1225, 445, 28, (255,116,67), 80)
        embers(draw, frame, 14, .32)
    else:
        moving_leaves(draw, frame, 10, True)


def glow_dot_for_draw(draw: ImageDraw.ImageDraw, x: int, y: int, radius: int, color, alpha: int):
    # A few nested translucent ellipses give a compact, stable glow without
    # blurring an entire 1080p frame on every drawing.
    for mul, a in ((2.2, alpha//5), (1.55, alpha//3), (1.0, alpha//2)):
        r = max(2, int(radius*mul))
        draw.ellipse((x-r,y-r,x+r,y+r), fill=(*color, max(0,min(110,a))))
    draw.ellipse((x-radius//3,y-radius//3,x+radius//3,y+radius//3), fill=(*color, min(250,alpha+70)))


def render_drawing(shot: Shot, local_i: int, global_i: int, preview: bool = False) -> Image.Image:
    p = local_i / max(1, shot.frames - 1)
    bg = camera_move(plate_image(shot.plate_no, shot.crop_variant).copy(), p, shot)
    # Small palette trims, preserving the source painting.
    if shot.kind in ("rift", "rift_pull", "awakening", "red_signal", "entity", "stalker", "giant_hand"):
        bg = ImageEnhance.Color(bg).enhance(0.88)
    elif shot.kind.startswith("fire_") or shot.kind in ("companions", "burning_castle"):
        bg = ImageEnhance.Contrast(bg).enhance(1.045)
    layer = Image.new("RGBA", (W,H), (0,0,0,0))
    draw = ImageDraw.Draw(layer, "RGBA")
    action_pose(draw, shot, p, global_i, p)
    if shot.kind == "torii":
        moving_leaves(draw, global_i, 22, True)
        mist(draw, global_i, 850, 62)
        for i in range(8):
            x = (180+i*239+global_i*7) % W
            y = 934 + int(24*math.sin(global_i*.12+i))
            r = 14 + i*2 + int(6*math.sin(global_i*.08+i))
            draw.arc((x-r*2,y-r,x+r*2,y+r), start=188, end=348, fill=(175,210,223,95), width=3)
    elif shot.kind == "rift":
        vortex_fx(draw, global_i, (1510,475),p)
    elif shot.kind == "rift_pull":
        vortex_fx(draw, global_i, (1430,470),p)
    elif shot.kind in ("glitch", "awakening", "red_signal", "quest"):
        glitch_fx(draw, global_i, 1.0)
    elif shot.kind in ("entity", "stalker", "giant_hand"):
        if shot.kind == "giant_hand":
            # The large hand pose is articulated separately; drawn in action_pose.
            pass
    elif shot.kind.startswith("fire_") or shot.kind in ("companions", "burning_castle"):
        if shot.kind.startswith("fire_"):
            fire_stage = int(shot.kind[-2:])
            # Additional tiny roof-height sparks reinforce the source's ordered stages.
            for i in range(22 + fire_stage*3):
                x = (i*137 + global_i*(1+i%3)) % W
                y = H - ((i*79 + global_i*(3+i%5)) % (H+60))
                draw.ellipse((x-2,y-2,x+2,y+2), fill=(255,204,103,150))
    # A subtle edge vignette is created from translucent bands, not a black frame.
    for k in range(4):
        a = 6 + k*2
        inset = k*18
        draw.rectangle((inset,inset,W-1-inset,H-1-inset), outline=(0,0,0,a), width=24)
    composed = Image.alpha_composite(bg.convert("RGBA"), layer).convert("RGB")
    return composed


def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):
            h.update(b)
    return h.hexdigest()


def save_storyboard_csv(shots: list[Shot]) -> None:
    out = ROOT / "production" / "shot_list.csv"
    fields = ["shot_id","sequence_id","sequence_title","storyboard_position","reference_asset_order","reference_asset_path","render_plate_asset_order","render_plate_path","render_crop","title","narrative_purpose","location","characters","camera_angle","camera_movement","character_movement","facial_acting","background_movement","lighting","effects","beginning_pose","ending_pose","unique_drawings","drawing_rate","duration_seconds","continuity_requirements"]
    _, paths = load_metadata()
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");writer.writeheader()
        for s in shots:
            writer.writerow({
                "shot_id":f"SH{s.board_no:02d}", "sequence_id":s.seq_id,"sequence_title":s.seq_name,
                "storyboard_position":s.board_no,"reference_asset_order":s.asset_no,
                "reference_asset_path":f"images/{paths[s.asset_no-1].name}",
                "render_plate_asset_order":s.plate_no,"render_plate_path":f"images/{paths[s.plate_no-1].name}",
                "render_crop":s.crop_variant or "none","title":s.title,"narrative_purpose":s.purpose,"location":s.location,"characters":s.characters,
                "camera_angle":s.camera,"camera_movement":s.camera_move,"character_movement":s.action,
                "facial_acting":s.face,"background_movement":s.background_move,"lighting":s.lighting,"effects":s.effects,
                "beginning_pose":s.start_pose,"ending_pose":s.end_pose,"unique_drawings":s.frames,
                "drawing_rate":DRAW_FPS,"duration_seconds":f"{s.frames/DRAW_FPS:.3f}",
                "continuity_requirements":s.continuity,
            })
    print(f"Wrote {out}")


def make_character_reference_sheets(shots: list[Shot]) -> None:
    CHAR_DIR.mkdir(parents=True, exist_ok=True)
    # A hand-drawn rig guide for the silhouette-led ronin used in motion overlays.
    sheet=Image.new("RGB",(1920,1080),(235,232,222))
    d=ImageDraw.Draw(sheet)
    d.text((70,42),"RONIN — silhouette rig guide / production block-in",font=get_font(34,True),fill=(29,38,52))
    d.text((70,91),"Hat brim : shoulder line : pelvis : boot = 1.55 : 1.00 : 0.82 : 0.46",font=get_font(20),fill=(66,77,91))
    d.line((70,140,1850,140),fill=(139,130,115),width=2)
    # Three different authored drawings, not a reused source frame.
    person(d,420,920,640,0.05,pose="walk",style="ronin",opacity=255,accent=(79,99,129))
    person(d,960,920,640,0.24,pose="brace",style="ronin",opacity=255,accent=(79,99,129))
    person(d,1500,920,640,0.47,pose="sweep",style="ronin",opacity=255,accent=(79,99,129),action=.45)
    d.text((285,965),"WALK",font=get_font(22,True),fill=(50,61,78))
    d.text((825,965),"GUARD",font=get_font(22,True),fill=(50,61,78))
    d.text((1365,965),"LOW SWEEP",font=get_font(22,True),fill=(50,61,78))
    sheet.save(CHAR_DIR/"RONIN_RIG_GUIDE.png", optimize=True)

    metadata, paths=load_metadata()
    refs=[(17,"Boy / system awakening"),(10,"Girl / alarm and tears"),(12,"Girl / final close-up"),(9,"Entity / red-ring eyes"),(16,"Boy / final close-up")]
    tile_w,tile_h,label_h=500,281,42
    grid=Image.new("RGB",(tile_w*3,(tile_h+label_h)*2),(15,19,28))
    gd=ImageDraw.Draw(grid)
    for idx,(asset_no,label) in enumerate(refs):
        im=Image.open(paths[asset_no-1]).convert("RGB")
        thumb=ImageOps.fit(im,(tile_w,tile_h),method=Image.Resampling.LANCZOS)
        x=(idx%3)*tile_w;y=(idx//3)*(tile_h+label_h)
        grid.paste(thumb,(x,y));gd.rectangle((x,y+tile_h,x+tile_w,y+tile_h+label_h),fill=(30,38,52))
        gd.text((x+12,y+tile_h+9),label,font=get_font(18),fill=(238,233,220))
    grid.save(CHAR_DIR/"SOURCE_EXPRESSION_REFERENCES.jpg",quality=90,optimize=True)


def render_all(shots: list[Shot], preview: bool = False) -> list[dict[str,Any]]:
    if preview:
        target=WORK/"preview_frames"
        target.mkdir(parents=True,exist_ok=True)
        # Three drawings per major sequence for visual review; output count is NOT the final inventory.
        rows=[]
        for seq_id,seq_name,count,start,stop in SEQUENCES:
            seqshots=shots[start:stop]
            offsets=[0,count//2,count-1]
            for offset in offsets:
                running=0
                selected=seqshots[0]
                local=0
                for cand in seqshots:
                    if running+cand.frames>offset:
                        selected=cand;local=offset-running;break
                    running+=cand.frames
                image=render_drawing(selected,local,offset+start*113,True)
                out=target/f"{seq_id}_f{offset+1:03d}.jpg"
                image.save(out,quality=84,optimize=True)
                rows.append({"sequence":seq_id,"frame":offset+1,"shot":selected.board_no,"path":str(out)})
        print(f"Rendered {len(rows)} temporary preview stills to {target}")
        return rows

    FRAMES_DIR.mkdir(parents=True,exist_ok=True)
    # Only files this script creates in this directory are replaced; original source images are untouched.
    for pattern in ("frame_*.jpg", "frame_*.webp"):
        for p in FRAMES_DIR.glob(pattern):
            p.unlink()
    inventory=[]
    global_i=0
    start_time=time.time()
    for seq_id,seq_name,seq_count,start,stop in SEQUENCES:
        seqshots=shots[start:stop]
        seq_drawing=0
        print(f"[{seq_id}] {seq_name}: {seq_count} unique drawings",flush=True)
        for shot in seqshots:
            for local_i in range(shot.frames):
                global_i+=1;seq_drawing+=1
                image=render_drawing(shot,local_i,seq_drawing,False)
                out=FRAMES_DIR/f"frame_{global_i:06d}.webp"
                image.save(out,format="WEBP",quality=84,method=6)
                with Image.open(out) as encoded:
                    pixel_hash=hashlib.sha256(encoded.convert("RGB").tobytes()).hexdigest()
                inventory.append({
                    "frame_index":global_i,"frame_path":f"FINAL_DELIVERY/SOURCE_FRAMES/ANIMATED_12FPS/{out.name}",
                    "sequence_id":seq_id,"sequence_title":seq_name,"drawing_in_sequence":seq_drawing,
                    "shot_id":f"SH{shot.board_no:02d}","storyboard_position":shot.board_no,
                    "reference_asset_order":shot.asset_no,"render_plate_asset_order":shot.plate_no,
                    "drawing_is_unique":"yes","authorship":"independently rendered 1920x1080 vector pose rig + frame-specific authored effects; not hand-painted or AI-interpolated",
                    "pixel_sha256":pixel_hash,"sha256":sha256(out),
                    "file_bytes":out.stat().st_size,"width":W,"height":H,"source_rate_fps":DRAW_FPS,
                })
            print(f"  SH{shot.board_no:02d}: {shot.frames} drawings",flush=True)
        if seq_drawing != seq_count:
            raise RuntimeError(f"{seq_id} emitted {seq_drawing}; expected {seq_count}")
    inventory_path=ROOT/"production"/"frame_inventory.csv"
    with inventory_path.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(inventory[0].keys()),lineterminator="\n");writer.writeheader();writer.writerows(inventory)
    print(f"Rendered {global_i} unique 1920x1080 drawings in {time.time()-start_time:.1f}s")
    return inventory


def create_preview_contact_sheets(shots: list[Shot], preview_rows: list[dict[str,Any]]|None=None):
    if preview_rows is not None:
        # For smoke preview use ImageMagick to assemble a quickly inspectable contact sheet.
        files=[r["path"] for r in preview_rows]
        out=WORK/"preview_contact.jpg"
        cmd=["montage",*files,"-tile","3x3","-geometry","480x270+6+24","-background","#10151f",str(out)]
        subprocess.run(cmd,check=True)
        print(f"Preview contact sheet: {out}")
        return
    for seq_id,seq_name,count,start,stop in SEQUENCES:
        seq_start=sum(s[2] for s in SEQUENCES[:int(seq_id[1:])-1])
        samples=[]
        for i in range(12):
            local=min(count-1,round(i*(count-1)/11))
            global_frame=seq_start+local+1
            path=FRAMES_DIR/f"frame_{global_frame:06d}.webp"
            im=Image.open(path).convert("RGB")
            thumb=ImageOps.fit(im,(320,180),method=Image.Resampling.LANCZOS)
            samples.append((thumb,local+1))
        cols,tw,th,label_h=4,320,180,30
        sheet=Image.new("RGB",(cols*tw,3*(th+label_h)),(12,16,24));d=ImageDraw.Draw(sheet)
        for i,(im,n) in enumerate(samples):
            x=(i%cols)*tw;y=(i//cols)*(th+label_h)
            sheet.paste(im,(x,y));d.rectangle((x,y+th,x+tw,y+th+label_h),fill=(27,35,49))
            d.text((x+8,y+6),f"{seq_id} / unique drawing {n:03d}",font=get_font(14),fill=(228,224,213))
        sheet.save(CONTACT_DIR/f"{seq_id}_{seq_name.replace(' ','_')}.jpg",quality=83,optimize=True)
    # Create a cross-sequence page with the actual ImageMagick binary.
    seq_files=sorted(str(p) for p in CONTACT_DIR.glob("S0[1-9]_*.jpg"))
    subprocess.run(["montage",*seq_files,"-tile","3x3","-geometry","520x292+8+8","-background","#0c1119",str(CONTACT_DIR/"ALL_SEQUENCES_MONTAGE.jpg")],check=True)


def make_audio(sequence_seconds: list[float]) -> tuple[Path,Path,Path]:
    """Original procedural score and sync SFX; no third-party music is used."""
    from scipy.signal import butter, sosfilt
    sr=48000
    total_seconds=sum(sequence_seconds)
    n=int(round(total_seconds*sr))
    t=np.arange(n,dtype=np.float32)/sr
    score=np.zeros((n,2),dtype=np.float32)
    sfx=np.zeros((n,2),dtype=np.float32)
    rng=np.random.default_rng(52026)
    # Low, filtered wind bed. Amplitude breathes by sequence, not on every frame.
    raw=rng.normal(0,1,n).astype(np.float32)
    sos=butter(3,680,fs=sr,output="sos",btype="lowpass")
    wind=sosfilt(sos,raw).astype(np.float32)
    wind/=max(1e-6,float(np.max(np.abs(wind))))
    seq_starts=[];cursor=0.0
    for sec in sequence_seconds:
        seq_starts.append(cursor);cursor+=sec
    for si,start in enumerate(seq_starts):
        end=start+sequence_seconds[si]
        mask=(t>=start)&(t<end)
        local=t[mask]-start
        # Each passage receives a small original minor-chord voicing.
        roots=[73.42,65.41,82.41,55.0,73.42,61.74,55.0,65.41,73.42]
        root=roots[si%len(roots)]
        phase=si*0.91
        chord=(np.sin(2*np.pi*root*local+phase)*.45+
               np.sin(2*np.pi*root*1.5*local+phase*.7)*.22+
               np.sin(2*np.pi*root*2.0*local+phase*1.3)*.09)
        swell=np.sin(np.pi*np.clip(local/max(.01,sequence_seconds[si]),0,1))**.5
        level=[.16,.24,.22,.17,.2,.26,.22,.14,.15][si%9]
        score[mask,0]+= (chord*swell*level).astype(np.float32)
        score[mask,1]+= (np.sin(2*np.pi*root*local+phase+.09)*.45+
                         np.sin(2*np.pi*root*1.5*local+phase*.7+.05)*.22+
                         np.sin(2*np.pi*root*2.0*local+phase*1.3+.12)*.09).astype(np.float32)*swell*level
        # Sparse bell / pluck notes, aligned to scene beats.
        scale=[0,3,5,7,10]
        beat_times=np.arange(start+.35,end,.85)
        for bi,bt in enumerate(beat_times):
            idx0=int(bt*sr);idx1=min(n,idx0+int(.72*sr))
            if idx1<=idx0: continue
            tt=np.arange(idx1-idx0,dtype=np.float32)/sr
            freq=root*2**(scale[(bi+si)%len(scale)]/12)
            env=np.exp(-tt*(3.8 if si in (6,7) else 2.5))
            note=(np.sin(2*np.pi*freq*tt)+.32*np.sin(2*np.pi*freq*2.01*tt))*env*.08
            pan=-.38 if bi%2==0 else .35
            score[idx0:idx1,0]+=note*(1-pan)*.55
            score[idx0:idx1,1]+=note*(1+pan)*.55
        # Ambient noise follows the scene: rift, fire, or quiet close-up.
        ambience=[.035,.105,.055,.04,.055,.065,.13,.055,.025][si%9]
        score[mask,0]+=wind[mask]*ambience
        score[mask,1]+=wind[mask]*ambience*.92

    def add_event(at:float,kind:str,pan:float=0.0,gain:float=0.4):
        begin=max(0,int(at*sr));dur={"thump":.65,"clang":.85,"whoosh":.75,"bell":1.8,"rift":1.2,"crackle":.7}[kind]
        finish=min(n,begin+int(dur*sr));tt=np.arange(finish-begin,dtype=np.float32)/sr
        if not len(tt):return
        if kind=="thump":
            env=np.exp(-tt*7); wave=np.sin(2*np.pi*(85-37*tt)*tt)*env
        elif kind=="clang":
            env=np.exp(-tt*5);wave=(np.sin(2*np.pi*880*tt)+.6*np.sin(2*np.pi*1320*tt)+.25*np.sin(2*np.pi*2210*tt))*env
        elif kind=="whoosh":
            env=np.sin(np.pi*np.clip(tt/dur,0,1))**2
            noise=rng.normal(0,1,len(tt)).astype(np.float32)
            wave=noise*env*.38 + np.sin(2*np.pi*(660-490*tt/dur)*tt)*env*.22
        elif kind=="bell":
            env=np.exp(-tt*2.2);wave=(np.sin(2*np.pi*392*tt)+.45*np.sin(2*np.pi*587.3*tt))*env
        elif kind=="rift":
            env=np.exp(-tt*2);wave=(np.sin(2*np.pi*(38+140*tt/dur)*tt)+.4*np.sin(2*np.pi*54*tt))*env
        else:
            env=np.exp(-tt*5);noise=rng.normal(0,1,len(tt)).astype(np.float32)
            wave=noise*env*.34
        wave=np.asarray(wave,dtype=np.float32)*gain
        sfx[begin:finish,0]+=wave*(1-pan)*.5
        sfx[begin:finish,1]+=wave*(1+pan)*.5

    # Event placement by sequence-local picture beats.
    for si,start in enumerate(seq_starts):
        sec=sequence_seconds[si]
        if si==0: add_event(start+1.7,"bell",-.2,.24)
        elif si==1: add_event(start+.25,"rift",.15,.55);add_event(start+2.9,"whoosh",.25,.35)
        elif si==2: add_event(start+.15,"thump",-.15,.34);add_event(start+3.1,"whoosh",.25,.24)
        elif si==3: add_event(start+2.4,"whoosh",.1,.24)
        elif si in (4,5):
            for k in range(4):
                add_event(start+.55+k*1.05,"whoosh",(-.35 if k%2==0 else .35),.25)
            add_event(start+sec*.56,"clang",0,.62)
            add_event(start+sec*.56+.12,"thump",0,.38)
        elif si==6:
            for k in range(12): add_event(start+.25+k*.6,"crackle",math.sin(k)*.55,.09)
            add_event(start+sec*.62,"thump",-.1,.35)
        elif si==7: add_event(start+1.1,"bell",.2,.18)
        else: add_event(start+sec*.66,"bell",0,.2)
    mix=score+sfx
    # Soft limiter and fade at the very ends.
    peak=max(1e-6,float(np.max(np.abs(mix))))
    mix*=min(1.0,.92/peak)
    fade=int(.65*sr)
    mix[:fade]*=np.linspace(0,1,fade,dtype=np.float32)[:,None]
    mix[-fade:]*=np.linspace(1,0,fade,dtype=np.float32)[:,None]
    score_path=AUDIO_DIR/"PROCEDURAL_SCORE.wav";sfx_path=AUDIO_DIR/"PROCEDURAL_SFX.wav";mix_path=AUDIO_DIR/"FINAL_MIX.wav"
    WORK.mkdir(parents=True,exist_ok=True);AUDIO_DIR.mkdir(parents=True,exist_ok=True)
    def write_wav(path:Path,data:np.ndarray):
        import wave
        pcm=np.clip(data,-1,1)
        pcm=(pcm*32767).astype("<i2")
        with wave.open(str(path),"wb") as wf:
            wf.setnchannels(2);wf.setsampwidth(2);wf.setframerate(sr);wf.writeframes(pcm.tobytes())
    write_wav(score_path,score);write_wav(sfx_path,sfx);write_wav(mix_path,mix)
    return mix_path,score_path,sfx_path


def copy_scripts_to_delivery():
    dst=DELIVERY/"PYTHON_TOOLS"
    dst.mkdir(parents=True,exist_ok=True)
    for p in (ROOT/"production"/"scripts").glob("*.py"):
        shutil.copy2(p,dst/p.name)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true",help="Render 3 sample drawings per sequence into production/work only")
    args=parser.parse_args()
    shots=allocate_shots()
    save_storyboard_csv(shots)
    make_character_reference_sheets(shots)
    make_background_plates()
    if args.preview:
        rows=render_all(shots,preview=True)
        create_preview_contact_sheets(shots,rows)
        return
    inventory=render_all(shots,preview=False)
    create_preview_contact_sheets(shots)
    sequence_seconds=[count/DRAW_FPS for _,_,count,_,_ in SEQUENCES]
    mix,score,sfx=make_audio(sequence_seconds)
    copy_scripts_to_delivery()
    print(f"Created {len(inventory)} drawings; duration={sum(sequence_seconds):.3f}s at {DRAW_FPS} drawings/s")
    print(f"Audio master: {mix}; stems: {score}, {sfx}")
    print("Next: run quality_control.py, then encode with assemble_delivery.py")


if __name__ == "__main__":
    main()
