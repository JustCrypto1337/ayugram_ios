from __future__ import annotations

import os
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates

from storage import Storage


def create_dashboard_app(storage: Storage, media_root: str, token: str) -> FastAPI:
    templates_path = os.path.join(os.path.dirname(__file__), "templates")
    templates = Jinja2Templates(directory=templates_path)
    app = FastAPI()

    async def require_token(request: Request) -> None:
        header_token = request.headers.get("X-Auth-Token")
        query_token = request.query_params.get("token")
        if token and (header_token == token or query_token == token):
            return
        raise HTTPException(status_code=401, detail="Unauthorized")

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request, auth: None = Depends(require_token)) -> HTMLResponse:  # noqa: ARG001
        params = request.query_params
        chat_id = _get_int(params.get("chat_id"))
        has_media = _get_bool(params.get("has_media"))
        search = params.get("search") or None
        messages = await storage.list_messages(
            limit=200,
            chat_id=chat_id,
            has_media=has_media,
            search=search,
        )
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "messages": messages,
                "chat_id": chat_id or "",
                "search": search or "",
                "has_media": params.get("has_media", ""),
                "token": token,
            },
        )

    @app.get("/messages/{chat_id}/{message_id}", response_class=HTMLResponse)
    async def message_detail(
        chat_id: int,
        message_id: int,
        request: Request,
        auth: None = Depends(require_token),  # noqa: ARG001
    ) -> HTMLResponse:
        record = await storage.get_message(chat_id, message_id)
        if not record:
            raise HTTPException(status_code=404, detail="Message not found")
        edits = await storage.get_edits(chat_id, message_id)
        return templates.TemplateResponse(
            "detail.html",
            {
                "request": request,
                "message": record,
                "edits": edits,
                "token": token,
            },
        )

    @app.get("/media/{chat_id}/{message_id}")
    async def download_media(
        chat_id: int,
        message_id: int,
        request: Request,
        auth: None = Depends(require_token),  # noqa: ARG001
    ) -> FileResponse:
        record = await storage.get_message(chat_id, message_id)
        if not record or not record.get("media_path"):
            raise HTTPException(status_code=404, detail="Media not found")
        path = record["media_path"]
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="File does not exist")
        filename = os.path.basename(path)
        return FileResponse(path, filename=filename)

    return app


def _get_int(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _get_bool(value: Optional[str]) -> Optional[bool]:
    if not value:
        return None
    lowered = value.lower()
    if lowered in {"1", "true", "yes"}:
        return True
    if lowered in {"0", "false", "no"}:
        return False
    return None
