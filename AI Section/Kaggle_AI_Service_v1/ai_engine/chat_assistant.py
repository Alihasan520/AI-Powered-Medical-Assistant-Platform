"""Context-aware chat assistant."""

from __future__ import annotations

from typing import Dict, Optional

import torch

from .config import ModelConfig
from .context_builder import build_case_context, build_combined_case_context
from .model_loader import get_model_device, resolve_torch_dtype
from .prompts import CHAT_SYSTEM_PROMPT, COMBINED_CHAT_SYSTEM_PROMPT


def _generate_from_messages(
    processor: object,
    model: object,
    messages: list,
    max_new_tokens: int,
    dtype: str = "bfloat16",
) -> str:
    """Generate assistant text from chat messages."""
    inputs = processor.apply_chat_template(  # type: ignore[attr-defined]
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
    )

    device = get_model_device(model)
    torch_dtype = resolve_torch_dtype(dtype)

    if device.type == "cuda":
        inputs = inputs.to(device, dtype=torch_dtype)
    else:
        inputs = inputs.to(device)

    input_len = inputs["input_ids"].shape[-1]

    with torch.inference_mode():
        output = model.generate(  # type: ignore[attr-defined]
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
        )

    generated_tokens = output[0][input_len:]
    return processor.decode(generated_tokens, skip_special_tokens=True).strip()  # type: ignore[attr-defined]


def chat_with_case(
    case: Dict,
    question: str,
    processor: object,
    model: object,
    config: Optional[ModelConfig] = None,
) -> str:
    """Ask a question using only one X-ray case context."""
    config = config or ModelConfig()
    case_context = build_case_context(case)

    user_prompt = f"""
Provided case context:
{case_context}

User question:
{question}

Answer based only on the provided context.
""".strip()

    messages = [
        {"role": "system", "content": [{"type": "text", "text": CHAT_SYSTEM_PROMPT}]},
        {"role": "user", "content": [{"type": "text", "text": user_prompt}]},
    ]

    return _generate_from_messages(
        processor=processor,
        model=model,
        messages=messages,
        max_new_tokens=config.max_new_tokens_chat,
        dtype=config.dtype,
    )


def chat_with_case_and_labs(
    case: Dict,
    lab_context: str,
    question: str,
    processor: object,
    model: object,
    config: Optional[ModelConfig] = None,
) -> str:
    """Ask a question using both X-ray report and lab context."""
    config = config or ModelConfig()
    combined_context = build_combined_case_context(case, lab_context)

    user_prompt = f"""
Provided medical context:
{combined_context}

User question:
{question}

Answer based only on the provided context.
""".strip()

    messages = [
        {"role": "system", "content": [{"type": "text", "text": COMBINED_CHAT_SYSTEM_PROMPT}]},
        {"role": "user", "content": [{"type": "text", "text": user_prompt}]},
    ]

    return _generate_from_messages(
        processor=processor,
        model=model,
        messages=messages,
        max_new_tokens=config.max_new_tokens_chat,
        dtype=config.dtype,
    )
