from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class DocumentContent:
    source: str
    text: str
    page_images: list[bytes] = field(default_factory=list)  # PNG bytes
    has_text_layer: bool = True


class Extractor(Protocol):
    name: str

    def extract(self, doc: DocumentContent, feedback: str | None = None) -> dict[str, Any]:
        """Return a raw dict shaped like schemas.Invoice. Validation happens in the pipeline."""
        ...
