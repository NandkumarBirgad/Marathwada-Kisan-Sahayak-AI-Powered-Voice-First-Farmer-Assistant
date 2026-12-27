from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from api.chat import router as chat_router
from api.disease import router as disease_router
from api.feedback import router as feedback_router
from api.voice import router as voice_router
from api.weather import router as weather_router
from app.db import init_db

FRONTEND_INDEX = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Marathwada Kisan Sahayak API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(disease_router)
app.include_router(voice_router)
app.include_router(feedback_router)
app.include_router(weather_router)


@app.get("/")
def serve_ui():
    return FileResponse(FRONTEND_INDEX)


@app.get("/health")
def health():
    return {"status": "ok"}
