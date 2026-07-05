"""Rule-based alert engine."""

from __future__ import annotations

from typing import Any, Dict, List

CRITICAL_KEYWORDS = {
    "pneumothorax": "Possible pneumothorax mentioned.",
    "pleural effusion": "Possible pleural effusion mentioned.",
    "effusion": "Possible effusion mentioned.",
    "consolidation": "Possible consolidation mentioned.",
    "opacity": "Possible lung opacity mentioned.",
    "pneumonia": "Possible pneumonia-related finding mentioned.",
    "cardiomegaly": "Possible cardiomegaly/enlarged heart mentioned.",
    "enlarged heart": "Possible enlarged heart mentioned.",
    "heart size appears enlarged": "Possible enlarged heart mentioned.",
    "edema": "Possible pulmonary edema mentioned.",
    "mass": "Possible mass-like finding mentioned.",
    "nodule": "Possible pulmonary nodule mentioned.",
    "infiltrate": "Possible infiltrate mentioned.",
}


def generate_alerts(report: Dict[str, Any]) -> List[Dict[str, str]]:
    """Generate rule-based alerts from the structured AI report."""
    alerts: List[Dict[str, str]] = []

    severity = str(report.get("severity", "")).lower()
    findings = str(report.get("findings", "")).lower()
    impression = str(report.get("impression", "")).lower()
    image_quality = str(report.get("image_quality", "")).lower()

    abnormalities = report.get("abnormalities", [])
    if not isinstance(abnormalities, list):
        abnormalities = [str(abnormalities)]

    abnormalities_text = " ".join(str(a).lower() for a in abnormalities)
    combined_text = f"{findings} {impression} {abnormalities_text}"

    if severity == "severe":
        alerts.append({
            "level": "high",
            "message": "Severe case. Urgent physician/radiologist review is recommended.",
        })
    elif severity == "moderate":
        alerts.append({
            "level": "warning",
            "message": "Moderate abnormality detected. Physician/radiologist review is recommended.",
        })
    elif severity == "mild":
        alerts.append({
            "level": "info",
            "message": "Mild finding detected. Non-urgent medical review is recommended.",
        })

    for keyword, message in CRITICAL_KEYWORDS.items():
        if keyword in combined_text:
            alerts.append({"level": "warning", "message": message})

    if any(term in image_quality for term in ["poor", "limited", "low"]):
        alerts.append({
            "level": "warning",
            "message": "Image quality may limit interpretation.",
        })

    if not alerts:
        alerts.append({
            "level": "normal",
            "message": "No urgent AI-based alert generated.",
        })

    return alerts
