"""Secure file upload validation and storage."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Optional, Tuple

import aiofiles
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

logger = logging.getLogger(__name__)

# Magic byte signatures
SIGNATURES = {
    "jpg": [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "png": [b"\x89PNG\r\n\x1a\n"],
    "pdf": [b"%PDF"],
}


class FileService:
    def __init__(self):
        settings.ensure_directories()

    async def save_upload(
        self,
        file: UploadFile,
        user_id: int,
        side: str = "front",
    ) -> Tuple[str, str, Path]:
        filename = file.filename or "upload"
        ext = Path(filename).suffix.lower().lstrip(".")
        if ext not in settings.allowed_extensions_list:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type '.{ext}'. Allowed: {settings.allowed_extensions}",
            )

        content = await file.read()
        max_bytes = settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File exceeds {settings.max_upload_size_mb}MB limit",
            )
        if len(content) == 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")

        self._validate_signature(content, ext)

        # Convert PDF first page to image if needed
        if ext == "pdf":
            content, ext = self._pdf_to_png_bytes(content)

        doc_id = uuid.uuid4().hex
        safe_name = f"{user_id}_{doc_id}_{side}.{ext}"
        dest = settings.upload_dir / safe_name
        async with aiofiles.open(dest, "wb") as out:
            await out.write(content)

        # Do not log personal document content
        logger.info("Stored upload for user_id=%s side=%s bytes=%s", user_id, side, len(content))
        return filename, ext, dest

    def _validate_signature(self, content: bytes, ext: str) -> None:
        expected = SIGNATURES.get(ext, [])
        if not expected:
            return
        if not any(content.startswith(sig) for sig in expected):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match declared type (signature check failed)",
            )

    def _pdf_to_png_bytes(self, content: bytes) -> Tuple[bytes, str]:
        """Render first PDF page to PNG using PyMuPDF if available, else reject."""
        try:
            import fitz  # PyMuPDF
            import io
            from PIL import Image

            doc = fitz.open(stream=content, filetype="pdf")
            if doc.page_count < 1:
                raise HTTPException(status_code=400, detail="PDF has no pages")
            page = doc.load_page(0)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue(), "png"
        except ImportError:
            # Fallback: store is not image-processable without renderer
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "PDF support requires PyMuPDF (pymupdf). Install it or upload JPG/PNG."
                ),
            )

    def delete_path(self, path: Optional[str]) -> None:
        if not path:
            return
        try:
            p = Path(path)
            if p.exists() and p.is_file():
                p.unlink()
        except OSError as exc:
            logger.warning("Failed to delete file: %s", exc)
