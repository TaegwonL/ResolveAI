import hashlib
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.knowledge_schemas import MAX_DOCUMENT_BYTES, DocumentCreate
from app.models import DocumentStatus, IndexStatus, KnowledgeChunk, KnowledgeDocument


class KnowledgeError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ChunkSettings:
    size: int = 720
    overlap: int = 120

    def __post_init__(self):
        if not 128 <= self.size <= 2000 or not 0 <= self.overlap <= self.size // 2:
            raise ValueError("Chunk size must be 128–2000, with overlap at most half the chunk size")

    @classmethod
    def from_env(cls):
        return cls(int(os.getenv("RESOLVEAI_CHUNK_SIZE", "720")), int(os.getenv("RESOLVEAI_CHUNK_OVERLAP", "120")))


def digest(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def normalize_source(filename: str, content: str) -> str:
    match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9 _-]{0,91})\.([A-Za-z0-9]+)", filename)
    if not match or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", match.group(1).strip()):
        raise KnowledgeError(422, "Use a simple filename without paths or reserved names")
    if match.group(2).lower() not in ("md", "txt"):
        raise KnowledgeError(415, "Only Markdown (.md) and plain text (.txt) are supported")
    try:
        if len(content.encode("utf-8")) > MAX_DOCUMENT_BYTES:
            raise KnowledgeError(413, "Document exceeds 64 KiB")
    except UnicodeEncodeError:
        raise KnowledgeError(422, "Document must contain valid UTF-8 text") from None

    content = content.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if not content.strip() or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", content):
        raise KnowledgeError(422, "Document is empty or contains binary control characters")
    return content


def parse_sections(source: str) -> list[dict]:
    sections = []
    used_ids = set()
    heading = "Overview"
    start = position = 0
    fence = None

    def add_section(end):
        body = source[start:end]
        if not body.strip():
            return
        slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")[:80] or "section"
        candidate = slug
        counter = 2
        while candidate in used_ids:
            candidate = f"{slug}-{counter}"
            counter += 1
        used_ids.add(candidate)
        first = start + len(body) - len(body.lstrip())
        last = start + len(body.rstrip())
        sections.append({"section_id": candidate, "heading": heading[:160], "text": source[first:last], "start": first})

    for line in source.splitlines(keepends=True):
        delimiter = re.match(r" {0,3}(`{3,}|~{3,})([^\n]*)", line)
        if delimiter and fence is None:
            fence = delimiter.group(1)
        elif delimiter and delimiter.group(1).startswith(fence or "") and not delimiter.group(2).strip():
            fence = None
        elif fence is None:
            md = re.fullmatch(r" {0,3}(#{1,6})[ \t]+(.+?)\s*", line)
            txt = re.fullmatch(r"\[([^\[\]\n]+)\]\s*", line)
            if md or txt:
                add_section(position)
                heading = (md.group(2).rstrip("# ") if md else txt.group(1)).strip() or "Section"
                start = position + len(line)
        position += len(line)
    add_section(len(source))
    if not sections:
        raise KnowledgeError(422, "Document contains headings but no section text")
    return sections


def chunk_sections(document_id: str, version: int, sections: list[dict], settings: ChunkSettings) -> list[dict]:
    chunks = []
    for section in sections:
        text = section["text"]
        start = 0
        while start < len(text):
            end = min(start + settings.size, len(text))
            if end < len(text):
                cutoff = start + settings.size * 3 // 4
                preferred = max(text.rfind("\n", cutoff, end), text.rfind(" ", cutoff, end))
                if preferred != -1:
                    end = preferred
            excerpt = text[start:end]
            if excerpt.strip():
                first, last = section["start"] + start, section["start"] + end
                content_hash = digest(excerpt)
                chunks.append({
                    "chunk_id": digest(f"{document_id}:{version}:{section['section_id']}:{first}:{last}:{content_hash}"),
                    "section_id": section["section_id"], "section_heading": section["heading"],
                    "start": first, "end": last, "excerpt": excerpt, "content_hash": content_hash,
                })
            if end == len(text):
                break
            start = end - settings.overlap
    return chunks


def register_document(session: Session, data: DocumentCreate, settings: ChunkSettings) -> KnowledgeDocument:
    source = normalize_source(data.filename, data.content)
    fingerprint = digest(source.strip())
    latest = session.scalar(select(func.max(KnowledgeDocument.version)).where(
        KnowledgeDocument.document_id == data.document_id,
    ))
    if latest is not None and data.version <= latest:
        raise KnowledgeError(409, "Document version must be higher than all stored versions of this document")
    if session.scalar(select(KnowledgeDocument.id).where(KnowledgeDocument.content_hash == fingerprint)) is not None:
        raise KnowledgeError(409, "A document with identical content is already registered")

    sections = parse_sections(source)
    chunks = chunk_sections(data.document_id, data.version, sections, settings)
    row = KnowledgeDocument(**data.model_dump(exclude={"content"}), source=source, sections=sections,
                            chunk_count=len(chunks), content_hash=fingerprint, index_status=IndexStatus.PENDING,
                            created_at=datetime.now(UTC))
    session.add(row)
    session.flush()
    session.add_all(KnowledgeChunk(document_pk=row.id, **chunk) for chunk in chunks)
    return row


def find_document(session: Session, document_id: str, version: int | None) -> KnowledgeDocument:
    query = select(KnowledgeDocument).where(KnowledgeDocument.document_id == document_id)
    if version is not None:
        query = query.where(KnowledgeDocument.version == version)
    row = session.scalar(query.order_by(KnowledgeDocument.version.desc()).limit(1))
    if row is None:
        raise KnowledgeError(404, "Document version not found")
    return row


def active_documents(session: Session) -> list[KnowledgeDocument]:
    today = datetime.now(UTC).date()
    latest = select(KnowledgeDocument.document_id, func.max(KnowledgeDocument.version).label("version")).where(
        KnowledgeDocument.effective_date <= today,
    ).group_by(KnowledgeDocument.document_id).subquery()
    return list(session.scalars(select(KnowledgeDocument).join(
        latest, (KnowledgeDocument.document_id == latest.c.document_id) & (KnowledgeDocument.version == latest.c.version),
    ).where(KnowledgeDocument.status == DocumentStatus.ACTIVE).order_by(KnowledgeDocument.document_id)))


def document_revision(documents: list[KnowledgeDocument]) -> str:
    return digest("\n".join(f"{doc.document_id}:{doc.version}:{doc.content_hash}" for doc in documents))
