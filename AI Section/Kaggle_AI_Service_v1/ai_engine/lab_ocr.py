"""Lab report OCR and structured lab extraction."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .config import OCRConfig

LAB_TESTS: Dict[str, Dict[str, Any]] = {
    "WBC": {
        "aliases": ["WBC", "White Blood Cell", "White Blood Cells", "Leukocytes"],
        "default_unit": "x10^9/L",
        "normal_range": (4.0, 11.0),
    },
    "RBC": {
        "aliases": ["RBC", "Red Blood Cell", "Red Blood Cells"],
        "default_unit": "x10^12/L",
        "normal_range": (4.0, 6.0),
    },
    "Hemoglobin": {
        "aliases": ["Hemoglobin", "HGB", "Hb"],
        "default_unit": "g/dL",
        "normal_range": (12.0, 17.5),
    },
    "Hematocrit": {
        "aliases": ["Hematocrit", "HCT"],
        "default_unit": "%",
        "normal_range": (36.0, 50.0),
    },
    "Platelets": {
        "aliases": ["Platelets", "PLT"],
        "default_unit": "x10^9/L",
        "normal_range": (150.0, 450.0),
    },
    "Neutrophils": {
        "aliases": ["Neutrophils", "NEUT", "Neut"],
        "default_unit": "%",
        "normal_range": (40.0, 75.0),
    },
    "Lymphocytes": {
        "aliases": ["Lymphocytes", "LYMPH", "Lymph"],
        "default_unit": "%",
        "normal_range": (20.0, 45.0),
    },
    "CRP": {
        "aliases": ["CRP", "C-Reactive Protein", "C Reactive Protein"],
        "default_unit": "mg/L",
        "normal_range": (0.0, 5.0),
    },
    "Creatinine": {
        "aliases": ["Creatinine", "CREA", "Cr"],
        "default_unit": "mg/dL",
        "normal_range": (0.6, 1.3),
    },
    "Glucose": {
        "aliases": ["Glucose", "Blood Glucose", "GLU"],
        "default_unit": "mg/dL",
        "normal_range": (70.0, 140.0),
    },
}


def _import_ocr_dependencies():
    """Import OCR dependencies lazily with a clear error message."""
    try:
        import cv2  # type: ignore
        import easyocr  # type: ignore
        import pytesseract  # type: ignore
        import torch  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "Missing OCR dependency. Install project requirements with: pip install -r requirements.txt"
        ) from exc

    return cv2, easyocr, pytesseract, torch


def normalize_ocr_text(text: str) -> str:
    """Normalize common OCR mistakes."""
    replacements = {
        ",": ".",
        "mgldL": "mg/dL",
        "mg/dl": "mg/dL",
        "mglL": "mg/L",
        "gldL": "g/dL",
        "xlo": "x10",
        "Xlo": "x10",
        "x1O": "x10",
        "xlO": "x10",
        "^ ": "^",
        "—": "-",
        "–": "-",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return re.sub(r"[ \t]+", " ", text).strip()


def normalize_token_for_match(text: str) -> str:
    """Normalize token text for alias matching."""
    text = normalize_ocr_text(text).lower()
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def preprocess_variants(image_path: str) -> Dict[str, Tuple[Any, float]]:
    """Create multiple image versions and return each image with its scale factor."""
    cv2, _, _, _ = _import_ocr_dependencies()

    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    upscaled = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    threshold = cv2.threshold(upscaled, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

    kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
    sharpened = cv2.filter2D(upscaled, -1, kernel)

    return {
        "gray": (gray, 1.0),
        "upscaled": (upscaled, 2.0),
        "threshold": (threshold, 2.0),
        "sharpened": (sharpened, 2.0),
    }


def get_easyocr_tokens(image_path: str, config: Optional[OCRConfig] = None) -> List[Dict[str, Any]]:
    """Extract OCR tokens with bounding boxes using EasyOCR."""
    config = config or OCRConfig()
    _, easyocr, _, torch = _import_ocr_dependencies()

    use_gpu = bool(torch.cuda.is_available())
    reader = easyocr.Reader(["en"], gpu=use_gpu)
    tokens: List[Dict[str, Any]] = []

    for variant_name, (img, scale) in preprocess_variants(image_path).items():
        results = reader.readtext(img, detail=1, paragraph=False)

        for bbox, text, conf in results:
            text = str(text).strip()
            if not text or float(conf) < config.easyocr_confidence:
                continue

            xs = [point[0] / scale for point in bbox]
            ys = [point[1] / scale for point in bbox]

            tokens.append({
                "text": text,
                "conf": float(conf),
                "x1": float(min(xs)),
                "y1": float(min(ys)),
                "x2": float(max(xs)),
                "y2": float(max(ys)),
                "engine": f"easyocr_{variant_name}",
            })

    return tokens


def get_tesseract_tokens(image_path: str, config: Optional[OCRConfig] = None) -> List[Dict[str, Any]]:
    """Extract OCR tokens with bounding boxes using Tesseract."""
    config = config or OCRConfig()
    _, _, pytesseract, _ = _import_ocr_dependencies()

    tokens: List[Dict[str, Any]] = []

    for variant_name, (img, scale) in preprocess_variants(image_path).items():
        data = pytesseract.image_to_data(
            img,
            output_type=pytesseract.Output.DICT,
            config="--psm 6",
        )

        for i, text in enumerate(data.get("text", [])):
            text = str(text).strip()
            if not text:
                continue

            try:
                conf = float(data["conf"][i])
            except Exception:
                conf = -1.0

            if conf < config.tesseract_confidence:
                continue

            x = float(data["left"][i]) / scale
            y = float(data["top"][i]) / scale
            w = float(data["width"][i]) / scale
            h = float(data["height"][i]) / scale

            tokens.append({
                "text": text,
                "conf": conf / 100.0,
                "x1": x,
                "y1": y,
                "x2": x + w,
                "y2": y + h,
                "engine": f"tesseract_{variant_name}",
            })

    return tokens


def deduplicate_tokens(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove duplicate OCR tokens from multiple OCR passes."""
    unique: Dict[Tuple[str, int, int], Dict[str, Any]] = {}

    for token in tokens:
        key = (
            normalize_token_for_match(token["text"]),
            round(float(token["x1"]) / 12),
            round(float(token["y1"]) / 10),
        )
        if key not in unique or float(token["conf"]) > float(unique[key]["conf"]):
            unique[key] = token

    return list(unique.values())


def group_tokens_into_rows(tokens: List[Dict[str, Any]], y_tolerance: float = 18.0) -> List[Dict[str, Any]]:
    """Group OCR tokens into rows based on vertical position."""
    if not tokens:
        return []

    sorted_tokens = sorted(tokens, key=lambda t: ((t["y1"] + t["y2"]) / 2, t["x1"]))
    rows: List[Dict[str, Any]] = []

    for token in sorted_tokens:
        cy = (float(token["y1"]) + float(token["y2"])) / 2
        placed = False

        for row in rows:
            if abs(cy - row["center_y"]) <= y_tolerance:
                row["tokens"].append(token)
                row["center_y"] = float(np.mean([(t["y1"] + t["y2"]) / 2 for t in row["tokens"]]))
                placed = True
                break

        if not placed:
            rows.append({"center_y": cy, "tokens": [token]})

    structured_rows: List[Dict[str, Any]] = []
    for row in rows:
        row_tokens = sorted(row["tokens"], key=lambda t: t["x1"])
        row_text = " ".join(str(t["text"]) for t in row_tokens)
        structured_rows.append({"row_text": normalize_ocr_text(row_text), "tokens": row_tokens})

    return structured_rows


def run_general_lab_ocr(image_path: str, config: Optional[OCRConfig] = None) -> Dict[str, Any]:
    """Run EasyOCR + Tesseract, combine tokens, and reconstruct rows."""
    config = config or OCRConfig()
    easy_tokens = get_easyocr_tokens(image_path, config=config)
    tess_tokens = get_tesseract_tokens(image_path, config=config)

    clean_tokens = deduplicate_tokens(easy_tokens + tess_tokens)
    rows = group_tokens_into_rows(clean_tokens, y_tolerance=config.row_y_tolerance)
    raw_text = "\n".join(row["row_text"] for row in rows)

    return {"raw_text": raw_text, "rows": rows, "tokens": clean_tokens}


def find_numbers(text: str) -> List[float]:
    """Find numeric values in text."""
    text = normalize_ocr_text(text)
    matches = re.findall(r"[-+]?\d+(?:\.\d+)?", text)
    return [float(match) for match in matches]


def detect_flag(text: str) -> Optional[str]:
    """Detect high or low flag from OCR text."""
    padded = f" {normalize_ocr_text(text).lower()} "

    if any(marker in padded for marker in [" h ", " high ", "↑", " above "]):
        return "high"
    if any(marker in padded for marker in [" l ", " low ", "↓", " below "]):
        return "low"
    return None


def detect_status(value: float, normal_range: Tuple[float, float], source_text: str = "") -> str:
    """Detect low, normal, or high using flags first and reference range second."""
    flag = detect_flag(source_text)
    if flag:
        return flag

    low, high = normal_range
    if value < low:
        return "low"
    if value > high:
        return "high"
    return "normal"


def extract_reference_range(text: str) -> Optional[Dict[str, float]]:
    """Extract reference range from a row if present."""
    text = normalize_ocr_text(text)
    match = re.search(r"(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)", text)
    if not match:
        return None
    return {"low": float(match.group(1)), "high": float(match.group(2))}


def row_contains_alias(row_text: str, aliases: List[str]) -> Tuple[bool, Optional[str]]:
    """Check if row contains one of the lab test aliases."""
    row_lower = normalize_ocr_text(row_text).lower()
    for alias in aliases:
        alias_lower = alias.lower()
        if re.search(rf"\b{re.escape(alias_lower)}\b", row_lower):
            return True, alias
    return False, None


def extract_value_from_row(row: Dict[str, Any], alias: str) -> Optional[float]:
    """Extract likely result value from a row."""
    tokens = row.get("tokens", [])
    row_text = normalize_ocr_text(row.get("row_text", ""))

    alias_key = normalize_token_for_match(alias)
    alias_index: Optional[int] = None

    for index, token in enumerate(tokens):
        token_key = normalize_token_for_match(str(token.get("text", "")))
        if alias_key and alias_key in token_key:
            alias_index = index
            break

    candidate_tokens = tokens[alias_index + 1 :] if alias_index is not None else tokens
    for token in candidate_tokens:
        nums = find_numbers(str(token.get("text", "")))
        if nums:
            return nums[0]

    nums = find_numbers(row_text)
    return nums[0] if nums else None


def extract_lab_values_from_rows(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Extract lab values from reconstructed OCR rows."""
    extracted: Dict[str, Dict[str, Any]] = {}

    for row in rows:
        row_text = normalize_ocr_text(row.get("row_text", ""))

        for test_name, config in LAB_TESTS.items():
            has_alias, matched_alias = row_contains_alias(row_text, config["aliases"])
            if not has_alias or not matched_alias:
                continue

            value = extract_value_from_row(row, matched_alias)
            if value is None:
                continue

            ref_range = extract_reference_range(row_text)
            low, high = config["normal_range"]
            if ref_range is None:
                ref_range = {"low": low, "high": high}

            status = detect_status(value, (ref_range["low"], ref_range["high"]), row_text)
            extracted[test_name] = {
                "value": value,
                "unit": config["default_unit"],
                "status": status,
                "normal_range": ref_range,
                "source_line": row_text,
            }

    return extracted


def _tokens_near_same_row(anchor: Dict[str, Any], tokens: List[Dict[str, Any]], y_tolerance: float) -> List[Dict[str, Any]]:
    """Find tokens near the same visual row as anchor."""
    anchor_y = (anchor["y1"] + anchor["y2"]) / 2
    near = []
    for token in tokens:
        cy = (token["y1"] + token["y2"]) / 2
        if abs(cy - anchor_y) <= y_tolerance:
            near.append(token)
    return sorted(near, key=lambda t: t["x1"])


def extract_lab_values_from_tokens(tokens: List[Dict[str, Any]], config: Optional[OCRConfig] = None) -> Dict[str, Dict[str, Any]]:
    """Fallback extraction using token positions directly."""
    config = config or OCRConfig()
    extracted: Dict[str, Dict[str, Any]] = {}

    for test_name, test_config in LAB_TESTS.items():
        if test_name in extracted:
            continue

        alias_keys = [normalize_token_for_match(alias) for alias in test_config["aliases"]]
        anchors = []
        for token in tokens:
            token_key = normalize_token_for_match(str(token.get("text", "")))
            if any(alias_key == token_key or alias_key in token_key for alias_key in alias_keys if alias_key):
                anchors.append(token)

        if not anchors:
            continue

        anchor = sorted(anchors, key=lambda t: float(t.get("conf", 0)), reverse=True)[0]
        same_row = _tokens_near_same_row(anchor, tokens, config.neighbor_y_tolerance)
        right_tokens = [t for t in same_row if t["x1"] > anchor["x2"] - 2]
        source_line = normalize_ocr_text(" ".join(str(t["text"]) for t in same_row))

        value: Optional[float] = None
        for token in right_tokens:
            nums = find_numbers(str(token.get("text", "")))
            if nums:
                value = nums[0]
                break

        if value is None:
            continue

        ref_range = extract_reference_range(source_line)
        low, high = test_config["normal_range"]
        if ref_range is None:
            ref_range = {"low": low, "high": high}

        status = detect_status(value, (ref_range["low"], ref_range["high"]), source_line)
        extracted[test_name] = {
            "value": value,
            "unit": test_config["default_unit"],
            "status": status,
            "normal_range": ref_range,
            "source_line": source_line,
        }

    return extracted


def extract_lab_values(rows: List[Dict[str, Any]], tokens: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Extract structured lab values using row-based extraction plus token fallback."""
    row_values = extract_lab_values_from_rows(rows)
    token_values = extract_lab_values_from_tokens(tokens)

    merged = dict(row_values)
    for key, value in token_values.items():
        if key not in merged:
            merged[key] = value

    return merged


def build_lab_context(lab_data: Dict[str, Dict[str, Any]]) -> str:
    """Convert structured lab data into readable context for chat."""
    if not lab_data:
        return "No lab values were extracted from the uploaded lab report image."

    lines = ["LAB RESULTS", "-----------"]
    abnormal_labs = []

    for test_name, data in lab_data.items():
        value = data.get("value", "Not provided")
        unit = data.get("unit", "")
        status = data.get("status", "unknown")
        normal_range = data.get("normal_range", {})
        low = normal_range.get("low", "N/A")
        high = normal_range.get("high", "N/A")

        lines.append(f"{test_name}: {value} {unit} | Status: {status} | Reference range: {low} - {high}")
        if status in {"high", "low"}:
            abnormal_labs.append(f"{test_name}: {status}")

    lines.append("")
    lines.append("Abnormal lab values:")
    if abnormal_labs:
        lines.extend(f"- {item}" for item in abnormal_labs)
    else:
        lines.append("- None detected based on extracted values.")

    return "\n".join(lines)


def analyze_lab_report(image_path: str, config: Optional[OCRConfig] = None) -> Dict[str, Any]:
    """Run OCR, extract lab values, and build lab context."""
    ocr_result = run_general_lab_ocr(image_path, config=config)
    lab_data = extract_lab_values(ocr_result["rows"], ocr_result["tokens"])
    lab_context = build_lab_context(lab_data)

    return {
        "image_path": image_path,
        "raw_text": ocr_result["raw_text"],
        "rows": [{"row_text": row["row_text"]} for row in ocr_result["rows"]],
        "lab_data": lab_data,
        "lab_context": lab_context,
    }
