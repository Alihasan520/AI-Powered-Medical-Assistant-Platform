"""Laboratory report OCR and structuring utilities for the remote AI service."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

_OCR_READER = None


@dataclass(frozen=True)
class LabDefinition:
    name: str
    aliases: Tuple[str, ...]
    default_unit: str = ""
    default_low: Optional[float] = None
    default_high: Optional[float] = None


LAB_DEFINITIONS: Tuple[LabDefinition, ...] = (
    LabDefinition("WBC", ("wbc", "white blood cell", "white blood cells", "leukocyte", "leukocytes"), "10^9/L", 4.0, 11.0),
    LabDefinition("RBC", ("rbc", "red blood cell", "red blood cells"), "10^12/L", 4.0, 6.0),
    LabDefinition("Hemoglobin", ("hemoglobin", "haemoglobin", "hgb", "hb"), "g/dL", 12.0, 17.5),
    LabDefinition("Hematocrit", ("hematocrit", "haematocrit", "hct"), "%", 36.0, 52.0),
    LabDefinition("Platelets", ("platelets", "plt", "platelet count"), "10^9/L", 150.0, 450.0),
    LabDefinition("Neutrophils", ("neutrophils", "neutrophil", "neut", "neut%"), "%", 40.0, 75.0),
    LabDefinition("Lymphocytes", ("lymphocytes", "lymphocyte", "lymph", "lymph%"), "%", 20.0, 45.0),
    LabDefinition("CRP", ("crp", "c reactive protein", "c-reactive protein"), "mg/L", 0.0, 5.0),
    LabDefinition("ESR", ("esr", "erythrocyte sedimentation rate"), "mm/hr", 0.0, 20.0),
    LabDefinition("Creatinine", ("creatinine", "creat"), "mg/dL", 0.6, 1.3),
    LabDefinition("Urea", ("urea", "blood urea"), "mg/dL", 15.0, 45.0),
    LabDefinition("Glucose", ("glucose", "blood glucose", "fasting glucose"), "mg/dL", 70.0, 110.0),
    LabDefinition("ALT", ("alt", "sgpt"), "U/L", 0.0, 45.0),
    LabDefinition("AST", ("ast", "sgot"), "U/L", 0.0, 40.0),
    LabDefinition("Sodium", ("sodium", "na", "na+"), "mmol/L", 135.0, 145.0),
    LabDefinition("Potassium", ("potassium", "k", "k+"), "mmol/L", 3.5, 5.1),
    LabDefinition("D-dimer", ("d-dimer", "d dimer", "ddimer"), "ng/mL", 0.0, 500.0),
)


def _get_easyocr_reader():
    global _OCR_READER
    if _OCR_READER is None:
        import easyocr
        _OCR_READER = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _OCR_READER


def extract_text_from_lab_image(image_path: str) -> str:
    """Run OCR on a laboratory report image and return line-preserved text."""
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Lab image not found: {image_path}")

    reader = _get_easyocr_reader()
    result = reader.readtext(str(path), detail=0, paragraph=False)
    lines = [str(item).strip() for item in result if str(item).strip()]
    return "\n".join(lines)


def _norm(text: str) -> str:
    text = text.lower()
    text = text.replace("µ", "u")
    text = re.sub(r"[^a-z0-9+%./\-^\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _alias_found(normalized_line: str, alias: str) -> bool:
    alias_norm = _norm(alias)
    if not alias_norm:
        return False
    if len(alias_norm) <= 3 and alias_norm.replace("+", "").isalnum():
        return re.search(rf"(?<![a-z0-9]){re.escape(alias_norm)}(?![a-z0-9])", normalized_line) is not None
    return alias_norm in normalized_line


def _numbers(text: str) -> List[float]:
    values: List[float] = []
    for raw in re.findall(r"[-+]?\d+(?:[.,]\d+)?", text):
        try:
            values.append(float(raw.replace(",", ".")))
        except ValueError:
            pass
    return values


def _reference_range_from_text(text: str) -> Tuple[Optional[float], Optional[float]]:
    patterns = [
        r"(?:ref(?:erence)?\s*)?(?:range)?\s*[:=]?\s*([-+]?\d+(?:[.,]\d+)?)\s*[-–—]\s*([-+]?\d+(?:[.,]\d+)?)",
        r"\b([-+]?\d+(?:[.,]\d+)?)\s+to\s+([-+]?\d+(?:[.,]\d+)?)\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            try:
                return float(match.group(1).replace(",", ".")), float(match.group(2).replace(",", "."))
            except ValueError:
                return None, None
    return None, None


def _unit_from_text(text: str, default: str) -> str:
    candidates = [
        r"10\^?\s*9\s*/\s*l",
        r"10\^?\s*12\s*/\s*l",
        r"x\s*10\^?\s*9\s*/\s*l",
        r"x\s*10\^?\s*12\s*/\s*l",
        r"mg\s*/\s*dl",
        r"mg\s*/\s*l",
        r"g\s*/\s*dl",
        r"mmol\s*/\s*l",
        r"mm\s*/\s*hr",
        r"u\s*/\s*l",
        r"%",
        r"ng\s*/\s*ml",
    ]
    for pattern in candidates:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            unit = match.group(0)
            unit = re.sub(r"\s+", "", unit)
            unit = unit.replace("x10", "10")
            unit = unit.replace("/l", "/L").replace("/dl", "/dL").replace("/ml", "/mL")
            unit = unit.replace("mg", "mg").replace("g", "g").replace("mmol", "mmol")
            return unit
    return default


def _status(value: float, low: Optional[float], high: Optional[float], source_text: str) -> str:
    upper = source_text.upper()
    if re.search(r"(?<![A-Z])H(?![A-Z])|HIGH|↑", upper):
        return "high"
    if re.search(r"(?<![A-Z])L(?![A-Z])|LOW|↓", upper):
        return "low"
    if low is not None and value < low:
        return "low"
    if high is not None and value > high:
        return "high"
    if low is not None or high is not None:
        return "normal"
    return "unknown"


def _value_after_alias(window: str, aliases: Iterable[str]) -> Optional[float]:
    normalized = _norm(window)
    best_index: Optional[int] = None
    for alias in aliases:
        idx = normalized.find(_norm(alias))
        if idx >= 0 and (best_index is None or idx < best_index):
            best_index = idx
    if best_index is None:
        nums = _numbers(window)
        return nums[0] if nums else None

    tail = normalized[best_index:]
    nums = _numbers(tail)
    if not nums:
        return None
    return nums[0]


def parse_lab_text(raw_text: str) -> Dict[str, Any]:
    """Extract known lab values from OCR text."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    lab_data: Dict[str, Any] = {}

    for definition in LAB_DEFINITIONS:
        for i, line in enumerate(lines):
            normalized_line = _norm(line)
            if not any(_alias_found(normalized_line, alias) for alias in definition.aliases):
                continue

            window_lines = lines[i : min(len(lines), i + 3)]
            window = " ".join(window_lines)
            value = _value_after_alias(window, definition.aliases)
            if value is None:
                continue

            low, high = _reference_range_from_text(window)
            if low is None and high is None:
                low, high = definition.default_low, definition.default_high

            unit = _unit_from_text(window, definition.default_unit)
            lab_data[definition.name] = {
                "value": value,
                "unit": unit,
                "status": _status(value, low, high, window),
                "normal_range": {"low": low, "high": high},
                "source_text": window,
            }
            break

    return lab_data


def build_lab_context(lab_data: Dict[str, Any], raw_text: str) -> str:
    if not lab_data:
        if raw_text.strip():
            return "OCR text was extracted, but no structured known lab values were detected. Manual review is recommended."
        return "No OCR text was extracted from the lab image."

    abnormal = []
    normal = []
    for name, data in lab_data.items():
        status = str(data.get("status", "unknown"))
        unit = data.get("unit", "")
        value = data.get("value", "")
        item = f"{name}: {value} {unit} ({status})".strip()
        if status in {"high", "low"}:
            abnormal.append(item)
        else:
            normal.append(item)

    parts: List[str] = []
    if abnormal:
        parts.append("Abnormal lab values: " + "; ".join(abnormal) + ".")
    if normal:
        parts.append("Other extracted lab values: " + "; ".join(normal) + ".")

    infection_markers = []
    for key in ("WBC", "CRP", "Neutrophils", "ESR"):
        data = lab_data.get(key)
        if isinstance(data, dict) and data.get("status") == "high":
            infection_markers.append(key)
    if infection_markers:
        parts.append(
            "Elevated inflammatory or infection-related markers may support an inflammatory/infectious process when correlated with compatible clinical findings and imaging."
        )

    parts.append("Laboratory values are supportive context only and require clinical review.")
    return " ".join(parts)


def analyze_lab_report(image_path: str) -> Dict[str, Any]:
    raw_text = extract_text_from_lab_image(image_path)
    lab_data = parse_lab_text(raw_text)
    return {
        "image_path": image_path,
        "status": "success",
        "raw_text": raw_text,
        "lab_data": lab_data,
        "structured_values": lab_data,
        "lab_context": build_lab_context(lab_data, raw_text),
    }
