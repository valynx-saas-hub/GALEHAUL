"""SPA shell for same-origin Vercel / production deploys."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse, HttpResponseNotFound


def _spa_root() -> Path:
    return Path(settings.SPA_ROOT)


def serve_spa(request) -> HttpResponse:
    """Serve built Vite files; unknown paths fall back to index.html for client routing."""
    root = _spa_root()
    index = root / "index.html"
    if not index.is_file():
        return HttpResponse(
            "Frontend not built. Run backend/scripts/build_frontend.py or deploy via Vercel.",
            status=404,
            content_type="text/plain",
        )

    rel = request.path.lstrip("/")
    if rel:
        candidate = (root / rel).resolve()
        try:
            candidate.relative_to(root.resolve())
        except ValueError:
            return HttpResponseNotFound()
        if candidate.is_file() and candidate.name != "index.html":
            content_type, _ = mimetypes.guess_type(candidate.name)
            return FileResponse(
                candidate.open("rb"),
                content_type=content_type or "application/octet-stream",
            )

    return FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")