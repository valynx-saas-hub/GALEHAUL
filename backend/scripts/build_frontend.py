"""Build the Vite app and copy output into backend/static/spa for collectstatic."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
FRONTEND_DIR = REPO_ROOT / "frontend"
SPA_DIR = BACKEND_DIR / "static" / "spa"


def main() -> None:
    if not (FRONTEND_DIR / "package.json").is_file():
        raise SystemExit(f"Frontend not found: {FRONTEND_DIR}")

    env = os.environ.copy()
    env.setdefault("VITE_API_BASE", "")
    env.setdefault("VITE_BASE", "/static/spa/")

    npm = "npm.cmd" if sys.platform == "win32" else "npm"
    subprocess.run([npm, "run", "build"], cwd=FRONTEND_DIR, env=env, check=True)

    dist = FRONTEND_DIR / "dist"
    if not (dist / "index.html").is_file():
        raise SystemExit(f"Vite build missing index.html in {dist}")

    if SPA_DIR.exists():
        shutil.rmtree(SPA_DIR)
    shutil.copytree(dist, SPA_DIR)
    print(f"Copied frontend dist -> {SPA_DIR}")


if __name__ == "__main__":
    main()