# Kaggle cells for AI Doctor Helper AI Service v2

Run these cells after adding the service patch folder as a Kaggle input and enabling Internet + GPU.

```python
from pathlib import Path
import shutil

SOURCE_DIR = Path("/kaggle/input/models/alihasan15/kaggle-ai-service-v1/other/default/1/Kaggle_AI_Service_v1")
PATCH_DIR = Path("/kaggle/input/kaggle-ai-service-v2-patch/Kaggle_AI_Service_v2_Patch")
WORK_DIR = Path("/kaggle/working/Kaggle_AI_Service_v1")

if WORK_DIR.exists():
    shutil.rmtree(WORK_DIR)
shutil.copytree(SOURCE_DIR, WORK_DIR)
shutil.copytree(PATCH_DIR, WORK_DIR, dirs_exist_ok=True)
print("Ready:", WORK_DIR)
```

```python
%cd /kaggle/working/Kaggle_AI_Service_v1
!pip install -q -r requirements_kaggle.txt
```

```python
import os
from kaggle_secrets import UserSecretsClient
from huggingface_hub import login

hf_token = UserSecretsClient().get_secret("HF_TOKEN")
os.environ["HF_TOKEN"] = hf_token
os.environ["MEDGEMMA_MODEL_ID"] = "google/medgemma-4b-it"
os.environ["MEDGEMMA_DTYPE"] = "bfloat16"
os.environ["MEDGEMMA_DEVICE_MAP"] = "auto"
login(token=hf_token, add_to_git_credential=False)
```

```python
import subprocess, time

try:
    kaggle_api_process.terminate()
    time.sleep(2)
except NameError:
    pass

open("/tmp/kaggle_ai_service_uvicorn.log", "w").close()
open("/tmp/ai_doctor_helper_kaggle_service.log", "w").close()

kaggle_api_process = subprocess.Popen(
    ["uvicorn", "kaggle_ai_service:app", "--host", "0.0.0.0", "--port", "8001", "--log-level", "info"],
    stdout=open("/tmp/kaggle_ai_service_uvicorn.log", "a"),
    stderr=subprocess.STDOUT,
)

time.sleep(5)
print("PID:", kaggle_api_process.pid)
```

```python
!curl -s http://localhost:8001/health
```

```python
!wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared
!chmod +x cloudflared
```

```python
import subprocess, re, time

try:
    cloudflare_process.terminate()
    time.sleep(2)
except NameError:
    pass

cloudflare_process = subprocess.Popen(
    ["./cloudflared", "tunnel", "--url", "http://localhost:8001"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

public_url = None
for _ in range(120):
    line = cloudflare_process.stdout.readline()
    print(line, end="")
    match = re.search(r"https://[-a-zA-Z0-9.]+trycloudflare.com", line)
    if match:
        public_url = match.group(0)
        break
    time.sleep(1)

print("\nAI_SERVICE_URL =", public_url)
```

```python
PUBLIC_URL = "https://xxxxx.trycloudflare.com"
!curl -s {PUBLIC_URL}/health
!curl -s -X POST {PUBLIC_URL}/warmup
```
