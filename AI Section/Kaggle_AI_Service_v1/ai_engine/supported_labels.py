"""Supported Chest X-ray labels for project evaluation and organization.

These labels are used for expected-label files and evaluation helpers. They are
not a guarantee of final diagnostic performance.
"""

from __future__ import annotations

from typing import Dict, List

SUPPORTED_XRAY_LABELS: List[str] = [
    "normal",
    "cardiomegaly",
    "pleural_effusion",
    "effusion",
    "pneumonia",
    "opacity",
    "consolidation",
    "pneumothorax",
    "pulmonary_edema",
    "atelectasis",
    "nodule",
    "mass",
    "nodule_or_mass",
    "abnormal",
    "unknown",
]

LABEL_ALIASES: Dict[str, str] = {
    "pleural effusion": "pleural_effusion",
    "effusion": "effusion",
    "pneumonia-related opacity": "pneumonia",
    "pneumonia_related_opacity": "pneumonia",
    "enlarged heart": "cardiomegaly",
    "edema": "pulmonary_edema",
    "pulmonary edema": "pulmonary_edema",
    "nodule/mass": "nodule_or_mass",
    "nodule / mass": "nodule_or_mass",
    "sample_xray": "unknown",
    "sample": "unknown",
    "": "unknown",
}


def normalize_expected_label(label: str) -> str:
    """Normalize an expected label to a project-supported label."""
    cleaned = str(label or "").strip().lower().replace("-", "_")
    cleaned = "_".join(cleaned.split())

    alias_key = str(label or "").strip().lower()
    if alias_key in LABEL_ALIASES:
        return LABEL_ALIASES[alias_key]

    if cleaned in SUPPORTED_XRAY_LABELS:
        return cleaned

    return "unknown"
