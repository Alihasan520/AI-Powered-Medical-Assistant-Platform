"""AI Doctor Helper - Kaggle GPU AI Service."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai_engine.config import ModelConfig
from ai_engine.lab_ocr_engine import analyze_lab_report
from ai_engine.model_loader import get_model_device, load_medgemma_model, resolve_torch_dtype
from ai_engine.prompts import COMBINED_CHAT_SYSTEM_PROMPT
from ai_engine.xray_analyzer import XRayAnalyzer

import torch

app = FastAPI(
    title="AI Doctor Helper - Kaggle AI Service",
    version="2.0.0",
    description="Remote AI service for X-ray analysis, lab OCR, and context chat.",
)

MODEL_ID = os.getenv("MEDGEMMA_MODEL_ID", "google/medgemma-4b-it")
MODEL_DTYPE = os.getenv("MEDGEMMA_DTYPE", "bfloat16")
MODEL_DEVICE_MAP = os.getenv("MEDGEMMA_DEVICE_MAP", "auto")
MAX_NEW_TOKENS_XRAY = int(os.getenv("MAX_NEW_TOKENS_XRAY", "600"))
MAX_NEW_TOKENS_CHAT = int(os.getenv("MAX_NEW_TOKENS_CHAT", "350"))

PROGRESS_LOG_PATH = Path("/tmp/ai_doctor_helper_kaggle_service.log")
RESULT_STORE_DIR = Path("/tmp/ai_doctor_helper_kaggle_results")
RESULT_STORE_DIR.mkdir(parents=True, exist_ok=True)
_processor = None
_model = None


def log_step(message: str) -> None:
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}"
    print(line, flush=True)
    try:
        with open(PROGRESS_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _load_model_once():
    global _processor, _model
    if _processor is not None and _model is not None:
        return _processor, _model

    log_step(f"Loading MedGemma from: {MODEL_ID}")
    _processor, _model = load_medgemma_model(
        model_id=MODEL_ID,
        dtype=MODEL_DTYPE,
        device_map=MODEL_DEVICE_MAP,
    )
    log_step("MedGemma loaded successfully.")
    return _processor, _model


def _safe_json_loads(value: str | None) -> Dict[str, Any]:
    if not value:
        return {}
    try:
        data = json.loads(value)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}



def _safe_result_key(value: str | None) -> str:
    raw = str(value or "unknown").strip() or "unknown"
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in raw)[:120]


def _result_path(kind: str, patient_id: str | None) -> Path:
    return RESULT_STORE_DIR / f"{kind}_{_safe_result_key(patient_id)}.json"


def _save_result(kind: str, patient_id: str | None, payload: Dict[str, Any]) -> None:
    try:
        path = _result_path(kind, patient_id)
        data = dict(payload)
        data["saved_at_utc"] = datetime.utcnow().isoformat()
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        latest_path = RESULT_STORE_DIR / f"{kind}_latest.json"
        latest_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        log_step(f"Could not save {kind} result for recovery: {exc}")


def _load_result(kind: str, patient_id: str | None) -> Optional[Dict[str, Any]]:
    path = _result_path(kind, patient_id)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        return payload if isinstance(payload, dict) else None
    except Exception:
        return None

def _save_upload(upload: UploadFile, folder: Path, default_name: str) -> Optional[Path]:
    if upload is None or not upload.filename:
        return None
    safe_name = Path(upload.filename or default_name).name.replace(" ", "_") or default_name
    path = folder / safe_name
    with open(path, "wb") as f:
        shutil.copyfileobj(upload.file, f)
    return path


def _analyze_xray_path(image_path: Path) -> Dict[str, Any]:
    processor, model = _load_model_once()
    config = ModelConfig(
        model_id=MODEL_ID,
        dtype=MODEL_DTYPE,
        device_map=MODEL_DEVICE_MAP,
        max_new_tokens_xray=MAX_NEW_TOKENS_XRAY,
        max_new_tokens_chat=MAX_NEW_TOKENS_CHAT,
    )
    analyzer = XRayAnalyzer(processor=processor, model=model, config=config)
    result = analyzer.analyze_image(str(image_path))
    result["case_name"] = image_path.name
    result["expected"] = "unknown"
    return result


def _generate_text_from_context(context: str, question: str) -> str:
    processor, model = _load_model_once()
    user_prompt = f"""
Provided medical context:
{context}

User question:
{question}

Answer based only on the provided context.
""".strip()

    messages = [
        {"role": "system", "content": [{"type": "text", "text": COMBINED_CHAT_SYSTEM_PROMPT}]},
        {"role": "user", "content": [{"type": "text", "text": user_prompt}]},
    ]

    inputs = processor.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
    )

    device = get_model_device(model)
    dtype = resolve_torch_dtype(MODEL_DTYPE)
    if device.type == "cuda":
        inputs = inputs.to(device, dtype=dtype)
    else:
        inputs = inputs.to(device)

    input_len = inputs["input_ids"].shape[-1]
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=MAX_NEW_TOKENS_CHAT,
            do_sample=False,
        )

    generated_tokens = output[0][input_len:]
    return processor.decode(generated_tokens, skip_special_tokens=True).strip()


class ChatPayload(BaseModel):
    context: str
    question: str


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "AI Doctor Helper Kaggle AI Service",
        "version": "2.0.0",
        "model_id": MODEL_ID,
        "model_loaded": _processor is not None and _model is not None,
        "time": datetime.utcnow().isoformat(),
    }


@app.get("/logs", response_class=PlainTextResponse)
def logs() -> str:
    if not PROGRESS_LOG_PATH.exists():
        return "No logs yet."
    return PROGRESS_LOG_PATH.read_text(encoding="utf-8", errors="ignore")[-12000:]



@app.get("/results/lab/{patient_id}")
def get_saved_lab_result(patient_id: str) -> JSONResponse:
    payload = _load_result("lab", patient_id)
    if payload is None:
        return JSONResponse(status_code=404, content={"status": "not_found", "message": "No saved lab result is available for this patient_id."})
    return JSONResponse(payload)


@app.get("/results/xray/{patient_id}")
def get_saved_xray_result(patient_id: str) -> JSONResponse:
    payload = _load_result("xray", patient_id)
    if payload is None:
        return JSONResponse(status_code=404, content={"status": "not_found", "message": "No saved X-ray result is available for this patient_id."})
    return JSONResponse(payload)


@app.post("/warmup")
def warmup() -> Dict[str, Any]:
    _load_model_once()
    return {"status": "ok", "message": "Model loaded.", "model_id": MODEL_ID}


@app.post("/analyze-xray")
async def analyze_xray(
    xray_file: UploadFile = File(...),
    patient_info: str = Form(default="{}"),
):
    patient = _safe_json_loads(patient_info)
    log_step(f"/analyze-xray request received. Patient ID: {patient.get('patient_id', 'unknown')}")

    try:
        with tempfile.TemporaryDirectory(prefix="kaggle_xray_") as tmp:
            tmp_dir = Path(tmp)
            image_path = _save_upload(xray_file, tmp_dir, "xray.png")
            if image_path is None:
                return JSONResponse(status_code=400, content={"status": "error", "message": "No X-ray file received."})

            result = _analyze_xray_path(image_path)
            log_step("X-ray analysis completed.")
            response_payload = {
                "status": "success",
                "message": "X-ray analysis completed.",
                "patient_id": patient.get("patient_id", ""),
                "xray_result": result,
            }
            _save_result("xray", patient.get("patient_id", ""), response_payload)
            return JSONResponse(response_payload)

    except Exception as exc:
        trace = traceback.format_exc()
        log_step(f"ERROR in /analyze-xray: {exc}")
        log_step(trace)
        return JSONResponse(status_code=500, content={"status": "error", "message": str(exc), "traceback": trace})


@app.post("/analyze-lab")
async def analyze_lab(
    lab_file: UploadFile = File(...),
    patient_info: str = Form(default="{}"),
):
    patient = _safe_json_loads(patient_info)
    log_step(f"/analyze-lab request received. Patient ID: {patient.get('patient_id', 'unknown')}")

    try:
        with tempfile.TemporaryDirectory(prefix="kaggle_lab_") as tmp:
            tmp_dir = Path(tmp)
            lab_path = _save_upload(lab_file, tmp_dir, "lab_report.png")
            if lab_path is None:
                return JSONResponse(status_code=400, content={"status": "error", "message": "No lab file received."})
            lab_result = analyze_lab_report(str(lab_path))
            log_step("Lab OCR completed.")
            response_payload = {
                "status": "success",
                "message": "Lab OCR completed.",
                "patient_id": patient.get("patient_id", ""),
                "lab_result": lab_result,
            }
            _save_result("lab", patient.get("patient_id", ""), response_payload)
            return JSONResponse(response_payload)
    except Exception as exc:
        trace = traceback.format_exc()
        log_step(f"ERROR in /analyze-lab: {exc}")
        log_step(trace)
        return JSONResponse(status_code=500, content={"status": "error", "message": str(exc), "traceback": trace})


@app.post("/analyze-case")
async def analyze_case(
    xray_file: Optional[UploadFile] = File(default=None),
    lab_file: Optional[UploadFile] = File(default=None),
    patient_info: str = Form(default="{}"),
):
    patient = _safe_json_loads(patient_info)
    patient_id = patient.get("patient_id", "unknown")
    log_step(f"/analyze-case request received. Patient ID: {patient_id}")

    warnings: list[str] = []
    try:
        with tempfile.TemporaryDirectory(prefix="kaggle_case_") as tmp:
            tmp_dir = Path(tmp)
            xray_result: Optional[Dict[str, Any]] = None
            lab_result: Optional[Dict[str, Any]] = None

            xray_path = _save_upload(xray_file, tmp_dir, "xray.png") if xray_file is not None else None
            lab_path = _save_upload(lab_file, tmp_dir, "lab_report.png") if lab_file is not None else None

            if xray_path is not None:
                log_step("Starting X-ray analysis.")
                xray_result = _analyze_xray_path(xray_path)
                log_step("X-ray analysis completed.")
            else:
                warnings.append("No Chest X-ray image was received by the remote AI service.")

            if lab_path is not None:
                log_step("Starting lab OCR.")
                lab_result = analyze_lab_report(str(lab_path))
                log_step("Lab OCR completed.")
            else:
                lab_result = {
                    "image_path": "",
                    "status": "not_provided",
                    "raw_text": "",
                    "lab_data": {},
                    "structured_values": {},
                    "lab_context": "No lab report image was provided.",
                }
                warnings.append("No lab report image was received by the remote AI service.")

            response_payload = {
                "status": "success",
                "message": "Case analysis completed.",
                "patient_id": patient.get("patient_id", ""),
                "xray_result": xray_result,
                "lab_result": lab_result,
                "warnings": warnings,
            }
            if xray_result is not None:
                _save_result("xray", patient.get("patient_id", ""), {"status": "success", "patient_id": patient.get("patient_id", ""), "xray_result": xray_result})
            if lab_result is not None:
                _save_result("lab", patient.get("patient_id", ""), {"status": "success", "patient_id": patient.get("patient_id", ""), "lab_result": lab_result})
            return JSONResponse(response_payload)

    except Exception as exc:
        trace = traceback.format_exc()
        log_step(f"ERROR in /analyze-case: {exc}")
        log_step(trace)
        return JSONResponse(status_code=500, content={"status": "error", "message": str(exc), "traceback": trace})


@app.post("/chat")
def chat(payload: ChatPayload):
    try:
        log_step("/chat request received.")
        answer = _generate_text_from_context(payload.context, payload.question)
        log_step("/chat response generated.")
        return {"status": "success", "answer": answer}
    except Exception as exc:
        trace = traceback.format_exc()
        log_step(f"ERROR in /chat: {exc}")
        log_step(trace)
        return JSONResponse(status_code=500, content={"status": "error", "message": str(exc), "traceback": trace})
