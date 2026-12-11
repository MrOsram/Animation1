#!/usr/bin/env python3
"""Run the local render, encode, package and quality-control stages."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
PYTHON = sys.executable


def run(name: str, *args: str) -> None:
    command = [PYTHON, str(SCRIPTS / name), *args]
    print("\n$ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="Regenerate all 576 drawings, audio, and the final MP4")
    parser.add_argument("--preview", action="store_true", help="Render temporary preview stills before the full render")
    args = parser.parse_args()
    if args.render:
        run("analyze_assets.py")
        run("extract_pose_references.py")
        if args.preview:
            run("produce_film.py", "--preview")
        run("produce_film.py")
        run("assemble_delivery.py")
    run("package_project.py")
    run("quality_control.py")


if __name__ == "__main__":
    main()
