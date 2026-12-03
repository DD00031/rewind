"""`rewind serve`: the web story player plus the data it reads. Local only by default."""

from __future__ import annotations

from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from rewind.config import presets as P
from rewind.webdata import WEB_DIST, index, safe_join


LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def create_app(out_dir: Path, default_preset: str = "minimal") -> FastAPI:
    app = FastAPI(title="Rewind", docs_url=None, redoc_url=None, openapi_url=None)

    def local(request: Request) -> bool:
        # Presets are written to this user's config: only the machine itself may do that, even with --host 0.0.0.0.
        return (request.client.host if request.client else "") in LOOPBACK

    @app.get("/data/index.json")
    def get_index(request: Request):
        return index(out_dir, default_preset, editable=local(request))

    @app.put("/api/presets/{name}")
    def put_preset(name: str, request: Request, body: dict = Body(...)):
        if not local(request):
            raise HTTPException(403, "presets can only be saved from this machine")
        try:
            return P.web_json(P.save_user(name, body))
        except (P.PresetError, ValueError) as e:
            raise HTTPException(400, str(e)) from e

    @app.delete("/api/presets/{name}")
    def delete_preset(name: str, request: Request):
        if not local(request):
            raise HTTPException(403, "presets can only be deleted from this machine")
        try:
            P.delete_user(name)
        except P.PresetError as e:
            raise HTTPException(404, str(e)) from e
        return {"deleted": name, "still_known": name in P.find_files()}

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
