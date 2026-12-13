"""Read PDFs and images into text plus page images. Scans are detected automatically."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .extractors.base import DocumentContent

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
SUPPORTED_SUFFIXES = {".pdf", ".txt"} | IMAGE_SUFFIXES
MIN_TEXT_CHARS = 40


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_document(
    path: str | Path, with_images: bool = False, dpi: int = 150, max_pages: int = 10
) -> DocumentContent:
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".txt":
        return DocumentContent(str(path), path.read_text(encoding="utf-8"), [], True)
    if suffix in IMAGE_SUFFIXES:
        return DocumentContent(str(path), "", [path.read_bytes()], False)
    if suffix != ".pdf":
        raise ValueError(f"Unsupported file type: {suffix}")

    import fitz  # PyMuPDF, imported lazily so pure-logic modules stay lightweight

    with fitz.open(path) as pdf:
        pages = list(pdf)[:max_pages]
        text = "\n".join(page.get_text("text") for page in pages)
        has_text = len(text.strip()) >= MIN_TEXT_CHARS
        images: list[bytes] = []
        if with_images or not has_text:
            images = [page.get_pixmap(dpi=dpi).tobytes("png") for page in pages]
    return DocumentContent(str(path), text, images, has_text)
