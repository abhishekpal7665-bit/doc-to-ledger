from .base import DocumentContent, Extractor

__all__ = ["DocumentContent", "Extractor", "build_extractor"]


def build_extractor(settings) -> Extractor:
    if settings.extractor == "rules":
        from .rules import RuleBasedExtractor

        return RuleBasedExtractor()
    if settings.extractor == "ollama":
        from .ollama import OllamaExtractor

        return OllamaExtractor(
            model=settings.model, base_url=settings.ollama_url, use_vision=settings.use_vision
        )
    raise ValueError(f"Unknown extractor: {settings.extractor!r}")
