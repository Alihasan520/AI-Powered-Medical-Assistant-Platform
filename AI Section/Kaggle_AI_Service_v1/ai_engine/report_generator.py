"""HTML report generation."""

from __future__ import annotations

import base64
import html
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import DISCLAIMER
from .patient_manager import slugify


def html_escape(value: Any) -> str:
    """Escape text for HTML."""
    return html.escape(str(value if value is not None else ""))


def image_to_base64(image_path: Optional[str]) -> Optional[str]:
    """Convert image file to base64 data URI."""
    if not image_path or not os.path.exists(image_path):
        return None

    with open(image_path, "rb") as file:
        encoded = base64.b64encode(file.read()).decode("utf-8")

    ext = os.path.splitext(image_path)[1].lower().replace(".", "")
    if ext == "jpg":
        ext = "jpeg"

    return f"data:image/{ext};base64,{encoded}"


def list_to_html(items: Any, empty_text: str = "None") -> str:
    """Convert a list-like value to HTML list."""
    if not items:
        return f"<li>{html_escape(empty_text)}</li>"
    if not isinstance(items, list):
        items = [items]
    return "".join(f"<li>{html_escape(item)}</li>" for item in items)


def alerts_to_html(alerts: List[Dict[str, Any]]) -> str:
    """Convert alerts to HTML."""
    if not alerts:
        return "<li>No alerts generated.</li>"

    rows = []
    for alert in alerts:
        if isinstance(alert, dict):
            rows.append(
                f"<li><strong>{html_escape(alert.get('level', 'alert'))}:</strong> "
                f"{html_escape(alert.get('message', ''))}</li>"
            )
        else:
            rows.append(f"<li>{html_escape(alert)}</li>")
    return "".join(rows)


def warnings_to_html(warnings: Optional[List[str]]) -> str:
    """Convert non-blocking pipeline warnings to HTML."""
    if not warnings:
        return "<p>No pipeline warnings.</p>"

    items = "".join(f"<li>{html_escape(warning)}</li>" for warning in warnings)
    return f'<div class="warning-box"><ul>{items}</ul></div>'


def labs_to_html_table(lab_data: Optional[Dict[str, Dict[str, Any]]]) -> str:
    """Convert structured lab data to HTML table."""
    if not lab_data:
        return "<p>No lab values were extracted.</p>"

    rows = []
    for test_name, data in lab_data.items():
        normal_range = data.get("normal_range", {})
        rows.append(f"""
        <tr>
            <td>{html_escape(test_name)}</td>
            <td>{html_escape(data.get('value', ''))}</td>
            <td>{html_escape(data.get('unit', ''))}</td>
            <td class="{html_escape(data.get('status', 'unknown'))}">{html_escape(data.get('status', 'unknown'))}</td>
            <td>{html_escape(normal_range.get('low', ''))} - {html_escape(normal_range.get('high', ''))}</td>
        </tr>
        """)

    return f"""
    <table>
        <thead>
            <tr>
                <th>Test</th>
                <th>Value</th>
                <th>Unit</th>
                <th>Status</th>
                <th>Reference Range</th>
            </tr>
        </thead>
        <tbody>{''.join(rows)}</tbody>
    </table>
    """


def case_cards_html(results: List[Dict[str, Any]]) -> str:
    """Create clinical case cards without expected-label/evaluation fields."""
    if not results:
        return "<p>No Chest X-ray analysis results available.</p>"

    cards = []
    for item in results:
        report = item.get("report", {}) or {}
        alerts = item.get("alerts", []) or []
        image_data = image_to_base64(item.get("image_path"))
        image_html = f'<img src="{image_data}" class="case-image">' if image_data else "<p>Image not available.</p>"

        cards.append(f"""
        <div class="case-card">
            <h3>{html_escape(item.get('case_name', 'Chest X-ray image'))}</h3>
            <p><strong>Analysis status:</strong> {html_escape(item.get('status', ''))}</p>
            {image_html}
            <div class="box">
                <p><strong>Image quality:</strong> {html_escape(report.get('image_quality', ''))}</p>
                <p><strong>Estimated severity:</strong> {html_escape(report.get('severity', ''))}</p>
                <p><strong>Findings:</strong> {html_escape(report.get('findings', ''))}</p>
                <p><strong>Impression:</strong> {html_escape(report.get('impression', ''))}</p>
                <p><strong>Detected abnormalities / findings:</strong></p>
                <ul>{list_to_html(report.get('abnormalities', []))}</ul>
                <p><strong>Alerts:</strong></p>
                <ul>{alerts_to_html(alerts)}</ul>
                <p><strong>Recommendations:</strong></p>
                <ul>{list_to_html(report.get('recommendations', []))}</ul>
                <p><strong>Patient explanation:</strong> {html_escape(report.get('patient_explanation', ''))}</p>
            </div>
        </div>
        """)

    return "\n".join(cards)


def patient_info_to_html(patient_info: Optional[Dict[str, Any]]) -> str:
    """Convert patient information to an HTML table."""
    if not patient_info:
        return "<p>No patient information provided.</p>"

    display_names = {
        "patient_name": "Patient name",
        "patient_id": "Patient ID",
        "age": "Age",
        "sex": "Sex",
        "phone": "Phone",
        "symptoms_or_notes": "Symptoms / notes",
        "created_at": "Created at",
    }

    rows = []
    for key, value in patient_info.items():
        rows.append(
            f"<tr><th>{html_escape(display_names.get(key, key))}</th><td>{html_escape(value)}</td></tr>"
        )

    return f"""
    <table>
        <tbody>{''.join(rows)}</tbody>
    </table>
    """


def build_report_filename(patient_info: Optional[Dict[str, Any]]) -> str:
    """Build patient-based report filename."""
    if not patient_info:
        return "final_report.html"

    name = slugify(str(patient_info.get("patient_name", "patient")), default="patient")
    patient_id = slugify(str(patient_info.get("patient_id", "")), default="")
    if patient_id:
        return f"{name}_{patient_id}_medical_report.html"
    return f"{name}_medical_report.html"


def generate_html_report(
    output_path: str,
    xray_results: Optional[List[Dict[str, Any]]] = None,
    lab_ocr_result: Optional[Dict[str, Any]] = None,
    combined_question: Optional[str] = None,
    combined_answer: Optional[str] = None,
    pipeline_warnings: Optional[List[str]] = None,
    patient_info: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate the final clinical HTML report."""
    xray_results = xray_results or []
    lab_ocr_result = lab_ocr_result or {}

    lab_image_data = image_to_base64(lab_ocr_result.get("image_path"))
    lab_image_html = f'<img src="{lab_image_data}" class="case-image">' if lab_image_data else "<p>Lab image not available.</p>"

    raw_lab_text = lab_ocr_result.get("raw_text", "No OCR text available.")
    lab_context = lab_ocr_result.get("lab_context", "No lab context available.")
    lab_data = lab_ocr_result.get("lab_data", {})

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    patient_name = str((patient_info or {}).get("patient_name", "Patient"))
    patient_id = str((patient_info or {}).get("patient_id", ""))
    report_title = f"AI Doctor Helper - Medical Report for {patient_name}"
    if patient_id:
        report_title += f" ({patient_id})"

    explanation_html = (
        f"""
        <div class="box">
        <p><strong>Question used to generate explanation:</strong> {html_escape(combined_question)}</p>
        <p><strong>AI explanation:</strong></p>
        <pre>{html_escape(combined_answer)}</pre>
        </div>
        """
        if combined_answer
        else "<p>No combined AI explanation was generated for this case.</p>"
    )

    html_report = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>{html_escape(report_title)}</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 35px; color: #222; line-height: 1.5; }}
h1 {{ color: #1f3a5f; border-bottom: 3px solid #1f3a5f; padding-bottom: 10px; }}
h2 {{ color: #1f3a5f; margin-top: 35px; border-bottom: 1px solid #ccc; padding-bottom: 6px; }}
h3 {{ color: #333; margin-top: 22px; }}
.box {{ border: 1px solid #ccc; border-radius: 8px; padding: 14px; background: #fafafa; margin: 12px 0; }}
.warning-box {{ border: 1px solid #e0a800; border-radius: 8px; padding: 12px; background: #fff8e1; margin: 12px 0; }}
.case-card {{ border: 1px solid #ddd; border-radius: 10px; padding: 18px; margin: 20px 0; page-break-inside: avoid; }}
.case-image {{ max-width: 100%; max-height: 520px; border: 1px solid #ccc; border-radius: 8px; margin: 10px 0; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 14px; }}
th, td {{ border: 1px solid #ccc; padding: 8px; text-align: left; vertical-align: top; }}
th {{ background: #f0f3f7; }}
.high {{ color: #b00020; font-weight: bold; }}
.low {{ color: #8a5a00; font-weight: bold; }}
.normal {{ color: #146b2e; font-weight: bold; }}
pre {{ white-space: pre-wrap; background: #f6f6f6; border: 1px solid #ddd; padding: 12px; border-radius: 8px; }}
.small {{ color: #666; font-size: 13px; }}
</style>
</head>
<body>
<h1>{html_escape(report_title)}</h1>
<p class="small">Generated at: {html_escape(generated_at)}</p>

<div class="box">
<strong>Disclaimer:</strong> {html_escape(DISCLAIMER)}
</div>

<h2>Patient Information</h2>
{patient_info_to_html(patient_info)}

<h2>Pipeline Warnings and Missing Inputs</h2>
{warnings_to_html(pipeline_warnings)}

<h2>Chest X-ray Analysis</h2>
{case_cards_html(xray_results)}

<h2>Lab Report OCR</h2>
{lab_image_html}

<h3>Structured Lab Values</h3>
{labs_to_html_table(lab_data)}

<h3>Raw OCR Text</h3>
<pre>{html_escape(raw_lab_text)}</pre>

<h3>Lab Context Used by AI Explanation</h3>
<pre>{html_escape(lab_context)}</pre>

<h2>AI Medical Explanation</h2>
<p>This section is generated by the context-aware assistant using the available X-ray report and lab OCR context.</p>
{explanation_html}

<div class="box">
<strong>Final disclaimer:</strong> {html_escape(DISCLAIMER)}
</div>
</body>
</html>
"""

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as file:
        file.write(html_report)

    return output_path
