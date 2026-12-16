from html import escape
from uuid import uuid4

from app.config import settings


def token() -> str:
    return uuid4().hex + uuid4().hex[:8]


def public_url(value: str) -> str | None:
    return f"{settings.public_base_url.rstrip('/')}/g/{value}" if settings.public_base_url else None


def render_page(name: str, message: str, image_url: str | None = None) -> str:
    image = f'<img src="{escape(image_url, quote=True)}" alt="Tabrik rasmi" style="max-width:100%;border-radius:18px;margin:12px 0">' if image_url else ""
    return f"""<!doctype html><html lang="uz"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(name)} uchun tabrik</title><style>body{{margin:0;min-height:100vh;display:grid;place-items:center;background:linear-gradient(145deg,#20265a,#ad4870);font-family:system-ui,sans-serif;color:#fff}}main{{max-width:680px;margin:24px;padding:48px 36px;text-align:center;border:1px solid #ffdfaa;border-radius:28px;background:#ffffff12;box-shadow:0 20px 70px #0004}}h1{{color:#ffe0ac}}p{{font-size:1.2rem;line-height:1.8;white-space:pre-wrap;animation:fade .8s ease-out}}@keyframes fade{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}</style><main><div>✦ TABRIK AI ✦</div><h1>{escape(name)}</h1>{image}<p>{escape(message)}</p><small>Mehr bilan yaratilgan</small></main></html>"""
