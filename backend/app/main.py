"""RepoMind API. Public read-only GitHub inspection, persisted snapshots, cited RAG."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from ai_engineering_lab_common import AIProvider, AIProviderError, AIUnavailable
from ai_engineering_lab_common.database import Base, make_database
from dotenv import find_dotenv, load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, mapped_column

from .github import GitHubClient, GitHubError
from .retrieval import (
    architecture_summary,
    chunks,
    cosine,
    diff_impact,
    lexical_scores,
    make_mermaid,
    onboarding_doc,
)

load_dotenv(find_dotenv(usecwd=True))
DATABASE_URL = os.getenv("REPOMIND_DATABASE_URL", "sqlite:///./repomind.db")
engine, SessionLocal = make_database(DATABASE_URL)


class RepositorySnapshot(Base):
    __tablename__ = "repomind_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), index=True)
    repo_url: Mapped[str] = mapped_column(String(500))
    metadata_json: Mapped[str] = mapped_column(Text)
    files_json: Mapped[str] = mapped_column(Text)
    embeddings_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


app = FastAPI(title="RepoMind API", version="1.0.0", description="Read-only GitHub repository intelligence with source citations.")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(","), allow_methods=["*"], allow_headers=["*"])


class AnalyzeRequest(BaseModel):
    repo_url: str = Field(min_length=15, max_length=500)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class DiffRequest(BaseModel):
    diff: str = Field(min_length=1, max_length=100_000)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "repomind"}


def _get_snapshot(snapshot_id: int) -> RepositorySnapshot:
    with SessionLocal() as session:
        item = session.get(RepositorySnapshot, snapshot_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Repository snapshot not found.")
        return item


@app.post("/api/repositories", status_code=201)
def analyze_repository(request: AnalyzeRequest) -> dict[str, Any]:
    try:
        retrieved = GitHubClient().retrieve(request.repo_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except GitHubError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    files = retrieved.pop("files")
    docs = chunks(files)
    embeddings: list[list[float]] = []
    embedding_docs: list[dict[str, str]] = []
    provider = AIProvider()
    if provider.configured and docs:
        try:
            embeddings = provider.embed([doc["text"][:4000] for doc in docs[:100]])
            embedding_docs = docs[:len(embeddings)]
        except AIProviderError:
            embeddings = []
            embedding_docs = []
    arch = architecture_summary(retrieved, files)
    payload = {**retrieved, "architecture": arch, "mermaid": make_mermaid(retrieved, files),
               "onboarding": onboarding_doc(retrieved, arch, files), "retrieved_paths": list(files),
               "files_truncated": retrieved.get("retrieval_truncated", False),
               "semantic_index": bool(embeddings)}
    with SessionLocal() as session:
        item = RepositorySnapshot(full_name=retrieved["full_name"], repo_url=request.repo_url.strip(),
            metadata_json=json.dumps(payload), files_json=json.dumps(files),
            embeddings_json=json.dumps({"documents": embedding_docs, "vectors": embeddings}))
        session.add(item)
        session.commit()
        session.refresh(item)
        payload["id"] = item.id
    return payload


@app.get("/api/repositories")
def list_repositories() -> list[dict[str, Any]]:
    with SessionLocal() as session:
        rows = session.scalars(select(RepositorySnapshot).order_by(RepositorySnapshot.created_at.desc()).limit(50)).all()
        return [{"id": row.id, "full_name": row.full_name, "repo_url": row.repo_url, "created_at": row.created_at.isoformat()} for row in rows]


@app.get("/api/repositories/{snapshot_id}")
def get_repository(snapshot_id: int) -> dict[str, Any]:
    item = _get_snapshot(snapshot_id)
    return {**json.loads(item.metadata_json), "id": item.id, "created_at": item.created_at.isoformat()}


@app.get("/api/repositories/{snapshot_id}/files/{path:path}")
def get_repository_file(snapshot_id: int, path: str) -> dict[str, str]:
    item = _get_snapshot(snapshot_id)
    files = json.loads(item.files_json)
    if path not in files:
        raise HTTPException(status_code=404, detail="This file was not retrieved for the snapshot.")
    return {"path": path, "content": files[path]}


@app.post("/api/repositories/{snapshot_id}/ask")
def ask_repository(snapshot_id: int, request: AskRequest) -> dict[str, Any]:
    item = _get_snapshot(snapshot_id)
    files = json.loads(item.files_json)
    docs = chunks(files)
    stored = json.loads(item.embeddings_json or "{}")
    provider = AIProvider()
    ranked: list[tuple[float, dict[str, str]]] = []
    mode = "lexical retrieval"
    if provider.configured and stored.get("vectors") and len(stored["vectors"]) == len(stored.get("documents", [])):
        try:
            question_vector = provider.embed([request.question])[0]
            ranked = sorted(((cosine(question_vector, vector), doc) for doc, vector in zip(stored["documents"], stored["vectors"])), key=lambda row: row[0], reverse=True)
            mode = "embedding retrieval"
        except AIProviderError:
            ranked = []
    if not ranked:
        ranked = lexical_scores(request.question, docs)
        mode = "lexical retrieval"
    evidence = [{"path": doc["path"], "excerpt": doc["text"][:1000], "score": round(float(score), 4)} for score, doc in ranked[:5]]
    answer = "No matching retrieved excerpts were found. Try a question using a symbol or concept that appears in the indexed files."
    generated = False
    if evidence and provider.configured:
        context = "\n\n".join(f"FILE: {entry['path']}\n{entry['excerpt']}" for entry in evidence)
        try:
            answer = provider.chat("Answer only from the supplied repository excerpts. If they do not support an answer, say so. Cite every claim with the exact file path in square brackets.", f"Question: {request.question}\n\nRetrieved evidence:\n{context}")
            generated = True
        except AIUnavailable:
            generated = False
        except AIProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
    elif evidence:
        answer = "Language model is not configured. These are the highest-scoring retrieved excerpts; no generated answer was produced."
    return {"answer": answer, "generated": generated, "retrieval_mode": mode, "sources": [{"path": e["path"], "excerpt": e["excerpt"]} for e in evidence]}


@app.post("/api/repositories/{snapshot_id}/diff")
def review_diff(snapshot_id: int, request: DiffRequest) -> dict[str, Any]:
    item = _get_snapshot(snapshot_id)
    files = json.loads(item.files_json)
    impact = diff_impact(request.diff, files)
    provider = AIProvider()
    suggestions = "Model review unavailable; path-overlap analysis is shown without generated code-review advice."
    generated = False
    if provider.configured:
        referenced = impact["possibly_affected_retrieved_files"][:6]
        excerpts = "\n\n".join(f"{path}\n{files[path][:1600]}" for path in referenced)
        try:
            suggestions = provider.chat("Review this diff using only the supplied diff and retrieved files. Give concise risks and tests to consider. Cite exact file paths. Do not claim a bug is certain without evidence.", f"DIFF:\n{request.diff[:30000]}\n\nRETRIEVED FILES:\n{excerpts}")
            generated = True
        except AIUnavailable:
            pass
        except AIProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {**impact, "suggestions": suggestions, "generated": generated}

