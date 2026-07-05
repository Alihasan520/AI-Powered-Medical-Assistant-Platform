# Kaggle AI Service v1

Temporary AI service for AI Doctor Helper.

Endpoints:

- `GET /health`
- `POST /warmup`
- `POST /analyze-xray` with one X-ray image file
- `POST /chat` with patient context and question
- `GET /logs`

This service is intended to run on Kaggle GPU and be called from the local FastAPI backend using `AI_SERVICE_URL`.
