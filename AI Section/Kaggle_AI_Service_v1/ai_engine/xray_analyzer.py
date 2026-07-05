"""Chest X-ray analysis using MedGemma."""

from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List, Optional

import torch
from PIL import Image

from .alert_engine import generate_alerts
from .config import ModelConfig
from .json_parser import extract_json_from_model_output, normalize_report
from .model_loader import get_model_device, resolve_torch_dtype
from .prompts import XRAY_ANALYSIS_PROMPT


class XRayAnalyzer:
    """Analyze Chest X-ray images using an already loaded MedGemma model."""

    def __init__(self, processor: object, model: object, config: Optional[ModelConfig] = None):
        self.processor = processor
        self.model = model
        self.config = config or ModelConfig()

    def _prepare_inputs(self, image: Image.Image):
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": XRAY_ANALYSIS_PROMPT},
                    {"type": "image", "image": image},
                ],
            }
        ]

        inputs = self.processor.apply_chat_template(  # type: ignore[attr-defined]
            messages,
            add_generation_prompt=True,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        )

        device = get_model_device(self.model)
        dtype = resolve_torch_dtype(self.config.dtype)

        if device.type == "cuda":
            return inputs.to(device, dtype=dtype)
        return inputs.to(device)

    def infer(self, image: Image.Image, max_new_tokens: Optional[int] = None) -> str:
        """Run MedGemma direct generation and return decoded text."""
        max_new_tokens = max_new_tokens or self.config.max_new_tokens_xray
        image = image.convert("RGB")
        inputs = self._prepare_inputs(image)
        input_len = inputs["input_ids"].shape[-1]

        with torch.inference_mode():
            generation = self.model.generate(  # type: ignore[attr-defined]
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
            )

        generated_tokens = generation[0][input_len:]
        return self.processor.decode(  # type: ignore[attr-defined]
            generated_tokens,
            skip_special_tokens=True,
        ).strip()

    def analyze_image(self, image_path: str) -> Dict[str, Any]:
        """Analyze one Chest X-ray image and return a structured result."""
        if not os.path.exists(image_path):
            return {
                "image_path": image_path,
                "status": "failed",
                "error": "Image file not found.",
                "raw_output": "",
            }

        raw_output = ""
        try:
            image = Image.open(image_path).convert("RGB")
            raw_output = self.infer(image)
            report = extract_json_from_model_output(raw_output)
            report = normalize_report(report)
            alerts = generate_alerts(report)

            return {
                "image_path": image_path,
                "status": "success",
                "report": report,
                "alerts": alerts,
                "raw_output": raw_output,
            }
        except Exception as exc:
            return {
                "image_path": image_path,
                "status": "failed",
                "error": str(exc),
                "raw_output": raw_output,
            }


def batch_analyze_xrays(
    analyzer: XRayAnalyzer,
    test_cases: Iterable[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Analyze multiple X-ray cases."""
    results: List[Dict[str, Any]] = []

    for case in test_cases:
        name = case.get("name", os.path.basename(case.get("path", "Unknown")))
        print(f"Analyzing: {name} ...")

        output = analyzer.analyze_image(case["path"])
        output["case_name"] = name
        output["expected"] = case.get("expected", "")
        results.append(output)

    return results
