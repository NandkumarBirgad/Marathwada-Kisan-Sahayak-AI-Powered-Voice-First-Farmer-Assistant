from datetime import datetime
from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_org: Mapped[str] = mapped_column(String(120), nullable=False, default="VNMKV / KVK")
    crop: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    district: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    published_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    chunks: Mapped[list["DocChunk"]] = relationship("DocChunk", back_populates="document", cascade="all, delete-orphan")


class DocChunk(Base):
    __tablename__ = "doc_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    crop: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    district: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(384), nullable=False)

    document: Mapped["Document"] = relationship("Document", back_populates="chunks")
