"""Patient folder organization utilities."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


def slugify(value: str, default: str = "patient") -> str:
    """Convert text into a safe folder name."""
    value = str(value or "").strip().lower()
    value = re.sub(r"[^a-z0-9\u0600-\u06FF]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value or default


def month_folder_name(dt: Optional[datetime] = None) -> str:
    """Return YYYY-MM folder name."""
    dt = dt or datetime.now()
    return dt.strftime("%Y-%m")


def generate_patient_id(
    base_dir: str = "data/patients",
    dt: Optional[datetime] = None,
    prefix: str = "PT",
) -> str:
    """Generate a monthly sequential patient ID.

    Format example: PT-202605-001
    The sequence is based on existing patient folders in the current month.
    """
    dt = dt or datetime.now()
    month_key = dt.strftime("%Y%m")
    month_dir = Path(base_dir) / month_folder_name(dt)

    max_sequence = 0
    pattern = re.compile(rf"{re.escape(prefix)}-{month_key}-(\d{{3,}})", re.IGNORECASE)

    if month_dir.exists():
        for path in month_dir.iterdir():
            if not path.is_dir():
                continue

            match = pattern.search(path.name)
            if match:
                max_sequence = max(max_sequence, int(match.group(1)))
                continue

            info_path = path / "patient_info.json"
            if info_path.exists():
                try:
                    with open(info_path, "r", encoding="utf-8") as file:
                        info = json.load(file)
                    patient_id = str(info.get("patient_id", ""))
                    match = pattern.search(patient_id)
                    if match:
                        max_sequence = max(max_sequence, int(match.group(1)))
                except Exception:
                    pass

    next_sequence = max_sequence + 1
    return f"{prefix}-{month_key}-{next_sequence:03d}"


def create_patient_case_folder(
    patient_info: Dict[str, Any],
    base_dir: str = "data/patients",
    dt: Optional[datetime] = None,
) -> Path:
    """Create a deterministic patient folder grouped by month."""
    dt = dt or datetime.now()
    patient_name = patient_info.get("patient_name") or patient_info.get("name") or "patient"
    patient_id = patient_info.get("patient_id") or ""

    name_slug = slugify(patient_name)
    id_slug = slugify(patient_id, default="") if patient_id else ""
    folder_name = f"{name_slug}_{id_slug}" if id_slug else name_slug

    patient_folder = Path(base_dir) / month_folder_name(dt) / folder_name
    patient_folder.mkdir(parents=True, exist_ok=True)

    for subdir in ["xrays", "labs", "labels", "outputs", "chat"]:
        (patient_folder / subdir).mkdir(parents=True, exist_ok=True)

    return patient_folder


def save_patient_info(patient_info: Dict[str, Any], patient_folder: Path) -> None:
    """Save patient information as JSON and TXT."""
    patient_folder.mkdir(parents=True, exist_ok=True)

    json_path = patient_folder / "patient_info.json"
    txt_path = patient_folder / "patient_info.txt"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(patient_info, file, indent=2, ensure_ascii=False)

    lines = ["PATIENT INFORMATION", "==================="]
    for key, value in patient_info.items():
        lines.append(f"{key}: {value}")

    with open(txt_path, "w", encoding="utf-8") as file:
        file.write("\n".join(lines))


def load_patient_info(path: Optional[str]) -> Dict[str, Any]:
    """Load patient information from JSON if available."""
    if not path:
        return {}

    info_path = Path(path)
    if not info_path.exists():
        return {}

    with open(info_path, "r", encoding="utf-8") as file:
        return json.load(file)
