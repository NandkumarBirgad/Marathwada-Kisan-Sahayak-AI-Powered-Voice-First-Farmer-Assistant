# Marathwada Kisan Sahayak — AI-Powered Voice-First Farmer Assistant

An AI-powered, Marathi voice-first agricultural assistant built specifically for farmers across **Marathwada's 8 districts** (*Chh. Sambhajinagar, Jalna, Beed, Latur, Dharashiv, Nanded, Parbhani, Hingoli*). It combines **verified RAG (Retrieval-Augmented Generation)**, **Marathi Speech-to-Text & Text-to-Speech**, **live Open-Meteo weather & spray advisories**, and a **confirmation-gated AI Crop Doctor Agent** backed by ICAR/VNMKV/CICR/CIBRC knowledge.

---

## System Architecture

![Marathwada Kisan Sahayak Architecture](docs/architecture.png)

*(Generated via [`scripts/generate_architecture_diagram.py`](scripts/generate_architecture_diagram.py))*

---

## Implemented Features (LIVE)

### 1. Marathi RAG Chatbot & Intent Router
- **Intent Routing (`backend/services/intent_router.py`):** Automatically classifies queries into `pik_salla` (RAG), `weather` (live Open-Meteo), `mandi`, `yojana`, or `diary`.
- **pgvector Retrieval (`backend/services/rag.py`):** Local `intfloat/multilingual-e5-small` (384-dim) embeddings with crop & district metadata filtering and similarity threshold gating.
- **Conversation Memory & Live Context:** Injects the **last 4 turns** from `chat_messages` plus **live district weather** into the RAG prompt.
- **Ingestion Pipeline (`scripts/ingest_docs.py`):** Extracts, chunks, and indexes `.pdf`/`.txt` agricultural guides (Soybean, Cotton, Tur guides in `data/`).

### 2. Marathi Voice Pipeline (STT & TTS)
- **Speech-to-Text (`POST /voice/stt`, `POST /voice/ask`):** Powered by Groq `whisper-large-v3-turbo` with a Marathwada agricultural glossary prompt (`सोयाबीन, कापूस, मावा, तांबेरा, डीएपी...`) for higher domain accuracy.
- **Text-to-Speech (`POST /voice/tts`):** Converts Marathi answers to `.mp3` via `gTTS` with SHA-256 disk caching (`backend/cache/tts/`).

### 3. Live Weather & Spray Advisory (`GET /weather`)
- Covers all **8 Marathwada districts** using the free **Open-Meteo API** (7-day forecast, temperature, rain mm/probability, max wind speed, and `ET0` evapotranspiration).
- Built-in Marathi **Spray Rules Engine** & **Drought Risk** indicator based on consecutive dry days.

### 4. AI Crop Doctor & `crop-disease-diagnosis` Skill
- **Standalone AI Skill (`skills/crop-disease-diagnosis/`):**
  - Full structure (`SKILL.md`, `README.md`, `LICENSE`, `CHANGELOG.md`, `references/`, `scripts/`, `examples/`, `tests/`).
  - Knowledge base covering **8 crops** (*Cotton, Soybean, Tur, Chickpea, Sorghum, Onion, Tomato, Chilli*), symptoms, biological control, preventive measures, and official sources (**57 indexed chunks**).
  - One-question-at-a-time follow-up flow (`crop`, `symptoms`, `location`, `crop_stage`, `spread_area`, `duration`, `irrigation`).
- **6-Stage Crop Doctor Pipeline (`POST /disease/predict`, `POST /disease/doctor`, `POST /disease/verify-medicine`):**
  1. **Image Quality Check (`image_check.py`):** Format, size, resolution, and brightness check.
  2. **Vision Analysis (`backend/services/vision.py`):** Auto crop detection, plant part, and symptom extraction using Groq `qwen/qwen3.8-27b` (with Gemini Vision fallback).
  3. **Symptom-Aware Disease Matching (`diagnose.py` & `crop_doctor.py`):** Rejects unverified AI disease names (e.g., *Fusarium Spot* on cotton) and prevents cross-disease mixing.
  4. **Output Validator (`backend/services/disease_validator.py`):** Caps confidence at *Medium* (`मध्यम – अधिक तपासणी आवश्यक`), removes duplicate/irrelevant differentials, normalizes microscopic claims (*fruiting bodies* instead of definitive *spores*), strips blanket bio-controls for non-soil diseases, and fixes Marathi typos.
  5. **9-Field Medicine Verification Agent (`backend/services/medicine_verifier.py`):** Verifies crop, disease, active ingredient, formulation, explicit `CIBRC/PPQS` label claim (distinguished from ICAR research advisories), dosage, application method, waiting period, and source/date against `backend/data/approved_medicines.json`.
  6. **Final Farmer Report:** Simple Marathi output with live weather spray timing, verified medicines (or safe KVK fallback when unverified), and source citations.

### 5. Safety Guardrails & Feedback Loop
- **Guardrails (`backend/services/guardrails.py`):** Blocks banned/restricted chemicals (e.g., Monocrotophos, Endosulfan, Paraquat, Phorate, Carbofuran) and conditionally attaches KVK disclaimers on spray/dose advice.
- **Persistence & Admin Queue (`backend/api/feedback.py`):** Logs `chat_messages` (`intent`, `latency_ms`, `sources`, `blocked`) and supports `👍 / 👎` feedback (`POST /feedback`) and flagged review (`GET /feedback/flagged`).

### 6. Working Marathi Web UI (`frontend/index.html`)
- Mobile-first Marathi UI served at `http://127.0.0.1:8000/` with district & crop selectors, live weather banner, quick prompt chips, voice mic recording (`🎤`), leaf photo upload (`📸`), audio playback (`🔊`), language toggle (`mr` / `hi` / `en`), and feedback buttons.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python, FastAPI, Uvicorn, Pydantic Settings |
| **Database & Cache** | PostgreSQL 16 + `pgvector` (`SQLAlchemy`, `psycopg`), Redis 7 (Docker) |
| **LLM & Vision** | Groq (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`), Gemini Vision (`gemini-2.5-flash` fallback) |
| **Embeddings** | `sentence-transformers` (`intfloat/multilingual-e5-small`, 384-dim) |
| **Speech (STT / TTS)** | Groq `whisper-large-v3-turbo` (STT), `gTTS` + SHA-256 cache (TTS) |
| **Weather Data** | Open-Meteo API (free, no API key required) |
| **Frontend (Current Demo)** | HTML/CSS/JS Marathi PWA-style UI (`frontend/index.html`) |

---

## Project Structure

```text
kisan-sahayak/
├── backend/
│   ├── app/                  # config.py, db.py, main.py
│   ├── api/                  # chat.py, voice.py, weather.py, disease.py, feedback.py
│   ├── models/               # core.py (users, farms, plantings, chat_messages), rag.py
│   ├── services/             # rag.py, intent_router.py, guardrails.py, voice.py,
│   │                         # weather.py, vision.py, disease_validator.py,
│   │                         # medicine_verifier.py, crop_doctor.py
│   ├── data/                 # approved_medicines.json
│   ├── .env.example
│   └── requirements.txt
├── data/                     # Marathi pest & crop guides (soyabean, kapus, tur)
├── docs/                     # architecture.png
├── frontend/                 # index.html (Marathi Chat + Mic + Photo Scan + Weather UI)
├── infra/                    # docker-compose.yml (pgvector/pgvector:pg16 + redis:7-alpine)
├── scripts/                  # ingest_docs.py, test_rag.py, test_crop_doctor.py,
│                             # generate_architecture_diagram.py
└── skills/
    └── crop-disease-diagnosis/
        ├── SKILL.md, README.md, LICENSE, CHANGELOG.md
        ├── references/       # crop-diseases/ (8 crops), symptoms/, treatments/, sources.md
        ├── scripts/          # build_index.py, diagnose.py, image_check.py
        ├── examples/         # sample-conversations.md, expected-outputs.json
        └── tests/            # test_skill.py
```

---

## Setup & Run Guide

### 1. Start PostgreSQL (`pgvector`) & Redis
Ensure **Docker Desktop** is running, then run from the project root:
```powershell
docker compose -f infra/docker-compose.yml up -d
```

### 2. Configure Environment Variables
```powershell
Copy-Item backend\.env.example backend\.env
```
Edit `backend/.env` and add your **`GROQ_API_KEY`** (and optionally `GEMINI_API_KEY` for fallback vision).

### 3. Install Python Dependencies
```powershell
pip install -r backend\requirements.txt
```

### 4. Ingest Sample Knowledge Base into `pgvector`
```powershell
python scripts\ingest_docs.py data\soyabean_sample.txt --title "Soyabean Guide Sample" --source "VNMKV Sample" --crop soyabean
python scripts\ingest_docs.py data\soyabean_pest_control_vnmkv.txt --title "Soyabean Pest & Spray Guide (VNMKV/ICAR)" --source "VNMKV Parbhani / ICAR-IISR / CIBRC" --crop soyabean
python scripts\ingest_docs.py data\kapus_pest_control_vnmkv.txt --title "Cotton Pest & Spray Guide (VNMKV/CICR)" --source "VNMKV Parbhani / ICAR-CICR" --crop kapus
python scripts\ingest_docs.py data\tur_pest_control_vnmkv.txt --title "Tur Pod Borer Guide (VNMKV/ICAR)" --source "VNMKV Parbhani / ICAR" --crop tur
```

### 5. Run the Backend Server
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open in your browser:
- **Marathi Web App:** http://127.0.0.1:8000/
- **Swagger API Docs:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/health

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serves the Marathi Web Chat + Mic + Photo Scan UI |
| `GET` | `/health` | Service health status |
| `POST` | `/chat` | Intent-routed RAG Q&A with history, weather, sources & guardrails |
| `POST` | `/voice/stt` | Marathi audio transcription (`whisper-large-v3-turbo`) |
| `POST` | `/voice/ask` | End-to-end Voice → STT → RAG → Guardrails response |
| `POST` | `/voice/tts` | Marathi text to cached `.mp3` speech (`gTTS`) |
| `GET` | `/weather` | 7-day Open-Meteo forecast, `ET0`, spray advisory & drought risk |
| `GET` | `/weather/districts` | Supported 8 Marathwada districts |
| `GET` | `/disease/crops` | Supported crops for disease diagnosis |
| `POST` | `/disease/predict` | Full Vision + Skill RAG + Validator + Weather + Medicine Verification |
| `POST` | `/disease/doctor` | 4-Gate confirmation-gated diagnosis-to-medicine flow |
| `POST` | `/disease/verify-medicine` | 9-field CIBRC/ICAR medicine verification check |
| `POST` | `/feedback` | Save thumbs up (`1`) / down (`-1`) feedback on assistant responses |
| `GET` | `/feedback/flagged` | Admin/KVK review queue for downvoted or blocked answers |

---

## Testing & Verification

```powershell
# 1. Guardrails unit tests (no DB required)
python scripts\test_rag.py

# 2. Live RAG & out-of-syllabus tests (requires Postgres + Groq)
python scripts\test_rag.py --live

# 3. Confirmation-gated AI Crop Doctor tests (Gates 1-4 + Rule 8)
python scripts\test_crop_doctor.py

# 4. Crop Disease Diagnosis Skill structure & regression tests
python skills\crop-disease-diagnosis\tests\test_skill.py
```

---

## Planned Roadmap (Remaining Blueprint Modules)

- [ ] **Phone OTP Auth & Onboarding** (`/auth/otp/*`, JWT, `/me`, `/farms`, `/plantings`)
- [ ] **Crop Guide & Sowing Calendar** (`crop_stages`, `crop_tasks`, `planting_tasks`, daily tasks)
- [ ] **Mandi Bhav & Price Alerts** (`data.gov.in` / Agmarknet sync, `/mandi`, `/mandi/alerts`)
- [ ] **Yojana Finder** (Eligibility rules & document checklists)
- [ ] **Irrigation Planner (`ET0 × Kc`) & Voice Farm Diary / Khata**
- [ ] **WhatsApp Cloud API Bot & Scheduled Celery Jobs** (morning digest, weather/price alerts)
- [ ] **Multi-screen Next.js PWA, Admin Panel & Golden Set Evaluation**

---

## Responsible AI & Disclaimer

This system is an agricultural decision-support assistant grounded in **ICAR, VNMKV Parbhani, MPKV Rahuri, CICR, IISR, DOGR, IIHR, and CIBRC (PPQS)** references. Photo/symptom-based diagnoses carry uncertainty (`कमी` / `मध्यम`) and never guess pesticide dosages. Always verify product labels and consult your nearest **Krishi Vigyan Kendra (KVK)** or agricultural officer before spraying.
