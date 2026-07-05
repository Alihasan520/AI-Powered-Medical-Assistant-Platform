# AI Doctor Helper - Kaggle AI Service Cells

Use these cells inside a Kaggle Notebook with GPU enabled.

## 1. Upload / Add Files

Add this folder or zip to the Kaggle notebook, then unzip if needed.

If MedGemma is added as a Kaggle Dataset/Model input, set `MEDGEMMA_MODEL_ID` to its local path, for example:

```python
import os
os.environ["MEDGEMMA_MODEL_ID"] = "/kaggle/input/medgemma-4b-it/medgemma-4b-it"
os.environ["MEDGEMMA_DTYPE"] = "bfloat16"
os.environ["MEDGEMMA_DEVICE_MAP"] = "auto"
print(os.environ["MEDGEMMA_MODEL_ID"])
```

If you want to load from Hugging Face directly, set `HF_TOKEN` in Kaggle Secrets and keep:

```python
import os
from kaggle_secrets import UserSecretsClient
os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")
os.environ["MEDGEMMA_MODEL_ID"] = "google/medgemma-4b-it"
```

## 2. Install requirements

```python
%cd /kaggle/working/Kaggle_AI_Service_v1
!pip install -q -r requirements_kaggle.txt
```

## 3. Start FastAPI service

```python
!pkill -f "uvicorn kaggle_ai_service:app" || true
!rm -f /tmp/ai_doctor_helper_kaggle_service.log /tmp/kaggle_ai_service_uvicorn.log
!nohup uvicorn kaggle_ai_service:app --host 0.0.0.0 --port 8001 --log-level info > /tmp/kaggle_ai_service_uvicorn.log 2>&1 &
```

## 4. Check health locally

```python
!curl -s http://localhost:8001/health
```

## 5. Start Cloudflare tunnel

```python
!wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared
!chmod +x cloudflared
```

```python
import subprocess, re, time

!pkill -f cloudflared || true
cf_process = subprocess.Popen(
    ["./cloudflared", "tunnel", "--url", "http://localhost:8001"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

public_url = None
for _ in range(100):
    line = cf_process.stdout.readline()
    print(line, end="")
    match = re.search(r"https://[-a-zA-Z0-9.]+trycloudflare.com", line)
    if match:
        public_url = match.group(0)
        break
    time.sleep(1)

print("\nAI_SERVICE_URL=", public_url)
```

## 6. Optional warmup

```python
PUBLIC_URL = "https://YOUR-LINK.trycloudflare.com"
!curl -s -X POST {PUBLIC_URL}/warmup
```

## 7. Monitor logs

```python
from IPython.display import clear_output
import time, os

for _ in range(1000):
    clear_output(wait=True)
    print("==== AI SERVICE LOG ====")
    if os.path.exists("/tmp/ai_doctor_helper_kaggle_service.log"):
        print(open("/tmp/ai_doctor_helper_kaggle_service.log", encoding="utf-8", errors="ignore").read()[-8000:])
    else:
        print("No service log yet.")
    print("\n==== UVICORN LOG ====")
    if os.path.exists("/tmp/kaggle_ai_service_uvicorn.log"):
        print(open("/tmp/kaggle_ai_service_uvicorn.log", encoding="utf-8", errors="ignore").read()[-4000:])
    else:
        print("No uvicorn log yet.")
    time.sleep(2)
```
