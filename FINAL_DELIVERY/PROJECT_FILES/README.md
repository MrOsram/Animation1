# The Red Rift — editable production source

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
