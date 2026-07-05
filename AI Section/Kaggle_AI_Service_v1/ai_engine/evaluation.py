"""Simple project-level evaluation logic."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd


KEYWORD_GROUPS = {
    "cardiomegaly": [
        "cardiomegaly",
        "enlarged heart",
        "heart size is enlarged",
        "cardiac silhouette appears enlarged",
        "enlarged cardiac silhouette",
        "cardiac silhouette is enlarged",
    ],
    "effusion": ["pleural effusion", "effusion", "fluid"],
    "pneumonia": [
        "pneumonia",
        "consolidation",
        "infiltrate",
        "increased opacity",
        "lung opacity",
        "opacity",
    ],
    "pneumothorax": ["pneumothorax", "collapsed lung"],
    "opacity": ["opacity", "increased opacity", "lung opacity", "consolidation", "infiltrate"],
}


def normalize_expected_label(expected: Any) -> str:
    """Normalize expected labels to project labels."""
    expected = str(expected or "").lower().strip()
    mapping = {
        "normal": "normal",
        "cardiomegaly": "cardiomegaly",
        "enlarged heart": "cardiomegaly",
        "effusion": "effusion",
        "pleural effusion": "effusion",
        "pneumonia": "pneumonia",
        "pneumonea": "pneumonia",
        "opacity": "opacity",
        "consolidation": "pneumonia",
        "pneumothorax": "pneumothorax",
        "abnormal": "abnormal",
        "sample_xray": "normal",
    }
    return mapping.get(expected, expected)


def collect_report_text(report: Dict[str, Any], alerts: List[Dict[str, Any]]) -> str:
    """Collect report and alert fields into one lowercase text."""
    parts: List[str] = []

    if isinstance(report, dict):
        for key in ["findings", "impression", "severity", "patient_explanation", "image_quality"]:
            value = report.get(key, "")
            if value:
                parts.append(str(value))

        for key in ["abnormalities", "recommendations"]:
            value = report.get(key, [])
            if isinstance(value, list):
                parts.extend(str(item) for item in value)
            else:
                parts.append(str(value))

    if isinstance(alerts, list):
        for alert in alerts:
            if isinstance(alert, dict):
                parts.append(str(alert.get("message", "")))
            else:
                parts.append(str(alert))

    return " ".join(parts).lower()


def evaluate_case(expected: Any, report: Dict[str, Any], alerts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluate model output using flexible keyword matching."""
    expected = normalize_expected_label(expected)
    text = collect_report_text(report, alerts)

    severity = str(report.get("severity", "")).lower() if isinstance(report, dict) else ""
    abnormalities = report.get("abnormalities", []) if isinstance(report, dict) else []
    if not isinstance(abnormalities, list):
        abnormalities = [str(abnormalities)]

    positive_alerts = [
        alert
        for alert in alerts or []
        if isinstance(alert, dict) and alert.get("level", "").lower() != "normal"
    ]

    if expected == "normal":
        normal_indicators = [
            "no acute abnormalities",
            "lungs appear clear",
            "heart size is within normal limits",
            "severity normal",
            "no abnormalit",
        ]

        has_abnormal_signal = (
            severity in ["mild", "moderate", "severe"]
            or len(abnormalities) > 0
            or len(positive_alerts) > 0
        )
        has_normal_text = any(term in text for term in normal_indicators) or severity == "normal"
        is_correct = has_normal_text and not has_abnormal_signal

        reason = (
            "Expected normal. The report appears normal and no significant abnormal alert was generated."
            if is_correct
            else "Expected normal, but the report contains abnormal findings, severity, abnormalities, or warning alerts."
        )
        return {"is_correct": is_correct, "evaluation_reason": reason}

    if expected == "abnormal":
        has_abnormal_signal = (
            severity in ["mild", "moderate", "severe"]
            or len(abnormalities) > 0
            or len(positive_alerts) > 0
        )
        is_correct = has_abnormal_signal
        reason = (
            "Expected abnormal. The report contains abnormal findings, non-normal severity, or warning alerts."
            if is_correct
            else "Expected abnormal, but the report appears normal with no abnormality or warning alert."
        )
        return {"is_correct": is_correct, "evaluation_reason": reason}

    expected_keywords = KEYWORD_GROUPS.get(expected, [expected])
    matched_terms = [term for term in expected_keywords if term in text]
    is_correct = len(matched_terms) > 0

    reason = (
        f"Expected {expected}. Matched related terms: {matched_terms}."
        if is_correct
        else f"Expected {expected}, but no related terms were found in the report."
    )
    return {"is_correct": is_correct, "evaluation_reason": reason}


def evaluate_results(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Add evaluation fields to result dictionaries."""
    for result in results:
        evaluation = evaluate_case(
            expected=result.get("expected", ""),
            report=result.get("report", {}),
            alerts=result.get("alerts", []),
        )
        result["is_correct"] = evaluation["is_correct"]
        result["evaluation_reason"] = evaluation["evaluation_reason"]
    return results


def create_results_table(results: List[Dict[str, Any]]) -> pd.DataFrame:
    """Create a flat dataframe from analysis results."""
    rows: List[Dict[str, Any]] = []

    for item in results:
        report = item.get("report", {}) if item.get("status") == "success" else {}
        alerts = item.get("alerts", [])
        abnormalities = report.get("abnormalities", []) if isinstance(report, dict) else []
        if not isinstance(abnormalities, list):
            abnormalities = [str(abnormalities)]

        rows.append({
            "case_name": item.get("case_name", ""),
            "expected": item.get("expected", ""),
            "status": item.get("status", ""),
            "image_quality": report.get("image_quality", ""),
            "severity": report.get("severity", ""),
            "impression": report.get("impression", ""),
            "abnormalities": ", ".join(str(a) for a in abnormalities),
            "alerts": " | ".join(
                str(a.get("message", a)) if isinstance(a, dict) else str(a)
                for a in alerts
            ),
            "is_correct": item.get("is_correct", False),
            "evaluation_reason": item.get("evaluation_reason", item.get("error", "")),
        })

    return pd.DataFrame(rows)
