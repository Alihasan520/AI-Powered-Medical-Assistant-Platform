"""Project configuration."""

from dataclasses import dataclass

MODEL_ID = "google/medgemma-4b-it"

DISCLAIMER = (
    "This system is for educational and research purposes only. "
    "It does not provide a final medical diagnosis. "
    "Final interpretation must be performed by a qualified physician or radiologist."
)


@dataclass(frozen=True)
class ModelConfig:
    """MedGemma loading and generation settings."""

    model_id: str = MODEL_ID
    dtype: str = "bfloat16"
    device_map: str = "auto"
    max_new_tokens_xray: int = 600
    max_new_tokens_chat: int = 450


@dataclass(frozen=True)
class OCRConfig:
    """OCR settings for lab report images."""

    easyocr_confidence: float = 0.20
    tesseract_confidence: float = 20.0
    row_y_tolerance: float = 18.0
    neighbor_y_tolerance: float = 22.0
