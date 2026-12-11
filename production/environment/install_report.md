# Production environment and reproducibility

Recorded 2026-12-10 UTC. Main render was authored with Python 3.11, Pillow, NumPy, OpenCV, SciPy, `arabic-reshaper`, and `python-bidi`. Local FFmpeg and FFprobe binaries are installed from the npm packages listed in `production/.tools/npm/package.json`.

## Tool limitations

- The environment has no GPU. Blender's `bpy` package was tested previously but could not import because X11/GL system libraries were missing; no `.blend` file is claimed.
- OpenToonz was not installed or available as a command-line tool; no native `.tnz` file is claimed.
- No generative AI model or cloud inference was run. The animation uses a deterministic Python/Pillow 2D pose rig and per-frame effects. G'MIC, where used for a line-art preview, is an image-processing filter, not a generative model.
- FFmpeg is supplied locally by `@ffmpeg-installer/linux-x64`; FFprobe by `@ffprobe-installer/linux-x64`.

## Rebuild

```bash
python3 -m venv production/.venv
production/.venv/bin/pip install -r production/requirements.txt
npm install --prefix production/.tools/npm @ffmpeg-installer/linux-x64@4.1.0 @ffprobe-installer/linux-x64@5.2.0
TERM=dumb production/.venv/bin/python production/scripts/analyze_assets.py
TERM=dumb production/.venv/bin/python production/scripts/extract_pose_references.py
TERM=dumb production/.venv/bin/python production/scripts/produce_film.py --preview
TERM=dumb production/.venv/bin/python production/scripts/produce_film.py
TERM=dumb production/.venv/bin/python production/scripts/assemble_delivery.py
TERM=dumb production/.venv/bin/python production/scripts/package_project.py
TERM=dumb production/.venv/bin/python production/scripts/quality_control.py
```

Blender/OpenToonz are optional and are not required to render or watch the approved MP4.
