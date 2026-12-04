"""Local FastAPI backend for the pywin control deck.

Serves the built React app and exposes real Python endpoints that the
browser calls. Right now that is image cropping via Pillow, which mirrors
scripts/crop_image.py exactly - same library, same export rules.

Run it:
    py server/run.py          (http://127.0.0.1:8000)
"""

from __future__ import annotations

import io
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError

BASE_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = BASE_DIR / "web" / "dist"

MAX_BYTES = 30 * 1024 * 1024
FORMATS = {
    "png": ("PNG", "image/png", ".png"),
    "jpeg": ("JPEG", "image/jpeg", ".jpg"),
    "webp": ("WEBP", "image/webp", ".webp"),
}

app = FastAPI(title="pywin local server", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, object]:
    return {
        "ok": True,
        "backend": "fastapi",
        "pillow": Image.__version__,
        "dist": DIST_DIR.is_dir(),
        "time": time.time(),
    }


@app.post("/api/crop")
async def crop(
    file: UploadFile = File(...),
    x: float = Form(...),
    y: float = Form(...),
    width: float = Form(...),
    height: float = Form(...),
    format: str = Form("png"),
    quality: int = Form(92),
) -> Response:
    """Crop an uploaded image and return the encoded result."""
    fmt = FORMATS.get(format.lower())
    if fmt is None:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {format}")
    pil_format, mime, extension = fmt

    raw = await file.read(MAX_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file.")
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Image is larger than 30 MB.")

    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except UnidentifiedImageError as error:
        raise HTTPException(status_code=415, detail="That file is not a readable image.") from error

    if image.mode in {"P", "LA"}:
        image = image.convert("RGBA")

    left = max(0, min(int(round(x)), image.width - 1))
    top = max(0, min(int(round(y)), image.height - 1))
    right = max(left + 1, min(int(round(x + width)), image.width))
    bottom = max(top + 1, min(int(round(y + height)), image.height))

    cropped = image.crop((left, top, right, bottom))

    if pil_format == "JPEG":
        # JPEG has no alpha channel; flatten onto white like the script does.
        if cropped.mode in {"RGBA", "LA", "P"}:
            rgba = cropped.convert("RGBA")
            flat = Image.new("RGB", rgba.size, "white")
            flat.paste(rgba, mask=rgba.split()[-1])
            cropped = flat
        elif cropped.mode != "RGB":
            cropped = cropped.convert("RGB")

    buffer = io.BytesIO()
    save_args: dict[str, object] = {}
    if pil_format in {"JPEG", "WEBP"}:
        save_args["quality"] = max(50, min(int(quality), 100))
        save_args["optimize"] = True
    cropped.save(buffer, format=pil_format, **save_args)
    payload = buffer.getvalue()

    stem = Path(file.filename or "image").stem or "image"
    safe_stem = "".join(c for c in stem if c.isalnum() or c in "-_ ").strip()[:80] or "image"

    return Response(
        content=payload,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_stem}-crop{extension}"',
            "X-Crop-Size": f"{cropped.width}x{cropped.height}",
        },
    )


if DIST_DIR.is_dir():
    app.mount("/", StaticFiles(directory=DIST_DIR, html=True), name="web")
