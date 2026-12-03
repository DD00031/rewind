"""`rewind serve`: the web story player plus the data it reads. Local only by default."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from rewind.config import presets as P
from rewind.webdata import WEB_DIST, index, safe_join


def create_app(out_dir: Path, default_preset: str = "minimal") -> FastAPI:
    app = FastAPI(title="Rewind", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/data/index.json")
    def get_index():
        return index(out_dir, default_preset)

    @app.get("/data/presets/{name}.json")
    def get_preset(name: str):
        try:
            return P.web_json(P.resolve(name))
        except P.PresetError as e:
            raise HTTPException(404, str(e)) from e

    @app.get("/data/{label}/{path:path}")
    def get_data(label: str, path: str):
        folder = safe_join(out_dir, label)
        f = safe_join(folder, path) if folder else None
        if f is None or not f.is_file() or not (path == "stats.json" or path.startswith("media/")):
            raise HTTPException(404)
        return FileResponse(f, headers={"Cache-Control": "no-cache" if path == "stats.json" else "max-age=86400"})

    if (WEB_DIST / "index.html").is_file():
        app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
    else:
        @app.get("/")
        def no_build():
            return HTMLResponse("<p>The web app isn't built. In a checkout run <code>pnpm -C web build</code>, "
                                "or use <code>pnpm -C web dev</code> next to <code>rewind serve</code>.</p>")
    return app
