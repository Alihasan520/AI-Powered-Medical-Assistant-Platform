"""JSON parsing and report normalization."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

REQUIRED_REPORT_FIELDS = {
    "image_quality": "",
    "findings": "",
    "impression": "",
    "abnormalities": [],
    "severity": "unknown",
    "recommendations": [],
    "patient_explanation": "",
}


def extract_json_from_model_output(text: str) -> Dict[str, Any]:
    """Extract valid JSON from model output."""
    if not isinstance(text, str):
        raise ValueError("Model output is not a string.")

    text = text.strip()
    if not text:
        raise ValueError("Model returned empty output.")

    text = re.sub(r"^```json", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"^```", "", text).strip()
    text = re.sub(r"```$", "", text).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("No valid JSON object found in model output.")


def normalize_severity(severity: Any) -> str:
    """Normalize severity into normal, mild, moderate, severe, or unknown."""
    text = str(severity).lower()
    severity_rank = {"normal": 0, "mild": 1, "moderate": 2, "severe": 3}

    detected = [level for level in severity_rank if level in text]
    if not detected:
        return "unknown"

    return max(detected, key=lambda level: severity_rank[level])


def ensure_list(value: Any) -> List[str]:
    """Return a clean list of strings."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    return [text] if text else []


def normalize_report(report: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize model report fields for stable downstream processing."""
    normalized = {**REQUIRED_REPORT_FIELDS, **(report or {})}

    normalized["severity"] = normalize_severity(normalized.get("severity", ""))
    normalized["abnormalities"] = ensure_list(normalized.get("abnormalities", []))
    normalized["recommendations"] = ensure_list(normalized.get("recommendations", []))

    if not normalized["recommendations"]:
        normalized["recommendations"] = ["Review by a radiologist is recommended."]

    for key in ["image_quality", "findings", "impression", "patient_explanation"]:
        normalized[key] = str(normalized.get(key, "")).strip()

    if not normalized["patient_explanation"]:
        impression = normalized.get("impression", "")
        if impression:
            normalized["patient_explanation"] = (
                "This AI-generated explanation is based on the radiology-style impression: "
                + impression
            )
        else:
            normalized["patient_explanation"] = (
                "The image should be reviewed by a qualified physician or radiologist."
            )

    return normalized
