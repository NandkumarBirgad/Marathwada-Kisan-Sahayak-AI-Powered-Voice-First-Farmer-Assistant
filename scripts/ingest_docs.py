"""Ingest PDF or TXT documents into PostgreSQL pgvector for RAG."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from pypdf import PdfReader
from app.db import SessionLocal, init_db
from models.rag import DocChunk, Document
from services.rag import embed_text


def chunk_text(text: str, chunk_size: int = 1200, overlap: int = 150) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def extract_pages(file_path: Path) -> list[tuple[int, str]]:
    if file_path.suffix.lower() == ".pdf":
        reader = PdfReader(str(file_path))
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    return [(1, file_path.read_text(encoding="utf-8"))]


def ingest(file_path: Path, title: str, source_org: str, crop: str | None, district: str | None) -> None:
    init_db()
    pages = extract_pages(file_path)
    db = SessionLocal()
    try:
        doc = Document(title=title, source_org=source_org, crop=crop, district=district)
        db.add(doc)
        db.flush()

        total_chunks = 0
        for page_num, page_text in pages:
            for chunk in chunk_text(page_text):
                vec = embed_text(chunk)
                db.add(
                    DocChunk(
                        document_id=doc.id,
                        content=chunk,
                        page=page_num,
                        crop=crop,
                        district=district,
                        embedding=vec,
                    )
                )
                total_chunks += 1
        db.commit()
        print(f"Ingested '{title}' ({total_chunks} chunks) into pgvector.")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest a PDF/TXT file into pgvector")
    parser.add_argument("file", type=Path, help="Path to PDF or TXT file")
    parser.add_argument("--title", required=True, help="Document title")
    parser.add_argument("--source", default="VNMKV / KVK", help="Source organization")
    parser.add_argument("--crop", default=None, help="Crop name (e.g. soyabean)")
    parser.add_argument("--district", default=None, help="District name (e.g. Latur)")
    args = parser.parse_args()

    ingest(args.file, args.title, args.source, args.crop, args.district)
