import os
from typing import List, Tuple
from fastapi import UploadFile, HTTPException
from backend.app.config import settings

ALLOWED_EXTENSIONS = {".tif", ".tiff", ".png", ".jpg", ".jpeg", ".webp"}


async def validate_upload_files(files: List[UploadFile]) -> List[Tuple[bytes, str]]:
    """
    Validates uploaded files for count, size, extension, and non-empty payload.
    Returns list of (file_bytes, filename).
    """
    if not files or len(files) == 0:
        raise HTTPException(status_code=400, detail="At least one satellite image file is required.")

    if len(files) > 2:
        raise HTTPException(
            status_code=400,
            detail=f"Currently up to 2 images supported (single scene, temporal pair, or optical-SAR pair). Received: {len(files)}."
        )

    max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    validated = []
    for f in files:
        safe_name = os.path.basename(f.filename or "image.png")
        ext = os.path.splitext(safe_name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"File '{safe_name}' has unsupported extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )

        content = await f.read()
        if not content or len(content) == 0:
            raise HTTPException(
                status_code=400,
                detail=f"File '{safe_name}' is empty (0 bytes)."
            )

        if len(content) > max_bytes:
            size_mb = len(content) / (1024 * 1024)
            raise HTTPException(
                status_code=400,
                detail=f"File '{safe_name}' is {size_mb:.1f}MB, which exceeds the limit of {settings.MAX_IMAGE_SIZE_MB}MB."
            )

        validated.append((content, safe_name))

    return validated
