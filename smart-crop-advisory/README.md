# Smart Crop Advisory and Growth Monitoring System for Punjab Agriculture

Folders: `data/` datasets, `notebooks/` experiments, `ml/` model code, `backend/` FastAPI, `tests/`.
The Flutter app lives in a separate folder (`flutter create crop_advisory_app`).

## Setup (Windows, PowerShell)
    py -3.12 -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install --upgrade pip
    pip install -r requirements.txt
    python check_setup.py
    uvicorn backend.app.main:app --reload
