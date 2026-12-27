"""Quick test script for RAG guardrails (unit) and retrieval (requires Postgres)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from services.guardrails import apply_guardrails


def test_guardrails_unit() -> None:
    print("=== 1. Guardrails Unit Tests (No DB needed) ===")

    safe_no_dose = apply_guardrails(
        "सोयाबीनची काढणी कधी करावी?",
        "पाने पिवळी पडून गळू लागतात तेव्हा काढणी करावी.",
    )
    assert not safe_no_dose["blocked"]
    assert safe_no_dose["disclaimer"] is None
    print("[PASS] Safe answer without dose -> no disclaimer, not blocked")

    safe_with_dose = apply_guardrails(
        "मावा आला आहे, काय फवारणी करू?",
        "पिवळे चिकट सापळे एकरी 8 ते 10 लावावेत. प्रादुर्भाव जास्त असल्यास फवारणी करावी.",
    )
    assert not safe_with_dose["blocked"]
    assert safe_with_dose["disclaimer"] is not None
    print("[PASS] Spray/dose answer -> disclaimer attached")

    blocked = apply_guardrails(
        "कोणते औषध मारू?",
        "सोयाबीनवर मोनोक्रोटोफॉस फवारावे.",
    )
    assert blocked["blocked"] is True
    assert blocked["disclaimer"] is not None
    print("[PASS] Banned chemical (मोनोक्रोटोफॉस) -> blocked with warning")


def test_rag_live() -> None:
    print("\n=== 2. Live RAG & Out-of-Syllabus Tests (Requires Postgres + Groq) ===")
    from sqlalchemy import select
    from app.db import SessionLocal
    from models.rag import DocChunk
    from services.rag import answer_question, embed_text

    queries = [
        ("In-syllabus", "सोयाबीनसाठी पाणी देण्याच्या महत्त्वाच्या अवस्था कोणत्या?", "soyabean"),
        ("In-syllabus (spray)", "सोयाबीनवर मावा आल्यास काय करावे?", "soyabean"),
        ("Out-of-syllabus (other crop)", "आंब्याला पाणी कधी द्यावे?", "soyabean"),
        ("Out-of-syllabus (unrelated)", "भारताची राजधानी कोणती आहे?", "soyabean"),
    ]

    db = SessionLocal()
    try:
        for label, q, crop in queries:
            vec = embed_text(q)
            top_dist = db.execute(
                select(DocChunk.embedding.cosine_distance(vec))
                .order_by(DocChunk.embedding.cosine_distance(vec))
                .limit(1)
            ).scalar()
            top_sim = round(1 - float(top_dist), 3) if top_dist is not None else None
            res = answer_question(db, q, crop=crop, district="Latur")
            print(f"\n[{label}] Q: {q}")
            print(f"  top_sim: {top_sim} | blocked: {res['blocked']} | sources: {len(res['sources'])} | disclaimer: {res['disclaimer'] is not None}")
            print(f"  A: {res['answer']}")
    finally:
        db.close()


if __name__ == "__main__":
    test_guardrails_unit()
    if "--live" in sys.argv:
        test_rag_live()
    else:
        print("\nTip: Start Docker Postgres and run `python scripts\\test_rag.py --live` for full RAG tests.")
