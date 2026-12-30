"""Generate a high-resolution System Architecture PNG for Marathwada Kisan Sahayak."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = REPO_ROOT / "docs" / "architecture.png"

FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_SEMI = r"C:\Windows\Fonts\seguisb.ttf"
if not Path(FONT_SEMI).exists():
    FONT_SEMI = FONT_BOLD

W, H = 2200, 1520
BG = "#F8FAFC"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def draw_centered_text(draw: ImageDraw.ImageDraw, box, text: str, fnt, fill: str) -> None:
    x0, y0, x1, y1 = box
    tb = draw.textbbox((0, 0), text, font=fnt)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    draw.text((x0 + (x1 - x0 - tw) / 2, y0 + (y1 - y0 - th) / 2 - 2), text, font=fnt, fill=fill)


def draw_card(
    draw: ImageDraw.ImageDraw,
    box,
    title: str,
    lines: list[str],
    fill: str,
    border: str,
    title_color: str = "#0F172A",
    sub_color: str = "#334155",
    planned: bool = False,
) -> None:
    x0, y0, x1, y1 = box
    # Soft shadow
    draw.rounded_rectangle([x0 + 3, y0 + 4, x1 + 3, y1 + 4], radius=14, fill="#E2E8F0")
    draw.rounded_rectangle(box, radius=14, fill=fill, outline=border, width=3)

    f_title = font(FONT_BOLD, 24)
    f_sub = font(FONT_REG, 19)
    f_badge = font(FONT_BOLD, 15)

    # Status pill top-right
    badge_text = "PLANNED" if planned else "LIVE"
    badge_bg = "#F1F5F9" if planned else "#DCFCE7"
    badge_fg = "#64748B" if planned else "#166534"
    bw = 92 if planned else 62
    bx0, by0, bx1, by1 = x1 - bw - 14, y0 + 12, x1 - 14, y0 + 36
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=10, fill=badge_bg)
    draw_centered_text(draw, (bx0, by0, bx1, by1), badge_text, f_badge, badge_fg)

    draw.text((x0 + 18, y0 + 16), title, font=f_title, fill=title_color)
    cy = y0 + 54
    for ln in lines:
        draw.text((x0 + 18, cy), ln, font=f_sub, fill=sub_color)
        cy += 26


def draw_arrow(draw: ImageDraw.ImageDraw, x: int, y0: int, y1: int, color: str = "#64748B") -> None:
    draw.line([(x, y0), (x, y1 - 8)], fill=color, width=4)
    draw.polygon([(x - 9, y1 - 12), (x + 9, y1 - 12), (x, y1)], fill=color)


def generate() -> Path:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # Header bar
    draw.rectangle([0, 0, W, 118], fill="#14532D")
    draw.text((56, 22), "Marathwada Kisan Sahayak — System Architecture", font=font(FONT_BOLD, 38), fill="#FFFFFF")
    draw.text(
        (56, 72),
        "AI-Powered Voice-First Farmer Assistant  |  RAG + Marathi Voice + Confirmation-Gated AI Crop Doctor",
        font=font(FONT_REG, 21),
        fill="#BBF7D0",
    )

    # Legend on top right
    draw.rounded_rectangle([1660, 32, 2144, 86], radius=12, fill="#166534", outline="#4ADE80", width=2)
    draw.rounded_rectangle([1680, 46, 1744, 72], radius=8, fill="#DCFCE7")
    draw_centered_text(draw, (1680, 46, 1744, 72), "LIVE", font(FONT_BOLD, 15), "#166534")
    draw.text((1756, 46), "Implemented", font=font(FONT_SEMI, 19), fill="#FFFFFF")
    draw.rounded_rectangle([1906, 46, 1994, 72], radius=8, fill="#F1F5F9")
    draw_centered_text(draw, (1906, 46, 1994, 72), "PLANNED", font(FONT_BOLD, 14), "#475569")
    draw.text((2006, 46), "Future Scope", font=font(FONT_SEMI, 19), fill="#E2E8F0")

    def layer_band(y0: int, y1: int, label: str, bg: str, border: str, tag_bg: str) -> None:
        draw.rounded_rectangle([44, y0, W - 44, y1], radius=18, fill=bg, outline=border, width=2)
        tag_fnt = font(FONT_BOLD, 19)
        tb = draw.textbbox((0, 0), label, font=tag_fnt)
        tag_w = (tb[2] - tb[0]) + 36
        draw.rounded_rectangle([62, y0 + 14, 62 + tag_w, y0 + 50], radius=10, fill=tag_bg)
        draw_centered_text(draw, (62, y0 + 14, 62 + tag_w, y0 + 50), label, tag_fnt, "#FFFFFF")

    # Layer 1: Client Layer
    layer_band(142, 336, "1. CLIENT LAYER", "#F0FDF4", "#86EFAC", "#15803D")
    c_w = 490
    gap = 28
    sx = 64
    y_c = 204
    draw_card(draw, (sx, y_c, sx + c_w, 318), "Web PWA (Marathi UI)", ["frontend/index.html", "Chat, Mic, Photo Scan, TTS, Weather"], "#FFFFFF", "#22C55E")
    draw_card(draw, (sx + (c_w + gap), y_c, sx + 2 * c_w + gap, 318), "API Docs / Swagger", ["/docs & /redoc", "Interactive Testing & Inspection"], "#FFFFFF", "#22C55E")
    draw_card(draw, (sx + 2 * (c_w + gap), y_c, sx + 3 * c_w + 2 * gap, 318), "Admin / KVK Review", ["/feedback & /feedback/flagged", "Thumbs Down & Blocked Queue"], "#FFFFFF", "#22C55E")
    draw_card(draw, (sx + 3 * (c_w + gap), y_c, W - 64, 318), "WhatsApp Bot & IVR", ["Meta Cloud API + Twilio", "Voice Notes & Daily Alerts"], "#F8FAFC", "#CBD5E1", planned=True)

    draw_arrow(draw, W // 2, 336, 370, "#15803D")

    # Layer 2: API Layer
    layer_band(370, 502, "2. API GATEWAY LAYER", "#EEF2FF", "#A5B4FC", "#4338CA")
    draw.rounded_rectangle([64, 428, W - 64, 486], radius=12, fill="#FFFFFF", outline="#6366F1", width=3)
    draw_centered_text(
        draw,
        (64, 428, W - 64, 486),
        "FastAPI Backend (backend/app/main.py)  |  /chat  •  /voice/stt  •  /voice/ask  •  /voice/tts  •  /disease/predict  •  /disease/doctor  •  /disease/verify-medicine  •  /weather  •  /feedback",
        font(FONT_SEMI, 20),
        "#1E1B4B",
    )

    draw_arrow(draw, W // 2, 502, 536, "#4338CA")

    # Layer 3: Service & AI Agent Layer (2 rows)
    layer_band(536, 898, "3. SERVICE & AI AGENT LAYER", "#F5F3FF", "#C4B5FD", "#6D28D9")
    y_r1 = 598
    draw_card(draw, (sx, y_r1, sx + c_w, 728), "Intent Router + RAG", ["intent_router.py + rag.py", "4-Turn History + Weather + Citations"], "#FFFFFF", "#8B5CF6")
    draw_card(draw, (sx + (c_w + gap), y_r1, sx + 2 * c_w + gap, 728), "Voice Pipeline (STT/TTS)", ["services/voice.py", "Whisper STT + Glossary + gTTS MP3"], "#FFFFFF", "#8B5CF6")
    draw_card(draw, (sx + 2 * (c_w + gap), y_r1, sx + 3 * c_w + 2 * gap, 728), "AI Crop Doctor Agent", ["Vision + Skill RAG + Validator", "9-Field CIBRC Medicine Verifier"], "#FFFFFF", "#7C3AED")
    draw_card(draw, (sx + 3 * (c_w + gap), y_r1, W - 64, 728), "Safety Guardrails", ["guardrails.py + disease_validator.py", "Banned Chemicals + Typo + Dose Gate"], "#FFFFFF", "#8B5CF6")

    y_r2 = 748
    draw_card(draw, (sx, y_r2, sx + c_w, 878), "Weather & Spray Engine", ["services/weather.py", "8 Marathwada Districts + ET0 + Drought"], "#FFFFFF", "#3B82F6")
    draw_card(draw, (sx + (c_w + gap), y_r2, sx + 2 * c_w + gap, 878), "Crop Guide & Calendar", ["Stage-wise Tasks & Reminders", "Auto Schedule from Sowing Date"], "#F8FAFC", "#CBD5E1", planned=True)
    draw_card(draw, (sx + 2 * (c_w + gap), y_r2, sx + 3 * c_w + 2 * gap, 878), "Mandi & Yojana Finder", ["Agmarknet / data.gov.in Prices", "Eligibility Rules & Checklists"], "#F8FAFC", "#CBD5E1", planned=True)
    draw_card(draw, (sx + 3 * (c_w + gap), y_r2, W - 64, 878), "Diary & Irrigation Plan", ["Voice Khata Expense Parser", "ET0 x Kc Water Balance"], "#F8FAFC", "#CBD5E1", planned=True)

    draw_arrow(draw, W // 2, 898, 932, "#6D28D9")

    # Layer 4: Data & Knowledge Layer
    layer_band(932, 1140, "4. DATA & KNOWLEDGE LAYER", "#ECFEFF", "#67E8F9", "#0E7490")
    y_d = 996
    draw_card(draw, (sx, y_d, sx + c_w, 1120), "PostgreSQL + pgvector", ["users, farms, plantings, chat_messages", "documents & 384-dim doc_chunks"], "#FFFFFF", "#06B6D4")
    draw_card(draw, (sx + (c_w + gap), y_d, sx + 2 * c_w + gap, 1120), "Skill Knowledge Base", ["skills/crop-disease-diagnosis", "8 Crops Markdown + 57 Chunks Index"], "#FFFFFF", "#06B6D4")
    draw_card(draw, (sx + 2 * (c_w + gap), y_d, sx + 3 * c_w + 2 * gap, 1120), "Approved Medicines DB", ["backend/data/approved_medicines.json", "CIBRC / PPQS / ICAR Verified Labels"], "#FFFFFF", "#06B6D4")
    draw_card(draw, (sx + 3 * (c_w + gap), y_d, W - 64, 1120), "Redis + File Cache", ["Docker Redis 7 + backend/cache/tts", "SHA-256 Cached Marathi MP3 Audio"], "#FFFFFF", "#06B6D4")

    draw_arrow(draw, W // 2, 1140, 1174, "#0E7490")

    # Layer 5: External Services & Models
    layer_band(1174, 1384, "5. EXTERNAL SERVICES & MODELS", "#F1F5F9", "#CBD5E1", "#334155")
    y_e = 1238
    draw_card(draw, (sx, y_e, sx + c_w, 1364), "Groq AI Platform", ["LLM: openai/gpt-oss-120b", "STT: whisper-v3-turbo | Vision: qwen3.8-27b"], "#FFFFFF", "#64748B")
    draw_card(draw, (sx + (c_w + gap), y_e, sx + 2 * c_w + gap, 1364), "Local Embeddings", ["HuggingFace SentenceTransformer", "intfloat/multilingual-e5-small (384-dim)"], "#FFFFFF", "#64748B")
    draw_card(draw, (sx + 2 * (c_w + gap), y_e, sx + 3 * c_w + 2 * gap, 1364), "Gemini Vision + gTTS", ["gemini-2.5-flash (Fallback Vision)", "gTTS Marathi Speech Synthesis"], "#FFFFFF", "#64748B")
    draw_card(draw, (sx + 3 * (c_w + gap), y_e, W - 64, 1364), "Open-Meteo Weather API", ["Free 7-Day Forecast & ET0", "No API Key Required"], "#FFFFFF", "#64748B")

    # Footer
    draw.text(
        (56, 1442),
        "Sources: ICAR-CICR, ICAR-IISR, VNMKV Parbhani, MPKV Rahuri, CIBRC (PPQS), Open-Meteo  |  Repo: d:\\kisan-sahayak",
        font=font(FONT_REG, 19),
        fill="#64748B",
    )

    img.save(OUT_PATH, format="PNG", optimize=True)
    print(f"Saved architecture diagram -> {OUT_PATH} ({W}x{H})")
    return OUT_PATH


if __name__ == "__main__":
    generate()
