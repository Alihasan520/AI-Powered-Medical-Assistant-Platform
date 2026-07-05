"""Model loading utilities for MedGemma."""

from __future__ import annotations

import os
from typing import Optional, Tuple

import torch
from huggingface_hub import login
from transformers import AutoModelForImageTextToText, AutoProcessor

from .config import MODEL_ID


def get_hf_token() -> Optional[str]:
    """Read Hugging Face token from environment or Colab Secrets."""
    token = os.getenv("HF_TOKEN")
    if token:
        return token

    try:
        from google.colab import userdata  # type: ignore

        token = userdata.get("HF_TOKEN")
        return token if token else None
    except Exception:
        return None


def login_huggingface(token: Optional[str] = None) -> Optional[str]:
    """Login to Hugging Face when a token is available."""
    token = token or get_hf_token()
    if token:
        login(token=token)
    return token


def resolve_torch_dtype(dtype_name: str) -> torch.dtype:
    """Convert a dtype name into a torch dtype."""
    normalized = str(dtype_name).lower().strip()

    if normalized in {"bf16", "bfloat16"}:
        return torch.bfloat16
    if normalized in {"fp16", "float16", "half"}:
        return torch.float16
    if normalized in {"fp32", "float32", "float"}:
        return torch.float32

    raise ValueError(f"Unsupported dtype: {dtype_name}")


def load_medgemma_model(
    model_id: str = MODEL_ID,
    dtype: str = "bfloat16",
    device_map: str = "auto",
    token: Optional[str] = None,
) -> Tuple[object, object]:
    """
    Load MedGemma processor and model.

    Returns:
        processor, model
    """
    token = login_huggingface(token)
    torch_dtype = resolve_torch_dtype(dtype)

    processor = AutoProcessor.from_pretrained(model_id, token=token)

    model = AutoModelForImageTextToText.from_pretrained(
        model_id,
        token=token,
        torch_dtype=torch_dtype,
        device_map=device_map,
    )

    return processor, model


def get_model_device(model: object) -> torch.device:
    """Get the primary model device safely."""
    device = getattr(model, "device", None)
    if device is not None:
        return torch.device(device)

    try:
        return next(model.parameters()).device  # type: ignore[attr-defined]
    except Exception:
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
