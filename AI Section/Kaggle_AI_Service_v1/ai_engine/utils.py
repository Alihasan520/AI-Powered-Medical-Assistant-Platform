"""General project utilities."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def load_json(path: str) -> Dict[str, Any]:
    """Load a JSON file."""
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(data: Any, path: str) -> None:
    """Save data as formatted JSON."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


def save_text(text: str, path: str) -> None:
    """Save text to a file."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        file.write(text)


def list_image_files(folder: str) -> List[str]:
    """List image files inside a folder."""
    root = Path(folder)
    if not root.exists():
        raise FileNotFoundError(f"Folder not found: {folder}")

    return sorted(
        str(path)
        for path in root.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def create_test_cases_from_dir(
    image_dir: str,
    labels: Optional[Dict[str, str]] = None,
) -> List[Dict[str, str]]:
    """Create test cases from image directory and optional filename-label mapping."""
    labels = labels or {}
    labels_lower = {str(key).lower(): value for key, value in labels.items()}

    test_cases = []
    for image_path in list_image_files(image_dir):
        filename = os.path.basename(image_path)
        expected = labels_lower.get(filename.lower(), "unknown")
        test_cases.append({"name": filename, "path": image_path, "expected": expected})

    return test_cases


def select_case_by_expected_label(results: Iterable[Dict[str, Any]], expected_label: str) -> Optional[Dict[str, Any]]:
    """Return first result matching expected label."""
    expected_label = expected_label.lower().strip()
    for case in results:
        expected = str(case.get("expected", case.get("expected_label", ""))).lower().strip()
        if expected == expected_label:
            return case
    return None
