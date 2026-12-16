from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import Greeting
from app.services.ecard import render_page

web_app = FastAPI(title="TABRIK AI e-cards", docs_url=None, redoc_url=None)


@web_app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@web_app.get("/g/{share_token}", response_class=HTMLResponse)
async def greeting_page(share_token: str) -> HTMLResponse:
    if len(share_token) < 24 or len(share_token) > 64:
        raise HTTPException(status_code=404)
    async with SessionLocal() as session:
        greeting = await session.scalar(select(Greeting).where(Greeting.share_token == share_token))
        if greeting is None:
            raise HTTPException(status_code=404)
        image_url = f"/media/{share_token}" if greeting.media_path else None
        return HTMLResponse(render_page(greeting.recipient, greeting.text, image_url))


@web_app.get("/media/{share_token}")
async def greeting_image(share_token: str) -> FileResponse:
    async with SessionLocal() as session:
        greeting = await session.scalar(select(Greeting).where(Greeting.share_token == share_token))
        if greeting is None or not greeting.media_path:
            raise HTTPException(status_code=404)
        media_path = __import__("pathlib").Path(greeting.media_path).resolve()
        media_root = settings.media_dir.resolve()
        if media_root not in media_path.parents or not media_path.is_file() or media_path.suffix.lower() != ".png":
            raise HTTPException(status_code=404)
        return FileResponse(media_path, media_type="image/png")
