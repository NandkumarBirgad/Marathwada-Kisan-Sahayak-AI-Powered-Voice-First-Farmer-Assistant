"""Build a local RAG index from skills/crop-disease-diagnosis/references/."""

import json
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
REFS_DIR = SKILL_ROOT / "references"
INDEX_PATH = SKILL_ROOT / "scripts" / "knowledge_index.json"


def chunk_markdown(text: str, source_file: str, chunk_size: int = 900) -> list[dict]:
    sections = text.split("\n## ")
    chunks: list[dict] = []
    for idx, section in enumerate(sections):
        content = section.strip() if idx == 0 else "## " + section.strip()
        if not content:
            continue
        title = content.splitlines()[0].lstrip("# ").strip()
        start = 0
        while start < len(content):
            piece = content[start : start + chunk_size].strip()
            if piece:
                chunks.append(
                    {
                        "source": source_file,
                        "section": title,
                        "content": piece,
                    }
                )
            start += chunk_size
    return chunks


def load_documents() -> list[dict]:
    all_chunks: list[dict] = []
    for path in sorted(REFS_DIR.rglob("*.md")):
        rel = path.relative_to(SKILL_ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        all_chunks.extend(chunk_markdown(text, rel))

    for pdf_path in sorted(REFS_DIR.rglob("*.pdf")):
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(pdf_path))
            rel = pdf_path.relative_to(SKILL_ROOT).as_posix()
            for page_no, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    all_chunks.extend(chunk_markdown(txt, f"{rel}#page={page_no}"))
        except Exception:
            continue
    return all_chunks


def build_index() -> Path:
    chunks = load_documents()
    INDEX_PATH.write_text(
        json.dumps({"count": len(chunks), "chunks": chunks}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Built local knowledge index with {len(chunks)} chunks -> {INDEX_PATH}")
    return INDEX_PATH


if __name__ == "__main__":
    build_index()
