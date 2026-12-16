import asyncio
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.config import settings


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = ["C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrapped(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for para in text.splitlines():
        line = ""
        for word in para.split():
            candidate = f"{line} {word}".strip()
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                line = candidate
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines


def create_card(name: str, text: str, output: Path, *, aspect: str = "portrait", category_key: str = "birthday") -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    width, height = (1080, 1350) if aspect == "portrait" else (1600, 900)
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    palettes = {
        "birthday": ((32, 38, 90), (170, 72, 112)), "wedding": ((70, 40, 65), (190, 130, 120)),
        "romance": ((80, 20, 50), (205, 70, 110)), "parents": ((34, 80, 68), (180, 145, 78)),
        "family": ((40, 74, 95), (99, 150, 122)), "graduation": ((28, 54, 95), (70, 130, 174)),
        "achievement": ((48, 43, 82), (192, 139, 55)), "teacher": ((42, 75, 65), (178, 135, 98)),
        "work": ((35, 54, 75), (94, 122, 150)), "holiday": ((20, 70, 61), (42, 128, 97)),
        "new_year": ((20, 48, 85), (117, 153, 183)),
    }
    top, bottom = palettes.get(category_key, palettes["birthday"])
    for y in range(height):
        ratio = y / max(height - 1, 1)
        color = tuple(int(top[i] * (1-ratio) + bottom[i] * ratio) for i in range(3))
        for x in range(width):
            pixels[x, y] = color
    draw = ImageDraw.Draw(image)
    margin = int(width * 0.1)
    draw.rounded_rectangle((margin//2, margin//2, width-margin//2, height-margin//2), radius=42, outline=(255, 224, 172), width=4)
    draw.text((width//2, int(height*.22)), "✦  TABRIK  ✦", fill=(255, 224, 172), font=_font(max(24, width//34), True), anchor="mm")
    name_font = _font(max(38, width//18), True)
    draw.text((width//2, int(height*.36)), name[:48], fill="white", font=name_font, anchor="mm")
    body_font = _font(max(25, width//38))
    lines = _wrapped(draw, text[:1800], body_font, width - margin*2)
    line_height = max(34, width//30)
    available = int(height*.44)
    if len(lines)*line_height > available:
        lines = lines[:max(1, available//line_height)]
    y = int(height*.48)
    for line in lines:
        draw.text((width//2, y), line, fill=(255, 250, 240), font=body_font, anchor="mm")
        y += line_height
    draw.text((width//2, int(height*.88)), "Mehr bilan", fill=(255, 224, 172), font=_font(max(22, width//45)), anchor="mm")
    image.save(output, format="PNG", optimize=True)
    return output


async def create_video(name: str, text: str, output: Path, *, aspect: str = "portrait", category_key: str = "birthday") -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is not installed or not on PATH")
    cover = output.with_suffix(".png")
    await asyncio.to_thread(create_card, name, text, cover, aspect=aspect, category_key=category_key)
    output.parent.mkdir(parents=True, exist_ok=True)
    width, height = (720, 1280) if aspect == "portrait" else (1280, 720)
    command = [ffmpeg, "-y", "-loop", "1", "-i", str(cover), "-t", "5", "-vf", f"scale={width}:{height},zoompan=z='min(zoom+0.0007,1.04)':d=125:s={width}x{height}:fps=25,fade=t=in:st=0:d=0.6,fade=t=out:st=4.2:d=0.8", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    result = await asyncio.to_thread(subprocess.run, command, capture_output=True, timeout=90, check=False)
    cover.unlink(missing_ok=True)
    if result.returncode:
        raise RuntimeError("FFmpeg could not render the greeting video")
    return output


def media_path(filename: str) -> Path:
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    return settings.media_dir / filename
