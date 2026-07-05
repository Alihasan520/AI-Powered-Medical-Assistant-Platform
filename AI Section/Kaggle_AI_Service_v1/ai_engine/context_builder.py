"""Context builders for chat assistant."""

from __future__ import annotations

import json
from typing import Any, Dict, Optional


def safe_get(obj: Any, key: str, default: Any = "") -> Any:
    """Safely get a value from a dictionary."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return default


def format_list(value: Any) -> str:
    """Convert lists/dicts/strings into readable text."""
    if value is None:
        return "None"

    if isinstance(value, list):
        if not value:
            return "None"
        formatted_items = []
        for item in value:
            if isinstance(item, dict):
                formatted_items.append(json.dumps(item, indent=2, ensure_ascii=False))
            else:
                formatted_items.append(str(item))
        return "\n".join(f"- {item}" for item in formatted_items)

    if isinstance(value, dict):
        return json.dumps(value, indent=2, ensure_ascii=False)

    return str(value)


def build_case_context(case: Dict[str, Any]) -> str:
    """Build a clean text context from one analyzed X-ray case."""
    report = safe_get(case, "report", {})
    alerts = safe_get(case, "alerts", safe_get(report, "alerts", []))

    case_name = safe_get(case, "case_name", safe_get(case, "name", "Unknown case"))
    expected = safe_get(case, "expected", safe_get(case, "expected_label", "Not provided"))
    is_correct = safe_get(case, "is_correct", "Not evaluated")
    evaluation_reason = safe_get(case, "evaluation_reason", "Not provided")

    return f"""
CASE INFORMATION
----------------
Case name: {case_name}
Expected label: {expected}
Evaluation result: {is_correct}
Evaluation reason: {evaluation_reason}

X-RAY AI REPORT
---------------
Image quality:
{safe_get(report, "image_quality", "Not provided")}

Severity:
{safe_get(report, "severity", "Not provided")}

Findings:
{safe_get(report, "findings", "Not provided")}

Impression:
{safe_get(report, "impression", "Not provided")}

Abnormalities:
{format_list(safe_get(report, "abnormalities", []))}

Alerts:
{format_list(alerts)}

Recommendations:
{format_list(safe_get(report, "recommendations", []))}

Patient explanation:
{safe_get(report, "patient_explanation", "Not provided")}
""".strip()


def build_combined_case_context(case: Dict[str, Any], lab_context: Optional[str] = None) -> str:
    """Build combined X-ray + lab context."""
    xray_context = build_case_context(case)
    lab_context = lab_context.strip() if lab_context else "No lab context was provided."

    return f"""
CHEST X-RAY CONTEXT
===================
{xray_context}

LAB REPORT CONTEXT
==================
{lab_context}
""".strip()
