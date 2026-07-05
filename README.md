# AI-Powered Medical Assistant Platform

AI Doctor Helper is a full-stack AI-powered medical assistant platform designed to support patient data management, medical file analysis, AI-assisted clinical chat, and automated medical report generation.

The project combines a **FastAPI backend**, a **browser-based frontend**, and a remote **GPU AI service** that runs through a Colab/Kaggle workflow for heavier AI tasks such as X-ray analysis, OCR-based lab report extraction, medical alerts, and structured report generation.

> **Medical disclaimer**  
> This project is built for educational, research, and prototyping purposes only. It is not a certified medical device and must not be used as a replacement for professional medical diagnosis, treatment, or clinical decision-making. Final interpretation must always be performed by a qualified physician or radiologist.

---

## Live Demo

The deployed web application is available here:

**Website:** https://ai-doctor-helper-1.onrender.com/

> **Important:** Before using the AI features on the website, the GPU AI server must be started from the Colab notebook below. The website/backend can run without it, but AI analysis features require the remote GPU service to be active.

**GPU Server Notebook:**  
https://colab.research.google.com/drive/1v1l2I9s__ejdekoq4QdIErhGQNzCfKhX#scrollTo=mvij2GBhkhNA

---

## How the System Works

```text
User Browser
   │
   ▼
Frontend Interface
   │
   ▼
FastAPI Backend on Render
   │
   ├── Patient management
   ├── File upload and storage
   ├── Chat and report APIs
   ├── AI service status/configuration
   │
   ▼
Remote GPU AI Service
   │
   ├── X-ray analysis
   ├── Lab/OCR processing
   ├── Patient-context assistant
   ├── Medical alerts
   └── Report generation
```

The backend manages the application logic and communicates with the GPU AI service when advanced analysis is required. The AI service is started separately in Colab and exposed through a public URL/tunnel.

---

## Main Features

- **Patient management:** create, update, retrieve, and manage patient profiles.
- **Medical file uploads:** upload medical images, lab reports, and related documents.
- **AI-assisted chat:** ask questions based on patient context and uploaded medical information.
- **X-ray analysis:** send X-ray images to the remote GPU AI service for AI-based interpretation support.
- **Lab/OCR analysis:** extract and analyze information from lab reports or medical document images.
- **Automated report generation:** generate structured medical reports based on patient data and analysis results.
- **Medical alerts:** produce warnings and observations based on available patient context and AI outputs.
- **Dynamic AI service configuration:** update the remote AI service URL without restarting the backend.
- **Browser-based frontend:** simple HTML, CSS, and JavaScript interface.

---

## Project Structure

```text
ai-doctor-helper/
├── backend/
│   ├── app/
│   │   ├── api/                     # FastAPI routers
│   │   ├── core/                    # Application configuration
│   │   ├── db/                      # Database setup and session handling
│   │   ├── models/                  # SQLAlchemy models
│   │   ├── schemas/                 # Pydantic request/response schemas
│   │   └── services/                # Business logic and AI integration services
│   ├── requirements.txt
│   └── README_AUTOMATION.md
│
├── frontend/
│   ├── index.html                   # Main frontend page
│   ├── app.js                       # Frontend logic and API calls
│   └── style.css                    # UI styling
│
├── AI Section/
│   ├── Kaggle_AI_Service_v1/         # Remote AI service implementation
│   │   ├── ai_engine/               # AI modules
│   │   ├── kaggle_ai_service.py     # GPU AI service API
│   │   └── requirements_kaggle.txt
│   └── AI_Doctor_Helper_Colab_AI_Service_atlantes_dataset (2).ipynb
│
├── .env.example
├── .gitignore
└── README.md
```

---

## Technology Stack

### Backend

- Python
- FastAPI
- SQLAlchemy
- Pydantic
- Uvicorn
- SQLite
- Requests
- Pillow
- python-dotenv

### Frontend

- HTML5
- CSS3
- JavaScript

### AI / GPU Service

- Python
- Colab/Kaggle GPU runtime
- OCR and medical image analysis workflow
- X-ray analysis module
- Context-aware medical chat module
- Report generation module

---

## Running the Project Locally

### 1. Clone the Repository

```bash
git clone https://github.com/Alihasan520/ai-powered-medical-assistant.git
cd ai-powered-medical-assistant
```

---

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the backend:

```bash
python -m uvicorn app.main:app --reload
```

The backend will run at:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/health
```

---

### 3. Frontend Setup

Open the frontend directly in the browser, or serve it locally:

```bash
cd frontend
python -m http.server 5500
```

Then open:

```text
http://127.0.0.1:5500
```

If the backend is running on a different URL, update the API base URL from the frontend configuration/interface.

---

## Running the GPU AI Service

The AI analysis features require a separate GPU service.

### Option 1: Use the Colab Notebook

Open the notebook:

https://colab.research.google.com/drive/1v1l2I9s__ejdekoq4QdIErhGQNzCfKhX#scrollTo=mvij2GBhkhNA

Then:

1. Select a GPU runtime in Colab.
2. Run the setup cells.
3. Start the AI service cell.
4. Wait until the notebook provides a public service URL.
5. Copy the generated public URL.
6. Add/update the AI service URL from the application interface or through the backend endpoint.

### Option 2: Use the Local Project AI Service Folder

The AI service source files are located in:

```text
AI Section/Kaggle_AI_Service_v1
```

Install its requirements in a GPU-enabled runtime:

```bash
pip install -r requirements_kaggle.txt
```

Then run the service file according to the notebook workflow:

```bash
python kaggle_ai_service.py
```

---

## Configuring the Remote AI Service URL

The backend supports dynamic AI service URL configuration.

### Get Current AI Service Configuration

```http
GET /api/ai/config/url
```

### Update AI Service URL

```http
POST /api/ai/config/url
```

Example request body:

```json
{
  "url": "https://your-public-gpu-service-url.trycloudflare.com",
  "source": "colab_gpu_service"
}
```

### Remove Dynamic AI Service URL

```http
DELETE /api/ai/config/url
```

You can also configure the AI service through environment variables:

```env
AI_SERVICE_URL=https://your-public-gpu-service-url.trycloudflare.com
AI_CHAT_MODE=auto
AI_REQUEST_TIMEOUT_SECONDS=900
AI_CHAT_TIMEOUT_SECONDS=30
```

---

## Main Backend Endpoints

| Endpoint | Method | Purpose |
|---|---:|---|
| `/` | GET | Backend root/status |
| `/health` | GET | Health check |
| `/docs` | GET | Interactive API documentation |
| `/api/ai/config/url` | GET/POST/DELETE | Read, update, or clear remote AI service URL |
| `/api/ai/status` | GET | Check AI service status |
| `/api/patients` | GET/POST | Patient management |
| `/api/uploads` | POST | Upload medical files |
| `/api/analysis` | POST | Run medical analysis workflow |
| `/api/chat` | POST | AI-assisted medical chat |
| `/api/reports` | GET/POST | Medical report handling |

---

## Environment Variables

Create a `.env` file based on `.env.example` when needed.

Common variables:

```env
AI_SERVICE_URL=
AI_CHAT_MODE=auto
AI_REQUEST_TIMEOUT_SECONDS=900
AI_CHAT_TIMEOUT_SECONDS=30
AI_CHAT_RETRIES=2
AI_XRAY_RESULT_POLLS=8
AI_XRAY_RESULT_POLL_SECONDS=4
AI_LAB_OCR_RETRIES=3
AI_LAB_RESULT_POLLS=6
AI_LAB_RESULT_POLL_SECONDS=5
AI_LAB_UPLOAD_MAX_SIDE=1800
AI_LAB_UPLOAD_JPEG_QUALITY=88
AI_WARMUP_TIMEOUT_SECONDS=900
```

---

## Security Notes

- Do not commit real API keys, `.env` files, tokens, or `kaggle.json`.
- Use `.env.example` only as a template.
- Runtime-generated files such as uploaded files, cache folders, SQLite databases, and generated reports should not be pushed to GitHub.
- The public GPU URL generated by Colab/Cloudflare may change after every session, so it should be updated when the GPU service is restarted.

---

## Current Status

This repository is a prototype/portfolio project demonstrating the integration of:

- Full-stack web development
- FastAPI backend architecture
- Medical data workflow design
- Remote GPU AI service integration
- AI-assisted analysis and reporting

Further improvements may include authentication, role-based access control, persistent cloud storage, production database integration, advanced model monitoring, and medical validation by domain experts.

---

## Author

**Ali Hasan**  
Artificial Intelligence Engineer  
GitHub: https://github.com/Alihasan520
