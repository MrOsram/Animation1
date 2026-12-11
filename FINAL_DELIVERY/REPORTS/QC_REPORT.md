# Delivery quality control

- Title: *The Red Rift* / شکاف سرخ.
- Target: 1920×1080, H.264/AAC, 24fps, 48 seconds.
- Animation: 576 independently authored drawings at 12 drawings/s, held on twos in the 24fps MP4; no AI interpolation.

## Automated results

| Check | Status | Details |
|---|---|---|
| Frame inventory | PASS | 576 rows; expected 576 |
| All frame files decode at 1920×1080 | PASS | checked 576 entries; no decode, size or SHA-256 errors |
| At least 48 genuinely distinct renderings per sequence | PASS | S01 48 unique drawings, S02 60 unique drawings, S03 72 unique drawings, S04 72 unique drawings, S05 60 unique drawings, S06 60 unique drawings, S07 96 unique drawings, S08 48 unique drawings, S09 60 unique drawings |
| Storyboard source mapping | PASS | 37 shots; SH01 and storyboard position 35 use source item 35; SH21 is the item-32 blade-contact insert |
| Original source artwork remains unchanged | PASS | verified 36 original SHA-256 digests |
| Derived clean plates | PASS | bridge_clean.jpg 910×900, patrol_clean.jpg 1000×900 |
| Pose cutout alpha channels | PASS | 17 RGBA cutouts; all have non-opaque alpha ranges |
| Audio master format/duration | PASS | PCM 2 ch / 48000 Hz / 48.000s |
| Final MP4 streams/metadata | PASS | h264 1920×1080 @ 24/1; 1152 frames / 48.000s; audio aac 48000 Hz, 2 ch; 31,925,594 bytes; SHA-256 4336cbb1bfaa6c745ebc57450d25ef680a707716335279118b5042f7fdcf11e0 |
| Full MP4 decode | PASS | full video/audio decode completed with no FFmpeg errors |

## Visual review and limitations

- Reviewed the all-sequences montage and selected S02/S04/S05/S06/S08/S09 sheets, the opening torii, three SH21 insert frames, and both clean plates. This was a spot-check, not a frame-by-frame art review.
- The opening Persian line is ‘همه‌چیز از اون شب شروع شد’; SH01 and storyboard position 35 both use the Walking Past the Torii artwork.
- The action uses a procedural silhouette rig and per-frame effects; this is not traditional hand-painted animation or a native Blender/OpenToonz project.

Overall automated status: **PASS** (10/10 passed).
